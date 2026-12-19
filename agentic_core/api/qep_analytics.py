from fastapi import APIRouter
from typing import Dict, Any

from agentic_core.religious_domain.roles import RoledRoute as _RoledRoute   # W1772 (M14, FU-1927) - each answer's role
router = APIRouter(prefix="/qep/analytics", tags=["QEP Analytics"], route_class=_RoledRoute)

from agentic_core.ueg.ueg_manager import UEGManager

ueg = UEGManager()

@router.get("/overview")
async def qep_analytics_overview():
    """QEP analytics are NOT measured, and this says so instead of inventing them.

    W400 - this endpoint called ueg.get_summary(), which has never existed: UEGManager exposes only
    write operations (add_claim, add_insight, ...) and no read API at all, so a plain GET raised
    AttributeError. It could never have worked.

    Repairing the crash would have been worse than the crash, because the body was almost entirely
    invented: accuracy_score 0.999, morphology_coverage "99.9%", quiz_accuracy "98.2%",
    study_groups_active 42, a scholar trust network with avg_oxytocin 0.992, and a real count with
    "+ 1024  # v128 scaling" added to it. No measurement produced any of it.

    Until there is a source to compute them from, this reports that plainly.
    """
    return {
        "measured": False,
        "metrics": {},
        #  W1772 (M14, FU-1927) - the reserved demo learner is left out of every count, and this answer counts nothing
        "demo_learner_counted": False,
        "demo_basis": ("the reserved demo learner's records (religious_domain/api.py DEMO_LEARNER_ID) are left out of "
                       "every count; this answer counts nothing at all, so there is nothing for them to be left out of"),
        "detail": (
            "QEP analytics are not implemented. The UEG manager exposes only write operations, so "
            "there is no source to compute active students, verified scholars or annotation counts "
            "from. This endpoint previously returned hardcoded figures that no measurement produced."
        ),
    }


#  G48 (W1910, P6.5 clauses 4-5) - ROLE-SCOPED COUNTS (agentic_core/religious_domain/counts.py): an institution's
#  administrator's counts of their own institution (inside hold H55), a circle's onboarded teacher's counts of their own
#  circle with its common returns and trouble spots, and a learner's own permission to be counted (inside hold H28).
#  Every count is of people who gave permission, never fewer than the minimum group size, never naming anyone; the
#  administrator's platform counts are the console's (agentic_core/api/qep_admin.py). Nothing here trains a model.
from fastapi import Depends as _Depends48, HTTPException as _HTTP48  # noqa: E402
from pydantic import BaseModel as _Model48  # noqa: E402

from agentic_core.auth.core import get_current_user as _user48  # noqa: E402


def _do48(fn, *args):
    from agentic_core.religious_domain import circle as _ci, counts as _co, institutions as _in
    try:
        return fn(*args)
    except (_ci.Refusal, _co.Refusal, _in.Refusal) as r:
        raise _HTTP48(status_code=r.status, detail=r.detail)


class CountedIn(_Model48):
    model_config = {"extra": "forbid"}
    counted: bool
    #  G48 landing: with a circle's id, the circle's onboarded teacher consents (or withdraws consent) to their circle
    #  being in the counts of the institutions it is attached to; without one, the learner's own permission
    circle_id: str | None = None


@router.get("/institution/{institution_id}")
async def qep_counts_institution(institution_id: str, user: dict | None = _Depends48(_user48)):
    """W1910 (clause 4) - an institution's administrator's counts of their own institution (another's: 404)."""
    from agentic_core.religious_domain import counts as _co, institutions as _in
    who = _do48(_in.caller, user if isinstance(user, dict) else None)
    return _do48(_co.institution_counts, who, institution_id)


@router.get("/circle/{circle_id}")
async def qep_counts_circle(circle_id: str, user: dict | None = _Depends48(_user48)):
    """W1910 (clauses 4-5) - the teacher's counts of their own circle, with its common returns and trouble spots."""
    from agentic_core.religious_domain import circle as _ci, counts as _co
    who = _do48(_ci.caller, user if isinstance(user, dict) else None)
    return _do48(_co.circle_counts, who, circle_id)


@router.get("/permission")
async def qep_counts_permission(user: dict | None = _Depends48(_user48)):
    """W1910 - whether the caller gave permission to be counted."""
    from agentic_core.religious_domain import circle as _ci, counts as _co
    who = _do48(_ci.caller, user if isinstance(user, dict) else None)
    return _do48(_co.my_permission, who)


@router.post("/permission")
async def qep_counts_permission_set(body: CountedIn, user: dict | None = _Depends48(_user48)):
    """W1910 - the learner gives or withdraws permission to be counted (their own act only); with circle_id, the circle's
    teacher gives or withdraws consent to their circle being in its institutions' counts (their own circle only)."""
    from agentic_core.religious_domain import circle as _ci, counts as _co
    who = _do48(_ci.caller, user if isinstance(user, dict) else None)
    if body.circle_id is not None:
        return _do48(_co.give_circle_consent if body.counted else _co.withdraw_circle_consent, who, body.circle_id)
    return _do48(_co.give_permission if body.counted else _co.withdraw_permission, who)
