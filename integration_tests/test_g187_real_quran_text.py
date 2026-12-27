"""G187 (P6.18, FU-2164) - THE OWNER'S QUR'AN TEXT FILE IS IN THE TREE AND PINNED: an exact quote of the REAL file passes
through a real route, and any other is withheld and says why.

No word of the text is written here. Each quote is read from the pinned file by its surah, verse and word numbers when the
test runs, and changed, where a changed one is wanted, by code points. An assertion compares digests, counts and numbers, so a
failure never prints a verse. The accounts, listings and models are made up; nothing connects outward; no switch or hold is
changed, and nothing here says a scholar has approved anything."""
from __future__ import annotations

import ast
import collections
import hashlib
import importlib
import importlib.util
import json
import pathlib
import shutil
import subprocess
import sys
import unicodedata
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import _w1950_stores, client  # noqa: E402,F401 - the suite's one client

from agentic_core.ai import quran_arabic_gate as Q  # noqa: E402

PLACE = "docs/quran/tanzil-uthmani-v1.1.txt"
SHA = "7f30c647331a61100ebf24a80507dc0fcdd9f2df97f1312b5b2dfcb982a7f326"
ROW = "tanzil-text-licence"
#  passages by number: 1:1, one with pause marks, two long ones, one with a prostration sign, 9:1 (no Basmala before it), the
#  one that holds the Basmala inside it, and a short one
WHOLE = ((1, 1), (2, 2), (2, 26), (2, 255), (2, 282), (7, 206), (9, 1), (27, 30), (112, 2))


def _doc(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _script(name):
    spec = importlib.util.spec_from_file_location(f"g187_{name}", ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _d(text):
    return hashlib.sha256(str(text).encode("utf-8")).hexdigest()


def _file():
    """The file's verses, read here on their own: not by the gate's reader."""
    out = {}
    for line in (ROOT / PLACE).read_bytes().decode("utf-8").split("\n"):
        if line and not line.startswith("#"):
            s, a, t = line.split("|", 2)
            out[(int(s), int(a))] = t
    return out


V = _file()


def _lettered(piece):
    return any(unicodedata.category(c) == "Lo" for c in piece)


def _count(key):
    """How many words a verse has: its space-separated pieces that hold a letter."""
    return sum(_lettered(p) for p in V[key].split(" "))


def _only_letters(text):
    return " ".join("".join(c for c in text if c == " " or unicodedata.category(c) == "Lo").split())


def _ref(s, a, first, last):
    return "{{quran:%d:%d:%d-%d}}" % (s, a, first, last)


def _arabic(text):
    return sum(Q.is_arabic(c) for c in str(text))


@pytest.fixture
def asked(client, monkeypatch, tmp_path):
    """(ask, quotes, logged): POST /api/ai/query as a review account with a planted model answer; GET /api/v1/quran/quotes;
    and the block log, all this test's own."""
    from agentic_core.auth import core, review_accounts as ra
    if not core._AUTH_DEPS_OK:
        pytest.skip("auth crypto deps not installed")
    orc = importlib.import_module("agentic_core.ai.native.orchestrator")
    tag = uuid.uuid4().hex[:6]
    pw, _names = _w1950_stores(client, monkeypatch, tmp_path, tag)
    acct, why = ra.make(f"g187-adult-{tag}", hashed=core._pwd_ctx.hash(pw), mode=ra.ADULT)
    assert why is None and acct, why
    t = client.post("/api/v1/auth/token", data={"username": acct["username"], "password": pw})
    assert t.status_code == 200, t.status_code
    head = {"Authorization": f"Bearer {t.json()['access_token']}"}
    log = tmp_path / "g187_blocks.jsonl"
    monkeypatch.setattr(Q, "log_path", lambda: log)
    planted = {"text": ""}
    monkeypatch.setattr(orc.native_engine, "generate", lambda prompt, agent, **kw: planted["text"])

    def ask(text):
        planted["text"] = text
        r = client.post("/api/ai/query", json={"message": "g187 a made-up question about patience", "agent": "g187"}, headers=head)
        assert r.status_code == 200, r.status_code
        assert _arabic(r.text) == 0 and "\\u06" not in r.text.lower(), "the page's answer holds Arabic a model wrote"
        return r.json()["response"]

    def quotes(*refs):
        r = client.get("/api/v1/quran/quotes?refs=" + ",".join(x[8:-2] for x in refs), headers=head)
        assert r.status_code == 200, r.status_code
        return r.json()

    def logged():
        return [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []
    ask.head, ask.planted = head, planted
    return ask, quotes, logged


# ── the file ────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g187_the_file_is_the_owners_bytes_pinned_the_same_in_both_places_and_the_licence_row_names_it():
    """F1 the digest and size are the recorded ones and both pins hold them. F2 its shape, in counts. F3 its notice lines.
    F4 the licence row names the use and the file and gives what the download note records as the note's words. F5 the
    edition is still for a scholar to confirm, both holds stand, and commercial use is not settled."""
    raw = (ROOT / PLACE).read_bytes()
    pin, scan = _script("pin_quran_text"), _script("quran_content_scan")
    assert hashlib.sha256(raw).hexdigest() == SHA == pin.CHOSEN_SHA256 and len(raw) == 1_396_684 == pin.CHOSEN_BYTES
    assert Q.tracked_pins() == scan.DATASET_PINS == {PLACE: SHA} and pin.PLACE == PLACE
    assert (raw.count(b"\n"), raw.count(b"\r")) == (6_266, 0), "its line ends"
    assert (len(V), len({s for s, _a in V})) == (6_236, 114)
    from agentic_core.religious_domain.api import _AYAH_COUNTS
    assert sorted(V) == [(s, a) for s in range(1, 115) for a in range(1, _AYAH_COUNTS[s] + 1)], "each verse once, by number"
    signs = collections.Counter(c for t in V.values() for c in t)
    assert [signs[chr(c)] for c in (0x6DE, 0x6E9, 0x640)] == [199, 15, 6_848], "quarter signs, prostration signs, tatweel"
    tail = raw.decode("utf-8").split("\n")[6_236:-1]
    assert len(tail) == 30 and all(x == "" or x.startswith("#") for x in tail)
    said = [x.lstrip("# ") for x in tail]
    assert "Tanzil Quran Text (Uthmani, Version 1.1)" in said and "License: Creative Commons Attribution 3.0" in said
    row = next(r for r in _doc("docs/SOURCES.json")["rows"] if r["id"] == ROW)
    assert PLACE in row["use_w1956"] and "no file is pinned" not in row["use_w1956"] and "scholar" in row["use_w1956"]
    note = row["download_note"]
    assert note["file"] == PLACE and note["sha256"] == SHA and note["passed_on"] == "2026-12-26"
    assert "what the note kept beside the file records" in note["basis"] and "not a new approval" in note["basis"]
    assert note["downloaded_utc"] == "2026-12-04T16:23Z"
    assert note["choices"]["quranType"] == "uthmani" and note["choices"]["outType"] == "txt-2"
    assert "no carriage return" in note["does_not_fit"], "the note's word on line ends and the file differ, and that is said"
    assert row["licence_check"]["commercial_use"] == "not settled"
    holds = {h["id"]: h for h in _doc("docs/HOLDS_REGISTER.json")["holds"]}
    assert all(holds[h]["released_on"] is None for h in ("H16", "H23", "H34"))


def test_g187_a_checkout_on_windows_or_linux_keeps_the_same_bytes(tmp_path):
    """The file goes into a new repository under the tree's own .gitattributes and is checked out as git for Windows does it
    (autocrlf true, eol crlf), as Linux does it, and with autocrlf input; an archive is made too. A made-up text file beside
    it, with no rule, does change on the Windows checkout, so the check can see a change."""
    import io
    import tarfile
    if not shutil.which("git"):
        pytest.skip("git is not on this machine")
    src = tmp_path / "src"
    (src / "docs/quran").mkdir(parents=True)
    shutil.copyfile(ROOT / PLACE, src / PLACE)
    shutil.copyfile(ROOT / ".gitattributes", src / ".gitattributes")
    (src / "made_up.g187").write_bytes(b"a made-up line\nanother\n")

    def git(*a, cwd=src):
        return subprocess.run(["git", "-c", "user.name=made-up", "-c", "user.email=made-up@example.invalid", *a], cwd=cwd,
                              check=True, capture_output=True, timeout=120).stdout
    git("init", "-q")
    git("add", "-A", "-f")
    git("commit", "-q", "-m", "made up")
    for i, how in enumerate((("core.autocrlf=true", "core.eol=crlf"), ("core.autocrlf=false", "core.eol=lf"),
                             ("core.autocrlf=input", "core.eol=lf"))):
        to = tmp_path / f"out{i}"
        git("clone", "-q", "-c", how[0], "-c", how[1], str(src), str(to), cwd=tmp_path)
        assert hashlib.sha256((to / PLACE).read_bytes()).hexdigest() == SHA, how
        assert (b"\r\n" in (to / "made_up.g187").read_bytes()) is (i == 0), ("the check sees no change", how)
        assert git("status", "--short", cwd=to) == b"", how
        with tarfile.open(fileobj=io.BytesIO(git("archive", "HEAD", cwd=to))) as t:
            assert hashlib.sha256(t.extractfile(PLACE).read()).hexdigest() == SHA, ("an archive", how)


# ── the route ───────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g187_an_exact_quote_of_the_real_file_passes_and_the_page_is_given_the_files_own_bytes(asked):
    """R1 a model's exact quote of a whole verse, or of words of one, with every sign of the file: its bytes are taken out,
    its reference stays, nothing is logged. R2 the renderer's route gives the file's own bytes for each, its licence row and
    the file's own notice."""
    ask, quotes, logged = asked
    refs, want = [], []
    for s, a in WHOLE:
        ref = _ref(s, a, 1, _count((s, a)))
        out = ask(f"Explained: {ref} {V[(s, a)]} and why.")
        assert out.startswith(f"Explained: {ref} ") and out.endswith("and why.") and "withheld" not in out, (s, a)
        refs.append(ref)
        want.append(_d(V[(s, a)]))
    #  words 2 to 4 of a verse with no sign standing alone among them, cut here by hand
    pieces = V[(112, 3)].split(" ")
    assert all(_lettered(p) for p in pieces) and len(pieces) >= 4
    part = " ".join(pieces[1:4])
    assert "withheld" not in ask(f"{_ref(112, 3, 2, 4)} {part} x")
    refs.append(_ref(112, 3, 2, 4))
    want.append(_d(part))
    assert logged() == []
    got = quotes(*refs)
    assert [_d(q["arabic"]) for q in got["quotes"]] == want and [q["withheld"] for q in got["quotes"]] == [None] * len(refs)
    assert got["dataset_pinned"] is True and got["source"]["row"] == ROW and "tanzil.net" in got["source"]["page"]
    for line in ("Tanzil Quran Text (Uthmani, Version 1.1)", "Copyright (C) 2007-2026 Tanzil Project",
                 "License: Creative Commons Attribution 3.0"):
        assert line in got["source"]["notice"], "the file's own notice"


def _other_letter(text):
    """One letter changed to another plain letter, near the middle."""
    at = [i for i, c in enumerate(text) if unicodedata.category(c) == "Lo"]
    i = at[len(at) // 2]
    return text[:i] + chr(0x628 if text[i] != chr(0x628) else 0x62A) + text[i + 1:]


def _other_mark(text):
    i = next(i for i, c in enumerate(text) if c in (chr(0x64E), chr(0x650)))
    return text[:i] + (chr(0x650) if text[i] == chr(0x64E) else chr(0x64E)) + text[i + 1:]


def _no_signs(text):
    """The pause, quarter and prostration signs left out, as a quote from memory leaves them."""
    return " ".join("".join(c for c in text if not (0x6D6 <= ord(c) <= 0x6DE or ord(c) == 0x6E9)).split())


def _another_edition(text):
    """The same verse as a plain-spelling edition writes it: made from the file by code points, never typed."""
    return _no_signs(text).replace(chr(0x671), chr(0x627)).replace(chr(0x670), chr(0x627)).replace(chr(0x640), "")


def test_g187_one_letter_or_mark_changed_a_wrong_reference_a_joined_or_cut_quote_and_another_edition_are_each_withheld(asked):
    ask, _quotes, logged = asked
    s, a = 2, 255
    text, n = V[(s, a)], _count((s, a))
    own, other = _ref(s, a, 1, n), _ref(2, 254, 1, _count((2, 254)))
    pieces = text.split(" ")
    marks, plain = "marks_differ", "not_the_source"
    cases = {
        "one letter changed": (own, _other_letter(text), plain),
        "one mark changed": (own, _other_mark(text), marks),
        "one mark taken away": (own, text.replace(chr(0x64E), "", 1), marks),
        "the pause signs left out": (own, _no_signs(text), marks),
        "the stretching left out": (own, text.replace(chr(0x640), "", 1), marks),
        "two words joined": (own, text.replace(" ", "", 1), plain),
        "a wrong verse": (other, text, plain),
        "a wrong count of words": (_ref(s, a, 1, n - 1), text, plain),
        "a word past the verse's end": (_ref(s, a, 1, n + 1), text, "no_passage"),
        "a verse the book has not": (_ref(1, 8, 1, 2), text, "no_passage"),
        "no reference": ("", text, "no_reference"),
        "two verses joined": (own, text + " " + V[(2, 256)], plain),
        "the last word cut off": (own, " ".join(pieces[:-1]), plain),
        "cut inside a word": (own, text[:-3], plain),
        "a word left out": (own, " ".join(pieces[:3] + pieces[4:]), plain),
        "another edition": (own, _another_edition(text), plain),
    }
    for name, (ref, quote, why) in cases.items():
        assert ref != own or _d(quote) != _d(text), (name, "changes nothing")
        before = len(logged())
        out = ask(f"Explained: {ref} {quote} and why.")
        said = Q.MARKS_DIFFER if why == marks else Q.BLOCKED
        got = logged()[before:]
        assert [(e["why"], e["route"], e["sha256"]) for e in got] == [(why, "POST /api/ai/query", _d(quote))], name
        assert out.split() == f"Explained: {said} and why.".split(), (name, why)
        assert bytes.fromhex(got[0]["bytes_hex"]) == quote.encode("utf-8"), (name, "the bytes are kept for the Owner")
    assert Q.MARKS_DIFFER.startswith(Q.BLOCKED + " (") and "a pause mark" in Q.MARKS_DIFFER and "sign" in Q.MARKS_DIFFER
    #  with the exact quote beside a changed one, only the changed one goes
    out = ask(f"{own} {text} then {own} {_other_mark(text)} end")
    assert out.count(own) == 1 and out.count(Q.BLOCKED) == 1


def test_g187_the_same_quotes_streamed_a_piece_at_a_time_let_no_arabic_out(monkeypatch, tmp_path):
    monkeypatch.setattr(Q, "log_path", lambda: tmp_path / "blocks.jsonl")
    text, n = V[(2, 255)], _count((2, 255))
    own = _ref(2, 255, 1, n)
    for quote, passes in ((text, True), (_other_mark(text), False), (_other_letter(text), False)):
        whole = f"a {own} {quote} b"
        gs = Q.GateStream()
        sent = [str(gs.feed(whole[i:i + 7]) or "") for i in range(0, len(whole), 7)] + [str(gs.close() or "")]
        said = "".join(sent)
        assert _arabic(said) == 0 and (own in said) is passes and ("withheld" in said) is not passes


def test_g187_with_the_pin_taken_away_or_a_byte_of_the_file_changed_every_quote_is_withheld(asked, monkeypatch, tmp_path):
    """The proof that all is blocked without a pin, kept now that the tree has one."""
    ask, quotes, logged = asked
    root = tmp_path / "unpinned"
    (root / "docs/quran").mkdir(parents=True)
    src = _doc("docs/SOURCES.json")
    row = next(r for r in src["rows"] if r["id"] == ROW)
    raw, ref, was = (ROOT / PLACE).read_bytes(), _ref(1, 1, 1, 4), row["status"]

    def put(pins, data, status):
        row.update(dataset_pins=pins, status=status)
        (root / "docs/SOURCES.json").write_text(json.dumps(src), encoding="utf-8")
        (root / PLACE).write_bytes(data)
    monkeypatch.setattr(Q, "ROOT", root)
    for name, state in {"no pin": ({}, raw, was), "one byte more": ({PLACE: SHA}, raw + b"\n", was),
                        "another file's pin": ({PLACE: "0" * 64}, raw, was),
                        "the row not current": ({PLACE: SHA}, raw, "superseded")}.items():
        put(*state)
        assert Q.dataset() is None, name
        assert ask(f"x {ref} {V[(1, 1)]} y").split() == f"x {Q.BLOCKED} y".split(), name
        assert logged()[-1]["why"] == "no_dataset", name
        got = quotes(ref)
        #  review 1: a pinned file that is not as pinned is said so, never told as "none is pinned"
        why = Q.NO_DATASET if name in ("no pin", "the row not current") else Q.NOT_AS_PINNED
        assert (got["dataset_pinned"], got["source"], got["quotes"][0]["withheld"]) == (False, None, why), name
        assert got["quotes"][0]["arabic"] is None, name
    put({PLACE: SHA}, raw, was)
    assert "withheld" not in ask(f"x {ref} {V[(1, 1)]} y"), "the same root with the file and its pin passes"


# ── words, signs and the Basmala ────────────────────────────────────────────────────────────────────────────────────
def test_g187_every_verse_of_the_file_is_quoted_whole_and_a_sign_standing_alone_is_no_word():
    """All 6,236 verses through the gate itself: each passes whole but the 112 that open with the Basmala. A sign standing
    alone is counted as no word, goes with its word, and no piece of a verse is lost between two quotes of its halves."""
    data = Q.dataset()
    assert len(data) == 6_236 and _d("\n".join(data[k] for k in sorted(data))) == _d("\n".join(V[k] for k in sorted(V)))
    passed, withheld, signed = 0, [], 0
    for (s, a), text in V.items():
        n = _count((s, a))
        assert len(Q.word_spans(text)) == n, (s, a)
        signed += len(text.split(" ")) != n
        rec = Q.gate(f"{_ref(s, a, 1, n)} {text}", verses=data, log=False)[1]
        if rec["quoted_by_reference"] == 1 and not rec["blocked"]:
            passed += 1
        else:
            withheld.append((s, a))
        if n > 1:
            m = n // 2
            assert _d(Q.source_words(data, s, a, 1, m) + " " + Q.source_words(data, s, a, m + 1, n)) == _d(text), (s, a)
        assert Q.source_words(data, s, a, 1, n + 1) is None and Q.source_words(data, s, a, 0, 1) is None
    assert (passed, len(withheld), signed) == (6_124, 112, 2_719) and all(a == 1 for _s, a in withheld)
    lead = [k for k, t in V.items() if t.startswith(chr(0x6DE))]
    assert len(lead) == 199 and all(Q.source_words(data, *k, 1, 1).startswith(chr(0x6DE) + " ") for k in lead)


def _opens():
    """Where a line opens with the file's own 1:1, compared here on their own terms: (byte for byte, by letters alone)."""
    first = V[(1, 1)]
    n = len(first.split(" "))
    exact = [k for k, t in V.items() if k != (1, 1) and t.startswith(first + " ")]
    letters = [k for k, t in V.items() if k != (1, 1) and _only_letters(" ".join(t.split(" ")[:n])) == _only_letters(first)]
    return exact, letters


def test_g187_the_basmala_stands_at_the_head_of_verse_1_of_112_surahs_and_a_quote_that_holds_it_is_withheld(asked):
    """B1 THE FINDING, in counts: 110 lines open with 1:1 byte for byte, 2 more (surahs 95 and 97) with its letters and one
    mark otherwise, all of them a verse 1; surah 9 does not; 27:30 holds it inside the verse. B2 a quote named as verse 1
    that is it, holds it or takes part of it is withheld on the model's route, in the page's route, in the study companion
    and in the memory palace, each saying why. B3 the words after it, 1:1 itself, 9:1 and 27:30 are quoted."""
    from agentic_core.religious_domain.immersive import palace
    from agentic_core.religious_domain.study_companion import companion
    ask, quotes, logged = asked
    exact, letters = _opens()
    assert (len(exact), len(letters)) == (110, 112) and {a for _s, a in letters} == {1}
    assert sorted(set(letters) - set(exact)) == [(95, 1), (97, 1)]
    assert sorted({s for s, _a in V} - {s for s, _a in letters}) == [1, 9]
    assert (V[(1, 1)] in V[(27, 30)]) is True and (27, 30) not in letters
    data = Q.dataset()
    n = _count((1, 1))
    assert n == 4 and [k for k in V if Q.opening_words(data, *k)] == letters and {Q.opening_words(data, *k) for k in letters} == {n}
    for s in (2, 95, 112):
        pieces = V[(s, 1)].split(" ")
        whole = _count((s, 1))
        for first, last, text in ((1, n, " ".join(pieces[:n])), (1, whole, V[(s, 1)]), (n, n, pieces[n - 1])):
            before = len(logged())
            out = ask(f"Explained: {_ref(s, 1, first, last)} {text} and why.")
            assert out.split() == f"Explained: {Q.OPENING} and why.".split(), (s, first, last)
            assert [e["why"] for e in logged()[before:]] == ["opening_words"], (s, first, last)
            q = quotes(_ref(s, 1, first, last))["quotes"][0]
            assert (q["arabic"] is None, q["withheld"]) == (True, Q.OPENING), (s, first, last)
        rest = " ".join(pieces[n:])
        assert "withheld" not in ask(f"{_ref(s, 1, n + 1, whole)} {rest} x"), s
        q = quotes(_ref(s, 1, n + 1, whole))["quotes"][0]
        assert (_d(q["arabic"]), q["withheld"]) == (_d(rest), None), s
        for ref in (f"{s}:1", f"{s}:1:1-{n}"):
            seen = companion.passage_view(ref, data)
            assert (seen["quote"], seen["quote_route"], seen["quote_withheld"]) == (None, None, Q.OPENING), ref
        assert companion.passage_view(f"{s}:1:{n + 1}-{whole}", data)["quote_withheld"] is None
        step = palace.verses(s, 1, 1)[0]
        assert (step["text_arabic"] is None, step["sha256"], step["said"]) == (True, None, Q.OPENING), s
    assert "scholar" in Q.OPENING and "Basmala" in Q.OPENING
    for k in ((1, 1), (9, 1), (27, 30)):
        assert companion.passage_view("%d:%d" % k, data)["quote"] == _ref(*k, 1, _count(k))
        assert palace.verses(*k, k[1])[0]["sha256"] == _d(V[k]), k


def test_g187_the_study_companion_on_its_route_quotes_the_real_file_by_reference_only(asked, client):
    ask, quotes, _logged = asked
    r = client.post("/api/v1/qep/study-companion", json={"passage": "2:255"}, headers=ask.head)
    assert r.status_code == 200 and _arabic(r.text) == 0, r.status_code
    p = r.json()["passages"][0]
    assert p["quote"] == _ref(2, 255, 1, _count((2, 255))) and p["quote_withheld"] is None
    assert _d(quotes(p["quote"])["quotes"][0]["arabic"]) == _d(V[(2, 255)])
    p = client.post("/api/v1/qep/study-companion", json={"passage": "2:1"}, headers=ask.head).json()["passages"][0]
    assert (p["quote"], p["quote_withheld"]) == (None, Q.OPENING)


# ── a visitor sees none of it ───────────────────────────────────────────────────────────────────────────────────────
#  every module of the platform that asks for the file's words, with what decides who reads them. A module that joins this
#  list opens the file to somebody new: say who, and drive it in the guard below.
READERS = {
    "agentic_core/ai/quran_arabic_gate.py": "the reader itself",
    "agentic_core/api/quran_quotes.py": "GET /api/v1/quran/quotes, hold H34",
    "agentic_core/religious_domain/immersive/palace.py": "the memory palace, hold H16",
    "agentic_core/religious_domain/study_companion/companion.py": "the study companion, hold H23: a reference, never the words",
    "agentic_core/religious_domain/worship/duas.py": "the supplications: it asks whether a file is pinned, and takes no word",
    "agentic_core/economy/not_for_sale.py": "the priced door: it compares, and answers no word",
    #  ADDED ON PURPOSE (merged round G184): the pages; driven in the guard below, and per reader class in test_g184_
    "agentic_core/religious_domain/pinned_text.py": "the Qur'an pages, hold H23, until a scholar confirms this digest",
}


def _asks_for_the_text(tree):
    """Whether a module's code calls the file's reader or names the file."""
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            f = n.func
            on = getattr(getattr(f, "value", None), "id", "")
            if isinstance(f, ast.Attribute) and f.attr in ("dataset", "pinned_bytes", "verses_of", "source_words", "quotable") and "qag" in on:
                return True
            if isinstance(f, ast.Attribute) and f.attr == "dataset" and "gate" in on:
                return True
        if isinstance(n, ast.ImportFrom) and str(n.module).endswith("quran_arabic_gate"):
            if {a.name for a in n.names} & {"dataset", "pinned_bytes", "verses_of", "source_words", "quotable"}:
                return True
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and "tanzil-uthmani" in n.value and len(n.value) < 200:
            return True
    return False


def test_g187_only_the_named_modules_read_the_file():
    found = set()
    for p in sorted((ROOT / "agentic_core").rglob("*.py")):
        src = p.read_text(encoding="utf-8")
        if ("quran_arabic_gate" in src or "tanzil-uthmani" in src) and _asks_for_the_text(ast.parse(src)):
            found.add(p.relative_to(ROOT).as_posix())
    assert found | {"agentic_core/ai/quran_arabic_gate.py"} == set(READERS)


def _runs_of(text, but=""):
    """The file's runs of four words that a text holds, by letters alone, however its Arabic is written, those of the asker's
    own words (but) left out. A count only."""
    import html
    if "\\u06" in text.lower():
        try:
            text = json.dumps(json.loads(text), ensure_ascii=False)
        except ValueError:
            pass
    text = html.unescape(text)
    if not _arabic(text):
        return 0
    words = _only_letters("".join(c if Q.is_arabic(c) else " " for c in text)).split()
    own = _only_letters(but).split()
    own = {tuple(own[i:i + 4]) for i in range(len(own) - 3)}
    fours = _FOURS - own
    return sum(tuple(words[i:i + 4]) in fours for i in range(len(words) - 3))


_FOURS = {tuple(w[i:i + 4]) for w in (_only_letters(t).split() for t in V.values()) for i in range(len(w) - 3)}


def test_g187_landing_the_file_opens_no_page_route_search_or_download_to_a_visitor(client, monkeypatch, tmp_path):
    """V1 every GET route of the platform, asked by a visitor who is not signed in and by one who made an account by signing
    up, with the file's place and then its words given wherever a route takes text: no answer holds four words of the file in
    a row, nor the file's notice. V2 the file's place asked as an address, plainly and by a way round, gives no file. V3 the
    held routes answer the visitor as closed; with sign-in off on a production machine too. V4 the sweep can see a leak."""
    import re
    from urllib.parse import quote
    from fastapi.routing import APIRoute
    from agentic_core.app_mvp import app
    from agentic_core.auth import core
    if not core._AUTH_DEPS_OK:
        pytest.skip("auth crypto deps not installed")
    tag = uuid.uuid4().hex[:6]
    pw, names = _w1950_stores(client, monkeypatch, tmp_path, tag)
    store = json.loads((tmp_path / "users.json").read_text(encoding="utf-8"))
    store[names["user"]][core.SELF_SERVE_MARK] = True               # as signing up marks it
    (tmp_path / "users.json").write_text(json.dumps(store), encoding="utf-8")
    t = client.post("/api/v1/auth/token", data={"username": names["user"], "password": pw})
    assert t.status_code == 200, t.status_code
    signed_up = {"Authorization": f"Bearer {t.json()['access_token']}"}
    words = " ".join(w for w in V[(2, 255)].split(" ") if _lettered(w)).split(" ")[3:8]
    assert _runs_of(json.dumps({"x": " ".join(words)})) == 2 and _runs_of("&#1575; " + " ".join(words)) >= 2, "V4"
    assert _runs_of(V[(2, 255)], but=" ".join(words)) > 20 and _runs_of(" ".join(words), but=" ".join(words)) == 0, "V4"
    #  one run typed in the follow-up register long before the file came, held for a scholar's reading (ARABIC_RUNS_HELD)
    typed = (ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8")
    assert _runs_of(typed) == 1 and "docs/FOLLOWUPS.json" in _doc("docs/ARABIC_RUNS_HELD.json")["paths"]
    routes = [r for r in app.routes if isinstance(r, APIRoute) and "GET" in r.methods]
    assert len(routes) > 500
    endless = ("stream", "/live", "/events", "/sse")                # an answer that never ends is not read here
    left = [r.path for r in routes if any(w in r.path for w in endless)]
    asked_n, bad = 0, []
    for who, head in (("not signed in", {}), ("signed up", signed_up)):
        for r in routes:
            if r.path in left:
                continue
            texts = [p.alias for p in r.dependant.query_params if "str" in str(p.field_info.annotation)]
            for given in ((PLACE, " ".join(words)) if texts else (PLACE,)):
                path = re.sub(r"\{([^}:]+)(:path)?\}", lambda m: PLACE if m.group(2) else "1", r.path)
                q = "&".join(f"{t}={quote(given)}" for t in texts)
                try:
                    got = client.get(path + ("?" + q if q else ""), headers=head, follow_redirects=False)
                except Exception:                                    # noqa: BLE001 - a route that fell over showed nothing
                    continue
                asked_n += 1
                body = got.text                                      # a page may say the asker's own words back to them
                if _runs_of(body, but=typed + " " + given) or "#  Tanzil Quran Text (Uthmani" in body:
                    bad.append((who, r.path, got.status_code))
    assert bad == [] and asked_n > 1_000, (bad, asked_n)
    for at in ("/" + PLACE, "/assets/../../../" + PLACE, "/..%2f..%2f..%2f" + quote(PLACE, safe=""), "/quran/" + PLACE.split("/")[-1]):
        got = client.get(at, follow_redirects=False)
        assert b"Tanzil Quran Text" not in got.content and _runs_of(got.text) == 0, (at, got.status_code)
    held = (("/api/v1/quran/quotes?refs=2:255:1-4", (401, 404)), ("/api/v1/qep/immersive/palace", (401, 403, 423)),
            ("/api/v1/qep/surah/112", (423,)), ("/api/v1/qep/ayah/112/1", (423,)))

    def closed(why, head=None):
        for path, said in held:
            assert client.get(path, headers=head or {}).status_code in said, (why, path)
        r = client.post("/api/v1/qep/study-companion", json={"passage": "2:255"}, headers=head or {})
        assert r.status_code in (401, 403, 423) and "passages" not in r.text, (why, r.status_code)
    closed("not signed in")
    closed("signed up", signed_up)
    monkeypatch.setenv("AUTH_ENABLED", "false")
    monkeypatch.setenv("ENVIRONMENT", "production")
    closed("a production machine with sign-in off")


# ── who else reads the file ─────────────────────────────────────────────────────────────────────────────────────────
def test_g187_a_priced_listing_that_carries_words_of_any_verse_is_refused_and_the_first_read_is_bounded(client, monkeypatch, tmp_path):
    """The whole text is compared at the priced door: five words in a row of a verse this platform never fetched, with their
    marks or bare, are refused a price; a plain Arabic line is not. The first check reads the whole file once."""
    import time
    from agentic_core.api import marketplace as M
    from agentic_core.economy import not_for_sale as N
    from agentic_core.religious_domain import api as R
    monkeypatch.setenv("AUTH_ENABLED", "false")
    monkeypatch.setattr(R, "_QURAN_CACHE", tmp_path / "none_fetched")
    monkeypatch.setattr(M, "_listing_path", lambda i: tmp_path / f"listing_{i}.json")
    N._whole_text.cache_clear()
    bare = " ".join(_only_letters(w) for w in V[(2, 282)].split(" ") if _lettered(w)).replace(chr(0x671), chr(0x627))
    with monkeypatch.context() as unpinned:                          # without the file this platform knows no word of it
        unpinned.setattr(Q, "tracked_pins", lambda root=None: {})
        assert N.source_text_in(bare) is None
    assert "words of a verse" in N.source_text_in(bare)
    N._whole_text.cache_clear()
    plain = " ".join(chr(0x62A) + chr(0x628 + i) for i in range(1, 9))
    t0 = time.monotonic()
    assert N.source_text_in(plain) is None
    first = time.monotonic() - t0
    t0 = time.monotonic()
    assert N.source_text_in(plain) is None
    again = time.monotonic() - t0
    assert first < 20 and again < 5, (first, again, "seconds")
    body = {"name": "A made-up poster", "price_wst": 5, "price_basis": "a made-up price", "category": "other"}
    for k in ((2, 282), (55, 33), (103, 3)):
        words = [w for w in V[k].split(" ") if _lettered(w)]
        for text in (" ".join(words[2:7]), " ".join(_only_letters(w) for w in words[2:7])):
            r = client.post("/api/v1/marketplace/listings", json={**body, "description": text})
            assert r.status_code == 409 and "not for sale" in r.text, (k, r.status_code)
            assert N.source_text_in(text) is not None and "not settled" in N.source_text_refusal(text), k
            assert _arabic(r.text) == 0 and "\\u06" not in r.text, "the refusal says no word of it back"
    r = client.post("/api/v1/marketplace/listings", json={**body, "description": plain})
    assert r.status_code == 200, r.status_code


def test_g187_the_content_scan_classes_the_file_as_the_dataset_and_takes_nothing_from_the_scholars_list(tmp_path):
    """S1 over the file, the held list's paths and this test: every verse is the dataset; no run of another file is called a
    quote of it; the held list is as it was. S2 a run held for a scholar stays held where the text has the same word; a run
    nobody holds is a quote only byte for byte; one mark changed is new."""
    scan = _script("quran_content_scan")
    held = scan.held_list(ROOT)
    res = scan.scan(ROOT, files=sorted({PLACE, *held, "integration_tests/test_g187_real_quran_text.py"}))
    assert res["arabic_classes"][PLACE] == {"dataset": 6_236} and res["arabic_new"] == {} and res["findings"] == []
    assert not any("dataset quote" in v for v in res["arabic_classes"].values())
    assert res["arabic_unclassified"] == held and len(held) > 0
    (tmp_path / "docs/quran").mkdir(parents=True)
    shutil.copyfile(ROOT / PLACE, tmp_path / PLACE)
    word = next(w for w in V[(2, 2)].split(" ") if len(w) > 5)
    (tmp_path / "docs/a.md").write_text(f"x {word} x\n", encoding="utf-8")
    (tmp_path / "docs/b.md").write_text(f"x {V[(112, 3)]} x\n", encoding="utf-8")
    (tmp_path / "docs/c.md").write_text(f"x {_other_mark(V[(112, 3)])} x\n", encoding="utf-8")
    got = scan.scan(tmp_path, files=["docs/a.md", "docs/b.md", "docs/c.md"], allowed={},
                    held={"docs/a.md": {scan.run_id(word): 1}})["arabic_classes"]
    assert got == {"docs/a.md": {"held": 1}, "docs/b.md": {"dataset quote": 1}, "docs/c.md": {"new": 1}}


def test_g187_the_image_holds_the_file_and_the_licence_pack_lists_it():
    sc = _script("supply_chain_checks")
    files = sc.image_files(ROOT, sc.last_stage(sc._read(ROOT, sc.DOCKERFILE)))
    assert PLACE in files and "docs/SOURCES.json" in files
    pack = _doc("docs/IP_LICENCE_PACK.json")["vendored"]["texts"]
    assert [(t["row"], t["path"], t["sha256"], t["commercial_use"]) for t in pack] == [(ROW, PLACE, SHA, "not settled")]
    assert PLACE in (ROOT / "docs/IP_LICENCE_PACK.md").read_text(encoding="utf-8")


# ── the records ─────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g187_records_the_two_items_are_marked_on_their_rows_and_what_a_scholar_must_say_stays_open():
    from agentic_core import plan_followups as pf
    rows = {r["id"]: r for r in _doc("docs/FOLLOWUPS.json")["items"]}
    plan = (ROOT / "docs/FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8")
    done = {i["slot"]: i["done"] for i in pf.plan_items(plan)}
    assert done["P6.18"] and done["P15.14"]
    for fid in ("FU-2164", "FU-2954", "FU-2346"):
        assert (rows[fid]["status"], rows[fid]["closed_by"]) == ("done", "W3527"), fid
    asks = rows["FU-3540"]
    assert asks["status"] == "open" and asks["owner_gated"] is True and asks["slot"] == "OWNER"
    for w in ("112", "110", "verse 1", "edition", "scholar"):
        assert w in json.dumps(asks), w
    for w in ("as the Owner's laptop session reports", "2 passed", "8 deselected", "6a767428c", "18.19.1"):
        assert w in rows["FU-2954"]["note"], w
