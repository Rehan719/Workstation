"""ATS's stop and its mode, for the administrator (W2101, P8.2). Mounted with the administrator's dependency.

  POST /api/v1/ops/ats/stop   ATS to OFF now, with who, when and why: no approval, nothing of Change Control read, the
                              UEG appended after (a failed append is reported and never blocks the stop). It takes a
                              reason and nothing else: a body naming a mode is refused (422), and no route raises it.
                              The stop is never held: a stop that waited on the holds register could not be relied on.
  GET  /api/v1/ops/ats/mode   the mode, who set it, when and why, and the sentence for each mode. Held from the public
                              (hold H39): with sign-in on, ON for the Owner's review accounts only.

There is no route that sets the mode: a raise is a Board-ratified Change Control change (agentic_core/ops/mode.py).
"""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from agentic_core.api._strict_models import STRICT
from agentic_core.auth.core import auth_enabled, get_current_user, request_owner_id
from agentic_core.ops import mode as ats_mode

router = APIRouter(prefix="/api/v1/ops", tags=["ats-ops"])

HOLD_ID = "H39"
HELD = ("Held from the public: ATS's mode and its sentences are built and ON for the Owner's review accounts only (their "
        "row of the holds register); this account is not one of those. The stop is not held: POST "
        "/api/v1/ops/ats/stop, or python -m agentic_core.ops stop on the machine.")


class StopRequest(BaseModel):
    model_config = STRICT          # a reason and nothing else: a mode named here is refused, never read
    reason: str = Field("", max_length=500)


def _held(user: Any) -> None:
    from agentic_core import holds
    if auth_enabled() and not holds.is_open("H39", user if isinstance(user, dict) else None):
        raise HTTPException(status_code=423, detail=HELD)


@router.post("/ats/stop")
async def ats_stop(req: StopRequest = StopRequest(), user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """Stop ATS now. The administrator's (the router's mount); no approval; reads nothing of Change Control."""
    signed = auth_enabled() and isinstance(user, dict)
    who = (f"user:{request_owner_id(user)}" if signed else "the administrator (sign-in is off)")
    out = ats_mode.stop(who, req.reason, via="route")
    if not out["stopped"]:              # review 1 of A01 - a stop that did not land is never answered 200
        raise HTTPException(status_code=503, detail=out)
    out["ledger"] = await ats_mode.log_stop(out, request_owner_id(user) if signed else "ops.route", verified=signed)
    return out


@router.get("/ats/mode")
def ats_mode_status(user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """The ATS mode as the suspension record gives it; reads, writes nothing."""
    _held(user)
    st = ats_mode.read_mode()
    return {**st, "modes": list(ats_mode.MODES), "sentences": dict(ats_mode.MODE_SENTENCES),
            "actions_basis": ats_mode.ACTIONS_BASIS,      # review 1 of A01 - no ATS action is built yet
            "raise_basis": ats_mode.RAISE_BASIS, "stop_basis": ats_mode.STOP_BASIS,
            "record": ats_mode.RECORD_NAME}
