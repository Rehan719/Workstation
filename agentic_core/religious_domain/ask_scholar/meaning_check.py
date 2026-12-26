"""THE SECOND CHECK: A SENTENCE KEEPS ITS SOURCE'S MEANING BY KEEPING ITS WORDS IN THE SOURCE'S ORDER, WHOLE (G158,
FU-2998; P6.17 clause 2). Deterministic; reaches no model; runs beside support_check.py and never in its place.

support_check.py finds every content word of a sentence in its cited spans, and does not read their order: "anger is
better than patience" passes it on a source that says the opposite in the same words. check(sentence, cites, spans)
here passes a sentence only when, in ONE sentence of ONE cited span:
- SAME WORDS, SAME ORDER, NOTHING LEFT OUT INSIDE: its words (small words such as "to", "from" and "than" among them)
  are an unbroken run of the source's; only articles, "that" and the forms of be, have and do may differ (NEUTRAL);
- WHOLE PARTS: the run begins and ends where a part of the source's sentence does (at its punctuation), so a word at
  the edge that changes what is said ("false testimony") is not cut away;
- NOTHING THAT LIMITS IT LEFT OUT: no word of the source's sentence that limits, conditions or denies it (LIMITING), and
  no part of it that opens with a condition or a circumstance (OPENS_A_LIMIT), is missing from the sentence.
Failing closed: a fair paraphrase is blocked too, and that is the safe side. What it is not: it does not read meaning,
so a word used in two senses, or a sentence that only its neighbours in the source limit, is not caught (LIMIT). It is
LABELLED "automated, uncalibrated" (agentic_core/evidence/support.AUTOMATED_LABEL) until the generated calibration report
shows the answer type (calibration.py runs this check on every labelled sentence): it may only add a block, never
release an answer.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple

RULE = "meaning-order"
LABEL = "the second check (the source's words, whole and in the source's order)"
NEUTRAL = frozenset(("a an the that is are was were be been being am has have had having do does did").split())
LIMITING = frozenset((
    "not no never none nor neither without cannot nothing nobody except unless only until till if but although though "
    "however whether may might can could should would must shall will before after when whenever while during "
    "instead rather against hardly seldom sometimes some few most often almost").split())
OPENS_A_LIMIT = LIMITING | frozenset((
    "in on at by for with within under over from to of upon between among through because since so where wherever once "
    "provided according").split())
WHY = ("a sentence does not keep its cited source's words whole and in the source's order, or leaves out words that "
       "limit them, so it may not mean what the source means")
LIMIT = ("the order and wholeness of the source's words only; the meaning is not read, so a sentence that passes is not a "
         "scholar's reading")
_SENTENCE = re.compile(r"(?<=[.!?;])\s+")
_PART = re.compile(r"[,;:.!?()\"\u201c\u201d\u2013\u2014]+(?=\s|$)|(?<=\s)[(\"\u201c\u2013\u2014-]+|^[(\"\u201c]+")
_WORD = re.compile(r"[a-z]+(?:'[a-z]+)?|\d+")


def _words(text: str) -> List[str]:
    from agentic_core.religious_domain.ask_scholar import corpus as _corpus
    out = []
    for w in _WORD.findall(text.casefold().replace("\u2019", "'")):
        if w.endswith("n't"):                       # "doesn't" denies as "does not" does
            out.append("not")
        elif w not in NEUTRAL:
            out.append(_corpus.stem(w))
    return out


def _parts(sentence: str) -> List[List[str]]:
    return [p for p in (_words(x) for x in _PART.split(sentence)) if p]


def _keeps(claim: List[str], source: str) -> bool:
    """Whether CLAIM is a run of whole parts of one source sentence that leaves out nothing limiting it."""
    parts = _parts(source)
    for i in range(len(parts)):
        for j in range(i + 1, len(parts) + 1):
            run = [w for p in parts[i:j] for w in p]
            #  a part joined on with "and" may begin the sentence without it
            if claim not in (run, run[1:] if run[0] == "and" else run):
                continue
            left = parts[:i] + parts[j:]
            if not any(p[0] in OPENS_A_LIMIT or LIMITING & set(p) for p in left):
                return True
    return False


def check(sentence: str, cites: List[str], spans: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """{"kept": bool, "said"}: whether the sentence keeps one cited span's words whole and in order."""
    from agentic_core.ai import quran_arabic_gate as _qag
    claim = [w for p in _parts(_qag.REFERENCE.sub(" ", str(sentence or ""))) for w in p]
    kept = bool(claim) and any(
        _keeps(claim, s) for c in cites if c in spans
        for s in _SENTENCE.split(str((spans[c] or {}).get("text") or "")))
    return {"kept": kept, "said": "the source's words, whole and in its order, within the check's limit" if kept else WHY}


def label_line(calibrated: bool) -> Dict[str, Any]:
    """This check's line of the one label: uncalibrated until the generated report shows the answer type."""
    from agentic_core.evidence import support as _support
    return {"rule": RULE, "label": LABEL, "calibrated": calibrated,
            "said": ((("measured with the first check by the generated calibration report" if calibrated
                       else _support.AUTOMATED_LABEL)) + "; it reads " + LIMIT)}


def measured(rows: List[Tuple[bool, bool, bool]]) -> Dict[str, int]:
    """From (passed the first check, kept here, labelled supports): what this check added on the labelled set."""
    held = [r for r in rows if r[0] and not r[1]]
    return {"blocked": len(held), "blocked_rightly": sum(1 for r in held if not r[2]),
            "passed_wrongly": sum(1 for r in rows if r[0] and r[1] and not r[2])}
