"""G195 (W3540, FU-3436) - the bound on requests in hand holds on a platform whose reads work on the server's own loop.
Everything here is made up and on the loopback."""
import asyncio
import http.client
import json
import threading
import time

import pytest

from agentic_core import overload as OV
from integration_tests.test_g155_audit_gaps import _asked
from test_mvp_spine import client  # noqa: E402,F401 - the suite's own client


@pytest.fixture
def blocking():
    """The address of a made-up platform behind the product's own queue: each request but /health holds the loop 50 ms."""
    import uvicorn

    async def app(scope, receive, send):
        if scope["path"] != "/health":
            time.sleep(0.05)
        await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"application/json")]})
        await send({"type": "http.response.body", "body": b"{}"})
    server = uvicorn.Server(uvicorn.Config(OV.Overload(app), host="127.0.0.1", port=0, log_level="error",
                                           forwarded_allow_ips="*", lifespan="off"))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    while not server.started:
        time.sleep(0.02)
    yield server.servers[0].sockets[0].getsockname()[1]
    server.should_exit = True
    t.join(timeout=10)


def _get(port, path, who):
    t0, con = time.monotonic(), http.client.HTTPConnection("127.0.0.1", port, timeout=60)
    try:
        con.request("GET", path, headers={"X-Forwarded-For": who})
        r = con.getresponse()
        body = r.read()
        return r.status, time.monotonic() - t0, r.headers.get("retry-after"), body
    finally:
        con.close()


def test_g195_bound_reads_that_hold_the_loop_are_counted_as_they_arrive_and_health_goes_between_them(blocking):
    """Before: each read ended before the next was counted, so all 120 were let in and /health waited 6 s behind them."""
    got, health, over = [], [], threading.Event()
    gate = threading.Barrier(120)

    def one(i):
        gate.wait(30)
        got.append(_get(blocking, "/api/v1/plan/followups", f"198.51.100.{i}"))

    def meanwhile():
        while not over.wait(0.05):
            health.append(_get(blocking, "/health", "192.0.2.1"))
    ts = [threading.Thread(target=one, args=(i,)) for i in range(120)]
    h = threading.Thread(target=meanwhile)
    for t in (h, *ts):
        t.start()
    for t in ts:
        t.join(60)
    over.set()
    h.join(60)
    let_in, refused = [g for g in got if g[0] == 200], [g for g in got if g[0] == 503]
    #  the few that ended while the last were still arriving gave their places on
    assert len(got) == 120 and OV.OPEN_IN_HAND <= len(let_in) < 80, (len(let_in), len(refused))
    assert all(g[2] == str(OV.RETRY_AFTER) and json.loads(g[3])["busy"] is True for g in refused)
    assert max(g[1] for g in refused) < max(g[1] for g in let_in) / 2, "told busy only once the work was done"
    assert health and all(g[0] == 200 for g in health) and max(g[1] for g in health) < 1.0, "/health waited behind the reads"


def _scope(path, method="GET", who="1"):
    return {"type": "http", "method": method, "path": path, "client": (who, 1), "headers": []}


def _empty(layer):
    return (layer.in_hand, layer.open, layer.writing, layer.open_writes, dict(layer.by_caller), dict(layer.writes_by),
            list(layer.waiting), [f for line in layer._lines.values() for f in line]) == (0, 0, 0, 0, {}, {}, [], [])


def test_g195_bound_the_line_is_for_the_start_alone_a_slow_answer_a_stream_or_a_slow_body_holds_nobody_up():
    async def go():
        gate, started = asyncio.Event(), []

        async def app(scope, receive, send):
            p = scope["path"]
            started.append(p)
            if p == "/api/v1/slow-body":
                while (await receive()).get("more_body"):
                    pass
            kind = b"text/event-stream" if p == "/api/v1/stream" else b"application/json"
            if p == "/api/v1/slow":
                await gate.wait()
            await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", kind)]})
            if p in ("/api/v1/stream", "/api/v1/slow-send"):
                await send({"type": "http.response.body", "body": b"a", "more_body": True})
                await gate.wait()
            await send({"type": "http.response.body", "body": b""})
        layer, sent = OV.Overload(app), []

        async def send(m):
            sent.append(m)

        async def body():
            await gate.wait()
            return {"type": "http.request", "body": b"x", "more_body": False}
        held = [asyncio.create_task(_asked(layer, path=f"/api/v1/{p}", who=p)) for p in ("slow", "stream", "slow-send")]
        held.append(asyncio.create_task(layer(_scope("/api/v1/slow-body", "POST", "body"), body, send)))
        others = await asyncio.wait_for(asyncio.gather(*(_asked(layer, path=f"/api/v1/{i}", who=str(i)) for i in range(20))), 2)
        assert {a[0] for a in others} == {200} and len(started) == 24 and not any(t.done() for t in held), started
        gate.set()
        await asyncio.wait_for(asyncio.gather(*held), 5)
        assert _empty(layer)
    asyncio.run(go())


ALWAYS_ANSWERED = (("GET", "/health"), ("GET", "/api/v1/health"), ("GET", "/api/v1/auth/config"), ("POST", "/api/v1/auth/token"),
                   ("POST", "/api/v1/auth/child-code"), ("POST", "/api/v1/auth/second-factor/verify"),
                   ("POST", "/api/v1/auth/refresh"), ("GET", "/api/v1/auth/me"), ("GET", "/api/v1/support/where-help-is"),
                   ("GET", "/api/v1/law/urgent"), ("GET", "/api/v1/law/help"), ("POST", "/api/v1/care/safeguarding"),
                   ("GET", "/api/v1/child-mode/home"), ("POST", "/api/v1/child-mode/tell-someone"),
                   ("POST", "/api/v1/child-mode/moderation/tell-someone"), ("GET", "/api/v1/child-mode/safeguarding"),
                   ("POST", "/api/v1/child-mode/safeguarding/c-1/open"), ("POST", "/api/v1/child-mode/safeguarding/c-1/dealt-with"),
                   ("POST", "/api/v1/child-mode/safeguarding/c-1/reopen"))


def test_g195_bound_health_sign_in_help_and_safeguarding_are_never_refused_and_never_stand_in_the_line(client):
    from starlette.routing import Match
    for method, path in ALWAYS_ANSWERED[1:]:                    # each is a route the platform has, so none is a name gone stale
        assert any(r.matches({"type": "http", "method": method, "path": path, "headers": []})[0] == Match.FULL
                   and not getattr(r, "path", "").startswith("/{") for r in client.app.router.routes), (method, path)

    async def go():
        gate, started = asyncio.Event(), []

        async def app(scope, receive, send):
            started.append(scope["path"])
            if scope["path"].startswith("/api/v1/held"):
                await gate.wait()
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b""})
        layer = OV.Overload(app)
        full = [asyncio.create_task(_asked(layer, path=f"/api/v1/held{i}", who=str(i))) for i in range(OV.OPEN_IN_HAND + 9)]
        for _ in range(3):
            await asyncio.sleep(0)                              # counted, and all still in the line
        assert layer.in_hand == OV.OPEN_IN_HAND and not started
        for method, path in ALWAYS_ANSWERED:
            got = await _asked(layer, method, path, who="1")
            assert got[0] == 200, (method, path, got)
        assert started[:len(ALWAYS_ANSWERED)].count("/api/v1/auth/token") == 1
        #  answered at once: none waited for the line in front of it, which had begun to move by a few at most
        assert len([p for p in started if p.startswith("/api/v1/held")]) < 10, started
        assert (await _asked(layer, who="x"))[0] == 503
        gate.set()
        assert {a[0] for a in await asyncio.gather(*full)} == {200, 503}
        assert _empty(layer)
    asyncio.run(go())


def test_g195_bound_after_a_thousand_mixed_requests_the_count_is_nothing():
    """Answered, refused, broken, streamed, left by their caller, and cut off in the line, at work and waiting for a turn."""
    kinds = ("ok", "raises", "leaves", "stream", "cut-in-line", "cut-at-work", "change", "change-raises", "change-cut", "slow-body")

    async def go():
        async def app(scope, receive, send):
            p = scope["path"].rsplit("/", 1)[1]
            m = await receive()
            if m["type"] == "http.disconnect":
                return
            await asyncio.sleep(0.02 if "cut" in p or p == "change" else 0)
            if "raises" in p:
                raise ValueError("made up")
            await send({"type": "http.response.start", "status": 200, "headers": [
                (b"content-type", b"text/event-stream" if p == "stream" else b"application/json")]})
            await send({"type": "http.response.body", "body": b""})
        layer, ends = OV.Overload(app, wait_most=0.05, body_wait=0.005), []

        async def one(i):
            kind = kinds[i % len(kinds)]

            async def receive():
                if kind == "slow-body":
                    await asyncio.sleep(0.02)
                return {"type": "http.disconnect"} if kind == "leaves" else {"type": "http.request", "body": b"", "more_body": False}

            async def send(m):
                if "status" in m:
                    ends.append(m["status"])
            t = asyncio.create_task(layer(_scope(f"/api/v1/{kind}", "POST" if kind.startswith("change") else "GET", str(i % 37)),
                                          receive, send))
            if "cut" in kind:
                await asyncio.sleep(0 if kind == "cut-in-line" else 0.01)
                t.cancel()
            try:
                await t
            except asyncio.CancelledError:
                ends.append("cut")
            except ValueError:
                ends.append("raised")
        for wave in range(10):
            await asyncio.wait_for(asyncio.gather(*(one(wave * 100 + i) for i in range(100))), 20)
            assert _empty(layer), (wave, layer.in_hand, layer.writing, dict(layer.by_caller))
        assert {200, 503, "cut", "raised"} <= set(ends), set(ends)
        assert (await _asked(layer, who="after"))[0] == 200
    asyncio.run(go())


def test_g195_bound_one_caller_never_fills_the_line_for_everybody_else():
    async def go():
        done = []

        async def app(scope, receive, send):
            done.append(scope["client"][0])
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b""})
        layer = OV.Overload(app)
        greedy = [asyncio.create_task(_asked(layer, path=f"/api/v1/{i}", who="greedy")) for i in range(200)]
        for _ in range(3):
            await asyncio.sleep(0)
        assert layer.in_hand == OV.CALLER_IN_HAND == OV.IN_HAND // 2, layer.in_hand
        others = await asyncio.gather(*(_asked(layer, who=f"other-{i}") for i in range(10)))
        assert {a[0] for a in others} == {200}
        got = [a[0] for a in await asyncio.gather(*greedy)]
        assert got.count(200) == OV.CALLER_IN_HAND and done.count("greedy") == OV.CALLER_IN_HAND
        assert _empty(layer)
    asyncio.run(go())


def test_g195_bound_a_request_cut_off_in_the_line_is_not_started_and_a_flood_never_stops_the_work():
    started = []

    async def app(scope, receive, send):
        started.append((scope["path"], time.monotonic()))

    async def go():
        layer = OV.Overload(app)
        asks = [asyncio.create_task(layer(_scope(f"/api/v1/{i}", who=str(i)), None, None)) for i in range(5)]
        await asyncio.sleep(0)
        assert layer.in_hand == 5 and started == [], "started before the others were counted"
        for i in (0, 3):
            asks[i].cancel()
        await asyncio.gather(*asks, return_exceptions=True)
        assert [p for p, _t in started] == ["/api/v1/1", "/api/v1/2", "/api/v1/4"] and _empty(layer)
        #  callers who never stop arriving: one is started within ARRIVING_MOST all the same
        started.clear()
        t0, one = time.monotonic(), asyncio.create_task(layer(_scope("/api/v1/x"), None, None))
        while not started and time.monotonic() - t0 < 5:
            layer._arrived += 1
            await asyncio.sleep(0)
        await one
        assert OV.ARRIVING_MOST * 0.9 <= started[0][1] - t0 < 1.0
    for _ in range(2):                                      # a second loop has a line of its own
        started.clear()
        asyncio.run(go())
