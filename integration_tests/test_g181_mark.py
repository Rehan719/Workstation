"""G181 (FU-9752) - words a person typed go to an outside model only when that very request carries the person's own tick.

The Owner's ruling of 27 December 2026. Asked "Should text that people type go to an outside AI only when they tick that
request as OK to send?", they said "Yes, tick each request". The switch is read through a stand-in and never set; the
provider's client is a stand-in that only records; everything typed here is made up."""
from __future__ import annotations

import ast
import asyncio
import json
import pathlib
import secrets
import sys

import pytest
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))
from test_g181_kept_unless_placed import outside as _switch_on                                       # noqa: E402,F401
from test_mvp_spine import client                                                                    # noqa: E402,F401

from agentic_core.ai import data_class as dc, persons_mark as pm                                     # noqa: E402

PLAIN = "Write a price list for fence panels and gates."
DOOR = "/api/v1/native-ai/complete"
_REAL_ASKED = pm._ASKED
_REAL_SEND = TestClient.send


def mark():
    return {pm.HEADER: "this-request " + secrets.token_hex(32)}


@pytest.fixture()
def outside(_switch_on, monkeypatch):                                                                # noqa: F811
    """The switch on by a stand-in; and no tick given for the test (that fixture gives one): each test here gives its own."""
    monkeypatch.setattr(pm, "_ASKED", _REAL_ASKED)
    monkeypatch.setattr(TestClient, "send", _REAL_SEND)
    return _switch_on


async def ask(text=PLAIN, cls="person_entered"):
    from agentic_core.ai.gateway import gateway
    with dc.declared_exactly(cls):
        return await gateway.query_meta(text, agent="g181", augment=False)


@pytest.fixture()
def small(outside):
    """A small app at real doors, under the layer the platform runs: what each does is what a route does with a model."""
    app, later = FastAPI(), []

    @app.post(DOOR)
    async def complete():
        return await ask()

    @app.get(DOOR)
    async def read():
        return await ask()

    @app.post("/api/v1/care/care-plan")
    async def care():
        return await ask()

    @app.post("/api/v1/not/in/the/table")
    async def new():
        return await ask()

    @app.post("/api/v1/native-ai/tree")
    async def tree():                                   # answers, and leaves work running
        go = asyncio.Event()

        async def work():
            await go.wait()
            later.append(await ask())
        app.state.work, app.state.go = asyncio.ensure_future(work()), go
        return {"ok": True}

    @app.get("/finish")
    async def finish():
        app.state.go.set()
        await app.state.work
        return {"ok": True}

    @app.post("/api/v1/intelligence/nexus")
    async def stream():
        async def parts():
            for _ in range(2):
                yield json.dumps((await ask())["is_external"]) + "\n"
        return StreamingResponse(parts(), media_type="text/event-stream")
    app.add_middleware(pm.PersonsMark)
    with TestClient(app) as c:
        c.later = later
        yield c


# ═══ (1) the rule ═══
def test_g181m_only_the_request_that_carries_the_tick_sends_and_only_once(small, outside):
    r = small.post(DOOR)
    assert r.status_code == 200 and r.json()["output"] and outside == [], (r.status_code, outside)
    assert pm.NO_TICK in r.headers[pm.ANSWER] and r.headers[pm.ANSWER].startswith("nothing left; "), r.headers[pm.ANSWER]
    h = mark()
    r = small.post(DOOR, headers=h)
    assert len(outside) == 1 and PLAIN in outside[0] and r.json()["is_external"] is True, (outside, r.json())
    assert r.headers[pm.ANSWER] == "sent; to anthropic"
    #  the next request, and the same mark a second time (a retry, a replay), send nothing and are answered
    for again, why in ((None, pm.NO_TICK), (h, pm.USED)):
        r = small.post(DOOR, headers=again)
        assert r.status_code == 200 and len(outside) == 1 and why in r.headers[pm.ANSWER], (why, r.headers[pm.ANSWER])


def test_g181m_a_tick_written_any_other_way_counts_for_nothing(small, outside):
    n = secrets.token_hex(32)
    for said in ("yes", "true", n, "this-request", "this-request ", "this-request " + n[:31], "this-request " + n.upper(),
                 "always " + n, "this-request " + n + ", this-request " + secrets.token_hex(32), "this-request " + n + " x"):
        r = small.post(DOOR, headers={pm.HEADER: said})
        assert outside == [] and pm.NOT_READ in r.headers[pm.ANSWER], said
    r = small.post(DOOR, headers=[(pm.HEADER, "this-request " + n), (pm.HEADER, "this-request " + secrets.token_hex(32))])
    assert outside == [] and pm.NOT_READ in r.headers[pm.ANSWER]
    r = small.post(DOOR + "?send_outside=true", json={"send_outside": True, pm.HEADER: "this-request " + n})
    assert outside == [], "a word in the address or the body gave the tick"


def test_g181m_the_tick_is_a_grown_ups_at_their_own_session(small, outside, monkeypatch):
    from agentic_core.auth import core, loop_principals, owner_ids
    monkeypatch.setattr(owner_ids, "_signed_in", lambda: True)
    grown = {"username": "made-up", "user_id": "made-up-1", "role": "user"}
    who = {"user": grown}

    async def user(token=None, request=None):
        if isinstance(who["user"], Exception):
            raise who["user"]
        return who["user"]
    monkeypatch.setattr(core, "get_current_user", user)
    kinds = {"a child": {**grown, "child": {"guardian": "made-up"}}, "a child's review": {**grown, "review_mode": "child"},
             "nobody": None, "a loop principal": {**grown, "role": loop_principals.LOOP_ROLE},
             "one of the platform's own names": {**grown, "username": sorted(owner_ids.MACHINE_NAMES)[0]},
             "no person's kind": {**grown, "account_kind": sorted(owner_ids.NOT_PERSON_KINDS)[0]},
             "an account that could not be read": RuntimeError("made up")}
    for said, u in kinds.items():
        who["user"] = u
        r = small.post(DOOR, headers=mark())
        assert r.status_code == 200 and outside == [] and pm.NOT_A_PERSON in r.headers[pm.ANSWER], said
    who["user"] = grown
    monkeypatch.setattr(owner_ids, "request_via_key", lambda: True)
    assert small.post(DOOR, headers=mark()).status_code == 200 and outside == [], "an issued key gave a tick"
    monkeypatch.setattr(owner_ids, "request_via_key", lambda: False)
    #  a request refused before it was read as anybody's has not used its tick: the page sends it again, renewed
    h = mark()
    who["user"] = RuntimeError("the sign-in ran out")
    small.post(DOOR, headers=h)
    who["user"] = grown
    assert small.post(DOOR, headers=h).json()["is_external"] is True and len(outside) == 1


def test_g181m_a_door_that_takes_no_tick_or_is_not_in_the_table_sends_nothing(small, outside):
    for path in ("/api/v1/care/care-plan", "/api/v1/not/in/the/table"):
        r = small.post(path, headers=mark())
        assert r.status_code == 200 and r.json()["is_external"] is False and outside == [], path
    assert small.get(DOOR, headers=mark()).json()["is_external"] is False and outside == [], "a read sent something"
    assert "stays" in pm.doors()["POST /api/v1/care/care-plan"] and "POST /api/v1/not/in/the/table" not in pm.doors()


def test_g181m_the_tick_ends_with_the_answer_and_work_left_running_carries_none(small, outside):
    r = small.post("/api/v1/intelligence/nexus", headers=mark())
    assert r.text == "true\ntrue\n" and len(outside) == 2, "an answer being written lost its tick"
    assert r.headers[pm.ANSWER] == "not known yet; the answer is still being written"
    outside.clear()
    small.post("/api/v1/native-ai/tree", headers=mark())
    small.get("/finish")
    assert small.later[0]["is_external"] is False and outside == [], "work left running after the answer was sent"


def test_g181m_a_person_who_leaves_ends_the_tick(outside):
    """The connection closes while the answer is still being made: what still runs carries no tick."""
    got = []

    async def app(scope, receive, send):
        scope["route"] = type("Route", (), {"path": DOOR})()
        got.append((await ask())["is_external"])
        await receive()
        got.append((await ask())["is_external"])

    async def gone():
        return {"type": "http.disconnect"}

    async def send(_m):
        return None
    h = mark()[pm.HEADER]
    asyncio.run(pm.PersonsMark(app)({"type": "http", "method": "POST", "path": DOOR, "query_string": b"",
                                     "headers": [(pm.HEADER.lower().encode(), h.encode())]}, gone, send))
    assert got == [True, False] and len(outside) == 1


def test_g181m_no_request_no_tick_and_a_job_or_a_tool_carries_none(outside, monkeypatch):
    assert asyncio.run(ask())["is_external"] is False and outside == [], "a call with no request round it was sent"
    door = "POST " + DOOR
    from agentic_core.api.v138 import ceo
    from agentic_core.organism import jobs

    async def tool(**_k):
        return await ask()
    monkeypatch.setitem(ceo.tool_registry.tools, "made_up_tool", tool)
    with pm.given_for(door):
        assert asyncio.run(ceo.tool_registry.call_tool("made_up_tool"))["is_external"] is False and outside == []
        assert asyncio.run(ask())["is_external"] is True and len(outside) == 1, "the request lost its tick to its tool"
    outside.clear()
    src = (ROOT / "agentic_core/organism/jobs.py").read_text(encoding="utf-8")
    assert src.count("ensure_future(") == 1 and ("with persons_mark.not_carried(persons_mark.NO_REQUEST):" in
                                                 src[:src.index("ensure_future(")][-220:]), "a job is started with a tick on it"
    assert jobs.persons_mark is pm


# ═══ (2) what the asker's tick does not cover ═══
def test_g181m_somebody_elses_record_ends_the_tick(outside, monkeypatch):
    from agentic_core.auth import core, owner_ids
    monkeypatch.setattr(core, "auth_enabled", lambda: True)
    monkeypatch.setattr(owner_ids, "admin_reach", lambda *_a, **_k: True)
    me = {"username": "made-up-admin", "role": "admin"}
    with pm.given_for("POST " + DOOR):
        assert core.user_can_access(me, "made-up-admin") and asyncio.run(ask())["is_external"] is True
        outside.clear()
        assert core.user_can_access(me, "made-up-other") is True, "the reach itself changed"
        got = asyncio.run(ask())
        assert got["is_external"] is False and outside == [] and pm.missing() == pm.OTHERS


def test_g181m_what_earlier_requests_said_is_not_sent_and_the_platforms_own_model_still_reads_it(outside, monkeypatch):
    from agentic_core.ai import gateway as g
    recalled = "a brochure for garden sheds"
    monkeypatch.setattr(g.memory, "query_memory", lambda *_a, **_k: [recalled])

    async def both():
        with dc.declared_exactly("person_entered"):
            q = await g.gateway.query_meta(PLAIN, agent="g181", augment=True)
            s = [e async for e in g.gateway.stream_meta(PLAIN, agent="g181", augment=True, data_class="person_entered")][-1]
        return q["is_external"], s["is_external"], g.gateway._augment(PLAIN)
    with pm.given_for("POST " + DOOR):
        q, s, whole = asyncio.run(both())
        assert (q, s) == (True, True) and recalled in whole
    assert len(outside) == 2 and all(PLAIN in x and recalled not in x and "memory recall" not in x for x in outside), outside
    #  the avatar's own earlier turns are handed over the same way, in the words its prompt is built with
    src = (ROOT / "agentic_core/avatars/api.py").read_text(encoding="utf-8")
    for block in ("{f'Conversation so far:\\n{history_block}\\n\\n' if history_block else ''}",
                  'leave_off(f"Conversation so far:\\n{history_block}\\n\\n" if history_block else "")'):
        assert src.count(block) == 1, ("the avatar's prompt and what is left off it differ", block)


# ═══ (3) a tick is never enough ═══
def test_g181m_every_other_rule_still_refuses_a_ticked_request(outside, monkeypatch):
    from agentic_core.ai import spend_ledger as sl
    from agentic_core.ai.native import model_resource as mr
    with pm.given_for("POST " + DOOR) as a:
        def stays(text=PLAIN, cls="person_entered", what=""):
            assert asyncio.run(ask(text, cls))["is_external"] is False and outside == [], what

        stays(cls=None, what="nothing declared")
        stays(cls="legal_matter", what="a class the Owner keeps")
        stays("Tell her the fence panels are late.", what="a text the screens do not place")
        with dc.kept_here("made up"):
            stays(what="kept by a caller")
        was = mr.external_allowed
        monkeypatch.setattr(mr, "external_allowed", lambda: False)
        stays(what="the switch off")
        monkeypatch.setattr(mr, "external_allowed", was)
        was = sl.admit_call
        monkeypatch.setattr(sl, "admit_call", lambda *_a, **_k: {**was(), "send": False, "why": "over the money limit"})
        stays(what="the money limit")
        monkeypatch.setattr(sl, "admit_call", was)
        monkeypatch.setenv("EXTERNAL_MAX_CALLS_PER_HOUR", "0")
        stays(what="the hourly cap")
        monkeypatch.setenv("EXTERNAL_MAX_CALLS_PER_HOUR", "1000")
        assert a.mark and asyncio.run(ask())["is_external"] is True, "the plants were not the only difference"
    #  and it is read last, so a refusal of another rule is said as that rule's
    assert "legal" in dc.preflight("anthropic", "legal_matter", sends=PLAIN)["why"]
    assert pm.RULED in dc.preflight("anthropic", "person_entered", sends=PLAIN)["why"]


def test_g181m_work_nobody_typed_keeps_todays_rules_and_only_two_callers_say_so(outside):
    from agentic_core.ai.gateway import gateway

    async def by(**kw):
        with dc.by_rule(["platform operations"], PLAIN, **kw):
            return (await gateway.query_meta(PLAIN, agent="g181", augment=False))["is_external"]
    assert asyncio.run(by(typed="")) is True and asyncio.run(by(typed=None)) is True and len(outside) == 2
    outside.clear()
    assert asyncio.run(by(typed="fence panels")) is False and asyncio.run(by()) is False and outside == []
    #  a function that declares for itself, called inside such work, may send what a person typed: it needs the tick
    @dc.declares_by_domain(lambda a: ("science", (a["text"],)))
    async def own(text):
        return {"out": await gateway.query_meta(text, agent="g181", augment=False)}

    async def inside():
        with dc.by_rule(["platform operations"], PLAIN, typed=""):
            return (await own(PLAIN))["out"]["is_external"]
    assert asyncio.run(inside()) is False and outside == [], "work nobody typed lent its place to typed words"
    with pm.given_for("POST " + DOOR):
        assert asyncio.run(inside()) is True, "the leg is empty: nothing would have left with the tick either"
    outside.clear()
    says = {}
    for p in sorted((ROOT / "agentic_core").rglob("*.py")):
        t = p.read_text(encoding="utf-8")
        if "by_rule(" in t:
            for n in ast.walk(ast.parse(t)):
                if isinstance(n, ast.Call) and getattr(n.func, "attr", getattr(n.func, "id", "")) == "by_rule":
                    for k in n.keywords:
                        if k.arg == "typed":
                            says[p.relative_to(ROOT).as_posix()] = ast.unparse(k.value)
    assert says == {"agentic_core/api/v191/evolution.py": "req.context", "agentic_core/organism/reconfiguration.py": "req.context"}, says


def test_g181m_nothing_in_the_product_gives_a_tick_but_the_one_box():
    for p in sorted((ROOT / "agentic_core").rglob("*.py")) + sorted((ROOT / "scripts").glob("*.py")):
        t = p.read_text(encoding="utf-8")
        if p.name != "persons_mark.py":
            assert "given_for(" not in t and pm.HEADER not in t and "persons_mark.Asked(" not in t and "_pm181.Asked(" not in t, p
    src = ROOT / "apps/workstation-superapp/src"
    uses = [p.relative_to(src).as_posix() for p in sorted(src.rglob("*.ts*"))
            if ".test." not in p.name and (pm.HEADER in p.read_text(encoding="utf-8") or "SEND_HEADER" in p.read_text(encoding="utf-8"))]
    assert uses == ["lib/auth.ts", "lib/sendOutside.ts"], uses
    lib = (src / "lib/sendOutside.ts").read_text(encoding="utf-8")
    code = "\n".join(x for x in lib.split("\n") if not x.lstrip().startswith("//"))
    assert "localStorage" not in code and "sessionStorage" not in code


# ═══ (4) the doors ═══
def test_g181m_every_door_to_a_model_is_decided_and_each_box_is_where_the_table_says():
    import importlib.util
    from agentic_core.app_mvp import app
    spec = importlib.util.spec_from_file_location("outside_doors", ROOT / "scripts/outside_doors.py")
    od = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(od)
    found, table, shown = od.doors(app), json.loads(od.TABLE.read_text(encoding="utf-8"))["doors"], od.boxes()
    assert od.problems(found, table, shown) == [] and len(found) > 100
    #  a new door is red until somebody decides about it: a route planted over a function that reaches a model
    from agentic_core.api.support import support_ask
    planted = FastAPI()
    planted.post("/api/v1/made-up/new-door")(support_ask)
    new = od.doors(planted)
    assert list(new) == ["POST /api/v1/made-up/new-door"]
    said = od.problems({**found, **new}, table, shown)
    assert len(said) == 1 and "does not say whether it takes the person's tick" in said[0], said
    door = "POST /api/v1/support/ask"
    assert "the box is on" in od.problems(found, {**table, door: {"tick": []}}, shown)[0]
    assert "does not say why" in od.problems(found, {**table, door: {"stays": " "}}, shown)[0]
    #  what the Owner keeps takes no tick anywhere
    for d in table:
        if d.startswith(("POST /api/v1/care/", "POST /api/v1/religion/", "POST /api/v1/qep/")):
            assert "stays" in table[d], d
    #  a page whose companion the server always keeps in draws no box: the same names on both sides
    from agentic_core.ai import data_class as dc
    from agentic_core.avatars import api as avatars
    panel = (ROOT / "apps/workstation-superapp/src/components/avatar/ConversationPanel.tsx").read_text(encoding="utf-8")
    kept = json.loads(panel.split("KEPT_CONTEXTS = ")[1].split(";")[0].replace("'", '"'))
    assert sorted(kept) == sorted(avatars._AVATAR_DOMAIN1753) and all(
        dc.entity_class([avatars._AVATAR_DOMAIN1753[k]], PLAIN)["kept_in"] for k in kept)


# ═══ (5) the platform itself ═══
def test_g181m_the_platform_answers_from_inside_and_says_so_when_the_tick_is_missing(client, outside):   # noqa: F811
    body = {"prompt": PLAIN, "data_class": "platform_metadata"}     # a class the request names itself needs the tick too
    for path, sent in ((DOOR, body), ("/api/v1/support/ask", {"query": "Where is the price list page?"}),
                       ("/api/v1/genesis/journey", {"problem": "A delivery rota for a bakery cooperative.", "domain": "science"})):
        r = client.post(path, json=sent)
        assert r.status_code == 200 and outside == [], (path, r.status_code, r.text[:200])
        assert r.headers[pm.ANSWER].startswith("nothing left; "), (path, r.headers[pm.ANSWER])
        r = client.post(path, json=sent, headers=mark())
        assert r.status_code == 200 and outside and r.headers[pm.ANSWER] == "sent; to anthropic", (path, r.headers[pm.ANSWER])
        outside.clear()
    r = client.post(DOOR, json=body)
    assert pm.RULED in json.dumps(r.json()), "the answer does not say why it was not sent"


def test_g181m_the_page_is_told_whether_a_send_is_possible_and_what_became_of_one(client, outside, monkeypatch):   # noqa: F811
    from agentic_core.ai import gateway as g, spend_ledger as sl
    from agentic_core.ai.native import model_resource as mr
    monkeypatch.setattr(sl, "read_record", lambda: {"ok": True})
    monkeypatch.setattr(g.gateway, "_keyed2002", lambda: ["anthropic"])
    from agentic_core.ai import model_roles
    monkeypatch.setattr(model_roles, "admit_provider", lambda *_a, **_k: {"send": True})

    def now():
        return client.get("/api/v1/send-outside").json()
    d = now()
    assert (d["possible"], d["to"], d["header"]) == (True, "anthropic", pm.HEADER) and d["doors"] == pm.tick_doors(), d
    monkeypatch.setattr(g, "in_house_reachable", lambda: True)
    assert now()["possible"] is False
    monkeypatch.setattr(g, "in_house_reachable", lambda: False)
    monkeypatch.setattr(sl, "read_record", lambda: {"ok": False})
    assert now()["possible"] is False
    monkeypatch.setattr(sl, "read_record", lambda: {"ok": True})
    monkeypatch.setattr(mr, "external_allowed", lambda: False)
    d = now()
    assert d["possible"] is False and d["doors"] == [] and d["to"] is None and "turned on" in d["why"], d
    monkeypatch.setattr(mr, "external_allowed", lambda: True)
    assert asyncio.run(pm.possible({"username": "made-up", "child": {}}))["possible"] is False, "a child was told of a send"
    #  what became of one: known to the person who gave it, and to nobody else
    h = mark()
    client.post(DOOR, json={"prompt": PLAIN}, headers=h)
    n = h[pm.HEADER].split()[1]
    got = client.get(f"/api/v1/send-outside/requests/{n}").json()
    assert got == {"known": True, "answered": True, "sent_to": ["anthropic"], "why": None}, got
    assert client.get(f"/api/v1/send-outside/requests/{secrets.token_hex(32)}").json()["known"] is False
    assert client.get("/api/v1/send-outside/requests/no-mark").json()["known"] is False
    assert pm.outcome(n, "somebody-else")["known"] is False
    #  and what is kept of a request once it is answered holds no word of it, no header and no sign-in
    kept = [{s: getattr(a, s) for s in pm.Asked.__slots__} for a in pm._SEEN.values()]
    assert kept and all(k["scope"] is None and k["off"] == [] and k["mark"] == "given" for k in kept), kept[-1]
    assert PLAIN not in repr(kept) and n not in repr(kept)


# ═══ (6) the records ═══
def test_g181m_the_ruling_is_recorded_in_its_own_words_where_the_earlier_ones_are():
    said = ('Should text that people type go to an outside AI only when they tick that request as OK to send?', "Yes, tick each request")
    flat = {f: " ".join((ROOT / f).read_text(encoding="utf-8").split()) for f in (
        "docs/FABLE_DELIVERY_PROMPT.md", "docs/DEPLOYMENT.md", "agentic_core/ai/persons_mark.py", "agentic_core/ai/gateway.py")}
    for f, t in flat.items():
        assert all(s in t for s in said), f
    plan = flat["docs/FABLE_DELIVERY_PROMPT.md"]
    p43 = plan[plan.index("P4.3 ✅"):plan.index("P4.4 ✅")]
    assert "OWNER RULING 2026-12-27" in p43 and all(s in p43 for s in said)
    rows = {r["id"]: r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    assert rows["FU-9752"]["status"] == "done" and "Yes, tick each request" in rows["FU-9752"]["close_note"]
    switch = "AI_ALLOW_" + "EXTERNAL"
    mine = pathlib.Path(__file__).read_text(encoding="utf-8")
    assert switch not in mine and "set" + 'env("AI_ALLOW' not in mine
