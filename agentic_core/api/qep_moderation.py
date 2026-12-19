"""Moderation by named people, its flag-only assist's door, and the volunteer translator workflow (G48: W1902 and X11,
P6.2 clause 2; W1904, P6.2 clause 5). Mount lines in agentic_core/app_mvp.py. Every answer comes from
religious_domain/moderation.py and religious_domain/translations.py; this module only asks them.

  POST /api/v1/qep/moderation/reports                              the report control (a signed-in adult)
  GET  /api/v1/qep/moderation/reports/mine                         the caller's own reports and the cases about them
  GET  /api/v1/qep/moderation/queue                                a rostered moderator's own queue
  POST /api/v1/qep/moderation/cases/{case_id}/decision             the case's named moderator decides, under their name
  POST /api/v1/qep/moderation/decisions/{decision_id}/appeal       the reporter or the subject appeals, once
  POST /api/v1/qep/moderation/appeals/{appeal_id}/decision         a different moderator upholds or overturns
  POST /api/v1/child-mode/moderation/tell-someone                  a child tells someone: a person reads it, no model
  GET  /api/v1/qep/translations                                    each locale's coverage, stated
  GET  /api/v1/qep/translations/{locale}/work                      a named translator's or reviewer's work
  POST /api/v1/qep/translations/{locale}/proposals                 a named translator proposes a string
  POST /api/v1/qep/translations/{locale}/proposals/{proposal_id}/review   the locale's named reviewer decides

Moderation's routes sit inside hold H58 (moderation.caller first; child mode's route through child_caller), the
translator workflow's inside hold H60 (translations.caller first). Nothing here removes anything, and no route here
calls a model.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from agentic_core.auth.core import get_current_user
from agentic_core.religious_domain import moderation as _mo
from agentic_core.religious_domain import translations as _tr
from agentic_core.religious_domain.roles import RoledRoute as _RoledRoute

router = APIRouter(prefix="/api/v1/qep/moderation", tags=["qep"], route_class=_RoledRoute)
child_router = APIRouter(prefix="/api/v1/child-mode/moderation", tags=["child-mode"], route_class=_RoledRoute)
translations_router = APIRouter(prefix="/api/v1/qep/translations", tags=["qep"], route_class=_RoledRoute)
_ASKS = [Depends(get_current_user)]


def _do(fn, *args):
    try:
        return fn(*args)
    except (_mo.Refusal, _tr.Refusal) as r:
        raise HTTPException(status_code=r.status, detail=r.detail)


def _who(gate, user):
    return _do(gate, user if isinstance(user, dict) else None)


class ReportIn(BaseModel):
    model_config = {"extra": "forbid"}
    kind: str = Field(..., min_length=1, max_length=40)
    ref: str = Field(..., min_length=1, max_length=120)
    reason: str = Field(..., min_length=1, max_length=40)
    words: Optional[str] = Field(None, max_length=500)


class DecisionIn(BaseModel):
    model_config = {"extra": "forbid"}
    outcome: str = Field(..., min_length=1, max_length=40)
    words: str = Field(..., min_length=1, max_length=500)


class AppealIn(BaseModel):
    model_config = {"extra": "forbid"}
    words: str = Field(..., min_length=1, max_length=500)


class TellIn(BaseModel):
    model_config = {"extra": "forbid"}
    words: Optional[str] = Field(None, max_length=300)


class ProposalIn(BaseModel):
    model_config = {"extra": "forbid"}
    key: str = Field(..., min_length=1, max_length=120)
    text: str = Field(..., min_length=1, max_length=300)


class ReviewIn(BaseModel):
    model_config = {"extra": "forbid"}
    decision: str = Field(..., min_length=1, max_length=20)
    note: Optional[str] = Field(None, max_length=300)


# ── moderation (hold H58) ─────────────────────────────────────────────────────────────────────────────────────────
@router.post("/reports", dependencies=_ASKS)
async def qep_moderation_report(body: ReportIn, user: dict | None = Depends(get_current_user)):
    """W1902 - the report control: a case given at once to a named moderator (or waiting, said so)."""
    who = _who(_mo.caller, user)
    return {"reported": _do(_mo.report, who, body.kind, body.ref, body.reason, body.words), "basis": _mo.SCOPE}


@router.get("/reports/mine", dependencies=_ASKS)
async def qep_moderation_mine(user: dict | None = Depends(get_current_user)):
    """W1902 - the caller's own reports and the cases about them, each with its decision and appeal."""
    return _do(_mo.mine, _who(_mo.caller, user))


@router.get("/queue", dependencies=_ASKS)
async def qep_moderation_queue(user: dict | None = Depends(get_current_user)):
    """W1902 - a rostered moderator's own queue: their cases (reported or flagged) and the appeals given to them."""
    return _do(_mo.queue, _who(_mo.caller, user))


@router.post("/cases/{case_id}/decision", dependencies=_ASKS)
async def qep_moderation_decide(case_id: str, body: DecisionIn, user: dict | None = Depends(get_current_user)):
    """W1902 - the case's named moderator decides, under their name (no rostered moderator's name: refused)."""
    return _do(_mo.decide, _who(_mo.caller, user), case_id, body.outcome, body.words)


@router.post("/decisions/{decision_id}/appeal", dependencies=_ASKS)
async def qep_moderation_appeal(decision_id: str, body: AppealIn, user: dict | None = Depends(get_current_user)):
    """W1902 - an appeal, once, by the reporter or the subject; heard by a different moderator."""
    return _do(_mo.appeal, _who(_mo.caller, user), decision_id, body.words)


@router.post("/appeals/{appeal_id}/decision", dependencies=_ASKS)
async def qep_moderation_appeal_decide(appeal_id: str, body: DecisionIn,
                                       user: dict | None = Depends(get_current_user)):
    """W1902 - the appeal's moderator (never the decision's) upholds or overturns; an overturned takedown is lifted."""
    return _do(_mo.decide_appeal, _who(_mo.caller, user), appeal_id, body.outcome, body.words)


@child_router.post("/tell-someone", dependencies=_ASKS)
async def child_mode_tell_someone(body: TellIn, user: dict | None = Depends(get_current_user)):
    """W1902 - a child tells someone: a case for a person only. No model reads a child's words."""
    return _do(_mo.report_by_child, _who(_mo.child_caller, user), body.words)


# ── the translator workflow (hold H60) ────────────────────────────────────────────────────────────────────────────
@translations_router.get("", dependencies=_ASKS)
async def qep_translations(user: dict | None = Depends(get_current_user)):
    """W1904 - each locale's coverage, stated, and the caller's own part in the workflow."""
    return _do(_tr.coverage, _who(_tr.caller, user))


@translations_router.get("/{locale}/work", dependencies=_ASKS)
async def qep_translations_work(locale: str, user: dict | None = Depends(get_current_user)):
    """W1904 - a named translator's or reviewer's work for the locale: the English strings and the proposals."""
    return _do(_tr.work, _who(_tr.caller, user), locale)


@translations_router.post("/{locale}/proposals", dependencies=_ASKS)
async def qep_translations_propose(locale: str, body: ProposalIn, user: dict | None = Depends(get_current_user)):
    """W1904 - a named translator proposes a string in their own words (never sacred text, never a model's)."""
    return _do(_tr.propose, _who(_tr.caller, user), locale, body.key, body.text)


@translations_router.post("/{locale}/proposals/{proposal_id}/review", dependencies=_ASKS)
async def qep_translations_review(locale: str, proposal_id: str, body: ReviewIn,
                                  user: dict | None = Depends(get_current_user)):
    """W1904 - the locale's named reviewer approves or returns a proposal, under their name."""
    return _do(_tr.review, _who(_tr.caller, user), locale, proposal_id, body.decision, body.note)
