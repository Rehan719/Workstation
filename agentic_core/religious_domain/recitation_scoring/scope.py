"""THE STATED SCOPE (W1951, P6.16 clause 1): scope.json read once, checked whole, and the one gate every finding passes.

A finding names one rule of SCOPE v1 or it is refused (OutOfScope) before any answer is made; every result carries the
scope's version, what it assesses and everything it does not ("not assessed in version 1"). The wording waits for a
scholar's reading (question 53); nothing here approves it.
"""
from __future__ import annotations

import json
import re
import pathlib
import unicodedata

SCOPE_FILE = pathlib.Path(__file__).resolve().with_name("scope.json")
FINDING_KEYS = ("rule", "word", "from_ms", "to_ms", "confidence", "calibrated", "said")
CLAIM = re.compile(r"calibrat|agree|teacher|scholar|\bscor|\bmark|\brank|percent|%|\bgrade|compar|learner|"
                   r"\baverage|\btotal|\bout of\b|\bbetter\b|\bworse\b|\bbest\b|\bpass(ed)?\b|\bfail", re.I)
#  W1952: said of a finding on any rule the generated calibration report does not calibrate (today every rule: the
#  teachers' set is not supplied); a calibrated rule's finding ends with calibration.said_for(rule) instead
NOT_CALIBRATED = ("not calibrated: no generated report calibrates this rule against qualified teachers' marks, so this "
                  "confidence is the measure's own, not agreement with a teacher")


class OutOfScope(ValueError):
    """A finding or a detector about a rule SCOPE v1 does not list."""


def _load() -> dict:
    d = json.loads(SCOPE_FILE.read_text(encoding="utf-8"))
    ids = [r["id"] for r in d["rules"]]
    if d.get("version") != 1 or len(ids) != len(set(ids)) or not d.get("not_assessed"):
        raise ValueError("scope.json is not SCOPE v1 read whole")
    return d


SCOPE = _load()
RULES = {r["id"]: r for r in SCOPE["rules"]}
VERSION = SCOPE["version"]
NOT_ASSESSED = tuple(SCOPE["not_assessed"])
NOT_ASSESSED_SAID = "Not assessed in version 1: " + "; ".join(NOT_ASSESSED) + "."


def rule(rule_id: str) -> dict:
    if rule_id not in RULES:
        raise OutOfScope(f"{rule_id!r} is not a rule of scope v{VERSION}")
    return RULES[rule_id]


def check_finding(f) -> dict:
    """The one gate: a finding is a dict of exactly FINDING_KEYS naming a scoped rule, a word number of the passage, a
    time span and a confidence in [0, 1], never calibrated in version 1; anything else is refused."""
    if not isinstance(f, dict) or set(f) != set(FINDING_KEYS):
        raise OutOfScope("a finding is not in the stated shape")
    rule(f["rule"])
    if not (isinstance(f["word"], int) and not isinstance(f["word"], bool) and f["word"] >= 0):
        raise OutOfScope("a finding names no word of the passage by its number")
    if not all(isinstance(f[k], int) and not isinstance(f[k], bool) for k in ("from_ms", "to_ms")) \
            or not 0 <= f["from_ms"] <= f["to_ms"]:
        raise OutOfScope("a finding carries no time span")
    c = f["confidence"]
    if not (isinstance(c, float) and 0.0 <= c <= 1.0):
        raise OutOfScope("a finding carries no confidence in [0, 1]")
    #  W1952: calibrated only where the generated calibration report calibrates the rule (calibration.state computes
    #  every figure again from its set first); a flag set anywhere else is refused
    from agentic_core.religious_domain.recitation_scoring import calibration as _cal
    if f["calibrated"] is True and _cal.is_calibrated(f["rule"]):
        ending = _cal.said_for(f["rule"])
    elif f["calibrated"] is False:
        ending = NOT_CALIBRATED
    else:
        raise OutOfScope("a finding is calibrated only when the generated calibration report calibrates its rule")
    #  review 1: the sentence is part of the finding - it ends by saying whether it is calibrated (so no sentence
    #  claims a calibration the gate would refuse as a field) and holds no Arabic (a word is named by its number)
    said = f["said"]
    if not (isinstance(said, str) and said.endswith(ending + ".") and said.count(ending) == 1
            and (ending == NOT_CALIBRATED or NOT_CALIBRATED not in said)):
        raise OutOfScope("a finding's sentence does not end by saying whether it is calibrated")
    #  review 2: what comes before that ending makes no claim the fields could not: no calibration or agreement, no
    #  mark, score, grade, rank, total or average, and no comparison with anyone
    if CLAIM.search(said[:-len(ending) - 1]):
        raise OutOfScope("a finding's sentence claims a calibration, a mark, a rank or a comparison")
    from agentic_core.religious_domain.composed_text import VOICE_ARABIC_RE
    if VOICE_ARABIC_RE.search(unicodedata.normalize("NFKC", said)):
        raise OutOfScope("a finding's sentence holds Arabic: a word is named by its number")
    return f


#  W1953 (P6.16 clause 6; merged round G53) - NEVER A RANK: no key of a result, a label or a competition's practice
#  answer names a rank, a place, a position, a leaderboard, a percentile or a comparison between learners
RANK_KEY = re.compile(r"rank|leader|place|position|percentil|compar|standing|podium|top_|_top|winner|better|best", re.I)


def refuse_a_rank(doc, at: str = "") -> None:
    """Refuse (OutOfScope) an answer with a key that ranks or compares learners, at any depth."""
    if isinstance(doc, dict):
        for k, v in doc.items():
            if RANK_KEY.search(str(k)):
                raise OutOfScope(f"an answer carries a key that ranks or compares learners ({at}{k})")
            refuse_a_rank(v, f"{at}{k}.")
    elif isinstance(doc, list):
        for v in doc:
            refuse_a_rank(v, at)


def summary() -> dict:
    """What every result and the scope answer carry."""
    return {"scope_version": VERSION,
            "assessed": [{"rule": r["id"], "family": r["family"], "label": r["label"], "checks": r["checks"],
                          **({"expected_counts": r["expected_counts"]} if "expected_counts" in r else {})}
                         for r in SCOPE["rules"]],
            "not_assessed": list(NOT_ASSESSED), "not_assessed_said": NOT_ASSESSED_SAID,
            "riwayah": SCOPE["riwayah"], "count_basis": SCOPE["count_basis"],
            "wording_review": SCOPE["wording_review"], "never": list(SCOPE["never"])}
