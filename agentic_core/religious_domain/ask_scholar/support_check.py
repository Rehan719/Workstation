"""EVERY SENTENCE CITED AND SUPPORTED, OR THE ANSWER IS BLOCKED (P6.17 clause 2; W1954). Deterministic; reaches no model.

split(output) reads a model's draft into sentences, each with the span ids it cites ([E1], [R2]); text after the last
citation, or a sentence ending before a citation group, is a sentence with no citation. check(sentence, cites, spans)
says whether one sentence is supported by the spans it cites:
- CITED: at least one citation, and every id it cites is a span retrieved for this answer;
- PLAIN ENGLISH TEXT (review 1, G54): every character is printable ASCII or one of PLAIN_EXTRA's typographic marks;
  a letter of another script (a Greek or Cyrillic look-alike, a full-width letter, Syriac, Thaana), a combining mark
  or an invisible character would hide a word from the word check (which reads a-z only) while the page draws it;
- NO ARABIC: no Arabic script at all (read as W1956's gate reads it); a passage is named only by reference, and a
  reference must name a verse one of its cited spans is of;
- EVERY CONTENT WORD IN ITS SOURCES: each content word of the sentence (corpus.content_words) is in the cited spans,
  and the sentence holds at least MIN_WORDS of them;
- NOTHING THAT DISAGREES: the shared check (agentic_core/evidence/support.check, seam 27: numbers and their units,
  comparators, direction words and negation) finds the sentence not inconsistent with its cited spans.
"supported" says these checks passed, within LIMIT; it is not a scholar's reading. One sentence that fails blocks the
whole answer (draft.py), and the reason is said.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple

from agentic_core.religious_domain.ask_scholar import corpus as _corpus

MIN_WORDS = 2
CITE = re.compile(r"\[([ER][0-9]{1,2})\]")
_CHUNK = re.compile(r"((?:[^\[]|\[(?![ER][0-9]{1,2}\]))+?)((?:\s*\[[ER][0-9]{1,2}\])+)\s*([.!?])?", re.S)
_END = re.compile(r"(?<=[.!?])\s+(?=\S)")
LIMIT = ("a sentence is checked for a citation to a retrieved span, for every content word being in the spans it cites, "
         "for no Arabic script, and by the shared deterministic check of numbers, comparators, direction and "
         "negation; the meaning is not read, so a sentence these checks pass is not a scholar's reading")
REASONS = {
    "uncited": "a sentence carries no citation to a source",
    "unknown": "a sentence cites a source that was not retrieved for this answer",
    "script": ("a sentence holds a character outside plain English text (another script, a look-alike or full-width "
               "letter, a combining mark or an invisible character), which the word check cannot read"),
    "arabic": "a sentence holds Arabic script, which a model never writes: it was put through the Arabic gate",
    "reference": "a sentence names a passage that none of its cited sources is of",
    "words": "a sentence holds words its cited sources do not",
    "thin": "a sentence holds too few words to rest on a source",
    "inconsistent": "a sentence disagrees with its cited source",
}


def split(output: Any) -> List[Tuple[str, List[str]]]:
    """[(sentence without its citations, [ids cited])] in order; an uncited sentence has []."""
    text = str(output or "").replace("\r", "")
    out: List[Tuple[str, List[str]]] = []
    at = 0
    for m in _CHUNK.finditer(text):
        body = (m.group(1) or "").strip()
        parts = [p.strip() for p in _END.split(body) if p.strip()]
        for p in parts[:-1]:
            out.append((p, []))
        if parts:
            out.append((parts[-1].rstrip() + (m.group(3) or ""), CITE.findall(m.group(2))))
        at = m.end()
    rest = text[at:].strip()
    for p in (x.strip() for x in _END.split(rest)):
        if p and re.search(r"\w", p):
            out.append((p, []))
    return out


#  review 1 (G54): the typographic marks a plain English sentence may hold beyond printable ASCII
PLAIN_EXTRA = frozenset("\u2018\u2019\u201c\u201d\u2013\u2014\u2026")


def plain_english(text: Any) -> bool:
    """Whether every character is printable ASCII (space included) or one of PLAIN_EXTRA."""
    return all(" " <= c <= "~" or c in PLAIN_EXTRA for c in str(text or ""))


def holds_arabic(text: Any) -> bool:
    from agentic_core.ai import quran_arabic_gate as _qag
    return any(_qag.is_arabic(c) for c in _qag.readable(text))


def check(sentence: str, cites: List[str], spans: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """{"supported": bool, "why": a REASONS key or None, "said"}."""
    from agentic_core.ai import quran_arabic_gate as _qag
    from agentic_core.evidence import support as _support

    def no(why: str) -> Dict[str, Any]:
        return {"supported": False, "why": why, "said": REASONS[why]}
    if not cites:
        return no("uncited")
    if any(c not in spans for c in cites):
        return no("unknown")
    if holds_arabic(sentence):
        return no("arabic")
    if not plain_english(sentence):
        return no("script")
    cited = [spans[c] for c in cites]
    verses = {sp.get("verse") for sp in cited}
    for m in _qag.REFERENCE.finditer(sentence):
        if f"{int(m.group(1))}:{int(m.group(2))}" not in verses:
            return no("reference")
    plain = _qag.REFERENCE.sub(" ", sentence)
    words = _corpus.content_words(plain)
    if len(words) < MIN_WORDS:
        return no("thin")
    have = set()
    for sp in cited:
        have |= set(_corpus.content_words(sp.get("text")))
    if any(w not in have for w in words):
        return no("words")
    if _support.check(plain, " ".join(str(sp.get("text") or "") for sp in cited))["outcome"] == "inconsistent":
        return no("inconsistent")
    return {"supported": True, "why": None, "said": "supported by its cited sources, within the checks' limit"}
