"""G67 (the fix of the Owner's laptop sitting C of 2026-12-20, its second failure; FU-2884, FU-2453): Hisn al-Muslim's
topics read as the 132 chapters of its ONE book, its entries 1 to 267 and "75a", the structure-only probe, the admission
command writing the register in its own convention, and the Owner's signing key pinned.

Guards: the one book and its chapters (test_g67_book_), the entry ids (test_g67_entries_), the probe (test_g67_probe_),
the day's caps (test_g67_caps_), the register's convention (test_g67_admission_), the pin (test_g67_pin_) and the rows
and documents (test_g67_census_). NOTHING CONNECTS OUTWARD: the source is G65's stand-in on the loopback (127.0.0.1)
answering made-up placeholder words, or a stand-in for the gate itself; no real dua text, Arabic or English, and no
title of the source is in this file. The admission is driven against a tmp copy of the register; the tree's register
and pin are only read."""
from __future__ import annotations

import datetime
import difflib
import importlib.util
import json
import os
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

import test_g65_hisn_duas as G65  # noqa: E402
from test_g65_hisn_duas import BOOKS, KEY, SOURCE_ORDER, _gate, _StandIn, chapter_item, entry_item  # noqa: E402

PROVIDER = "retrieval_sunnah_hisn"
OWNER_PUBLIC_KEY = "024e4cdeb2d6ffd6aaa90b187b633e7dce58f2ece7ef546e703a1601dce2c4df"
SENTINEL = "zq-sentinel-text"          # every text the stand-in answers in the probe's legs carries this


def _mod(name: str):
    spec = importlib.util.spec_from_file_location(f"_g67_{name}", ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _world(monkeypatch, tmp_path):
    """A tmp selection and store, the admitted tmp registers, fresh counts, the gate's pace raised for the test (the
    day's caps are the row's), and the stand-in on the loopback."""
    from agentic_core.religious_domain.worship import hisn
    p = tmp_path / "g67_selection.json"
    p.write_text(G65.empty_copy(), encoding="utf-8")      # G74: the selector writes only into an empty selection
    monkeypatch.setattr(hisn, "SELECTION", p)
    store = tmp_path / "g67_store" / "entries.json"
    monkeypatch.setattr(hisn, "store_path", lambda: store)
    egress, facts = _gate(monkeypatch, tmp_path)
    rows = json.loads(json.dumps(egress.operating_rows()))
    rows[hisn.PROVIDER]["rate_limit"]["platform_rps"] = 1000
    monkeypatch.setattr(egress, "operating_rows", lambda: rows)
    stand = _StandIn()
    monkeypatch.setattr(egress, "_TRANSPORT", stand.transport())
    monkeypatch.setattr(egress, "learner_facing_process", lambda: False)
    monkeypatch.setenv("SOURCE_FETCH", "true")
    monkeypatch.setenv("SUNNAH_API_KEY", KEY)
    monkeypatch.setenv("WS_LOOP_WORKER", "on")
    return egress, stand, p, store, rows


def _fake_gate(monkeypatch, tmp_path, answers):
    """The selector with the gate replaced: answers[operation](params) is the answer's json (or None: refused)."""
    from agentic_core.religious_domain.worship import hisn
    from agentic_core.science import egress
    sel = _mod("hisn_select")
    p = tmp_path / "g67_fake_selection.json"
    p.write_text(G65.empty_copy(), encoding="utf-8")      # G74: the selector writes only into an empty selection
    monkeypatch.setattr(hisn, "SELECTION", p)
    asked = []

    def fake(provider, operation, params, *, principal):
        asked.append((operation, params.get("page")))
        got = answers.get(operation, lambda q: None)(params)
        return {"ok": True, "json": got} if got is not None else {"ok": False, "said": "made-up: not answered"}
    monkeypatch.setattr(egress, "fetch_source", fake)
    monkeypatch.setattr(egress, "learner_facing_process", lambda: False)
    monkeypatch.setenv("WS_LOOP_WORKER", "on")
    return sel, asked, p


def _paged(items, page):
    return G65._paged(items, {"limit": "100", "page": str(page)})


# ── the one book and its chapters ────────────────────────────────────────────────────────────────────────────────────
def test_g67_book_the_topics_are_the_chapters_of_the_one_book_and_anything_else_refuses_whole(monkeypatch, tmp_path):
    """L1 the operating row: the list of books (limit 100), the book's chapters and its entries in pages (limit 100,
    page 1 to 3, the book a whole number), the old one-topic operation gone. L2 a list of books that is not exactly one
    book (none, two, a next page, a number that is not digits) refuses NO_BOOK after one request, writing nothing.
    L3 the chapters must name each of 1 to 132 once (G66's whole-list refusal kept); the entries must be every id of the
    collection once, each in a listed chapter, every chapter holding one, or the run refuses NO_TOPIC, writing nothing.
    L4 the good case maps each chapter's entries by chapterId, in the source's order."""
    from agentic_core.science import egress
    G65.owners_selection()                               # G74: the tree holds the Owner's run, to its rules
    ops = egress.operating_rows()[PROVIDER]["operations"]
    assert sorted(ops) == ["hisn_book_entries", "hisn_books", "hisn_entry", "hisn_topics"]
    assert ops["hisn_books"]["path"] == "/v1/collections/hisn/books" and ops["hisn_books"]["fixed"] == {"limit": "100"}
    assert ops["hisn_topics"]["path"] == "/v1/collections/hisn/books/{book}/chapters"
    assert ops["hisn_book_entries"]["path"] == "/v1/collections/hisn/books/{book}/hadiths"
    for op in ("hisn_topics", "hisn_book_entries"):
        assert (ops[op]["path_params"], ops[op]["query"], ops[op]["required"], ops[op]["fixed"]) == (
            {"book": "int:0-99"}, {"page": "int:1-3"}, ["page"], {"limit": "100"})
    chapters = [chapter_item(n, t) for n, t, _i in G65.TOPIC_INDEX]
    items = [entry_item(e, n) for e, n in SOURCE_ORDER]
    book1 = BOOKS["data"][0]
    #  L2
    for books in ({"data": [], "total": 0, "next": None}, {"data": [book1, dict(book1, bookNumber="2")], "next": None},
                  dict(BOOKS, next=2), {"data": [dict(book1, bookNumber="one")], "next": None},
                  {"data": [dict(book1, bookNumber=1)], "next": None}, {"data": [dict(book1, book=[])], "next": None}):
        sel, asked, p = _fake_gate(monkeypatch, tmp_path, {"hisn_books": lambda q, b=books: b})
        before = p.read_bytes()
        out = sel.run({"username": "g67-owner"})
        assert out["said"] == sel.NO_BOOK and asked == [("hisn_books", None)] and out["requests"] == 1, (books, out)
        assert p.read_bytes() == before
    #  L3
    for ch, ents, said in (
            (lambda q: _paged(chapters[:131], q["page"]), None, "NO_INDEX"),
            (lambda q: _paged(chapters, q["page"]), lambda q: _paged(items[:-1], q["page"]), "NO_TOPIC"),
            (lambda q: _paged(chapters, q["page"]),
             lambda q: _paged([dict(x, chapterId="1.00") if x["chapterId"] == "7.00" else x for x in items], q["page"]),
             "NO_TOPIC"),
            (lambda q: _paged(chapters, q["page"]),
             lambda q: _paged([dict(x, hadithNumber="268") if x["hadithNumber"] == "267" else x for x in items],
                              q["page"]), "NO_TOPIC"),
            (lambda q: _paged(chapters, q["page"]),                                 # an entry twice, one missing
             lambda q: _paged([dict(x, hadithNumber="4") if x["hadithNumber"] == "3" else x for x in items],
                              q["page"]), "NO_TOPIC"),
            (lambda q: _paged(chapters, q["page"]),                                 # 75a missing
             lambda q: _paged([x for x in items if x["hadithNumber"] != "75a"], q["page"]), "NO_TOPIC")):
        answers = {"hisn_books": lambda q: BOOKS, "hisn_topics": ch}
        if ents:
            answers["hisn_book_entries"] = ents
        sel, asked, p = _fake_gate(monkeypatch, tmp_path, answers)
        before = p.read_bytes()
        out = sel.run({"username": "g67-owner"})
        assert out["said"] == getattr(sel, said), out
        assert p.read_bytes() == before
    #  L4
    sel = _mod("hisn_select")
    got = sel.source_entries({"data": items}, list(range(1, 133)))
    assert [e for e, ch, _l in got if ch == 28] == ["74", "75", "75a"]
    assert [e for e, _c, _l in got] == sel.expected_ids() and len(got) == 268 and "268" not in sel.expected_ids()


def test_g67_book_the_run_through_the_one_gate_chooses_75a_when_its_chapter_is_core(monkeypatch, tmp_path):
    """Through the real gate against the stand-in, with chapter 28 (entries 74, 75, 75a) titled with a criteria word:
    the run asks the books once, the chapters' two pages and the entries' three, chooses 74, 75 and 75a for it, writes
    "hisn:75a" exactly as the source gives it, fetches /hadiths/75a and keeps it under "75a"."""
    from agentic_core.religious_domain.worship import hisn
    G65.owners_selection()                               # G74: the tree holds the Owner's run, to its rules
    idx = [(n, "made-up dressing" if n == 28 else t, ids) for n, t, ids in G65.TOPIC_INDEX]
    monkeypatch.setattr(G65, "TOPIC_INDEX", idx)
    egress, stand, p, store, _rows = _world(monkeypatch, tmp_path)
    try:
        sel = _mod("hisn_select")
        out = sel.run({"username": "g67-owner"})
        assert out["ok"] is True and out["requests"] == 6, out
        refs = [e["ref"] for e in hisn.read_selection()["entries"] if e["topic_id"] == "hisn-topic-28"]
        assert refs == ["hisn:74", "hisn:75", "hisn:75a"]
        assert '"hisn:75a"' in p.read_text(encoding="utf-8")
        assert "/v1/collections/hisn/hadiths/75a" in [x for x, _k in stand.seen]
        kept = hisn.read_store()
        assert kept["75a"]["number"] == "75a" and kept["75a"]["ref"] == "hisn:75a"
        assert kept["75a"]["link"] == "https://sunnah.com/hisn:75a" and kept["74"]["number"] == 74
    finally:
        stand.close()


# ── the entry ids ────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g67_entries_ids_are_1_to_267_and_75a_exactly_and_nothing_else(monkeypatch, tmp_path):
    """L1 the record: hisn:1 to hisn:267 and hisn:75a are one entry each; hisn:268, hisn:0, hisn:75A, hisn:75b,
    hisn:076, hisn:75a1, hisn:76a are refused (WHOLESALE). L2 the gate's operation (hisn_entry, int:1-267+75a) builds a
    request for 1, 267 and 75a and refuses 0, 268, 75A, 75b, 076, " 75a", 75a/ and a list. L3 the store keeps 75a by its
    id; an entry stored under another spelling is not read; its link is the row's template with 75a."""
    from agentic_core.religious_domain.worship import hisn
    from agentic_core.science import egress
    #  L1
    assert hisn.number_of("hisn:75a") == "75a" and hisn.number_of("hisn:267") == 267 and hisn.number_of("hisn:1") == 1
    for bad in ("hisn:268", "hisn:0", "hisn:75A", "hisn:75b", "hisn:076", "hisn:75a1", "hisn:76a", "hisn: 75a", 75):
        try:
            hisn.number_of(bad)
            raise AssertionError(("taken", bad))
        except hisn.Malformed as exc:
            assert str(exc) == hisn.WHOLESALE
    assert [hisn.entry_id(x) for x in ("75a", "1", "267", "268", "75A", "0", None, 75)] == \
        ["75a", "1", "267", None, None, None, None, None]
    #  L2
    row = egress.operating_rows()[PROVIDER]
    assert row["operations"]["hisn_entry"]["path_params"] == {"number": "int:1-267+75a"}
    for good in (1, "267", "75a"):
        url, _q, _s = egress.build(row, "hisn_entry", {"number": good})
        assert url.endswith(f"/v1/collections/hisn/hadiths/{good}"), url
    for bad in (0, 268, "75A", "75b", "076x", " 75a", "75a/", "75a ", ["75a"], "7 or text"):
        try:
            egress.build(row, "hisn_entry", {"number": bad})
            raise AssertionError(("built", bad))
        except egress.Refusal:
            pass
    #  the kind's extra ids are taken exactly; a plain int kind is unchanged
    assert egress._param("int:1-3", "2", "n") == "2"
    try:
        egress._param("int:1-3", "75a", "n")
        raise AssertionError("an id outside an int kind with no extras was taken")
    except egress.Refusal:
        pass
    #  L3
    store = tmp_path / "g67_store" / "entries.json"
    monkeypatch.setattr(hisn, "store_path", lambda: store)
    sel = {"entries": [{"ref": "hisn:75a"}, {"ref": "hisn:7"}]}
    rec = {"ref": "hisn:75a", "number": "75a", "link": "https://sunnah.com/hisn:75a", "credit": "Sunnah.com",
           "fetched_at": "2026-12-20T00:00:00Z", "arabic": "made-up", "arabic_sha256": hisn.digest("made-up"),
           "english": None}
    assert hisn.put_entries([rec], sel) == 1 and hisn.read_store()["75a"]["number"] == "75a"
    raw = json.loads(store.read_text(encoding="utf-8"))
    raw["entries"]["75A"] = dict(rec, ref="hisn:75A", number="75A")
    store.write_text(json.dumps(raw), encoding="utf-8")
    assert sorted(hisn.read_store()) == ["75a"]
    assert hisn.entry_link("75a") == "https://sunnah.com/hisn:75a" and hisn.entry_link("75A") is None
    assert hisn.entry_link(268) is None and hisn.entry_link(7) == "https://sunnah.com/hisn:7"


# ── the probe ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _sentinel_items(monkeypatch):
    def chapter(n, t):
        c = chapter_item(n, t)
        for i in c["chapter"]:
            i["chapterTitle"] = f"{SENTINEL} title {n}"
            i["intro"] = SENTINEL
        return c

    def entry(e, n):
        h = entry_item(e, n)
        for i in h["hadith"]:
            i.update(body=f"{SENTINEL} body {e}", chapterTitle=SENTINEL)
        return h
    monkeypatch.setattr(G65, "chapter_item", chapter)
    monkeypatch.setattr(G65, "entry_item", entry)
    books = json.loads(json.dumps(BOOKS))
    books["data"][0]["book"] = [{"lang": "en", "name": f"{SENTINEL} book"}, {"lang": "ar", "name": SENTINEL}]
    monkeypatch.setattr(G65, "BOOKS", books)


def test_g67_probe_prints_structure_only_writes_nothing_and_counts_against_the_same_caps(monkeypatch, tmp_path, capsys):
    """L1 refused off the worker, with SOURCE_FETCH off and without the Owner's admission, before anything is sent
    (exit 2). L2 through the real gate against the stand-in: the list of books once, the chapters' two pages and the
    entries' first page (4 requests, each counted against its operation's cap); every check PASSES (exit 0); the output
    names counts, numbers, key names and page values, and no text: no title, no body (each carries a sentinel), no key.
    L3 it writes nothing: the selection and the store untouched, the fetch never called, no selection written. L4 a
    shape that departs (a chapterId with a fraction; two books) is a FAIL (exit 1) and stops where it must."""
    from agentic_core.religious_domain.worship import hisn, hisn_fetch
    _sentinel_items(monkeypatch)
    egress, stand, p, store, _rows = _world(monkeypatch, tmp_path)
    try:
        sel = _mod("hisn_select")
        #  L1
        monkeypatch.setenv("WS_LOOP_WORKER", "off")
        assert sel.main(["--probe", "--as", "g67-owner"]) == 2 and sel.NOT_WORKER in capsys.readouterr().out
        monkeypatch.setenv("WS_LOOP_WORKER", "on")
        monkeypatch.setenv("SOURCE_FETCH", "false")
        assert sel.main(["--probe", "--as", "g67-owner"]) == 2 and egress.SOURCE_OFF in capsys.readouterr().out
        monkeypatch.setenv("SOURCE_FETCH", "true")
        _gate(monkeypatch, tmp_path, decided=False)
        monkeypatch.setattr(egress, "operating_rows", lambda: _rows)
        monkeypatch.setattr(egress, "_TRANSPORT", stand.transport())
        assert sel.main(["--probe", "--as", "g67-owner"]) == 2 and egress.NO_DECISION in capsys.readouterr().out
        assert stand.seen == []
        egress, _facts = _gate(monkeypatch, tmp_path)
        monkeypatch.setattr(egress, "operating_rows", lambda: _rows)
        monkeypatch.setattr(egress, "_TRANSPORT", stand.transport())
        #  L3's spies
        sel_before, wrote = p.read_bytes(), []
        monkeypatch.setattr(hisn, "write_selection", lambda *a, **k: wrote.append("selection"))
        monkeypatch.setattr(hisn_fetch, "run", lambda *a, **k: wrote.append("fetch"))
        #  L2
        assert sel.main(["--probe", "--as", "g67-owner"]) == 0
        out = capsys.readouterr().out
        assert [x for x, _k in stand.seen] == [
            "/v1/collections/hisn/books?limit=100", "/v1/collections/hisn/books/1/chapters?limit=100&page=1",
            "/v1/collections/hisn/books/1/chapters?limit=100&page=2", "/v1/collections/hisn/books/1/hadiths?limit=100&page=1"]
        assert [egress.count_today(f"{PROVIDER}:{op}") for op in ("hisn_books", "hisn_topics", "hisn_book_entries",
                                                                   "hisn_entry")] == [1, 2, 1, 0]
        assert out.count("PASS:") == 5 and "FAIL:" not in out, out
        for want in ("chapters page 1: keys [data, limit, next, previous, total]; data items 100; total 132; limit 100; "
                     "previous null; next 2", "chapters page 2:", "next null", "entries page 1:", "total 268",
                     "chapterId written as str-decimal 132", "bookNumber 1", "numberOfHadith 268",
                     "language item keys [chapterNumber, chapterTitle, ending, intro, lang]", "requests to the source: 4",
                     "with an English title: 132 of 132 (no title is shown)",
                     "item keys [bookNumber, chapterId, collection, hadith, hadithNumber]"):
            assert want in out, (want, out)
        assert SENTINEL not in out and "made-up" not in out and KEY not in out, out
        #  L3
        assert p.read_bytes() == sel_before and not store.exists() and wrote == []
        src = (ROOT / "scripts/hisn_select.py").read_text(encoding="utf-8")
        body = src[src.index("def probe("):src.index("def main(")]
        assert "write_selection" not in body and "hisn_fetch" not in body and "put_entries" not in body
    finally:
        stand.close()
    #  L4
    chapters = [chapter_item(n, t) for n, t, _i in G65.TOPIC_INDEX]
    for answers, want_calls, fail in (
            ({"hisn_books": lambda q: {"data": [BOOKS["data"][0]] * 2, "next": None}}, ["hisn_books"],
             "exactly one book"),
            ({"hisn_books": lambda q: BOOKS,
              "hisn_topics": lambda q: _paged([dict(c, chapterId="1.5") if c["chapterId"] == "1.00" else c
                                               for c in chapters], q["page"]),
              "hisn_book_entries": lambda q: _paged([entry_item(e, n) for e, n in SOURCE_ORDER], q["page"])},
             ["hisn_books", "hisn_topics", "hisn_topics", "hisn_book_entries"], "each of 1 to 132 once")):
        sel, asked, p = _fake_gate(monkeypatch, tmp_path, answers)
        assert sel.main(["--probe", "--as", "g67-owner"]) == 1
        out = capsys.readouterr().out
        assert [a for a, _pg in asked] == want_calls and re.search(r"FAIL: [^\n]*" + re.escape(fail), out), out


# ── the day's caps ───────────────────────────────────────────────────────────────────────────────────────────────────
def test_g67_caps_a_probe_a_run_and_one_retry_fit_each_operations_cap_and_all_fit_the_providers_200(
        monkeypatch, tmp_path):
    """Each operation's day's cap is exactly a probe's requests, a run's and one retry's (books 1+1+1, chapters 2+2+2,
    entries 1+3+3); an entry 150; together 166 of the provider's 200. Through the real gate: a probe, a run whose fetch
    is held back, and a retry (--replace) all go through, each operation then at its cap; one more list of books is
    refused by the gate before it is sent."""
    from agentic_core.religious_domain.worship import hisn, hisn_fetch
    G65.owners_selection()                               # G74: the tree holds the Owner's run, to its rules
    egress, stand, p, store, rows = _world(monkeypatch, tmp_path)
    ops = rows[PROVIDER]["operations"]
    assert {k: v["daily"] for k, v in ops.items()} == {"hisn_entry": 150, "hisn_books": 3, "hisn_topics": 6,
                                                       "hisn_book_entries": 7}
    assert sum(v["daily"] for v in ops.values()) == 166 <= rows[PROVIDER]["rate_limit"]["platform_daily"] == 200
    monkeypatch.setattr(hisn_fetch, "run", lambda principal: {"ok": True, "kept": 0, "outcomes": {}})
    try:
        sel = _mod("hisn_select")
        who = {"username": "g67-owner"}
        assert sel.probe(who)["ok"] is True
        assert sel.run(who)["ok"] is True
        assert sel.run(who, replace=True)["ok"] is True
        assert [egress.count_today(f"{PROVIDER}:{op}") for op in ("hisn_books", "hisn_topics", "hisn_book_entries")] \
            == [ops["hisn_books"]["daily"], ops["hisn_topics"]["daily"], ops["hisn_book_entries"]["daily"]]
        n = len(stand.seen)
        more = egress.fetch_source(PROVIDER, "hisn_books", {}, principal=who)
        assert (more["ok"], more["said"]) == (False, egress.OP_DAILY_CAP) and len(stand.seen) == n
        assert hisn.read_selection()["entries"]
    finally:
        stand.close()


# ── the register's convention ────────────────────────────────────────────────────────────────────────────────────────
def test_g67_admission_writes_the_register_in_its_own_convention_so_the_only_diff_is_the_admission_fields(
        monkeypatch, tmp_path, capsys):
    """L1 the shipped register is in its own convention: indent 1, LF, one final newline, ASCII. L2 admit (a tmp copy,
    typed back at a stand-in terminal): the file is still in that convention byte for byte (re-serialised it is the
    same bytes), no CR anywhere, and a line diff against the shipped file changes only the row's admission line and
    adds only its admission_decision lines. L3 the writer is opened with newline "\\n" (no CRLF translation on Windows)
    and asked for the final newline; the shared writer's defaults for every store are unchanged."""
    from agentic_core import config, owners_terminal as ot
    from agentic_core.ai import use_register
    shipped = (ROOT / "docs/PERMITTED_USE.json").read_bytes()
    #  L1
    assert b"\r" not in shipped and shipped.endswith(b"}\n") and not shipped.endswith(b"\n\n")
    assert (json.dumps(json.loads(shipped), indent=1) + "\n").encode("ascii") == shipped
    #  L2
    adm = _mod("source_admission")
    p = tmp_path / "g67_registers" / "PERMITTED_USE.json"
    p.parent.mkdir()
    p.write_bytes(shipped)
    monkeypatch.setattr(use_register, "PERMITTED_USE", p)
    monkeypatch.setattr(ot, "in_an_ai_session", lambda environ=None: False)
    monkeypatch.setattr(ot, "typed_at_a_terminal", lambda: True)
    monkeypatch.setattr("builtins.input", lambda prompt="": PROVIDER)
    opened = []
    real_fdopen = os.fdopen

    def spy(fd, *a, **k):
        opened.append(k.get("newline", "(default)"))
        return real_fdopen(fd, *a, **k)
    monkeypatch.setattr(os, "fdopen", spy)
    assert adm.main(["admit", PROVIDER]) == 0, capsys.readouterr().out
    after = p.read_bytes()
    assert b"\r" not in after and after.endswith(b"}\n") and not after.endswith(b"\n\n")
    assert (json.dumps(json.loads(after), indent=1) + "\n").encode("ascii") == after
    #  a line that only gains the comma JSON needs before the new last field is the same line
    norm = [ln.rstrip(",") for ln in shipped.decode().splitlines()], [ln.rstrip(",") for ln in after.decode().splitlines()]
    diff = [d for d in difflib.unified_diff(*norm, lineterm="", n=0) if not d.startswith(("---", "+++", "@@"))]
    today = datetime.date.today().isoformat()
    assert [d for d in diff if d.startswith("-")] == ['-   "admission": false'], diff
    assert [d for d in diff if d.startswith("+")] == ['+   "admission": true', '+   "admission_decision": {',
                                                       '+    "by": "the Owner"', f'+    "on": "{today}"', '+   }'], diff
    assert len(after.splitlines()) == len(shipped.splitlines()) + 4
    #  L3
    assert opened == ["\n"], opened
    import inspect
    sig = inspect.signature(config.atomic_write_json)
    assert sig.parameters["newline"].default is None and sig.parameters["final_newline"].default is False
    src = (ROOT / "scripts/source_admission.py").read_text(encoding="utf-8")
    assert 'atomic_write_json(p, doc, indent=1, newline="\\n", final_newline=True)' in src



def test_g67_admission_the_selection_the_run_writes_is_in_its_own_convention_too(monkeypatch, tmp_path):
    """Review 2: docs/HISN_SELECTION.json is the other tracked file the Owner's run writes on Windows (for a reviewed
    commit): written back unchanged it is the shipped bytes (indent 1, LF, one final newline), and its writer is opened
    with newline "\\n", so git shows the selection's changes only, never every line."""
    from agentic_core.religious_domain.worship import hisn
    shipped = hisn.SELECTION.read_bytes()
    assert b"\r" not in shipped and shipped.endswith(b"}\n") and not shipped.endswith(b"\n\n")
    p = tmp_path / "g67_selection_written.json"
    opened = []
    real_fdopen = os.fdopen

    def spy(fd, *a, **k):
        opened.append(k.get("newline", "(default)"))
        return real_fdopen(fd, *a, **k)
    monkeypatch.setattr(os, "fdopen", spy)
    hisn.write_selection(json.loads(shipped), p)
    assert opened == ["\n"], opened
    assert p.read_bytes() == shipped

# ── the pin ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g67_pin_the_owners_public_key_is_pinned_in_the_shape_owner_signing_reads():
    """The pin holds the public half the Owner's own new-key printed on their laptop on 2026-12-20, in the shape
    owner_signing.read_pin reads and new_key prints (state pinned, algorithm ed25519, public_key 64 hex; its about kept),
    LF with one final newline; it loads as an Ed25519 public key; no private key material; a protected path."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    from agentic_core import owner_signing as S
    raw = (ROOT / "docs/OWNER_SIGNING_KEY.json").read_bytes()
    assert b"\r" not in raw and raw.endswith(b"}\n") and b"PRIVATE KEY" not in raw.upper() and b"BEGIN" not in raw
    pin = S.read_pin()
    assert {k: pin[k] for k in ("state", "algorithm", "public_key")} == {
        "state": S.PINNED, "algorithm": S.ALGORITHM, "public_key": OWNER_PUBLIC_KEY}
    assert set(pin) - {"about"} == {"state", "algorithm", "public_key"}
    assert S.pinned_key() == bytes.fromhex(OWNER_PUBLIC_KEY)
    Ed25519PublicKey.from_public_bytes(S.pinned_key())
    src = (ROOT / "agentic_core/owner_signing.py").read_text(encoding="utf-8")
    assert 'json.dumps({"state": PINNED, "algorithm": ALGORITHM, "public_key": pub}, indent=1)' in src
    prot = json.loads((ROOT / "docs/PROTECTED_PATHS.json").read_text(encoding="utf-8"))
    assert "docs/OWNER_SIGNING_KEY.json" in {p["glob"] for p in prot["paths"]}
    #  a record no key of the Owner's signed does not verify against the pin
    assert not S.verify_record({"kind": "made-up", "signature": "0" * 128})


# ── the rows and documents ───────────────────────────────────────────────────────────────────────────────────────────
def test_g67_census_rows_and_documents_carry_the_sitting_and_the_probe_is_the_first_step():
    rows = {r["id"]: r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    #  CHANGED ON PURPOSE (G101, W3426): FU-2884 closed on the Owner's ruling of 23 Dec 2026 (sheet A18): its run
    #  is done; its note keeps the sitting's record
    assert (rows["FU-2884"]["status"], rows["FU-2884"].get("closed_by")) in (("open", None), ("done", "W3426")) \
        and "G67" in rows["FU-2884"]["note"] and "--probe" in \
        rows["FU-2884"]["note"] and "75a" in rows["FU-2884"]["note"]
    #  CHANGED ON PURPOSE (G151, W3491): FU-2763 closed on its run in CI with the real library; its note keeps the sittings'
    assert (rows["FU-2763"]["status"], rows["FU-2763"].get("closed_by")) in (("open", None), ("done", "W3491")) and "G67" in rows["FU-2763"]["note"] and "stand-in" in \
        rows["FU-2763"]["note"] and "POSIX" in rows["FU-2763"]["note"]
    assert "G67" in rows["FU-2453"]["note"] and OWNER_PUBLIC_KEY[:16] in rows["FU-2453"]["note"]
    assert "G67" in rows["FU-2685"]["note"]
    dep = (ROOT / "docs/DEPLOYMENT.md").read_text(encoding="utf-8")
    i = dep.index("THE FIRST STEP OF THE OWNER'S NEXT")
    assert dep.index("python scripts/hisn_select.py --probe --as <account>", i) < dep.index(
        "(`python scripts/hisn_select.py --as <account>`)", i)
    for rel in ("scripts/hisn_select.py", "integration_tests/test_g67_hisn_chapters.py",
                "agentic_core/religious_domain/worship/hisn.py"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert not G65._ARABIC.search(text), (rel, "Arabic script")
        assert "sunnah.com/" not in text.lower() or rel.startswith("integration_tests"), rel
        assert not re.search("(/" + "home/|/" + "Users/|C:" + r"\\" + "Users)", text), rel


def test_g67_probe_reports_a_non_list_where_a_list_is_expected_as_a_fail_never_a_crash(monkeypatch, tmp_path, capsys):
    """G67 review 1: a hostile or changed answer that sends a number or an object where the source sends a list (a
    book's names, a chapter's languages, an entry's hadith) is reported by the probe as structure and a FAIL (exit 1),
    never an uncaught error (whose exit 1 would read as a FAIL with no lines); nothing is written either way."""
    chapters = [chapter_item(n, t) for n, t, _i in G65.TOPIC_INDEX]
    items = [entry_item(e, n) for e, n in SOURCE_ORDER]
    book1 = BOOKS["data"][0]
    for bad in (5, 1.5, {"lang": "en"}):
        for answers in (
                {"hisn_books": lambda q, b=bad: dict(BOOKS, data=[dict(book1, book=b)])},
                {"hisn_books": lambda q: BOOKS,
                 "hisn_topics": lambda q, b=bad: _paged([dict(c, chapter=b) for c in chapters], q["page"]),
                 "hisn_book_entries": lambda q: _paged(items, q["page"])},
                {"hisn_books": lambda q: BOOKS, "hisn_topics": lambda q: _paged(chapters, q["page"]),
                 "hisn_book_entries": lambda q, b=bad: _paged([dict(h, hadith=b) for h in items], q["page"])}):
            sel, asked, p = _fake_gate(monkeypatch, tmp_path, answers)
            before = p.read_bytes()
            assert sel.main(["--probe", "--as", "g67-owner"]) == 1, (bad, asked)
            out = capsys.readouterr().out
            assert "FAIL:" in out and "requests to the source:" in out, out
            assert p.read_bytes() == before
