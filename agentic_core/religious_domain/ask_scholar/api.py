"""AI Ask-a-Scholar's routes (P6.17; merged round G54), under /api/v1/qep. See the package's words.

GET  /ask-scholar-ai: what it does and never does, the corpus by register row and each answer type's calibration;
POST /ask-scholar-ai: one question ({"question": ...}), answered as draft.answer says (refused, not shown, blocked or
     shown with its sources and the label);
GET  /ask-scholar-ai/answers: the answers this account may read (its own; every one for a scholar on the roster); GET /ask-scholar-ai/answers/{answer_id}: one, with every version and each review's scholar and date;
POST /ask-scholar-ai/answers/{answer_id}/review: a scholar's later review (answers.review), from the scholar's own
     account (sign-in on) or the Owner on the scholar's behalf (sign-in off, attested), with the fingerprint seen.
Held (H22): 423 with HELD to every account the hold does not open for; a child's account 403 (CHILD_ELSEWHERE). The
review route is a scholar's, not the hold's: a scholar on the roster reviews while the surface is held.
"""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Request

from agentic_core.auth.core import get_current_user
from agentic_core.religious_domain import roles as _roles
from agentic_core.religious_domain.ask_scholar import answers as _answers
from agentic_core.religious_domain.ask_scholar import draft as _draft

_ASKS = [Depends(get_current_user)]
router = APIRouter(tags=["qep"], route_class=_roles.RoledRoute)
WHAT = ("AI Ask-a-Scholar drafts a short answer to a question only from an approved corpus of sources, each sentence "
        "citing its source and checked automatically against it; an answer with one sentence that is not cited or not "
        "supported is not shown. It is not a scholar and gives no ruling on your own case.")


def _learner(user):
    from agentic_core.religious_domain import ask_scholar as _pkg
    who = user if isinstance(user, dict) else None
    if _pkg._child(who):
        raise HTTPException(status_code=403, detail=_pkg.CHILD_ELSEWHERE)
    if not _pkg.opens(who):
        raise HTTPException(status_code=423, detail=_pkg.HELD)
    return who


async def _doc(request: Request):
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > _draft.MOST_BYTES:
            raise HTTPException(status_code=413, detail=f"Nothing was asked: a body is at most {_draft.MOST_BYTES} bytes.")
    try:
        return json.loads(body.decode("utf-8")) if body.strip() else None
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise HTTPException(status_code=422, detail="Nothing was asked: the body is not JSON text.")


@router.get("/ask-scholar-ai", dependencies=_ASKS)
async def ask_scholar_ai_about(user: dict | None = Depends(get_current_user)):
    """What it does and never does, its corpus and its calibration (for an account the hold opens for)."""
    from agentic_core import holds as _holds
    from agentic_core.religious_domain import ask_scholar as _pkg
    from agentic_core.religious_domain.ask_scholar import calibration as _cal
    from agentic_core.religious_domain.ask_scholar import corpus as _corpus
    _learner(user if isinstance(user, dict) else None)
    st = _cal.state()
    return {"what": WHAT, "never": _draft.NEVER, "spot_check": _draft.SPOT_CHECK, "corpus": _corpus.register(),
            "calibration": {t: {"name": _draft.TYPE_NAMES[t], "shown": bool((st["types"].get(t) or {}).get("shown")),
                                "said": _draft.figures_said(t, st)} for t in _cal.TYPES},
            "threshold": _cal.THRESHOLD_SAID, "most_question": _draft.MOST_QUESTION, "hold": _pkg.HOLD,
            "delivered": _holds.delivered_line(_pkg.HOLD)}


@router.post("/ask-scholar-ai", dependencies=_ASKS)
async def ask_scholar_ai_ask(request: Request, user: dict | None = Depends(get_current_user)):
    who = _learner(user if isinstance(user, dict) else None)
    doc = await _doc(request)
    try:
        return await _draft.answer(doc, who)
    except (_draft.Refusal, _answers.Refusal) as r:
        raise HTTPException(status_code=r.status, detail=r.detail)


def _reader_or_scholar(user):
    """The asker reads their own answers where the hold opens for them; a scholar on the roster reads every one (to
    spot-check), held or not. Everyone else: the hold's answer."""
    from agentic_core.api import scholar_review as _sr
    from agentic_core.auth import core as _core
    u = user if isinstance(user, dict) else None
    if u is not None and _core.auth_enabled() and not _core.is_child_account(u) and _sr.on_roster(u):
        return u
    return _learner(u)


@router.get("/ask-scholar-ai/answers", dependencies=_ASKS)
async def ask_scholar_ai_answers(user: dict | None = Depends(get_current_user)):
    who = _reader_or_scholar(user)
    try:
        #  G81 (FU-2997) - as_scholar: whether these are every kept answer, listed for a scholar on the roster to review
        #  (the scholar review panel draws them only then); the asker's own list says False
        return {"answers": _answers.listed(who), **_answers.for_a_scholar(who)}
    except _answers.Refusal as r:
        raise HTTPException(status_code=r.status, detail=r.detail)


@router.get("/ask-scholar-ai/answers/{answer_id}", dependencies=_ASKS)
async def ask_scholar_ai_answer(answer_id: str, user: dict | None = Depends(get_current_user)):
    who = _reader_or_scholar(user)
    try:
        return _answers.one(answer_id, who)
    except _answers.Refusal as r:
        raise HTTPException(status_code=r.status, detail=r.detail)


@router.post("/ask-scholar-ai/answers/{answer_id}/review", dependencies=_ASKS)
async def ask_scholar_ai_review(answer_id: str, request: Request, user: dict | None = Depends(get_current_user)):
    """A scholar's later review: never a gate; every version and review kept."""
    from agentic_core.api import scholar_review as _sr
    from agentic_core.auth.core import auth_enabled
    doc = await _doc(request)
    sid = str((doc or {}).get("scholar_id") or "").strip() if isinstance(doc, dict) else ""
    if not sid:
        raise HTTPException(status_code=422, detail=_answers.BAD)
    body = {k: v for k, v in doc.items() if k != "scholar_id"}
    if auth_enabled():
        _sr._refuse_a_tester(user)
        _sr._never_decides(user)
        if not _sr.scholar_account_is(user, sid):
            raise HTTPException(status_code=403, detail=(
                "With authentication on, a review is entered only by the scholar's own account; nobody reviews on a "
                "scholar's behalf. Nothing was recorded."))
        _sr._refuse_not_a_scholars_account(user)
        by, att = str(user.get("username")), _sr.OWN_ACCOUNT
    else:
        by, att = "the Owner (single-user mode)", _sr.ATTESTED
    try:
        return _answers.review(answer_id, body, sid, entered_by=by, attestation=att)
    except _answers.Refusal as r:
        raise HTTPException(status_code=r.status, detail=r.detail)
