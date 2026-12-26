"""WORKSTATION'S OWN ORGANISATION RUNS THE SAME MACHINERY AS AN ENTITY (G135, P18.8; row FU-3253;
its remainders FU-3255 and FU-3256, placeholders).

G114 found Workstation's own organisation held only its roster (G107), a person-authorised business development path
(G108a), a Change Control roster change (G113) and its identity (G111): no role ran a duty, no lesson was kept and no
loop proposed a change of its roles. Here it runs the entities' machinery, on its OWN records only, under the scope
"platform" (no second engine, no second store, no new job kind, no new route, no new switch):

    ITS ROLES' STATES are its roster's (agentic_core/api/people.py platform_roster_seats: the catalogue's defaults with
        the recorded roster changes; A active, L latent, P pooled, retired). role_run.role_state reads them here.
    ITS DUTIES are the catalogue's (agentic_core/org/role_duties.py due/file, the same G110b path): due for each
        active role an AI holds. The Owner's switch auto_role_duties (OFF by default) files them on the beat; an
        administrator files one by hand whatever the switch says. A PERSON OPENS each (role_run.open_work, the same
        route /api/v1/org/platform/assignments/{id}/run): its commission - Workstation's own organisation's work, kind
        "organisation" in the platform's scope (commissions.org_platform) - is authorised by Workstation's own Board, an
        administrator, never a loop principal, and ONE entity.commission job runs it as WORKSTATION'S OWN SERVICE
        IDENTITY (G111's "platform" identity, made by the Owner's command). Its draft is drafted from Workstation's own
        records (agentic_core/org/duty_drafts.py), never a customer entity's.
    WHO IS ITS OWNER: an administrator, a person (sign-in on; never a machine, a loop principal, a key or a service
        identity). The Board's seats of Workstation are the Owner's (the Chief's fill is the Owner's standing charter,
        and the Board's ratifications are an administrator's act on the Owner's direction): on Workstation they are
        held by its owner, a person, so a duty the catalogue gives a Board seat to review (the CFO's: dir_finance) is
        reviewed by a person.
    ITS LESSONS are kept in its own knowledge store (org/platform/knowledge.json) by learning.on_check, and read and
        cited by the seat's next run (role_run.lessons_material), as an entity's are.
    ITS LOOP (G112): the AI CEO's scheduled observation (observations.scheduled, its switch the Owner's and off) reads
        its seats' outcomes and PROPOSES a roster change (findings/propose) by the same rules as an entity's (G145:
        mostly sent back, latent; pooled and always accepted, active; a cadence; a mandate; G169: latent and its own
        condition met, active). A proposal is kept in the design store
        under "platform" and applies nothing: it is applied only by the Owner's act (apply) with a platform_roster
        Change Control record (HIGH) approved by a person and ratified by the Board on the Owner's direction, through
        people.change_platform_roster (POST /api/v1/org/platform/roster/{seat_id}, typed back).
    ITS IVVA stays the separate independent identity ("platform" ivva_service): nothing here runs as it.

Nothing here connects outward, decides, pays, sends or publishes; no person's name, address or model id is written.
"""
from __future__ import annotations

import hashlib
import time
from typing import Any, Dict, List, Optional, Set

PLATFORM = "platform"
ADMINISTRATORS = "workstation-administrators"   # the switch's filer names Workstation's owner thus: its administrators
OWNER_LABEL = "Workstation's owner (an administrator, a person)"
STATE_OF = {"A": "active", "L": "latent", "P": "pooled", "retired": "retired"}
ROSTER_BASIS = "Workstation's roster now (the catalogue's defaults with its recorded roster changes, G107/G113)"
BY = "the AI CEO (role observations of Workstation's own seats: counts of work, never a person)"
NEEDS = {"change_type": "platform_roster", "names": "platform_roster:{seat_id}:{to}",
         "decided_by": ("a person (Change Control, HIGH), ratified by the Board on the Owner's direction; then the Owner "
                        "applies it")}
NOT_OPEN = "No open proposal of Workstation's roster has that id. Nothing was written."
MACHINE = ("A machine, a loop principal or a service identity never applies a change to Workstation's roster: the Owner "
           "does. Nothing was written.")


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def record() -> Dict[str, Any]:
    """Workstation's own scope record, as an entity's record is read by the one path (no file is written)."""
    from agentic_core.api import people
    return {"vsb_id": PLATFORM, "name": "Workstation", **people.PLATFORM}


def is_platform(vsb: Any) -> bool:
    return isinstance(vsb, dict) and vsb.get("vsb_id") == PLATFORM and vsb.get("platform") is True


def scope_record(vid: str) -> Optional[Dict[str, Any]]:
    """The scope's record: Workstation's own for "platform", else the entity's (None when there is none)."""
    if vid == PLATFORM:
        return record()
    from agentic_core.api import vsb as _vsb
    return _vsb._load_vsb(vid)


def pools() -> Dict[str, List[str]]:
    """G145 (FU-3256) - Workstation's pooled seats by what holds them, as an entity's design pools its own: those a
    recorded change holds with another seat, and the rest in the pools the designer's one rule makes (design._pool:
    never two roles whose duties stay apart)."""
    from agentic_core.api import people
    from agentic_core.org import design
    out: Dict[str, List[str]] = {}
    rest = []
    for s in people.platform_roster_seats():
        if s.get("state") != "P":
            continue
        if s.get("holder") and s["holder"] != s["seat_id"]:
            out.setdefault(s["holder"], []).append(s["seat_id"])
        else:
            rest.append({"seat_id": s["seat_id"], "state": design.POOLED})
    return {**out, **design._pool(rest, design.catalogue_now())}


def role_state(seat_id: str) -> Dict[str, Any]:
    from agentic_core.api import people
    s = next((x for x in people.platform_roster_seats() if x.get("seat_id") == seat_id), None)
    if s is None:
        return {"state": None, "basis": "not a seat of Workstation's roster"}
    held, pool = (next(((h, m) for h, m in pools().items() if seat_id in m), (None, []))
                  if s.get("state") == "P" else (None, []))
    return {"state": STATE_OF.get(s.get("state")), "held_by": held, "pool": list(pool), "basis": ROSTER_BASIS}


class Here:
    """Workstation's members at one read, shaped as comms.Here: its owner (the administrator acting, a person; or, for
    the switch's filing, its administrators) holds the owner's seat and the Board's seats; every other seat of its
    roster is an AI seat (a platform resource)."""

    def __init__(self, owner_id: Optional[str]):
        self.vsb_id = PLATFORM
        self.vsb = record()
        self.owner_id = owner_id
        self.ids: Set[str] = {owner_id} if owner_id else set()
        self.board: Set[str] = set(self.ids)
        self.labels: Dict[str, str] = {owner_id: OWNER_LABEL} if owner_id else {}
        self.seat_of: Dict[str, str] = {}

    def account_for_seat(self, seat: str) -> Optional[str]:
        if seat == "owner" or _board_seat(seat):
            return self.owner_id
        return None

    def label(self, account_id: Optional[str]) -> str:
        return self.labels.get(str(account_id or ""), "a former member")


def _board_seat(seat: str) -> bool:
    from agentic_core.api import board as _board
    return any(d.get("id") == seat for d in _board._BOARD)


def person_refusal(user: Any) -> Optional[str]:
    """Why this caller is not Workstation's owner now (an administrator, a person), or None."""
    from agentic_core.auth import core, entity_service as es
    from agentic_core.auth.loop_principals import is_loop_principal
    from agentic_core.org import design
    if not core.auth_enabled():
        return "sign-in is off"
    if not isinstance(user, dict) or user.get("role") != "admin":
        return "not an administrator"
    if design.is_machine(user) or es.looks_like(user) or es.acting() is not None or is_loop_principal(user):
        return "a machine, a loop principal or a service identity"
    if core.access_revoked(user):
        return "access revoked"
    return None


def here_for(user: Any) -> Here:
    return Here(str(user.get("user_id")) if isinstance(user, dict) and not person_refusal(user) else None)


def switch_here() -> Here:
    """For the switch's filing (no caller): Workstation's owner is its administrators, when one is a person with access
    now; else no one, and nothing of Workstation's is filed."""
    from agentic_core.auth import core
    try:
        users = core._load_users_strict()
    except Exception:                                   # noqa: BLE001 - not read whole: no owner known, nothing filed
        return Here(None)
    live = [a for a in users.values() if isinstance(a, dict) and a.get("role") == "admin"
            and not person_refusal({**a, "user_id": a.get("user_id")})]
    return Here(ADMINISTRATORS if live else None)


def opener_refusal(opener: str) -> Optional[str]:
    """Why the administrator who opened Workstation's work may not have it run now, or None."""
    from agentic_core.auth import owner_ids
    from agentic_core.auth import core, entity_service as es
    from agentic_core.auth.loop_principals import is_loop_principal
    acct = owner_ids.account_by_id(opener) if opener else None
    if acct is None or acct.get("role") != "admin":
        return "the person who opened the work is not an administrator now"
    #  the account read as it is (a job runs as Workstation's identity while this is read, so not the caller's context)
    if es.looks_like(acct) or is_loop_principal(acct) or acct.get("account_kind") in owner_ids.NOT_PERSON_KINDS:
        return "the account that opened the work is not a person's"
    if core.auth_enabled() and core.access_revoked(acct):
        return "the access of the person who opened the work was revoked"
    if core.auth_enabled() and core.is_suspended(acct):     # review 1 of G164
        return "the account of the person who opened the work is suspended"
    return None


# ── its loop (G112): proposals of a roster change, decided by a person ────────────────────────────────────────────────
def proposals() -> List[Dict[str, Any]]:
    from agentic_core.org import design
    return list((design._store().get(PLATFORM) or {}).get("proposals") or [])


def findings(window_days: Optional[int] = None, today: Optional[str] = None) -> List[Dict[str, Any]]:
    """The roster changes Workstation's own seats call for (proposals; nothing applied): G145 (FU-3256) - the same rules
    an entity's loop has. From their outcomes (learning.changes_for), a pooled seat with a clean record is proposed
    active and one mostly sent back latent; G169 - and, as an entity's growth re-read, a latent seat whose own condition
    a recorded fact now meets is proposed active (design.condition_met), save the seats no roster move takes and those
    whose proposal a person answered while the condition has stayed met (design.answered)."""
    from agentic_core.api import people
    from agentic_core.org import design, learning
    seats = people.platform_roster_seats()
    states = {s["seat_id"]: STATE_OF.get(s.get("state")) for s in seats}
    conditions = {s["seat_id"]: s.get("activation") for s in design.catalogue_now()}
    sig = design._signals(record())
    grown = [p for p in (design.condition_met(s["seat_id"], conditions.get(s["seat_id"]), sig) for s in seats
                         if states[s["seat_id"]] == design.LATENT and s["tier"] not in people.ROSTER_FIXED_TIERS) if p]
    if grown:
        kept, made_latent = design._store().get(PLATFORM) or {}, {}
        for c in people._roster_changes():
            if c.get("op") == "latent":
                made_latent.setdefault(c.get("seat_id"), []).append(str(c.get("at") or ""))
        grown = [p for p in grown if not design.answered(p, kept, made_latent.get(p["seat_id"], []))]
    asked = {p["seat_id"] for p in grown}               # one state a seat; its terms are proposed apart
    return grown + [p for p in learning.changes_for(PLATFORM, states, window_days or learning.WINDOW_DAYS, today, BY)
                    if p["seat_id"] not in asked or p["propose"] not in design.STATES]


def propose(change: str = "the AI CEO's scheduled observation") -> List[Dict[str, Any]]:
    """File the findings as proposals of Workstation's roster (the design store, under "platform"); applies nothing."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    from agentic_core.org import design, role_terms
    readings, path = design._readings(record()), design._path()
    with store_lock(path):                              # G169 review 1 - what a person refused is closed first
        doc = read_json_strict(path, dict, expect=dict)
        if PLATFORM in doc and design.close_refused(doc[PLATFORM]):
            atomic_write_json(path, doc)
    found = findings()
    with store_lock(path):
        doc = read_json_strict(path, dict, expect=dict)
        mine = doc.setdefault(PLATFORM, {"history": [], "proposals": []})
        noted = design.note_conditions(mine, readings)
        open_ = {(p.get("seat_id"), p.get("propose")) for p in mine.get("proposals") or [] if p.get("state") == "proposed"}
        filed = []
        for p in found:
            if (p["seat_id"], p["propose"]) in open_:
                continue
            n = len(mine.get("proposals") or []) + len(filed)
            pid = "pr-" + hashlib.sha256(f"{PLATFORM}|{p['seat_id']}|{_now()}|{n}".encode()).hexdigest()[:12]
            filed.append({**p, "state": "proposed", "on": " ".join(str(change).split())[:160], "at": _now(),
                          "applies": "nothing: the Owner decides, with a person's Change Control record",
                          "proposal_id": pid,
                          "needs": {**NEEDS, "names": NEEDS["names"].format(seat_id=p["seat_id"], to=p["propose"])}})
            filed[-1]["commission_id"] = role_terms.commission_for(PLATFORM, filed[-1])     # G145 (FU-3175 (c))
        if filed:
            mine.setdefault("proposals", []).extend(filed)
        if filed or noted:
            atomic_write_json(path, doc)
    return filed


def apply(proposal_id: str, cca_id: str, user: Any, value: Optional[str] = None,
          seat_id: Optional[str] = None) -> Dict[str, Any]:
    """The Owner's act (an administrator, a person at their own session): the proposal applied through
    people.change_platform_roster with its ratified Change Control record, and kept as applied. G145: `value` - the
    wording a person wrote for a mandate; `seat_id` - the seat the page typed back, which must be the proposal's."""
    from agentic_core.api import people
    from agentic_core.auth import testers
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    from agentic_core.org import design, role_terms
    if person_refusal(user) or not testers.counts_as_decision(user):
        raise Refused(403, MACHINE)
    p = next((x for x in proposals() if x.get("proposal_id") == proposal_id and x.get("state") == "proposed"), None)
    if p is None or (seat_id is not None and p.get("seat_id") != seat_id):
        raise Refused(409, NOT_OPEN)
    op, _, to = str(p["propose"]).partition(":")
    try:
        rec = people.change_platform_roster(p["seat_id"], op, cca_id, value=to or value, duty_key=p.get("duty_key"),
                                            by="the Owner (an administrator, a person), on the AI CEO's proposal")
    except people.RosterRefused as e:
        raise Refused(409, str(e))
    path = design._path()
    with store_lock(path):
        doc = read_json_strict(path, dict, expect=dict)
        for x in (doc.get(PLATFORM) or {}).get("proposals") or []:
            if x.get("proposal_id") == proposal_id:
                x.update(state="applied", cca_id=cca_id, applied_at=_now(), applied_by="the Owner, a person")
        doc.setdefault(PLATFORM, {"history": [], "proposals": []}).setdefault("history", []).append(
            {"seat_id": p["seat_id"], "to": p["propose"], "proposal_id": proposal_id, "cca_id": cca_id, "at": _now(),
             "by": "the Owner, a person"})
        atomic_write_json(path, doc)
    role_terms.settle(p, user, True)
    return rec
