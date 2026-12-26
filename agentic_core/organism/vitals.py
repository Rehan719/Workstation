"""AN ENTITY'S VITAL SIGNS, READ FROM ITS OWN RECORDS; ITS SETPOINTS, STATED BY ITS OWNER (G117, P18.11; rows
FU-3190..FU-3193, placeholders).

WHY THIS FILE EXISTS. The outside mandate measured the seven biomimetic layers against real execution and asked that
no working subsystem be claimed because a module or a dashboard card exists. The layers' labels are honest already
(agentic_core/vbs/quality.py LAYER_STATE). What an entity did not have is a reading of ITSELF: how its own work is going,
from its own records, with the source of each figure beside it. This module is that reading. It is not a second health
system: it computes no composite, no score and no rank, it writes nothing to the organism status
(agentic_core/api/organism_status.py), the biobus, the heartbeat or self-healing, and it decides nothing.

THE RULE (W438's honesty rule, carried to an entity): a figure only where a record measured it. Each vital sign is
    {sign, assessable, value, measured_from, basis, setpoint, against_setpoint}
and where the entity's records hold nothing that measures it, `assessable` is False, `value` is None and the basis says
"not measured" with the reason. A recorded zero is a measurement (the records exist and none failed); an absence is
not. Nothing is defaulted, estimated, projected or carried in from another entity.

THE ENTITY'S OWN RECORDS, AND NO OTHER (entity isolation). Each source is read for this entity only:
    its assignments      agentic_core/org/assignments.py read_all(vsb_id): the entity's own store, org/{vsb_id}/...
    its commissions      agentic_core/api/commissions.py for_entity(vsb_id): commissions whose scope is this entity
    its jobs             agentic_core/organism/jobs.py, the job store's live rows, only the jobs whose commission is one
                         of this entity's commissions (G110a's seat runs and G110b's duties run through that one path)
    its errors           the failures recorded on its own assignments and its own jobs that ended failed or abandoned
    its standing duties  its own assignments that a role's standing duty filed, counted by outcome (never by who holds
                         the seat)
    its economy          agentic_core/economy/ledger.py: its own books (virtual WST, never real money), read only
    its screen           agentic_core/economy/living_vsbs.py: its own entry of the compliance history
    its tickets          agentic_core/support/tickets.py: the support tickets opened about it, counted by state; no asker
                         named
    its requests         agentic_core/customers/records.py: its customers' requests, counted by state; no customer named
A source that cannot be read whole makes its signs "not measured" with the reason; it never reads as zero.

SETPOINTS ARE STATED, NEVER INFERRED (FU-3191). Each sign's target range is a setpoint the entity's OWNER states (a
person, at their own session; a machine, a loop principal or a service identity never: agentic_core/org/design.py
is_machine), kept with who set it ("the entity's owner"; no name, no address) and when, in the entity's own store
org/{vsb_id}/vital_setpoints.json, read whole and written whole under its lock, its history kept. A sign with none says
"not set". A reading is compared with a stated setpoint (within, below, above) only when both exist; the comparison
moves nothing and triggers nothing.
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Tuple

NOT_SET = "not set"
NOT_MEASURED = "not measured"
SET_BY = "the entity's owner"
CLOSED = ("accepted", "failed")
OPEN = ("open", "delivered")
JOB_ENDED = ("done", "failed", "abandoned")
JOB_FAILED = ("failed", "abandoned")
COMMISSION_RESOLVED = ("verified", "failed", "deferred")

#  the vital signs, named once; each with what it reads and whether a setpoint range applies to it
SIGNS: Dict[str, Dict[str, Any]] = {
    "assignments_open": {"what": "the entity's assignments not yet closed (open or delivered)", "unit": "count"},
    "assignments_overdue": {"what": "open assignments past the due date they state", "unit": "count"},
    "assignment_acceptance_share": {"what": "of the entity's closed assignments, the share accepted by the named "
                                            "person (the rest failed)", "unit": "share"},
    "commissions_by_state": {"what": "the entity's commissions, counted by their state", "unit": "counts"},
    "commission_verified_share": {"what": "of the entity's resolved commissions, the share verified", "unit": "share"},
    "job_failure_share": {"what": "of the entity's jobs that ended, the share that ended failed or abandoned",
                          "unit": "share"},
    "errors_recorded": {"what": "failures recorded on the entity's assignments and its jobs that ended failed or "
                                "abandoned", "unit": "count"},
    #  G136b (FU-3210) - business development by stage (G108b's opportunities): the entity's commissions that carry a
    #  business-development block, counted by the step each is in (agentic_core/org/bd.py STEPS), read from the same
    #  commissions read above; no forecast, no value, no money
    "bd_opportunities_by_stage": {"what": "the entity's business-development opportunities, counted by the step each "
                                          "is in", "unit": "counts"},
    #  G147 (FU-3210) - the statement's other sources, each from the entity's own record: counts, a figure of its own books
    #  and its latest verdict; no person is counted, named or scored in any of them
    "role_duties_by_outcome": {"what": "the entity's assignments filed by a role's standing duty, counted by outcome",
                               "unit": "counts"},
    "economy_cycles_posted": {"what": "the economy cycles posted on the entity's own books (virtual, no real money)",
                              "unit": "count"},
    "economy_cash_virtual_wst": {"what": "the cash account of the entity's own books, in virtual WST (never real money)",
                                 "unit": "virtual WST"},
    "screen_latest": {"what": "the verdict of the entity's latest compliance screen", "unit": "verdict"},
    "tickets_by_state": {"what": "the support tickets opened about the entity, counted by state", "unit": "counts"},
    "requests_by_state": {"what": "the entity's customers' requests, counted by state", "unit": "counts"},
}
RANGED = tuple(k for k, v in SIGNS.items() if v["unit"] in ("count", "share", "virtual WST"))
NO_RANGE = {"counts": "no range applies to a count by state", "verdict": "no range applies to a verdict"}


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# ── the entity's own records ────────────────────────────────────────────────────────────────────────────────────────
def _assignments(vsb_id: str) -> Tuple[Optional[List[Dict[str, Any]]], Optional[str]]:
    try:
        from agentic_core.org import assignments
        return assignments.read_all(vsb_id), None
    except Exception as e:                                  # Refused(503) or a store this reader cannot read whole
        return None, f"the entity's assignments could not be read whole ({getattr(e, 'detail', type(e).__name__)})"


def _commissions(vsb_id: str) -> Tuple[Optional[List[Dict[str, Any]]], Optional[str]]:
    try:
        from agentic_core.api import commissions
        return [c for c in commissions.for_entity(vsb_id) if c.get("scope") == vsb_id], None
    except Exception as e:
        return None, f"the commission store could not be read whole ({getattr(e, 'detail', type(e).__name__)})"


def _jobs(commission_ids: set) -> Tuple[Optional[List[Dict[str, Any]]], Optional[str]]:
    try:
        from agentic_core.organism import jobs
        folded = jobs.fold(jobs.read_rows())
    except Exception as e:
        return None, f"the job store could not be read whole ({type(e).__name__})"
    return [j for j in folded.values() if j.get("commission_id") in commission_ids], None


def _books(vsb_id: str) -> Tuple[Optional[Dict[str, Any]], str]:
    """The entity's own books, read only: (cycles posted and the cash account, basis), or (None, why)."""
    try:
        from agentic_core.economy.ledger import VirtualLedger
        led = VirtualLedger(vsb_id)
        if led.load_error is not None:
            return None, "the entity's books could not be read whole"
        if not led.path.exists():
            return None, "the entity has no books yet: no economy cycle has been posted"
        st = led.statement()
        return {"cycles": st["cycles_posted"], "entries": st["entry_count"], "cash": led.chart_balances().get("cash")}, ""
    except Exception as e:
        return None, f"the entity's books could not be read whole ({type(e).__name__})"


def _screen(vsb_id: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """The entity's own entry of the compliance history ({} when it was never screened), or (None, why)."""
    try:
        from agentic_core.economy import living_vsbs
        got = living_vsbs._history().get(vsb_id)
    except Exception as e:
        return None, f"the compliance history could not be read whole ({type(e).__name__})"
    if got is not None and not isinstance(got, dict):      # review of G147: an entry that is no record is not "never screened"
        return None, "the entity's entry of the compliance history could not be read whole"
    return got or {}, None


def _tickets(vsb_id: str) -> Tuple[Optional[List[str]], Optional[str]]:
    """The state of each support ticket opened about this entity: the state only, never who asked or what."""
    try:
        from agentic_core.support import tickets
        return [tickets.state_of(t) for t in tickets.owned(None) if t.get("vsb_id") == vsb_id], None
    except Exception as e:
        return None, f"the support tickets could not be read whole ({type(e).__name__})"


def _requests(vsb_id: str) -> Tuple[Optional[List[str]], Optional[str]]:
    """The state of each request of this entity's customers: the state only, never whose or what."""
    try:
        from agentic_core.customers import records
        return [str(q.get("state")) for q in records.read(vsb_id)["requests"].values()], None
    except Exception as e:
        return None, f"the entity's customer requests could not be read whole ({type(e).__name__})"


def _tally(states: List[str]) -> Dict[str, int]:
    return {k: states.count(k) for k in sorted(set(states))}


def _sign(key: str, value: Any, measured_from: List[Dict[str, Any]], basis: str) -> Dict[str, Any]:
    assessable = value is not None
    return {"sign": key, "what": SIGNS[key]["what"], "unit": SIGNS[key]["unit"], "assessable": assessable,
            "value": value, "measured_from": measured_from,
            "basis": basis if assessable else f"{NOT_MEASURED}: {basis}"}


def _share(num: int, den: int) -> Optional[Dict[str, Any]]:
    return None if den == 0 else {"share": round(num / den, 4), "of": den, "count": num}


def readings(vsb_id: str) -> List[Dict[str, Any]]:
    """Each vital sign of one entity, from that entity's own records only. No setpoint applied here."""
    vid = str(vsb_id)
    out: List[Dict[str, Any]] = []
    rows, a_err = _assignments(vid)
    a_src = {"source": f"org/{vid}/assignments.json", "records": None if rows is None else len(rows)}
    if rows is None:
        for k in ("assignments_open", "assignments_overdue", "assignment_acceptance_share"):
            out.append(_sign(k, None, [a_src], a_err))
    else:
        today = time.strftime("%Y-%m-%d", time.gmtime())
        opened = [a for a in rows if a.get("state") in OPEN]
        out.append(_sign("assignments_open", len(opened) if rows else None, [a_src],
                         f"{len(opened)} of the entity's {len(rows)} assignment(s) are open or delivered"
                         if rows else "the entity has recorded no assignment"))
        dated = [a for a in opened if a.get("due")]
        overdue = sum(1 for a in dated if str(a["due"]) < today)
        out.append(_sign("assignments_overdue", overdue if dated else None, [a_src],
                         f"{overdue} of {len(dated)} open assignment(s) that state a due date are past it"
                         if dated else "no open assignment of the entity states a due date"))
        closed = [a for a in rows if a.get("state") in CLOSED]
        acc = sum(1 for a in closed if a.get("state") == "accepted")
        out.append(_sign("assignment_acceptance_share", _share(acc, len(closed)), [a_src],
                         f"{acc} of {len(closed)} closed assignment(s) accepted by the named person"
                         if closed else "no assignment of the entity has closed (accepted or failed)"))
    comms, c_err = _commissions(vid)
    c_src = {"source": f"commissions.json (scope {vid} only)", "records": None if comms is None else len(comms)}
    if comms is None:
        out.append(_sign("commissions_by_state", None, [c_src], c_err))
        out.append(_sign("commission_verified_share", None, [c_src], c_err))
    else:
        by: Dict[str, int] = {}
        for c in comms:
            by[str(c.get("state"))] = by.get(str(c.get("state")), 0) + 1
        out.append(_sign("commissions_by_state", dict(sorted(by.items())) if comms else None, [c_src],
                         f"the entity's {len(comms)} commission(s) by state" if comms
                         else "the entity has no commission"))
        res = [c for c in comms if c.get("state") in COMMISSION_RESOLVED]
        ver = sum(1 for c in res if c.get("state") == "verified")
        out.append(_sign("commission_verified_share", _share(ver, len(res)), [c_src],
                         f"{ver} of {len(res)} resolved commission(s) verified" if res
                         else "no commission of the entity is resolved (verified, failed or deferred)"))
    if comms is None:
        out.append(_sign("bd_opportunities_by_stage", None, [c_src], c_err))
    else:
        bd_by: Dict[str, int] = {}
        for c in comms:
            if isinstance(c.get("bd"), dict):
                st = str(c["bd"].get("step") or "no step recorded")
                bd_by[st] = bd_by.get(st, 0) + 1
        #  a recorded zero is a measurement: commissions recorded and none an opportunity reads {} (assessable)
        out.append(_sign("bd_opportunities_by_stage", dict(sorted(bd_by.items())) if comms else None, [c_src],
                         f"the entity's {sum(bd_by.values())} business-development opportunit(ies) by the step each "
                         "is in" if bd_by else (f"none of the entity's {len(comms)} commission(s) is a "
                                                "business-development opportunity" if comms else
                                                "the entity has no commission, so no opportunity is recorded")))
    js, j_err = (None, c_err or "the entity's commissions could not be read, so its jobs are not known") \
        if comms is None else _jobs({c.get("id") for c in comms})
    j_src = {"source": "jobs/jobs.jsonl (the live rows; only jobs of the entity's own commissions)",
             "records": None if js is None else len(js)}
    ended = [j for j in js or [] if j.get("state") in JOB_ENDED]
    jfail = [j for j in ended if j.get("state") in JOB_FAILED]
    out.append(_sign("job_failure_share", None if js is None else _share(len(jfail), len(ended)), [j_src],
                     j_err if js is None else
                     (f"{len(jfail)} of the entity's {len(ended)} ended job(s) failed or were abandoned" if ended
                      else "no job of the entity's commissions has ended")))
    if rows is None or js is None:
        out.append(_sign("errors_recorded", None, [a_src, j_src], a_err or j_err))
    else:
        a_fail = sum(1 for a in rows if isinstance(a.get("failure"), dict))
        any_record = bool(rows) or bool(ended)
        out.append(_sign("errors_recorded", (a_fail + len(jfail)) if any_record else None, [a_src, j_src],
                         f"{a_fail} failure(s) recorded on its assignments and {len(jfail)} job(s) ended failed or "
                         "abandoned" if any_record else
                         "the entity has no assignment and no ended job, so no error could have been recorded"))
    #  G147 (FU-3210) - role duties by outcome, the economy, the screen, tickets and requests
    duties = [str(a.get("state")) for a in rows or [] if isinstance(a.get("from_duty"), dict)]
    out.append(_sign("role_duties_by_outcome", _tally(duties) if rows else None, [a_src],
                     a_err if rows is None else
                     f"{len(duties)} of the entity's {len(rows)} assignment(s) were filed by a role's standing duty"
                     if rows else "the entity has recorded no assignment, so no duty was filed"))
    books, b_why = _books(vid)
    b_src = {"source": f"economy/{vid}_ledger.json (virtual WST)", "records": books["entries"] if books else None}
    out.append(_sign("economy_cycles_posted", books["cycles"] if books else None, [b_src],
                     "counted on the entity's own books: one intake entry a cycle" if books else b_why))
    cash = books["cash"] if books else None
    out.append(_sign("economy_cash_virtual_wst", cash, [b_src],
                     "the cash account of the entity's double-entry books; virtual, never real money"
                     if cash is not None else (b_why or "the entity's books hold no cash account yet")))
    scr, s_err = _screen(vid)
    verdict = (scr or {}).get("overall")
    n_scr = len(scr.get("history") or []) if scr else (None if scr is None else 0)
    out.append(_sign("screen_latest", verdict, [{"source": f"vsb_compliance_history.json (the entry of {vid} only)",
                                                 "records": n_scr}],
                     s_err if scr is None else
                     f"the latest of the entity's recorded screens, at {scr.get('last_at') or 'a time not recorded'}"
                     if verdict else "the entity has not been screened"))
    for key, (states, err), src, none in (
            ("tickets_by_state", _tickets(vid), f"support_tickets.json (tickets about {vid} only)",
             "no support ticket was opened about the entity"),
            ("requests_by_state", _requests(vid), f"customers/{vid}.json", "the entity has recorded no customer request")):
        out.append(_sign(key, _tally(states) if states else None,
                         [{"source": src, "records": None if states is None else len(states)}],
                         err if states is None else f"{len(states)} counted by state" if states else none))
    return out


# ── setpoints: stated by the owner, never inferred ──────────────────────────────────────────────────────────────────
def _setpoints_path(vsb_id: str):
    from agentic_core.config import data_path
    return data_path("org", str(vsb_id), "vital_setpoints.json")


def _new() -> Dict[str, Any]:
    return {"setpoints": {}, "history": []}


def setpoints(vsb_id: str) -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    doc = read_json_strict(_setpoints_path(vsb_id), _new, expect=dict)
    if not isinstance(doc.get("setpoints"), dict) or not isinstance(doc.get("history"), list):
        from agentic_core.config import StoreUnavailable
        raise StoreUnavailable("vital_setpoints.json could not be read whole")
    return doc


def _num(v: Any, what: str) -> Optional[float]:
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or v in (float("inf"), float("-inf")):
        raise Refused(422, f"The {what} is a number or nothing. Nothing was written.")
    return float(v)


def state_setpoint(vsb: Dict[str, Any], sign: str, low: Any, high: Any, reason: str, user: Any = None
                   ) -> Dict[str, Any]:
    """The owner's act: a stated target range for one sign (low and high both nothing clears it to "not set"); kept
    in the history, never deleted. The caller has already found the entity and its owner."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    from agentic_core.org import design
    if design.is_machine(user):
        raise Refused(403, "A machine, a loop principal or an entity's service identity never states a setpoint: "
                           "the entity's owner does. Nothing was written.")
    if sign not in RANGED:
        raise Refused(422, f"'{str(sign)[:40]}' is not a vital sign with a range ({', '.join(RANGED)}). "
                           "Nothing was written.")
    lo, hi = _num(low, "low end"), _num(high, "high end")
    if lo is not None and hi is not None and lo > hi:
        raise Refused(422, "The low end is above the high end. Nothing was written.")
    if SIGNS[sign]["unit"] == "share" and any(x is not None and not 0 <= x <= 1 for x in (lo, hi)):
        raise Refused(422, "A share's setpoint is between 0 and 1. Nothing was written.")
    why = " ".join(str(reason or "").split())
    if not why or len(why) > 300:
        raise Refused(422, "A reason of 1 to 300 characters is needed. Nothing was written.")
    vid = str(vsb.get("vsb_id") or "")
    path = _setpoints_path(vid)
    with store_lock(path):
        doc = read_json_strict(path, _new, expect=dict)
        doc.setdefault("setpoints", {})
        doc.setdefault("history", [])
        rec = {"sign": sign, "low": lo, "high": hi, "reason": why, "set_by": SET_BY, "at": _now()}
        if lo is None and hi is None:
            doc["setpoints"].pop(sign, None)
        else:
            doc["setpoints"][sign] = rec
        doc["history"].append(rec)
        import pathlib
        pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(path, doc)
    return rec


def _against(reading: Dict[str, Any], sp: Optional[Dict[str, Any]]) -> Optional[str]:
    if not sp or not reading["assessable"] or reading["sign"] not in RANGED:
        return None
    v = reading["value"]["share"] if reading["unit"] == "share" else reading["value"]
    if sp.get("low") is not None and v < sp["low"]:
        return "below"
    if sp.get("high") is not None and v > sp["high"]:
        return "above"
    return "within"


def vitals(vsb_id: str) -> Dict[str, Any]:
    """The entity's vital signs, each with its source, its stated setpoint (or "not set") and, where both exist, the
    reading against it. Reads; writes nothing; decides nothing."""
    vid = str(vsb_id)
    try:
        sp_doc, sp_err = setpoints(vid), None
    except Exception as e:
        sp_doc, sp_err = _new(), f"the entity's setpoints could not be read whole ({type(e).__name__})"
    signs = []
    for r in readings(vid):
        sp = sp_doc["setpoints"].get(r["sign"]) if r["sign"] in RANGED else None
        r["setpoint"] = ({"stated": True, **{k: sp.get(k) for k in ("low", "high", "reason", "set_by", "at")}}
                         if isinstance(sp, dict) else
                         {"stated": False, "said": sp_err or (NOT_SET if r["sign"] in RANGED
                                                               else NO_RANGE[r["unit"]])})
        r["against_setpoint"] = _against(r, sp if isinstance(sp, dict) else None)
        signs.append(r)
    return {"vsb_id": vid, "signs": signs,
            "measured": sum(1 for s in signs if s["assessable"]),
            "not_measured": [s["sign"] for s in signs if not s["assessable"]],
            "setpoints_stated": sum(1 for s in signs if s["setpoint"]["stated"]),
            "basis": ("each figure from this entity's own records only (its assignments, its commissions, the jobs of "
                      "its commissions, the failures recorded on them, its books, its screen, the tickets about it "
                      "and its customers' requests), with its source; 'not measured' where no "
                      "record measures it. No composite, no score, no rank: this is not a health system. Setpoints "
                      "are the owner's stated ranges, never inferred; a reading against one moves nothing.")}
