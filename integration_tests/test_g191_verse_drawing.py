"""G191 (W3535) - HOW A VERSE IS DRAWN: one font list, one line height, never bold, a pause sign on its word's line, and a phone
whose bars give way at large text. Drawing only: no word of the text is written here, and none is changed.

The behaviour itself is held in components/qep/VerseText.test.tsx (every verse of the pinned file, character for character)."""
from __future__ import annotations

import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "apps/workstation-superapp/src"
#  an opening tag, its props as written (braces one inside another are followed two deep), and what stands in the element
TAG = re.compile(r"<(p|span|div|blockquote|textarea)\b((?:[^<>{}]|=>|\{(?:[^{}]|\{[^{}]*\})*\})*)>")
#  Arabic that is no verse, each with why it is not drawn through VerseText
NOT_A_VERSE = {
    ("components/immersive/Articulation.tsx", "glyphOf(l.code_point)"): "one letter",
    ("components/HearYourself.tsx", "words[cue]"): "one word at a time, and test_w1775_ allows that file no import",
    ("components/qep/Worship.tsx", "d.arabic"): "a dua from its own source, none yet",
    ("pages/domains/QEPReligionHub.tsx", "ayah.surah_name"): "a surah's name",
}
#  the fields in which the server sends a verse, or a part of one
FIELD = re.compile(r"\{\s*\w+\.(?:text_arabic|arabic_text|arabic|basmala|shared)\s*\}")


def _nodes(text):
    for m in TAG.finditer(text):
        if 'lang="ar"' in m.group(0) or "font-arabic" in m.group(0):
            yield m.group(1), m.group(0), text[m.end():text.index("</" + m.group(1) + ">", m.end())] if not m.group(0).endswith("/>") else ""


def _pages():
    return {p.relative_to(SRC).as_posix(): p.read_text(encoding="utf-8") for p in sorted(SRC.rglob("*.tsx")) if ".test." not in p.name}


def _faults(pages):
    """Each place that draws Arabic otherwise than the rule, and how many verses are drawn by it."""
    out, verses = [], 0
    for rel, t in pages.items():
        for name, tag, body in _nodes(t):
            if 'lang="ar"' not in tag or "font-arabic" not in tag:
                out.append((rel, "not the one Arabic font list, or no lang"))
            if name == "textarea" or any(r == rel and w in body for r, w in NOT_A_VERSE):
                continue
            verses += 1
            if "<VerseText " not in body and "<VerseWords " not in body:
                out.append((rel, "a verse not drawn through VerseText"))
            if "leading-verse" not in tag:
                out.append((rel, "not the verse's line height"))
            if re.search(r"font-(?:bold|black|semibold|extrabold|medium)", tag):
                out.append((rel, "a verse in bold"))
        for m in FIELD.finditer(t):
            if t[:m.start()].endswith("<VerseText text=") or any(r == rel and w in m.group(0) for r, w in NOT_A_VERSE):
                continue
            out.append((rel, "a verse's field drawn by itself"))
    return out, verses


def test_g191_every_verse_on_every_page_takes_the_one_font_list_the_line_height_and_keeps_its_signs():
    faults, verses = _faults(_pages())
    assert faults == [] and verses >= 16, (faults, verses)
    pages = _pages()
    for (rel, what), why in NOT_A_VERSE.items():
        assert why and any(what in body for _n, _t, body in _nodes(pages[rel])), (rel, what)     # no exception outlives its place
    #  the check itself sees each fault
    good = '<p aria-hidden="true" lang="ar" dir="rtl" className="leading-verse font-arabic"><VerseText text={v.text_arabic} /></p>'
    assert _faults({"x.tsx": good}) == ([], 1)
    for a, b in ((" font-arabic", ""), ("leading-verse ", ""), ("leading-verse", "leading-verse font-bold"), (' lang="ar"', ""),
                 ("<VerseText text={v.text_arabic} />", "{v.text_arabic}")):
        assert _faults({"x.tsx": good.replace(a, b)})[0], (a, b)
    assert _faults({"x.tsx": "<p>{v.text_arabic}</p>"})[0]


def test_g191_the_line_height_and_the_font_list_come_from_the_token_file_and_no_font_is_carried():
    """2.4 is the measured height at which no line of the whole text touches the next in the fonts tried but one (FU-3541)."""
    type_ = json.loads((ROOT / "docs/DESIGN_TOKENS.json").read_text(encoding="utf-8"))["type"]
    assert type_["line_heights"]["verse"] == "2.4" and type_["fonts"]["arabic"][-1] == "serif"
    config = (ROOT / "apps/workstation-superapp/tailwind.config.js").read_text(encoding="utf-8")
    assert "lineHeight: tokens.type.line_heights," in config and "fontFamily: tokens.type.fonts," in config
    css = (SRC / "index.css").read_text(encoding="utf-8")
    assert "@font-face" not in css and "word-spacing" not in css and "cv78" not in css      # they come with the font, if it is chosen


def test_g191_on_a_phone_at_large_text_the_bars_scroll_away_with_the_page():
    """At 200% text on a 375 by 667 phone the fixed bars left 64 of 667 pixels to the page. G185's rule for a short window
    (test_fu3514_) takes it in by the reader's own text size, in one rule."""
    css = (SRC / "index.css").read_text(encoding="utf-8")
    assert css.count("(max-height: 30em)") == css.count("@media (max-height: 560px), (max-height: 30em) {\n  .ws-short-scrolls {") == 1
