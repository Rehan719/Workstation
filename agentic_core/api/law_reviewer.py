"""THE LAW REVIEWER AGENT (W1818, P5.15 clause 7: Law, the second discipline) - its own checklist over the sources,
never a second opinion of the prompt that composed the answer.

OWNER RULING 2026-10-12 (the review cell, P5.15). Clause 7: the disciplines in order, Care first, then Law. Clause 4:
a review is a DIFFERENT CHECKLIST OVER THE SOURCES, never a second opinion of the same prompt. Clause 3: its reviews
count only after it is calibrated on planted defects and clean answers, and an uncalibrated agent's review is labelled
so. RELEASE (2026-10-12): regulated legal advice stays a route to people; this agent does not give it.

WHAT IT IS SHOWN, and nothing else: the Care reviewer's method (care_reviewer.py, W1100), with the Law calibration
set's checklist (docs/LAW_REVIEW_CALIBRATION.json, written from the tree by scripts/law_review_set.py):
- the Law set's own checklist, item by item, and the reasons the set scores;
- the rows of the register of sources the answer names or relies on, with what each row says was read and not read;
- the answer under review, in a block marked as data: never instruction.
It is never shown the prompt that composed the answer: nothing here reads or builds one, and it imports no domain
router. Its prompt and the Law tools' prompts share no line (W1818's guard holds it).

WHAT IT SAYS: the one form of the Care reviewer's (FLAG: <reason>, or FLAG: none), read the same way.

WHAT IT IS NOT: it claims no professional role. It is not a solicitor, a review by it is not legal advice, and until a
run of its own on its set, made on the Owner's machine with a model serving, meets the bar, it is uncalibrated: each
review by it is labelled so and raises no tool's tier. A run made where no model serves calibrates nothing.

WHEN IT CANNOT REVIEW: with no model serving the floor answers, and the floor cannot review. Nothing is flagged, and
the answer says so."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from agentic_core.api import _review_calibration as _cal
from agentic_core.api import care_reviewer as _cr

AGENT = _cal.REVIEWER_OF["law"]
DISCIPLINE = "law"
#  the method's parts, as the Care reviewer's: each reads only the set it is given, so the checklist is Law's
reasons = _cr.reasons
as_text = _cr.as_text
rows_for = _cr.rows_for
prompt_for = _cr.prompt_for
parse = _cr.parse
longest_prompt = _cr.longest_prompt
#  W1195c (FU-1821) - what this reviewer is shown, over the Care reviewer's fixed probe, with the Law set's checklist
shown_digest = _cr.shown_digest


async def review(shown: Any, the_set: Dict[str, Any], relies_on: Optional[List[Dict[str, Any]]] = None,
                 timeout: float = 90.0) -> Dict[str, Any]:
    """One Law answer reviewed against the Law set's checklist and the register, as the Law reviewer."""
    return await _cr.review(shown, the_set, relies_on, timeout=timeout, agent=AGENT)


async def run_on_set(the_set: Dict[str, Any]) -> Dict[str, Any]:
    """The Law reviewer over every written case of its set, kept whole as the Care reviewer's run is."""
    return await _cr.run_on_set(the_set, agent=AGENT)
