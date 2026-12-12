"""INCIDENTS AND PROBLEMS ARE RECORDS WITH A RESUMABLE LIFECYCLE; "RESPONDED", "ACTED", "RECOVERED" AND "CONFIRMED" ARE
FOUR FACTS (W2106 + W2107, P8.7; merged round G06, absorbing A04).

THE STORE is data_path("ops_incidents.json"): {"incidents": [...], "problems": [...]}, read whole and strictly (an
unreadable store refuses every write and every read: Refused 503, nothing written), written atomically under its lock.
A process restart reads the same record and resumes it in the state it holds (the record is the state; nothing of an
incident lives only in memory).

AN INCIDENT (contracts.OperationalIncident) is one per (service, failure class) while it is open: a later event of the
pair is attached to it (events counted; the newest EVENTS_KEPT kept with their request ids), never a second incident.
Its states, each transition recording the actor (an account id or a module, never a name), the evidence refs and the
time, compare-and-set on the record's version under the store's lock (two concurrent transitions: one lands, the
other is refused 409 and writes nothing):

    observed -> detected -> triaged -> investigating -> diagnosed -> proposed -> authorised -> executing -> verifying
             -> resolved | parked_for_owner | closed_unresolved, and reopened (from resolved or closed_unresolved).

  * ATS's own modules (an actor that is not a person) move an incident only as far as "diagnosed", "proposed" with a
    Change Control id as its evidence (a person's "proposed" names one too), and "parked_for_owner" by the time box.
    "authorised" is a person's act with an approved Change Control record as evidence: the one the incident was
    proposed with, used once (review 1), decided by a person (agentic_core/ops/approvals.persons_decision:
    W3000's rule, only a person approves); "resolved" is a person's act after the "recovered" fact is recorded.
  * G18 (W2112, P8.11): "resolved" also needs a closure verification of PASS by a person who neither proposed nor
    ran the fix, written since the incident entered verifying (agentic_core/ops/verify.py closure_passes).
  * THE FOUR FACTS are kept apart, never folded into the state: responded (a person's first transition), acted (the
    transition to executing), recovered (recorded with its evidence, e.g. the probe that detected it read healthy
    again), confirmed (a person's confirmation, which "resolved" records). A resolved incident has all four.
  * A TIME BOX per state (OPS_INCIDENT_TIMEBOX_HOURS, recommended 72) moves an idle incident to parked_for_owner on the
    next sweep (the beat's), never to resolved; a parked incident is never counted resolved. Nothing closes itself on
    silence.

PRIORITY is read from docs/OPS_PRIORITY.json: a stated table over the event's severity and the service's criticality
(docs/SERVICE_CRITICALITY.json via agentic_core/ops/inventory.py; a service the table does not declare reads "not
declared", its own row). No score.

A PROBLEM (contracts.TechnicalProblem) opens when a (service, failure class) has opened OPS_PROBLEM_RECURRENCE incidents
(recommended 3) within OPS_PROBLEM_WINDOW_DAYS (recommended 7); later incidents of the pair attach to it. Its states:
open -> known_error -> fixed_in_tree_not_deployed -> deployed_recurrence_watch -> closed, so a fix the Owner has not
deployed reads "fixed in tree, not deployed" and is never resolved; it closes (a person's act) only from the
recurrence watch with no recurrence over the watch window. FU-2292: an alert rule past its daily budget opens one
problem "noisy rule" per rule and UK day (noisy_rule_problem, called by agentic_core/ops/alerts.py).

THE TIMELINE of an incident reads both audit chains (the native AI log and the constitutional ledger) by the request ids
its events carry; read only.

GETs write nothing. The routes are the administrator's (agentic_core/api/ops.py). An incident says service ids, failure
classes, counts, ids and the event refs (a record's id or a route group) only: never a ticket's words, a person's name
or an exception's text.
"""
from __future__ import annotations

import calendar
import json
import os
import pathlib
import time
from typing import Any, Dict, List, Optional, Tuple

from agentic_core.ops import contracts as C

STORE_NAME = "ops_incidents.json"
PRIORITY_PATH = pathlib.Path(__file__).resolve().parents[2] / "docs" / "OPS_PRIORITY.json"
STATES = ("observed", "detected", "triaged", "investigating", "diagnosed", "proposed", "authorised", "executing",
          "verifying", "resolved", "parked_for_owner", "closed_unresolved", "reopened")
FLOW = STATES[:10]
TERMINAL = ("resolved", "closed_unresolved")
OPEN_STATES = tuple(s for s in STATES if s not in TERMINAL)
PROBLEM_STATES = ("open", "known_error", "fixed_in_tree_not_deployed", "deployed_recurrence_watch", "closed")
PROBLEM_SAID = {"open": "open", "known_error": "a known error, not fixed",
                "fixed_in_tree_not_deployed": "fixed in tree, not deployed",
                "deployed_recurrence_watch": "deployed, recurrence watch", "closed": "closed"}
FACTS = ("responded", "acted", "recovered", "confirmed")
ATS_MAY_REACH = ("observed", "detected", "triaged", "investigating", "diagnosed", "proposed", "parked_for_owner")
SEVERITIES = ("low", "medium", "high", "critical")
EVENTS_KEPT = 50
INCIDENTS_CAP = 2000
TIMEBOX_SETTING = "OPS_INCIDENT_TIMEBOX_HOURS"
TIMEBOX_DEFAULT = 72
RECURRENCE_SETTING = "OPS_PROBLEM_RECURRENCE"
RECURRENCE_DEFAULT = 3
WINDOW_SETTING = "OPS_PROBLEM_WINDOW_DAYS"
WINDOW_DEFAULT = 7
WATCH_SETTING = "OPS_PROBLEM_WATCH_DAYS"
WATCH_DEFAULT = 14
NOT_ASSESSED = ("CI runs and container events are not assessed in the product: the platform does not see them, so no "
                "incident is opened from them")
PARKED_BY_TIMEBOX = "ATS (the time box): idle past {hours} hours in {state}; parked for the Owner, never resolved"
ERASED = "an erased account"


class Refused(Exception):
    """(status, detail): nothing was written when it is raised."""

    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


# ── settings and time ──────────────────────────────────────────────────────────────────────────────────────────────

def _setting(name: str, default: int, least: int = 1, most: int = 10000) -> Tuple[int, str]:
    raw = (os.environ.get(name) or "").strip()
    if raw.isdigit() and least <= int(raw) <= most:
        return int(raw), f"the server's setting {name}"
    return default, f"the recommended {default} (the setting {name} is not set to {least}-{most})"


def _clock() -> float:
    """Now (the guards move it)."""
    return time.time()


def _epoch(at: Any) -> Optional[float]:
    try:
        return float(calendar.timegm(time.strptime(str(at), "%Y-%m-%dT%H:%M:%SZ")))
    except (TypeError, ValueError):
        return None


# ── the store ──────────────────────────────────────────────────────────────────────────────────────────────────────

def store_path() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path(STORE_NAME))


def _new() -> Dict[str, Any]:
    return {"incidents": [], "problems": []}


def _read() -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        doc = read_json_strict(store_path(), _new, expect=dict)
    except StoreUnavailable as e:
        raise Refused(503, f"the incidents store could not be read whole ({e.problem}); nothing was written") from None
    for k in ("incidents", "problems"):
        if not isinstance(doc.get(k), list):
            raise Refused(503, f"the incidents store's {k} is not a list; nothing was written")
    return doc


def _write(doc: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    extra = len(doc["incidents"]) - INCIDENTS_CAP
    if extra > 0:                                       # the oldest closed ones go first; an open one is never dropped
        gone = {i["id"] for i in [x for x in doc["incidents"] if x["state"] in TERMINAL][:extra]}
        doc["incidents"] = [i for i in doc["incidents"] if i["id"] not in gone]
    for rec in doc["incidents"]:
        probs = C.check("OperationalIncident", rec)
        if probs:
            raise Refused(500, "an incident is not in its shape (" + "; ".join(probs[:3]) + "); nothing was written")
    for rec in doc["problems"]:
        probs = C.check("TechnicalProblem", rec)
        if probs:
            raise Refused(500, "a problem is not in its shape (" + "; ".join(probs[:3]) + "); nothing was written")
    atomic_write_json(store_path(), doc)


def _lock():
    from agentic_core.config import store_lock
    return store_lock(store_path())


# ── priority ───────────────────────────────────────────────────────────────────────────────────────────────────────

def read_priority(path: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """docs/OPS_PRIORITY.json read whole: every severity against every criticality (and "not declared") names one
    priority; a table with a gap or an unknown word is refused whole (ValueError)."""
    doc = json.loads((path or PRIORITY_PATH).read_text(encoding="utf-8"))
    table, prios = doc.get("table"), doc.get("priorities")
    if not isinstance(prios, list) or not prios or not isinstance(table, dict):
        raise ValueError("the priority table names its priorities and a table")
    from agentic_core.ops.inventory import CRITICALITIES
    for sev in SEVERITIES:
        row = table.get(sev)
        if not isinstance(row, dict) or set(row) != set(CRITICALITIES) | {"not declared"}:
            raise ValueError(f"the priority table's row {sev} names each criticality and \"not declared\" once")
        if any(v not in prios for v in row.values()):
            raise ValueError(f"the priority table's row {sev} names a priority it does not list")
    if set(table) != set(SEVERITIES):
        raise ValueError("the priority table has one row per severity and no other")
    return doc


def criticality(service: str) -> str:
    """The service's criticality as the Owner's table declares it (an exact service row, else its kind's), or "not
    declared"."""
    try:
        from agentic_core.ops import inventory
        rows = inventory.read_table()["rows"]
    except Exception:                                   # noqa: BLE001 - a table that cannot be read declares nothing
        return "not declared"
    for r in rows:
        if r.get("service_id") == service:
            return r["criticality"]
    kind = service.split(":", 1)[0] if ":" in service else None
    for r in rows:
        if kind and r.get("kind") == kind:
            return r["criticality"]
    return "not declared"


def priority(severity: str, service: str) -> Dict[str, Any]:
    doc = read_priority()
    crit = criticality(service)
    return {"priority": doc["table"][severity][crit], "severity": severity, "criticality": crit,
            "basis": f"docs/OPS_PRIORITY.json: severity {severity} against criticality {crit}"}


# ── events into incidents (the intake's drain calls this) ─────────────────────────────────────────────────────────

def _scope(service: str) -> Tuple[str, Optional[str]]:
    if service.startswith("compliance:vsb:"):
        return "entity", service[len("compliance:vsb:"):][:80]
    return "platform", None


def _open_for(doc: Dict[str, Any], service: str, failure_class: str, synthetic: bool) -> Optional[Dict[str, Any]]:
    return next((i for i in reversed(doc["incidents"]) if i["service"] == service and i["failure_class"] ==
                 failure_class and i["state"] in OPEN_STATES and bool(i.get("made_up")) == bool(synthetic)), None)


def record_event(source: str, service: str, failure_class: str, severity: str = "medium", ref: Optional[str] = None,
                 request_id: Optional[str] = None, at: Optional[float] = None,
                 synthetic: bool = False) -> Dict[str, Any]:
    """One event of a real writer: attached to the open incident of its (service, failure class), or a new incident
    "detected" by its source. Returns {"incident": id, "opened": bool, "problem": id or None}."""
    if severity not in SEVERITIES:
        severity = "medium"
    service, failure_class = str(service)[:160], str(failure_class)[:120]
    t = _clock() if at is None else at
    ev = {"source": str(source)[:40], "at": C.now_iso(t), "ref": (str(ref)[:160] if ref else None),
          "request_id": (str(request_id)[:64] if request_id else None)}
    with _lock():
        doc = _read()
        inc = _open_for(doc, service, failure_class, synthetic)
        opened = inc is None
        if opened:
            pr = priority(severity, service)
            scope, vsb = _scope(service)
            inc = {"id": C.new_id("OperationalIncident"), "version": 1, "scope": scope, "vsb_id": vsb,
                   "service": service, "failure_class": failure_class, "severity": severity,
                   "priority": pr["priority"], "priority_basis": pr["basis"], "criticality": pr["criticality"],
                   "state": "detected", "state_since": C.now_iso(t), "opened_at": C.now_iso(t),
                   "updated_at": C.now_iso(t), "events": [], "event_count": 0,
                   "transitions": [{"from": "observed", "to": "detected", "by": f"ats ({source})", "person": False,
                                    "evidence": [ev["ref"]] if ev["ref"] else [], "at": C.now_iso(t)}],
                   "facts": {f: None for f in FACTS}, "problem": None, "diagnosis": None,
                   "provenance": C.provenance(f"ats ({source})", "agentic_core/ops/intake.py", C.now_iso(t),
                                              synthetic),
                   "record_version": 1, "made_up": bool(synthetic)}
            doc["incidents"].append(inc)
        inc["events"] = (inc["events"] + [ev])[-EVENTS_KEPT:]
        inc["event_count"] = int(inc.get("event_count", 0)) + 1
        inc["updated_at"] = C.now_iso(t)
        if not opened:
            inc["record_version"] += 1
        prob = _problem_for(doc, inc, t) if opened else None
        _write(doc)
    return {"incident": inc["id"], "opened": opened, "problem": prob}


def _problem_for(doc: Dict[str, Any], inc: Dict[str, Any], t: float) -> Optional[str]:
    n_need, _ = _setting(RECURRENCE_SETTING, RECURRENCE_DEFAULT, 2, 100)
    days, _ = _setting(WINDOW_SETTING, WINDOW_DEFAULT, 1, 365)
    since = t - days * 86400
    same = [i for i in doc["incidents"] if i["service"] == inc["service"] and i["failure_class"] == inc["failure_class"]
            and bool(i.get("made_up")) == bool(inc.get("made_up")) and (_epoch(i["opened_at"]) or 0) >= since]
    p = next((p for p in doc["problems"] if p["service"] == inc["service"] and p["failure_class"] ==
              inc["failure_class"] and p["state"] != "closed"
              and bool(p.get("made_up")) == bool(inc.get("made_up"))), None)
    if p is None and len(same) < n_need:
        return None
    if p is None:
        p = _new_problem(doc, inc["service"], inc["failure_class"], t, "ats (recurrence)", bool(inc.get("made_up")),
                         basis=f"{len(same)} incidents of this service and failure class opened within {days} days "
                               f"(the recurrence is {n_need})")
        for i in same:
            if i["id"] not in p["incidents"]:
                p["incidents"].append(i["id"])
                i["problem"] = p["id"]
    if inc["id"] not in p["incidents"]:
        p["incidents"].append(inc["id"])
        p["updated_at"] = C.now_iso(t)
        p["record_version"] += 1
    inc["problem"] = p["id"]
    if p["state"] == "deployed_recurrence_watch":
        p.setdefault("recurrences", []).append({"incident": inc["id"], "at": C.now_iso(t)})
    return p["id"]


def _new_problem(doc: Dict[str, Any], service: str, failure_class: str, t: float, by: str, synthetic: bool,
                 basis: str, key: Optional[str] = None) -> Dict[str, Any]:
    scope, vsb = _scope(service)
    p = {"id": C.new_id("TechnicalProblem"), "version": 1, "scope": scope, "vsb_id": vsb, "service": service,
         "failure_class": failure_class, "key": key, "state": "open", "said": PROBLEM_SAID["open"],
         "opened_at": C.now_iso(t), "updated_at": C.now_iso(t), "incidents": [], "basis": basis,
         "transitions": [], "provenance": C.provenance(by, "agentic_core/ops/incidents.py", C.now_iso(t), synthetic),
         "record_version": 1, "made_up": bool(synthetic)}
    doc["problems"].append(p)
    return p


def noisy_rule_problem(rule_id: str, day: str) -> Dict[str, Any]:
    """FU-2292 - an alert rule past its daily budget on a UK day: ONE problem "noisy rule" per rule and day (a second
    call finds it). Returns {"problem": id, "opened": bool}."""
    key = f"noisy_rule|{rule_id}|{day}"
    with _lock():
        doc = _read()
        p = next((p for p in doc["problems"] if p.get("key") == key), None)
        if p is not None:
            return {"problem": p["id"], "opened": False}
        p = _new_problem(doc, f"alerts:{str(rule_id)[:60]}", "noisy_rule", _clock(), "agentic_core/ops/alerts.py",
                         False, basis=f"the rule {rule_id} went past its daily budget on {day} (UK day): its alerts "
                                      "were kept, not delivered", key=key)
        p["title"] = "noisy rule"
        p["rule"], p["day"] = str(rule_id)[:60], str(day)[:10]
        _write(doc)
    return {"problem": p["id"], "opened": True}


# ── transitions (compare-and-set) ──────────────────────────────────────────────────────────────────────────────────

def _allowed(frm: str, to: str) -> bool:
    if to in ("parked_for_owner", "closed_unresolved"):
        return frm in OPEN_STATES and frm != to
    if to == "reopened":
        return frm in TERMINAL
    if frm == "reopened":
        return to in ("triaged", "investigating")
    if frm == "parked_for_owner":
        return to in ("triaged", "investigating", "diagnosed")
    if frm in FLOW and to in FLOW:
        return FLOW.index(to) == FLOW.index(frm) + 1
    return False


def _person_check(to: str, by: Dict[str, Any], evidence: List[str]) -> None:
    """The person's acts: authorised (with an approved Change Control record decided by a person) and resolved."""
    if to not in ("authorised", "resolved", "reopened", "closed_unresolved"):
        return
    if not by.get("person"):
        raise Refused(403, f"{to} is a person's act; ATS (or any module) never takes it, and nothing was written")
    if to == "authorised":
        cca = [e for e in evidence if isinstance(e, str) and e.startswith("cca:")]
        if not cca:
            raise Refused(422, "authorised names the approved Change Control record (evidence \"cca:<id>\"); nothing "
                               "was written")
        from agentic_core.api import change_control as CC
        from agentic_core.ops import approvals
        c = CC._load_change(cca[0][4:]) if CC._valid_cca_id(cca[0][4:]) else None
        if not isinstance(c, dict):
            raise Refused(422, f"no Change Control record {cca[0][4:][:60]!r}; nothing was written")
        try:
            approvals.persons_decision(c)
        except approvals.Refused as r:
            raise Refused(409, f"not authorised: {r.reason}; nothing was written") from None


def transition(incident_id: str, to: str, expected_version: Any, by: Dict[str, Any],
               evidence: Optional[List[str]] = None, at: Optional[float] = None) -> Dict[str, Any]:
    """Move one incident, compare-and-set: refused (409) when its record_version is not expected_version, and when
    the move is not one its state allows. `by` is {"id": account id or module, "person": bool}."""
    if to not in STATES:
        raise Refused(422, f"{str(to)[:40]!r} is not an incident state; nothing was written")
    ev = [str(e)[:120] for e in (evidence or []) if isinstance(e, str)][:20]
    if not isinstance(by, dict) or not by.get("id"):
        raise Refused(422, "a transition names who moves it; nothing was written")
    if not by.get("person") and to not in ATS_MAY_REACH:
        raise Refused(403, f"ATS moves an incident only as far as diagnosed (and proposed with a Change Control id, "
                           f"and parked by the time box); {to} is a person's act. Nothing was written")
    if to == "proposed" and not any(e.startswith("cca:") for e in ev):
        raise Refused(422, "proposed names the Change Control record filed for it (\"cca:<id>\"); nothing was written")
    _person_check(to, by, ev)
    t = _clock() if at is None else at
    with _lock():
        doc = _read()
        inc = next((i for i in doc["incidents"] if i["id"] == incident_id), None)
        if inc is None:
            raise Refused(404, f"no incident {str(incident_id)[:40]}")
        if inc["record_version"] != expected_version:
            raise Refused(409, f"the incident moved first (its version is {inc['record_version']}, not "
                               f"{expected_version!r}); nothing was written, read it again")
        if not _allowed(inc["state"], to):
            raise Refused(409, f"{inc['state']} does not move to {to}; nothing was written")
        if to == "authorised":
            #  review 1 - the approval authorises THIS incident's proposal, once: the record named when it was proposed,
            #  never another incident's or one already spent on an authorisation
            want = next((c for c in ev if c.startswith("cca:")), None)
            named = next((t.get("evidence") or [] for t in reversed(inc["transitions"]) if t.get("to") == "proposed"),
                         [])
            if want not in named:
                raise Refused(409, "authorised names the Change Control record this incident was proposed with; "
                                   "nothing was written")
            if any(t.get("to") == "authorised" and want in (t.get("evidence") or [])
                   for i in doc["incidents"] for t in i.get("transitions") or []):
                raise Refused(409, "that Change Control record has already authorised an incident; nothing was "
                                   "written")
        if to == "resolved" and not inc["facts"].get("recovered"):
            raise Refused(409, "resolved needs the recovered fact recorded first (the failure condition seen absent); "
                               "nothing was written")
        if to == "resolved":
            #  G18 (W2112, P8.11 clause 1) - a closure needs a verification by ANOTHER person since the incident entered
            #  verifying: no check FAILed and no critical check NOT_ASSESSED (agentic_core/ops/verify.py)
            from agentic_core.ops import verify as _vrf2112
            try:
                _ok2112, _why2112 = _vrf2112.closure_passes(inc)
            except _vrf2112.Refused as r:
                raise Refused(r.status, r.detail) from None
            if not _ok2112:
                raise Refused(409, _vrf2112.NOT_PASSED.format(why=_why2112))
        who = str(by["id"])[:120]
        inc["transitions"].append({"from": inc["state"], "to": to, "by": who, "person": bool(by.get("person")),
                                   "evidence": ev, "at": C.now_iso(t)})
        if by.get("person") and inc["facts"].get("responded") is None:
            inc["facts"]["responded"] = {"at": C.now_iso(t), "by": who}
        if to == "executing":
            inc["facts"]["acted"] = {"at": C.now_iso(t), "by": who, "evidence": ev}
        if to == "resolved":
            inc["facts"]["confirmed"] = {"at": C.now_iso(t), "by": who, "evidence": ev}
        if to == "reopened":
            inc["facts"]["recovered"] = inc["facts"]["confirmed"] = None
        inc["state"], inc["state_since"], inc["updated_at"] = to, C.now_iso(t), C.now_iso(t)
        inc["record_version"] += 1
        _write(doc)
    return shown(inc)


def record_recovered(incident_id: str, evidence: List[str], by: Dict[str, Any]) -> Dict[str, Any]:
    """The "recovered" fact: the failure condition seen absent, with its evidence (a probe's id and state, say). A
    fact, not a state: it never resolves the incident."""
    ev = [str(e)[:120] for e in (evidence or []) if isinstance(e, str)][:20]
    if not ev:
        raise Refused(422, "recovered names its evidence; nothing was written")
    with _lock():
        doc = _read()
        inc = next((i for i in doc["incidents"] if i["id"] == incident_id), None)
        if inc is None:
            raise Refused(404, f"no incident {str(incident_id)[:40]}")
        inc["facts"]["recovered"] = {"at": C.now_iso(_clock()), "by": str(by.get("id"))[:120], "evidence": ev}
        inc["record_version"] += 1
        inc["updated_at"] = C.now_iso(_clock())
        _write(doc)
    return shown(inc)


def attach_diagnosis(incident_id: str, diagnosis_id: str) -> None:
    with _lock():
        doc = _read()
        inc = next((i for i in doc["incidents"] if i["id"] == incident_id), None)
        if inc is None:
            raise Refused(404, f"no incident {str(incident_id)[:40]}")
        inc["diagnosis"] = diagnosis_id
        inc["record_version"] += 1
        _write(doc)


def sweep(at: Optional[float] = None) -> Dict[str, Any]:
    """The time box: every open incident idle in its state past the box is parked for the Owner (never resolved).
    Called on the beat (the intake's drain)."""
    hours, basis = _setting(TIMEBOX_SETTING, TIMEBOX_DEFAULT, 1, 24 * 90)
    t = _clock() if at is None else at
    parked: List[str] = []
    with _lock():
        doc = _read()
        for inc in doc["incidents"]:
            if inc["state"] in OPEN_STATES and inc["state"] != "parked_for_owner" and \
                    t - (_epoch(inc.get("state_since")) or t) > hours * 3600:
                inc["transitions"].append({"from": inc["state"], "to": "parked_for_owner",
                                           "by": PARKED_BY_TIMEBOX.format(hours=hours, state=inc["state"]),
                                           "person": False, "evidence": [], "at": C.now_iso(t)})
                inc["state"], inc["state_since"], inc["updated_at"] = "parked_for_owner", C.now_iso(t), C.now_iso(t)
                inc["record_version"] += 1
                parked.append(inc["id"])
        if parked:
            _write(doc)
    return {"parked": parked, "timebox_hours": hours, "basis": basis}


# ── problems ───────────────────────────────────────────────────────────────────────────────────────────────────────

def problem_state(problem_id: str, to: str, expected_version: Any, by: Dict[str, Any],
                  evidence: Optional[List[str]] = None) -> Dict[str, Any]:
    """A problem's next state, compare-and-set, a person's act. "deployed_recurrence_watch" names the Owner's
    recorded deploy (evidence "deploy:<what>"); "closed" only from the watch, past its window with no recurrence."""
    if to not in PROBLEM_STATES:
        raise Refused(422, f"{str(to)[:40]!r} is not a problem state; nothing was written")
    if not isinstance(by, dict) or not by.get("person"):
        raise Refused(403, "a problem's state is a person's act; nothing was written")
    ev = [str(e)[:120] for e in (evidence or []) if isinstance(e, str)][:20]
    t = _clock()
    with _lock():
        doc = _read()
        p = next((x for x in doc["problems"] if x["id"] == problem_id), None)
        if p is None:
            raise Refused(404, f"no problem {str(problem_id)[:40]}")
        if p["record_version"] != expected_version:
            raise Refused(409, f"the problem moved first (version {p['record_version']}); nothing was written")
        if PROBLEM_STATES.index(to) != PROBLEM_STATES.index(p["state"]) + 1 and not (
                p["state"] == "open" and to == "fixed_in_tree_not_deployed"):
            raise Refused(409, f"{p['state']} does not move to {to}; nothing was written")
        if to == "deployed_recurrence_watch" and not any(e.startswith("deploy:") for e in ev):
            raise Refused(422, "the recurrence watch starts from the Owner's recorded deploy (evidence "
                               "\"deploy:<what>\"); a fix in the tree is not deployed. Nothing was written")
        if to == "closed":
            days, _ = _setting(WATCH_SETTING, WATCH_DEFAULT, 1, 365)
            since = _epoch(next((x["at"] for x in reversed(p["transitions"]) if x["to"] ==
                                 "deployed_recurrence_watch"), None)) or t
            if p.get("recurrences") or t - since < days * 86400:
                raise Refused(409, f"closed needs {days} days of the recurrence watch with no recurrence; nothing "
                                   "was written")
        p["transitions"].append({"from": p["state"], "to": to, "by": str(by.get("id"))[:120], "evidence": ev,
                                 "at": C.now_iso(t)})
        p["state"], p["said"], p["updated_at"] = to, PROBLEM_SAID[to], C.now_iso(t)
        p["record_version"] += 1
        _write(doc)
    return p


# ── reading ────────────────────────────────────────────────────────────────────────────────────────────────────────

def shown(inc: Dict[str, Any]) -> Dict[str, Any]:
    out = {k: inc.get(k) for k in ("id", "version", "scope", "vsb_id", "service", "failure_class", "severity",
                                   "priority", "priority_basis", "criticality", "state", "state_since", "opened_at",
                                   "updated_at", "event_count", "events", "transitions", "facts", "problem",
                                   "diagnosis", "record_version", "made_up", "provenance")}
    out["resolved"] = inc.get("state") == "resolved"
    return out


def get(incident_id: str) -> Optional[Dict[str, Any]]:
    return next((shown(i) for i in _read()["incidents"] if i["id"] == incident_id), None)


def counts_of(rows: List[Dict[str, Any]]) -> Dict[str, int]:
    """The incidents' counts by state, made-up ones counted apart. Review 1 of G18 - a platform view passes the
    platform's incidents only (an entity's are federation's counts, small ones suppressed: a total over both would let
    a suppressed count be worked out by difference)."""
    real = [i for i in rows if not i.get("made_up")]
    return {"open": sum(1 for i in real if i["state"] in OPEN_STATES and i["state"] != "parked_for_owner"),
            "parked_for_owner": sum(1 for i in real if i["state"] == "parked_for_owner"),
            "resolved": sum(1 for i in real if i["state"] == "resolved"),
            "closed_unresolved": sum(1 for i in real if i["state"] == "closed_unresolved"),
            "synthetic_apart": sum(1 for i in rows if i.get("made_up"))}


def listing(incident_id: Optional[str] = None, limit: int = 100) -> Dict[str, Any]:
    """Open incidents and the most recent closed ones (or one, with its timeline), the problems, and the counts (made-up
    records counted apart). Reads; writes nothing."""
    doc = _read()
    rows = doc["incidents"]
    if incident_id:
        rows = [i for i in rows if i["id"] == incident_id]
    else:
        rows = [i for i in rows if i["state"] in OPEN_STATES] + [i for i in rows if i["state"] in TERMINAL][-limit:]
    hours, basis = _setting(TIMEBOX_SETTING, TIMEBOX_DEFAULT, 1, 24 * 90)
    out = {"incidents": [shown(i) for i in rows][::-1][:max(1, limit)],
           "problems": [dict(p) for p in doc["problems"]][::-1][:max(1, limit)],
           "counts": counts_of(doc["incidents"]),
           "timebox": {"hours": hours, "basis": basis}, "not_assessed": NOT_ASSESSED,
           "basis": ("one open incident per service and failure class; responded, acted, recovered and confirmed are "
                     "four facts kept apart; a parked incident is never counted resolved")}
    if incident_id and rows:
        out["timeline"] = timeline(rows[0])
    return out


def _native_lines(rids: set, cap: int) -> List[Dict[str, Any]]:
    from agentic_core.ops.probes import _tail_lines
    from agentic_core.ueg.registry import ueg_ledger
    path = str(ueg_ledger.log_path)
    if not os.path.exists(path):
        return []
    out = []
    lines, _ = _tail_lines(path)
    for ln in lines[-cap:]:
        try:
            e = json.loads(ln)
        except ValueError:
            continue
        p = e.get("payload") if isinstance(e, dict) else None
        if isinstance(p, dict) and p.get("request_id") in rids:
            out.append({"chain": "ueg_native_ai.log", "request_id": p.get("request_id"),
                        "at": p.get("timestamp") or p.get("at"), "type": p.get("event_type") or p.get("type")})
    return out


def _gaas_nodes(rids: set, cap: int) -> List[Dict[str, Any]]:
    from agentic_core.config import read_json_strict
    from agentic_core.gaas.v5.ueg import _default_ueg_path
    path = _default_ueg_path()
    if not os.path.exists(path) or os.path.getsize(path) > 64 * 1024 * 1024:
        return []
    try:
        graph = read_json_strict(path, None, expect=dict)
    except Exception:                                   # noqa: BLE001 - an unreadable ledger is said, never guessed
        return [{"chain": "meta/gaas_v5_ueg.json", "said": "the constitutional ledger could not be read whole"}]
    out = []
    for n in (graph.get("nodes") or [])[-cap:]:
        d = n.get("data") if isinstance(n, dict) else None
        if isinstance(d, dict) and d.get("request_id") in rids:
            out.append({"chain": "meta/gaas_v5_ueg.json", "request_id": d.get("request_id"),
                        "at": n.get("timestamp"), "type": d.get("type") or d.get("event_type")})
    return out


def timeline(inc: Dict[str, Any], cap: int = 5000) -> Dict[str, Any]:
    """The incident's events and transitions with both audit chains' entries for its request ids (read only)."""
    rids = {e["request_id"] for e in inc.get("events") or [] if e.get("request_id")}
    chains: List[Dict[str, Any]] = []
    if rids:
        for fn in (_native_lines, _gaas_nodes):
            try:
                chains += fn(rids, cap)
            except Exception as exc:                    # noqa: BLE001 - said, never raised
                chains.append({"said": f"a chain could not be read ({type(exc).__name__})"})
    return {"request_ids": sorted(rids), "chains": chains,
            "basis": ("both audit chains read by the request ids the incident's events carry (W2103); an event with "
                      "no request id (a beat's, the heartbeat's) has none to join")}


def read_doc() -> Dict[str, Any]:
    return _read()


# ── the erasure (agentic_core/retention.py calls it) ──────────────────────────────────────────────────────────────

def erase(account_id: Optional[str]) -> int:
    """The person's account id taken out of every transition, fact and problem move ("an erased account")."""
    if not account_id or not store_path().exists():
        return 0
    n = 0
    with _lock():
        doc = _read()
        for rec in doc["incidents"] + doc["problems"]:
            for tr in rec.get("transitions") or []:
                if tr.get("by") == account_id:
                    tr["by"] = ERASED
                    n += 1
            for f in (rec.get("facts") or {}).values():
                if isinstance(f, dict) and f.get("by") == account_id:
                    f["by"] = ERASED
                    n += 1
            if (rec.get("provenance") or {}).get("by") == account_id:
                rec["provenance"]["by"] = ERASED
                n += 1
        if n:
            _write(doc)
    return n


def erase_hook(name: str, acct: Any) -> int:
    """The hook table's row (agentic_core/auth/erase_person.py HOOKS, W2114): by the account's id."""
    try:
        return erase((acct or {}).get("user_id"))
    except Refused as exc:
        from agentic_core.retention import Refused as _R
        raise _R(exc.detail) from None
