"""THE ONE AI-GENERATED LABEL (W1953, P6.16 clause 4; merged round G53). Every result recitation scoring makes, on every
surface that shows one, carries this block: the label LABEL ("AI-generated, not reviewed by a teacher/scholar") with
its scope (what version 1 assesses and everything it does not), its confidence (rule by rule, whether the generated
calibration report calibrates the rule and, if not, that the confidence is the measure's own) and its sources (the
verified text the verse's sounds were derived from, the acoustic model's register row and the calibration report).

ONE LABEL. The wording lives here only. The pages draw it through one component (components/qep/AiLabel.tsx, which
draws the server's words and types none of its own), and a page that is handed a result without this block draws no
finding (it fails closed). P6.17's answers reuse the same component with their own block.

A TEACHER'S REVIEW IS OPTIONAL (clause 4): a later spot-check, never a gate before the learner sees the result; the
label says no teacher has reviewed this one. Access stays the Owner's review accounts (H21) until the solicitor and the
Owner's dated release.

THE CHILD'S WORDS (clause 5): CHILD_LABEL says the same thing in words a child understands; the child's form
(child_form) is the same scoring, calibrated and verified as an adult's, and shows a child only a rule the generated
report calibrates. NEVER (clause 6): no rank, no comparison between learners, no leaderboard and no score kept beyond
the learner's own record (scope.refuse_a_rank is asked of every block and every result).
"""
from __future__ import annotations

from typing import Iterable, Optional

LABEL = "AI-generated, not reviewed by a teacher/scholar"
CHILD_LABEL = ("A computer made these tips, not a teacher. Computers can get things wrong. Your teacher knows best.")
SPOT_CHECK_SAID = ("A teacher's review is optional: a teacher may spot-check a result later, but it is not a gate "
                   "before you see it, and no teacher or scholar has reviewed this one.")
NEVER_SAID = ("Nobody is placed above or below anyone else, no learner is set beside another, and nothing is kept "
              "beyond your own record.")
TEXT_SOURCE_SAID = ("the verse's sounds, derived by this version's rules from the sourced text the platform cached on "
                    "this machine")
CONFIDENCE_SAID = ("Each finding carries a confidence from 0 to 1. A rule's confidence is agreement with qualified "
                   "teachers only where the generated calibration report calibrates that rule; otherwise it is the "
                   "measure's own.")


def _rules(only: Optional[Iterable[str]] = None) -> list:
    from agentic_core.religious_domain.recitation_scoring import calibration, scope
    ids = list(scope.RULES) if only is None else [r for r in only if r in scope.RULES]
    return [{"rule": r, "label": scope.RULES[r]["label"], "calibrated": calibration.is_calibrated(r),
             "said": calibration.rule_said(r)} for r in ids]


def block(only: Optional[Iterable[str]] = None, *, child: bool = False) -> dict:
    """The label with its scope, confidence and sources, for the rules named (every rule of the scope by default)."""
    from agentic_core.religious_domain.recitation_scoring import calibration, model, scope
    rules = _rules(only)
    out = {"label": LABEL, "spot_check": SPOT_CHECK_SAID, "never": NEVER_SAID,
           "scope": {"version": scope.VERSION, "assessed": [r["label"] for r in rules],
                     "not_assessed_said": scope.NOT_ASSESSED_SAID},
           "confidence": {"said": CONFIDENCE_SAID, "rules": rules},
           "sources": [{"id": "verified-text", "said": TEXT_SOURCE_SAID},
                       {"id": model.ROW, "said": model.said()["said"]},
                       {"id": calibration.REPORT, "said": calibration.summary()["said"]}]}
    if child:
        out["child_label"] = CHILD_LABEL
    scope.refuse_a_rank(out)
    return out


def carries(doc) -> bool:
    """Whether an answer carries the label whole (the guard and the competitions' practice ask it)."""
    b = doc.get("ai_label") if isinstance(doc, dict) else None
    return (isinstance(b, dict) and b.get("label") == LABEL and isinstance(b.get("scope"), dict)
            and isinstance(b.get("confidence"), dict) and isinstance(b.get("sources"), list) and bool(b["sources"]))
