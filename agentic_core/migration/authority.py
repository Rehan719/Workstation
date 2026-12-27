"""THE AUTHORITY REGISTER, TRANSPLANTATION AND REVERSION (W3108, merged round G24 BM-07; P16.10): NO MACHINE CUTS
OVER.

THE REGISTER. Per object type of a mandate one row {object_type, system_of_record: source | workstation | federated,
fence, since, by, history}. The fence is a monotonic integer: every write carries the fence its writer read, and a
write whose fence is not the current one is REFUSED (clause 1: a stale fencing token; no last-write-wins), and so is a
write from the side that does not hold authority (a federated type is written by its source only). admit_write() is
the gate a writer calls before it writes; it records the write by the record's Workstation id (never a value).

TRANSPLANTATION, ONE BUSINESS FUNCTION AT A TIME, through the eight states STATES, in order, never skipped:
  shadow -> staged -> verified -> parallel -> authorised -> transferred -> stabilised -> accepted.
Every move is a PERSON's act (the mandate's representative, never a model, a loop principal, the biobus or an MCP
client: spec.person_refusal). "authorised" needs a person's approval of migration.cutover (HIGH, ratified by the Board
by another person), whose approver is the mandate's representative (both must agree: the Owner's ruling of 26 December
2026, execute.AGREED_KINDS), bound to {function, direction "forward", the object types and their fences}, read through
approvals.authorise with the approver's standing read again (clause 2); an approval is used once. "transferred" moves
authority for the function's object types to workstation and bumps each fence, only after A08 took a snapshot of the
stores and VERIFIED it by a restore into an isolated copy (agentic_core/ops/snapshots.py take + verify: the one call,
_snapshot_before); a snapshot that does not verify stops the transfer.

REVERSION (revert): a person's migration.cutover with direction "revert" (HIGH, ratified), after a verified snapshot:
authority returns to the source and each fence is bumped; every record Workstation wrote after the cutover is KEPT and
listed for export to the source (export_list; clause 3: reversion loses no record made after cutover); nothing is
deleted. THE SOURCE IS NEVER DECOMMISSIONED BY THE PLATFORM: no operation here decommissions, deletes, drops or writes
to a source (a guard reads this module).

The register is the mandate's record (data/migrations/<mandate_id>/authority.json), reached as a customer entity's
records are (crosswalk.reach). It holds object type and function names, fences, Workstation ids and approval ids:
never a record's value. Nothing here calls a model, sets a switch or reaches the network."""
from __future__ import annotations

import datetime
from typing import Any, Dict, List, Optional

from agentic_core.migration import mandate as M

API = "authority/1"
SYSTEMS = ("source", "workstation", "federated")
SIDES = ("source", "workstation")
STATES = ("shadow", "staged", "verified", "parallel", "authorised", "transferred", "stabilised", "accepted")
CUTOVER_KIND = "migration.cutover"
DIRECTIONS = ("forward", "revert")
NAME_MOST = 80


class Refused(ValueError):
    def __init__(self, why: str, status: int = 422):
        super().__init__(why)
        self.status = status


class StaleFence(Refused):
    """A write carried a fence that is not the current one: refused, never last-write-wins."""


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _path(mandate_id: str):
    return M.zone_path(mandate_id, "authority.json")


def _new() -> Dict[str, Any]:
    return {"api": API, "objects": {}, "functions": {}, "writes": [], "cutovers": [], "approvals_used": []}


def _read(mandate_id: str) -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    return read_json_strict(_path(mandate_id), _new, expect=dict)


def _write(mandate_id: str, doc: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    p = _path(mandate_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(p, doc)


def _lock(mandate_id: str):
    from agentic_core.config import store_lock
    return store_lock(_path(mandate_id))


def _name(v: Any, what: str) -> str:
    if not isinstance(v, str) or not v.strip() or len(v) > NAME_MOST:
        raise Refused(f"{what} is a name of at most {NAME_MOST} characters")
    return v.strip()


def _person(mandate_id: str, by: Any) -> Dict[str, Any]:
    """The representative, as a person: anyone else is answered as an unknown mandate; a machine is refused."""
    from agentic_core.auth import owner_ids
    from agentic_core.auth.core import auth_enabled
    from agentic_core.migration.spec import person_refusal
    if not M.valid_id(mandate_id):
        raise Refused("no such mandate", 404)
    rec = M.current(mandate_id)
    if rec is None or not M.is_representative(by, rec):
        raise Refused("no such mandate", 404)
    why = person_refusal(by)
    if why:
        raise Refused(why, 403)
    return {"account_id": owner_ids.account_id_of(by) if auth_enabled() else None,
            "signin": "on" if auth_enabled() else "off"}


# ── the register ──────────────────────────────────────────────────────────────────────────────────────────────────

def register(mandate_id: str, object_type: str, system_of_record: str = "source", *, by: Any) -> Dict[str, Any]:
    """An object type entered in the register (the source holds authority until a function's transfer: "workstation"
    is refused here); fence 1."""
    who = _person(mandate_id, by)
    ot = _name(object_type, "an object type")
    if system_of_record not in SYSTEMS:
        raise Refused(f"the system of record is one of {', '.join(SYSTEMS)}")
    #  review 1 of G24 - an object type ENTERS the register held by the source (or federated, written by the source
    #  only): Workstation comes to hold authority ONLY by a function's transfer, after a person's migration.cutover
    #  (HIGH, ratified) and a verified snapshot. Entering a type as Workstation's skipped every one of those.
    if system_of_record == "workstation":
        raise Refused("an object type enters the register held by the source (or federated); Workstation holds "
                      "authority only after a function's transfer under a person's migration.cutover", 403)
    with M.acting(mandate_id, Refused, lambda: _person(mandate_id, by), by), _lock(mandate_id):                      # G193 (FU-3580)
        doc = _read(mandate_id)
        if ot in doc["objects"]:
            raise Refused("this object type is in the register already; authority moves only by a transfer", 409)
        doc["objects"][ot] = {"object_type": ot, "system_of_record": system_of_record, "fence": 1, "since": _now(),
                              "by": who, "history": []}
        _write(mandate_id, doc)
        return dict(doc["objects"][ot])


def holder(mandate_id: str, object_type: str) -> Dict[str, Any]:
    """{system_of_record, fence}: what a writer reads before it writes."""
    row = _read(mandate_id)["objects"].get(object_type)
    if not isinstance(row, dict):
        raise Refused("no such object type in the register", 404)
    return {"object_type": object_type, "system_of_record": row["system_of_record"], "fence": row["fence"]}


def admit_write(mandate_id: str, object_type: str, side: str, fence: Any, ws_id: str) -> Dict[str, Any]:
    """The gate before a write of one record of this object type. Refused: the side does not hold authority (a
    federated type is written by its source only), or the fence is not the current one (StaleFence: no
    last-write-wins). Admitted writes are recorded by the record's Workstation id; a Workstation write after its
    type's transfer is listed for export on a reversion."""
    if side not in SIDES:
        raise Refused(f"a write comes from one of {', '.join(SIDES)}")
    if not isinstance(ws_id, str) or not ws_id or len(ws_id) > 120:
        raise Refused("a write names the record's Workstation id")
    with _lock(mandate_id):
        doc = _read(mandate_id)
        row = doc["objects"].get(object_type)
        if not isinstance(row, dict):
            raise Refused("no such object type in the register", 404)
        if isinstance(fence, bool) or not isinstance(fence, int) or fence != row["fence"]:
            raise StaleFence(f"a stale fencing token: this write read fence {fence!r}, the register holds "
                             f"{row['fence']}; refused (no last-write-wins)", 409)
        holds = row["system_of_record"] if row["system_of_record"] in SIDES else "source"
        if side != holds:
            raise Refused(f"the {side} does not hold authority for {object_type} (the {holds} does): refused", 409)
        w = {"object_type": object_type, "side": side, "fence": fence, "ws_id": ws_id, "at": _now(),
             "after_cutover": side == "workstation"}
        doc["writes"].append(w)
        _write(mandate_id, doc)
        return dict(w)


# ── transplantation, one function at a time ──────────────────────────────────────────────────────────────────────

def plan_function(mandate_id: str, function: str, object_types: List[str], *, by: Any) -> Dict[str, Any]:
    """A business function to be transplanted, with the object types it holds authority for; it starts in shadow."""
    who = _person(mandate_id, by)
    fn = _name(function, "a function")
    if not isinstance(object_types, list) or not object_types:
        raise Refused("a function names the object types it holds authority for")
    ots = sorted({_name(o, "an object type") for o in object_types})
    with M.acting(mandate_id, Refused, lambda: _person(mandate_id, by), by), _lock(mandate_id):
        doc = _read(mandate_id)
        if fn in doc["functions"]:
            raise Refused("this function is planned already", 409)
        missing = [o for o in ots if o not in doc["objects"]]
        if missing:
            raise Refused("a function names only object types in the register")
        doc["functions"][fn] = {"function": fn, "object_types": ots, "state": "shadow", "history": [
            {"state": "shadow", "at": _now(), "by": who}]}
        _write(mandate_id, doc)
        return dict(doc["functions"][fn])


def cutover_args(mandate_id: str, function: str, direction: str) -> Dict[str, Any]:
    """What a person's migration.cutover approval is bound to: the function, the direction, its object types and each
    one's CURRENT fence (so an approval made before any change of authority no longer holds)."""
    if direction not in DIRECTIONS:
        raise Refused(f"a cutover's direction is one of {', '.join(DIRECTIONS)}")
    doc = _read(mandate_id)
    f = doc["functions"].get(function)
    if not isinstance(f, dict):
        raise Refused("no such function", 404)
    return {"function": function, "direction": direction, "object_types": list(f["object_types"]),
            "fences": {o: doc["objects"][o]["fence"] for o in f["object_types"]}}


def cutover_request(mandate_id: str, function: Any, direction: Any) -> Dict[str, Any]:
    """G164 (FU-3454) - the arguments a cutover's approval is asked for, only where the act could follow now: forward from
    parallel, back once authority was transferred."""
    args = cutover_args(mandate_id, function if isinstance(function, str) else "", direction)
    at = _read(mandate_id)["functions"][function]["state"]
    #  review 1 of G164 - authorised, and one of the two no longer stands: both are asked again
    again = direction == "forward" and at == "authorised" and _agreement_lost(
        mandate_id, (_read(mandate_id)["functions"][function].get("authorised") or {}).get("approval_id"))
    if not again and at not in (("parallel",) if direction == "forward" else ("transferred", "stabilised", "accepted")):
        raise Refused(f"the function is {at}: a cutover {direction} is not asked for from there", 409)
    return args


def _cutover_refusal(mandate_id: str, args: Dict[str, Any], approval_id: Any, used: List[str]) -> Optional[str]:
    """None when a person's HIGH approval of migration.cutover, ratified by the Board, binds exactly these args and
    the approver is still the representative; else why not. Read NOW, never cached."""
    from agentic_core.migration import execute as X
    from agentic_core.ops import approvals as A
    if not isinstance(approval_id, str) or not approval_id:
        return "a cutover needs a person's approval of migration.cutover (HIGH)"
    if approval_id in used:
        return "this approval was used for a cutover already; an approval is one cutover's"
    env = A.machine_environment()[0]
    ex = {"action_id": CUTOVER_KIND, "targets": [mandate_id], "args": args, "approval_id": approval_id,
          "digest": A.execution_digest(CUTOVER_KIND, [mandate_id], args, env), "executor": dict(X.RUNNER)}
    try:
        ok = A.authorise(ex)
    except A.Refused as r:
        return f"the cutover's approval does not hold ({r.code}): {r.reason}"[:300]
    if ok.get("ratifier") is None:
        return "a cutover (HIGH) needs the Board's ratification of a person's approval"
    return X._standing(M.current(mandate_id), ok["approver"], ok.get("ratifier"), CUTOVER_KIND)


def _agreement_lost(mandate_id: str, approval_id: Any) -> Optional[str]:
    """Review 1 of G164 ("Both must agree") - why a cutover both agreed to earlier is agreed to no longer: read again
    where authority moves, since a function may wait between "authorised" and "transferred", and a snapshot takes time. Its
    expiry and its arguments were read when it was used; the fences are held apart."""
    from agentic_core.api import change_control as CC
    from agentic_core.migration import execute as X
    from agentic_core.ops import approvals as A
    c = CC._load_change(approval_id) if isinstance(approval_id, str) and CC._valid_cca_id(approval_id) else None
    if not isinstance(c, dict):
        return "the cutover's approval could not be read"
    try:
        said_yes, board = A.persons_decision(c), A._ratified_by_a_person(c)
    except A.Refused as r:
        return f"the cutover's approval no longer holds ({r.code}): {r.reason}"[:300]
    if CC.body_binding(c)["same_body"] is not True:
        return "the cutover's approval no longer holds: its body is not the body decided"
    return X._standing(M.current(mandate_id), said_yes, board, CUTOVER_KIND)


def _snapshot_before(mandate_id: str, function: str, direction: str) -> Dict[str, Any]:
    """A08 - THE ONE CALL: a snapshot of the stores, verified by a restore into an isolated copy, before authority
    moves. A snapshot that cannot be taken or does not verify stops the cutover (nothing moved)."""
    from agentic_core.ops import snapshots as SN
    try:
        taken = SN.take(by=f"migration.cutover ({direction}) of {function[:40]}")
        v = SN.verify(taken["snapshot"], by="migration.cutover (authority.py)")
    except SN.Refused as r:
        raise Refused(f"no verified snapshot before the cutover ({r.status}): nothing moved", 409) from None
    if v.get("state") != "verified":
        raise Refused("the snapshot before the cutover did not verify: nothing moved", 409)
    return {"snapshot": taken["snapshot"], "verified_at": v.get("at"), "state": v["state"]}


def advance(mandate_id: str, function: str, to: str, *, by: Any, approval_id: Optional[str] = None
            ) -> Dict[str, Any]:
    """One function one state forward, by a person. authorised needs the cutover approval (forward); transferred
    takes the verified snapshot and moves authority, while both who agreed still stand (review 1 of G164: else both
    are asked again, and the new approval's id is given here); nothing is skipped."""
    who = _person(mandate_id, by)
    if to not in STATES:
        raise Refused(f"a function's state is one of {', '.join(STATES)}")
    doc = _read(mandate_id)
    f = doc["functions"].get(function)
    if not isinstance(f, dict):
        raise Refused("no such function", 404)
    i = STATES.index(f["state"])
    if i + 1 >= len(STATES) or STATES[i + 1] != to:
        raise Refused(f"a function moves one state at a time: from {f['state']} the next is "
                      f"{STATES[i + 1] if i + 1 < len(STATES) else 'none'}")
    extra: Dict[str, Any] = {}
    if to == "authorised":
        args = cutover_args(mandate_id, function, "forward")
        why = _cutover_refusal(mandate_id, args, approval_id, list(doc.get("approvals_used") or []))
        if why:
            raise Refused(why, 403)
        extra = {"approval_id": approval_id, "args": args}
    snap, anew = None, None
    if to == "transferred":
        first = (f.get("authorised") or {}).get("approval_id")
        if approval_id is not None and approval_id != first:
            args = cutover_args(mandate_id, function, "forward")
            why = _cutover_refusal(mandate_id, args, approval_id, list(doc.get("approvals_used") or []))
            anew = {"approval_id": approval_id, "fences": args["fences"]}
        else:
            why = _agreement_lost(mandate_id, first)
        if why:
            raise Refused(why, 403)
        snap = _snapshot_before(mandate_id, function, "forward")
        extra = {"snapshot": snap}
    from agentic_core.migration import execute as X
    with X.held(mandate_id), M.acting(mandate_id, Refused, lambda: _person(mandate_id, by), by), \
            _lock(mandate_id):                          # review 1 of G180 - no agreement ends between its last check and this
        doc = _read(mandate_id)
        f = doc["functions"][function]
        if f["state"] != STATES[i]:
            raise Refused("the function moved while this act was made; nothing was changed", 409)
        if to == "authorised":
            if approval_id in (doc.get("approvals_used") or []):
                raise Refused("this approval was used for a cutover already", 403)
            why = _agreement_lost(mandate_id, approval_id)
            if why:
                raise Refused(why, 403)
            doc.setdefault("approvals_used", []).append(approval_id)
            f["authorised"] = {"approval_id": approval_id, "fences": extra["args"]["fences"]}
        if to == "transferred":
            if anew:
                if approval_id in (doc.get("approvals_used") or []):
                    raise Refused("this approval was used for a cutover already", 403)
                doc.setdefault("approvals_used", []).append(approval_id)
                f["authorised"] = anew
            why = _agreement_lost(mandate_id, (f.get("authorised") or {}).get("approval_id"))     # after the snapshot
            if why:
                raise Refused(why, 403)
            fences = (f.get("authorised") or {}).get("fences") or {}
            for o in f["object_types"]:
                row = doc["objects"][o]
                if row["fence"] != fences.get(o):
                    raise StaleFence("authority changed after the cutover was authorised: refused", 409)
                row["history"].append({"system_of_record": row["system_of_record"], "fence": row["fence"],
                                       "until": _now(), "by": who})
                row["system_of_record"], row["fence"], row["since"], row["by"] = "workstation", row["fence"] + 1, \
                    _now(), who
            doc["cutovers"].append({"function": function, "direction": "forward", "at": _now(), "by": who,
                                    "snapshot": snap, "approval_id": (f.get("authorised") or {}).get("approval_id")})
        f["state"] = to
        f["history"].append({"state": to, "at": _now(), "by": who, **extra})
        _write(mandate_id, doc)
        return dict(f)


def revert(mandate_id: str, function: str, approval_id: str, *, by: Any) -> Dict[str, Any]:
    """Authority for a transferred function returned to the source, on a person's migration.cutover (direction
    revert, HIGH, ratified), after a verified snapshot. Every record Workstation wrote after the cutover is kept and
    listed for export to the source; nothing is deleted; the source is never decommissioned."""
    who = _person(mandate_id, by)
    doc = _read(mandate_id)
    f = doc["functions"].get(function)
    if not isinstance(f, dict):
        raise Refused("no such function", 404)
    if f["state"] not in ("transferred", "stabilised", "accepted"):
        raise Refused("only a function whose authority was transferred is reverted")
    args = cutover_args(mandate_id, function, "revert")
    why = _cutover_refusal(mandate_id, args, approval_id, list(doc.get("approvals_used") or []))
    if why:
        raise Refused(why, 403)
    snap = _snapshot_before(mandate_id, function, "revert")
    from agentic_core.migration import execute as X
    with X.held(mandate_id), _lock(mandate_id):
        doc = _read(mandate_id)
        f = doc["functions"][function]
        if approval_id in (doc.get("approvals_used") or []):
            raise Refused("this approval was used for a cutover already", 403)
        why = _agreement_lost(mandate_id, approval_id)  # review 1 of G164 - read again after the snapshot
        if why:
            raise Refused(why, 403)
        for o in f["object_types"]:
            row = doc["objects"][o]
            if row["fence"] != args["fences"][o]:
                raise StaleFence("authority changed after the reversion was approved: refused", 409)
        doc.setdefault("approvals_used", []).append(approval_id)
        kept = [w["ws_id"] for w in doc["writes"] if w.get("after_cutover") and w["object_type"] in f["object_types"]]
        for o in f["object_types"]:
            row = doc["objects"][o]
            row["history"].append({"system_of_record": row["system_of_record"], "fence": row["fence"],
                                   "until": _now(), "by": who})
            row["system_of_record"], row["fence"], row["since"], row["by"] = "source", row["fence"] + 1, _now(), who
        doc["cutovers"].append({"function": function, "direction": "revert", "at": _now(), "by": who,
                                "snapshot": snap, "approval_id": approval_id, "kept_for_export": sorted(set(kept))})
        f["state"] = "parallel"
        f["history"].append({"state": "parallel", "at": _now(), "by": who, "reverted": True, "snapshot": snap,
                             "approval_id": approval_id, "kept_for_export": len(set(kept))})
        _write(mandate_id, doc)
        return dict(f)


def export_list(mandate_id: str, user: Any) -> List[Dict[str, Any]]:
    """Every record Workstation wrote after a cutover that was reverted, for export to the source (never dropped)."""
    from agentic_core.migration import crosswalk as XW
    XW.reach(mandate_id, user, "read", kind="migration_authority")
    out: List[Dict[str, Any]] = []
    for c in _read(mandate_id)["cutovers"]:
        if c.get("direction") == "revert":
            out.extend({"function": c["function"], "ws_id": w, "reverted_at": c["at"]}
                       for w in c.get("kept_for_export") or [])
    return out


def view(mandate_id: str, user: Any) -> Dict[str, Any]:
    """The register as the representative (or an administrator under a grant) reads it: names, states, fences."""
    from agentic_core.migration import crosswalk as XW
    XW.reach(mandate_id, user, "read", kind="migration_authority")
    doc = _read(mandate_id)
    return {"api": API, "objects": [{k: v for k, v in r.items() if k != "by"} for r in doc["objects"].values()],
            "functions": [{"function": f["function"], "state": f["state"], "object_types": f["object_types"]}
                          for f in doc["functions"].values()],
            "cutovers": [{k: c.get(k) for k in ("function", "direction", "at", "snapshot")} for c in doc["cutovers"]],
            "said": "a person moves authority; no machine cuts over, and the source is never decommissioned"}
