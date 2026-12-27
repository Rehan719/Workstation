"""WHAT IS NOT FOR SALE, STATED PLAINLY (P5.5) - one register of the exclusions, which the pricing surface reads.

OWNER RULING 2026-09-27 (P5.5): a commercial phase says what it excludes, or the exclusion is only a habit. Not for
sale, and not offered as a paid tier:
  - the faith content (the vision's section 11): the Quran text is retrieved from authorised sources and never
    generated, and no recitation is scored;
  - the Fitrah Spectrum (ruling A.9.5): never a measurement, and no AI verdict is passed on a person's spiritual state;
  - anything that would require a real-money rail while section 18 stands: real money is the Owner's switch, and off.

A deliverable NAMES an excluded capability when its domain is one the exclusion names, or when its type, title or
brief - what the person asked for - names one of the exclusion's terms. The register is read in one place:
agentic_core/api/pricing.py refuses to price such a deliverable, with the ruling in the reason, and
GET /api/v1/economy/not-for-sale serves the register itself.
"""
from __future__ import annotations

import functools
import html
import json
import os
import pathlib
import re
import unicodedata
from typing import Any, Dict, FrozenSet, Iterator, List, NamedTuple, Optional, Set, Tuple

EXCLUSIONS = (
    {"id": "faith_content",
     "what": "the faith content: the Quran's text, its recitation and the religion domain's work",
     "ruling": ("the vision's section 11 and the Owner's ruling of 2026-09-27 (P5.5): the Quran text is retrieved from "
                "authorised sources and never generated, and no recitation is scored; faith content is not for sale "
                "and is not a paid tier"),
     "domains": ("religion",),
     "terms": ("quran", "qur'an", "recitation", "tafsir", "hadith", "faith content")},
    {"id": "fitrah_spectrum",
     "what": "the Fitrah Spectrum",
     "ruling": ("ruling A.9.5: the Fitrah Spectrum is never a measurement, and no AI verdict is passed on a person's "
                "spiritual state; it is not for sale and is not a paid tier"),
     "domains": (),
     "terms": ("fitrah",)},
    {"id": "real_money_rail",
     "what": "anything that would require a real-money rail",
     "ruling": ("section 18 and the Owner's ruling of 2026-09-27 (P5.5): real money is the Owner's switch and stays off, "
                "so nothing that would require a real-money rail is sold or offered as a paid tier while section 18 stands"),
     "domains": (),
     "terms": ("real money", "real-money", "payment rail", "card payment", "take payments", "checkout",
               "bank transfer")},
)
#  what a deliverable is read by: the domain it was made in, and what the person asked for
FIELDS = ("domain", "type", "title", "brief")


#  G152 (the Owner's reading sitting of 26 Dec 2026) - THE QUR'AN'S SOURCED TEXT REACHES NO PAID USE. Its licence row
#  (docs/SOURCES.json, SOURCE_TEXT_ROW) says commercial use is "not settled": the Tanzil Project's licence page has no word on
#  it and its FAQ says its resources are for non-commercial purposes. The Qur'an tools stay free (price_catalogue
#  free_always; qep_pricing). What carries the text itself is refused a price, or a sale, at every priced door:
#  a deliverable (pricing.py, a marketplace listing made from one, genesis), a person's own listing (marketplace.py), an
#  entity's shop offer (vbs/kits.py), a contract's brief and an invoice's lines (economy.py).
SOURCE_TEXT_ROW = "tanzil-text-licence"
SOURCE_TEXT_WORDS = 5                  # so many words of one verse in a row, read against the text this platform fetched
SOURCE_TEXT_LETTERS = 20               # review 1: or so many of its letters in a row, however they are spaced or joined
#  G165 (FU-3441) - the register's faith words written in Arabic letters, as code points (dictionary words, no line of any
#  text). A word that is also an everyday one is read only where its own words make it the faith's: hadith ("modern", "talk")
#  beside prophetic, noble, sound or sacred; tafsir not before dreams; and the Qur'an written without its madda ("a joining")
#  only with the article. When unsure it is kept from a price, as the Latin words are
_ARABIC_TERMS = tuple((name, re.compile(rx)) for name, rx in (
    ("Qur'an", "\u0642\u0631(?:\u0622|\u0621\u0627)\u0646|(?:\u0627\u0644|\u0644\u0644)\u0642\u0631\u0627\u0646"),
    ("recitation", "\u062a\u0644\u0627\u0648(?:\u0629|\u0647|\u062a)\\b"),
    ("mushaf", "\u0645\u0635(?:\u062d\u0641|\u0627\u062d\u0641)\\b"),
    ("tafsir", "\u062a\u0641\u0633\u064a\u0631(?!\\s+(?:\u0627\u0644)?(?:\u0627\u062d\u0644\u0627\u0645|\u062d\u0644\u0645|\u0645\u0646\u0627\u0645))"),
    ("hadith", "\u062d(?:\u062f\u064a\u062b|\u0627\u062f\u064a\u062b)\\s+(?:\u0627\u0644)?(?:\u0646\u0628\u0648|\u0634\u0631\u064a\u0641|\u0635\u062d\u064a\u062d|\u0642\u062f\u0633)")))
_LETTER = {0x671: 0x627, 0x623: 0x627, 0x625: 0x627, 0x649: 0x64A, 0x6CC: 0x64A, 0x6A9: 0x643,
           0x6BE: 0x647, 0x6C1: 0x647, 0x6D5: 0x647}


def arabic_faith_term(text: Any) -> Optional[str]:
    """The faith content's word this text holds in Arabic letters, by its English name, or None. Marks, joiners, stretched
    letters and the Persian and Urdu forms are read as the plain letter."""
    t = "".join(c for c in unicodedata.normalize("NFKC", html.unescape(str(text or "")))
                if unicodedata.category(c) not in ("Mn", "Me", "Cf") and c != "\u0640").translate(_LETTER)
    return next((name for name, rx in _ARABIC_TERMS if rx.search(t)), None)


#  review 1 - said where a person reads it (the register, the marketplace page, docs/RESUME_ON_MY_MACHINE.md)
NOT_SEEN = ("The check reads typed text only. It does not see fewer than five words of a verse with no sign or credit of the "
            "source, a verse this platform holds no copy of, words of a verse mixed with other words, or the text inside a "
            "picture or a recording: keeping those out of what is priced is the seller's own duty.")
#  the letters and signs below are written as code point numbers: a class of letters is no phrase, and the repository's scan
#  for Arabic runs (scripts/quran_content_scan.py) reads escapes set side by side as one


def _span(*ranges: Tuple[int, int]) -> str:
    """A character class of these code point ranges, each end included."""
    return "[" + "".join(chr(a) if a == b else chr(a) + "-" + chr(b) for a, b in ranges) + "]"


_ARABIC_WORD = re.compile(_span((0x621, 0x64A), (0x66E, 0x6D3), (0x6FA, 0x6FC)) + "+")
#  signs written only in a mushaf's text: the wasla alif, the small high signs, Extended-B's Qur'anic marks
#  (review 1: not the two ornaments U+06DE and U+06E9, which shops use as decoration)
_MUSHAF_SIGNS = re.compile(_span((0x671, 0x671), (0x6D6, 0x6DD), (0x6DF, 0x6E8), (0x6EA, 0x6ED), (0x898, 0x89F)))
#  review 1 - one spelling for the comparison: alifs and a bare hamza off, a hamza's carrier, the final ya, the round ta and
#  the Persian and Urdu forms as the plain letter
_FOLD = {**dict.fromkeys((0x621, 0x622, 0x623, 0x625, 0x627, 0x671, 0x672, 0x673)),
         0x624: 0x648, 0x626: 0x64A, 0x649: 0x64A, 0x6CC: 0x64A, 0x629: 0x647,
         0x6BE: 0x647, 0x6C1: 0x647, 0x6D5: 0x647, 0x6A9: 0x643}
_SOURCE_MARKERS = ("tanzil quran text", "tanzil project", "tanzil.net", "{{quran:", "quran-uthmani", "quran-simple",
                   "/api/v1/qep/surah", "/api/v1/qep/ayah", "/api/v1/quran/quotes")


def commercial_use() -> str:
    """The licence row's own word on commercial use; "not read" when it cannot be read whole."""
    try:
        p = pathlib.Path(__file__).resolve().parents[2] / "docs" / "SOURCES.json"
        row = next(r for r in json.loads(p.read_text(encoding="utf-8"))["rows"] if r.get("id") == SOURCE_TEXT_ROW)
        return str((row.get("licence_check") or {}).get("commercial_use") or "not read")
    except Exception:                                   # noqa: BLE001 - not read is never "allowed"
        return "not read"


def _bare(text: str) -> List[str]:
    """The Arabic words of a text without marks, tatweel or format characters, spelled one way (_FOLD)."""
    t = "".join(c for c in unicodedata.normalize("NFKC", text)
                if unicodedata.category(c) not in ("Mn", "Me", "Cf") and c != "\u0640")
    return [w for w in (x.translate(_FOLD) for x in _ARABIC_WORD.findall(t)) if w]


def _runs(seq: Any, n: int) -> Iterator[Any]:
    return (seq[i:i + n] for i in range(len(seq) - n + 1))


#  G187 review 2 - HALF a letter run: of so many letters in a row of a verse, one block of half as many that starts at a
#  multiple of it is always whole within them, so the blocks alone find the few verses worth reading
_BLOCK = SOURCE_TEXT_LETTERS // 2


class _Whole(NamedTuple):
    """The pinned text ready to compare with: its runs of SOURCE_TEXT_WORDS words, and its blocks of _BLOCK letters, each
    with the verses (their letters joined) that hold it. G187 review 2: every verse was walked again for every text, some 17
    thousandths of a second each, on the loop that answers everybody, twice for each priced listing a page lists."""
    words: FrozenSet[Tuple[str, ...]]
    blocks: Dict[str, Tuple[str, ...]]


@functools.lru_cache(maxsize=1)
def _whole_text(pins: Tuple[Tuple[str, str], ...]) -> Optional[_Whole]:
    from agentic_core.ai import quran_arabic_gate as _gate
    verses = [tuple(_bare(v)) for v in (_gate.dataset() or {}).values()]
    if not verses:
        return None
    blocks: Dict[str, List[str]] = {}
    for v in map("".join, verses):
        for i in range(0, len(v) - _BLOCK + 1, _BLOCK):
            blocks.setdefault(v[i:i + _BLOCK], []).append(v)
    return _Whole(frozenset(r for v in verses for r in _runs(v, SOURCE_TEXT_WORDS)),
                  {k: tuple(set(v)) for k, v in blocks.items()})


def _in_whole(whole: _Whole, by_word: Set[Any], by_letter: Set[Any]) -> bool:
    """Whether a run of the text's words or letters stands in a verse of the pinned text: the same answer as walking each
    verse gives (test_g187r2_ compares the two)."""
    if not whole.words.isdisjoint(by_word):
        return True
    near = {b for r in by_letter for b in _runs(r, _BLOCK)}
    return any(r in by_letter for v in {v for b in near for v in whole.blocks.get(b, ())} for r in _runs(v, SOURCE_TEXT_LETTERS))


def _pinned_verses() -> Tuple[Optional[_Whole], bool]:
    """G165 (FU-3441) - the one pinned, permitted text file where the tree holds it (the Arabic gate's own reader, which
    refuses any other bytes); None while no file is pinned, and NOT_SEEN then says what is not seen. With it, whether a
    pinned file could not be read."""
    from agentic_core.ai import quran_arabic_gate as _gate
    try:
        pins = tuple(sorted(_gate.tracked_pins().items()))       # a pin is its file's digest, so one pin is one text
        if not pins:
            return None, False
        whole = _whole_text(pins)
        if whole is None:
            _whole_text.cache_clear()                            # asked again next time, never remembered as empty
        return whole, whole is None
    except (OSError, ValueError, AttributeError):
        return None, True


def _fetched_verses() -> Tuple[Tuple[Tuple[str, ...], ...], bool]:
    """The verses this platform has fetched and may have shown, any Arabic edition, each as its bare words; with them,
    whether a copy it keeps could not be read (G183: such a copy was passed over, and a held bill was payable again)."""
    from agentic_core.religious_domain import api as _rd            # its one cache of the source (read, never written)
    folder = _rd._QURAN_CACHE
    try:
        names = sorted(n for n in os.listdir(folder) if re.match(r"(?:surah|ayah(?:_full)?)_[0-9_]+quran-.*\.json$", n))
        out, unread = _verses_of(str(folder), tuple((n, (folder / n).stat().st_mtime_ns) for n in names))
    except FileNotFoundError:
        return (), folder.is_dir()                               # nothing fetched yet; or a copy went while it was read
    except OSError:
        return (), True
    if unread:
        _verses_of.cache_clear()
    return out, unread


@functools.lru_cache(maxsize=1)
def _verses_of(folder: str, files: Tuple[Tuple[str, int], ...]) -> Tuple[Tuple[Tuple[str, ...], ...], bool]:
    """The bare words of the files named, read again when a file is added or changed; and whether one could not be read."""
    out: List[Tuple[str, ...]] = []
    unread = False

    def walk(x: Any) -> None:
        if isinstance(x, dict):
            for k, v in x.items():
                if k == "text" and isinstance(v, str):
                    out.append(tuple(_bare(v)))
                else:
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    for name, _when in files:
        try:
            walk(json.loads((pathlib.Path(folder) / name).read_text(encoding="utf-8")))
        except (OSError, ValueError):
            unread = True
    return tuple(out), unread


UNREAD_COPY = "a copy of the source this platform compares with could not be read"


def source_text_in(*texts: Any) -> Optional[str]:
    """What shows that a text carries the Qur'an's sourced text, or None: its credit, notice, address or reference form; a
    sign written only in a mushaf; or SOURCE_TEXT_WORDS words, or SOURCE_TEXT_LETTERS letters, in a row of a verse this
    platform fetched (review 1: letters joined, split or written as HTML entities are read as the page would show them). It
    reads writing, not meaning: what it does not see is NOT_SEEN. G183: when a copy to compare with cannot be read, words
    long enough to be compared answer UNREAD_COPY: not known is never clear."""
    text = html.unescape("\n".join(str(t) for t in texts if t))
    low = text.lower()
    hit = next((m for m in _SOURCE_MARKERS if m in low), None)
    if hit:
        return f"it names the text's source ({hit})"
    if _MUSHAF_SIGNS.search(text):
        return "it holds signs written only in the Qur'an's text"
    words = _bare(text)
    by_word = set(_runs(tuple(words), SOURCE_TEXT_WORDS))
    by_letter = set(_runs("".join(words), SOURCE_TEXT_LETTERS))
    if by_word or by_letter:
        (pinned, lost), (fetched, torn) = _pinned_verses(), _fetched_verses()
        found = "it holds words of a verse this platform has read from its source"
        if pinned is not None and _in_whole(pinned, by_word, by_letter):
            return found
        for v in fetched:
            if (by_word and any(r in by_word for r in _runs(v, SOURCE_TEXT_WORDS))
                    or by_letter and any(r in by_letter for r in _runs("".join(v), SOURCE_TEXT_LETTERS))):
                return found
        if lost or torn:
            return UNREAD_COPY
    return None


def source_text_refusal(*texts: Any) -> Optional[str]:
    """The sentence refusing a price or a sale to what carries the sourced text, or None."""
    why = source_text_in(*texts)
    if why is None:
        return None
    if why == UNREAD_COPY:
        return (f"whether this carries the Qur'an's sourced text is not known ({why}), so it is not priced, sold, delivered or "
                "paid until that copy is read again or taken away")
    return (f"this carries the Qur'an's sourced text ({why}), which is not for sale, and whether the Tanzil Project's text "
            f"may be used commercially is {commercial_use()} (docs/SOURCES.json, {SOURCE_TEXT_ROW}). The Qur'an tools "
            "stay free")


def words_of(record: Any) -> str:
    """Every text a record holds, however deep and under whatever name (a line, a title, a note, an attachment's name), in
    the order it holds them. An old record has fields no rule of today's knows (second review of G165)."""
    if isinstance(record, dict):
        return "\n".join(w for w in (words_of(v) for v in record.values()) if w)
    if isinstance(record, (list, tuple)):
        return "\n".join(w for w in (words_of(v) for v in record) if w)
    return record if isinstance(record, str) else ""


def held(*texts: Any) -> Optional[Dict[str, Any]]:
    """G165 (FU-3441) - THE ONE ANSWER FOR A RECORD MADE BEFORE THE RULE: an approved invoice or an accepted contract that
    carries the sourced text is named to whoever holds it, with why, wherever it is read, and is not paid or delivered while
    it does. The record itself is never changed or deleted here. A record is given whole (words_of)."""
    why = source_text_refusal(*(words_of(t) for t in texts))
    if why is None:
        return None
    until = "until then" if UNREAD_COPY in why else "from now on"
    return {"held": True, "said": f"Held: {why}. The record is kept as it was made, and {until} it is neither paid nor delivered on this platform."}


def sale_refusal(name: Any, *texts: Any) -> Optional[str]:
    """A person's own priced item: refused when it names the faith content (P5.5) or carries the sourced text."""
    ex = named_exclusion({"title": name, "brief": "\n".join(str(t) for t in texts if t)})
    if ex and ex["id"] == "faith_content":
        return f"it names {ex['what']}, which is not for sale and is not a paid tier ({ex['ruling']})"
    return source_text_refusal(name, *texts)


def _brief(deliverable: Dict[str, Any]) -> str:
    if deliverable.get("brief"):
        return str(deliverable["brief"])
    versions = deliverable.get("versions") or []
    return str((versions[0] or {}).get("brief") or "") if versions and isinstance(versions[0], dict) else ""


def named_exclusion(deliverable: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The first exclusion the deliverable names, with what named it; None when it names none."""
    values = {"domain": str(deliverable.get("domain") or ""), "type": str(deliverable.get("type") or ""),
              "title": str(deliverable.get("title") or ""), "brief": _brief(deliverable)}
    for ex in EXCLUSIONS:
        if values["domain"].strip().lower() in ex["domains"]:
            return {**ex, "named_by": {"field": "domain", "value": values["domain"]}}
        for field in ("type", "title", "brief"):
            low = values[field].lower()
            for term in ex["terms"]:
                if term in low:
                    return {**ex, "named_by": {"field": field, "term": term}}
            named = arabic_faith_term(values[field]) if ex["id"] == "faith_content" else None
            if named:                                                    # G165 (FU-3441)
                return {**ex, "named_by": {"field": field, "term": f"{named}, in Arabic letters"}}
    #  G152 - what it HOLDS, not only what it is called: a deliverable whose text carries the sourced text
    why = source_text_in(*[deliverable.get(k) for k in ("title", "content")], values["brief"])
    if why:
        return {**EXCLUSIONS[0], "named_by": {"field": "content", "term": why}}
    return None


def register() -> Dict[str, Any]:
    return {"exclusions": [{k: list(v) if isinstance(v, tuple) else v for k, v in ex.items()} for ex in EXCLUSIONS],
            "read_by": list(FIELDS),
            "basis": ("Not for sale, and not offered as a paid tier (the Owner's ruling of 2026-09-27, P5.5). A deliverable "
                      "names an exclusion when its domain is one the exclusion names, or its type, title or brief names "
                      "one of its terms (the faith content's read in Arabic letters too), or when what it holds is the Qur'an's sourced text; the pricing surface refuses to "
                      "price it, with the ruling in the reason."),
            "not_seen": NOT_SEEN}
