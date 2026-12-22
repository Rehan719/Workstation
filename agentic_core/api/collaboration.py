"""W3333 (AP-34, P17.33; merged round G41) - THE COLLABORATION CENTRE'S READS, for the one Centre page.

  GET /api/v1/interop/centre        every spoken namespace's eight computed states, each three-valued with its basis
                                    (agentic_core/interop/centre.py), the peers (a peer's address as fenced text, never
                                    fetched), the delegations live, the stops standing, the approvals waiting and the
                                    coverage matrix (docs/PROTOCOL_COVERAGE.json)
  GET /api/v1/interop/centre/mcp    the MCP grants tab: MCP-B04's governance panel (agentic_core/mcp/projections.py
                                    governance_panel), held behind its own hold (H56) as well

Both are held behind the one Centre page's hold (H101): the review accounts, the administrator signed in, and the one
person with sign-in off on a machine that is not production (W2702). A machine (a loop principal, the biobus, a key)
is refused. They read: nothing here sets a switch, listens, connects, fetches, sends or reaches a model."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from agentic_core.auth.core import get_current_user

router = APIRouter(prefix="/api/v1/interop/centre", tags=["interop"])
HELD = ("held: the one Centre page is shown to the review accounts only while its hold stands "
        "(docs/HOLDS_REGISTER.json)")


def _gate(user: Any) -> None:
    from agentic_core import holds
    from agentic_core.auth import owner_ids
    why = owner_ids.person_refusal(user)
    if why:
        raise HTTPException(status_code=403, detail=why)
    if not holds.is_open("H101", user):
        raise HTTPException(status_code=423, detail=HELD)


@router.get("")
async def collaboration_centre(user: dict | None = Depends(get_current_user)) -> dict:
    """AP-34: the namespaces' computed states, the peers, delegations, stops and the coverage matrix."""
    _gate(user)
    from agentic_core.interop import centre
    return centre.states()


@router.get("/mcp")
async def mcp_grants_tab(user: dict | None = Depends(get_current_user)) -> dict:
    """The MCP grants tab: the governance panel (ids, counts and state words), or its held sentence."""
    _gate(user)
    from agentic_core.mcp import projections
    return projections.governance_panel(user)
