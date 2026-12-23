"""W2912 (MCP-C01, P14.11; merged round G34) - AGREEMENTS BETWEEN ENTITIES: one entity's S0 reads opened to another,
built and tested, NONE MADE (OD-M5, decision C12: "mechanism built; no agreement made until two real owners agree").

THE ONE LEDGER (integration I6). An agreement is a record of kind grants.KIND_AGREEMENT ("mcp_agreement") in the one
grant and delegation ledger, data_path("mcp", "grants.json"), written under its store_lock with the atomic whole-file
writer. No agreements store of its own exists (the merged plan's data/mcp/agreements.json is not made: the guard looks
for it). A record is never deleted: revoking it, or an erasure of a side's person, stamps it.

AN AGREEMENT: {id ("agr-" + 16 hex), kind, provider (the entity whose reads are opened), consumer (the entity whose
grant may read them), tools (S0 reads only, TOOLS), depth 1, transitive false, side_effect_ceiling "S0",
signin_mode, data_root (a digest, never the path), made_at, expires_at (at most MAX_DAYS), decisions {provider,
consumer} (each a person's own decision: decided_by_kind "person", the account's id with sign-in on, the time, made
at the terminal), revoked_at, revoked_by_side}.

WHO AGREES: a PERSON WITH AUTHORITY ON EACH SIDE, and nothing else. Each side's decision is that side's owner's own:
with sign-in on, the account owning that side's entity NOW (owner_ids.is_owner; never may(), so an administrator never
decides for another account's entity), re-read by its id, never a child's or a loop principal's; with sign-in off,
the one person at the terminal. Every decision is made at the platform machine's terminal, never inside an agent
session (grants.terminal_refusal). A model, a peer, an MCP client, a loop, the biobus or any machine never decides
(capability_lifecycle.decided_by_a_person and the names refused below). No code path in the product calls propose(),
decide() or revoke(): only the terminal commands (python -m agentic_core.mcp agree | decide | agreement-revoke).

THE RULES (P14.11): an agreement is in force only with BOTH sides decided; its depth is one (a consumer reads the
provider's own S0 reads, never what the provider was itself opened by another agreement: NOT TRANSITIVE); a cycle
(A opened to B and B, directly or through others, opened back to A) is refused when proposed and when decided, and an
agreement that closes a cycle in the ledger is refused at every call; an expired or revoked agreement is refused at
the NEXT call (every call reads the ledger again); either side's owner revokes it, at once. At every call each
decision's person is re-checked as that side's owner now.

THE READ (agentic_core/mcp/server.py): a consumer entity's grant reads workstation://agreed/<provider>/overview or
.../cascades only when allows(consumer, provider, projection); anything else is the same unknown answer, byte for byte.

G42 (AP-11 W3310, AP-32 W3331; P17.11, P17.31) - THE SAME AGREEMENT CARRIES THE ENTITIES' A2A OPERATIONS IN ONE
INSTANCE: an entity's A2A task to another (agentic_core/interop/a2a/entities.py, in-process, through the one admission
order) is admitted only when allows() names exactly that operation for that consumer and provider; and an agreement
may also name MESSAGE_TOOLS ("a2a.message"): the two entities' own inter-entity channel (agentic_core/org/comms.py's
A2A carrier), where each side's members post MATERIAL (never an instruction; a channel gives no authority) and read
only that channel. message_allows() asks for it in either direction (a pair has one live agreement at most: the cycle
rule refuses the second direction). A message never reaches either entity's own stores, so the agreement's reads stay
S0; an agreement naming a message records message_ceiling "the pair's own channel, material only". A lineage (a
parent and its mitosis child) gives no agreement and so opens nothing.

Nothing here listens, connects, launches, reaches a model or issues a token."""
from __future__ import annotations

import datetime
import re
import secrets
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

AGR_ID = re.compile(r"^agr-[0-9a-f]{16}\Z")
ENTITY = re.compile(r"^vsb-[0-9a-f]{10}\Z")
#  S0 reads only: the entity's metadata projections (side-effect class S0, data class entity_metadata)
TOOLS = ("entity.overview", "entity.cascades")
#  G42 (AP-32 W3331, P17.31): the one message operation an agreement may also name (the pair's own channel only)
MESSAGE_TOOLS = ("a2a.message",)
ALL_TOOLS = TOOLS + MESSAGE_TOOLS
MESSAGE_CEILING = "the pair's own channel, material only (never an instruction, never either entity's own stores)"
SIDES = ("provider", "consumer")
DEPTH = 1
MAX_DAYS = 30
STATES = ("awaiting", "in_force", "expired", "revoked", "void")
NOT_A_PERSON = ("refused: only a person with authority on each side agrees (a model, a peer, an MCP client, a loop or "
                "a machine never does)")
NOT_THE_OWNER = "refused: each side's decision is that side's owner's own (never an administrator for another's entity)"


class Refused(ValueError):
    """A fixed sentence naming why; never a name or a path."""


def _grants():
    from agentic_core.mcp import grants
    return grants


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)


def _stamp(t: datetime.datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def rows() -> List[Dict[str, Any]]:
    """Every agreement in the ledger, revoked ones included (StoreUnavailable when it cannot be read whole)."""
    G = _grants()
    return [r for r in G.read() if r.get("kind") == G.KIND_AGREEMENT]


# ── who decides ───────────────────────────────────────────────────────────────────────────────────────────────────
def _child_bound(ent: Dict[str, Any]) -> bool:
    from agentic_core.interop import delegation
    return delegation._entity_bound_to_child(ent)


def decider_refusal(by: Any, vsb_id: Any, terminal_check: Optional[Callable[[], Optional[str]]] = None
                    ) -> Optional[str]:
    """Why `by` may not decide for this side's entity now, or None. by: {decided_by_kind: "person", decided_by: a
    label, account_id: the account's id (sign-in on)}."""
    from agentic_core import capability_lifecycle as CL
    from agentic_core.auth import core, loop_principals, owner_ids
    G = _grants()
    if not CL.decided_by_a_person(by):
        return NOT_A_PERSON
    low = str(by.get("decided_by") or "").strip().lower()
    if low.startswith(("peer", "biobus", "loop", "model", "agent", "mcp", "ai:", "system", "grant-", "scheduler",
                       "heartbeat", "organism", "cca", "single-user", "ops.")):
        return NOT_A_PERSON
    why = (terminal_check or G.terminal_refusal)()
    if why:
        return "refused: an agreement's decision is made at the platform machine's terminal (" + str(why) + ")"
    ent = G._entity(vsb_id) if isinstance(vsb_id, str) and ENTITY.match(vsb_id) else None
    if ent is None:
        return "refused: no entity by that id"
    if _child_bound(ent):
        return "refused: an entity bound to a child's account is never in an agreement"
    if G.signin_mode() == "on":
        acct = owner_ids.account_by_id(by.get("account_id"))
        if not isinstance(acct, dict) or loop_principals.is_loop_principal(acct) or core.is_child_account(acct) \
                or core.access_revoked(acct) or core.is_suspended(acct):
            return NOT_A_PERSON
        if not owner_ids.is_owner(acct, ent):
            return NOT_THE_OWNER
    return None


def _decision(by: Dict[str, Any]) -> Dict[str, Any]:
    G = _grants()
    return {"decided_by_kind": "person", "account_id": by.get("account_id") if G.signin_mode() == "on" else None,
            "at": _stamp(_now()), "at_terminal": True}


# ── the graph ─────────────────────────────────────────────────────────────────────────────────────────────────────
def _live(r: Dict[str, Any], now: datetime.datetime) -> bool:
    """Not revoked and not expired (awaiting or in force): it counts for a cycle."""
    return not r.get("revoked_at") and _grants().state_word(r, now) == "current"


def _reaches(edges: List[Tuple[str, str]], start: str, goal: str) -> bool:
    seen: Set[str] = set()
    todo = [start]
    while todo:
        n = todo.pop()
        if n == goal:
            return True
        if n in seen:
            continue
        seen.add(n)
        todo.extend(c for p, c in edges if p == n)
    return False


def cycle_with(provider: str, consumer: str, ledger: List[Dict[str, Any]], skip: Any = None) -> bool:
    """Whether opening provider -> consumer closes a cycle with the live agreements (skip: one agreement's own id)."""
    now = _now()
    edges = [(str(r.get("provider")), str(r.get("consumer"))) for r in ledger
             if r.get("kind") == _grants().KIND_AGREEMENT and r.get("id") != skip and _live(r, now)]
    return provider == consumer or _reaches(edges, consumer, provider)


# ── the acts (the terminal's only) ───────────────────────────────────────────────────────────────────────────────
def propose(provider: Any, consumer: Any, tools: Any, days: Any, *, side: Any, by: Any, depth: Any = DEPTH,
            transitive: Any = False, terminal_check: Optional[Callable[[], Optional[str]]] = None) -> Dict[str, Any]:
    """One side's owner proposes, and so decides for their side; the agreement is in force only when the other side's
    owner decides too (decide()). Refused: ids, tools not S0, days out of 1..MAX_DAYS, depth other than one, transitive
    asked for, a person without authority on this side, a pair already open, a cycle."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    G = _grants()
    if not (isinstance(provider, str) and ENTITY.match(provider) and isinstance(consumer, str)
            and ENTITY.match(consumer)):
        raise Refused("refused: an agreement names two entity ids")
    if provider == consumer:
        raise Refused("refused: an agreement is between two entities")
    if isinstance(depth, bool) or depth != DEPTH:
        raise Refused("refused: an agreement's depth is one: a consumer reads the provider's own reads, nothing further")
    if transitive is not False:
        raise Refused("refused: an agreement is never transitive")
    if not isinstance(tools, (list, tuple)) or not tools or any(t not in ALL_TOOLS for t in tools):
        raise Refused(f"refused: an agreement opens S0 reads only ({', '.join(TOOLS)}) and the pair's own channel "
                      f"({', '.join(MESSAGE_TOOLS)})")
    if isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= MAX_DAYS:
        raise Refused(f"refused: an agreement lasts 1 to {MAX_DAYS} days")
    if side not in SIDES:
        raise Refused("refused: a side is provider or consumer")
    why = decider_refusal(by, provider if side == "provider" else consumer, terminal_check)
    if why:
        raise Refused(why)
    other = consumer if side == "provider" else provider
    if G._entity(other) is None:
        raise Refused("refused: no entity by that id")
    if _child_bound(G._entity(other)):
        raise Refused("refused: an entity bound to a child's account is never in an agreement")
    now = _now()
    rec = {"id": "agr-" + secrets.token_hex(8), "kind": G.KIND_AGREEMENT, "provider": provider, "consumer": consumer,
           "tools": sorted(set(tools)), "depth": DEPTH, "transitive": False, "side_effect_ceiling": "S0",
           "signin_mode": G.signin_mode(), "data_root": G.data_root(), "made_at": _stamp(now),
           "expires_at": _stamp(now + datetime.timedelta(days=days)),
           "decisions": {"provider": None, "consumer": None}, "revoked_at": None, "revoked_by_side": None}
    if any(t in MESSAGE_TOOLS for t in tools):
        rec["message_ceiling"] = MESSAGE_CEILING
    rec["decisions"][side] = _decision(by)
    p = G.ledger_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        ledger = read_json_strict(p, list, expect=list)
        live = [r for r in ledger if isinstance(r, dict) and r.get("kind") == G.KIND_AGREEMENT and _live(r, now)]
        if any(r.get("provider") == provider and r.get("consumer") == consumer for r in live):
            raise Refused("refused: an agreement for that pair stands; revoke it first")
        if cycle_with(provider, consumer, [r for r in ledger if isinstance(r, dict)]):
            raise Refused("refused: that agreement would close a cycle")
        ledger.append(rec)
        atomic_write_json(p, ledger)
    return dict(rec)


def _mutate(agreement_id: Any, change: Callable[[Dict[str, Any], List[Dict[str, Any]]], Any]) -> Any:
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    G = _grants()
    if not isinstance(agreement_id, str) or not AGR_ID.match(agreement_id):
        raise Refused("refused: no agreement by that id")
    p = G.ledger_path()
    with store_lock(p):
        ledger = read_json_strict(p, list, expect=list)
        hit = [r for r in ledger if isinstance(r, dict) and r.get("kind") == G.KIND_AGREEMENT
               and r.get("id") == agreement_id]
        if not hit:
            raise Refused("refused: no agreement by that id")
        out = change(hit[0], [r for r in ledger if isinstance(r, dict)])
        atomic_write_json(p, ledger)
    return out


def decide(agreement_id: Any, side: Any, *, by: Any,
           terminal_check: Optional[Callable[[], Optional[str]]] = None) -> Dict[str, Any]:
    """The other side's owner decides. Refused: a side already decided, an agreement revoked or expired, a person
    without authority on that side, a cycle the ledger now closes."""
    if side not in SIDES:
        raise Refused("refused: a side is provider or consumer")

    def change(r: Dict[str, Any], ledger: List[Dict[str, Any]]) -> Dict[str, Any]:
        G = _grants()
        if r.get("revoked_at"):
            raise Refused("refused: that agreement is revoked")
        if G.state_word(r) != "current":
            raise Refused("refused: that agreement has expired")
        dec = r.get("decisions") if isinstance(r.get("decisions"), dict) else {}
        if dec.get(side):
            raise Refused("refused: that side has decided")
        why = decider_refusal(by, r.get(side), terminal_check)
        if why:
            raise Refused(why)
        if cycle_with(str(r.get("provider")), str(r.get("consumer")), ledger, skip=r.get("id")):
            raise Refused("refused: that agreement would close a cycle")
        dec[side] = _decision(by)
        r["decisions"] = dec
        return dict(r)
    return _mutate(agreement_id, change)


def revoke(agreement_id: Any, *, by: Any, terminal_check: Optional[Callable[[], Optional[str]]] = None
           ) -> Dict[str, Any]:
    """Either side's owner revokes it, at once (the next call is refused). Stamped, never deleted."""
    def change(r: Dict[str, Any], ledger: List[Dict[str, Any]]) -> Dict[str, Any]:
        if r.get("revoked_at"):
            raise Refused("refused: that agreement is already revoked")
        whys = {s: decider_refusal(by, r.get(s), terminal_check) for s in SIDES}
        side = next((s for s in SIDES if whys[s] is None), None)
        if side is None:
            raise Refused(whys["provider"] or NOT_THE_OWNER)
        r["revoked_at"] = _stamp(_now())
        r["revoked_by_side"] = side
        return dict(r)
    return _mutate(agreement_id, change)


# ── at every call ─────────────────────────────────────────────────────────────────────────────────────────────────
def refusal(r: Any, ledger: Optional[List[Dict[str, Any]]] = None, now: Optional[datetime.datetime] = None
            ) -> Optional[str]:
    """Why this agreement does not stand now, or None. Read at every call: its shape (depth one, not transitive, S0
    tools), both sides decided by a person, not revoked, not expired, this process's sign-in mode and data root, each
    decision's person still that side's owner, and no cycle in the live ledger."""
    from agentic_core.auth import owner_ids
    G = _grants()
    now = now or _now()
    if not isinstance(r, dict) or r.get("kind") != G.KIND_AGREEMENT or not AGR_ID.match(str(r.get("id") or "")):
        return "void"
    if r.get("depth") != DEPTH or isinstance(r.get("depth"), bool) or r.get("transitive") is not False:
        return "void"
    tools = r.get("tools")
    if not isinstance(tools, list) or not tools or any(t not in ALL_TOOLS for t in tools):
        return "void"
    if any(t in MESSAGE_TOOLS for t in tools) and r.get("message_ceiling") != MESSAGE_CEILING:
        return "void"
    if r.get("revoked_at"):
        return "revoked"
    if G.state_word(r, now) != "current":
        return "expired"
    if r.get("signin_mode") != G.signin_mode() or r.get("data_root") != G.data_root():
        return "void"
    dec = r.get("decisions") if isinstance(r.get("decisions"), dict) else {}
    for side in SIDES:
        d = dec.get(side)
        if not isinstance(d, dict) or d.get("decided_by_kind") != "person":
            return "awaiting"
    for side in SIDES:
        ent = G._entity(str(r.get(side) or ""))
        if ent is None or _child_bound(ent):
            return "void"
        if G.signin_mode() == "on":
            acct = owner_ids.account_by_id(dec[side].get("account_id"))
            if not isinstance(acct, dict) or not owner_ids.is_owner(acct, ent):
                return "void"
    if ledger is not None and cycle_with(str(r["provider"]), str(r["consumer"]), ledger, skip=r.get("id")):
        return "void"
    return None


def state_of(r: Dict[str, Any]) -> str:
    """One word: in_force, awaiting, expired, revoked or void (never a score)."""
    try:
        ledger = _grants().read()
    except Exception:                                    # noqa: BLE001 - a ledger not read whole opens nothing
        return "void"
    why = refusal(r, ledger)
    return "in_force" if why is None else why


def allows(consumer: Any, provider: Any, projection: Any) -> bool:
    """Whether a grant of the consumer entity may read this projection of the provider entity NOW: one agreement
    naming exactly this provider and this consumer (depth one: never through a third entity), in force, the
    projection among its S0 tools. Read fresh at every call; a ledger not read whole allows nothing."""
    if not (isinstance(consumer, str) and ENTITY.match(consumer) and isinstance(provider, str)
            and ENTITY.match(provider)) or consumer == provider or projection not in TOOLS:
        return False
    try:
        ledger = _grants().read()
    except Exception:                                    # noqa: BLE001
        return False
    now = _now()
    for r in ledger:
        if r.get("kind") == _grants().KIND_AGREEMENT and r.get("provider") == provider \
                and r.get("consumer") == consumer and projection in (r.get("tools") or []) \
                and refusal(r, ledger, now) is None:
            return True
    return False


def standing(consumer: Any, provider: Any, operation: Any) -> Optional[str]:
    """G42 (AP-11 W3310): the id of the ONE agreement in force naming exactly this consumer, this provider and this
    operation now, or None (read fresh; a ledger not read whole names none). Never through a third entity, never by
    lineage."""
    if not (isinstance(consumer, str) and ENTITY.match(consumer) and isinstance(provider, str)
            and ENTITY.match(provider)) or consumer == provider or operation not in ALL_TOOLS:
        return None
    try:
        ledger = _grants().read()
    except Exception:                                    # noqa: BLE001
        return None
    now = _now()
    for r in ledger:
        if r.get("kind") == _grants().KIND_AGREEMENT and r.get("provider") == provider \
                and r.get("consumer") == consumer and operation in (r.get("tools") or []) \
                and refusal(r, ledger, now) is None:
            return str(r.get("id"))
    return None


def message_allows(a: Any, b: Any) -> Optional[str]:
    """G42 (AP-32 W3331): the id of the agreement in force between these two entities, in either direction, naming
    a2a.message, or None: the pair's own channel is open to both sides' members only while it stands."""
    return standing(a, b, MESSAGE_TOOLS[0]) or standing(b, a, MESSAGE_TOOLS[0])


def opened_to(consumer: Any) -> List[Tuple[str, List[str]]]:
    """The providers whose reads stand open to this consumer now, each with its tools (for a surface's lists)."""
    if not isinstance(consumer, str) or not ENTITY.match(consumer):
        return []
    try:
        ledger = _grants().read()
    except Exception:                                    # noqa: BLE001
        return []
    now = _now()
    return [(str(r["provider"]), list(r.get("tools") or [])) for r in ledger
            if r.get("kind") == _grants().KIND_AGREEMENT and r.get("consumer") == consumer
            and refusal(r, ledger, now) is None]


def naming(vsb_id: Any) -> int:
    """How many agreements name this entity on either side, in any state (R10's census: a fresh entity reads zero)."""
    return sum(1 for r in rows() if vsb_id in (r.get("provider"), r.get("consumer")))


def public_view(r: Dict[str, Any]) -> Dict[str, Any]:
    """Ids, tools, dates and words only (no account id)."""
    dec = r.get("decisions") if isinstance(r.get("decisions"), dict) else {}
    return {"id": r.get("id"), "provider": r.get("provider"), "consumer": r.get("consumer"),
            "tools": list(r.get("tools") or []), "made_at": r.get("made_at"), "expires_at": r.get("expires_at"),
            "decided": sorted(s for s in SIDES if isinstance(dec.get(s), dict)), "state": state_of(r),
            "revoked_at": r.get("revoked_at")}
