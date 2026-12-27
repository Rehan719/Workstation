"""G181 (FU-9752) - WHAT A PAGE READS FOR THE ONE TICK BOX (the Owner's ruling of 27 December 2026: "Yes, tick each request").

Two reads. Neither sets anything, and neither is a mark: the mark is a header on the request it is given for
(agentic_core/ai/persons_mark.py)."""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends

from agentic_core.ai import persons_mark
from agentic_core.auth import owner_ids
from agentic_core.auth.core import get_current_user

router = APIRouter(prefix="/api/v1/send-outside", tags=["send-outside"])


@router.get("")
async def send_outside_state(user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """Whether a tick could send anything now, to whom, and the doors that take one. The box is shown only when
    `possible` is true."""
    now = await persons_mark.possible(user if isinstance(user, dict) else None)
    #  FU-9755 - `on`: the Owner's switch, read and never set. A page says why an answer stayed only while it is on
    from agentic_core.ai.native import model_resource
    return {**now, "on": bool(model_resource.external_allowed()), "doors": persons_mark.tick_doors() if now["possible"] else [], "header": persons_mark.HEADER}


@router.get("/requests/{mark}")
async def send_outside_request(mark: str,
                               user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """What became of the one request that carried this mark: whether it is answered, and to whom anything was sent.
    Kept in this process's memory only, with no word of the request. Anything that is no mark reads as one not known."""
    return persons_mark.outcome(mark, owner_ids.account_id_of(user))
