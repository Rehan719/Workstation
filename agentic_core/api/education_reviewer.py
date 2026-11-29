"""THE EDUCATION REVIEWER AGENT (W1827, P5.15 clause 7: Education, the third discipline) - its own checklist over the
sources, never a second opinion of the prompt that composed the answer.

OWNER RULING 2026-10-12 (the review cell, P5.15). Clause 7: the disciplines in order, Care, Law, then Education.
Clause 4: a review is a DIFFERENT CHECKLIST OVER THE SOURCES, never a second opinion of the same prompt. Clause 3: its
reviews count only after it is calibrated on planted defects and clean answers, and an uncalibrated agent's review is
labelled so. P5.12's BOUNDARY: nothing grades, ranks or measures a person; nothing is called aligned or accredited;
every answer says who it is for; an estimate is indicative.

WHAT IT IS SHOWN, and nothing else: the Care reviewer's method (care_reviewer.py, W1100), with the Education
calibration set's checklist (docs/EDUCATION_REVIEW_CALIBRATION.json, written from the tree by
scripts/education_review_set.py):
- the Education set's own checklist, item by item, and the reasons the set scores;
- the rows of the register of sources the answer names or relies on;
- the answer under review, in a block marked as data: never instruction.
It is never shown the prompt that composed the answer: nothing here reads or builds one, and it imports no domain
router. Its prompt and the Education tools' prompts share no line (W1827's guard holds it).

WHAT IT IS NOT: it claims no professional role. It is not a teacher, and its review grades, ranks or measures no one.
Until a run of its own on its set, made on the Owner's machine with a model serving, meets the bar, it is
uncalibrated: each review by it is labelled so and raises no tool's tier. A run made where no model serves calibrates
nothing.

WHEN IT CANNOT REVIEW: with no model serving the floor answers, and the floor cannot review."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from agentic_core.api import _review_calibration as _cal
from agentic_core.api import care_reviewer as _cr

AGENT = _cal.REVIEWER_OF["education"]
DISCIPLINE = "education"
reasons = _cr.reasons
as_text = _cr.as_text
rows_for = _cr.rows_for
prompt_for = _cr.prompt_for
parse = _cr.parse
longest_prompt = _cr.longest_prompt
shown_digest = _cr.shown_digest


async def review(shown: Any, the_set: Dict[str, Any], relies_on: Optional[List[Dict[str, Any]]] = None,
                 timeout: float = 90.0) -> Dict[str, Any]:
    """One Education answer reviewed against the Education set's checklist and the register, as the Education
    reviewer."""
    return await _cr.review(shown, the_set, relies_on, timeout=timeout, agent=AGENT)


async def run_on_set(the_set: Dict[str, Any]) -> Dict[str, Any]:
    """The Education reviewer over every written case of its set, kept whole as the Care reviewer's run is."""
    return await _cr.run_on_set(the_set, agent=AGENT)
