"""The teacher's own view and an institution's own space (G46: W1901, P6.1 clauses 3-4; FU-2821). One mount line in
agentic_core/app_mvp.py. Every answer comes from religious_domain/teachers.py and religious_domain/institutions.py;
this module only asks them.

  GET  /api/v1/qep/teacher                                       the teacher's onboarding record and own circles, and
                                                                 the second educator's held state (hold H11)
  GET  /api/v1/qep/teacher/circles/{circle_id}                   one of the teacher's own circles (another's: 404)
  GET  /api/v1/qep/institutions                                  the institutions the caller administers or is in
  GET  /api/v1/qep/institutions/{institution_id}                 one of them (another's: 404, as for none)
  POST /api/v1/qep/institutions/{institution_id}/members         its administrator adds an adult account
  POST /api/v1/qep/institutions/{institution_id}/circles         its administrator attaches a member's circle

The teacher's routes sit inside the teaching circle's hold (H28: circle.caller first); the institutions' routes inside
hold H55 (institutions.caller first). Nothing here removes anything.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from agentic_core.auth.core import get_current_user
from agentic_core.religious_domain import circle as _ci
from agentic_core.religious_domain import institutions as _in
from agentic_core.religious_domain import teachers as _te
from agentic_core.religious_domain.roles import RoledRoute as _RoledRoute

router = APIRouter(prefix="/api/v1/qep", tags=["qep"], route_class=_RoledRoute)
_ASKS = [Depends(get_current_user)]


def _do(fn, *args):
    try:
        return fn(*args)
    except (_ci.Refusal, _te.Refusal, _in.Refusal) as r:
        raise HTTPException(status_code=r.status, detail=r.detail)


class MemberIn(BaseModel):
    model_config = {"extra": "forbid"}
    account: str = Field(..., min_length=1, max_length=120)


class CircleIn(BaseModel):
    model_config = {"extra": "forbid"}
    circle_id: str = Field(..., min_length=1, max_length=40)


@router.get("/teacher", dependencies=_ASKS)
async def qep_teacher(user: dict | None = Depends(get_current_user)):
    """W1901 - the teacher's own onboarding record and own circles; the second educator is held (H11)."""
    who = _do(_ci.caller, user if isinstance(user, dict) else None)
    return _do(_te.view, who)


@router.get("/teacher/circles/{circle_id}", dependencies=_ASKS)
async def qep_teacher_circle(circle_id: str, user: dict | None = Depends(get_current_user)):
    """W1901 - one of the teacher's own circles: its learners whose opt-in stands and the facts assigned them."""
    who = _do(_ci.caller, user if isinstance(user, dict) else None)
    return _do(_te.circle_of, who, circle_id)


@router.get("/institutions", dependencies=_ASKS)
async def qep_institutions(user: dict | None = Depends(get_current_user)):
    """W1901 - the institutions this account administers or is a member of."""
    who = _do(_in.caller, user if isinstance(user, dict) else None)
    return _do(_in.mine, who)


@router.get("/institutions/{institution_id}", dependencies=_ASKS)
async def qep_institution(institution_id: str, user: dict | None = Depends(get_current_user)):
    """W1901 - one institution's own space, to its administrator and members only."""
    who = _do(_in.caller, user if isinstance(user, dict) else None)
    return _do(_in.read, who, institution_id)


@router.post("/institutions/{institution_id}/members", dependencies=_ASKS)
async def qep_institution_member(institution_id: str, body: MemberIn, user: dict | None = Depends(get_current_user)):
    """W1901 - the institution's administrator adds an adult account (never a child's)."""
    who = _do(_in.caller, user if isinstance(user, dict) else None)
    return {"added": _do(_in.add_member, who, institution_id, body.account), "basis": _in.SCOPE}


@router.post("/institutions/{institution_id}/circles", dependencies=_ASKS)
async def qep_institution_circle(institution_id: str, body: CircleIn, user: dict | None = Depends(get_current_user)):
    """W1901 - the institution's administrator attaches a circle run by one of its members."""
    who = _do(_in.caller, user if isinstance(user, dict) else None)
    return {"attached": _do(_in.attach_circle, who, institution_id, body.circle_id), "basis": _in.SCOPE}
