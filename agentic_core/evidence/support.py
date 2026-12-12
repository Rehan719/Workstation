"""W2308 (merged round G05; P10.9 clauses 1E and 4) - THE DETERMINISTIC PER-SENTENCE SUPPORT CHECK, one neutral module
shared by Science (agentic_core/science/verify.py, level E) and AI Ask-a-Scholar (W1954 adopts it: seam 27). It imports
nothing from agentic_core.science and reaches no model.

check(claim, span) compares a claim sentence with the span it is linked to, deterministically, before any automated
judgement: every NUMBER in the claim (with its unit, if one follows it) must occur in the span with the same value and
unit; a COMPARATOR or DIRECTION word in the claim must be matched in the span and not contradicted by its opposite; and
the claim's NEGATION must agree with the span's. The answer is "consistent" (every check that applied found its match),
"inconsistent" (one failed: the check and what was found are said), or "not assessable" (no check applied: the
sentence carries no number, comparator, direction or negation for this check to read). "consistent" is not "supported":
it says these checks found nothing that disagrees, within this limit (LIMIT).

An automated entailment check (a model's) is never run here. Where one is run elsewhere it is labelled AUTOMATED_LABEL
until P10.10's calibration says otherwise for the discipline (agentic_core/science/calibration.py).
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

OUTCOMES = ("consistent", "inconsistent", "not_assessable")
AUTOMATED_LABEL = "automated, uncalibrated"
LIMIT = ("deterministic checks of numbers and their units, comparators, direction words and negation only; the meaning "
         "of the sentence is not read, so a sentence these checks find consistent may still not be supported")

_NUM = re.compile(r"(?<![\w.])([-+−]?\d+(?:[.,]\d+)*(?:\.\d+)?(?:[eE][-+]?\d+)?)\s*(%|percent\b|per cent\b|[A-Za-zµμ/]+(?:\^?-?\d)?)?")
#  opposite pairs, each a set of words in its folded form
_DIRECTIONS = (
    ({"increase", "increased", "increases", "increasing", "rise", "rose", "risen", "rises", "higher", "greater", "more",
      "raised", "elevated", "gain", "gained", "grew", "grow", "grows"},
     {"decrease", "decreased", "decreases", "decreasing", "fall", "fell", "fallen", "falls", "lower", "less", "fewer",
      "reduced", "reduce", "reduces", "reduction", "decline", "declined", "declines", "loss", "lost", "shrank", "shrink"}),
    ({"above", "exceeds", "exceeded", "over"}, {"below", "under"}),
    ({"positive", "positively"}, {"negative", "negatively"}),
)
_COMPARATORS = (({">", "≥", ">="}, {"<", "≤", "<="}),)
_NEGATIONS = {"no", "not", "never", "none", "neither", "nor", "without", "cannot", "didn't", "doesn't", "don't",
              "isn't", "wasn't", "weren't", "aren't", "absence", "absent", "lack", "lacked", "lacks", "nothing", "n't"}
_UNIT_SAME = {"percent": "%", "per cent": "%", "μ": "µ"}


def _fold(text: Any) -> str:
    s = unicodedata.normalize("NFKC", str(text or "")).replace("−", "-")
    return re.sub(r"\s+", " ", s).strip()


def _words(text: str) -> List[str]:
    return re.findall(r"[a-z]+(?:'[a-z]+)?|[<>≤≥]=?", text.casefold())


def _value(raw: str) -> Optional[float]:
    s = raw.replace("−", "-")
    if re.fullmatch(r"[-+]?\d{1,3}(,\d{3})+(\.\d+)?", s):
        s = s.replace(",", "")
    elif "," in s and "." not in s and re.fullmatch(r"[-+]?\d+,\d+", s):
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def numbers(text: Any) -> List[Tuple[float, Optional[str], str]]:
    """(value, unit or None, as written) for each number in TEXT."""
    out = []
    for m in _NUM.finditer(_fold(text)):
        v = _value(m.group(1))
        if v is None:
            continue
        unit = m.group(2)
        if unit:
            unit = _UNIT_SAME.get(unit.casefold(), unit)
            if unit.casefold() in _NEGATIONS or unit.casefold() in {w for pair in _DIRECTIONS for side in pair for w in side} \
                    or unit.casefold() in {"and", "or", "of", "in", "to", "the", "a", "vs", "versus", "with", "at", "by",
                                           "for", "from", "on", "per", "than", "is", "was", "were", "are"}:
                unit = None
        out.append((v, unit, m.group(0).strip()))
    return out


def _direction(words: List[str]) -> List[Tuple[int, int]]:
    """(pair index, side) for each direction or comparator word."""
    found = []
    for i, (a, b) in enumerate(_DIRECTIONS + _COMPARATORS):
        for w in words:
            if w in a:
                found.append((i, 0))
            elif w in b:
                found.append((i, 1))
    return found


def _negated(words: List[str]) -> bool:
    return any(w in _NEGATIONS or w.endswith("n't") for w in words)


def check(claim: Any, span: Any) -> Dict[str, Any]:
    """{outcome, checks: [{check, outcome, detail}], said, limit}."""
    c, s = _fold(claim), _fold(span)
    checks: List[Dict[str, Any]] = []
    span_nums = numbers(s)
    for v, unit, written in numbers(c):
        same = [x for x in span_nums if abs(x[0] - v) <= 1e-12 * max(1.0, abs(v))]
        if not same:
            checks.append({"check": "number", "outcome": "inconsistent",
                           "detail": f"the claim's number {written} is not in the span"})
        elif unit and not any((x[1] or "").casefold() == unit.casefold() for x in same):
            checks.append({"check": "unit", "outcome": "inconsistent",
                           "detail": f"the claim's {written} is in the span with another unit or none"})
        else:
            checks.append({"check": "number", "outcome": "consistent", "detail": f"{written} is in the span"})
    cw, sw = _words(c), _words(s)
    sd = set(_direction(sw))
    for pair, side in sorted(set(_direction(cw))):
        if (pair, side) in sd:
            checks.append({"check": "direction", "outcome": "consistent",
                           "detail": "the claim's direction or comparator is in the span"})
        elif (pair, 1 - side) in sd:
            checks.append({"check": "direction", "outcome": "inconsistent",
                           "detail": "the span says the opposite direction or comparator"})
        else:
            checks.append({"check": "direction", "outcome": "inconsistent",
                           "detail": "the claim's direction or comparator is not in the span"})
    cn, sn = _negated(cw), _negated(sw)
    if cn or sn:
        checks.append({"check": "negation", "outcome": "consistent" if cn == sn else "inconsistent",
                       "detail": "the claim and the span agree on negation" if cn == sn else
                       ("the claim is negated and the span is not" if cn else "the span is negated and the claim is not")})
    if not checks:
        outcome = "not_assessable"
        said = "not assessable by the deterministic checks: no number, comparator, direction or negation to compare"
    elif any(x["outcome"] == "inconsistent" for x in checks):
        outcome = "inconsistent"
        said = "inconsistent: " + "; ".join(x["detail"] for x in checks if x["outcome"] == "inconsistent")
    else:
        outcome = "consistent"
        said = "the deterministic checks found nothing that disagrees (" + ", ".join(
            sorted({x["check"] for x in checks})) + ")"
    return {"outcome": outcome, "checks": checks, "said": said, "limit": LIMIT}
