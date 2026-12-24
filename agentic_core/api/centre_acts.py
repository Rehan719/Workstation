"""Merged round G88 (FU-2841, FU-2854, FU-2971, FU-2974; P17.33) - A PERSON'S ACTS ON THE COLLABORATION CENTRE, and its
two reviewer-safe reads, for the one Centre page.

  GET  /api/v1/interop/centre/card          FU-2854: this platform's A2A Agent Card read-only, for the review accounts
                                            and the administrator alike (the card names paths only, never a host or a
                                            model id: card.problems refuses one); internal only, never published
  GET  /api/v1/interop/centre/lifecycle     FU-2974: every capability lead's derived state and its basis, by lead id,
                                            kind and function; NO evidence text and no evidence digest
  POST /api/v1/interop/centre/stop          FU-2971: a person's scoped stop {scope, typed}: one peer, one protocol, one
                                            entity or all, the scope typed back exactly; recorded with who (an account
                                            id, never a name) and when (stop.py). NO LIFT: lifting stays the Owner's at
                                            the terminal, and no route here lifts
  POST /api/v1/interop/centre/peers/{peer_id}/move
                                            FU-2841: an administrator's move of a peer (assess, review, suspend,
                                            retire) {move, typed}, "<move> <peer id>" typed back; peers.transition
                                            records the role, never the person's name

EVERY ONE IS HELD with the one Centre page (H66) and is a PERSON'S: a loop principal, an issued key, the biobus, an MCP
client or any machine is refused first (owner_ids.person_refusal), then the hold (423). An ACT is then:
  - never a review account's: a review account reads (REVIEW_READS);
  - the stop of all, of a protocol or of a peer: an administrator's own account, re-read now (with sign-in off, the one
    person: the Owner); a peer listed for an entity another account owns is answered as a peer that is not listed;
  - the stop of one entity: that entity's owner's (owner_ids.is_owner); anyone else meets the entity's unknown-id answer,
    an administrator included (refused across entities);
  - a peer's move: with sign-in on, an administrator's own account (peers.person_refusal); with sign-in off the page
    refuses and names the terminal (python -m agentic_core.interop peers ...), whose checks a page cannot meet.
Nothing here listens, connects, fetches, sends, sets a switch or reaches a model; the moves and the stop change only the
one grant and delegation ledger's records, through their own modules' writers."""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from agentic_core.api._strict_models import STRICT
from agentic_core.auth.core import get_current_user

router = APIRouter(prefix="/api/v1/interop/centre", tags=["interop"])

REVIEW_READS = ("refused: a review account reads the Centre and makes no act on it; a stop or a peer's move is made by "
                "the person whose platform or entity it is")
ADMIN_ONLY = ("refused: a stop of the whole platform, of a protocol or of a peer is an administrator's own act (with "
              "sign-in off, the Owner's)")
UNKNOWN_ENTITY = "no entity by that id is yours to stop"
UNKNOWN_PEER = "no peer by that id is listed"
TYPED = "refused: the confirmation typed back is not {want!r}; nothing was changed"
TERMINAL = ("refused: with sign-in off a peer's trust is moved by the Owner at the terminal (python -m "
            "agentic_core.interop peers assess|review|suspend|retire <peer id>); a page cannot meet its checks")
#  the page's words for a person's moves, onto peers.MOVES (retire is revoke: every record and key kept)
PEER_MOVES = {"assess": "assessed", "review": "approved", "suspend": "suspended", "retire": "revoked"}
NO_LIFT = ("a stop is lifted only by the Owner at the terminal (python -m agentic_core.interop stop lift <stop id>); "
           "this page makes stops and lifts none")


def _gate(user: Any) -> None:
    """The person first, then the one Centre page's hold (H66): the Collaboration Centre's own gate."""
    from agentic_core.api import collaboration
    collaboration._gate(user)


def _signed_in() -> bool:
    from agentic_core.auth.core import auth_enabled
    return auth_enabled()


def _act_gate(user: Any) -> None:
    """A person's act: the gate, then never a review account's."""
    _gate(user)
    from agentic_core.auth import core
    if _signed_in() and (core.review_account_kind(user) is not None
                         or (isinstance(user, dict) and user.get("role") == core.REVIEWER_ROLE)):
        raise HTTPException(status_code=403, detail=REVIEW_READS)


def admin_account(user: Any) -> Optional[Dict[str, Any]]:
    """The caller's own administrator account, re-read now from the users store (not revoked, not suspended, not a
    child's, not a loop principal), or None. With sign-in off: None (the caller is the one person)."""
    from agentic_core import holds
    from agentic_core.auth import loop_principals
    acct = holds._signed_in_account(user)
    if not isinstance(acct, dict) or acct.get("role") != "admin" or loop_principals.is_loop_principal(acct):
        return None
    return acct


def _who(user: Any) -> str:
    """Who a stop is recorded under: the account's id (never a name); with sign-in off, the Owner, said so."""
    if not _signed_in():
        return "the Owner (sign-in is off)"
    from agentic_core.auth import owner_ids
    return "account " + str(owner_ids.account_id_of(user) or "with no id")[:80]


def _owns(user: Any, vsb_id: Any) -> bool:
    """Whether this caller owns the entity by this id, read from its record now (owner_ids.is_owner takes the entity's
    RECORD, never its id: given an id it answers no for everyone). With sign-in off, the one person owns every entity.
    Review 1 of G88: the entity's stop and a peer listing an entity were refused to the entity's own owner."""
    if not _signed_in():
        return True
    from agentic_core.ops import scope
    return scope.owns(user, vsb_id)


def _peer_reach_refusal(peer_id: str, user: Any) -> Optional[str]:
    """None when the peer is listed and lists no entity another account owns; else the unknown peer's answer."""
    from agentic_core.interop import peers
    try:
        rec = peers.peer(peer_id) if peers.PEER_ID.match(str(peer_id or "")) else None
    except Exception:                                   # noqa: BLE001 - a ledger not read whole moves nothing
        rec = None
    if not isinstance(rec, dict):
        return UNKNOWN_PEER
    for v in rec.get("entities") or []:
        if not _owns(user, v):
            return UNKNOWN_PEER
    return None


# ── the reviewer-safe reads ───────────────────────────────────────────────────────────────────────────────────────

@router.get("/card")
async def centre_card(user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """FU-2854: the Agent Card, read-only, for the review accounts (internal; publishing it is P17.43, not built)."""
    _gate(user)
    from agentic_core.interop.a2a import card
    return {"card": card.build(), "published": False,
            "said": "internal only, read-only: publishing it at /.well-known/agent-card.json is the Owner's go (P17.43)"}


LIFECYCLE_KEYS = ("lead_id", "kind", "function", "state", "basis")


@router.get("/lifecycle")
async def centre_lifecycle(user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """FU-2974: each lead's derived state and its basis; no evidence text, digest or gap reference."""
    _gate(user)
    import asyncio
    from agentic_core import capability_lifecycle as CL
    from agentic_core.ai.native.model_resource import describe_installed
    from agentic_core.api import instrument_cell
    rows = await asyncio.to_thread(lambda: instrument_cell.lifecycle_rows(describe_installed(False)))
    return {"leads": [{k: (str(r.get(k))[:300] if k == "basis" else r.get(k)) for k in LIFECYCLE_KEYS} for r in rows],
            "states": list(CL.STATES),
            "basis": ("each state derived now from the lead record, the kept evaluations, the persons' decisions and "
                      "presence; the reviewers' read: states and bases only, never the evidence (G88, FU-2974)")}


# ── the acts ──────────────────────────────────────────────────────────────────────────────────────────────────────

class StopAsk(BaseModel):
    model_config = STRICT
    scope: str = Field(..., max_length=80)
    typed: str = Field(..., max_length=80)
    why: str = Field("", max_length=200)


@router.post("/stop")
async def centre_stop(req: StopAsk, user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """FU-2971: a person's scoped stop, the scope typed back; no lift."""
    _act_gate(user)
    from agentic_core.interop import stop
    try:
        sc = stop.parse(req.scope)
    except stop.Refused as r:
        raise HTTPException(status_code=422, detail=str(r)) from None
    if sc["kind"] == "entity":
        if not _owns(user, sc["value"]):
            raise HTTPException(status_code=404, detail=UNKNOWN_ENTITY)
    else:
        if _signed_in() and admin_account(user) is None:
            raise HTTPException(status_code=403, detail=ADMIN_ONLY)
        if sc["kind"] == "peer":
            why = _peer_reach_refusal(sc["value"], user)
            if why:
                raise HTTPException(status_code=404, detail=why)
    if req.typed.strip() != req.scope:
        raise HTTPException(status_code=409, detail=TYPED.format(want=req.scope))
    got = stop.stop(req.scope, by=_who(user), why=(req.why or "a person's stop on the Collaboration Centre"))
    rec = got["stop"]
    return {"stop": {"id": rec["id"], "scope": rec["scope"], "made_at": rec["made_at"], "made_by": rec["made_by"]},
            "revoked": len(got.get("revoked") or []), "cancelled": len(got.get("cancelled") or []), "said": NO_LIFT}


class MoveAsk(BaseModel):
    model_config = STRICT
    move: str = Field(..., max_length=20)
    typed: str = Field(..., max_length=80)
    why: str = Field("", max_length=200)


@router.post("/peers/{peer_id}/move")
async def centre_peer_move(peer_id: str, req: MoveAsk,
                           user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """FU-2841: an administrator's move of a peer, "<move> <peer id>" typed back."""
    _act_gate(user)
    if not _signed_in():
        raise HTTPException(status_code=403, detail=TERMINAL)
    acct = admin_account(user)
    if acct is None:
        raise HTTPException(status_code=403, detail="refused: with sign-in on, a peer's trust is decided by an "
                                                    "administrator's own account")
    if req.move not in PEER_MOVES:
        raise HTTPException(status_code=422, detail="refused: a person's move is one of " + ", ".join(PEER_MOVES))
    why = _peer_reach_refusal(peer_id, user)
    if why:
        raise HTTPException(status_code=404, detail=why)
    want = f"{req.move} {peer_id}"
    if req.typed.strip() != want:
        raise HTTPException(status_code=409, detail=TYPED.format(want=want))
    from agentic_core.auth import owner_ids
    from agentic_core.interop import peers
    by = {"decided_by_kind": "person", "decided_by": str(acct.get("username") or ""),
          "account_id": owner_ids.account_id_of(acct)}
    try:
        rec = peers.transition(peer_id, PEER_MOVES[req.move], by=by,
                               why=(req.why or f"an administrator's {req.move} on the Collaboration Centre"))
    except peers.Refused as r:
        raise HTTPException(status_code=409, detail=str(r)) from None
    return {"peer": {"id": rec.get("id"), "state": peers.state_of(rec)},
            "said": "moved by an administrator's own account; the record keeps the role, never a name; nothing was "
                    "deleted"}
