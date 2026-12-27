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
Review 1 (G158) adds, for a source quoted into saying what it does not:
- WHOSE WORDS THEY ARE KEPT: a part is left out only where "and" joins it on, never one that a colon, a bracket or a
  plain comma ties to the rest, and never one that says who holds it or what it is worth (FRAMES: "the deniers said",
  "a weak report"); words inside a quotation opened in an earlier sentence are not the source's own;
- A QUESTION SAYS NOTHING: a source sentence that asks is no support, whatever its words;
- WHAT WAS, IS NOT WHAT IS: a source's "was" is not drafted as "is" (the rule may have been lifted since);
- EVERY SOURCE CITED SAYS IT: each cited span keeps the sentence, so none is credited with another's words.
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
FRAMES = frozenset((
    "say said tell told claim alleg assert argue argu hold held think thought believ believe suppose suppos assum "
    "assume report reported narrated relate related opinion view school scholar weak false fabricated wrong error "
    "mistake mistaken reject rejected deny denied denie abrogated repealed lifted lie myth untrue doubt doubtful doubted "
    "dispute disputed differ disagree disagreed ask asked claimed alleged asserted argued believed supposed assumed "
    "who whoever whosoever whatever those falsely wrongly formerly once").split())
_PAST = re.compile(r"\b(?:was|were|had|did)\b", re.I)
_CLAUSE = re.compile(r"(?<=;)\s+")
WHY = ("a sentence does not keep its cited source's words whole and in the source's order, or leaves out words that "
       "limit them, so it may not mean what the source means")
LIMIT = ("the order and wholeness of the source's words only; the meaning is not read, so a sentence that passes is not a "
         "scholar's reading")
_SENTENCE = re.compile(r"(?<=[.!?])\s+")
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
            if (i and parts[i][0] != "and") or (j < len(parts) and parts[j][0] != "and"):
                continue                            # tied to what is left out by a colon, a bracket or a plain comma
            if not any(p[0] in OPENS_A_LIMIT or (LIMITING | FRAMES) & set(p) for p in left):
                return True
    return False


def _clauses(text: str) -> List[str]:
    """The clauses of a span a sentence may rest on: none of a question, none inside a quotation an earlier sentence
    opened, and none beside a clause (after a semicolon) that opens with a limit or says whose words these are."""
    out: List[str] = []
    quoted = False
    for s in _SENTENCE.split(text):
        inside = quoted
        for c in s:
            quoted = not quoted if c == '"' else True if c == "\u201c" else False if c == "\u201d" else quoted
        if inside or s.rstrip(" \"\u201d)").endswith("?"):
            continue
        cl = _CLAUSE.split(s)
        words = [_words(c) for c in cl]
        for n, c in enumerate(cl):
            if not any(w and (w[0] in OPENS_A_LIMIT or FRAMES & set(w)) for m, w in enumerate(words) if m != n):
                out.append(c)
    return out


def check(sentence: str, cites: List[str], spans: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """{"kept": bool, "said"}: whether the sentence keeps, whole and in order, the words of every span it cites."""
    from agentic_core.ai import quran_arabic_gate as _qag
    claim = [w for p in _parts(_qag.REFERENCE.sub(" ", str(sentence or ""))) for w in p]
    text = str(sentence or "")
    kept = bool(claim) and bool(cites) and "?" not in text and all(
        any(_keeps(claim, s) for s in _clauses(str((spans.get(c) or {}).get("text") or ""))
            if _PAST.search(text) or not _PAST.search(s)) for c in cites)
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
