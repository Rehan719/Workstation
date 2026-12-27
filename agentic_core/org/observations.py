"""THE AI CEO OBSERVES THE ORGANISATION IN COUNTS AND PROPOSES WORK; IT NEVER ACTS ON A PERSON (W2215, merged round G17
(R09); P9.13 clauses 1-5; seams 15 and 20).

Served by agentic_core/api/org.py (/api/v1/org/{vsb_id}/observations...) behind the organisation's channels' gate; the
observations are read by the entity's owner (the person who decides a proposal), and every other member is answered as
for an id that names nothing.

OBSERVATIONS (clause 1), counted at the read and kept nowhere: vacant seats; seats ending within N days (not measured:
no fill carries an end date while the Owner's question HQ2 is open); assignments blocked (open with a dependency not
yet accepted) or overdue; announcements whose acknowledgement is still awaited (a count of messages, never who); held
meetings with no adopted minutes; knowledge records past their review-by date. Each is a count and a sentence; no
person, no account and no record's words are named.
ITS INPUTS ARE THE FIELDS IN INPUTS, AND NOTHING ELSE (clause 4): each store's rows are read only through _only(),
which hands over the named fields; no message body, no note, no record's text, no private record and no per-person
metadata is read.
A PROPOSAL (clause 2): an observation with a count above zero may be filed, at the owner's word, as a P7.5 commission
of kind "organisation" (agentic_core/api/commissions.py propose, source "organisation_observation", the entity's
scope) for a person to decide. Nothing else changes.
IT NEVER ACTS ON A PERSON (clause 3): it never hires, dismisses, disciplines, suspends, ends a seat, fills a seat with a
person, changes pay, or makes an AI seat for itself; each is refused (FORBIDDEN). Filling a seat with a platform
resource is a Change Control change a person decides (RESOURCE_SEAT). It holds no writer of seats, pay or
membership: its only write is the commission's proposal (and, G112, its scheduled run's growth re-read files the
designer's proposals - agentic_core/org/learning.py growth - which apply nothing).
IT STOPS WITH THE LOOP (clause 5): while the one suspension record's "loop" scope is stopped
(agentic_core/organism/loop_stop.py), it observes and proposes nothing (STOPPED).
"""
from __future__ import annotations

import time
from typing import Any, Dict, Iterable, List

KINDS = ("vacant_seats", "seats_ending_soon", "assignments_blocked", "assignments_overdue",
         "announcements_unacknowledged", "meetings_without_minutes", "knowledge_past_review")
INPUTS = {
    "agentic_core/api/people.py seats_now": ("seat_id", "fill.kind"),
    "agentic_core/org/assignments.py read_all": ("assignment_id", "state", "due", "dependencies", "responsible_seat",
                                                 "holder"),
    #  G112 (FU-3171) - the seats' run outcomes kept on the entity's commissions (agentic_core/org/learning.py)
    "agentic_core/org/learning.py by_seat": ("run_outcomes: kind, seat_id, at", "independent (verified or not)"),
    "agentic_core/org/design.py pending": ("the latent roles a re-read would propose (seat ids)",),
    "agentic_core/org/comms.py read_channels": ("channel_id", "kind"),
    "agentic_core/org/comms.py read_messages": ("needs_ack", "acks (counted)", "tombstone"),
    "agentic_core/org/meetings.py _read": ("state", "minutes (present or not)"),
    "agentic_core/org/knowledge.py _read": ("state", "review_by", "scope (one kept for a channel the owner does not "
                                            "read is not counted)"),
}
SENTENCES = {
    "vacant_seats": "{n} seat(s) are vacant",
    "seats_ending_soon": "not measured: no seat carries an end date while the Owner's question HQ2 is open",
    "assignments_blocked": "{n} open assignment(s) wait on a dependency not yet accepted",
    "assignments_overdue": "{n} open assignment(s) are past their due date",
    "announcements_unacknowledged": "{n} announcement(s) still await an acknowledgement asked for",
    "meetings_without_minutes": "{n} held meeting(s) have no adopted minutes",
    "knowledge_past_review": "{n} knowledge record(s) are past their review-by date",
}
PROPOSALS = {
    "vacant_seats": "Decide how the vacant seats are filled or left vacant",
    "assignments_blocked": "Look at the assignments waiting on a dependency",
    "assignments_overdue": "Look at the assignments past their due date",
    "announcements_unacknowledged": "Look at the announcements still awaiting acknowledgement",
    "meetings_without_minutes": "Ask the note-takers of held meetings for minutes to adopt",
    "knowledge_past_review": "Review the knowledge records past their review-by date",
}
AI_CEO = "the AI CEO (observations, counts only)"
FORBIDDEN = {
    "hire": "hires anyone", "dismiss": "dismisses anyone", "discipline": "disciplines anyone",
    "suspend": "suspends anyone", "end_seat": "ends a seat", "fill_seat_with_person": "fills a seat with a person",
    "change_pay": "changes pay", "create_ai_seat_for_itself": "makes an AI seat for itself",
}
FORBIDDEN_SAID = ("The AI CEO never {what}: it observes the organisation in counts and proposes work for a person to "
                  "decide. Nothing was done.")
RESOURCE_SEAT = ("Filling a seat with a platform resource is a Change Control change that a person decides; the AI CEO "
                 "only proposes it. Nothing was done.")
STOPPED = "The loop is stopped (the Owner's suspension record), so the AI CEO observes and proposes nothing."
NOTHING_TO_PROPOSE = "This observation counts nothing now, so there is nothing to propose. Nothing was filed."
NOT_MEASURED = "not measured"


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def _only(row: Any, keys: Iterable[str]) -> Dict[str, Any]:
    """The named fields of a row, and nothing else of it is read."""
    if not isinstance(row, dict):
        return {}
    return {k: row.get(k) for k in keys}


def _stopped() -> bool:
    from agentic_core.organism import loop_stop
    try:
        return bool(loop_stop.stopped())
    except Exception:                                   # noqa: BLE001 - a record not read stops it (fail closed)
        return True


def observe(vsb_id: str, here, today: str = "") -> Dict[str, Any]:
    from agentic_core.api import people
    from agentic_core.org import assignments, comms, knowledge, meetings
    if _stopped():
        raise Refused(423, STOPPED)
    day = today or time.strftime("%Y-%m-%d", time.gmtime())
    counts: Dict[str, Any] = {}
    seats = people.seats_now(vsb_id, here.vsb or {}, {"owner": False, "account_id": None})
    counts["vacant_seats"] = sum(1 for s in seats if _only(_only(s, ("fill",))["fill"], ("kind",))["kind"] == "none")
    counts["seats_ending_soon"] = NOT_MEASURED
    rows = [_only(a, ("assignment_id", "state", "due", "dependencies", "responsible_seat", "holder"))
            for a in assignments.read_all(vsb_id)]
    state = {a["assignment_id"]: a["state"] for a in rows}
    live = [a for a in rows if a["state"] in ("open", "delivered")]
    counts["assignments_blocked"] = sum(1 for a in live if any(state.get(d) != "accepted"
                                                                for d in a["dependencies"] or []))
    counts["assignments_overdue"] = sum(1 for a in live if a["due"] and str(a["due"]) < day)
    waiting = 0
    for c in comms.read_channels(vsb_id):
        ch = _only(c, ("channel_id", "kind"))
        if ch["kind"] != "announcements":
            continue
        n_readers = len(comms.readers({"kind": "announcements"}, here))
        for m in comms.read_messages(vsb_id, ch["channel_id"])["messages"]:
            x = _only(m, ("needs_ack", "acks", "tombstone"))
            if x["needs_ack"] and not x["tombstone"] and len(x["acks"] or []) < max(n_readers - 1, 0):
                waiting += 1
    counts["announcements_unacknowledged"] = waiting
    counts["meetings_without_minutes"] = sum(
        1 for m in meetings._read(vsb_id)["meetings"]
        for x in [_only(m, ("state", "minutes"))] if x["state"] == "held" and not x["minutes"])
    counts["knowledge_past_review"] = sum(
        1 for r in knowledge._read(vsb_id)["records"]
        if not knowledge.of_an_unread_channel(r, vsb_id, here.owner_id, here)       # review 1 of G164
        for x in [_only(r, ("state", "review_by"))] if x["state"] == "active" and str(x["review_by"] or "9999") < day)
    return {"vsb_id": vsb_id, "by": AI_CEO, "at": day,
            "observations": [{"kind": k, "count": counts[k],
                              "said": SENTENCES[k].format(n=counts[k]) if isinstance(counts[k], int) else SENTENCES[k],
                              "may_propose": isinstance(counts[k], int) and counts[k] > 0 and k in PROPOSALS}
                             for k in KINDS],
            "inputs": {k: list(v) for k, v in INPUTS.items()},
            "roles": roles(vsb_id, here, rows, day),
            "scorecard": _card(vsb_id, day),            # G145 (FU-3175 (a)): the work, never the person
            "scheduled": latest_scheduled(vsb_id),
            "never": sorted(FORBIDDEN.values())}


#  G112 (P18.6; FU-3171, placeholder) - THE AI CEO'S ROLE OBSERVATIONS: counts by SEAT, never by person - each AI
#  seat's duties overdue, and over the window its work sent back, failed, accepted and not independently verified
#  (agentic_core/org/learning.py by_seat: the outcomes kept on the entity's commissions), and the latent roles whose
#  condition a re-read finds met (agentic_core/org/design.py pending). It proposes a role change only through G109's
#  re-read (learning.role_findings), and applies none: the owner applies a proposal with a person's Change Control
#  decision (design.act). FORBIDDEN above stands: no seat is ended, filled or changed here.
ROLE_SAID = ("seat {seat}: {overdue} overdue; over the last {days} days {returned} sent back, {failed} failed, "
             "{accepted} accepted ({unverified} of them not independently verified)")
ROLES_UNREAD = "not read: the seats' outcomes could not be read ({why}); nothing was written"


def _card(vsb_id: str, day: str) -> Dict[str, Any]:
    from agentic_core.org import learning
    try:
        return learning.scorecard(vsb_id, day)
    except Exception as e:                              # noqa: BLE001 - said, never guessed
        return {"seats": [], "said": ROLES_UNREAD.format(why=type(e).__name__)}


def roles(vsb_id: str, here, rows: List[Dict[str, Any]], day: str) -> Dict[str, Any]:
    from agentic_core.org import design, learning
    seats: Dict[str, Dict[str, int]] = {}
    for a in rows:
        if a["holder"] != "ai":
            continue
        r = seats.setdefault(str(a["responsible_seat"]), {"overdue": 0})
        if a["state"] in ("open", "delivered") and a["due"] and str(a["due"]) < day:
            r["overdue"] += 1
    try:
        out = learning.by_seat(vsb_id, learning.WINDOW_DAYS, day)
        latent = design.pending(here.vsb or {}) if design.designed(here.vsb) else []
    except Exception as e:                              # noqa: BLE001 - said, never guessed
        return {"by_seat": [], "said": ROLES_UNREAD.format(why=type(e).__name__), "by": AI_CEO}
    for seat, n in out.items():
        seats.setdefault(seat, {"overdue": 0}).update(n)
    by = []
    for seat in sorted(seats):
        n = {"overdue": 0, "delivered": 0, "accepted": 0, "returned": 0, "failed": 0,
             "not_independently_verified": 0, **seats[seat]}
        by.append({"seat_id": seat, **n, "said": ROLE_SAID.format(
            seat=seat, overdue=n["overdue"], days=learning.WINDOW_DAYS, returned=n["returned"], failed=n["failed"],
            accepted=n["accepted"], unverified=n["not_independently_verified"])})
    return {"by_seat": by, "window_days": learning.WINDOW_DAYS, "latent_condition_met": len(latent),
            "latent_condition_met_seats": latent, "by": AI_CEO,
            "proposes": "a role change only through the designer's re-read; a person decides and the owner applies it"}


#  FU-2717 (merged round G59; P9.13, consolidated 4 Dec: the AI CEO's observations are scheduled through the one job
#  store, P7.7) - THE JOB KIND organisation_observation (agentic_core/organism/jobs.py; its switch the Owner's, off by
#  default) runs observe() for each entity, once a UK day, and STOPS WITH THE LOOP: the one suspension record is read
#  before each entity, and a stop ends the run there. IT FILES NO OBSERVATION BY ITSELF: a proposal stays the owner's word
#  (propose(), at the owner's route). Its result is counts by entity and kind (the job's own record), never a person.
JOB_KIND = "organisation_observation"


def _entities() -> List[str]:
    from agentic_core.api import vsb as _vsb
    return [p.stem for p in sorted(_vsb._VSB_STORE.glob("*.json"))]


def scheduled(check: Any = None) -> str:
    """The job's one run: observe() for each entity, the loop's stop read before each; nothing filed."""
    import json as _json
    from agentic_core.org import comms
    out: Dict[str, Dict[str, Any]] = {}
    proposed: Dict[str, Any] = {"filed": 0, "where": "the design store's proposals; nothing applied"}
    for vid in _entities():
        if _stopped():
            from agentic_core.organism import jobs
            raise jobs.JobStopped(STOPPED)
        if check is not None:
            check()
        try:
            got = observe(vid, comms.Here(vid))
        except Exception as e:                          # noqa: BLE001 - an entity not read is said, never skipped
            out[vid] = {"unread": type(e).__name__}
            continue
        out[vid] = {o["kind"]: o["count"] for o in got["observations"] if isinstance(o["count"], int)}
        #  G112 (FU-3172) - the growth re-read on this run: G109's re-read with the role findings, proposals only
        #  (the design store's, each proposed as a commission a person decides, G145; nothing is applied)
        try:
            from agentic_core.org import learning as _l112
            proposed["filed"] += _l112.growth(vid)
        except Exception as e:                          # noqa: BLE001 - said in the result, never skipped silently
            out[vid]["re_read"] = f"not re-read ({type(e).__name__})"
        try:
            keep_scheduled(vid, out[vid])               # FU-2945 (G71): kept in the entity's own store, counts only
        except Exception as e:                          # noqa: BLE001 - a reading not kept is said in the result
            out[vid]["kept"] = f"not kept ({type(e).__name__})"
    #  G135 (FU-3253) - Workstation's own organisation: its seats' outcomes read, a roster change PROPOSED (never
    #  applied: the Owner applies it with a person's Change Control record); its own records only
    if _stopped():
        from agentic_core.organism import jobs
        raise jobs.JobStopped(STOPPED)
    try:
        from agentic_core.org import platform_org as _po135
        n = len(_po135.propose())
        proposed["filed"] += n
        proposed["workstation"] = n
    except Exception as e:                              # noqa: BLE001 - said in the result, never skipped silently
        proposed["workstation"] = f"not re-read ({type(e).__name__})"
    return _json.dumps({"observed": out, "filed": 0, "proposed": proposed}, sort_keys=True)[:2000]


#  FU-2945 (merged round G71; P9.13) - THE LATEST SCHEDULED READING IS KEPT PER ENTITY, in the entity's own
#  organisation store (org/{vsb_id}/observations.json: counts by kind and when, never a person, an account or a
#  record's words), written whole under its lock by the scheduled run only, and shown to the entity's owner beside the
#  reading made now, dated (observe()'s "scheduled"). Another member is answered by the route as for an id that names
#  nothing; one entity's reading is never kept in, or read from, another's store.
SCHEDULED_NONE = "No scheduled reading has been kept for this entity yet."
SCHEDULED_SAID = "The latest scheduled reading, taken {at} (UTC); the counts above are read now."


def _kept_path(vsb_id: str):
    import pathlib
    from agentic_core.config import data_path
    return pathlib.Path(data_path("org", vsb_id, "observations.json"))


def keep_scheduled(vsb_id: str, counts: Dict[str, Any]) -> Dict[str, Any]:
    """The scheduled run's counts for one entity kept as its latest reading (replacing the one before)."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    path = _kept_path(vsb_id)
    row = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "by": AI_CEO,
           "counts": {k: int(counts[k]) for k in KINDS if isinstance(counts.get(k), int)
                      and not isinstance(counts.get(k), bool)}}
    with store_lock(path):
        doc = read_json_strict(path, dict, expect=dict)        # an unreadable store is refused, never overwritten
        doc["latest_scheduled"] = row
        atomic_write_json(path, doc)
    return row


def latest_scheduled(vsb_id: str) -> Dict[str, Any]:
    """The kept reading as shown to the owner: dated, counts only; or said absent."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        row = read_json_strict(_kept_path(vsb_id), dict, expect=dict).get("latest_scheduled")
    except StoreUnavailable as e:
        return {"kept": False, "said": f"The kept reading could not be read ({e.problem}); nothing was written."}
    if not isinstance(row, dict) or not isinstance(row.get("counts"), dict):
        return {"kept": False, "said": SCHEDULED_NONE}
    return {"kept": True, "at": row.get("at"), "by": row.get("by"),
            "counts": {k: row["counts"][k] for k in KINDS if isinstance(row["counts"].get(k), int)},
            "said": SCHEDULED_SAID.format(at=row.get("at"))}


def scheduled_due() -> bool:
    """Once a UK day: no organisation_observation job ended done this UK day."""
    from agentic_core.ops import alerts
    from agentic_core.organism import jobs
    today = alerts.uk_day(time.time())
    for j in jobs.fold(jobs.read_rows()).values():
        if j.get("kind") == JOB_KIND and j.get("state") == "done" and j.get("ended_at"):
            if alerts.uk_day(jobs.instant(j["ended_at"]).timestamp()) == today:
                return False
    return True


def propose(vsb_id: str, here, me: str, kind: str) -> Dict[str, Any]:
    """An observation filed as a commission of kind "organisation" for a person to decide; nothing else changes."""
    from agentic_core.api import commissions as cm
    if kind not in PROPOSALS:
        raise Refused(422, f"kind is one of {', '.join(PROPOSALS)}; nothing was filed")
    seen = {o["kind"]: o for o in observe(vsb_id, here)["observations"]}
    o = seen[kind]
    if not o["may_propose"]:
        raise Refused(409, NOTHING_TO_PROPOSE)
    try:
        c = cm.propose(source_kind="organisation_observation", source_ref={"entity": vsb_id, "observation": kind},
                       scope=vsb_id, need={"what": PROPOSALS[kind], "where": "organisation",
                                           "evidence": {"observation": kind, "count": o["count"], "said": o["said"]}},
                       criteria=[], by_principal=AI_CEO, kind="organisation", opened_by=me)
    except cm.Refused as e:
        raise Refused(409, e.said) from None
    return {"commission_id": c["id"], "state": c["state"], "kind": c.get("kind"), "what": PROPOSALS[kind],
            "for": "a person to decide"}


def refuse(act: str) -> None:
    """Every act on a person, or of self-expansion, is refused; filling a seat with a resource is a person's decision."""
    if act in FORBIDDEN:
        raise Refused(403, FORBIDDEN_SAID.format(what=FORBIDDEN[act]))
    if act == "fill_seat_with_resource":
        raise Refused(409, RESOURCE_SEAT)
    raise Refused(422, f"The AI CEO observes and proposes; it does nothing else ({', '.join(KINDS)}). Nothing was "
                       "done.")


def kinds() -> List[str]:
    return list(KINDS)
