"""Round fu2994 (FU-2994, P4.5): the plan's two reads, GET /api/v1/plan and GET /api/v1/plan/followups, computed once
per digest of the files they read, the answer shared by whoever waits, and never a stale one.

Every guard drives the routes over made-up copies of the plan files in tmp_path or over a stand-in for the computation
(monkeypatched); no process is started and nothing connects outward (the loopback is not used either: the app is asked
in-process)."""
from __future__ import annotations

import asyncio
import json
import os
import pathlib
import re
import shutil
import threading
import time

import pytest
from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

ROOT = pathlib.Path(__file__).resolve().parents[1]
from agentic_core import plan_followups as fu  # noqa: E402
from agentic_core.api import living_plan as lp  # noqa: E402

PLAN, FOLLOWUPS = "/api/v1/plan", "/api/v1/plan/followups"
READS = {PLAN: "_followup_summary_read", FOLLOWUPS: "_followups_read"}
#  a small register over a small plan: the reads' own code runs whole over it, in hundredths of a second
PROMPT = ("<delivery_plan>\nPHASE P1 — made up\n P1.1 First made-up item\n      ACCEPT: a.\n P1.2 Second made-up item\n"
          "      ACCEPT: b.\n</delivery_plan>\n")


def _row(n: int, title: str, **over):
    return {"id": f"FU-{n:03d}", "title": title, "why": "made up", "source": "fu2994", "found": "2026-12-24",
            "files": ["agentic_core/named.py"], "severity": "low", "owner_gated": False, "slot": "P1.1",
            "status": "open", "closed_by": None, "note": "", **over}


@pytest.fixture
def plan(tmp_path, monkeypatch):
    """The four files the reads are computed from and the one file a row names, made up, under tmp_path."""
    docs = tmp_path / "docs"
    docs.mkdir()
    (tmp_path / "agentic_core").mkdir()
    (tmp_path / "agentic_core" / "named.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "Dockerfile").write_text("", encoding="utf-8")          # a checkout, so a missing file is stale
    (docs / "FOLLOWUPS.json").write_text(json.dumps({"about": "made up", "items": [_row(1, "the first title")],
                                                     "routes": []}), encoding="utf-8")
    (docs / "FABLE_DELIVERY_PROMPT.md").write_text(PROMPT, encoding="utf-8")
    (docs / "LIVING.md").write_text("made up\n", encoding="utf-8")
    shutil.copyfile(ROOT / "docs" / "PRIORITY.json", docs / "PRIORITY.json")
    monkeypatch.setattr(fu, "ROOT", tmp_path)
    monkeypatch.setattr(fu, "REGISTER", docs / "FOLLOWUPS.json")
    monkeypatch.setattr(fu, "PROMPT", docs / "FABLE_DELIVERY_PROMPT.md")
    monkeypatch.setattr(fu, "LIVING", docs / "LIVING.md")
    monkeypatch.setattr(lp, "_READ_CACHE", {})
    monkeypatch.setattr(lp, "_READ_LOCKS", {})
    return tmp_path


@pytest.fixture
def web():
    from fastapi.testclient import TestClient
    app = FastAPI()
    app.include_router(lp.router)

    @app.get("/other")
    async def other():
        return {"answered": True}
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def _counted(monkeypatch, name):
    runs, real = [], getattr(lp, name)

    def run():
        runs.append(1)
        return real()
    monkeypatch.setattr(lp, name, run)
    return runs


class _Slow:
    """A stand-in computation that waits to be let go, then answers, or raises what it was given."""

    def __init__(self, raises=None):
        self.started, self.go, self.runs, self.raises = threading.Event(), threading.Event(), 0, raises

    def __call__(self):
        self.runs += 1
        n = self.runs
        self.started.set()
        if not self.go.wait(10):
            self.go.set()                     # waited out once: whoever comes next does not wait it out again
            raise AssertionError("never let go")
        if self.raises:
            raise self.raises
        return {"available": True, "run": n}


def _together(web, monkeypatch, path, slow, n=4):
    """N callers at once: the first is computing before the others ask, and it is let go once they wait."""
    got, ts, flights, real = [], [], [], lp._look

    def look(name, fu_):
        out = real(name, fu_)
        flights.extend([out[2]] if out[2] is not None else [])
        return out
    monkeypatch.setattr(lp, "_look", look)
    for i in range(n):
        ts.append(threading.Thread(target=lambda: got.append(web.get(path)), daemon=True))
        ts[-1].start()
        assert slow.started.wait(30)
    time.sleep(0.3)
    slow.go.set()
    for t in ts:
        t.join(10)
    hang = [t for t in ts if t.is_alive()]
    for f in flights:                         # let the hanging callers go, so this fails and does not hang the suite
        if hang and not f.done():
            f.set_exception(RuntimeError("let go by the guard"))
    assert not hang, f"{len(hang)} caller(s) hang"
    return got


def _the_answer(path, body):
    return body["followups"] if path == PLAN else body


# ── one computation at a time per digest ─────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("path", READS)
def test_fu2994_four_callers_at_once_share_one_computation_and_nothing_else_waits(plan, web, monkeypatch, path):
    """L1 four callers while it runs: one computation, four answers, one of them "computed now"; L2 another route is
    answered while it runs (GET /api/v1/plan computed on the event loop, so nothing was)."""
    slow = _Slow()
    monkeypatch.setattr(lp, READS[path], slow)
    first = threading.Thread(target=lambda: web.get(path), daemon=True)
    first.start()
    assert slow.started.wait(30)
    other = []
    t = threading.Thread(target=lambda: other.append(web.get("/other")), daemon=True)
    t.start()
    t.join(5)
    held_up = t.is_alive()
    slow.go.set()
    first.join(20)
    assert not held_up and other[0].json() == {"answered": True}, "the event loop was held by the computation"

    slow = _Slow()
    monkeypatch.setattr(lp, READS[path], slow)
    monkeypatch.setattr(lp, "_READ_CACHE", {})
    got = [_the_answer(path, r.json()) for r in _together(web, monkeypatch, path, slow)]
    assert slow.runs == 1 and [g["run"] for g in got] == [1] * 4, (slow.runs, got)
    assert sorted(g["read"]["served_from"] for g in got) == ["computed now"] + ["the kept copy"] * 3
    assert lp._READ_LOCKS == {}, "a finished computation is still listed as running"


def test_fu2994_a_waiter_holds_no_worker_thread(plan, web, monkeypatch):
    """More callers than the server has worker threads wait for one computation, and a route that needs a thread is
    still answered meanwhile."""
    import anyio.to_thread
    slow = _Slow()
    monkeypatch.setattr(lp, "_followups_read", slow)

    async def drive():
        import httpx
        app = FastAPI()
        app.include_router(lp.router)

        @app.get("/threaded")
        def threaded():
            return {"answered": True}
        limit = anyio.to_thread.current_default_thread_limiter()
        limit.total_tokens = 3
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1") as c:
            waiting = [asyncio.create_task(c.get(FOLLOWUPS)) for _ in range(8)]
            try:
                while not slow.started.is_set():
                    await asyncio.sleep(0.01)
                await asyncio.sleep(0.5)                 # every one of the eight is waiting by now
                r = await asyncio.wait_for(c.get("/threaded"), 5)
            finally:
                slow.go.set()
            return r.json(), [x.json()["run"] for x in await asyncio.gather(*waiting)]
    assert asyncio.run(drive()) == ({"answered": True}, [1] * 8) and slow.runs == 1


# ── keyed on the files: never a stale plan ───────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("path", READS)
def test_fu2994_a_change_to_any_file_read_is_seen_by_the_next_read(plan, web, monkeypatch, path):
    """Between two reads each of the four files is changed in turn, its size and its dates kept: the next read is
    computed afresh, and where the change shows in the answer the new answer is served; unchanged, it is not."""
    runs = _counted(monkeypatch, READS[path])

    def change(f, old, new):
        assert len(old) == len(new)
        st, raw = f.stat(), f.read_bytes()
        assert old in raw, (f.name, old)
        f.write_bytes(raw.replace(old, new, 1))
        os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns))
    a = web.get(path).json()
    assert web.get(path).json()["vision_pillars" if path == PLAN else "schedule"] and len(runs) == 1
    if path == FOLLOWUPS:
        assert a["schedule"][0]["items"][0]["title"] == "the first title", a

    change(fu.REGISTER, b"the first title", b"the other title")
    b = web.get(path).json()
    assert len(runs) == 2 and _the_answer(path, b)["read"]["served_from"] == "computed now"
    if path == FOLLOWUPS:
        assert b["schedule"][0]["items"][0]["title"] == "the other title", "a stale plan was served"

    change(fu.PROMPT, b"P1.2 Second", b"P1.3 Second")
    assert _the_answer(path, web.get(path).json())["read"]["served_from"] == "computed now" and len(runs) == 3
    change(fu.LIVING, b"made up", b"made UP")
    assert _the_answer(path, web.get(path).json())["read"]["served_from"] == "computed now" and len(runs) == 4

    #  the weights: a file the answer is computed from that the key left out before this round
    weights = fu.ROOT / "docs" / "PRIORITY.json"
    before = web.get(path).json()
    assert len(runs) == 4
    raw = json.loads(weights.read_text(encoding="utf-8"))
    raw["areas"][0]["weight"] = 7
    weights.write_text(json.dumps(raw), encoding="utf-8")
    c = web.get(path).json()
    assert len(runs) == 5, "the priority weights changed and the kept copy was served"
    if path == FOLLOWUPS:
        assert before["priority"]["config_problems"] == [] and c["priority"]["config_problems"], c["priority"]
    weights.unlink()
    d = web.get(path).json()
    assert len(runs) == 6
    if path == FOLLOWUPS:
        assert d["priority"]["config"].startswith("built-in defaults")


def test_fu2994_a_named_file_leaving_the_tree_is_seen_though_no_plan_file_changed(plan, web, monkeypatch):
    runs = _counted(monkeypatch, "_followups_read")
    said = "names agentic_core/named.py, which is not in the working tree"

    def problems():
        return " ".join(web.get(FOLLOWUPS).json()["integrity"]["problems"])
    assert said not in problems() and said not in problems() and len(runs) == 1
    (plan / "agentic_core" / "named.py").unlink()
    assert said in problems() and len(runs) == 2


def test_fu2994_an_answer_its_files_changed_under_is_never_kept(plan, web, monkeypatch):
    """The register changes while it is being read, and then its old bytes come back: the answer computed from the new
    bytes is not served for the old ones. L2: written and put back while the read ran, it is not kept either."""
    real, old = lp._followups_read, fu.REGISTER.read_bytes()
    new = old.replace(b"the first title", b"the other title")

    def title(r):
        return r.json()["schedule"][0]["items"][0]["title"]

    def changed_under():
        fu.REGISTER.write_bytes(new)
        return real()
    monkeypatch.setattr(lp, "_followups_read", changed_under)
    assert title(web.get(FOLLOWUPS)) == "the other title"
    fu.REGISTER.write_bytes(old)
    monkeypatch.setattr(lp, "_followups_read", real)
    assert title(web.get(FOLLOWUPS)) == "the first title", "the old bytes were served the new bytes' answer"

    def and_back():
        fu.REGISTER.write_bytes(new)
        try:
            return real()
        finally:
            fu.REGISTER.write_bytes(old)
    monkeypatch.setattr(lp, "_READ_CACHE", {})
    monkeypatch.setattr(lp, "_followups_read", and_back)
    web.get(FOLLOWUPS)
    monkeypatch.setattr(lp, "_followups_read", real)
    assert title(web.get(FOLLOWUPS)) == "the first title", "an answer from bytes put back was kept"


@pytest.mark.parametrize("path", READS)
@pytest.mark.parametrize("which", ["REGISTER", "PROMPT", "LIVING", "PRIORITY.json"])
def test_fu2994_a_plan_file_changed_while_the_read_runs_is_read_afresh_next(plan, web, monkeypatch, path, which):
    """Review. Each of the four files changes as the read ends: the next read is computed again and then kept."""
    f = getattr(fu, which, None) or fu.ROOT / "docs" / which
    real, runs = getattr(lp, READS[path]), []

    def run():
        runs.append(1)
        out = real()
        if len(runs) == 1:
            f.write_bytes(f.read_bytes() + b"\n")
        return out
    monkeypatch.setattr(lp, READS[path], run)
    said = [_the_answer(path, web.get(path).json())["read"]["served_from"] for _ in range(3)]
    assert said == ["computed now", "computed now", "the kept copy"] and len(runs) == 2


def test_fu2994_a_named_file_leaving_while_the_read_runs_is_never_kept_as_there(plan, web, monkeypatch):
    """Review. The file an open row names leaves the tree after the read looked for it and before the read ended: the
    next read says it is gone. L2: gone while the read looked for it and back before the end, it is not said gone."""
    real, named = lp._followups_read, plan / "agentic_core" / "named.py"
    said = "names agentic_core/named.py, which is not in the working tree"

    def problems():
        return " ".join(web.get(FOLLOWUPS).json()["integrity"]["problems"])

    def leaves_after():
        out = real()
        named.unlink()
        return out
    monkeypatch.setattr(lp, "_followups_read", leaves_after)
    assert said not in problems()                       # it was there when this read looked
    monkeypatch.setattr(lp, "_followups_read", real)
    assert said in problems(), "a file that left the tree while the read ran is served as there"

    named.write_text("x = 1\n", encoding="utf-8")       # there when the read begins and when it ends, not between
    assert said not in problems()

    def away_and_back():
        named.unlink()
        try:
            return real()
        finally:
            named.write_text("x = 1\n", encoding="utf-8")
    monkeypatch.setattr(lp, "_READ_CACHE", {})
    monkeypatch.setattr(lp, "_followups_read", away_and_back)
    assert said in problems()
    monkeypatch.setattr(lp, "_followups_read", real)
    assert said not in problems(), "a file that came back while the read ran is served as gone"


def test_fu2994_a_change_between_the_look_and_the_read_is_not_kept_under_the_old_digest(plan, web, monkeypatch):
    """Review. The register changes after its digest was taken and before the computation began: the answer is the new
    bytes', and once the old bytes are back it is not served for them."""
    look, old = lp._look, fu.REGISTER.read_bytes()

    def title():
        return web.get(FOLLOWUPS).json()["schedule"][0]["items"][0]["title"]

    def changed_after(name, fu_):
        out = look(name, fu_)
        fu.REGISTER.write_bytes(old.replace(b"the first title", b"the other title"))
        return out
    monkeypatch.setattr(lp, "_look", changed_after)
    assert title() == "the other title"
    monkeypatch.setattr(lp, "_look", look)
    fu.REGISTER.write_bytes(old)
    assert title() == "the first title", "the old bytes were served the new bytes' answer"


@pytest.mark.parametrize("changed", ["the named file leaves", "the register changes and comes back"])
def test_fu2994_who_asks_after_a_change_never_joins_the_read_begun_before_it(plan, monkeypatch, changed):
    """Review. A read is running when the tree changes though the plan files' digest is the same as when it began: who
    asked before has its answer, sixteen who ask after it share one new computation, and that one is what is kept."""
    slow, second = _Slow(), []
    monkeypatch.setattr(lp, "_followups_read", lambda: second.append(1) or {"available": True, "run": 2}
                        if slow.started.is_set() else slow())

    async def drive():
        first = asyncio.create_task(lp._served_to("followups", lp._followups_read, fu))
        await asyncio.to_thread(slow.started.wait, 30)
        try:
            if changed == "the named file leaves":
                (plan / "agentic_core" / "named.py").unlink()
            else:
                old = fu.REGISTER.read_bytes()
                fu.REGISTER.write_bytes(old + b" ")
                fu.REGISTER.write_bytes(old)
            after = [asyncio.create_task(lp._served_to("followups", lp._followups_read, fu)) for _ in range(16)]
            done, _ = await asyncio.wait(after, timeout=5)
        finally:
            slow.go.set()
        got = [json.loads(b)["run"] for b in await asyncio.gather(*after)]
        return len(done), got, json.loads(await first)["run"], json.loads(
            await lp._served_to("followups", lp._followups_read, fu))["run"]
    assert asyncio.run(drive()) == (16, [2] * 16, 1, 2) and lp._READ_LOCKS == {}


# ── the same bytes ───────────────────────────────────────────────────────────────────────────────────────────────────
_READ = re.compile(rb',"read":\{"served_from":"(computed now|the kept copy)","computed_at":"[^"]*","digest":"[0-9a-f]{16}",'
                   rb'"basis":"[^"]*"\}')


@pytest.mark.parametrize("path", READS)
def test_fu2994_the_kept_and_the_computed_responses_are_the_same_bytes(web, monkeypatch, path):
    """Over the repository's own register: the response computed now, the kept one, and the answer with no cache at all
    (the read itself, encoded as FastAPI encodes a dict) are byte for byte the same outside `read`, the four fields G83
    put in to say which of the two it is; the kept response is the same bytes each time, `read` included."""
    monkeypatch.setattr(lp, "_READ_CACHE", {})
    monkeypatch.setattr(lp, "_READ_LOCKS", {})
    now, kept, again = web.get(path), web.get(path), web.get(path)
    assert kept.content == again.content
    a, b = _READ.findall(now.content), _READ.findall(kept.content)
    assert (a, b) == ([b"computed now"], [b"the kept copy"]), (a, b)
    assert _READ.sub(b"", now.content) == _READ.sub(b"", kept.content)
    whole = getattr(lp, READS[path])()
    assert whole.get("available", True) is True
    if path == PLAN:
        whole = {**now.json(), "followups": whole}
    assert _READ.sub(b"", kept.content) == JSONResponse(jsonable_encoder(whole)).body
    for r in (now, kept):
        assert r.status_code == 200 and r.headers["content-type"] == "application/json"
        assert r.headers["content-length"] == str(len(r.content))


# ── the bound ────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_fu2994_what_is_kept_is_bounded(plan, web, monkeypatch):
    """The bound: one body per route, two routes, 32 MiB each at the most. L1 twenty registers read through both routes
    leave two bodies and no computation listed; L2 a larger answer is served and not kept; L3 today's register fits."""
    assert (lp._READ_NAMES, lp.READ_KEPT_MAX_BYTES) == (("followups", "summary"), 32 * 1024 * 1024)
    raw = fu.REGISTER.read_bytes()
    for i in range(20):
        fu.REGISTER.write_bytes(raw.replace(b"the first title", b"title number %d" % i))
        assert web.get(FOLLOWUPS).json()["schedule"][0]["items"][0]["title"] == f"title number {i}"
        assert web.get(PLAN).status_code == 200
    assert sorted(lp._READ_CACHE) == ["followups", "summary"] and lp._READ_LOCKS == {}
    assert all(isinstance(k["body"], bytes) for k in lp._READ_CACHE.values())
    assert b"title number 19" in lp._READ_CACHE["followups"]["body"]

    monkeypatch.setattr(lp, "_READ_CACHE", {})
    monkeypatch.setattr(lp, "READ_KEPT_MAX_BYTES", 100)
    for _ in range(2):
        r = web.get(FOLLOWUPS).json()
        assert r["available"] is True and r["read"]["served_from"] == "computed now"
    assert lp._READ_CACHE == {}, "an answer over the bound was kept"
    assert (ROOT / "docs" / "FOLLOWUPS.json").stat().st_size < 32 * 1024 * 1024 / 2, "the register nears the bound"


# ── a failure and a caller that leaves ───────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("path", READS)
def test_fu2994_a_failure_reaches_every_waiter_and_is_not_kept(plan, web, monkeypatch, path):
    """The computation raises while three wait: it ran once, all four have the failure (a 500 on the register's read;
    said as unavailable, by its kind, on the plan's), nobody hangs, and the next caller is answered afresh."""
    slow = _Slow(raises=ZeroDivisionError("made up"))
    monkeypatch.setattr(lp, READS[path], slow)
    got = _together(web, monkeypatch, path, slow)
    assert slow.runs == 1, f"the failing work ran {slow.runs} times"
    if path == PLAN:
        assert [(r.status_code, r.json()["followups"]["available"], r.json()["followups"]["reason"]) for r in got] \
            == [(200, False, "ZeroDivisionError")] * 4
    else:
        assert [r.status_code for r in got] == [500] * 4
    assert lp._READ_CACHE == {} and lp._READ_LOCKS == {}
    slow.raises = None
    after = _the_answer(path, web.get(path).json())
    assert after["run"] == 2 and after["read"]["served_from"] == "computed now"


@pytest.mark.parametrize("raises", [ZeroDivisionError("made up"), StopIteration("made up")], ids=["an error", "StopIteration"])
def test_fu2994_sixteen_callers_have_the_failure_once_each_and_none_hangs(plan, monkeypatch, raises):
    """Review. Sixteen ask at once and one leaves; the one computation raises. Every other has the failure, it ran once,
    and the next caller is answered afresh. StopIteration too, which asyncio will not hand to a waiter as it is (the
    waiters hung for ever)."""
    slow = _Slow(raises=raises)

    async def drive():
        tasks = [asyncio.create_task(lp._served_to("followups", slow, fu)) for _ in range(16)]
        await asyncio.to_thread(slow.started.wait, 30)
        await asyncio.sleep(0.5)
        tasks[7].cancel()
        await asyncio.sleep(0.1)
        slow.go.set()
        done, hang = await asyncio.wait(tasks, timeout=5)
        for t in hang:
            t.cancel()
        assert not hang, f"{len(hang)} caller(s) hang"
        kinds = [type(t.exception()) for t in tasks if not t.cancelled()]
        slow.raises = None
        return kinds, tasks[7].cancelled(), json.loads(await lp._served_to("followups", slow, fu))["run"]
    kinds, left, after = asyncio.run(drive())
    said = RuntimeError if isinstance(raises, StopIteration) else type(raises)
    assert (kinds, left, after, slow.runs) == ([said] * 15, True, 2, 2) and lp._READ_LOCKS == {}


@pytest.mark.parametrize("path", READS)
@pytest.mark.parametrize("leaves", ["the caller computing", "a waiter"])
def test_fu2994_a_caller_that_leaves_poisons_nothing(plan, monkeypatch, path, leaves):
    """One caller times out while the read runs, the one whose request started it or one that waits: the others get the
    answer, it was computed once, and it is kept for the next."""
    slow = _Slow()
    monkeypatch.setattr(lp, READS[path], slow)

    async def drive():
        import httpx
        app = FastAPI()
        app.include_router(lp.router)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1") as c:
            tasks = [asyncio.create_task(c.get(path))]
            await asyncio.to_thread(slow.started.wait, 30)
            tasks += [asyncio.create_task(c.get(path)) for _ in range(3)]
            await asyncio.sleep(0.3)
            gone = tasks.pop(0 if leaves == "the caller computing" else 1)
            gone.cancel()
            await asyncio.sleep(0.1)
            slow.go.set()
            rest = await asyncio.wait_for(asyncio.gather(*tasks), 20)
            with pytest.raises(asyncio.CancelledError):
                await gone
            return [_the_answer(path, r.json()) for r in [*rest, await c.get(path)]]
    got = asyncio.run(drive())
    assert [g["run"] for g in got] == [1] * 4 and slow.runs == 1, (slow.runs, got)
    assert got[-1]["read"]["served_from"] == "the kept copy" and lp._READ_LOCKS == {}


def test_fu2994_a_caller_gone_before_its_work_began_leaves_nothing_announced(plan, monkeypatch):
    """Every worker thread is taken when a caller asks and leaves: no computation is listed as running that nobody runs
    (its waiters would hang), and the next caller is answered."""
    import anyio.to_thread
    monkeypatch.setattr(lp, "_followups_read", lambda: {"available": True, "run": 1})
    looked, real = [], lp._look

    def look(name, fu_):
        looked.append(1)
        out = real(name, fu_)
        time.sleep(0.3)                       # the caller leaves here, between the look and the work
        return out
    monkeypatch.setattr(lp, "_look", look)

    async def drive():
        anyio.to_thread.current_default_thread_limiter().total_tokens = 1
        gone = asyncio.create_task(lp._served_to("followups", lp._followups_read, fu))
        while not looked:
            await asyncio.sleep(0.01)
        gone.cancel()
        with pytest.raises(asyncio.CancelledError):
            await gone
        return await asyncio.wait_for(lp._served_to("followups", lp._followups_read, fu), 10)
    assert json.loads(asyncio.run(drive()))["run"] == 1 and lp._READ_LOCKS == {}


# ── the measured record ──────────────────────────────────────────────────────────────────────────────────────────────
def test_fu2994_the_record_of_the_run_says_where_it_was_made_and_holds_what_the_guide_says():
    """docs/release_caps_2026-12-24.json: the build and its base measured the same way, each labelled a round's machine
    and not the release machine, with no cap claimed; no figure in the deployment guide that is not the record's."""
    raw = (ROOT / "docs" / "release_caps_2026-12-24.json").read_text(encoding="utf-8")
    after = json.loads(raw)
    before = after["before_the_build"]
    guide = (ROOT / "docs" / "DEPLOYMENT.md").read_text(encoding="utf-8")
    part = guide[guide.index("THE PLAN'S TWO READS, MEASURED AGAIN (round fu2994"):][:4000]
    assert "docs/release_caps_2026-12-24.json" in part and "not the release machine" in part
    for rec in (before, after):
        assert "not the release machine" in rec["held_said"] and "not a kernel's cap" in rec["held_said"]
        assert "caps" not in rec and rec["memory_peak_mib"] is None
        read = next(r for r in rec["routes"] if r["route"] == FOLLOWUPS)
        first = {f["route"]: f for f in rec["first_read_together"]}
        assert [first[p]["callers"] for p in (FOLLOWUPS, PLAN)] == [4, 4]
        for figure in (read["seconds_median"], first[FOLLOWUPS]["seconds"][-1], first[PLAN]["seconds"][-1],
                       first[PLAN]["health_meanwhile"]["seconds_max"], rec["refusal"]["callers_tried"][-1]["seconds_max"]):
            assert f"{figure} s" in part, figure
    assert not re.search(r"https?://|127\.0\.0\.1|::1|/tmp|/home|/sys/fs", raw), "the record names a place"
