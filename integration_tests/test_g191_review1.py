"""G191 review 1 (W3535): the font's licence is kept with it, and a scholar's yes to the drawing opens no text."""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys

from test_g184_pinned_quran import KEPT, MINE, ROUTES, _name, client, people, place  # noqa: F401

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_g191r1_the_fonts_licence_is_in_the_tree_that_ships_and_one_that_is_not_there_is_not_claimed(tmp_path):
    """L1 git keeps the font and its licence (the licence was named by the register, the pack and the page, and git had left it
    out as a .txt: the page build failed on a clean copy, and the font stood without its licence). L2 the census names a licence
    file only where the tree keeps that very file."""
    row = next(r for r in json.loads((ROOT / "docs/SOURCES.json").read_text(encoding="utf-8"))["rows"] if r["id"] == "sil-scheherazade-new-licence")
    (font, _d), (licence, _t) = *row["font"]["carried"].items(), *row["font"]["licence_file"].items()
    kept = lambda *rel: subprocess.run(["git", "ls-files", "--", *rel], cwd=ROOT, capture_output=True, text=True, timeout=60).stdout.split()  # noqa: E731
    assert sorted(kept(font, licence)) == sorted([font, licence])
    sys.path.insert(0, str(ROOT / "scripts"))
    import capability_census as census
    for rel in ("docs/SOURCES.json", font):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_bytes((ROOT / rel).read_bytes())
    git = lambda *a: subprocess.run(["git", *a], cwd=tmp_path, check=True, timeout=60)                                 # noqa: E731
    git("init", "-q")
    git("add", "-A")
    (without,) = census._fonts(tmp_path)["rows"]
    (tmp_path / licence).write_bytes((ROOT / licence).read_bytes())
    (untracked,) = census._fonts(tmp_path)["rows"]
    git("add", "-A")
    (whole,) = census._fonts(tmp_path)["rows"]
    assert [r["licence_files"] for r in (without, untracked, whole)] == [[], [], [licence]]


def test_g191r1_a_scholars_yes_to_how_the_signs_are_drawn_opens_no_text_to_anybody(people, place):
    """L1 the drawing's question approved by the scholar at the decide route: every route answers a signed-up account and a
    visitor as before, with no word of the file, and the file is still said to be unconfirmed. L2 the scholar's own yes to the
    file opens it, so the check can see an opening."""
    from agentic_core.religious_domain import passages, pinned_text as pt
    (font, _d), = passages.register_rows()[pt.FONT_ROW]["font"]["carried"].items()
    (place.root / font).parent.mkdir(parents=True)
    (place.root / font).write_bytes((ROOT / font).read_bytes())
    people.sr.add_scholar(_name("scholar"), "Made-up scholar", "made up", "the Owner")
    pt.submit_for_review()
    assert pt.submit_signs_for_review() == (pt.SIGNS_KEY, people.sr.IN_REVIEW)
    answers = lambda: {(who, name): (r.status_code, MINE in r.text) for who in ("signed_up", None)                     # noqa: E731
                       for name, (m, url, body) in ROUTES.items() if name in ("chapter", "verse", "practice", "similar")
                       for r in [people.ask(who, m, url, body)]}
    before = answers()
    assert not any(shown for _s, shown in before.values())
    rec = people.sr._load(people.sr._review_path())[pt.SIGNS_KEY]
    r = people.ask("scholar", "POST", "/api/v1/scholar-review/decide", {
        "content_key": pt.SIGNS_KEY, "scholar_id": _name("scholar"), "approve": True, "note": "", "seen_hash": rec["body_hash"]})
    assert r.status_code == 200 and r.json()["record"]["state"] == "approved", r.text[:300]
    assert answers() == before and pt.confirmation() is None and pt.note() == pt.NOT_CONFIRMED
    assert people.confirm().status_code == 200 and answers()[("signed_up", "verse")] == (200, True)


def test_g191r1_at_large_text_on_a_phone_the_margins_give_way_and_a_wide_word_can_be_scrolled_to():
    """A long word ran out of the reader's line to the left at 200% text, where a left-to-right page cannot be scrolled, and its last
    letters were cut off (4:75, 52 pixels; measured in a browser, with the numbers in the row FU-3620). The rule is held here.
    The card round the box and the verse's own margin give way too: on the tafsir page they left the verse 17 pixels."""
    css = " ".join((ROOT / "apps/workstation-superapp/src/index.css").read_text(encoding="utf-8").split())
    assert css.count("@media (max-width: 16em) { .ws-short-scrolls > main, *:not(ol):has(> * > .verse-text), *:has(> .verse-text) "
                     "{ padding-inline: 0.25rem; } .verse-text { display: block; padding-inline: 0; overflow-x: auto; padding-block: 0.5em; } }") == 1
