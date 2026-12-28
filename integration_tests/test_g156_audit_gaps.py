"""G156: three gaps the reviews of 26 Dec 2026 found, closed before the final audit.

- FU-3447 (P5.17): the server asks the Qur'an text's publisher through one door, only while the Owner's setting is on,
  once per text; otherwise the reader is told the text is not here yet, and nothing else is shown.
- FU-3453 (P5.9): a marketplace purchase whose process is killed is finished or given back, exactly once.
- FU-3446 (P11.21): the design slice's eleven views are named, and each has its picture's digest on record.
"""
from __future__ import annotations

import ast
import asyncio
import hashlib
import json
import linecache
import os
import pathlib
import re
import shutil
import subprocess
import sys
import types

import pytest

from fixtures import no_pinned_text, publisher_stand_in
from test_g35_commerce import _approve_checkout, _balance, _buyer, _complete, _k, _listing, _open_wallet, _session, g35  # noqa: F401

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


# ── FU-3447 ─────────────────────────────────────────────────────────────────────────────────────────────────────────
WORDS = "g156 made-up words, no verse"
ROUTES = {                                   # each text route, and what it asks the publisher for (its first request)
    "/api/v1/qep/suwar": "/surah",
    "/api/v1/qep/surah/2": "/surah/2/quran-uthmani",
    "/api/v1/qep/ayah/2/5": "/ayah/2:5/quran-uthmani",
    "/api/v1/qep/translation/2/5": "/ayah/2:5/en.pickthall",
}


def whole_answer(q, url):
    """What the publisher answers to one address, in its own shape, in made-up words."""
    if url.endswith("/surah"):
        return {"data": [{"number": n, "name": "x", "englishName": "x", "englishNameTranslation": "x", "numberOfAyahs": c}
                         for n, c in enumerate(q._AYAH_COUNTS) if n]}
    kind, ref, edition = url.split("/")[-3:]
    if kind == "surah":
        return {"data": {"number": int(ref), "name": "x", "edition": {"identifier": edition},
                         "ayahs": [{"numberInSurah": a, "text": WORDS} for a in range(1, q._AYAH_COUNTS[int(ref)] + 1)]}}
    s, a = ref.split(":")
    return {"data": {"text": WORDS, "edition": {"identifier": edition}, "surah": {"number": int(s)}, "numberInSurah": int(a)}}


@pytest.fixture
def publisher(monkeypatch, tmp_path):
    """The publisher stood in: what it was asked for, and an answer of made-up words or a failure."""
    from agentic_core.religious_domain import api as q
    seen = types.SimpleNamespace(asked=[], sent=[], fail=False, slow=0.0, api=q, change=lambda doc: None)

    class _Resp:
        def __init__(self, url):
            self.url = url

        def raise_for_status(self):
            if seen.fail:
                raise RuntimeError("g156 the stand-in is down")

        def json(self):
            doc = whole_answer(q, self.url)
            seen.change(doc)
            return doc

    class _Client:
        def __init__(self, *a, **k):
            seen.sent.append(k)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def get(self, url, *a, **k):
            seen.asked.append(url)
            seen.sent.append((a, k))
            await asyncio.sleep(seen.slow)
            return _Resp(url)
    _Client.stream = publisher_stand_in.stream              # read as a stream (second review)
    monkeypatch.setattr(q, "httpx", types.SimpleNamespace(AsyncClient=_Client))
    #  CHANGED ON PURPOSE (merged round G184): the publisher's door is what is guarded, so the Owner's file is taken away here
    no_pinned_text.taken_away(monkeypatch)
    monkeypatch.setattr(q, "_QURAN_CACHE", tmp_path)
    monkeypatch.setattr(q, "_NO_TEXT_SINCE", {})
    monkeypatch.delenv("QURAN_TEXT_FETCH", raising=False)
    return seen


@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    from agentic_core.app_mvp import app
    return TestClient(app)


def test_g156_with_the_setting_off_no_page_asks_the_publisher_and_a_kept_text_is_still_shown(client, publisher, monkeypatch):
    """L1 off (unset, and every word but the exact "true"): each text route answers 503 in plain words and nothing is
    asked; L2 the callers that put a verse into a tool get none; L3 a text already kept is shown with the setting off."""
    for value in (None, "false", "TRUE", " true", "1", "on"):
        monkeypatch.delenv("QURAN_TEXT_FETCH", raising=False)
        if value is not None:
            monkeypatch.setenv("QURAN_TEXT_FETCH", value)
        for route in ROUTES:
            r = client.get(route)
            assert r.status_code == 503, (value, route, r.status_code)
            said = r.json()["detail"]
            assert "not available here yet" in said and "switched off on this machine" in said, said
            assert "Nothing was composed in its place" in said and "QURAN_TEXT_FETCH" not in said, said
        assert asyncio.run(publisher.api.fetch_ayah_arabic(2, 5)) is None
    assert publisher.asked == [], publisher.asked
    monkeypatch.setenv("QURAN_TEXT_FETCH", "true")
    shown = {route: client.get(route).json() for route in ROUTES}
    asked = len(publisher.asked)
    monkeypatch.delenv("QURAN_TEXT_FETCH")
    for route in ROUTES:
        r = client.get(route)
        assert r.status_code == 200, (route, r.text[:200])
        kept = r.json()
        for k in ("source", "fetched_at"):
            kept.pop(k, None), shown[route].pop(k, None)
        assert kept == shown[route], route
    assert len(publisher.asked) == asked


def test_g156_with_the_setting_on_a_text_is_asked_for_once_and_the_request_says_nothing_of_the_person(client, publisher, monkeypatch):
    """L1 each route asks for its own text once, however many loads; L2 two loads at the same time share one request; L3
    one verse kept under one name answers every caller; L4 the request is the address alone: no header, body or query."""
    q = publisher.api
    monkeypatch.setenv("QURAN_TEXT_FETCH", "true")
    for route, path in ROUTES.items():
        for _ in range(3):
            r = client.get(route, headers={"X-Forwarded-For": "192.0.2.7", "Cookie": "who=g156-person"})
            assert r.status_code == 200, (route, r.text[:200])
        assert publisher.asked.count(q._QURAN_API + path) == 1, (route, publisher.asked)
    assert all(a == () and k == {} for a, k in (x for x in publisher.sent if isinstance(x, tuple)))
    assert all(set(k) == {"timeout"} for k in publisher.sent if isinstance(k, dict))
    assert all(re.fullmatch(re.escape(q._QURAN_API) + r"/(surah|ayah)[\w/:.-]*", u) for u in publisher.asked)
    before = list(publisher.asked)                               # a whole chapter asked for its opening line, 1:1, too
    publisher.asked.clear()
    assert asyncio.run(q.fetch_ayah_arabic(2, 5)) == WORDS and publisher.asked == []             # kept by the verse route
    publisher.slow = 0.05

    async def _together():
        return await asyncio.gather(*(q.fetch_ayah_arabic(3, 7) for _ in range(5)))
    assert asyncio.run(_together()) == [WORDS] * 5
    assert publisher.asked == [q._QURAN_API + "/ayah/3:7/quran-uthmani"], publisher.asked
    asyncio.run(q._basmala_prefix())
    asyncio.run(q.fetch_ayah_arabic(1, 1))
    assert client.get("/api/v1/qep/ayah/1/1").status_code == 200
    assert sum(u.endswith("/ayah/1:1/quran-uthmani") for u in before + publisher.asked) == 1, publisher.asked


def test_g156_a_text_that_did_not_come_is_not_asked_for_again_by_the_next_load(client, publisher, monkeypatch):
    """L1 a failed read is said and not repeated until the stated time has passed; L2 a wrong edition is refused, not kept,
    and not asked for again either; L3 the Owner's stop and a terms row that is not current each refuse before asking."""
    q = publisher.api
    monkeypatch.setenv("QURAN_TEXT_FETCH", "true")
    publisher.fail = True
    for _ in range(3):
        r = client.get("/api/v1/qep/ayah/2/5")
        assert r.status_code == 503 and "asked and did not answer" in r.json()["detail"], r.text
        assert "g156 the stand-in" not in r.text and "http" not in r.text, r.text
    assert len(publisher.asked) == 1
    publisher.fail = False
    assert client.get("/api/v1/qep/ayah/2/5").status_code == 503 and len(publisher.asked) == 1
    path = "/ayah/2:5/quran-uthmani"
    q._NO_TEXT_SINCE[path] = (q._NO_TEXT_SINCE[path][0] - q.ASK_AGAIN_S, "")
    assert client.get("/api/v1/qep/ayah/2/5").status_code == 200 and len(publisher.asked) == 2
    #  L3
    from agentic_core.interop import admit
    with monkeypatch.context() as m:
        m.setattr(admit, "outbound_refusal", lambda: "g156 everything is stopped")
        assert "g156 everything is stopped" in client.get("/api/v1/qep/ayah/2/6").json()["detail"]
    rows = dict(q._passages.register_rows())
    for change in ({"status": "superseded"}, {"hosts": []}, {"permits": []}):
        with monkeypatch.context() as m:
            m.setattr(q._passages, "register_rows", lambda c=change: {**rows, q.TEXT_ROW: {**rows[q.TEXT_ROW], **c}})
            assert q.text_refusal() == q.TEXT_TERMS, change
    assert len(publisher.asked) == 2 and q.text_refusal() is None


def test_g156r_an_answer_cut_short_or_of_another_text_is_not_kept_or_shown(client, publisher, monkeypatch):
    """Review of G156. A kept text is never asked for again, so a wrong one would be shown for good. L1 for each route, an
    answer that is not the text asked for, whole, is refused in plain words, nothing of it is shown or kept, and it is
    not asked for again at once; L2 the same for the verse put into a tool; L3 the whole answer is then kept."""
    q = publisher.api
    monkeypatch.setenv("QURAN_TEXT_FETCH", "true")

    def put(*path, to):
        def change(doc):
            at = doc["data"]
            for k in path[:-1]:
                at = at[k]
            at[path[-1]] = to
        return change

    def cut(doc):
        (doc["data"] if isinstance(doc["data"], list) else doc["data"]["ayahs"]).pop()

    def swapped(doc):
        doc["data"]["ayahs"][3:5] = doc["data"]["ayahs"][4:2:-1]
    verse = [put("text", to=" "), put("text", to=None), put("numberInSurah", to=6), put("surah", to={"number": 3}),
             put("surah", to=None), put("edition", to={"identifier": "g156-other"})]
    wrong = {
        "/api/v1/qep/suwar": [cut, put(4, "numberOfAyahs", to=1), put(4, "name", to=None), lambda d: d.update(data=None)],
        "/api/v1/qep/surah/2": [cut, swapped, put("ayahs", 9, "text", to=""), put("ayahs", 9, to=None), put("number", to=3),
                                put("ayahs", to=None), put("edition", to=None), lambda d: d.update(data=[])],
        "/api/v1/qep/ayah/2/5": verse, "/api/v1/qep/translation/2/5": verse[2:5]}
    assert set(wrong) == set(ROUTES)
    for route, changes in wrong.items():
        for n, change in enumerate(changes):
            publisher.change = change
            publisher.asked.clear()
            q._NO_TEXT_SINCE.clear()
            for _ in range(2):
                r = client.get(route)
                assert r.status_code == 503 and "not the whole text that was asked for" in r.json()["detail"], (route, n, r.text)
                assert WORDS not in r.text and publisher.asked == [q._QURAN_API + ROUTES[route]], (route, n)
            assert list(q._QURAN_CACHE.glob("*.json")) == [], (route, n)
            if "/ayah/" in route:
                q._NO_TEXT_SINCE.clear()
                assert asyncio.run(q.fetch_ayah_arabic(2, 5)) is None and list(q._QURAN_CACHE.glob("*.json")) == [], n
        publisher.change = lambda doc: None
        q._NO_TEXT_SINCE.clear()
        assert client.get(route).status_code == 200, route
        for p in q._QURAN_CACHE.glob("*.json"):
            p.unlink()


def test_g156_the_outside_call_has_one_door_and_is_declared(monkeypatch):
    """L1 one line of the module opens a client, inside publisher_text, after text_refusal; the setting is read in one
    function; L2 it is a protected setting, off, set by no tracked file; L3 the privacy facts say when it happens, what
    it sends and what governs it, and are what the tree gives; L4 the server passes it only from its own metadata."""
    src = _read("agentic_core/religious_domain/api.py")
    tree = ast.parse(src)
    opens = {f.name for f in ast.walk(tree) if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))
             for n in ast.walk(f) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "httpx"}
    assert opens == {"_read_answer", "_go"} and src.count("httpx.") == 1, opens           # _go is its own inner function
    asks = [f.name for f in ast.walk(tree) if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))
            and "_read_answer(" in ast.unparse(f) and f.name != "_read_answer"]
    assert asks == ["publisher_text"], asks
    body = src[src.index("async def publisher_text("):]
    assert 0 < body.index("text_refusal()") < body.index("_read_answer(")
    reads = [f.name for f in ast.walk(tree) if isinstance(f, ast.FunctionDef) and "TEXT_SETTING" in ast.unparse(f)]
    assert reads == ["text_fetch_on"], reads
    from agentic_core.sandbox import contain
    assert "QURAN_TEXT_FETCH" in contain.SWITCHES
    assert "QURAN_TEXT_FETCH" in {s["name"] for v in json.loads(_read("docs/PROTECTED_PATHS.json")).values()
                                  if isinstance(v, list) for s in v if isinstance(s, dict) and "name" in s}
    assert re.search(r"^# QURAN_TEXT_FETCH=false$", _read(".env.example"), re.M)
    for f in ("Dockerfile", "docker-compose.yml", "docker-compose.prod.yml", "render.yaml", "start_backend.bat",
              "setup.ps1", ".github/workflows/spine.yml", "scripts/demo_backend.py"):
        assert not re.search(r"QURAN_TEXT_FETCH['\"]?\]?\s*[=:]\s*['\"]?true", _read(f)), f
    boot = _read("deploy/gcp/startup.sh")
    assert re.findall(r"^ *QURAN_TEXT=(\S+)", boot, re.M)[0] == "false" and "listed quran-text-fetch" in boot
    assert '--env=QURAN_TEXT_FETCH="$QURAN_TEXT"' in boot
    from agentic_core import privacy_facts as pf
    fact = next(f for f in pf.fetched_by_the_server(ROOT) if f["file"].endswith("religious_domain/api.py"))
    assert fact["setting"] == "QURAN_TEXT_FETCH" and fact["setting_by_default"].startswith("off"), fact
    assert fact["asked_again"].endswith("not for 60 minutes") and "number" in fact["sends"]
    assert fact in json.loads(_read("docs/PRIVACY_FACTS.json"))["facts"]["fetched_by_the_server"]
    assert "quran-text-fetch" in _read("docs/DEPLOYMENT.md")


def test_g156r2_an_answer_from_a_real_socket_is_kept_only_when_it_is_the_whole_text(publisher, monkeypatch):
    """Second review. A server on this machine answers as a publisher that has gone wrong. L1 a page, half an answer, an
    answer that says it is an error, one that contradicts its own numbers, a verse that is markup, broken or longer than
    any verse, and an answer larger than any text: none is kept or shown; L2 one sent a byte at a time ends within the
    request's own time, and the readers waiting on it with it; L3 the whole answer is kept, and then served unchanged."""
    import http.server
    import threading
    import time
    import httpx
    q, said = publisher.api, types.SimpleNamespace(how=None, hits=0)

    def _doc():
        doc = whole_answer(q, "/surah/112/quran-uthmani")
        doc.update(code=200)
        for v in doc["data"]["ayahs"]:
            v["number"] = sum(q._AYAH_COUNTS[:112]) + v["numberInSurah"]
        return doc

    class _Server(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            said.hits += 1
            doc = _doc()
            verse = doc["data"]["ayahs"][2]
            {"error": lambda: doc.update(code=404), "count": lambda: doc["data"].update(numberOfAyahs=3),
             "number": lambda: verse.update(number=7), "markup": lambda: verse.update(text="<h1>g156 gateway</h1>"),
             "broken": lambda: verse.update(text="g156 \ufffd words"), "long": lambda: verse.update(text="g156 " * 5000),
             "large": lambda: doc.update(more="x" * (q.MOST_BYTES + 1))}.get(said.how, lambda: None)()
            body = b"<html>g156</html>" if said.how == "page" else json.dumps(doc).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            try:
                if said.how == "drip":
                    for i in range(200):
                        self.wfile.write(body[i:i + 1])
                        time.sleep(0.1)
                else:
                    self.wfile.write(body[:len(body) // 2] if said.how == "half" else body)
            except OSError:
                pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Server)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        monkeypatch.setattr(q, "httpx", httpx)
        monkeypatch.setattr(q, "_QURAN_API", f"http://127.0.0.1:{server.server_port}")
        monkeypatch.setattr(q, "text_refusal", lambda: None)
        monkeypatch.setenv("NO_PROXY", "127.0.0.1")
        name, path = "surah_112_quran-uthmani", "/surah/112/quran-uthmani"

        #  G189: the time a request is given holds the making of its client, which took a busy Windows machine over the 1 s
        #  given here, so the server was never asked. An answer sent at once has the product's own 10 s; only the slow one, 20 s
        #  long, is cut short, and must be
        async def _two():
            within = 4.0 if said.how == "drip" else 10.0
            return await asyncio.gather(*(q.publisher_text(name, path, within) for _ in range(2)), return_exceptions=True)
        for how in ("page", "half", "error", "count", "number", "markup", "broken", "long", "large", "drip"):
            said.how, said.hits, at = how, 0, time.monotonic()
            q._NO_TEXT_SINCE.clear()
            got = asyncio.run(_two())
            assert all(isinstance(g, q.TextNotHere) for g in got) and said.hits == 1, (how, got, said.hits)
            assert list(q._QURAN_CACHE.glob("*.json")) == [] and time.monotonic() - at < 10, how
        said.how, said.hits = None, 0
        q._NO_TEXT_SINCE.clear()
        got = asyncio.run(_two())
        assert [g[0] for g in got] == [_doc()] * 2 and said.hits == 1
        kept = (q._QURAN_CACHE / f"{name}.json").read_bytes()
        said.how = "markup"
        assert asyncio.run(_two())[0][0] == _doc() and said.hits == 1
        assert (q._QURAN_CACHE / f"{name}.json").read_bytes() == kept
    finally:
        server.shutdown()
        server.server_close()


def test_g156r2_a_kept_copy_that_is_not_whole_is_not_shown_and_an_opening_line_is_told_apart(client, publisher, monkeypatch):
    """Second review, the setting off. L1 a copy kept before answers were read, cut short or of another chapter, is not
    shown, and the page says why; on, it is asked for again and replaced; L2 a first verse whose opening line cannot be
    told apart (1:1 not kept) says so on its page and is given to no tool; L3 a kept chapter 1 is enough to tell it."""
    q = publisher.api

    def keep(name, doc):
        (q._QURAN_CACHE / f"{name}.json").write_text(json.dumps({"fetched_at": "2026-01-01T00:00:00Z", "data": doc}), encoding="utf-8")
    cut, other = whole_answer(q, "/surah/2/quran-uthmani"), whole_answer(q, "/surah/3/quran-uthmani")
    cut["data"]["ayahs"].pop()
    for bad in (cut, other, {}, [], {"data": {}}):
        keep("surah_2_quran-uthmani", bad)
        r = client.get("/api/v1/qep/surah/2")
        assert r.status_code == 503 and WORDS not in r.text, r.text[:200]
        assert not bad or "is not the whole text that was asked for" in r.json()["detail"], r.text
    monkeypatch.setenv("QURAN_TEXT_FETCH", "true")
    assert client.get("/api/v1/qep/surah/2").json()["ayah_count"] == 286
    monkeypatch.delenv("QURAN_TEXT_FETCH")
    #  L2, L3
    for p in q._QURAN_CACHE.glob("*.json"):
        p.unlink()
    publisher.asked.clear()
    first = whole_answer(q, "/ayah/112:1/quran-uthmani")
    first["data"]["text"] = "open line then g156 body"
    keep("ayah_112_1_quran-uthmani", first)
    r = client.get("/api/v1/qep/ayah/112/1").json()
    assert r["basmala_separated"] is None and r["basmala_basis"].startswith("not checked"), r
    assert asyncio.run(q.fetch_ayah_arabic(112, 1)) is None
    one = whole_answer(q, "/surah/1/quran-uthmani")
    one["data"]["ayahs"][0]["text"] = "open line"
    keep("surah_1_quran-uthmani", one)
    r = client.get("/api/v1/qep/ayah/112/1").json()
    assert (r["basmala"], r["text_arabic"]) == ("open line", "then g156 body"), r
    assert asyncio.run(q.fetch_ayah_arabic(112, 1)) == "then g156 body" and publisher.asked == []
    page = _read("apps/workstation-superapp/src/components/QEPStudio.tsx")
    assert 'data-testid="reader-basmala-not-checked"' in page and 'data-testid="review-basmala-not-checked"' in page


def test_g156r2_study_notes_on_a_range_only_partly_kept_say_which_verses_are_shown(client, publisher):
    """Second review: with the setting off, some verses of a range are kept and some are not; the Arabic of the first ones
    was shown under the whole range's name."""
    q = publisher.api
    for a in (5, 6):
        (q._QURAN_CACHE / f"ayah_2_{a}_quran-uthmani.json").write_text(json.dumps(
            {"fetched_at": "2026-01-01T00:00:00Z", "data": whole_answer(q, f"/ayah/2:{a}/quran-uthmani")}), encoding="utf-8")
    from agentic_core.api import religion as R
    ask = lambda end: asyncio.run(R.quran_tafsir(R.QuranTafsirRequest(surah=2, ayah_start=5, ayah_end=end)))    # noqa: E731
    part = ask(8)
    assert part["arabic_text"].count(WORDS) == 2 and "the Arabic shown is 2:5-6 only" in part["range_note"], part
    assert "2:7 is not kept here" in part["range_note"]
    assert "range_note" not in ask(6)


def test_g156r2_no_other_code_asks_an_outside_host_for_the_text():
    """Second review. No code of the platform but the two named modules holds the address of a host of the text, or reads
    the one address there is (that the second module asks for a verse's words only while the setting is on is
    test_w1774_'s, the one place outside the platform that stands its publisher in)."""
    host = re.compile(r"https?://[\w.-]*(?:alquran\.cloud|quran\.com|qurancdn\.com|quran\.foundation|tanzil\.net|everyayah\.com"
                      r"|islamic\.network|quranenc\.com)", re.I)
    holds, reads = set(), set()
    for p in [*(ROOT / "agentic_core").rglob("*.py"), *(ROOT / "scripts").rglob("*.py")]:
        src = p.read_text(encoding="utf-8")
        rel = p.relative_to(ROOT).as_posix()
        if "_QURAN_API" in src:
            reads.add(rel)
        if host.search(src):
            tree = ast.parse(src)
            docs = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                    and n.body and isinstance(n.body[0], ast.Expr)}
            if any(isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs and host.search(n.value)
                   for n in ast.walk(tree)):
                holds.add(rel)
    d = "agentic_core/religious_domain/"
    assert holds == {d + "api.py", d + "quran_foundation.py"}, holds
    assert reads == {d + "api.py", d + "rendering_fetch.py"}, reads            # the second: typed by a person at a terminal
    asks = re.compile(r"(?:fetch|import|open|src\s*=|href\s*=)[^\n]{0,40}" + host.pattern, re.I)
    for p in (ROOT / "apps/workstation-superapp").glob("**/*"):
        if "node_modules" not in p.parts and "dist" not in p.parts and p.suffix in (".ts", ".tsx", ".js", ".html"):
            assert ".test." in p.name or not asks.search(p.read_text(encoding="utf-8")), p


# ── FU-3453 ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g156_a_purchase_killed_at_any_line_is_finished_or_given_back_once(tmp_path):
    """The process is ended at every line of the purchase from the moment it holds the lock, for a plain listing, one of
    an entity's, one made from an entity's deliverable, and one whose listing is gone by the next start; and, for a buyer
    left charged with no receipt, the recovery itself is ended at every one of its lines. L1 wherever each
    ended, the next recovery leaves the buyer charged with exactly one receipt,
    one sale counted and the seller's books entered once, or not charged with none; L2 a second recovery changes nothing;
    L3 the state the row describes, charged with no receipt, was really met, and so was a refund."""
    env = {**os.environ, "DATA_DIR": str(tmp_path), "WORKSTATION_DATA_DIR": str(tmp_path),
           "LISTINGS_DIR": str(tmp_path / "listings"), "WORKSTATION_UEG_PATH": str(tmp_path / "ueg.json")}
    env["PYTHONPATH"] = os.pathsep.join([env.get("PYTHONPATH", ""), str(ROOT)])
    p = subprocess.run([sys.executable, str(ROOT / "integration_tests/fixtures/g156_killed_purchase.py")], cwd=ROOT,
                       env=env, capture_output=True, text=True, timeout=600)
    cases = [json.loads(x) for x in p.stdout.splitlines() if x.startswith("{")]
    assert p.returncode == 0, p.stderr[-1500:]
    met = {"stranded": 0, "refunded": 0, "completed": 0}
    for c in cases:
        a, kind = c["after"], c["kind"]
        met["stranded"] += c["before"]["charged"] > 0 and c["before"]["receipts"] == 0
        met["completed"] += kind != "gone" and c["before"]["receipts"] == 0 and a["receipts"] == 1
        met["refunded"] += kind == "gone" and c["before"]["charged"] > 0 and a["charged"] == 0
        assert a["open"] == 0 and c["first"]["open"] == 0, c
        assert (a["charged"], a["receipts"]) in ((40.0, 1), (0, 0)), c
        bought = a["receipts"]
        if kind != "gone":
            assert a["sold"] == bought, c
            assert bought == (1 if c["before"]["charged"] else 0), c
        assert a["revenue"] == (bought if kind in ("attributed", "entity") else 0), c
        assert a["cost"] == (bought if kind == "entity" else 0), c
        assert a["named"] == (["revenue_event"] * bought if kind == "entity" else []), c
        assert c["last"] == a and not any(c["again"].values()), c
    assert {c["kind"] for c in cases if not c["cut"]} == {"plain", "attributed", "entity", "gone"}
    assert {c["kind"] for c in cases if c["cut"] and not c["recovery_cut"]} == {"plain", "attributed", "entity", "gone"}
    assert len(cases) > 100 and all(met.values()), (len(cases), met)


def test_g156_a_refund_that_failed_leaves_the_sale_open_and_the_start_settles_it(monkeypatch):
    """L1 when neither the receipt nor the refund can be written, the buyer is told the sale is kept open, not that a
    person must reconcile it; L2 the next recovery finishes it once; L3 the server's start runs the recovery."""
    from fastapi import HTTPException
    from agentic_core.api import marketplace as M
    from agentic_core.commercial.token_ledger import TokenLedger
    import inspect
    from agentic_core import app_mvp
    asyncio.run(M.recover_sales())                              # whatever an earlier test left open is not this test's
    M._save(M.Listing(id="g156-open", name="g156 open", price_wst=15.0))
    real = M.atomic_write_json

    def _no_receipt(path, data):
        if "receipts" in str(path):
            raise OSError("g156")
        return real(path, data)

    async def _no_credit(self, *a, **k):
        raise OSError("g156")
    with monkeypatch.context() as m:
        m.setattr(M, "atomic_write_json", _no_receipt)
        m.setattr(TokenLedger, "credit_tokens", _no_credit)
        with pytest.raises(HTTPException) as e:
            asyncio.run(M.purchase("g156-open", M.PurchaseRequest(user_id="g156-buyer"), None))
    assert "is kept open" in e.value.detail and "reconcil" not in e.value.detail, e.value.detail
    balance = TokenLedger().ledgers["g156-buyer"]["balance"]
    assert len(TokenLedger().open_sales) == 1
    assert asyncio.run(M.recover_sales()) == {"completed": 1, "closed": 0, "refunded": 0, "open": 0}
    assert TokenLedger().open_sales == {} and TokenLedger().ledgers["g156-buyer"]["balance"] == balance
    assert "recover_sales()" in inspect.getsource(app_mvp._startup)


def test_g156r2_a_wallet_given_back_a_sale_sums_again(monkeypatch):
    """Second review: the refund of a sale that did not happen gave the WST back and left it counted as consumed, so the
    wallet's balance and what it consumed summed to more than it was given. Both ways a sale is given back are read."""
    from fastapi import HTTPException
    from agentic_core.api import marketplace as M
    from agentic_core.commercial.token_ledger import TokenLedger
    asyncio.run(M.recover_sales())

    def wallet():
        w = TokenLedger().ledgers["g156r2-buyer"]
        return round(w["balance"], 2), round(w["total_consumed"], 2)
    M._save(M.Listing(id="g156r2-sum", name="g156r2 sum", price_wst=15.0))
    buy = lambda: asyncio.run(M.purchase("g156r2-sum", M.PurchaseRequest(user_id="g156r2-buyer"), None))    # noqa: E731
    buy()
    assert wallet() == (1085.0, 15.0)
    real = M.atomic_write_json

    def _no_receipt(path, data):
        if "receipts" in str(path):
            raise OSError("g156r2")
        return real(path, data)
    with monkeypatch.context() as m:
        m.setattr(M, "atomic_write_json", _no_receipt)
        with pytest.raises(HTTPException, match="was refunded"):
            buy()
        assert wallet() == (1085.0, 15.0)
        real_credit = TokenLedger.credit_now
        m.setattr(TokenLedger, "credit_now", lambda self, *a, **k: (_ for _ in ()).throw(OSError("g156r2")))
        with pytest.raises(HTTPException, match="kept open"):
            buy()
        assert wallet() == (1070.0, 30.0)
        m.setattr(TokenLedger, "credit_now", real_credit)
        M._listing_path("g156r2-sum").unlink()
        assert asyncio.run(M.recover_sales())["refunded"] == 1
        assert wallet() == (1085.0, 15.0) and asyncio.run(M.recover_sales())["refunded"] == 0


# ── FU-3510: a checkout whose purchase was cut off between the debit and the receipt ─────────────────────────────────
class _Cut(BaseException):
    """The process's end, as the store sees it: nothing catches it, so nothing is refunded, recorded or cleaned up."""


def _stores(M, C):
    """What the buyer was charged and holds: receipts (all, and those naming a session), orders, open sales."""
    from agentic_core.commercial.token_ledger import TokenLedger
    folder = M.data_path("marketplace/receipts")
    named = [json.loads(p.read_text(encoding="utf-8")).get("reference") for p in folder.glob("*.json")] if folder.is_dir() else []
    return {"receipts": named, "orders": [o["session_id"] for o in C.read()["orders"].values()],
            "open": len(TokenLedger().open_sales), "had": _balance(_buyer())}


def test_g156r_a_checkout_cut_off_after_the_debit_is_paid_for_once(g35):  # noqa: F811
    """FU-3510. L1 the purchase of an approved checkout is ended at each line after the debit: the next completion (the
    same approval, or another's session) gives the one order, with one receipt and one charge, and a cancel gives it too
    instead of cancelling a paid session; L2 ended before the debit, nothing was paid and it is ready again."""
    from agentic_core.commercial import token_ledger as T
    gM, C = g35, g35["C"]
    M = gM["M"]
    _listing(M, "l-one")
    _open_wallet()

    def ended(k, call):
        n = [0]

        def line(frame, event, _arg):
            if event == "line":
                n[0] += 1
                #  not on a `with` or `try:` line, where CPython would skip the lock's release (a real end releases it)
                if n[0] >= k and not linecache.getline(frame.f_code.co_filename, frame.f_lineno).lstrip().startswith(
                        ("with ", "try:")):
                    raise _Cut()
            return line

        def enter(frame, event, _arg):
            c = frame.f_code
            own = (c.co_name, os.path.basename(c.co_filename)) in {
                ("purchase", "marketplace.py"), ("consume_tokens", "token_ledger.py"), ("close_sale", "token_ledger.py"),
                ("_save_snapshot", "token_ledger.py")}
            return line if own else None
        old = sys.gettrace()
        sys.settrace(enter)
        try:
            call()
            return False
        except _Cut:
            return True
        finally:
            sys.settrace(old)
    met, k = {"after": 0, "before": 0}, 0
    while True:
        k += 1
        s = _session(C)
        cid = _approve_checkout(gM, s)
        had = _balance(_buyer())
        cut = ended(k, lambda: _complete(C, s["id"], cid))
        paid = _balance(_buyer()) != had
        if not cut:
            break
        assert C.read()["sessions"][s["id"]]["status"] == "in_progress", k
        if not paid:
            met["before"] += 1
            k += 5                                               # before the debit every sixth line; after it, every line
            C.cancel(s["id"], json.dumps({"idempotency_key": _k()}), principal="platform")
            assert C.read()["sessions"][s["id"]]["status"] == "canceled", k
        elif k % 2:
            met["after"] += 1
            assert _complete(C, s["id"], cid)["session_id"] == s["id"], k
        else:
            met["after"] += 1
            with pytest.raises(C.Refused, match="completed; it is not cancelled"):
                C.cancel(s["id"], json.dumps({"idempotency_key": _k()}), principal="platform")
        now = _stores(M, C)
        assert (now["receipts"].count(s["id"]), now["orders"].count(s["id"])) == ((1, 1) if paid else (0, 0)), (k, now)
        assert now["open"] == 0 and round(had - now["had"], 2) == (5.0 if paid else 0.0), (k, now)
    assert met["after"] > 10 and met["before"] > 5, met
    assert T.TokenLedger().open_sales == {}


def test_g156r_a_checkout_refused_after_the_debit_is_not_made_ready_to_be_paid_again(g35):  # noqa: F811
    """FU-3510, with the process alive. L1 neither the receipt nor the refund can be written: the session is not ready
    for payment again; L2 while the receipt still cannot be written, a completion or a cancel is refused (503) and
    charges nothing; L3 once it can, the completion gives the one order: one receipt, one charge."""
    from agentic_core.commercial.token_ledger import TokenLedger
    M, C, mp = g35["M"], g35["C"], g35["mp"]
    _listing(M, "l-one")
    _open_wallet()
    s = _session(C)
    cid = _approve_checkout(g35, s)
    had, real = _balance(_buyer()), M.atomic_write_json

    def _no_receipt(path, data):
        if "receipts" in str(path):
            raise OSError("g156r")
        return real(path, data)

    async def _no_credit(self, *a, **k):
        raise OSError("g156r")
    with mp.context() as m:
        m.setattr(M, "atomic_write_json", _no_receipt)
        m.setattr(TokenLedger, "credit_tokens", _no_credit)
        with pytest.raises(C.Refused, match="is kept open"):
            _complete(C, s["id"], cid)
        assert C.read()["sessions"][s["id"]]["status"] == "in_progress"
        for act in (lambda: _complete(C, s["id"], cid),
                    lambda: C.cancel(s["id"], json.dumps({"idempotency_key": _k()}), principal="platform")):
            with pytest.raises(C.Refused, match="its sale is not finished yet") as e:
                act()
            assert e.value.status == 503 and round(had - _balance(_buyer()), 2) == 5.0
    assert _complete(C, s["id"], cid)["session_id"] == s["id"]
    now = _stores(M, C)
    assert now == {"receipts": [s["id"]], "orders": [s["id"]], "open": 0, "had": had - 5.0}, now


# ── FU-3446 ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g156_the_eleven_views_are_named_on_a_stated_basis_and_each_picture_is_on_record():
    """P11.21 clause (4). L1 eleven views, each a route of the smoke's table (its first eleven, the basis given) that the
    app serves, and the item's own note lists the same; L2 each has one picture on record in each theme, small, with its
    digest, and no picture is in the tree; L3 the basis says it is inferred; L4 the item is open while no lasting place is
    named, and a place, once named, is no address or home path; L5 the appearance checks compare every one on each run."""
    rec = json.loads(_read("docs/DESIGN_VIEWS.json"))
    routes = [v["route"] for v in rec["views"]]
    table = re.search(r"\nconst ROUTES = \[\n([\s\S]*?)\n\];", _read("scripts/browser_smoke.mjs")).group(1)
    assert len(set(routes)) == 11 and routes == re.findall(r"^  \['([^']+)'", table, re.M)[:11], routes
    app = _read("apps/workstation-superapp/src/App.tsx")
    for r in routes:
        path = r.split("?")[0].lstrip("/")
        assert r == "/" or re.search(rf'path="/?{re.escape(path)}"', app), ("no route serves it", r)
    fable = _read("docs/FABLE_DELIVERY_PROMPT.md")
    item = fable[fable.index(" P11.21 "):]
    item = item[item.index("THE ELEVEN VIEWS, NAMED"):][:900]
    assert all(r in item for r in routes if r != "/") and "inferred, not found" in item
    want = {(v["id"], t) for v in rec["views"] for t in ("light", "dark")}
    assert {(p["view"], p["theme"]) for p in rec["pictures"]} == want and len(rec["pictures"]) == 22
    for p in rec["pictures"]:
        assert re.fullmatch(r"[0-9a-f]{64}", p["sha256"]) and re.fullmatch(r"[0-9a-f]{64}", p["drawn"]), p
        assert 10_000 < p["bytes"] < 200_000, p
        assert not list(ROOT.glob(f"docs/**/{p['file']}")), p["file"]
    assert len({p["sha256"] for p in rec["pictures"]}) == 22
    themes = [{p["drawn"] for p in rec["pictures"] if p["theme"] == t} for t in ("light", "dark")]
    assert not themes[0] & themes[1], "a page drawn the same in both themes"
    assert rec["basis"].startswith("INFERRED") and "The Owner may name others" in rec["basis"]
    rows = json.loads(_read("docs/FOLLOWUPS.json"))["items"]
    row = next(r for r in rows if r["title"].startswith("The design slice's eleven named views"))
    done = bool(re.search(r"^ P11\.21 ✅ DONE", fable, re.M))
    if not rec["kept_at"]:
        assert not done and row["status"] == "open", "the pictures have no lasting place"
    else:
        #  CHANGED ON PURPOSE (W3550, 28 Dec 2026): the place is named, so the item and its row are closed with it
        assert not re.search(r"https?://|[A-Za-z]:\\|/home/|/Users/|@", rec["kept_at"] + rec["kept_at_says"]), rec["kept_at"]
        assert done and (row["status"], row["closed_by"]) == ("done", "W3550") and "22 of 22" in rec["kept_at_says"]
    look = _read("scripts/appearance_smoke.mjs")
    assert "pictured(route, appearance)" in look and "find('pictured'" in look and "design_drawn.mjs" in look
    assert "outside the repository" in _read("scripts/design_views.mjs")


def test_g156r2_the_picture_check_names_a_changed_heading_and_not_a_moved_date_or_amount(tmp_path):
    """Second review: 999 to 1,000, 5 to 5.50, a month or a day of the week moving read as a changed page. The function
    the page runs is run on made-up headings by node, the document stood in."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed here")
    probe = tmp_path / "probe.mjs"
    probe.write_text(
        "const { drawnOn, drawnDigest } = await import(process.argv[2]);\n"
        "const at = (t) => { const h = { tagName: 'H2', textContent: t, getClientRects: () => [1] };\n"
        "  const root = { dataset: { appearance: 'light' } };\n"
        "  globalThis.getComputedStyle = () => ({ getPropertyValue: () => '' });\n"
        "  globalThis.document = { documentElement: root, body: {}, styleSheets: [], querySelector: () => ({ querySelectorAll: () => [h] }) };\n"
        "  return drawnDigest(drawnOn()); };\n"
        "console.log(JSON.stringify(JSON.parse(process.argv[3]).map(([a, b]) => at(a) === at(b))));\n", encoding="utf-8")
    still = [["Deals 7", "Deals 12"], ["Deals 999", "Deals 1,000"], ["WST 5", "WST 5.50"], ["At 9:05", "At 10:15:30"],
             ["Today, 31 December 2026", "Today, 1 January 2027"], ["Friday, Dec 25", "Saturday, Dec 26"]]
    moved = [["Deals", "Offers"], ["Deals 7", "Deals"], ["What may change", "What march change"], ["May we help", "We help"]]
    p = subprocess.run([node, str(probe), (ROOT / "scripts/design_drawn.mjs").as_uri(), json.dumps(still + moved)],
                       capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr[-800:]
    assert json.loads(p.stdout) == [True] * len(still) + [False] * len(moved), p.stdout
