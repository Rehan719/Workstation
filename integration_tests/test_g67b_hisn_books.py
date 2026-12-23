"""G67b (the fix of the Owner's laptop sitting of 2026-12-20, duas retry 2, the third finding; FU-2884): the source's
list of books for Hisn al-Muslim holds TWO items, an introduction (bookNumber a string that is not digits,
hadithStartNumber 0, hadithEndNumber 0, numberOfHadith 0) and book "1" (1 to 267, numberOfHadith 268: 75a is the one
more). The selector and its probe ignore the introduction and take the one book with entries; anything else still
refuses whole.

Guards: the Owner's shape passes the book step (test_g67b_books_the_owners_shape_), the refusals
(test_g67b_books_refuses_), and the documents (test_g67b_census_). NOTHING CONNECTS OUTWARD: the source is G65's
stand-in on the loopback (127.0.0.1) answering made-up placeholder words, or a stand-in for the gate itself; no real dua
text, Arabic or English, and no title of the source is in this file."""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

import test_g65_hisn_duas as G65  # noqa: E402
from test_g65_hisn_duas import BOOKS  # noqa: E402
from test_g67_hisn_chapters import SENTINEL, _fake_gate, _mod, _sentinel_items, _world  # noqa: E402

INTRO_NO = "zq-intro-number"            # the introduction's bookNumber: a made-up non-digit string, never printed


def _intro(**over):
    b = {"bookNumber": INTRO_NO, "book": [{"lang": "en", "name": f"{SENTINEL} intro"}, {"lang": "ar", "name": None}],
         "hadithStartNumber": 0, "hadithEndNumber": 0, "numberOfHadith": 0}
    b.update(over)
    return b


def _list(*items, **over):
    page = {"data": list(items), "total": len(items), "limit": 100, "previous": None, "next": None}
    page.update(over)
    return page


def _owners_shape(book1=None):
    """The list as the Owner's probe of 2026-12-20 read it: the introduction, then book "1" (1 to 267, 268 entries)."""
    return _list(_intro(), book1 or BOOKS["data"][0])


# ── the Owner's shape passes ─────────────────────────────────────────────────────────────────────────────────────────
def test_g67b_books_the_owners_shape_passes_the_book_step_and_the_whole_run(monkeypatch, tmp_path, capsys):
    """L1 the list as read on 2026-12-20 (an introduction and book "1", total 2, next null; either order) gives book
    "1"; its numberOfHadith 268 over 1 to 267 is accepted (the count is not compared with the range; 75a is the one
    more). L2 the probe through the real gate against the stand-in serving that list: every check PASSES (exit 0), it
    reports the ignored introduction by count and key names only, never its number or name. L3 the run then reads the
    chapters (1 to 132) and the entries (1 to 267 and 75a) exactly as before and chooses: the book step no longer
    refuses this shape."""
    from agentic_core.religious_domain.worship import hisn
    G65.owners_selection()                               # G74: the tree holds the Owner's run, to its rules
    sel = _mod("hisn_select")
    book1 = BOOKS["data"][0]
    assert (book1["hadithStartNumber"], book1["hadithEndNumber"], book1["numberOfHadith"]) == (1, 267, 268)
    #  L1
    assert sel.the_book(_owners_shape()) == "1" and sel.read_books(_owners_shape()) == ("1", 1)
    assert sel.the_book(_list(book1, _intro())) == "1"
    assert sel.the_book(_list(_intro(), _intro(bookNumber=""), book1)) == "1"
    assert hisn.ENTRIES == 268 and len(sel.expected_ids()) == 268 and "75a" in sel.expected_ids()
    #  L2
    _sentinel_items(monkeypatch)
    monkeypatch.setattr(G65, "BOOKS", _owners_shape(G65.BOOKS["data"][0]))
    egress, stand, p, store, _rows = _world(monkeypatch, tmp_path)
    try:
        assert sel.main(["--probe", "--as", "g67b-owner"]) == 0
        out = capsys.readouterr().out
        assert out.count("PASS:") == 5 and "FAIL:" not in out, out
        assert "PASS: exactly one book with entries" in out, out
        assert "books page 1: keys [data, limit, next, previous, total]; data items 2; total 2" in out, out
        assert "books: introductions with no entries ignored: 1; their item keys [book, bookNumber, hadithEndNumber, " \
               "hadithStartNumber, numberOfHadith]" in out, out
        assert "a book: bookNumber str-other 1; hadithStartNumber 0; hadithEndNumber 0; numberOfHadith 0" in out, out
        assert "a book: bookNumber 1; hadithStartNumber 1; hadithEndNumber 267; numberOfHadith 268" in out, out
        assert INTRO_NO not in out and SENTINEL not in out and "made-up" not in out, out
        assert [x for x, _k in stand.seen][:2] == ["/v1/collections/hisn/books?limit=100",
                                                   "/v1/collections/hisn/books/1/chapters?limit=100&page=1"]
        #  L3
        out = sel.run({"username": "g67b-owner"})
        assert out["ok"] is True and out["requests"] == 6, out
        chosen = hisn.read_selection()["entries"]
        assert {e["topic_id"] for e in chosen} == {f"hisn-topic-{n}" for n in range(1, 133)}
        assert all(re.fullmatch(r"hisn:([1-9][0-9]{0,2}|75a)", e["ref"]) for e in chosen)
    finally:
        stand.close()


# ── the refusals ─────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g67b_books_refuses_a_second_book_none_or_an_introduction_with_entries(monkeypatch, tmp_path, capsys):
    """Each refuses NO_BOOK after the one request, writing nothing, and the probe says FAIL on the book check (exit 1):
    L1 a second book with entries; L2 no book with entries (the introduction alone, or two); L3 an introduction that is
    not the empty shape (entries counted, a start or end not 0, a count written as false or a string, no bookNumber
    string); L4 the one book without entries counted, or a total that is not the list's length."""
    G65.owners_selection()                               # G74: the tree holds the Owner's run, to its rules
    book1 = BOOKS["data"][0]
    cases = {
        "L1 two books": _list(_intro(), book1, dict(book1, bookNumber="2", hadithStartNumber=1, hadithEndNumber=9,
                                                    numberOfHadith=9)),
        "L1 two books, no intro": _list(book1, dict(book1, bookNumber="2")),
        "L2 intro alone": _list(_intro()),
        "L2 two intros": _list(_intro(), _intro()),
        "L2 empty": _list(),
        "L3 intro with entries": _list(_intro(numberOfHadith=1), book1),
        "L3 intro with a range": _list(_intro(hadithEndNumber=5), book1),
        "L3 intro starting at 1": _list(_intro(hadithStartNumber=1), book1),
        "L3 intro count false": _list(_intro(numberOfHadith=False), book1),
        "L3 intro count a string": _list(_intro(numberOfHadith="0"), book1),
        "L3 intro count missing": _list({k: v for k, v in _intro().items() if k != "numberOfHadith"}, book1),
        "L3 intro number not a string": _list(_intro(bookNumber=0), book1),
        "L4 book without a count": _list(_intro(), {k: v for k, v in book1.items() if k != "numberOfHadith"}),
        "L4 book count a string": _list(_intro(), dict(book1, numberOfHadith="268")),
        "L4 total 1 of 2": _list(_intro(), book1, total=1),
        "L4 a next page": _list(_intro(), book1, next=2),
    }
    sel = _mod("hisn_select")
    for name, books in cases.items():
        assert sel.the_book(books) is None, name
        sel, asked, p = _fake_gate(monkeypatch, tmp_path, {"hisn_books": lambda q, b=books: b})
        before = p.read_bytes()
        out = sel.run({"username": "g67b-owner"})
        assert out["said"] == sel.NO_BOOK and asked == [("hisn_books", None)] and out["requests"] == 1, (name, out)
        assert p.read_bytes() == before, name
        asked.clear()
        assert sel.main(["--probe", "--as", "g67b-owner"]) == 1, name
        text = capsys.readouterr().out
        assert asked == [("hisn_books", None)] and "FAIL: exactly one book with entries" in text, (name, text)
        assert INTRO_NO not in text and SENTINEL not in text, (name, text)


# ── the documents ────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g67b_census_the_note_and_the_row_carry_the_third_finding():
    """docs/DEPLOYMENT.md's hisn note says an introduction with no entries is ignored (and no longer 'exactly one
    book' alone); FU-2884's note records the third finding of 2026-12-20 and G67b's fix."""
    dep = (ROOT / "docs/DEPLOYMENT.md").read_text(encoding="utf-8")
    assert "G67b" in dep and "introduction with no entries" in dep
    rows = json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))
    rows = rows["items"]
    note = next(r for r in rows if r.get("id") == "FU-2884")["note"]
    assert "G67b" in note and "introduction" in note and "numberOfHadith 268" in note
    src = (ROOT / "scripts/hisn_select.py").read_text(encoding="utf-8")
    code = src[src.index("def read_books("):src.index("def the_book(")].split('"""')[2]
    assert "hadithEndNumber" not in code and "hadithStartNumber" not in code   # the one book's range never consulted
