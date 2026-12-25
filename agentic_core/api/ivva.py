"""G119a (P18.12) - IVVA, THE ARM'S-LENGTH AGENCY: ITS RECORD, ITS STATUS AND A PERSON'S START. Mounted for the
administrator only (the Owner).

  GET  /api/v1/ivva/agency   the agency's record, read from G107's one catalogue (agentic_core/ivva/agency.py record())
  GET  /api/v1/ivva/status   read-only: the switch, the queue, the last run of each check, open requests, rows filed;
                             a status read changes nothing and offers no directing act
  GET  /api/v1/ivva/readiness  G122 (P18.15) - the Board's and the Chief's readiness report: a read-only digest of
                             docs/HOLD_READINESS.json addressed to the agency's reporting line; information only, it
                             offers no act and releases nothing (agentic_core/ivva/readiness.py report())
  POST /api/v1/ivva/start    the Owner starts ONE run: {"kind": "check", "check": "<a registered check>"} |
                             {"kind": "request", "request": {kind, commit, slices, packet}} |
                             {"kind": "ingest", "digest": "<sha256>"}; it queues one job on the one queue, which runs
                             only while the Owner's switch auto_ivva is on. A machine, a loop principal, an issued key, a
                             service identity or a job running as one is refused 403, and so is a start made on anyone's
                             behalf but the Owner's or the Board's: the AI CEO cannot instruct IVVA (decision 6)

Nothing here approves, releases, signs, decides or closes anything, and nothing connects outward.
"""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Body, Depends, HTTPException

from agentic_core.auth.core import get_current_user

router = APIRouter(prefix="/api/v1/ivva", tags=["ivva"])


@router.get("/agency")
async def ivva_agency(user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """The agency's record (read-only)."""
    from agentic_core.ivva import agency
    return agency.record()


@router.get("/status")
async def ivva_status(user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """The agency's status (read-only; it changes nothing)."""
    from agentic_core.ivva import agency
    return agency.status()


@router.get("/readiness")
async def ivva_readiness(user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """G122 - the readiness report (read-only; no act is offered from it)."""
    from agentic_core.ivva import readiness
    try:
        return readiness.report()
    except readiness.NotRead as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.post("/start")
async def ivva_start(body: Dict[str, Any] = Body(...), user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """The Owner starts one IVVA run (see the module)."""
    from agentic_core.ivva import agency
    try:
        return agency.start(user, body)
    except agency.Refused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)
