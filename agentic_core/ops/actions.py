"""AN ENTITY'S OWN ACTIONS, AND NO FIX SPREADS UNVERIFIED (W2116 + W2117, P8.15 clauses 2, 4 and 5; merged round G18,
absorbing A09).

ENTITY-LOCAL ACTIONS (clause 2). Only an action whose target is the entity's OWN runs for it (ENTITY_ACTIONS): its own
stores read whole, its compliance re-screen, and its repository's re-ship (named, never run from here: shipping is the
entity owner's own door on the Cockpit). The platform's actions (agentic_core/ops/approvals.py ACTIONS) are the
platform's and never run for an entity; an entity action never targets the platform or another entity. EVERY RUN NEEDS
A PERSON: the entity's owner running it, or a person the owner named in their own dated standing approval (at most 30
days, for one action, withdrawable); never ATS, a model, a loop principal or a machine (verify.person_refusal), so
nothing runs on an entity unasked.

AN ENTITY'S INCIDENT NEVER RETIRES, PAUSES OR DELETES IT (clause 5). No action here changes an entity's existence or
state: NEVER (retire, pause, suspend, archive, delete) is refused as an action id, and no function here writes the
entity's record.

FIX OFFERS (clause 4). A fix verified on the platform (a platform incident resolved whose closure verification reads
PASS) is OFFERED to an entity as a proposal, naming the entity action that carries it. It applies to the entity only
after the entity's owner ACCEPTS it (a person, by account id), and it is DONE only when a verification by another
person reads PASS there (agentic_core/ops/verify.py, subject entity_fix; the person who applied it never verifies it).
STAGED: one entity first. While an offer of the same fix to one entity is not yet verified, the fix is offered to no
other entity.

THE STORE is data_path("ops_entity_actions.json"): {"approvals": [...], "runs": [...], "offers": [...]}, read whole and
strictly, written atomically under its lock. Entity ids, action ids, incident ids, account ids and instants; no words.
"""
from __future__ import annotations

import calendar
import pathlib
import time
from typing import Any, Callable, Dict, Optional

from agentic_core.ops import contracts as C

STORE_NAME = "ops_entity_actions.json"
NEVER = ("retire", "pause", "suspend", "archive", "delete", "remove", "destroy")
MOST_DAYS = 30
RUNS_KEPT = 1000
ERASED = "an erased account"
OFFER_STATES = ("offered", "accepted", "declined", "applied", "verified", "failed")
NOT_YET_VERIFIED = ("offered", "accepted", "applied", "failed")


def _store_read(vsb_id: str) -> Dict[str, Any]:
    from agentic_core.ops import scope
    ent = scope.load_entity(vsb_id)
    if ent is None:
        return {"ok": False, "said": "the entity's record could not be read whole"}
    return {"ok": True, "said": f"the entity's record read whole ({len(ent)} field(s)); nothing was written"}


def _rescreen(vsb_id: str) -> Dict[str, Any]:
    from agentic_core.api.vsb import _rescreen_after_founder_text
    r = _rescreen_after_founder_text(vsb_id)
    return {"ok": bool(r.get("screened")), "said": str(r.get("basis") or "")[:300], "overall": r.get("overall")}


ENTITY_ACTIONS: Dict[str, Dict[str, Any]] = {
    "entity.store_read": {"what": "the entity's own stores read whole by the strict reader", "runs": True,
                          "perform": _store_read},
    "entity.rescreen": {"what": "the entity's compliance re-screen (the same writer the heartbeat's rotation uses)",
                        "runs": True, "perform": _rescreen},
    "entity.reship": {"what": "the entity's repository re-shipped", "runs": False,
                      "not_run": ("not run from here: shipping is the entity owner's own door on the Cockpit (it "
                                  "reads the latest screen first); ATS never ships")},
}
for _a in ENTITY_ACTIONS:
    assert not any(w in _a for w in NEVER), _a


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def _clock() -> float:
    return time.time()


def _epoch(at: Any) -> Optional[float]:
    try:
        return float(calendar.timegm(time.strptime(str(at), "%Y-%m-%dT%H:%M:%SZ")))
    except (TypeError, ValueError):
        return None


def store_path() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path(STORE_NAME))


def _read() -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        doc = read_json_strict(store_path(), lambda: {"approvals": [], "runs": [], "offers": []}, expect=dict)
    except StoreUnavailable as e:
        raise Refused(503, f"the entity actions store could not be read whole ({e.problem}); nothing ran") from None
    for k in ("approvals", "runs", "offers"):
        if not isinstance(doc.get(k), list):
            raise Refused(503, f"the entity actions store's {k} is not a list; nothing ran")
    return doc


def _write(doc: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    doc["runs"] = doc["runs"][-RUNS_KEPT:]
    for o in doc["offers"]:
        probs = C.check("EntityFixOffer", o)
        if probs:
            raise Refused(500, "an offer is not in its shape (" + "; ".join(probs[:3]) + "); nothing was written")
    atomic_write_json(store_path(), doc)


def _lock():
    from agentic_core.config import store_lock
    return store_lock(store_path())


def _person(user: Any) -> str:
    from agentic_core.ops import verify
    why = verify.person_refusal(user)
    if why:
        raise Refused(403, "refused: an action on an entity needs a person (never ATS, a model, a loop principal or a "
                           "machine); nothing ran")
    return verify.actor(user)


def _owner(user: Any, vsb_id: str) -> str:
    who = _person(user)
    from agentic_core.ops import scope
    scope.owner_entity(user, vsb_id)                    # NotFound: the unknown id's answer
    return who


def _action(action_id: Any) -> Dict[str, Any]:
    from agentic_core.ops import approvals
    if isinstance(action_id, str) and action_id in approvals.ACTIONS:
        raise Refused(403, f"{action_id} is a platform action: it is the platform's and never runs for an entity; "
                           "nothing ran")
    if not isinstance(action_id, str) or any(w in action_id.lower() for w in NEVER):
        raise Refused(403, "an entity's incident or action never retires, pauses or deletes the entity; nothing ran")
    a = ENTITY_ACTIONS.get(action_id)
    if a is None:
        raise Refused(422, f"{str(action_id)[:60]!r} is not an entity action ({', '.join(ENTITY_ACTIONS)}); nothing "
                           "ran")
    return a


# ── the owner's standing approval ──────────────────────────────────────────────────────────────────────────────────

def approve(user: Any, vsb_id: str, action_id: str, for_account: str, days: int = 7) -> Dict[str, Any]:
    """The entity owner's own dated approval for one person (by account id) to run one of its actions."""
    who = _owner(user, vsb_id)
    _action(action_id)
    if not isinstance(days, int) or isinstance(days, bool) or not 1 <= days <= MOST_DAYS:
        raise Refused(422, f"an entity's standing approval lasts 1 to {MOST_DAYS} days; nothing was written")
    if not isinstance(for_account, str) or not for_account.strip():
        raise Refused(422, "a standing approval names the person it is for (an account id); nothing was written")
    t = _clock()
    rec = {"id": "eap-" + C.new_id("EntityFixOffer")[4:], "vsb_id": vsb_id, "action_id": action_id,
           "for": for_account[:120], "by": who, "at": C.now_iso(t), "expires_at": C.now_iso(t + days * 86400),
           "withdrawn_at": None}
    with _lock():
        doc = _read()
        doc["approvals"].append(rec)
        _write(doc)
    return rec


def withdraw_approval(user: Any, vsb_id: str, approval_id: str) -> Dict[str, Any]:
    _owner(user, vsb_id)
    with _lock():
        doc = _read()
        a = next((x for x in doc["approvals"] if x.get("id") == approval_id and x.get("vsb_id") == vsb_id), None)
        if a is None:
            from agentic_core.ops import scope as _scope
            raise _scope.NotFound(_scope.NOT_FOUND_RECORD.format(kind="approval", rid=str(approval_id)[:40]))
        a["withdrawn_at"] = a.get("withdrawn_at") or C.now_iso(_clock())
        _write(doc)
    return a


def _approved(doc: Dict[str, Any], vsb_id: str, action_id: str, who: str) -> Optional[Dict[str, Any]]:
    t = _clock()
    return next((a for a in reversed(doc["approvals"]) if a.get("vsb_id") == vsb_id and a.get("action_id") ==
                 action_id and a.get("for") == who and not a.get("withdrawn_at")
                 and (_epoch(a.get("expires_at")) or 0) > t), None)


# ── running ────────────────────────────────────────────────────────────────────────────────────────────────────────

def run(user: Any, vsb_id: str, action_id: str, target: Optional[str] = None,
        perform: Optional[Callable[[str], Dict[str, Any]]] = None) -> Dict[str, Any]:
    """One entity action, run by a person: the owner, or a person under the owner's current standing approval."""
    who = _person(user)
    a = _action(action_id)
    if target is not None and target != vsb_id:
        raise Refused(403, "an entity's action targets that entity only (never the platform or another entity); "
                           "nothing ran")
    from agentic_core.ops import scope
    if scope.load_entity(vsb_id) is None:
        raise scope.NotFound(scope.NOT_FOUND.format(vsb_id=str(vsb_id)[:200]))
    owner = scope.owns(user, vsb_id)
    with _lock():
        approval = None if owner else _approved(_read(), vsb_id, action_id, who)
    if not owner and approval is None:
        raise scope.NotFound(scope.NOT_FOUND.format(vsb_id=str(vsb_id)[:200]))
    if not a["runs"]:
        raise Refused(409, a["not_run"])
    out = (perform or a["perform"])(vsb_id)
    rec = {"vsb_id": vsb_id, "action_id": action_id, "by": who, "under": (approval or {}).get("id") or "the owner",
           "at": C.now_iso(_clock()), "ok": bool(out.get("ok")), "said": str(out.get("said") or "")[:300]}
    with _lock():
        doc = _read()
        doc["runs"].append(rec)
        _write(doc)
    return rec


# ── fix offers ─────────────────────────────────────────────────────────────────────────────────────────────────────

def _verified_fix(incident_id: str) -> Dict[str, Any]:
    from agentic_core.ops import incidents, verify
    inc = incidents.get(incident_id)
    if inc is None or inc.get("vsb_id"):
        raise Refused(404, f"no platform incident {str(incident_id)[:40]}")
    v = verify.latest_for("closure", inc["id"])
    if inc["state"] != "resolved" or not v or v.get("outcome") != "PASS":
        raise Refused(409, "only a fix verified on the platform (its incident resolved, its closure verification "
                           "PASS) is offered to an entity; nothing was offered")
    return inc


def offer(user: Any, fix_incident: str, vsb_id: str, action_id: str) -> Dict[str, Any]:
    """Offer a platform-verified fix to ONE entity, as a proposal (staged: one entity first)."""
    who = _person(user)
    _action(action_id)
    _verified_fix(fix_incident)
    from agentic_core.ops import scope
    if scope.load_entity(vsb_id) is None:
        raise scope.NotFound(scope.NOT_FOUND.format(vsb_id=str(vsb_id)[:200]))
    t = _clock()
    with _lock():
        doc = _read()
        same = [o for o in doc["offers"] if o["fix"] == fix_incident]
        if any(o["vsb_id"] == vsb_id and o["state"] != "declined" for o in same):
            raise Refused(409, "this fix is already offered to this entity; nothing was offered")
        waiting = [o for o in same if o["state"] in NOT_YET_VERIFIED]
        if waiting:
            raise Refused(409, "staged: this fix is offered to one entity first, and that entity's verification has "
                               "not read PASS yet; nothing was offered")
        rec = {"id": C.new_id("EntityFixOffer"), "version": 1, "vsb_id": vsb_id, "fix": fix_incident,
               "action_id": action_id, "state": "offered", "at": C.now_iso(t), "offered_by": who,
               "transitions": [{"to": "offered", "by": who, "at": C.now_iso(t)}],
               "said": "a fix verified on the platform, offered as a proposal: nothing applies until the owner "
                       "accepts it, and it is done only when a verification by another person reads PASS here"}
        doc["offers"].append(rec)
        _write(doc)
    return rec


def _offer_move(user: Any, offer_id: str, fn, owner_only: bool = True) -> Dict[str, Any]:
    who = _person(user)
    from agentic_core.ops import scope
    with _lock():
        doc = _read()
        o = next((x for x in doc["offers"] if x.get("id") == offer_id), None)
        if o is None or (owner_only and not scope.owns(user, o["vsb_id"])):
            raise scope.NotFound(scope.NOT_FOUND_RECORD.format(kind="offer", rid=str(offer_id)[:40]))
        fn(o, who)
        o["transitions"].append({"to": o["state"], "by": who, "at": C.now_iso(_clock())})
        _write(doc)
    return o


def accept(user: Any, offer_id: str) -> Dict[str, Any]:
    def fn(o, who):
        if o["state"] != "offered":
            raise Refused(409, f"only an offered fix is accepted (this one is {o['state']}); nothing was written")
        o.update(state="accepted", accepted_by=who)
    return _offer_move(user, offer_id, fn)


def decline(user: Any, offer_id: str) -> Dict[str, Any]:
    def fn(o, who):
        if o["state"] != "offered":
            raise Refused(409, f"only an offered fix is declined (this one is {o['state']}); nothing was written")
        o["state"] = "declined"
    return _offer_move(user, offer_id, fn)


def apply(user: Any, offer_id: str, perform: Optional[Callable[[str], Dict[str, Any]]] = None) -> Dict[str, Any]:
    """The accepted fix applied to the entity by a person (the owner): its entity action runs once."""
    from agentic_core.ops import scope
    o = next((x for x in _read()["offers"] if x.get("id") == offer_id), None)
    if o is None or not scope.owns(user, o["vsb_id"]):
        raise scope.NotFound(scope.NOT_FOUND_RECORD.format(kind="offer", rid=str(offer_id)[:40]))
    if o["state"] != "accepted":
        raise Refused(409, f"a fix applies only after the entity's owner accepted it (this one is {o['state']}); "
                           "nothing ran")
    ran = run(user, o["vsb_id"], o["action_id"], perform=perform)

    def fn(x, who):
        if x["state"] != "accepted":
            raise Refused(409, "the offer moved first; nothing was written")
        x.update(state="applied", applied_by=who, run=ran)
    return _offer_move(user, offer_id, fn)


def verify_fix(user: Any, offer_id: str, checks: Any) -> Dict[str, Any]:
    """Another person verifies the applied fix on the entity (the owner or an administrator G08's admin_reach allows;
    never the person who applied it)."""
    from agentic_core.auth import owner_ids
    from agentic_core.ops import scope, verify
    o = next((x for x in _read()["offers"] if x.get("id") == offer_id), None)
    may = o is not None and (scope.owns(user, o["vsb_id"]) or owner_ids.admin_reach(user, o["vsb_id"], "record"))
    if not may:
        raise scope.NotFound(scope.NOT_FOUND_RECORD.format(kind="offer", rid=str(offer_id)[:40]))
    if o["state"] != "applied":
        raise Refused(409, f"a fix is verified once applied (this one is {o['state']}); nothing was written")
    v = verify.record("entity_fix", offer_id, checks, user, not_by={"applied": {o.get("applied_by")}},
                      vsb_id=o["vsb_id"])

    def fn(x, who):
        x.update(state="verified" if v["outcome"] == "PASS" else "failed", verification=v["id"])
    return _offer_move(user, offer_id, fn, owner_only=False)


def for_entity(vsb_id: str) -> Dict[str, Any]:
    doc = _read()
    return {"offers": [o for o in doc["offers"] if o.get("vsb_id") == vsb_id],
            "approvals": [a for a in doc["approvals"] if a.get("vsb_id") == vsb_id],
            "runs": [r for r in doc["runs"] if r.get("vsb_id") == vsb_id][-50:],
            "actions": [{"action_id": k, "what": v["what"], "runs": v["runs"], **({"not_run": v["not_run"]}
                                                                               if not v["runs"] else {})}
                        for k, v in ENTITY_ACTIONS.items()]}


def erase(account_id: Optional[str]) -> int:
    if not account_id or not store_path().exists():
        return 0
    n = 0
    keys = ("by", "for", "offered_by", "accepted_by", "applied_by")
    with _lock():
        doc = _read()
        for row in doc["approvals"] + doc["runs"] + doc["offers"] + [t for o in doc["offers"]
                                                                     for t in o.get("transitions") or []]:
            for k in keys:
                if row.get(k) == account_id:
                    row[k] = ERASED
                    n += 1
        if n:
            _write(doc)
    return n


def erase_hook(name: str, acct: Any) -> int:
    try:
        return erase((acct or {}).get("user_id"))
    except Refused as exc:
        from agentic_core.retention import Refused as _R
        raise _R(exc.detail) from None
