"""W3304 (AP-05, P17.5; merged round G19) - THE SCOPED STOP: one peer, one protocol, one entity, or all.

stop(scope, by) marks the scope stopped (a record of kind "protocol_stop" in the one grant and delegation ledger,
integration I6: never deleted), revokes at once every live delegation the scope reaches (bumping the revocation epoch),
and cancels every queued or running N04 protocol job in it (a2a.task, a2a.push, agui.run, acp.turn, commerce.op,
ap2.flow: jobs.PROTOCOL_KINDS), whichever protocol it speaks: a stop scoped to one peer halts that peer's A2A, AG-UI and
ACP work alike and nobody else's. While it stands, admit() refuses every new admission in its scope (refusal(), read at
every call), the MCP perimeter refuses an MCP call in it, and the scholarly gate refuses while "all" is stopped.

Anyone the platform lets act may stop (a stop only narrows); the Owner's terminal (python -m agentic_core.interop stop)
and the Collaboration Centre (AP-34) call it. LIFTING is the Owner's alone: lift() refuses inside an agent session and
unless stdin, stdout and stderr are one terminal (G03's grants.terminal_refusal), and the terminal command asks for a
typed phrase. A lift never restores what the stop revoked: a revoked delegation stays revoked, and a person approves
again.

Nothing here listens, connects, launches or reaches a model."""
from __future__ import annotations

import datetime
import re
import secrets
from typing import Any, Callable, Dict, List, Optional, Tuple

KIND = "protocol_stop"
SCOPES = ("peer", "protocol", "entity", "all")
STOP_ID = re.compile(r"^stop-[0-9a-f]{16}\Z")
STOPPED = "refused: stopped by the Owner's scoped stop ({scope}); only the Owner lifts it"


class Refused(ValueError):
    """A fixed sentence; nothing was changed."""


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _grants():
    from agentic_core.mcp import grants
    return grants


def parse(scope: Any) -> Dict[str, Optional[str]]:
    """{"kind", "value"} from "all", "peer:<id>", "protocol:<NAME>" or "entity:<vsb id>"; anything else Refused."""
    from agentic_core.interop import delegation
    if scope == "all":
        return {"kind": "all", "value": None}
    if isinstance(scope, str) and ":" in scope:
        kind, value = scope.split(":", 1)
        if kind == "peer" and delegation.PEER.match(value):
            return {"kind": kind, "value": value}
        if kind == "protocol" and value in delegation.PROTOCOLS:
            return {"kind": kind, "value": value}
        if kind == "entity" and delegation.ENTITY.match(value):
            return {"kind": kind, "value": value}
    raise Refused("refused: a stop's scope is all, peer:<peer id>, protocol:<one of "
                  + ", ".join(delegation.PROTOCOLS) + "> or entity:<entity id>")


def rows() -> List[Dict[str, Any]]:
    return [r for r in _grants().read() if r.get("kind") == KIND]


def _standing() -> Optional[List[Dict[str, Any]]]:
    """The stops not lifted, or None when the ledger cannot be read whole (then everything reads as stopped)."""
    try:
        return [r for r in rows() if not r.get("lifted_at")]
    except Exception:                                    # noqa: BLE001 - fail closed
        return None


def _hits(stop: Dict[str, Any], peer: Any, protocol: Any, entity: Any) -> bool:
    k, v = stop.get("kind_of_scope"), stop.get("value")
    return (k == "all" or (k == "peer" and peer is not None and v == peer)
            or (k == "protocol" and protocol is not None and v == protocol)
            or (k == "entity" and entity is not None and v == entity))


def refusal(peer: Any = None, protocol: Any = None, entity: Any = None) -> Optional[str]:
    """The fixed refusal when a standing stop reaches this peer, protocol or entity, else None. Read at every call."""
    st = _standing()
    if st is None:
        return "refused: the stops could not be read whole, so nothing is admitted"
    for s in st:
        if _hits(s, peer, protocol, entity):
            return STOPPED.format(scope=s.get("scope"))
    return None


def _job_in_scope(job: Dict[str, Any], sc: Dict[str, Optional[str]], chains: Dict[str, Dict[str, Any]]) -> bool:
    from agentic_core.organism import jobs
    if sc["kind"] == "all":
        return True
    d = chains.get(str(job.get("commission_id") or ""))
    proto = jobs.PROTOCOL_KINDS.get(str(job.get("kind")))
    if sc["kind"] == "protocol":
        return proto == sc["value"]
    if d is None:
        return False
    if sc["kind"] == "peer":
        return d.get("holder") == sc["value"]
    return sc["value"] in ((d.get("scope") or {}).get("entities") or [])


def stop(scope: Any, *, by: str, why: str = "the Owner's stop") -> Dict[str, Any]:
    """Stop a scope now: the record written, its live delegations revoked (epoch bumped), its jobs cancelled."""
    from agentic_core.config import StoreUnavailable, atomic_write_json, read_json_strict, store_lock
    from agentic_core.interop import ledger_ends
    from agentic_core.interop import delegation
    sc = parse(scope)
    rec = {"id": "stop-" + secrets.token_hex(8), "kind": KIND, "scope": scope, "kind_of_scope": sc["kind"],
           "value": sc["value"], "made_at": _now(), "made_by": str(by or "")[:120], "why": str(why or "")[:200],
           "lifted_at": None, "lifted_by": None}

    def reaches(d: Dict[str, Any]) -> bool:
        if sc["kind"] == "all":
            return True
        if sc["kind"] == "peer":
            return d.get("holder") == sc["value"]
        if sc["kind"] == "protocol":
            return sc["value"] in ((d.get("scope") or {}).get("protocols") or [])
        return sc["value"] in ((d.get("scope") or {}).get("entities") or [])
    p = _grants().ledger_path()
    marked: List[str] = []
    held: Dict[str, Dict[str, Any]] = {}
    with store_lock(p):
        #  G99 (FU-3056): the stop is written to the append-only record first; a record that is not whole never keeps a
        #  person from stopping (everything reads as stopped until it is repaired, and the stop is recorded then)
        try:
            led = ledger_ends.load(p)
            led.append(rec)
            ledger_ends.save(p, led)
        except StoreUnavailable:
            led = read_json_strict(p, list, expect=list)
            led.append(rec)
            #  review 1: all a stop does is written here, in the file as it stands (each step below reads the ledger with
            #  the record, so none could do it now): else a lift after the repair would hand back what the stop ended
            marked, held = _end_in(led, sc, reaches, rec, why)
            atomic_write_json(p, led)
    if sc["kind"] == "peer":
        #  W3305 - a peer the stop names is suspended by it (back only by a person's review); a peer not on the list
        #  is stopped all the same (the record stands)
        from agentic_core.interop import peers

        def suspend(r: Dict[str, Any]) -> Dict[str, Any]:
            if peers.stored_state(r) not in ("revoked", "suspended"):
                peers._move(r, "suspended", f"the stop {rec['id']}", why)
            return dict(r)
        try:
            peers._mutate(sc["value"], suspend, narrowing=True)
        except (peers.Refused, StoreUnavailable):
            pass
    try:
        revoked = marked + delegation.revoke_where(reaches, by=f"the stop {rec['id']}", why=f"stopped: {scope}", cancel=False)
    except StoreUnavailable:                             # nothing is current while a record is not whole; the stop stands
        revoked = marked
    try:
        chains = {d["id"]: d for d in delegation.rows()}
    except Exception:                                    # noqa: BLE001 - the record stands; admit refuses anyway
        chains = held                                    # review 1: the file's own, so its jobs are cancelled now
    cancelled = delegation.cancel_jobs(revoked, f"stopped: {scope}", also=lambda j: _job_in_scope(j, sc, chains))
    return {"stop": rec, "revoked": revoked, "cancelled": cancelled}


def _end_in(led: List[Any], sc: Dict[str, Optional[str]], reaches: Callable[[Dict[str, Any]], bool],
            rec: Dict[str, Any], why: str) -> Tuple[List[str], Dict[str, Dict[str, Any]]]:
    """In these rows (in place): each live delegation the stop reaches revoked, the epoch bumped, the peer it names
    suspended. The ids revoked, and every delegation by its id. It only ever ends; the caller writes the rows."""
    from agentic_core.interop import delegation, peers
    chains = {str(r.get("id")): r for r in led if isinstance(r, dict) and r.get("kind") == delegation.KIND}
    ids = [i for i, d in chains.items() if not d.get("revoked_at") and reaches(d)]
    for i in ids:
        chains[i].update(revoked_at=rec["made_at"], revoked_by=f"the stop {rec['id']}",
                         revoked_why=f"stopped: {rec['scope']}"[:200])
    if ids:
        delegation._bump_epoch(led, f"stopped: {rec['scope']}")
    for r in led if sc["kind"] == "peer" else ():
        if isinstance(r, dict) and r.get("kind") == peers.KIND and r.get("id") == sc["value"] \
                and peers.stored_state(r) not in ("revoked", "suspended"):
            peers._move(r, "suspended", f"the stop {rec['id']}", why)
    return ids, chains


def lift(stop_id: Any, *, by: str, terminal_check: Optional[Callable[[], Optional[str]]] = None) -> Dict[str, Any]:
    """The Owner lifts a stop, at the terminal only. What the stop revoked stays revoked."""
    from agentic_core.config import store_lock
    from agentic_core.interop import ledger_ends
    from agentic_core.sandbox import contain
    if contain.contained():
        raise Refused("refused: a stop is never lifted inside a contained process")
    why = (terminal_check or _grants().terminal_refusal)()
    if why:
        raise Refused("refused: only the Owner lifts a stop, at the terminal (" + str(why) + ")")
    if not isinstance(stop_id, str) or not STOP_ID.match(stop_id):
        raise Refused("refused: no stop by that id")
    p = _grants().ledger_path()
    with store_lock(p):
        led = ledger_ends.load(p)
        hit = [r for r in led if isinstance(r, dict) and r.get("kind") == KIND and r.get("id") == stop_id
               and not r.get("lifted_at")]
        if not hit:
            raise Refused("refused: no standing stop by that id")
        hit[0]["lifted_at"], hit[0]["lifted_by"] = _now(), str(by or "")[:120]
        ledger_ends.save(p, led, lifting=stop_id)
    return dict(hit[0])
