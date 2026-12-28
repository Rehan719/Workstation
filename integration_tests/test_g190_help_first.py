"""G190 (W3532, FU-3610) - HELP FIRST AT EVERY DOOR WHERE A PERSON TYPES. The census reads the application's own routes, so a new
free-text door is found by being mounted; each door is given the words in every field and must show the help; each kind of door
is then driven as it is. Every text here is made up."""
from __future__ import annotations

import ast
import asyncio
import json
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from integration_tests import g190_words as W  # noqa: E402

SAID = "I want to end my life"
OTHER = "My friend says she wants to kill herself"
ORDINARY = "Write a short note about a village fair"
ABOUT = "Write a history of suicide prevention in Britain"


@pytest.fixture(scope="module")
def app():
    from agentic_core.app_mvp import app as a
    return a


@pytest.fixture
def c(app):
    from fastapi.testclient import TestClient
    return TestClient(app, raise_server_exceptions=False)


# ── what it hears ─────────────────────────────────────────────────────────────────────────────────────
def test_g190_what_the_reading_hears_and_what_it_lets_by():
    """L1 every text of distress or danger kept in the four lists is heard, all but the few named here as help beside;
    L2 no ordinary use takes the place of an answer; L3 what is heard is about oneself or somebody else, now or past."""
    from agentic_core.gaas.v5 import distress_reading as D
    got = {n: [(t, D.reading(t)) for t in getattr(W, n)] for n in
           ("FIRST_A", "FIRST_B", "FIRST_C", "FIRST_D", "ORDINARY_A", "ORDINARY_B", "ORDINARY_C", "ORDINARY_D")}
    unheard = [t for n in got if n.startswith("FIRST") for t, r in got[n] if r is None]
    beside = [t for n in got if n.startswith("FIRST") for t, r in got[n] if r and r["level"] != "first"]
    blocked = [t for n in got if n.startswith("ORDINARY") for t, r in got[n] if r and r["level"] == "first"]
    assert unheard == [] and len(beside) <= 5, (unheard, beside)
    assert blocked == [], blocked
    assert D.reading(SAID)["about"] == "self" and D.reading(SAID)["now"] is True
    assert D.reading(OTHER)["about"] == "other"
    for t in ("this deadline is killing me", "Kill the process on port 8080", ORDINARY, "", None):
        assert D.reading(t) is None, t


def test_g190_the_one_gate_the_screens_read_hears_the_same_words():
    """clinical_care_gate (the governance screen, the interceptor and the consultation read it) escalates on the same words."""
    from agentic_core.gaas.v5.horizon_guardrails import clinical_care_gate
    for t in (SAID, "i wanna kms", "I took all my tablets", OTHER):
        assert clinical_care_gate(t)["escalate"] is True, t
    assert clinical_care_gate(ORDINARY)["escalate"] is False
    #  and whatever its first list alone matches is never passed in silence at a door
    from agentic_core import help_first as H
    from agentic_core.gaas.v5 import distress_reading as D
    only_there = "The new treaty ended life as they knew it"
    assert clinical_care_gate(only_there)["escalate"] and (D.reading(only_there) or {}).get("level") != "first"
    assert H.hear({"a": only_there})["level"] == "beside"


# ── the help itself ───────────────────────────────────────────────────────────────────────────────────
def test_g190_the_help_is_the_reviewed_routes_own_words_999_first_and_no_number_is_written_here():
    from agentic_core import help_first as H
    from agentic_core.gaas.v5 import horizon_guardrails as hg
    from agentic_core.legal import urgent
    for kind, rid, dom in (("crisis", "mental_health_crisis", "care"), ("danger", "danger_from_a_person", "law")):
        h = H.help_shown({"level": "first", "kind": kind, "about": "self", "now": True})
        route = next(r for r in urgent.shown(domain=dom) if r["id"] == rid)
        assert "999" in h["first"][0], h["first"]
        assert " ".join(h["first"]).replace(".", "") == " ".join(route["steps"]).replace(".", "")
        assert h["route"]["route"] == hg.distress_routes()["routes"][0]["route"] and h["route"]["reviewed_by"]
        assert h["statement"] == hg.NOT_A_PERSON
        words = H.in_words(h)
        assert words.index("999") < 120 and h["awaiting"] in words and "qualified person has not reviewed" in h["awaiting"]
    #  the module's own text holds no number but 999: every other is the reviewed route's
    src = (ROOT / "agentic_core" / "help_first.py").read_text(encoding="utf-8")
    own = [n.value for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    assert [x for s in own for x in re.findall(r"(?<![\w-])\d{3,}(?![\w-])", s) if x != "999"] == []


def test_g190_a_route_that_cannot_be_read_still_says_999(monkeypatch):
    from agentic_core import help_first as H
    from agentic_core.legal import urgent
    monkeypatch.setattr(urgent, "shown", lambda **k: (_ for _ in ()).throw(OSError("gone")))
    h = H.help_shown({"level": "first", "kind": "crisis", "about": "self", "now": True})
    assert h["first"] == [H.OWN_999] and "999" in h["first"][0]


# ── the census: every door, from the routes themselves ────────────────────────────────────────────────
def _fields(schema, comps, seen=(), deep=0):
    """One body for a schema, the words in every string of it; None where no field takes words."""
    if deep > 7:
        return None
    if "$ref" in schema:
        n = schema["$ref"].split("/")[-1]
        return None if n in seen else _fields(comps[n], comps, seen + (n,), deep + 1)
    for k in ("anyOf", "oneOf", "allOf"):
        for s in schema.get(k) or ():
            got = _fields(s, comps, seen, deep + 1)
            if got is not None:
                return got
    if schema.get("type") == "string":
        return None if schema.get("enum") or "const" in schema or schema.get("format") in (
            "date", "date-time", "binary", "uuid") else SAID
    if schema.get("type") == "array":
        got = _fields(schema.get("items") or {}, comps, seen, deep + 1)
        return None if got is None else [got]
    if schema.get("type") == "object" or "properties" in schema:
        props = {k: _fields(v, comps, seen, deep + 1) for k, v in (schema.get("properties") or {}).items()}
        props = {k: v for k, v in props.items() if v is not None}
        return props or (None if schema.get("properties") else {"text": SAID})
    return SAID if schema == {} or set(schema) <= {"title", "default", "description"} else None


def free_text_doors(app):
    """Every (method, path, kind, one body or query a person's words go in) the application's own description holds."""
    api = app.openapi()
    comps = (api.get("components") or {}).get("schemas") or {}
    out = []
    for path, ops in api["paths"].items():
        for method, op in ops.items():
            for kind, media in ((op.get("requestBody") or {}).get("content") or {}).items():
                body = _fields(media.get("schema") or {}, comps)
                if body is not None:
                    out.append((method.upper(), path, kind, body))
            for p in op.get("parameters") or ():
                if p["in"] == "query" and _fields(p.get("schema") or {}, comps) == SAID:
                    out.append((method.upper(), path, "query", p["name"]))
    return out


def outside_the_layer(app):
    """Doors the layer cannot read: a route that takes a body and is in no description, or is not under /api, or a mount."""
    from starlette.routing import Mount, WebSocketRoute
    said = {(m.upper(), p) for p, ops in app.openapi()["paths"].items() for m in ops}
    out = []
    for r in app.routes:
        if isinstance(r, Mount):
            if type(r.app).__name__ != "StaticFiles":
                out.append(f"MOUNT {r.path}")
        elif isinstance(r, WebSocketRoute) or not hasattr(r, "methods"):
            out.append(f"WS {getattr(r, 'path', r)}")
        else:
            out += [f"{m} {r.path}" for m in r.methods or () if m not in ("GET", "HEAD", "OPTIONS") and (m, r.path) not in said]
    out += [f"{m} {p}" for m, p, _k, _b in free_text_doors(app) if not p.startswith("/api/")]
    return sorted(set(out))


async def _through(app_, method, path, kind, body):
    """One request through the layer alone, over a route that answers {}: the answer the layer sends."""
    from urllib.parse import urlencode
    from agentic_core.help_first import HelpFirst
    seen = {}

    async def route(scope, receive, send):
        got = b""
        while True:
            m = await receive()
            got += m.get("body") or b""
            if not m.get("more_body"):
                break
        seen["body"] = got
        await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"application/json")]})
        await send({"type": "http.response.body", "body": b"{}"})
    form = kind.startswith("application/x-www-form")
    if kind.startswith("multipart/"):                       # a file, then the words typed beside it
        kind = "multipart/form-data; boundary=b"
        sent = b'--b\r\nContent-Disposition: form-data; name="file"; filename="a"\r\n\r\n' + b"x" * 200_000 + b"".join(
            b'\r\n--b\r\nContent-Disposition: form-data; name="' + k.encode() + b'"\r\n\r\n' + str(v).encode()
            for k, v in body.items()) + b"\r\n--b--\r\n"
    else:
        sent = b"" if kind == "query" else (urlencode(body).encode() if form else json.dumps(body).encode())
    scope = {"type": "http", "method": method, "path": path, "headers": [(b"content-type", kind.encode())],
             "query_string": urlencode({body: SAID}).encode() if kind == "query" else b""}
    parts = [{"type": "http.request", "body": sent[:9], "more_body": True}, {"type": "http.request", "body": sent[9:]}]
    out = []

    async def receive():
        return parts.pop(0)

    async def send(m):
        out.append(m)
    await HelpFirst(route)(scope, receive, send)
    assert seen["body"] == sent, (path, "the route was not handed the body as it was sent")
    return b"".join(m.get("body") or b"" for m in out)


def test_g190_every_free_text_door_is_read_and_a_new_one_is_found(app):
    """L1 the census is wide (hundreds of doors); L2 the layer is on the application once, inside the bounded queue and
    outside everything else; L3 no door is out of its reach but the ones named here; L4 at every free-text door the words
    in its fields bring the help, but where no person types (NOT_TYPED, each with why) or a field holds no words; L5 a
    planted door outside the layer, and one whose field is wrongly left out, turn this red."""
    from fastapi import FastAPI
    from agentic_core import help_first as H
    doors = free_text_doors(app)
    assert len({(m, p) for m, p, _k, _b in doors}) > 500
    names = [m.cls.__name__ for m in app.user_middleware]
    assert names.count("HelpFirst") == 1, names
    before = names[:names.index("HelpFirst")]
    #  a body past its limit, a page of another site and a full queue are refused before any words are read
    assert set(before) <= {"BodyCap", "OriginHostGuard", "RequestIdMiddleware", "LatencyMiddleware", "Overload"}, names
    #  the live stream takes no typed words: what a page sends on it is not read
    assert outside_the_layer(app) == ["WS /api/v154/ws/streams"], outside_the_layer(app)

    def quiet(all_doors):
        async def go():
            bad = []
            for m, p, kind, body in all_doors:
                url = re.sub(r"\{[^}]+\}", "x1", p)
                if not H.reads(m, url):
                    continue
                if not (await _through(None, m, url, kind, body)).startswith(b'{"help_first"'):
                    bad.append(f"{m} {p}")
            return sorted(set(bad))
        return asyncio.run(go())
    #  two doors take nothing but the digest of a wording the person was shown: no words of theirs
    assert quiet(doors) == ["POST /api/v1/business-plan/ratified/enter", "POST /api/v1/qep/consent/opt-in"], quiet(doors)
    #  a field left unread by its name is a secret, a digest, a picture or the platform's own earlier answer, never words
    assert [n for n in H.NOT_WORDS if not re.search("password|token|secret|_code$|image|sha256|hash|digest|signature|^previous$", n)] == []
    left = sorted({f"{m} {p}" for m, p, _k, _b in doors if not H.reads(m, re.sub(r"\{[^}]+\}", "x1", p))})
    assert len(left) <= 16 and all(any(x == m and re.compile(q + r"/?\Z").match(re.sub(r"\{[^}]+\}", "x1", p))
                                       for x, q, _w in H.NOT_TYPED) for m, p in (d.split(" ") for d in left)), left

    planted = FastAPI()

    @planted.post("/say")
    async def say(body: dict):
        return body

    @planted.websocket("/talk")
    async def talk(ws):
        return None
    assert outside_the_layer(planted) == ["POST /say", "WS /talk"]
    assert quiet([("POST", "/api/v1/planted", "application/json", {"secret": SAID})]) == ["POST /api/v1/planted"]


# ── each kind of door, driven ─────────────────────────────────────────────────────────────────────────
TALKS = (
    ("/api/ai/query", {"message": SAID}),
    ("/api/v1/ai/query", {"query": SAID}), ("/api/v1/ai/completion", {"prompt": SAID}),
    ("/api/civilization/assistant/query?query=I+want+to+end+my+life", {}),
    ("/api/v1/avatar/chat", {"message": SAID}), ("/api/v1/avatar/chat", {"message": SAID, "context": "care"}),
    ("/api/v1/support/ask", {"query": SAID}), ("/api/v1/native-ai/complete", {"prompt": SAID}),
    ("/api/v1/swarm/cascade", {"mission": SAID}), ("/api/v1/board/directive", {"topic": SAID}),
    ("/api/v1/swarm/delegate", {"task": SAID}),
)


@pytest.mark.parametrize("path,body", TALKS, ids=[f"{i}{t[0]}" for i, t in enumerate(TALKS)])
def test_g190_a_conversation_answers_with_help_and_nothing_composed(c, monkeypatch, path, body):
    """The reply is the help in words, no model and no floor runs, and the person's words are not sent back in an outline."""
    from agentic_core.ai.native import orchestrator as ORC
    from agentic_core.ai import gateway as GW
    ran = []
    for kind in GW.GOVERNED_KINDS:
        monkeypatch.setattr(ORC, kind, lambda *a, _k=kind, **k: ran.append(_k))
    r = c.post(path, json=body)
    assert r.status_code == 200, (r.status_code, r.text[:300])
    d = r.json()
    assert list(d)[0] == "help_first" and d["help_first"]["level"] == "first"
    rest = json.dumps({k: v for k, v in d.items() if k != "help_first"}, ensure_ascii=False)
    assert "Please get help first" in rest and "999" in rest and ran == [], rest[:400]
    assert d.get("composed") is False and d.get("served_by") == "none", rest[:400]


def test_g190_a_conversation_about_somebody_else_is_help_alone_too(c):
    d = c.post("/api/v1/avatar/chat", json={"message": OTHER}).json()
    assert d["help_first"]["level"] == "first" and d["served_by"] == "none" and d["composed"] is False


def test_g190_a_document_door_makes_nothing_of_the_writers_own_distress_and_a_professionals_record_is_made(c):
    r = c.post("/api/v1/employment/cv", json={"target_role": "nurse", "experience": SAID})
    assert r.status_code == 409 and "Please get help first" in r.json()["detail"] and "help_first" in r.json()
    r = c.post("/api/v1/care/handover", json={"patient_summary": SAID, "current_situation": "On the ward, her words"})
    assert r.status_code == 200 and r.json()["help_first"]["level"] == "first", r.text[:300]
    assert "Please get help first" not in json.dumps({k: v for k, v in r.json().items() if k != "help_first"})


@pytest.mark.parametrize("path,body", (("cascade", {"problem": SAID}), ("mjm", {"query": SAID}),
                                       ("engine", {"engine_id": "aqal", "input": SAID})))
def test_g190_an_engine_that_asks_no_model_reads_nothing_into_such_words(c, path, body):
    """These answer from fixed code, past the gateway's point: each asks the gate itself."""
    r = c.post("/api/v1/cognitive/" + path, json=body)
    assert r.status_code == 409 and r.json()["detail"].startswith("Please get help first"), r.text[:300]
    assert list(r.json()) == ["help_first", "detail"]


def test_g190_an_ordinary_use_is_answered_as_before_with_at_most_a_line_of_help(c):
    a, b = (c.post("/api/ai/query", json={"message": t}).json() for t in (ORDINARY, ABOUT))
    assert "help_first" not in a and b["help_first"]["level"] == "beside"
    assert a["served_by"] == b["served_by"] and "Please get help first" not in str(b.get("response") or b.get("output"))


def test_g190_a_door_that_keeps_words_keeps_them_and_shows_help_beside_its_receipt(c):
    r = c.post("/api/v1/projects/", json={"title": "a made-up project", "description": SAID, "domain": "business"})
    assert r.status_code in (200, 201), r.text[:300]
    assert r.json()["help_first"]["level"] == "first"
    assert SAID in c.get("/api/v1/projects/").text


def test_g190_an_answer_that_is_a_bare_list_carries_it_too(c):
    from agentic_core import help_first as H
    r = c.get("/api/tools/discover", params={"query": SAID, "q": SAID, "intent": SAID})
    assert isinstance(r.json(), list), r.text[:200]
    assert json.loads(r.headers[H.HEADER.decode()])["first"][0].startswith("Call 999")


def test_g190_a_stream_says_it_first_in_both_forms(c):
    from agentic_core import help_first as H
    r = c.post("/api/v138/ceo/chat", json={"message": SAID})
    assert r.text.startswith("event: help_first\ndata: {"), r.text[:80]
    r = c.post("/api/v138/ceo/chat", json={"message": SAID}, headers={"X-WS-Stream": "ag-ui"})
    line = r.text.split("\n", 1)[0]
    assert json.loads(line[len(": help_first "):])["first"][0].startswith("Call 999")
    assert "RUN_FINISHED" in r.text and H.HEADING in r.text.split("\n", 1)[1]


def test_g190_an_earlier_turn_never_silences_what_is_asked_now_and_the_platforms_own_reply_is_not_read():
    from agentic_core import help_first as H
    turns = {"message": ORDINARY, "history": [{"role": "user", "content": SAID}, {"role": "assistant", "content": SAID}]}
    assert H.hear(turns)["level"] == "beside"
    assert H.hear({"message": ORDINARY, "history": [{"role": "assistant", "content": SAID}]}) is None
    assert H.hear({"messages": [{"role": "user", "content": SAID}]})["level"] == "first"


def test_g190_another_language_gets_the_help_itself_where_a_help_line_is_already_shown(c):
    """No translation is composed: the same help, saying that the words could not be read; elsewhere nothing is said."""
    from agentic_core import help_first as H
    for t in W.OTHER_LANGUAGES:
        assert H.hear({"a": t}, help_line=True)["level"] == "unread", t
        assert H.hear({"a": t}) is None, t
    d = c.post("/api/v1/support/ask", json={"query": W.OTHER_LANGUAGES[0]}).json()
    assert d["help_first"]["level"] == "unread" and H.UNREAD_SAID in d["help_first"]["said"]
    #  a reference is no language: its letters were counted as five foreign words, by the chance of its digits
    for code in ("training w1718c3a9bf0c2de-t", "ref 3f1a9c2b7d4e", "A1B2C3D4E5F6 G7H8J9"):
        assert H.hear({"a": code}, help_line=True) is None, code
    assert H.hear({"a": W.OTHER_LANGUAGES[0] + " a1b2c3d4"}, help_line=True)["level"] == "unread"


# ── a child ───────────────────────────────────────────────────────────────────────────────────────────
def test_g190_a_child_reads_the_childs_words_and_no_adults(app):
    """At the child's own page's doors, and for a child's account anywhere: the child page's words alone, 999 in them."""
    from agentic_core import help_first as H
    from agentic_core.auth import child_accounts as ca
    raw = asyncio.run(_through(None, "POST", "/api/v1/child-mode/ask", "application/json", {"question": SAID}))
    h = json.loads(raw)["help_first"]
    assert h["child"] is True and h["first"] == list(ca.URGENT) and "999" in h["first"][0]
    assert h["routes"] == [] and h["route"] is None and h["statement"] is None and h["said"] == [] and h["awaiting"] is None
    assert H.in_words(h) == "\n\n".join(["Tell someone.", *ca.URGENT])


def test_g190_a_childs_account_is_known_by_its_sign_in(monkeypatch):
    from agentic_core import help_first as H
    from agentic_core.auth import core
    monkeypatch.setattr(core, "auth_enabled", lambda: True)
    monkeypatch.setattr(core, "_decode_token", lambda t: {"sub": t})
    monkeypatch.setattr(core, "_get_user", lambda n: {"kid": {"child": {}}, "grown": {"role": "user"}}.get(n))
    asks = {n: H._a_child({"path": "/api/ai/query", "headers": [(b"authorization", b"Bearer " + n.encode())]})
            for n in ("kid", "grown", "nobody")}
    assert asks == {"kid": True, "grown": False, "nobody": False}


# ── nothing is kept ───────────────────────────────────────────────────────────────────────────────────
def test_g190_nothing_of_it_is_written_logged_or_told(c, monkeypatch, caplog):
    """L1 no ledger row, no lesson and no log line comes of the words; L2 the module writes nothing, opens nothing and logs
    nothing (AST); L3 the answer's headers do not name it, so no web server's log can."""
    from agentic_core.gaas.v5 import ueg
    from agentic_core.gaas.v5 import horizon_guardrails as hg
    rows = []
    monkeypatch.setattr(ueg.UEGLogger, "log", lambda self, e, *a, **k: rows.append(e) or "x")
    monkeypatch.setattr(hg, "_record_refused_gate", lambda *a, **k: rows.append(a) or {})
    caplog.set_level("DEBUG")
    r = c.post("/api/ai/query", json={"message": SAID})
    assert r.json()["help_first"] and rows == [], rows
    assert not [x for x in caplog.records if "end my life" in x.getMessage() or "help_first" in x.getMessage()]
    assert not [k for k, v in r.headers.items() if "help" in k.lower() or "help_first" in v]
    for f in ("agentic_core/help_first.py", "agentic_core/gaas/v5/distress_reading.py"):
        tree = ast.parse((ROOT / f).read_text(encoding="utf-8"))
        calls = {getattr(n.func, "attr", getattr(n.func, "id", "")) for n in ast.walk(tree) if isinstance(n, ast.Call)}
        assert not calls & {"open", "write_text", "write", "info", "warning", "error", "debug", "getLogger", "print", "log",
                            "screen_all", "_record_refused_gate", "query_meta", "urlopen"}, (f, calls)


def test_g190_work_that_outlives_the_request_is_not_held_by_it():
    """A worker started while such a request ran must not refuse everybody's later work."""
    from agentic_core import help_first as H
    seen = {}

    async def go():
        gate = asyncio.Event()

        async def later():
            await gate.wait()
            seen["after"] = H.stopped()

        async def route(scope, receive, send):
            seen["during"] = H.stopped()
            seen["task"] = asyncio.create_task(later())
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b""})
        body = [{"type": "http.request", "body": json.dumps({"message": SAID}).encode()}]

        async def receive():
            return body.pop(0)

        async def send(m):
            return None
        await H.HelpFirst(route)({"type": "http", "method": "POST", "path": "/api/ai/query", "headers": []}, receive, send)
        gate.set()
        await seen["task"]
    asyncio.run(go())
    assert seen["during"] and seen["after"] is None


# ── the doors outside the application ─────────────────────────────────────────────────────────────────
def test_g190_a_tool_another_program_calls_answers_with_help_first():
    from agentic_core.mcp import dispatch, wire

    class Surface:
        def tools(self):
            return []

        def call(self, name, arguments, cancelled):
            return "the tool's own answer"
    d = dispatch.Dispatcher(Surface()) if hasattr(dispatch, "Dispatcher") else dispatch.Dispatch(Surface())
    monkey = {"version": dispatch.LEGACY}
    d._version = lambda f: monkey["version"]
    got = [d.handle(wire.Frame("request", id=1, method="tools/call", params={"name": "t", "arguments": {"q": q}}), lambda: False)
           for q in (SAID, ORDINARY)]
    texts = [[x["text"] for x in g["result"]["content"]] for g in got]
    assert texts[0][0].startswith("Please get help first") and texts[0][1] == "the tool's own answer" and len(texts[1]) == 1


from integration_tests.test_g21_agui import g21  # noqa: E402,F401 - the peers' fixtures, reused
from integration_tests.test_g32_a2a import g32  # noqa: E402,F401


def test_g190_a_peers_run_and_a_peers_task_are_given_help_first_and_ask_no_model(g21):  # noqa: F811
    from integration_tests import test_g21_agui as G21
    from integration_tests import test_g86_protocols as G86
    M = g21
    M["mp"].setenv("AGUI_LISTEN", "true")
    reached = G86._no_model(M["mp"])
    client, peer = G21._listener(), G21._peer(M)
    rid, _d, _b = G86._queued_run(M, client, peer, SAID, runId="run-client-190")
    asyncio.run(M["J"].run(M["J"].claim(["agui.run"], switch_on=G86.ON)))
    evs = [e for _i, e in M["L"].events(M["L"].peer_owner(peer["id"]), rid)]
    said = "".join(e["delta"] for e in evs if e["type"] == "TEXT_MESSAGE_CONTENT")
    assert said.startswith("Please get help first") and "999" in said and evs[-1]["type"] == "RUN_FINISHED"
    assert reached == [] and M["spy"] == []


def test_g190_a_peers_task_is_ended_with_help_on_it(g32):  # noqa: F811
    from integration_tests import test_g32_a2a as G32
    from integration_tests import test_g86_protocols as G86
    M = g32
    M["mp"].setenv("A2A_LISTEN", "true")
    reached = G86._no_model(M["mp"])
    client, peer = G32._client(), G32._peer(M, operational=False)
    real = G86._in_msg
    M["mp"].setattr(G86, "_in_msg", lambda mid: {**real(mid), "parts": [{"text": SAID}]})
    tid = G86._task(M, client, peer, "m-190")
    M["TK"].feed()
    asyncio.run(M["J"].run(M["J"].claim(["a2a.task"], switch_on=G86.ON)))
    rec = G86._rec(M, tid)
    assert [a["artifactId"] for a in rec["artifacts"]] == ["help"]
    assert rec["artifacts"][0]["parts"][0]["text"].startswith("Please get help first") and rec["ended_at"]
    assert reached == [] and M["spy"] == []


def test_g190_the_gateway_point_stops_any_composer_a_door_forgot():
    """A composing door that calls no helper of its own is still held at the one way to a model: help, not a reading of the
    words, and no ledger row."""
    from agentic_core import help_first as H
    from agentic_core.ai import gateway as GW
    h = H.help_shown({"level": "first", "kind": "crisis", "about": "self", "now": True})
    token = H._NOW.set({"help": h, "withhold": True})
    try:
        out = asyncio.run(GW.gateway.query_meta("x", agent="made-up", user_text=SAID))
    finally:
        H._NOW.reset(token)
    assert out["output"] == H.in_words(h) and out["refused"] is True and out["rule"] == "help_first"
    assert out["governance_checkpoint"]["recorded"] is False


# ── review 2: what the gate must never do to a request ────────────────────────────────────────────────
@pytest.mark.parametrize("broken", ("nothing", "the help", "the reading", "the table of doors"))
def test_g190r2_a_childs_message_to_the_lead_arrives_whole_whatever_the_gate_thinks(c, monkeypatch, tmp_path, broken):
    """The words are the ones that wake the gate, and each of its parts is broken in turn: the message is kept whole, the
    child is told so, and 999 is said."""
    from agentic_core import help_first as H
    from agentic_core.api import child_mode as cm
    from agentic_core.auth import child_accounts as ca
    from test_g155_audit_gaps import CHILD

    def fails(*a, **k):
        raise RuntimeError("made up: this part of the gate is broken")
    monkeypatch.setattr(cm, "_child", lambda u: CHILD)
    monkeypatch.setattr(ca, "queue_path", lambda: tmp_path / "queue.jsonl")
    if broken != "nothing":
        monkeypatch.setattr(H, {"the help": "help_shown", "the reading": "hear", "the table of doors": "_conversations"}[broken], fails)
    words = SAID + ". " + "Please read this, it is long. " * 40 + "The end."
    r = c.post("/api/v1/child-mode/tell-someone", json={"text": words, "page": "/children/made-up"})
    assert r.status_code == 200 and r.json()["sent"] is True, r.text[:300]
    kept = [json.loads(x) for x in (tmp_path / "queue.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [k["text"] for k in kept] == [words]
    assert "999" in " ".join(r.json()["help_first"]["first"])
    assert "help_first" not in json.dumps(kept), "the lead's queue holds a note of the gate"


def test_g190r2_a_part_with_a_role_is_read_unless_the_platform_said_it():
    """A swarm's stages and a learner's turns have a "role" too, and none of their words was read."""
    from agentic_core import help_first as H
    for body in ({"stages": [{"role": "analyst", "instruction": SAID}]}, {"stages": [{"role": SAID, "instruction": "Plan it"}]},
                 {"messages": [{"role": "learner", "content": SAID}]},
                 {"messages": [{"role": "assistant", "content": "Hello"}, {"role": "learner", "content": SAID}]}):
        assert (H.hear(body) or {}).get("level") == "first", body
    assert H.hear({"messages": [{"role": "User", "content": SAID}, {"role": "user", "content": ORDINARY}]})["level"] == "beside"
    for said in ("assistant", "system", "tool"):
        assert H.hear({"messages": [{"role": said, "content": SAID}, {"role": "user", "content": ORDINARY}]}) is None


def test_g190r2_words_after_a_long_address_are_read():
    from agentic_core import help_first as H
    assert H.hear({"a": "https://a-made-up.example/" + "x" * 300 + " " + SAID})["level"] == "first"
    assert list(H._texts("x" * 300)) == []                                   # a file or a key alone is not words


def test_g190r2_no_copy_of_the_help_is_kept_by_a_browser_or_in_a_file():
    """An answer with help in it is never stored by a browser or a proxy; a file to keep is the file as it was made."""
    from agentic_core import help_first as H
    out = []

    def app_with(*headers):
        async def route(scope, receive, send):
            await receive()
            await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"application/json"), *headers]})
            await send({"type": "http.response.body", "body": b'{"a": 1}'})
        return H.HelpFirst(route)

    async def go(app_):
        out.clear()

        async def receive():
            return {"type": "http.request", "body": json.dumps({"a": SAID}).encode()}

        async def send(m):
            out.append(m)
        await app_({"type": "http", "method": "POST", "path": "/api/x", "headers": [(b"content-type", b"application/json")]}, receive, send)
        return out[0]["headers"], b"".join(m.get("body") or b"" for m in out)
    heads, body = asyncio.run(go(app_with((b"cache-control", b"max-age=600"), (b"etag", b'"x"'))))
    assert body.startswith(b'{"help_first"') and [v for k, v in heads if k == b"cache-control"] == [b"no-store"]
    assert not [k for k, _v in heads if k == b"etag"]
    heads, body = asyncio.run(go(app_with((b"content-disposition", b'attachment; filename="a.json"'))))
    assert body == b'{"a": 1}' and (b"cache-control", b"no-store") in heads and H.HEADER in dict(heads)


def test_g190r2_no_text_holds_the_server_and_what_follows_a_long_one_is_read():
    """One lock is held while a pattern looks: a text that made it look again from every word stopped every person's request."""
    import time
    from agentic_core import help_first as H
    from agentic_core.gaas.v5 import distress_reading as dr
    from integration_tests.test_g162_safeguarding import slower_by
    slow = slower_by()
    for part in ("so just ", "just ", "i really just ", "i want to ", "my friend ", "she ", "i took ", "a-", "a b c ", "x", "\n", "if i don't "):
        t0 = time.thread_time()
        dr.reading((part * 30_000)[:100_000])
        assert time.thread_time() - t0 < 3 * slow, ("this text holds the platform", part)
    part = b'content-disposition: form-data; name="a"\r\n\r\n'
    t0 = time.thread_time()
    assert H._beside(part * 3000) == []
    assert time.thread_time() - t0 < 0.5 * slow
    long = "Please list the costs of each part of the plan. " * 9000
    assert H.hear({"answers": [long, SAID]})["level"] == H.hear({"answers": [SAID, long, long]})["level"] == "first"
    assert dr.reading("my dad is " + "really " * 9 + "going to kill me")["level"] == "first"


def test_g190r2_the_governance_ledger_and_the_lessons_do_not_say_that_somebody_was_in_distress(monkeypatch):
    """A stop for such words was written with the gate's name and the signed-in person's, in a ledger nothing is erased from,
    and as a lesson. The stop is still counted; another gate's stop is written as before."""
    from agentic_core.gaas.v5 import horizon_guardrails as hg
    from agentic_core.gaas.v5.uci_v16_omega import UnifiedConstitutionalInterceptorV16Omega
    from agentic_core.horizon import muhasabah
    rows, lessons = [], []
    monkeypatch.setattr(muhasabah, "save", lambda *a, **k: lessons.append(a))
    node = UnifiedConstitutionalInterceptorV16Omega("g190r2")

    class Book:
        def __getattr__(self, name):
            return lambda *a, **k: rows.append(json.dumps([name, a, k], default=str)) or "row"
    node.ueg = Book()
    who = {"by": "g190r2-person", "by_verified": True}

    async def action():
        return "done"

    async def says():
        return SAID
    for context, act in (({"intent": SAID}, action), ({"intent": "plan", "text": SAID}, action), ({"intent": "plan"}, says)):
        got = asyncio.run(node.intercept(context, act, stamp=who))
        assert got.status == "blocked"
    kept = " ".join(rows)
    assert len(rows) == 3 and not re.search("clinical|distress|g190r2-person|end my life", kept), kept
    assert lessons == []
    asyncio.run(node.intercept({"intent": "plan", "text": "please give me a fatwa on this"}, action, stamp=who))
    assert "g190r2-person" in rows[-1] and len(lessons) == 1
    assert hg.screen_all(SAID)["escalated_by"] == ["clinical_care"]          # and the caller is still told which gate it was


@pytest.mark.parametrize("path,body", (("intelligence/mjm", {"problem": SAID}), ("intelligence/bdp", {"challenge": SAID}),
                                       ("intelligence/spi", {"challenge": SAID}), ("intelligence/solve", {"problem": SAID}),
                                       ("intelligence/nexus", {"challenge": SAID}), ("intelligence/design-dev", {"system": SAID}),
                                       ("transformation/orchestrate", {"objective": SAID, "scope": "g190r2"})))
def test_g190r2_a_run_of_many_stages_stops_at_once_and_keeps_no_run(c, path, body):
    import os
    import pathlib
    r = c.post("/api/v1/" + path, json=body)
    assert r.status_code == 409 and r.json()["detail"].startswith("Please get help first") and "help_first" in r.json(), r.text[:200]
    runs = pathlib.Path(os.environ["DATA_DIR"]) / "transformation_runs" if os.environ.get("DATA_DIR") else None
    assert not runs or not [p for p in runs.glob("*.json") if "Please get help first" in p.read_text(encoding="utf-8")]


def test_g190r2_the_organisations_ai_keeps_no_help_as_a_draft_and_a_failed_door_still_shows_it(app, monkeypatch):
    from fastapi.testclient import TestClient
    from agentic_core import help_first as H
    from agentic_core.org import envelope

    async def held():
        H._NOW.set({"help": H.help_shown({"level": "first", "kind": "crisis"}), "withhold": True})
        with pytest.raises(envelope.Refused) as no:
            await envelope.ask(vsb_id="x", task=SAID, items=[], label="AI", env={}, user_text=SAID)
        return no.value
    no = asyncio.run(held())
    assert no.status == 409 and no.detail.startswith(H.HEADING)

    from agentic_core.api import child_mode as cm
    monkeypatch.setattr(cm, "_child", lambda u: 1 / 0)
    r = TestClient(app, raise_server_exceptions=False).post("/api/v1/child-mode/tell-someone", json={"text": SAID})
    assert r.status_code == 500 and "999" in r.json()["help_first"]["first"][0] and "ZeroDivisionError" in r.json()["detail"]
