"""
Constitutional GaaS API — v16-Omega governance engine HTTP surface.

Exposes the :mod:`agentic_core.gaas.v5` constitutional interception stack so any
client can route an action through the gate, inspect the self-tuning circuit
breaker, and audit the tamper-evident Unified Event Graph (UEG).

  GET  /api/v1/gaas/status         — engine status (breaker + UEG summary)
  POST /api/v1/gaas/intercept      — route an action through the constitutional gate
  GET  /api/v1/gaas/ueg/events     — recent UEG events (audit trail)
  GET  /api/v1/gaas/ueg/verify     — verify the UEG hash-chain integrity
  POST /api/v1/gaas/breaker/reset  — reset the node circuit breaker
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from agentic_core.auth.core import auth_enabled, get_current_user, require_admin, user_can_access

from agentic_core.gaas.v5 import UnifiedConstitutionalInterceptorV16Omega, UEGLogger

router = APIRouter(prefix="/api/v1/gaas", tags=["constitutional-gaas"])

# A single sovereign-node interceptor backs the HTTP surface. The UEG persists to
# meta/ so the audit trail survives restarts.
_UEG = UEGLogger()
_INTERCEPTOR = UnifiedConstitutionalInterceptorV16Omega("sovereign-node", _UEG)

#  W1694 (FU-1994 part 1) - WHOSE EVENT IT IS. With sign-in on, GET /ueg/events answers a person with the events of their
#  own entities only (a cycle's revenue and split name the entity it ran on) and an administrator with every event; an
#  event that names no entity of theirs - the engine's own, another person's, or one naming no entity at all - is not
#  theirs. With sign-in off every event is the one person's, as before. What every signed-in account reads alike, and why:
PLATFORM_WIDE = {
    "GET /api/v1/gaas/status": (
        "the engine's own state: its node, its circuit breaker and the ledger's summary (how many events of each type, "
        "and the chain's root hash); it lists no event and names no person or entity"),
    "GET /api/v1/gaas/ueg/verify": (
        "the chain's integrity: whether every hash recomputes, how many events there are, the root hash and the tail "
        "anchor's state; it carries no event's data"),
    "GET /api/v1/gaas/ueg/events: summary": (
        "the whole ledger's summary, as the status gives it: counts per event type and the root hash, naming no "
        "person, entity or words"),
}


def _named_entities(data, depth: int = 0) -> set:
    """W1694 - the entity ids an event's data names: every text under a key vsb_id, or one ending _vsb_id, at any depth
    to four - the key W1075 and W1077 read a record's entity by."""
    out: set = set()
    if depth > 4:
        return out
    items = data.items() if isinstance(data, dict) else enumerate(data) if isinstance(data, list) else ()
    for k, v in items:
        if isinstance(v, str) and v and isinstance(k, str) and (k == "vsb_id" or k.endswith("_vsb_id")):
            out.add(v)
        elif isinstance(v, (dict, list)):
            out |= _named_entities(v, depth + 1)
    return out


def _callers_events(nodes: list, user: dict | None, limit: int) -> list:
    """W1694 - the events of the caller's own entities, oldest first as recent() gives them, at most `limit` (all when
    it is not positive). An event is the caller's when an entity it names is theirs and none is another person's, each
    entity's owner read the way W1075 reads it (entity_for_caller, names_anothers_entity, one read per entity)."""
    from agentic_core.api.vsb import entity_for_caller, names_anothers_entity
    judged: dict = {}

    def whose(vid: str) -> str:
        if vid not in judged:
            judged[vid] = ("another's" if names_anothers_entity(vid, user) else
                           "theirs" if entity_for_caller(vid, user) is not None else "none")
        return judged[vid]
    out = []
    for n in reversed(nodes):
        if limit > 0 and len(out) >= limit:
            break
        named = {whose(v) for v in _named_entities(n.get("data") if isinstance(n, dict) else None)}
        if "theirs" in named and "another's" not in named:
            out.append(n)
    return list(reversed(out))


class InterceptRequest(BaseModel):
    action_type: str
    payload: Dict[str, Any] = {}
    requires_human: bool = False
    human_approved: bool = False
    # Optional text to run through the post-execution output gate. If omitted, a
    # synthesised acknowledgement is validated instead.
    proposed_output: Optional[str] = None


@router.get("/status")
async def gaas_status():
    """Live engine status: version, circuit-breaker state, and UEG summary. W1694 - platform-wide (PLATFORM_WIDE)."""
    return {
        "engine": "agentic_core.gaas.v5",
        "interceptor": "UnifiedConstitutionalInterceptorV16Omega",
        "node": _INTERCEPTOR.node_id,
        "circuit_breaker": _INTERCEPTOR.circuit_breaker.state(),
        # §10 (W494, FU-141) — this breaker belongs to the module-level "sovereign-node" interceptor,
        # which ONLY POST /api/v1/gaas/intercept drives. Every other governed path builds its own
        # interceptor per call (board.py:363 "board-node", economy.py:711 "economy-node",
        # forge.py "forge-node", and so on), each with its own breaker, and nothing aggregates them.
        # So a green NOMINAL here with error_rate 0.0 was read as "the live constitutional engine is
        # healthy" when it only ever said "one route's breaker has not tripped" — and that route is
        # rarely called, so the figure could not move.
        "circuit_breaker_node": _INTERCEPTOR.node_id,
        # W494 (refutation) - the first version said this route "and nothing else", which is itself a
        # claim the code does not support: the resource fabric's gaas_v5 requisition drives the same
        # module-level interceptor through /api/v1/resources/compose and /compositions/{cid}/run. A
        # scope that under-reports sends a reader looking in one place.
        "circuit_breaker_covers": ["POST /api/v1/gaas/intercept",
                                   "the resource fabric's gaas_v5 requisition "
                                   "(/api/v1/resources/compose, /compositions/{cid}/run)"],
        "circuit_breaker_scope": (
            f"the '{_INTERCEPTOR.node_id}' interceptor only, which is driven by POST "
            "/api/v1/gaas/intercept and by the resource fabric's gaas_v5 requisition. Every other "
            "governed path constructs its own "
            "interceptor per call with its own breaker (board-node, economy-node, forge-node and "
            "others); none of those is reflected here and no surface aggregates them. This is not a "
            "platform-wide constitutional health figure."),
        "ueg": _UEG.summary(),
        "articles_enforced": ["11.1 (UCI)", "7.3 (human escalation)", "5.2 (self-tuning breaker)"],
    }


@router.post("/intercept")
async def gaas_intercept(req: InterceptRequest):
    """
    Route an action through the constitutional gate. The pre-gate screens the
    intent, the action 'executes' (producing the proposed output), and the
    post-gate screens that output — all recorded to the UEG.
    """
    context: Dict[str, Any] = {
        "intent": req.action_type,
        "requires_human": req.requires_human,
        "human_approved": req.human_approved,
        **req.payload,
    }

    async def _action() -> str:
        #  ledger v17 R1.4 - this returned a sentence saying the action had been executed. No action exists
        #  here to execute: the gate judges an intent and, when the caller supplies one, screens the proposed
        #  output. With none supplied there is nothing to screen, and nothing is invented in its place.
        #  NOT an empty text: the Horizon screen withholds a text it cannot read, which blocked every intent
        #  that proposed no output. The gate is handed a true sentence; the answer's `output` is still None.
        if req.proposed_output is not None:
            return req.proposed_output
        return f"Intent '{req.action_type}' was gated. This route runs no action, and no output was proposed."

    result = await _INTERCEPTOR.intercept(context, _action)

    # Fire a cognitive nervous signal so the organism registers the governance event.
    try:
        from agentic_core.organism.biobus import biobus
        biobus.fire_signal("cognitive", "gaas.intercept",
                           f"{req.action_type}:{result.status}", 0.6)
    except Exception:
        pass

    out = result.to_dict()
    #  R1.4 - ADDED beside the interceptor's own fields (status keeps its four values for its readers)
    out["executed"] = False
    out["executed_basis"] = ("this route gates an intent and screens a proposed output when the caller supplies "
                             "one; it runs no action, so nothing was executed whatever the status says")
    if req.proposed_output is None:
        out["output"] = None
        out["output_basis"] = "no proposed_output was supplied, so there was no output to screen or to return"
    if out.get("status") == "halted":
        out["evaluated"] = False
        out["halted_basis"] = (
            f"NOT EVALUATED - the breaker on node '{out.get('node')}' was already open when this action "
            f"arrived, so this action was not judged. The reason shown is the reason of the EARLIER trip "
            f"({out.get('reason') or 'not recorded'}); it is not a finding about '{req.action_type}'")
    return out


@router.get("/ueg/events")
#  W1703 (FU-2021) - a plain function, so the server runs it off the event loop: the ledger is read whole here
def gaas_ueg_events(limit: int = 50, user: dict | None = Depends(get_current_user)):
    """Recent constitutional events from the Unified Event Graph (audit trail). W460 — each event carries
    `flag` (flagged | review | recorded) computed from what the event IS; the stored nodes are untouched.
    W1694 - with sign-in on, a person is answered with the events of their own entities only, and an administrator with
    every event; with sign-in off, every event, as before. The summary is the whole ledger's (PLATFORM_WIDE)."""
    from agentic_core.gaas.v5.ueg import classify_event
    #  W1694 - a caller who may read a record naming no one (sign-in off, or an administrator) reads every event
    everyone = user_can_access(user, None)
    nodes = _UEG.recent(limit) if everyone else _callers_events(_UEG._read().get("nodes") or [], user, limit)
    recent = [{**n, "flag": classify_event(n.get("data") or {})} for n in nodes]
    out = {"events": recent, "summary": _UEG.summary()}
    if auth_enabled():
        out["events_basis"] = ("every event: an administrator reads the whole ledger" if everyone else
                               "the events that name an entity of yours; the summary counts the whole ledger")
    return out


@router.get("/ueg/verify")
async def gaas_ueg_verify():
    """Recompute the SHA3-512 hash-chain and confirm the audit log is untampered. W1694 - platform-wide (PLATFORM_WIDE)."""
    return _UEG.verify_chain()


@router.post("/breaker/reset")
async def gaas_breaker_reset(user: dict = Depends(require_admin)):
    """Manually reset the node's self-tuning circuit breaker (e.g. after remediation).

    W505 (FU-007) — an ADMIN act, and a recorded one. This clears a tripped constitutional breaker and had no
    dependency at all, so with auth on any unauthenticated caller could clear it; and it cleared the history
    silently, so the reason for the trip was gone with no trace of who cleared it. The dependency is inert in
    single-user mode (require_admin returns a synthetic admin when auth is off).
    """
    was = _INTERCEPTOR.circuit_breaker.state()
    _INTERCEPTOR.circuit_breaker.reset()
    _by = (user or {}).get("username") or "unknown"
    _recorded, _why = True, None
    try:
        _UEG.log({"type": "gaas.breaker_reset", "domain": was.get("domain"), "by": _by,
                  "by_verified": bool(auth_enabled()), "state_before_reset": was})
    except Exception as exc:
        _recorded, _why = False, f"{type(exc).__name__}: {exc}"
    return {"status": "reset", "circuit_breaker": _INTERCEPTOR.circuit_breaker.state(),
            "state_before_reset": was, "reset_by": _by,
            "reset_by_verified": bool(auth_enabled()),
            "recorded_in_ledger": _recorded,
            **({} if _recorded else {"not_recorded_because": _why})}
