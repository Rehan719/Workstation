"""G191 (W3535) - HOW A VERSE IS DRAWN: one font, one line height, never bold, a pause sign on its word's line, and a phone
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
            if "verse-text" not in tag:
                out.append((rel, "not the font carried for the Qur'an's text"))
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
    good = '<p aria-hidden="true" lang="ar" dir="rtl" className="leading-verse font-arabic verse-text"><VerseText text={v.text_arabic} /></p>'
    assert _faults({"x.tsx": good}) == ([], 1)
    for a, b in ((" font-arabic", ""), (" verse-text", ""), ("leading-verse ", ""), ("leading-verse", "leading-verse font-bold"), (' lang="ar"', ""),
                 ("<VerseText text={v.text_arabic} />", "{v.text_arabic}")):
        assert _faults({"x.tsx": good.replace(a, b)})[0], (a, b)
    assert _faults({"x.tsx": "<p>{v.text_arabic}</p>"})[0]


def test_g191_the_font_is_the_makers_own_file_with_its_licence_and_is_used_for_the_quran_text_only():
    """F1 the one font file and its licence are the bytes the register row names, and the row says the file is the maker's own.
    F2 one load rule, from this server; the settings stand on .verse-text alone. F3 the class stands on a verse and on nothing
    else. F4 the census, the SBOM export and the licence pack each name it, and an unknown file is said to be unknown. F5 its
    licence can be opened from a page."""
    import hashlib
    import sys
    sha = lambda rel: hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
    row = next(r for r in json.loads((ROOT / "docs/SOURCES.json").read_text(encoding="utf-8"))["rows"] if r["id"] == "sil-scheherazade-new-licence")
    font = row["font"]
    (file, digest), (text, text_digest) = *font["carried"].items(), *font["licence_file"].items()
    assert (sha(file), sha(text)) == (digest, text_digest)
    assert digest == font["from"]["files"]["web/ScheherazadeNew-Regular.woff2"] and (row["licence"], font["version"]) == ("OFL-1.1", "4.500")
    words = " ".join((ROOT / text).read_text(encoding="utf-8").split())
    assert " ".join(row["notice"].split()) in words and words.count("SIL OPEN FONT LICENSE Version 1.1") == 1
    assert row["decided"]["on"] == "2026-12-27" and row["decided"]["said"] == "Yes, use this font"
    type_ = json.loads((ROOT / "docs/DESIGN_TOKENS.json").read_text(encoding="utf-8"))["type"]
    assert type_["line_heights"]["verse"] == "2.4"
    css = " ".join((SRC / "index.css").read_text(encoding="utf-8").split())
    assert css.count("@font-face {") == 1 and 'src: url("./assets/fonts/ScheherazadeNew-Regular.woff2") format("woff2");' in css
    assert ('.verse-text { font-family: "Scheherazade New 4.500", theme("fontFamily.arabic"); font-weight: 400; '
            'font-feature-settings: "cv78" 2; font-synthesis: none; word-spacing: 0.3em; }') in css
    assert css.count("cv78\" 2;") == css.count("word-spacing: 0.3em;") == 1 and "Scheherazade New 4.500" not in json.dumps(type_)
    ours = {(rel, body.strip()) for rel, t in _pages().items() for _n, tag, body in _nodes(t) if "verse-text" in tag}
    assert {r for r, b_ in ours if "<Verse" not in b_} == {"components/HearYourself.tsx"} and len(ours) >= 15, ours
    assert "export const VERSE_FONT = 'Scheherazade New 4.500';" in (SRC / "components/qep/verseFont.ts").read_text(encoding="utf-8")
    sys.path.insert(0, str(ROOT / "scripts"))
    import capability_census as census
    fonts = census._fonts(ROOT)
    assert [(f["file"], f["sha256"], f["licence_declared"], f["licence_files"]) for f in fonts["rows"]] == [(file, digest, "OFL-1.1", [text])]
    (part,) = census.cyclonedx([], fonts["rows"])["components"]
    assert part["hashes"] == [{"alg": "SHA-256", "content": digest}] and part["copyright"] == row["notice"]
    pack = json.loads((ROOT / "docs/IP_LICENCE_PACK.json").read_text(encoding="utf-8"))
    assert f'"sha256": "{digest}"' in json.dumps(pack) and "ScheherazadeNew-OFL.txt" in (ROOT / "docs/IP_LICENCE_PACK.md").read_text(encoding="utf-8")
    note = (SRC / "components/qep/ScreenFontNote.tsx").read_text(encoding="utf-8")
    assert "import fontLicence from '../../assets/fonts/ScheherazadeNew-OFL.txt?url';" in note and "href={fontLicence}" in note
    assert "<FontCredit />" in (SRC / "components/QEPStudio.tsx").read_text(encoding="utf-8")


def test_g191_a_font_file_with_no_row_is_said_to_be_of_unknown_licence(tmp_path):
    import subprocess
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import capability_census as census
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/SOURCES.json").write_text((ROOT / "docs/SOURCES.json").read_text(encoding="utf-8"), encoding="utf-8")
    rel = "apps/workstation-superapp/src/assets/fonts/ScheherazadeNew-Regular.woff2"
    (tmp_path / rel).parent.mkdir(parents=True)
    (tmp_path / rel).write_bytes((ROOT / rel).read_bytes() + b"x")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, timeout=60)
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True, timeout=60)
    (row,) = census._fonts(tmp_path)["rows"]
    assert (row["file"], row["licence_declared"], row["source"]) == (rel, "unknown", None)


def test_g191_the_scholar_is_asked_how_the_font_draws_the_signs_and_an_answer_opens_no_text(tmp_path, monkeypatch):
    """Q1 the Owner's command queues the question on the font file's own digest, beside the edition's and never as its answer; Q2
    another font file, or one that is not the row's, is refused; Q3 the page's key for it is the server's. No verse is in it."""
    import hashlib
    from agentic_core.ai import quran_arabic_gate as gate
    from agentic_core.api import scholar_review as sr
    from agentic_core.religious_domain import pinned_text as pt
    store = tmp_path / "scholar"
    store.mkdir()
    monkeypatch.setattr(sr, "_review_path", lambda: store / "review.json")
    said = pt.signs_statement()
    rows = json.loads((ROOT / "docs/SOURCES.json").read_text(encoding="utf-8"))["rows"]
    (path, digest), = next(r for r in rows if r["id"] == pt.FONT_ROW)["font"]["carried"].items()
    assert digest in said and "open to the left" in said and not re.search("[\u0600-\u06ff]", said)
    assert pt.submit_signs_for_review() == (pt.SIGNS_KEY, sr.IN_REVIEW)
    assert pt.SIGNS_KEY.startswith(sr.EDITION_PREFIX) and pt.SIGNS_KEY != pt.REVIEW_KEY and pt.confirmation() is None
    note = (SRC / "components/qep/ScreenFontNote.tsx").read_text(encoding="utf-8")
    assert "SIGNS_KEY = `${EDITION_KEY}signs-drawn`" in note and pt.SIGNS_KEY == sr.EDITION_PREFIX + "signs-drawn"
    other = tmp_path / path
    other.parent.mkdir(parents=True)
    other.write_bytes(b"made up")
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    assert hashlib.sha256(b"made up").hexdigest() != digest and pt.signs_statement() is None
    assert pt.submit_signs_for_review()[1].startswith("refused")


def test_g191_on_a_phone_at_large_text_the_bars_scroll_away_with_the_page():
    """At 200% text on a 375 by 667 phone the fixed bars left 64 of 667 pixels to the page. G185's rule for a short window
    (test_fu3514_) takes it in by the reader's own text size, in one rule."""
    css = (SRC / "index.css").read_text(encoding="utf-8")
    assert css.count("(max-height: 30em)") == css.count("@media (max-height: 560px), (max-height: 30em) {\n  .ws-short-scrolls {") == 1
