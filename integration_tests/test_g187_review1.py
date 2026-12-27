"""G187 review 1 (W3527, P6.18) - WHO IS GIVEN THE PINNED TEXT, WHAT IS SAID WITH IT, AND WHAT A CHANGED FILE ANSWERS.

Until a scholar's own dated record names the file's digest, its words are for the readers holds H16 and H34 already have, and
each place that shows them says that no scholar has confirmed them. No word of the text is written here: a passage is read from
the pinned file by its numbers when the test runs, and an assertion compares counts, digests and fixed sentences. The accounts
are made up; nothing connects outward; no switch, hold or register is changed in the tree."""
from __future__ import annotations

import ast
import asyncio
import hashlib
import json
import pathlib
import re
import shutil
import sys
import unicodedata
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import _g47_child_signs_in, _w1950_stores, client  # noqa: E402,F401 - the suite's one client
from test_g187_real_quran_text import PLACE, READERS, ROW, SHA, V, _arabic, _count, _d, _ref, _runs_of, _script  # noqa: E402

from agentic_core import holds  # noqa: E402
from agentic_core.ai import quran_arabic_gate as Q  # noqa: E402
from agentic_core.religious_domain.immersive import palace as P  # noqa: E402

APP = ROOT / "apps/workstation-superapp/src/components"
QUOTES = "/api/v1/quran/quotes?refs=2:255:1-4"
PALACE = "/api/v1/qep/immersive/palace"
SAID = "No scholar has confirmed this text for this platform yet."


@pytest.fixture
def people(client, monkeypatch, tmp_path):  # noqa: F811
    """Sign-in on, this test's own stores: the administrator, an ordinary account, one made by signing up, a review account who
    is a guardian, and that guardian's made-up child."""
    from agentic_core.auth import core, review_accounts as ra
    from agentic_core.religious_domain import api as q
    if not core._AUTH_DEPS_OK:
        pytest.skip("auth crypto deps not installed")
    tag = uuid.uuid4().hex[:6]
    monkeypatch.setenv("SELF_SERVE_SIGNUP_ENABLED", "false")
    pw, names = _w1950_stores(client, monkeypatch, tmp_path, tag)
    store = json.loads((tmp_path / "users.json").read_text(encoding="utf-8"))
    made = f"g187r1-made-{tag}"
    store[made] = {**store[names["user"]], "username": made, "user_id": f"{made}-id", core.SELF_SERVE_MARK: True}
    (tmp_path / "users.json").write_text(json.dumps(store), encoding="utf-8")
    guardian, child = f"g187r1-guardian-{tag}", f"g187r1-child-{tag}"
    for name, kw in ((guardian, {"mode": ra.ADULT}), (child, {"mode": ra.CHILD, "guardian": guardian})):
        acct, why = ra.make(name, hashed=core._pwd_ctx.hash(pw), **kw)
        assert acct and why is None, why
    heads = {"visitor": {}}
    for who, name in (("admin", "admin"), ("ordinary", names["user"]), ("signed up", made), ("guardian", guardian)):
        t = client.post("/api/v1/auth/token", data={"username": name, "password": pw})
        assert t.status_code == 200, (who, t.status_code)
        heads[who] = {"Authorization": f"Bearer {t.json()['access_token']}"}
    t = _g47_child_signs_in(client, heads["guardian"], guardian, child)
    assert t.status_code == 200, t.status_code
    heads["child"] = {"Authorization": f"Bearer {t.json()['access_token']}"}
    monkeypatch.setattr(q._consent, "stands", lambda key, user: (True, "made up"))
    monkeypatch.setattr(P, "_path", lambda: tmp_path / "palaces.json")
    return client, heads


def _placed(client, head):
    """2:255 placed in the caller's palace; the answer to the last call."""
    r = client.post(PALACE, headers=head)
    if r.status_code != 200:
        return r
    pid = r.json()["palace"]["palace_id"]
    return client.put(f"{PALACE}/{pid}/loci/hall-door", json={"surah": 2, "ayah_from": 255, "ayah_to": 255}, headers=head)


# ── who is given it, and what is said with it ───────────────────────────────────────────────────────────────────────
def test_g187r1_the_text_goes_to_the_holds_own_readers_only_and_each_answer_says_no_scholar_has_confirmed_it(people, monkeypatch):
    client, heads = people  # noqa: F811
    want = _d(V[(2, 255)])

    def seen(who):
        a, b = client.get(QUOTES, headers=heads[who]), _placed(client, heads[who])
        shown = [a.status_code == 200 and _arabic(a.json()["quotes"][0]["arabic"]) > 0,
                 b.status_code == 200 and _d(b.json()["walk"][0]["verses"][0]["text_arabic"]) == want]
        for r, on in ((a, shown[0]), (b, shown[1])):
            assert (_runs_of(r.text) > 0) is on or r is a, (who, r.status_code)
            assert on or _arabic(r.text) == 0 and "\\u06" not in r.text, (who, r.status_code)
        if shown[0]:
            assert a.json()["not_confirmed"] == SAID, (who, "the quotes route does not say it")
        if shown[1]:
            assert b.json()["walk"][0]["verses"][0]["not_confirmed"] == SAID, (who, "the memory palace does not say it")
        return shown
    closed = {w: seen(w) for w in heads}
    assert closed == {"visitor": [False, False], "admin": [True, True], "ordinary": [True, True], "signed up": [False, False],
                      "guardian": [True, True], "child": [False, False]}, closed
    monkeypatch.setenv("SELF_SERVE_SIGNUP_ENABLED", "true")
    opened = {w: seen(w) for w in heads}
    assert opened == {**closed, "ordinary": [False, False]}, opened
    monkeypatch.setenv("AUTH_ENABLED", "false")
    monkeypatch.setenv("ENVIRONMENT", "production")
    assert seen("visitor") == [False, False]
    monkeypatch.setenv("ENVIRONMENT", "development")
    assert seen("visitor") == [False, True], "the Owner's own machine with sign-in off: the memory palace, as before"


def test_g187r1_a_release_of_the_memory_palace_does_not_carry_the_text_with_it(people, monkeypatch):
    client, heads = people  # noqa: F811
    was = holds.released
    monkeypatch.setattr(holds, "released", lambda h: True if h == "H16" else was(h))
    r = _placed(client, heads["signed up"])
    assert r.status_code == 200, r.status_code
    v = r.json()["walk"][0]["verses"][0]
    assert (v["text_arabic"], v["sha256"], v["said"], v["not_confirmed"]) == (None, None, P.TEXT_HELD_SAID, None)
    assert _arabic(r.text) == 0 and "scholar" in P.TEXT_HELD_SAID
    assert _d(_placed(client, heads["guardian"]).json()["walk"][0]["verses"][0]["text_arabic"]) == _d(V[(2, 255)])


def test_g187r1_the_two_pages_draw_the_sentence_with_every_piece_of_the_text():
    quoted, palace = ((APP / x).read_text(encoding="utf-8") for x in ("qep/QuotedText.tsx", "immersive/MemoryPalace.tsx"))
    assert Q.NOT_CONFIRMED == SAID and f"export const NOT_CONFIRMED = '{SAID}';" in quoted
    flat = " ".join(quoted.split())
    assert "<VerseText text={q.arabic} /></span> <span data-testid=\"qep-quote-not-confirmed\"" in flat and "answer?.not_confirmed || NOT_CONFIRMED" in flat
    flat = " ".join(palace.split())
    assert "<VerseText text={v.text_arabic} /></p> <p data-testid=\"memory-palace-not-confirmed\"" in flat and "v.not_confirmed || NOT_CONFIRMED" in flat
    assert quoted.count("{q.arabic}") == 1 and palace.count("{v.text_arabic}") == 1


# ── the ways in the round's own sweep leaves out ────────────────────────────────────────────────────────────────────
def _listen(app, path, head, kind="http", seconds=3.0):
    """What a route sends in a few seconds, the connection then closed: (status, the text)."""
    got = {"status": None, "body": b""}
    scope = {"type": kind, "asgi": {"version": "3.0"}, "http_version": "1.1", "scheme": "http" if kind == "http" else "ws",
             "path": path, "raw_path": path.encode(), "query_string": b"refs=2:255:1-4&q=2:255", "root_path": "", "subprotocols": [],
             "headers": [(b"host", b"testserver")] + [(k.lower().encode(), v.encode()) for k, v in head.items()],
             "client": ("testclient", 5), "server": ("testserver", 80), **({"method": "GET"} if kind == "http" else {})}

    async def go():
        first = [{"type": "http.request", "body": b"", "more_body": False} if kind == "http" else {"type": "websocket.connect"}]
        if kind == "websocket":
            first.append({"type": "websocket.receive", "text": json.dumps({"passage": "2:255", "refs": PLACE})})
        gone = asyncio.Event()

        async def receive():
            if first:
                return first.pop(0)
            await gone.wait()
            return {"type": "http.disconnect" if kind == "http" else "websocket.disconnect", "code": 1000}

        async def send(m):
            got["status"] = m.get("status", got["status"]) if kind == "http" else m["type"]
            got["body"] += m.get("body") or str(m.get("text") or "").encode() + (m.get("bytes") or b"")
        task = asyncio.create_task(app(scope, receive, send))
        done, _ = await asyncio.wait({task}, timeout=seconds)
        if not done:
            gone.set()
            done, _ = await asyncio.wait({task}, timeout=2)
            if not done:
                task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    asyncio.run(go())
    return got["status"], got["body"].decode("utf-8", "replace")


def test_g187r1_no_stream_live_or_event_address_and_no_socket_gives_a_word_of_it(people):
    from fastapi.routing import APIRoute, APIWebSocketRoute
    from agentic_core.app_mvp import app
    client, heads = people  # noqa: F811
    left = [r.path for r in app.routes if isinstance(r, APIRoute) and "GET" in r.methods
            and any(w in r.path for w in ("stream", "/live", "/events", "/sse"))]
    sockets = [r.path for r in app.routes if isinstance(r, APIWebSocketRoute)]
    assert len(left) >= 18 and sockets == ["/api/v154/ws/streams"]
    typed = (ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8")
    bad, answered = [], 0
    for who in ("visitor", "signed up", "child"):
        for path in left:
            code, body = _listen(app, re.sub(r"\{[^}]+\}", "1", path), heads[who], seconds=1.5)
            answered += code is not None
            if _runs_of(body, but=typed) or "Tanzil Quran Text" in body:
                bad.append((who, path, code))
        code, body = _listen(app, sockets[0], heads[who], kind="websocket", seconds=1.5)
        assert code == "websocket.close" and body == "", (who, code)
    assert bad == [] and answered > 40, (bad, answered)


# ── a file that is not as pinned ────────────────────────────────────────────────────────────────────────────────────
def test_g187r1_every_reader_refuses_a_file_that_is_not_as_pinned_and_says_so(monkeypatch, tmp_path):
    """One byte, Windows line ends, a second pin, a link out of the tree, no file at all: nothing is read, and each reader says
    that the file did not pass its check, not that none is pinned."""
    from agentic_core.religious_domain.study_companion import companion
    raw = (ROOT / PLACE).read_bytes()
    src = json.loads((ROOT / "docs/SOURCES.json").read_text(encoding="utf-8"))
    row = next(r for r in src["rows"] if r["id"] == ROW)
    outside = tmp_path / "outside.txt"
    outside.write_bytes(raw)
    root = tmp_path / "tree"
    (root / "docs/quran").mkdir(parents=True)
    monkeypatch.setattr(Q, "ROOT", root)

    def put(data, pins):
        row["dataset_pins"] = pins
        (root / "docs/SOURCES.json").write_text(json.dumps(src), encoding="utf-8")
        (root / PLACE).unlink(missing_ok=True)
        if data is outside:
            (root / PLACE).symlink_to(outside)
        elif data is not None:
            (root / PLACE).write_bytes(data)
    own = {PLACE: SHA}
    flipped = bytes([raw[0] ^ 1]) + raw[1:]
    cases = {"one byte": (flipped, own), "Windows line ends": (raw.replace(b"\n", b"\r\n"), own), "no file": (None, own),
             "a link out of the tree": (outside, own), "a second pin": (raw, {**own, "docs/quran/second.txt": SHA}),
             "an empty file": (b"", own)}
    for name, (data, pins) in cases.items():
        put(data, pins)
        assert Q.dataset() is None and Q.file_notice() is None, name
        assert Q.quotable(Q.dataset(), 2, 255, 1, 4) == (None, Q.NOT_AS_PINNED), name
        assert companion.passage_view("2:255", Q.dataset())["quote_withheld"] == Q.NOT_AS_PINNED, name
        v = P.verses(2, 255, 255)[0]
        assert (v["text_arabic"], v["said"], v["not_confirmed"]) == (None, P.NOT_AS_PINNED_SAID, None), name
        assert Q.gate(f"{_ref(2, 255, 1, 4)} {V[(1, 1)]}", log=False)[0] == Q.BLOCKED, name
    put(raw, {})
    assert Q.quotable(None, 2, 255, 1, 4) == (None, Q.NO_DATASET) and P.verses(2, 255, 255)[0]["said"] == P.NO_DATASET_SAID
    put(raw, own)
    assert len(Q.dataset()) == 6_236


def test_g187r1_the_file_and_its_pin_changed_together_are_caught_by_the_digest_kept_outside_the_register():
    """The running platform has one pin, so a pin changed with its file is caught here: the digest stands in two scripts too."""
    scan, pin = _script("quran_content_scan"), _script("pin_quran_text")
    now = hashlib.sha256((ROOT / PLACE).read_bytes()).hexdigest()
    assert Q.tracked_pins() == {PLACE: now} and scan.DATASET_PINS == {PLACE: now} and pin.CHOSEN_SHA256 == now == SHA
    assert sorted(p.name for p in (ROOT / "docs/quran").iterdir()) == [pathlib.Path(PLACE).name], "a second file beside it"


# ── the text written anywhere else ──────────────────────────────────────────────────────────────────────────────────
def test_g187r1_a_quote_or_a_copy_of_the_file_anywhere_else_in_the_tree_is_a_finding(tmp_path):
    """Pinning the file made each run of it a "dataset quote", which passed in any file: a page's source and the public folder
    among them, which every visitor is sent."""
    scan = _script("quran_content_scan")
    for rel in (PLACE, "docs/quran/second.txt", "apps/workstation-superapp/public/text.txt"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / PLACE, tmp_path / rel)
    page = "apps/workstation-superapp/src/Made.tsx"
    (tmp_path / page).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / page).write_text(f"export const x = '{V[(112, 3)]}';\n", encoding="utf-8")
    got = scan.scan(tmp_path, files=[PLACE, "docs/quran/second.txt", "apps/workstation-superapp/public/text.txt", page],
                    allowed={}, held={})
    assert sorted(f["path"] for f in got["findings"]) == sorted(
        ["docs/quran/second.txt", "apps/workstation-superapp/public/text.txt", page])
    assert all("no scholar has confirmed it" in f["kind"] and _arabic(f["kind"]) == 0 for f in got["findings"])
    assert got["arabic_classes"][PLACE] == {"dataset": 6_236}


def _names_of_the_gate(tree):
    """Every name a module gives the gate, however it imports it."""
    out = {"quran_arabic_gate"}
    for n in ast.walk(tree):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            out |= {a.asname or a.name for a in n.names if a.name.split(".")[-1] == "quran_arabic_gate"}
    return out


def test_g187r1_no_module_reads_the_file_under_another_name_for_the_gate():
    """The round's census knows the gate by two spellings; two modules import it by a third. Every name it is imported by here."""
    takes = {"dataset", "pinned_bytes", "verses_of", "source_words", "quotable", "file_notice", "opening_words"}
    found = set()
    for p in sorted((ROOT / "agentic_core").rglob("*.py")):
        src = p.read_text(encoding="utf-8")
        if "quran_arabic_gate" not in src:
            continue
        tree = ast.parse(src)
        names = _names_of_the_gate(tree)
        if any(isinstance(n, ast.Attribute) and n.attr in takes and (
                getattr(n.value, "id", None) in names or getattr(n.value, "attr", None) == "quran_arabic_gate") for n in ast.walk(tree)):
            found.add(p.relative_to(ROOT).as_posix())
    assert found | {"agentic_core/ai/quran_arabic_gate.py"} == set(READERS), sorted(found ^ set(READERS))


# ── the quote check ─────────────────────────────────────────────────────────────────────────────────────────────────
def test_g187r1_no_look_alike_invisible_joined_or_surrounded_quote_is_taken_for_the_text():
    """Each case leaves no Arabic, and a reference stays only where the bytes are the file's. An invisible direction or joining
    character is taken out first, and what is shown is the file's own bytes."""
    data = Q.dataset()
    s, a = 2, 255
    text, n = V[(s, a)], _count((s, a))
    ref, words = _ref(s, a, 1, n), text.split(" ")
    mid = len(text) // 2
    at = next(i for i, c in enumerate(text) if c == chr(0x643) or c == chr(0x64A) or c == chr(0x647))
    alike = {chr(0x643): chr(0x6A9), chr(0x64A): chr(0x6CC), chr(0x647): chr(0x6C1)}[text[at]]
    form = next(chr(c) for c in range(0xFE8D, 0xFEFD) if unicodedata.normalize("NFKC", chr(c)) in text)
    plain = unicodedata.normalize("NFKC", form)
    fails = {"a look-alike letter": text[:at] + alike + text[at + 1:], "a presentation form": text.replace(plain, form, 1),
             "a combining joiner": text[:mid] + chr(0x34F) + text[mid:], "a no-break space": text.replace(" ", chr(0xA0), 1),
             "a variation selector": text[:mid] + chr(0xFE0F) + text[mid:], "a filler between words": text.replace(" ", " " + chr(0x3164) + " ", 1),
             "two spaces": text.replace(" ", "  ", 1), "a line break": text.replace(" ", "\n", 1),
             "a digit after it": text + " " + chr(0x662), "a word after it": text + " " + words[0],
             "a word before it": words[0] + " " + text, "the next verse joined": text + " " + V[(s, a + 1)],
             "a bracket sign round it": chr(0xFD3F) + text + chr(0xFD3E), "a mark of another script": text + chr(0x301)}
    if unicodedata.normalize("NFC", text) != text:
        fails["marks in another order"] = unicodedata.normalize("NFC", text)
    for name, quote in fails.items():
        assert quote != text, name
        out, rec = Q.gate(f"x {ref} {quote} y", verses=data, log=False)
        assert _arabic(out) == 0 and ref not in out and rec["quoted_by_reference"] == 0 and rec["blocked"] >= 1, name
    for name, quote in {"direction marks": chr(0x202E) + text + chr(0x202C), "a joiner inside": text[:mid] + chr(0x200D) + text[mid:],
                        "written as escapes": "".join("\\u%04x" % ord(c) if c != " " else c for c in text),
                        "written as entities": "".join("&#x%x;" % ord(c) if c != " " else c for c in text)}.items():
        out, rec = Q.gate(f"x {ref} {quote} y", verses=data, log=False)
        assert " ".join(out.split()) == f"x {ref} y" and rec["quoted_by_reference"] == 1, name
    for name, t in {"text on both sides": f"{words[0]} {ref} {text}, {words[1]}", "a second run after a stop": f"{ref} {text}. {V[(2, 256)]}"}.items():
        out, rec = Q.gate(t, verses=data, log=False)
        assert _arabic(out) == 0 and rec["quoted_by_reference"] == 1 and rec["blocked"] >= 1, name
    #  the Basmala at 27:30 is quoted under 27:30 and under no other verse; under 2:1 it is withheld
    b = V[(1, 1)]
    whole, before = V[(27, 30)].split(" "), V[(27, 30)].split(b)[0].split()
    first = sum(any(unicodedata.category(c) == "Lo" for c in w) for w in before) + 1
    assert b in V[(27, 30)] and len(whole) > first
    assert Q.gate(f"{_ref(27, 30, first, first + 3)} {b}", verses=data, log=False)[1]["quoted_by_reference"] == 1
    assert Q.gate(f"{_ref(2, 1, 1, 4)} {b}", verses=data, log=False)[1]["blocked_why"] == ["opening_words"]


def test_g187r1_no_prompt_of_the_platform_and_no_packet_for_an_outside_agent_carries_the_file(tmp_path, monkeypatch):
    from agentic_core.ai import context_manifest as cm
    from agentic_core.interop.acp_client import fs_policy
    assert cm.KEPT_WORDS.search(cm.kept_form(PLACE)), "a send's file list would take it"
    (tmp_path / "work").mkdir()
    policy = fs_policy.Policy(str(ROOT), str(tmp_path / "work"))
    assert policy.read_refusal(str(ROOT / PLACE)).startswith("refused")
    #  and by the rule of this file itself: where the repository lies in the home folder (as on GitHub's Linux), that is said first
    monkeypatch.setattr(fs_policy, "_data_roots", lambda: [])
    assert "kept on the platform" in policy.read_refusal(str(ROOT / PLACE)) or fs_policy.platform_refusal()
    assert _arabic(Q.INSTRUCTION) == 0 and _arabic(Q.instructed("made up")) == 0
