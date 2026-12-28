"""AN ENTITY'S ASSIGNMENTS: CHECKED WORK, NEVER "DONE" BY ITSELF (W2208, merged round G17 (R05); P9.7 clauses 5, 7
and 8; FU-2275: a meeting's actions become assignments).

Served by agentic_core/api/org.py (/api/v1/org/{vsb_id}/assignments...) behind the organisation's channels' gate
(agentic_core/api/comms.py _gate: sign-in off 423, a child's account 403, a caller who is not a member of the entity now
answered exactly as an id that names nothing, then the hold H44), and then the assignment's own readers.

AN ASSIGNMENT IS A P7.5 COMMISSION OF KIND "organisation" (clause 7): making one proposes a commission in the one
commission store (agentic_core/api/commissions.py propose, kind "organisation", the entity's scope, source
"organisation_assignment"), and this store keeps the organisation's side of it:
    objective, responsible seat (a seat of the entity's rosters: a person's, or an AI seat - a platform resource),
    authority (the entity's owner's word, recorded with who and when; or a Change Control record of this entity that is
    approved now, with its tier), resources (the seat, the AI role where the seat is an AI's, an Instrument Cell
    specification's digest), expected output, ACCEPTANCE CRITERION, the human review named (a person's seat, never an
    AI's, never the person responsible), dependencies (other assignments of the entity), evidence (links by id),
    uncertainty, an optional due date, and where it came from (a meeting's agenda item, FU-2275).
STATES: open -> delivered (an output handed in) -> accepted (the named reviewer's check against the criterion, met) ;
    a check that is not met sends it back to open, the check kept ("an assignment whose output fails its criterion
    stays open"); open or delivered -> failed (an execution that failed, recorded with its error - never as done).
    There is no "done" and no other state: a field naming one is refused (the route's models forbid extras).
ACCEPTANCE IS A PERSON'S CHECK (clause 8): only the named reviewer checks, and never an AI (meetings.is_ai): an AI-held
assignment's output is the organisation's AI's DRAFT (agentic_core/org/envelope.py ask; labelled AI_DRAFT_LABEL) until
that person accepts it.
WHO READS ONE, decided at every call: the entity's owner, the member who made it, the person who holds the responsible
seat now and the person who holds the reviewing seat now. Anyone else is answered as for an id that names nothing.

THE STORE: org/{vsb_id}/assignments.json (_path), read whole and written whole under its lock. Its retention entry is
docs/RETENTION_REGISTER.json's; the erasure (the hook table's row "org_g17", agentic_core/org/__init__.py erase_hook)
takes the person's account id out and blanks the words they wrote. Nothing is deleted.
"""
from __future__ import annotations

import contextlib
import logging
import pathlib
import re
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

_log = logging.getLogger("agentic_core.org.assignments")

STATES = ("open", "delivered", "accepted", "failed")
TEXT_CAP = 400
OUTPUT_CAP = 8000
DEPS_CAP = 10
EVIDENCE_CAP = 10
LINK_KINDS = ("cca", "message", "commission", "knowledge", "meeting", "assignment")
AI_DRAFT_LABEL = "AI draft: not accepted until the named person checks it against the criterion"
NOT_STATED = "not stated"
NOT_A_DEPENDENCY = "a dependency you cannot open"
NO_AUTHORITY = ("An assignment needs authority: the entity's owner's word, or a Change Control record of this entity "
                "that is approved now. Nothing was written.")
NOT_REVIEWER = "Only the person named to review this assignment checks it. Nothing was written."
AI_NEVER = ("An AI never checks or accepts an assignment: acceptance is a named person's check against the stated "
            "criterion. Nothing was written.")
NOT_RESPONSIBLE = "Only the person who holds the responsible seat hands in its output. Nothing was written."
AI_SEAT_ONLY = "Only an assignment held by an AI seat is drafted by the organisation's AI. Nothing was written."
PERSON_SEAT_ONLY = "An AI seat's output is the organisation's AI's draft, asked for by a reader. Nothing was written."
CLOSED = "This assignment is {state}: it takes no more output, checks or failures. Nothing was written."
_ID = re.compile(r"^as-[0-9a-f]{12}$")
_DATE = re.compile(r"^\d{4}-\d\d-\d\d$")
_HEX = re.compile(r"^[0-9a-f]{64}$")


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


class NotYours(Refused):
    def __init__(self):
        super().__init__(404, "")


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _path(vsb_id: str) -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path("org", vsb_id, "assignments.json"))


def _new() -> Dict[str, Any]:
    return {"assignments": []}


def read_all(vsb_id: str) -> List[Dict[str, Any]]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        doc = read_json_strict(_path(vsb_id), _new, expect=dict)
    except StoreUnavailable as e:
        raise Refused(503, f"{e}. Nothing was written.") from None
    if not isinstance(doc.get("assignments"), list):
        raise Refused(503, "assignments.json could not be read whole. Nothing was written.")
    return [a for a in doc["assignments"] if isinstance(a, dict)]


def _write(vsb_id: str, rows: List[Dict[str, Any]]) -> None:
    from agentic_core.config import atomic_write_json
    try:
        _path(vsb_id).parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(_path(vsb_id), {"assignments": rows})
    except Exception as e:                              # noqa: BLE001 - said, never silent
        raise Refused(503, f"assignments.json could not be written ({type(e).__name__}); nothing was changed.") from None


def _lock(vsb_id: str):
    from agentic_core.config import store_lock
    return store_lock(_path(vsb_id))


# ── seats ───────────────────────────────────────────────────────────────────────────────────────────────────────────

def seat_kind(vsb_id: str, here, seat: str) -> Optional[str]:
    """"person" when an appointed person holds the seat now, "ai" when the seat is a platform resource (an AI seat),
    None when the seat is none of the entity's rosters' or is vacant."""
    if seat == "owner":
        return "person" if here.owner_id else None
    if here.account_for_seat(seat):
        return "person"
    from agentic_core.api import people
    try:
        seats = people.seats_now(vsb_id, here.vsb or {}, {"owner": False, "account_id": None})
    except Exception:                                   # noqa: BLE001 - a store not read names no AI seat
        return None
    s = next((x for x in seats if x.get("seat_id") == seat), None)
    if s is None and here.vsb:
        #  G135 (FU-3254) - a role the entity's design has active or pooled that its people roster does not list (a
        #  centre, a unit, the BTO: no person can fill it there) is an AI seat: every active role does its duty
        from agentic_core.org import design as _d135
        rec = _d135.current(here.vsb) if _d135.designed(here.vsb) else None
        r = next((x for x in (rec or {}).get("roles") or [] if x.get("seat_id") == seat), None)
        return "ai" if r and r.get("state") in (_d135.ACTIVE, _d135.POOLED) else None
    return "ai" if s and (s.get("fill") or {}).get("kind") == "platform_resource" else None


def seat_kinds(vsb_id: str, here) -> Dict[str, Optional[str]]:
    """G135 - seat_kind for every seat at once (one read of the seats and the design): {seat_id: "person" | "ai" |
    None}, "owner" included. The same answers as seat_kind, read once for a list of duties."""
    from agentic_core.api import people
    out: Dict[str, Optional[str]] = {"owner": "person" if here.owner_id else None}
    try:
        seats = people.seats_now(vsb_id, here.vsb or {}, {"owner": False, "account_id": None})
    except Exception:                                   # noqa: BLE001 - a store not read names no AI seat
        seats = []
    for s in seats:
        out[s["seat_id"]] = "ai" if (s.get("fill") or {}).get("kind") == "platform_resource" else None
    if here.vsb:
        from agentic_core.org import design as _d135
        rec = _d135.current(here.vsb) if _d135.designed(here.vsb) else None
        for r in (rec or {}).get("roles") or []:
            if r.get("seat_id") not in out:
                out[r["seat_id"]] = "ai" if r.get("state") in (_d135.ACTIVE, _d135.POOLED) else None
    return _KindsNow(out, here)


class _KindsNow(dict):
    """seat_kinds' answer: a person who holds a seat now is read at the lookup (here.account_for_seat), as seat_kind."""

    def __init__(self, d, here):
        super().__init__(d)
        self._here = here

    def get(self, seat, default=None):
        if seat != "owner" and self._here.account_for_seat(seat):
            return "person"
        return super().get(seat, default)


def _readers(a: Dict[str, Any], here) -> set:
    out = {here.owner_id, a.get("created_by")}
    for key in ("responsible_seat", "review_seat"):
        acc = here.account_for_seat(a.get(key) or "")
        if acc:
            out.add(acc)
    return {x for x in out if x} & set(here.ids)


def find(vsb_id: str, assignment_id: str, me: str, here) -> Dict[str, Any]:
    if not isinstance(assignment_id, str) or not _ID.match(assignment_id):
        raise NotYours()
    a = next((x for x in read_all(vsb_id) if x.get("assignment_id") == assignment_id), None)
    if a is None or me not in _readers(a, here):
        raise NotYours()
    return a


def mine(vsb_id: str, me: str, here) -> List[Dict[str, Any]]:
    return [a for a in read_all(vsb_id) if me in _readers(a, here)]


# ── what a reader is shown ──────────────────────────────────────────────────────────────────────────────────────────

def shown(a: Dict[str, Any], vsb_id: str, me: str, here) -> Dict[str, Any]:
    rows = {x.get("assignment_id"): x for x in read_all(vsb_id)}
    deps = []
    for d in a.get("dependencies") or []:
        x = rows.get(d)
        deps.append({"assignment_id": d, "state": x.get("state")} if x and me in _readers(x, here)
                    else {"assignment_id": None, "state": None, "title": NOT_A_DEPENDENCY})
    out = a.get("output") if isinstance(a.get("output"), dict) else None
    return {
        "assignment_id": a["assignment_id"], "commission_id": a.get("commission_id"), "kind": "organisation",
        "objective": a.get("objective"), "state": a.get("state"),
        "responsible": {"seat": a.get("responsible_seat"), "holder": a.get("holder"),
                        "label": (here.label(here.account_for_seat(a.get("responsible_seat") or ""))
                                  if a.get("holder") == "person" else f"AI seat {a.get('responsible_seat')}")},
        "authority": a.get("authority"), "resources": a.get("resources"),
        "expected_output": a.get("expected_output"), "acceptance_criterion": a.get("acceptance_criterion"),
        "human_review": {"seat": a.get("review_seat"),
                         "label": here.label(here.account_for_seat(a.get("review_seat") or ""))},
        "dependencies": deps, "evidence": a.get("evidence") or [], "uncertainty": a.get("uncertainty"),
        "due": a.get("due"), "from_meeting": a.get("from_meeting"),
        "output": ({"text": out.get("text"), "draft": bool(out.get("draft")),
                    "label": AI_DRAFT_LABEL if out.get("draft") else "handed in by the person responsible",
                    "by_label": "the organisation's AI" if out.get("draft") else here.label(out.get("by")),
                    "at": out.get("at")} if out else None),
        "checks": [{"met": c.get("met"), "note": c.get("note"), "by_label": here.label(c.get("by")), "at": c.get("at")}
                   for c in a.get("checks") or []],
        "failure": ({"error": a["failure"].get("error"), "at": a["failure"].get("at"),
                     "by_label": here.label(a["failure"].get("by"))} if isinstance(a.get("failure"), dict) else None),
        #  G110a (FU-3151) - a seat's run: its honest status read now, its draft's provenance, the Instrument Cell's
        #  check of it (kept; it moves nothing)
        "run": _run_status(a), "ic_check": a.get("ic_check"),
        #  G110b - where it came from: a seat's standing duty (the catalogue's) or an Agent Hub work-order
        "from_duty": a.get("from_duty"), "from_hub": a.get("from_hub"),
        "from_ivva": _ivva_now(a, vsb_id),              # G145 - the IVVA finding it answers, and whether it still stands
        "provenance": (out.get("provenance") if out else None),
        #  G112 (FU-3170) - the seat's run's outcomes kept on its commission, each saying whether it is independently
        #  verified (only IVVA's evidence at E2 or above makes it so)
        "outcomes": _outcomes(vsb_id, a),
        "you_review": here.account_for_seat(a.get("review_seat") or "") == me,
        "you_are_responsible": here.account_for_seat(a.get("responsible_seat") or "") == me,
    }


def _ivva_now(a: Dict[str, Any], vsb_id: str) -> Optional[Dict[str, Any]]:
    x = a.get("from_ivva") if isinstance(a.get("from_ivva"), dict) else None
    if x is None:
        return None
    from agentic_core.org import ivva_findings
    try:
        st = ivva_findings.state_of(vsb_id, x.get("key"))
    except Exception:                                   # noqa: BLE001 - said, never guessed
        st = None
    return {**{k: x.get(k) for k in ("key", "check", "row", "class", "owning_role")}, "finding": st or "not read",
            "closes_it": "only IVVA's later run of the check"}


def _outcomes(vsb_id: str, a: Dict[str, Any]) -> List[Dict[str, Any]]:
    if not isinstance(a.get("run"), dict):
        return []
    from agentic_core.org import learning
    try:
        return learning.of_assignment(vsb_id, a["assignment_id"])
    except Exception as e:                              # noqa: BLE001 - said, never guessed
        return [{"kind": None, "said": f"the outcomes could not be read ({type(e).__name__})"}]


def _run_status(a: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    from agentic_core.org import role_run
    return role_run.status(a)


def by_seat(vsb_id: str) -> Dict[str, Dict[str, int]]:
    """W2203's view: open (open or delivered) and overdue counted by seat, never by person."""
    today = time.strftime("%Y-%m-%d", time.gmtime())
    out: Dict[str, Dict[str, int]] = {}
    for a in read_all(vsb_id):
        if a.get("state") not in ("open", "delivered"):
            continue
        row = out.setdefault(str(a.get("responsible_seat")), {"open": 0, "overdue": 0})
        row["open"] += 1
        if a.get("due") and str(a["due"]) < today:
            row["overdue"] += 1
    return out


# ── the acts ────────────────────────────────────────────────────────────────────────────────────────────────────────

def _clean(text: Any, what: str, required: bool = True) -> str:
    t = " ".join(str(text or "").split())
    if required and not t:
        raise Refused(422, f"{what} is stated; nothing was written")
    if len(t) > TEXT_CAP:
        raise Refused(422, f"{what} is at most {TEXT_CAP} characters; nothing was written")
    return t


def _authority(vsb_id: str, me: str, here, cca_id: Optional[str], owner_word: Optional[str]) -> Dict[str, Any]:
    if cca_id:
        from agentic_core.api import change_control as cc
        rec = cc._load_change(str(cca_id)[:60])
        if not isinstance(rec, dict) or rec.get("vsb_id") != vsb_id or rec.get("status") != "approved":
            raise Refused(409, NO_AUTHORITY)
        #  review 2 (G17) - the tier the record is decided under is change_control's effective_tier (W464: the filed
        #  tier raised to its change type's floor, CRITICAL for a protected path), never the stamp read raw
        return {"kind": "cca", "cca_id": rec.get("cca_id") or cca_id, "tier": cc.effective_tier(rec),
                "status_when_recorded": rec.get("status"), "at": _now()}
    if me == here.owner_id and owner_word:
        return {"kind": "owner_word", "said": _clean(owner_word, "the owner's word"), "by": me, "at": _now()}
    raise Refused(409, NO_AUTHORITY)


def _build(vsb_id: str, me: str, here, *, objective: str, responsible_seat: str, expected_output: str,
           acceptance_criterion: str, review_seat: str, owner_word: Optional[str] = None,
           cca_id: Optional[str] = None, ic_spec_digest: Optional[str] = None, dependencies: List[str] = (),
           evidence: List[Dict[str, str]] = (), uncertainty: Optional[str] = None, due: Optional[str] = None,
           from_meeting: Optional[Dict[str, str]] = None, standing_duty: Optional[Dict[str, Any]] = None,
           from_hub: Optional[Dict[str, str]] = None, kinds: Optional[Dict[str, Any]] = None,
           from_ivva: Optional[Dict[str, Any]] = None, rows: Optional[List[Dict[str, Any]]] = None) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """create()'s checks and its record, its commission not yet proposed: (the assignment, propose()'s arguments).
    G135 (review 2): `kinds` - seat_kinds() read once for a batch (the same answers as seat_kind); `rows` - the
    entity's assignments read once."""
    objective = _clean(objective, "the objective")
    expected = _clean(expected_output, "the expected output")
    criterion = _clean(acceptance_criterion, "the acceptance criterion")
    kind_of = (lambda s: seat_kind(vsb_id, here, s)) if kinds is None else kinds.get
    holder = kind_of(responsible_seat)
    if holder is None:
        raise Refused(422, f"'{responsible_seat}' names no seat of this entity that someone or an AI holds now; "
                           "nothing was written")
    if kind_of(review_seat) != "person":
        raise Refused(422, "the human review is a seat a person holds now (never an AI's seat); nothing was written")
    if review_seat == responsible_seat:                 # G110a (FU-3153) - never the seat that does the work
        raise Refused(422, "the seat that reviews is not the seat responsible; nothing was written")
    if holder == "person" and here.account_for_seat(review_seat) == here.account_for_seat(responsible_seat):
        raise Refused(422, "the person who reviews is not the person responsible; nothing was written")
    if ic_spec_digest is not None and not _HEX.match(str(ic_spec_digest)):
        raise Refused(422, "ic_spec_digest is a sha256 in hex; nothing was written")
    if due is not None and not _DATE.match(str(due)):
        raise Refused(422, "due is a date, e.g. 2026-12-31; nothing was written")
    evidence = list(evidence)
    if len(evidence) > EVIDENCE_CAP or any(not isinstance(x, dict) or set(x) != {"kind", "id"}
                                           or x["kind"] not in LINK_KINDS or not str(x["id"]).strip()
                                           for x in evidence):
        raise Refused(422, f"evidence is at most {EVIDENCE_CAP} links {{kind, id}} with kind one of "
                           f"{', '.join(LINK_KINDS)}; nothing was written")
    if standing_duty is not None:
        #  G110b (P18.4) - the authority is the role's standing duty in the one catalogue, filed by the entity's owner by
        #  hand or on the Owner's switch; it authorises nothing by itself (a person opens the work)
        authority = {"kind": "standing_duty", "duty_key": standing_duty.get("duty_key"),
                     "period": standing_duty.get("period"), "filed_by": standing_duty.get("filed_by"),
                     "said": ("a standing duty of the seat's record in the catalogue (G107); a person opens its work, "
                              "by hand or by the standing order they gave in person"),
                     "at": _now()}
    elif from_ivva is not None:
        #  G145 (P18.4 clause 6) - an IVVA finding is its owning role's work (agentic_core/org/ivva_findings.py); it
        #  authorises nothing by itself, and the role that owns the finding never closes it
        authority = {"kind": "ivva_finding", "key": from_ivva.get("key"), "check": from_ivva.get("check"),
                     "filed_by": from_ivva.get("filed_by"), "at": _now(),
                     "said": "an IVVA finding given to the role that owns it; a person opens its work, and only IVVA's "
                             "later run of the check says it no longer stands"}
    else:
        authority = _authority(vsb_id, me, here, cca_id, owner_word)
    deps = list(dict.fromkeys(dependencies))
    known = {a.get("assignment_id") for a in (read_all(vsb_id) if rows is None else rows)} if deps else set()
    if len(deps) > DEPS_CAP or any(d not in known for d in deps):
        raise Refused(422, f"each dependency is an assignment of this entity (at most {DEPS_CAP}); nothing was written")
    aid = f"as-{uuid.uuid4().hex[:12]}"
    pk = dict(source_kind="organisation_assignment", source_ref={"entity": vsb_id, "assignment": aid},
              scope=vsb_id, need={"what": objective, "where": "organisation", "evidence": aid},
              criteria=[criterion], ic_spec_digest=ic_spec_digest, by_principal="a member",
              kind="organisation", opened_by=me,
              cca_id=authority.get("cca_id"), effective_tier=authority.get("tier"))
    a = {"assignment_id": aid, "commission_id": None, "objective": objective,
         "responsible_seat": responsible_seat, "holder": holder, "authority": authority,
         "resources": {"seat": responsible_seat, "ai_role": responsible_seat if holder == "ai" else None,
                       "ic_spec_digest": ic_spec_digest},
         "expected_output": expected, "acceptance_criterion": criterion, "review_seat": review_seat,
         "dependencies": deps, "evidence": [{"kind": x["kind"], "id": str(x["id"])[:120]} for x in evidence],
         "uncertainty": _clean(uncertainty, "the uncertainty", required=False) or NOT_STATED, "due": due,
         "from_meeting": from_meeting, "state": "open", "output": None, "checks": [], "failure": None,
         "created_by": me, "created_at": _now(),
         **({"from_duty": dict(standing_duty)} if standing_duty is not None else {}),
         **({"from_hub": dict(from_hub)} if from_hub is not None else {}),
         **({"from_ivva": dict(from_ivva)} if from_ivva is not None else {})}
    return a, pk


def create(vsb_id: str, me: str, here, *, objective: str, responsible_seat: str, expected_output: str,
           acceptance_criterion: str, review_seat: str, owner_word: Optional[str] = None,
           cca_id: Optional[str] = None, ic_spec_digest: Optional[str] = None, dependencies: List[str] = (),
           evidence: List[Dict[str, str]] = (), uncertainty: Optional[str] = None, due: Optional[str] = None,
           from_meeting: Optional[Dict[str, str]] = None, standing_duty: Optional[Dict[str, Any]] = None,
           from_hub: Optional[Dict[str, str]] = None, kinds: Optional[Dict[str, Any]] = None,
           from_ivva: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """A member makes an assignment (see the module's words); its commission is proposed in the one store.
    G110b: `standing_duty` - a seat's recurring duty from the catalogue (agentic_core/org/role_duties.py), its authority
    the catalogue's record and who filed it; `from_hub` - the Agent Hub work-order it was filed from (a link only)."""
    from agentic_core.api import commissions as cm
    a, pk = _build(vsb_id, me, here, objective=objective, responsible_seat=responsible_seat,
                   expected_output=expected_output, acceptance_criterion=acceptance_criterion, review_seat=review_seat,
                   owner_word=owner_word, cca_id=cca_id, ic_spec_digest=ic_spec_digest, dependencies=dependencies,
                   evidence=evidence, uncertainty=uncertainty, due=due, from_meeting=from_meeting,
                   standing_duty=standing_duty, from_hub=from_hub, kinds=kinds, from_ivva=from_ivva)
    aid, holder = a["assignment_id"], a["holder"]
    try:
        com = cm.propose(**pk)
    except cm.Refused as e:
        raise Refused(409, e.said) from None
    a["commission_id"] = com["id"]
    with _lock(vsb_id):
        rows = read_all(vsb_id)
        if standing_duty is not None and _filed_already(rows, standing_duty):
            raise Refused(409, "this duty was filed for this period already; nothing was written")
        if from_hub is not None and any((x.get("from_hub") or {}).get("handoff_id") == from_hub.get("handoff_id")
                                        for x in rows if isinstance(x.get("from_hub"), dict)):
            raise Refused(409, "this work-order was filed as an assignment already; nothing was written")
        rows.append(a)
        _write(vsb_id, rows)
    _log.info("org assignments: made %s/%s", vsb_id, aid)
    holder_acc = here.account_for_seat(responsible_seat) if holder == "person" else None
    if holder_acc and holder_acc != me:
        from agentic_core import notifications
        try:
            notifications.emit(holder_acc, "assigned_to_your_seat",
                               {"entity": str((here.vsb or {}).get("name") or vsb_id)[:80], "title": objective[:120]},
                               f"/vsb?entity={vsb_id}")
        except notifications.Refused:
            pass
    return a


def _filed_already(rows: List[Dict[str, Any]], standing_duty: Dict[str, Any]) -> bool:
    return any(isinstance(x.get("from_duty"), dict) and x["from_duty"].get("duty_key") == standing_duty.get("duty_key")
               and x["from_duty"].get("period") == standing_duty.get("period") for x in rows)


def create_duties(vsb_id: str, me: str, here, specs: List[Dict[str, Any]], kinds: Optional[Dict[str, Any]] = None,
                  rows: Optional[List[Dict[str, Any]]] = None) -> List[Any]:
    """G135 (review 2) - several standing duties of ONE entity filed in one pass: each checked exactly as create()
    checks it (`kinds` and `rows` read once for all of them), their commissions proposed with one read and one write of
    the commission store (commissions.propose_many), the assignments written with one read and one write under the
    entity's lock (a duty already filed for its period refused there, as create() refuses it). Returns, in order,
    each assignment or the Refused that stopped it (nothing of that one written). A standing duty's holder is an AI
    seat, so no person is notified (as create())."""
    from agentic_core.api import commissions as cm
    out: List[Any] = [None] * len(specs)
    built = []
    for i, spec in enumerate(specs):
        if not isinstance(spec.get("standing_duty"), dict):
            out[i] = Refused(422, "only a standing duty is filed in a batch; nothing was written")
            continue
        try:
            a, pk = _build(vsb_id, me, here, kinds=kinds, rows=rows, **spec)
        except Refused as e:
            out[i] = e
            continue
        if a["holder"] != "ai":
            out[i] = Refused(422, "a standing duty filed in a batch is an AI seat's (a person does their own work); "
                                  "nothing was written")
            continue
        built.append((i, a, pk))
    coms = cm.propose_many([pk for _i, _a, pk in built]) if built else []
    ready = []
    for (i, a, _pk), com in zip(built, coms):
        if isinstance(com, dict):
            a["commission_id"] = com["id"]
            ready.append((i, a))
        else:
            out[i] = Refused(409, getattr(com, "said", None) or str(com))
    if ready:
        with _lock(vsb_id):
            now_rows = read_all(vsb_id)
            for i, a in ready:
                if _filed_already(now_rows, a["from_duty"]):
                    out[i] = Refused(409, "this duty was filed for this period already; nothing was written")
                    continue
                now_rows.append(a)
                out[i] = a
            if any(isinstance(out[i], dict) for i, _a in ready):
                _write(vsb_id, now_rows)
        for i, a in ready:
            if isinstance(out[i], dict):
                _log.info("org assignments: made %s/%s", vsb_id, a["assignment_id"])
    return out


@contextlib.contextmanager
def _seated(vsb_id: str, here):
    """G193 (FU-3580) - the entity's members read again under the locks a seat and an account end under, for an act that rests on who
    holds a seat; the platform's own roster has no seat a person holds here, so its members are taken as given."""
    from agentic_core.api import people
    from agentic_core.auth import core
    from agentic_core.config import store_lock
    from agentic_core.org import comms
    with store_lock(core._USER_STORE), store_lock(people._seats_path()):
        yield comms.Here(vsb_id) if type(here) is comms.Here else here


def _change(vsb_id: str, assignment_id: str, me: str, here, act, seats: bool = False) -> Dict[str, Any]:
    with _lock(vsb_id), (_seated(vsb_id, here) if seats else contextlib.nullcontext(here)) as here:
        rows = read_all(vsb_id)
        a = next((x for x in rows if x.get("assignment_id") == assignment_id), None)
        if a is None or me not in _readers(a, here):
            raise NotYours()
        act(a, here) if seats else act(a)
        _write(vsb_id, rows)
    return a


def deliver(vsb_id: str, assignment_id: str, me: str, here, text: str) -> Dict[str, Any]:
    """The person who holds the responsible seat hands in the output (a person's seat only)."""
    text = str(text or "").strip()
    if not text or len(text) > OUTPUT_CAP:
        raise Refused(422, f"the output is 1 to {OUTPUT_CAP} characters; nothing was written")

    def act(a):
        if a.get("state") not in ("open",):
            raise Refused(409, CLOSED.format(state=a.get("state")))
        if a.get("holder") != "person":
            raise Refused(409, PERSON_SEAT_ONLY)
        if here.account_for_seat(a.get("responsible_seat") or "") != me:
            raise Refused(403, NOT_RESPONSIBLE)
        a["output"] = {"text": text, "by": me, "at": _now(), "draft": False}
        a["state"] = "delivered"
    return _change(vsb_id, assignment_id, me, here, act)


async def ai_draft(vsb_id: str, assignment_id: str, me: str, here) -> Dict[str, Any]:
    """An AI seat's output: the organisation's AI drafts it from the assignment's own words only, labelled a draft."""
    from agentic_core.ai import forecast_rule as _fr3037
    from agentic_core.org import envelope
    a = find(vsb_id, assignment_id, me, here)
    if a.get("holder") != "ai":
        raise Refused(409, AI_SEAT_ONLY)
    if a.get("state") != "open":
        raise Refused(409, CLOSED.format(state=a.get("state")))
    items = [({"assignment_id": assignment_id, "field": k}, str(a.get(k) or ""))
             for k in ("objective", "expected_output", "acceptance_criterion")]
    env = envelope.make(scope={"vsb_id": vsb_id, "assignment_id": assignment_id},
                        sender={"kind": "person", "label": here.label(me)}, audience=["the assignment's readers"],
                        purpose="an AI seat's output, as a draft", task="draft the expected output",
                        provenance=[ids for ids, _ in items], classification=None, requested_action="draft")
    try:
        #  user_text None: the task is the module's own sentence; the person typed nothing at this call
        #  G149 (FU-3037) - but the assignment's words are the ask, so the forecast-figure rule reads them at the gateway
        with _fr3037.asking(*(words for _ids, words in items)):
            got = await envelope.ask(vsb_id=vsb_id, task="Draft the expected output of this assignment.", items=items,
                                     label=AI_DRAFT_LABEL, env=env, user_text=None)
    except envelope.Refused as e:
        raise Refused(e.status, e.detail) from None
    if got["withheld"] or not got["text"].strip():
        raise Refused(409, got["withheld"] or "the organisation's AI drafted nothing; nothing was written")

    def act(x):
        if x.get("state") != "open":
            raise Refused(409, CLOSED.format(state=x.get("state")))
        x["output"] = {"text": got["text"][:OUTPUT_CAP], "by": None, "asked_by": me, "at": _now(), "draft": True,
                       "call": got["call"], "read": got["read"]}
        x["state"] = "delivered"
    return _change(vsb_id, assignment_id, me, here, act)


def check_refusal(a: Dict[str, Any], me: str, here) -> Optional[Refused]:
    """Why this person may not check this delivered assignment, or None. check() raises it, and the one list of what
    waits on a person (agentic_core/api/_waiting_people.py) lists a check only to whoever this lets make it."""
    if here.account_for_seat(a.get("review_seat") or "") != me:
        return Refused(403, NOT_REVIEWER)
    if (a.get("output") or {}).get("by") == me:
        return Refused(403, "The person who handed in the output does not check it. Nothing was written.")
    out = a.get("output") or {}
    if out.get("seat") and (out["seat"] == a.get("review_seat")
                            or (out.get("provenance") or {}).get("as") == me):
        return Refused(403, "The seat that did the work, or the identity it ran as, does not check it. Nothing was "
                            "written.")
    #  G145 (P18.4 clause 6) - an IVVA finding's remedy is never checked by whoever holds the role that owns it, a
    #  person put in that seat since included; and accepting the remedy closes no finding (ivva_findings.py)
    if isinstance(a.get("from_ivva"), dict) and here.account_for_seat(a["from_ivva"].get("owning_role") or "") == me:
        from agentic_core.org import ivva_findings as _if145
        return Refused(403, _if145.CLOSE_REFUSED)
    #  G110b (P18.4) - never its maker: the person who holds the seat that did the work does not check it either
    if a.get("holder") == "ai" and here.account_for_seat(a.get("responsible_seat") or "") == me:
        return Refused(403, "The seat that did the work does not check it. Nothing was written.")
    #  G110b - a standing duty is accepted or returned by the review seat its catalogue record names, read now
    duty = a.get("from_duty") if isinstance(a.get("from_duty"), dict) else None
    if duty:
        from agentic_core.org import role_duties as _rd110
        named = _rd110.review_seat_now(duty)
        #  G145 - or the organisation's owner, standing in for that seat where no person held it (review_for)
        if named is None or named == a.get("responsible_seat") or (
                named != a.get("review_seat")
                and not (a.get("review_seat") == "owner" and duty.get("review_for") == named)):
            return Refused(409, "The review seat this duty's catalogue record names now is not this assignment's, "
                                "so it is not checked here. Nothing was written.")
    return None


def check(vsb_id: str, assignment_id: str, me: str, here, user: Any, met: bool, note: str) -> Dict[str, Any]:
    """The named reviewer's check against the stated criterion, recorded: met accepts it; not met sends it back to
    open (the check kept). Never an AI's."""
    from agentic_core.org.meetings import is_ai
    if is_ai(user):
        raise Refused(403, AI_NEVER)
    #  G110a (P18.4; FU-3153) - never a machine, a loop principal or a service identity, nor a check made while a job
    #  runs as one: acceptance is a person's (agentic_core/org/role_run.py)
    from agentic_core.auth import entity_service as _es110
    from agentic_core.org import design as _dz110
    if _dz110.is_machine(user) or _es110.refusal(user):
        raise Refused(403, AI_NEVER)
    note = _clean(note, "the check's note against the criterion")

    def act(a, here):
        if a.get("state") != "delivered":
            raise Refused(409, CLOSED.format(state=a.get("state")) if a.get("state") in ("accepted", "failed")
                          else "There is no output to check yet. Nothing was written.")
        no = check_refusal(a, me, here)                  # G155 (FU-3444) - one rule: this act's and the waiting list's
        if no is not None:
            raise no
        a.setdefault("checks", []).append({"met": bool(met), "note": note, "by": me, "at": _now(),
                                           "criterion": a.get("acceptance_criterion")})
        a["state"] = "accepted" if met else "open"
    done = _change(vsb_id, assignment_id, me, here, act, seats=True)
    #  G112 (P18.6; FU-3170, FU-3174) - a seat's draft accepted or sent back is an outcome on its commission, and a
    #  reason for sending it back is kept as the entity's lesson for that seat (agentic_core/org/learning.py)
    from agentic_core.org import learning as _l112
    _l112.on_check(vsb_id, done, me, bool(met), note)
    return done


def fail(vsb_id: str, assignment_id: str, me: str, here, error: str) -> Dict[str, Any]:
    """An execution that failed is recorded as failed, with its error, by the person responsible or the reviewer."""
    error = _clean(error, "the error")

    def act(a):
        if a.get("state") not in ("open", "delivered"):
            raise Refused(409, CLOSED.format(state=a.get("state")))
        if me not in {here.account_for_seat(a.get("review_seat") or ""),
                      here.account_for_seat(a.get("responsible_seat") or "")} - {None}:
            raise Refused(403, "Only the person responsible or the named reviewer records a failure. Nothing was "
                               "written.")
        a["failure"] = {"error": error, "by": me, "at": _now()}
        a["state"] = "failed"
    return _change(vsb_id, assignment_id, me, here, act)


def erase(account_id: str) -> int:
    """The person's account id taken out of every assignment (its maker, an output's author, a check's, a failure's)
    and the words they wrote blanked, the record kept."""
    from agentic_core.config import StoreUnavailable
    from agentic_core.org import comms
    if not account_id:
        return 0
    n = 0
    for ent in comms._entities_here():
        path = ent / "assignments.json"
        if not path.exists():
            continue
        vid = ent.name
        with _lock(vid):
            try:
                rows = read_all(vid)
            except Refused as e:
                raise StoreUnavailable(path, e.detail) from None
            k = 0
            for a in rows:
                if a.get("created_by") == account_id:
                    #  review 1 (G17) - the acceptance criterion is the maker's words too, and each check carries a
                    #  copy of it
                    a.update({"created_by": None, "objective": "[erased]", "expected_output": "[erased]",
                              "acceptance_criterion": "[erased]", "uncertainty": "[erased]"})
                    for c in a.get("checks") or []:
                        if isinstance(c, dict) and "criterion" in c:
                            c["criterion"] = "[erased]"
                    k += 1
                auth = a.get("authority") if isinstance(a.get("authority"), dict) else {}
                if auth.get("by") == account_id:
                    auth.update({"by": None, "said": "[erased]"})
                    k += 1
                #  G145 - who filed a duty or a finding by hand, and whose click or standing order opened the work
                for where, key in (("from_duty", "filed_by"), ("from_ivva", "filed_by"), ("authority", "filed_by"),
                                   ("run", "opened_by")):
                    x = a.get(where) if isinstance(a.get(where), dict) else {}
                    if x.get(key) == account_id:
                        x[key] = None
                        k += 1
                out = a.get("output") if isinstance(a.get("output"), dict) else {}
                for key in ("by", "asked_by"):
                    if out.get(key) == account_id:
                        out.update({key: None, **({"text": "[erased]"} if key == "by" else {})})
                        k += 1
                for c in a.get("checks") or []:
                    if isinstance(c, dict) and c.get("by") == account_id:
                        c.update({"by": None, "note": "[erased]"})
                        k += 1
                f = a.get("failure") if isinstance(a.get("failure"), dict) else {}
                if f.get("by") == account_id:
                    f.update({"by": None, "error": "[erased]"})    # review 1 (G17) - the error is their words
                    k += 1
            if k:
                _write(vid, rows)
            n += k
    return n
