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

#  W1752 (FU-2045) - ONE BREAKER PER ACCOUNT. The node's self-tuning breaker was shared by every caller, so one account's
#  prohibited intent (a severe violation trips it on the first) halted every account's POST /intercept until an
#  administrator reset it. With sign-in on, each signed-in account (as the server read the sign-in: ueg.account_to_stamp)
#  now intercepts through its own interceptor on the same node, the same ledger and the same policy gate, with a breaker
#  of its own: its refused intents and failures count toward no one else's trip and halt no one else. The platform's
#  own calls - sign-in off, and a call from code that holds no account - are one key, the module's _INTERCEPTOR, as
#  before. A breaker is never reset on a timer: an open one stays open until an administrator resets it, naming the
#  account. Kept in this process's memory, one per account that has intercepted (accounts are bounded by the accounts
#  store); a restart closes every breaker, as it closed the shared one.
#  M17 review 1 - and bounded in this process whatever the store holds: at most ACCOUNT_BREAKERS_MAX are kept. When a
#  new account intercepts with the table full, the breaker used longest ago that is NOT open is let go (its count in
#  the window goes with it: that account starts afresh, as after a restart); an open breaker is never let go, since
#  letting it go would lift a halt no administrator lifted. M17 review 2 - when every one held is open, a new account's
#  intercept is refused (503, BREAKERS_FULL) and judged by no breaker, until an administrator resets some: review 1's
#  one shared overflow breaker let one account's trip halt another account, whose answer then called it its own.
#  And a breaker that trips while a full table let it go during its intercept is held again (_keep_open).
ACCOUNT_BREAKERS_MAX = 5000
BREAKERS_FULL = ("this server holds as many accounts' breakers as it keeps, and every one of them is open, so this "
                 "intercept was not judged and nothing was recorded for it; no other account's breaker was used for "
                 "it. An administrator resets an open breaker (POST /api/v1/gaas/breaker/reset, naming the account) "
                 "to make room; then intercept again")
import threading as _th1752
_PLATFORM_KEY = None
from collections import OrderedDict as _OD1752
_BY_ACCOUNT: Dict[str, Any] = _OD1752()   # oldest use first
_BY_ACCOUNT_LOCK = _th1752.Lock()


def _account_key(user) -> Optional[str]:
    """W1752 - the key of the breaker a caller intercepts through: the signed-in account as the server read it, or
    None (the platform's own) with sign-in off or for a call from code that holds no account."""
    from agentic_core.api.ueg import account_to_stamp
    return account_to_stamp(user if isinstance(user, dict) else None)


def _interceptor_for(key: Optional[str]):
    """W1752 - the interceptor of one breaker key: the platform's for None, else the account's own (made on its first
    intercept, sharing the node's id, the ledger and the policy gate). M17 review 2 - None when the table is full and
    every breaker held is open: the caller is refused, never handed a breaker another account trips."""
    if key is _PLATFORM_KEY:
        return _INTERCEPTOR
    with _BY_ACCOUNT_LOCK:
        got = _BY_ACCOUNT.get(key)
        if got is not None:
            _BY_ACCOUNT.move_to_end(key)            # M17 review 1 - the most recent use last
        elif len(_BY_ACCOUNT) >= ACCOUNT_BREAKERS_MAX:
            #  M17 review 1 - full: let go the breaker used longest ago that is not open; never an open one
            idle = next((k for k, i in _BY_ACCOUNT.items() if not i.circuit_breaker.should_halt()), None)
            if idle is None:
                return None                     # M17 review 2 - every one open: refused, no breaker shared
            del _BY_ACCOUNT[idle]
        if got is None:
            from agentic_core.gaas.v5.circuit_breaker_rl import SelfTuningCircuitBreaker
            got = UnifiedConstitutionalInterceptorV16Omega(
                _INTERCEPTOR.node_id, _UEG, policy_gate=_INTERCEPTOR.policy_gate,
                circuit_breaker=SelfTuningCircuitBreaker(_UEG, domain=_INTERCEPTOR.node_id))
            _BY_ACCOUNT[key] = got
        return got


def _keep_open(key: Optional[str], node) -> None:
    """M17 review 2 - an account's breaker that is open after its intercept is held in the table: when a full table let
    it go while the intercept was in flight, it is put back (replacing a fresh one made meanwhile), so no halt is lost.
    The table can then hold more than ACCOUNT_BREAKERS_MAX by open breakers only, which are never let go."""
    if key is _PLATFORM_KEY or not node.circuit_breaker.should_halt():
        return
    with _BY_ACCOUNT_LOCK:
        held = _BY_ACCOUNT.get(key)
        if held is not node and (held is None or not held.circuit_breaker.should_halt()):
            _BY_ACCOUNT[key] = node


def _open_accounts() -> list:
    """W1752 - the accounts whose breaker is open now, sorted (an administrator's to read; a person is told the count)."""
    with _BY_ACCOUNT_LOCK:
        held = list(_BY_ACCOUNT.items())
    return sorted(k for k, i in held if i.circuit_breaker.should_halt())


BREAKER_BASIS = ("one breaker per signed-in account: an account's refused intents and failures count toward its own "
                 "trip only, and an open breaker halts that account's intercepts only, until an administrator resets "
                 "it, naming the account; the platform's own calls (no account) have the node's breaker, shown as "
                 "circuit_breaker")

#  W1694 (FU-1994 part 1) - WHOSE EVENT IT IS. With sign-in on, GET /ueg/events answers a person with the events of their
#  own entities only (a cycle's revenue and split name the entity it ran on) and an administrator with every event; an
#  event that names no entity of theirs - the engine's own, another person's, or one naming no entity at all - is not
#  theirs. With sign-in off every event is the one person's, as before.
#  W1705 - WHO ASKED. POST /intercept records, in every event the gate writes for a signed-in caller, the account as the
#  server read it (`by`, stamped by_verified) and an entity the payload names when it is the caller's own; a name the
#  request carries is recorded nowhere as who asked. An event the server stamped as asked for by a person (by_verified:
#  the gate's since W1705, Change Control's decisions on a review they asked for, of a change they may see) is theirs
#  too, unless it names another person's entity; one stamped before W1705, or with no stamp, names no one who asked, and
#  is an administrator's. The listing counts the caller's own events (events_total) beside the summary's whole ledger,
#  and says each event's basis.
#  What every signed-in account reads alike, and why:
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


def _stamped_by(data) -> Optional[str]:
    """W1705 - the account the server recorded as asking for an event (`by`, where it is stamped by_verified: the gate's
    events for a signed-in caller since W1705, Change Control's decisions, the breaker's reset), or None: a `by` no
    server stamped is a label, and decides nothing."""
    if isinstance(data, dict) and data.get("by_verified") is True and isinstance(data.get("by"), str) and data["by"]:
        return data["by"]
    return None


def _naming(ids: list, yours: bool = False) -> str:
    """W1705 - 'it names your entity X' or 'it names the entities X, Y', for an event's basis."""
    return f"it names {'your' if yours else 'the'} entit{'y' if len(ids) == 1 else 'ies'} {', '.join(ids)}"


def _caller_judge(user: dict | None):
    """W1694, W1705 - whose a constitutional event is, for this caller: a function of an event that answers its basis
    (why it is the caller's) or None. An event is the caller's when the server stamped them as who asked for it
    (_stamped_by), or when an entity it names is theirs; never when it names another person's entity. Each entity's
    owner is read the way W1075 reads it (entity_for_caller, names_anothers_entity), once per entity. W1705 review 1 -
    a stamped event that records a Change Control change is theirs only when the change is one they may see."""
    from agentic_core.api.ueg import account_to_stamp
    from agentic_core.api.vsb import entity_for_caller, names_anothers_entity
    me = account_to_stamp(user)
    judged: dict = {}

    def whose(vid: str) -> str:
        if vid not in judged:
            judged[vid] = ("another's" if names_anothers_entity(vid, user) else
                           "theirs" if entity_for_caller(vid, user) is not None else "none")
        return judged[vid]

    seen: dict = {}

    def may_see_change(data) -> bool:
        """W1705 review 1 - an event that records a Change Control change (cca_id: a decision, a ratification) is the
        caller's by its stamp only when the change is one they may see (W1077's _caller_may_see_change): POST
        /api/v1/cca/{cca_id}/review reads no owner, so a person can ask for the review of another person's change by
        its id, and the decision, stamped as theirs, carries that change's title."""
        cid = data.get("cca_id")
        if not cid:
            return True
        if cid not in seen:
            try:
                from agentic_core.api.change_control import _caller_may_see_change, _load_change
                seen[cid] = bool(_caller_may_see_change(_load_change(str(cid)), user))
            except Exception:
                seen[cid] = False
        return seen[cid]

    def basis(n) -> Optional[str]:
        data = n.get("data") if isinstance(n, dict) else None
        named = {v: whose(v) for v in sorted(_named_entities(data))}
        if "another's" in named.values():
            return None
        mine = [v for v, w in named.items() if w == "theirs"]
        if me is not None and _stamped_by(data) == me and may_see_change(data):
            return "you asked for it, as the server stamped your account" + (f"; {_naming(mine, True)}" if mine else "")
        if mine:
            return _naming(mine, True)
        return None
    return basis


def _recorded_as(n) -> str:
    """W1705 - an event's basis for an administrator, who reads every event: who the server recorded as asking for it,
    and the entities it names."""
    data = n.get("data") if isinstance(n, dict) else None
    by, ents = _stamped_by(data), sorted(_named_entities(data))
    named = _naming(ents) if ents else ""
    if by:
        return f"{by} asked for it, as the server stamped their account" + (f"; {named}" if named else "")
    return named or "it records no account as asking for it and names no entity: an administrator's to read"


#  W1752 (FU-2021) - A PERSON'S WALK IS CAPPED. A person's listing judged every event of the ledger (each entity it names
#  read once, as W1075 reads an owner), newest first until the limit counted their own, so a person with few events of
#  their own walked the whole ledger. It now walks the newest PERSON_WALK events at most and says where it stopped: the
#  ledger is one JSON document its writer rewrites whole (agentic_core/gaas/v5/ueg.py), so it is still read whole; what
#  is bounded is the judging. An administrator's read is the ledger's tail, as before.
PERSON_WALK = 2000


def walked_basis(total: int, walked: int) -> str:
    """W1752 - what a person's capped walk read, for the answer."""
    if walked >= total:
        return f"every one of the ledger's {total} events was read for you"
    return (f"the newest {walked} of the ledger's {total} events were read for you; the {total - walked} older ones "
            f"were not read, so an event of yours among them is not listed or counted")


def _callers_events(nodes: list, user: dict | None, limit: int, walked: Optional[dict] = None) -> list:
    """W1694 - the caller's own events, oldest first as recent() gives them, at most `limit` (all when it is not
    positive). W1705 - by _caller_judge: an event of an entity of theirs, or one the server stamped as asked for by
    them, and never one naming another person's entity. W1752 - among the newest PERSON_WALK events only; `walked`,
    when given, is filled with how many there are and how many were read."""
    judge = _caller_judge(user)
    out = []
    seen = 0
    for n in reversed(nodes):
        if limit > 0 and len(out) >= limit:
            break
        if seen >= PERSON_WALK:
            break
        seen += 1
        if judge(n):
            out.append(n)
    if isinstance(walked, dict):
        walked.update(total=len(nodes), walked=seen, stopped=seen < len(nodes) and seen >= PERSON_WALK)
    return list(reversed(out))


_STAMP_IDS = 20      # W1705 - the distinct entity ids of a payload judged for the stamp, at most


def _caller_stamp(payload, user) -> Optional[Dict[str, Any]]:
    """W1705 - what the gate's events record of who asked: the signed-in account as the server read it (`by`, stamped
    by_verified) and the entities of the caller's own the payload names, under vsb_id (one) or entities (more), or
    None with sign-in off or for a call from code holding no account (the resource fabric's requisition). An entity
    is the caller's when W1075's entity_for_caller reads it for them (an administrator reaches every one); another
    person's, or an id naming none, is recorded nowhere, and the answer is the same for both. At most twenty distinct
    ids the payload names are judged, the first twenty in sorted order."""
    from agentic_core.api.ueg import account_to_stamp
    from agentic_core.api.vsb import entity_for_caller
    who = account_to_stamp(user)
    if who is None:
        return None
    mine = sorted(v for v in sorted(_named_entities(payload))[:_STAMP_IDS] if entity_for_caller(v, user) is not None)
    stamp: Dict[str, Any] = {"by": who, "by_verified": True}
    if len(mine) == 1:
        stamp["vsb_id"] = mine[0]
    elif mine:
        stamp["entities"] = [{"vsb_id": v} for v in mine]
    return stamp


class InterceptRequest(BaseModel):
    action_type: str
    payload: Dict[str, Any] = {}
    requires_human: bool = False
    human_approved: bool = False
    # Optional text to run through the post-execution output gate. If omitted, a
    # synthesised acknowledgement is validated instead.
    proposed_output: Optional[str] = None


@router.get("/status")
async def gaas_status(user: dict | None = Depends(get_current_user)):
    """Live engine status: version, circuit-breaker state, and UEG summary. W1694 - platform-wide (PLATFORM_WIDE).
    W1752 (FU-2045) - with sign-in on it also says how many accounts' breakers are open (never whose, to a person; an
    administrator is told whose) and the caller's own breaker; circuit_breaker stays the platform's own (no account)."""
    if user is not None and not isinstance(user, dict):
        user = None
    out = _status_core()
    if auth_enabled():
        opened = _open_accounts()
        with _BY_ACCOUNT_LOCK:
            n_held = len(_BY_ACCOUNT)
        out["account_breakers"] = {"open": len(opened), "held": n_held, "basis": BREAKER_BASIS,
                                   **({"open_accounts": opened} if user_can_access(user, None) else {})}
        _mine = _account_key(user)
        if _mine is not None:
            with _BY_ACCOUNT_LOCK:
                _own = _BY_ACCOUNT.get(_mine)
            out["circuit_breaker_yours"] = (_own.circuit_breaker.state() if _own is not None else
                                            {"tripped": False, "reason": None,
                                             "basis": "you have not intercepted since the server started"})
    return out


def _status_core() -> Dict[str, Any]:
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
async def gaas_intercept(req: InterceptRequest, user: dict | None = Depends(get_current_user)):
    """
    Route an action through the constitutional gate. The pre-gate screens the
    intent, the action 'executes' (producing the proposed output), and the
    post-gate screens that output — all recorded to the UEG.

    W1705 - WHO ASKED. With sign-in on, every event the gate writes for this request names the signed-in account as the
    server read it (`by`, stamped by_verified) and an entity the payload names when it is the caller's own (_caller_stamp);
    a name the request carries anywhere - a by, an actor, another person's entity - is recorded nowhere as who asked, and
    the caller reads their own events on GET /ueg/events. The answer says what was recorded (recorded_by,
    recorded_by_verified, recorded_for_entities). With sign-in off, or a call from code that holds no account (the
    resource fabric's requisition passes none: a non-dict is read as no account), the events and the answer are as before.
    """
    stamp = _caller_stamp(req.payload, user if isinstance(user, dict) else None)
    _key1752 = _account_key(user)          # W1752 (FU-2045) - this caller's own breaker
    _node1752 = _interceptor_for(_key1752)
    if _node1752 is None:                  # M17 review 2 - every breaker held is open: refused, none shared
        from fastapi import HTTPException
        raise HTTPException(status_code=503, detail=BREAKERS_FULL)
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

    result = await _node1752.intercept(context, _action, **({"stamp": stamp} if stamp else {}))
    _keep_open(_key1752, _node1752)        # M17 review 2 - a trip in flight is never lost to the table's cap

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
        if _key1752 is not None:           # W1752 - whose breaker it is, said to the account it halts
            out["halted_basis"] += ("; the breaker is your account's own, so it halts no other account, and an "
                                    "administrator resets it")
    if stamp and "clinical_care" in ((getattr(result, "guardrails", None) or {}).get("escalated_by") or ()):
        out["recorded_by"], out["recorded_by_verified"], out["recorded_for_entities"] = None, False, []     # G190 review 2
        out["recorded_basis"] = "the gate's record says that a request was stopped; it does not name you or say why"
    elif stamp:
        out["recorded_by"], out["recorded_by_verified"] = stamp["by"], True
        out["recorded_for_entities"] = ([stamp["vsb_id"]] if "vsb_id" in stamp else
                                        [e["vsb_id"] for e in stamp.get("entities") or []])
        out["recorded_basis"] = (
            "the gate's record of this request names you, as the server read your sign-in, and the entities of yours "
            "the payload names; a name the request carries is recorded nowhere as who asked")
    return out


@router.get("/ueg/events")
#  W1703 (FU-2021) - a plain function, so the server runs it off the event loop: the ledger is read whole here
def gaas_ueg_events(limit: int = 50, user: dict | None = Depends(get_current_user)):
    """Recent constitutional events from the Unified Event Graph (audit trail). W460 — each event carries
    `flag` (flagged | review | recorded) computed from what the event IS; the stored nodes are untouched.
    W1694 - with sign-in on, a person is answered with the events of their own entities only, and an administrator with
    every event; with sign-in off, every event, as before. The summary is the whole ledger's (PLATFORM_WIDE).
    W1705 - a person's own events are also those the server stamped as asked for by them (_caller_judge); with sign-in
    on the answer counts the set it lists from (events_total: a person's own events, or every event for an
    administrator; null when the ledger cannot be read whole), so "latest N of M" counts both over the same set, and
    each event carries its basis (event_basis: why it is the caller's, or for an administrator who asked for it)."""
    from agentic_core.gaas.v5.ueg import classify_event
    #  W1694 - a caller who may read a record naming no one (sign-in off, or an administrator) reads every event
    everyone = user_can_access(user, None)
    signed = auth_enabled()
    own = None                     # W1705 - a person's own events, every one: the set events_total counts
    if everyone and signed:
        #  review 2 of G08 (FU-2644) - an administrator's "every event" holds a customer business's event only under a
        #  current grant (owner_ids.listed); the count is of the events listed
        from agentic_core.auth import owner_ids as _oi2644
        _kept2644 = [(n, _recorded_as(n)) for n in _oi2644.listed_rows(user, _UEG._read().get("nodes") or [])]
        based = _kept2644[-limit:] if limit > 0 else _kept2644
    elif everyone:
        based = [(n, _recorded_as(n) if signed else None) for n in _UEG.recent(limit)]
    else:
        judge = _caller_judge(user)
        _all1752 = _UEG._read().get("nodes") or []
        _walk1752 = _all1752[-PERSON_WALK:]          # W1752 (FU-2021) - the newest PERSON_WALK events, judged
        own = [(n, b) for n in _walk1752 for b in (judge(n),) if b]
        based = own[-limit:] if limit > 0 else own
    recent = [{**n, "flag": classify_event(n.get("data") or {}), **({"event_basis": b} if b else {})}
              for n, b in based]
    summary = _UEG.summary()
    out = {"events": recent, "summary": summary}
    if signed:
        out["events_total"] = (None if summary.get("unreadable") else
                               len(own) if own is not None else
                               len(_kept2644) if everyone else summary.get("total_events"))   # review 2 of G08
        out["events_basis"] = ("every event: an administrator reads the whole ledger, and the count is of every event"
                               if everyone else
                               "the events that name an entity of yours, and those the server stamped as asked for by "
                               "you; the count is of all of these, and the summary counts the whole ledger")
        if own is not None and len(_all1752) > len(_walk1752):    # W1752 - where a person's walk stopped, when it did
            out["read_basis"] = walked_basis(len(_all1752), len(_walk1752))
            out["read"] = {"events_read": len(_walk1752), "ledger_events": len(_all1752), "cap": PERSON_WALK}
    return out


@router.get("/ueg/verify")
async def gaas_ueg_verify():
    """Recompute the SHA3-512 hash-chain and confirm the audit log is untampered. W1694 - platform-wide (PLATFORM_WIDE)."""
    return _UEG.verify_chain()


@router.post("/breaker/reset")
async def gaas_breaker_reset(account: Optional[str] = None, user: dict = Depends(require_admin)):
    """Manually reset the node's self-tuning circuit breaker (e.g. after remediation).

    W1752 (FU-2045) - `account` names the signed-in account whose own breaker is reset; without it, the platform's (the
    node's, for calls that hold no account), as before. Naming an account that holds no breaker resets nothing.

    W505 (FU-007) — an ADMIN act, and a recorded one. This clears a tripped constitutional breaker and had no
    dependency at all, so with auth on any unauthenticated caller could clear it; and it cleared the history
    silently, so the reason for the trip was gone with no trace of who cleared it. The dependency is inert in
    single-user mode (require_admin returns a synthetic admin when auth is off).
    """
    _acct = str(account).strip() if isinstance(account, str) and account.strip() else None
    if _acct is not None:
        with _BY_ACCOUNT_LOCK:
            _node = _BY_ACCOUNT.get(_acct)
        if _node is None:
            return {"status": "not_reset", "account": _acct, "circuit_breaker": None,
                    "note": ("no breaker is held for that account in this server (it has not intercepted since the "
                             "server started), so nothing was reset")}
    else:
        _node = _INTERCEPTOR
    was = _node.circuit_breaker.state()
    _node.circuit_breaker.reset()
    _by = (user or {}).get("username") or "unknown"
    _recorded, _why = True, None
    try:
        _UEG.log({"type": "gaas.breaker_reset", "domain": was.get("domain"), "by": _by,
                  "by_verified": bool(auth_enabled()), "state_before_reset": was,
                  **({"account": _acct} if _acct is not None else {})})
    except Exception as exc:
        _recorded, _why = False, f"{type(exc).__name__}: {exc}"
    return {"status": "reset", "circuit_breaker": _node.circuit_breaker.state(),
            **({"account": _acct} if _acct is not None else {}),
            "state_before_reset": was, "reset_by": _by,
            "reset_by_verified": bool(auth_enabled()),
            "recorded_in_ledger": _recorded,
            **({} if _recorded else {"not_recorded_because": _why})}
