"""G187 review 2 (P6.18) - WHAT THE PINNED FILE'S OWN NOTICE ASKS FOR IS DONE WHEREVER ITS WORDS ARE SHOWN, AND COMPARING WITH
THE WHOLE TEXT HOLDS NOBODY UP.

No word of the text is written here and none is printed: verses are read from the file by number, and assertions compare
counts, digests and yes or no. The accounts and listings are made up; nothing connects outward; no switch or hold is changed."""
from __future__ import annotations

import json
import pathlib
import random
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentic_core.ai import quran_arabic_gate as Q  # noqa: E402
from agentic_core.economy import not_for_sale as N  # noqa: E402

APP = ROOT / "apps/workstation-superapp/src/components"


def _row():
    rows = json.loads((ROOT / "docs/SOURCES.json").read_text(encoding="utf-8"))["rows"]
    return next(r for r in rows if r["id"] == "tanzil-text-licence")


def test_g187r2_the_memory_palace_gives_the_files_notice_and_its_publishers_page_with_every_verse_it_shows(monkeypatch):
    """C1 a palace that shows a verse of the file says whom it credits: the file's own notice lines and the page to link to.
    C2 one that shows none (nothing placed, only a withheld verse 1, or no file pinned) credits nobody."""
    from agentic_core.religious_domain.immersive import palace
    first = palace.loci()[0]["locus_id"]

    def answer(*passage):
        return palace._answer({"palace_id": "pal-made-up", "placements": {
            first: dict(zip(("surah", "ayah_from", "ayah_to"), passage))} if passage else {}}, {"username": "made-up-reader"})
    got = answer(112, 1, 3)
    assert [v["text_arabic"] is None for v in got["walk"][0]["verses"]] == [True, False, False]
    assert got["source"] == Q.source_said() and got["source"]["row"] == "tanzil-text-licence"
    assert got["source"]["page"].startswith("https://tanzil.net/")
    for line in ("Tanzil Quran Text (Uthmani, Version 1.1)", "Copyright (C) 2007-2026 Tanzil Project",
                 "License: Creative Commons Attribution 3.0"):
        assert line in got["source"]["notice"].split("\n"), line
    assert answer()["source"] is None and answer(112, 1, 1)["source"] is None
    monkeypatch.setattr(Q, "tracked_pins", lambda root=None: {})
    assert Q.source_said() is None and answer(112, 2, 2)["source"] is None


def test_g187r2_every_page_that_draws_the_files_words_draws_its_credit_as_a_link():
    """The two components that draw the file's words use the one credit, and the credit holds a link (each is also rendered in
    its own page test). A new drawing of these answers joins the list here."""
    quoted = (APP / "qep/QuotedText.tsx").read_text(encoding="utf-8")
    palace = (APP / "immersive/MemoryPalace.tsx").read_text(encoding="utf-8")
    assert "<a href={source.page}" in quoted and 'data-testid="qep-quote-source" className="text-xs text-ink-muted"><SourceCredit source={answer.source} />' in quoted
    assert 'data-testid="memory-palace-source" className="text-xs text-ink-muted"><SourceCredit source={source} />' in palace and "source={answer.source}" in palace
    asks = {p.relative_to(APP).as_posix() for p in APP.rglob("*.tsx") if ".test." not in p.name
            and any(w in p.read_text(encoding="utf-8") for w in ("/api/v1/quran/quotes?", "PALACE_ROUTE)"))}
    assert asks == {"qep/QuotedText.tsx", "immersive/MemoryPalace.tsx"}


def test_g187r2_the_licence_row_answers_each_condition_of_the_files_own_notice():
    said = " ".join(x[1:].strip() for x in (ROOT / "docs/quran/tanzil-uthmani-v1.1.txt").read_text(encoding="utf-8").splitlines()
                    if x.startswith("#"))
    said = " ".join(said.split())
    asked = {"unchanged": "CHANGING IT IS NOT ALLOWED", "source_and_link": "a link is made to tanzil.net",
             "notice_kept": "This copyright notice shall be included", "updates": "Please check updates at"}
    has = _row()["notice_conditions"]
    for key, words in asked.items():
        assert words in said and len(has[key]) > 40, key
    assert "commercial" not in said.lower() and "awaited" in has["not_in_the_notice"] and "Nothing on the platform does this" in has["updates"]
    assert _row()["asked"]["answer"] is None, "an answer from the publisher moves not_in_the_notice too"
    assert "newer version" in (ROOT / "docs/OWNER_SITTINGS.md").read_text(encoding="utf-8")


def test_g187r2_no_standing_text_says_the_file_is_not_in_the_tree():
    for rel in ("docs/PREVIEW_CHECKLIST.json", "agentic_core/religious_domain/study_companion/__init__.py"):
        text = " ".join((ROOT / rel).read_text(encoding="utf-8").split())
        assert "until the text file is pinned" not in text and "no dataset is pinned in this tree" not in text, rel


def _walked(verses, by_word, by_letter):
    """The comparison as it was before review 2, verse by verse: what the prepared one must answer."""
    return any(any(r in by_word for r in N._runs(v, N.SOURCE_TEXT_WORDS))
               or any(r in by_letter for r in N._runs("".join(v), N.SOURCE_TEXT_LETTERS)) for v in verses)


def test_g187r2_the_priced_door_answers_as_walking_every_verse_does_and_walks_none_for_a_plain_text(monkeypatch):
    """P1 cuts of 3 to 7 words and of 15 to 24 letters at any place of any verse, with other letters round them: the prepared
    comparison gives the walk's own answer, both answers met often. P2 a plain Arabic text makes no verse be walked again: a
    page that lists 60 priced Arabic listings held everybody up for about 2 seconds."""
    whole, unread = N._pinned_verses()
    assert whole is not None and unread is False
    verses = [tuple(N._bare(v)) for v in Q.dataset().values()]
    pick, seen, other = random.Random(187), {True: 0, False: 0}, chr(0x638)
    for k in range(160):
        v = pick.choice(verses)
        by_word, by_letter = set(), set()
        if k % 2:
            size = pick.randint(3, 7)
            i = pick.randrange(max(1, len(v) - size + 1))
            by_word = set(N._runs(v[i:i + size], N.SOURCE_TEXT_WORDS))
        else:
            joined, size = "".join(v), pick.randint(15, 24)
            i = pick.randrange(max(1, len(joined) - size + 1))
            by_letter = set(N._runs(other * pick.randint(0, 9) + joined[i:i + size] + other * 5, N.SOURCE_TEXT_LETTERS))
        want = _walked(verses, by_word, by_letter)
        assert N._in_whole(whole, by_word, by_letter) is want, k
        seen[want] += 1
    assert min(seen.values()) > 20, seen
    monkeypatch.setattr(N, "_fetched_verses", lambda: ((), False))
    walked, runs = [], N._runs
    monkeypatch.setattr(N, "_runs", lambda seq, n: walked.append(1) or runs(seq, n))
    plain = " ".join(chr(0x62A) + chr(0x628 + i) for i in range(1, 10)) + " " + " ".join([other * 3] * 9)
    assert N.source_text_in(plain) is None
    assert len(walked) < 200, (len(walked), "runs were cut: every verse was walked again")


def test_g187r2_the_box_run_on_the_laptop_is_said_to_rest_on_a_report():
    plan = " ".join((ROOT / "docs/FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8").split())
    assert "No record file of the laptop's runs is in the tree: they stand on that session's report alone." in plan


def test_g187r2_the_question_for_the_scholar_opens_in_plain_words():
    row = next(r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"] if r["id"] == "FU-3540")
    plain = row["why"].split("BACKGROUND:")[0]
    assert plain.startswith("THE QUESTION") and all(f"({n})" in plain for n in (1, 2, 3))
    for jargon in ("byte", "digest", "SHA", "1:1", "gate", "OPENING", "pinned"):
        assert jargon not in plain, jargon


def test_g187r2_the_missing_font_is_the_owners_open_question_until_one_is_carried():
    """A device's own font drew a verse without its last letter (FU-3541). While the platform carries no font file, the row
    stays open and both lists for the Owner name it."""
    carried = [p for p in (ROOT / "apps/workstation-superapp").rglob("*") if p.suffix.lower() in (".woff", ".woff2", ".ttf", ".otf")
               and "node_modules" not in p.parts and "dist" not in p.parts]
    row = next(r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"] if r["id"] == "FU-3541")
    #  CHANGED ON PURPOSE (G191, W3535): the Owner answered on 2026-12-27 and a font is carried; an answered row leaves the
    #  lists (w594), and the scholar's question on the drawing (FU-3621) stands there in its place
    assert row["slot"] == "OWNER" and (row["status"] == "done") is bool(carried)
    asked = "FU-3621 (G191" if carried else "FU-3541 (G187 review 2"
    for rel in ("docs/FABLE_DELIVERY_PROMPT.md", "docs/RESUME_ON_MY_MACHINE.md"):
        assert asked in (ROOT / rel).read_text(encoding="utf-8"), rel


def test_g187r2_a_verse_typed_without_its_marks_is_found_wherever_it_is_written(tmp_path):
    """The content scan read marked runs only, so a verse typed bare passed in any file. C1 a verse with its marks off, typed in
    a page or built from code points, is a finding; C2 three of its words, and other Arabic words, are none; C3 a phrase held for
    a scholar is not told twice; C4 no word is in what is said."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import quran_content_scan as scan
    import unicodedata
    bare = "".join(c for c in Q.dataset()[(2, 255)] if unicodedata.category(c) not in ("Mn", "Me", "Cf")).split()[:12]
    other = " ".join("".join(chr(0x628 + (i + j) % 7) for j in range(4)) for i in range(9))
    files = {"src/Page.tsx": "export const x = '" + " ".join(bare) + "';\n",
             "src/built.py": "x = " + ascii(" ".join(bare)) + "\n",
             "src/chr.py": "x = " + " + ".join(f"chr({ord(c)})" for c in " ".join(bare)) + "\n",
             "notes/few.md": " ".join(bare[:3]) + "\n", "notes/other.md": other + "\n"}
    for rel, text in files.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(text, encoding="utf-8")
    pin = next(iter(scan.DATASET_PINS))
    (tmp_path / pin).parent.mkdir(parents=True)
    (tmp_path / pin).write_bytes((ROOT / pin).read_bytes())
    got = scan.scan(tmp_path, files=[pin, *files], allowed={}, held={})
    assert sorted(f["path"] for f in got["findings"]) == ["src/Page.tsx", "src/built.py", "src/chr.py"]
    assert {f["kind"] for f in got["findings"]} == {scan.BARE_QUOTED} and scan.BARE_QUOTED.isascii()
    marked = Q.dataset()[(2, 255)]
    assert scan.bare_quote("notes/held.md", marked, {}) and not scan.bare_quote(
        "notes/held.md", marked, {scan.run_id(p): 1 for p in scan.phrases(marked)})
