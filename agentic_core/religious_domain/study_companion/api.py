"""The study companion's routes (W1957; P6.18 clause 3), under /api/v1/qep. See the package's words.

GET /study-companion: what the companion does and never does, for an account it opens for; POST /study-companion: one
theme or question ({"question": ...}) or one passage by its numbers ({"passage": ...}), answered with the passages
quoted by reference, the named rendering's route, and the explanations a scholar approved (or "no approved explanation
yet"), or, for a ruling question, where it goes (Ask a Scholar, P6.17). Held (the package's hold): 423 with the held
sentence to every account it does not open for (review 1: the standing convention, every hold answers 423 with its
sentence), and 403 with its own sentence to a child's account, always (not a hold: never opened by a release). The
body is read bounded (MOST_BYTES) as JSON; a field the route does not take is refused without being named, and nothing
sent is said back. No text is kept (review 2: the log keeps only a row that a call was made).
"""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Request

from agentic_core.auth.core import get_current_user
from agentic_core.religious_domain import roles as _roles
from agentic_core.religious_domain.study_companion import companion as _co

_ASKS = [Depends(get_current_user)]
router = APIRouter(tags=["qep"], route_class=_roles.RoledRoute)


def _learner(user):
    """The signed-in adult the package's hold opens for, or the held refusal (423, the hold's sentence; review 1: every
    hold answers 423); a child's account never (403, its own sentence: an age rule, not a hold)."""
    from agentic_core.religious_domain import study_companion as _sc
    who = user if isinstance(user, dict) else None
    if _sc._child(who):
        raise HTTPException(status_code=403, detail=_sc.CHILD_NEVER)
    if not _sc.opens(who):
        raise HTTPException(status_code=423, detail=_sc.HELD)
    return who


async def _doc(request: Request):
    """The JSON body, read in chunks and refused past its bound before it is parsed; never said back."""
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > _co.MOST_BYTES:
            raise HTTPException(status_code=413, detail=f"Nothing was asked: a body is at most {_co.MOST_BYTES} bytes.")
    try:
        return json.loads(body.decode("utf-8")) if body.strip() else None
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise HTTPException(status_code=422, detail="Nothing was asked: the body is not JSON text.")


@router.get("/study-companion", dependencies=_ASKS)
async def study_companion_about(user: dict | None = Depends(get_current_user)):
    """What the companion does and never does (for an account the hold opens for)."""
    from agentic_core import holds as _holds
    from agentic_core.religious_domain import study_companion as _sc
    _learner(user if isinstance(user, dict) else None)
    return {"what": _co.WHAT,
            "takes": list(_co.FIELDS), "most_question": _co.MOST_QUESTION, "most_passages": _co.MOST_PASSAGES,
            "never": _co.NEVER, "kept": _co.NOTHING_KEPT, "basis": _co.BASIS, "hold": _sc.HOLD, "band": _holds.delivered_line(_sc.HOLD),
            "delivered": _holds.delivered_line(_sc.HOLD)}              # W2702 - the page's one plain line


@router.post("/study-companion", dependencies=_ASKS)
async def study_companion_ask(request: Request, user: dict | None = Depends(get_current_user)):
    """A theme or question, or a passage by its numbers: the companion's answer (see the module)."""
    _learner(user if isinstance(user, dict) else None)
    doc = await _doc(request)
    try:
        return await _co.answer(doc)
    except _co.Refusal as r:
        raise HTTPException(status_code=r.status, detail=r.detail)
