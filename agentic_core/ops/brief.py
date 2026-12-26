"""THE OWNER'S MORNING BRIEF: one page a day, written from records only, every line linked to its record (W2105, P8.6;
merged round A03 with W2104).

build(day) reads only records and returns eight sections, each a list of lines {text, record_kind, record_id, link}:
  what_broke          alerts generated in the brief's window, by severity, and (G06, A04 landed) the incidents opened in
                      it, by severity (a made-up incident counted apart); a quiet
                      day says "Nothing broke that the probes could see" with the probes that ran;
  what_ats_did        "No action can run: mode OBSERVE" (no ATS action is built until A06/A07), linked to the mode's
                      record;
  waiting_for_owner   the incidents parked for the Owner (G06), each line its record's own fields; Workstation's own
                      roles' work as counts and each open role proposal by its id (G145; no entity's); approvals pending are
                      Change Control's records (A06), read in its queue (never composed here);
  not_seen            probes unknown or not assessed in the window's last observation, and the sentence NOT_SEEN;
  mode                the mode, who set it and when; a stop with who and why;
  budgets             alerts delivered against the cap per UK day, the alerts kept past the budget (the digest line);
                      the recovery reserve used and the executions refused by policy, per UK day (W2111);
  support             each ticket that moved in the window, by its id and state (never its words), and the resolution
                      rate's basis sentence exactly as GET /api/v1/support/sla gives it;
  counted_apart       synthetic alerts, review accounts' tickets and the alerts their escalations raised: never in
                      the sections above.
EVERY LINE IS CHECKED AGAINST ITS RECORD before it is kept (RESOLVERS): a line whose record is not found is refused -
{"refused": "record not found", record_kind, record_id} - and its text is never kept. No line is composed from words
a record does not hold: no score, no traffic light, no percent, no recommendation of the brief's own.

THE WINDOW of the brief for UK day D is the 24 hours before D's set time (the server's setting OPS_BRIEF_AT, HH:MM UK,
recommended 06:30): from D-1 at that time to D at that time.

THE JOB: the kind "ops.morning_brief" on the platform's one queue (agentic_core/organism/jobs.py; its switch
auto_ops_morning_brief is the Owner's, off until set): due() once the UK time has passed the set time and no brief is
stored for that UK day; run_due() writes the brief to data_path("ops_briefs.json") (one per UK day, the newest 30
kept; a second write for a day is refused and the first kept), delivers one notice of the kind "operations_alert"
("Your morning brief is ready", severity low) and the previous days' digest lines (agentic_core/ops/alerts.py).
Reading (GET /api/v1/ops/brief/latest and /{day}, an administrator's) writes nothing.
"""
from __future__ import annotations

import datetime as _dt
import os
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

from agentic_core.ops import alerts

STORE_NAME = "ops_briefs.json"
KEEP_DAYS = 30
AT_SETTING = "OPS_BRIEF_AT"
AT_DEFAULT = "06:30"
SECTIONS = ("what_broke", "what_ats_did", "waiting_for_owner", "not_seen", "mode", "budgets", "support",
            "counted_apart")
TITLES = {"what_broke": "What broke", "what_ats_did": "What ATS did", "waiting_for_owner": "Waiting for the Owner",
          "not_seen": "Not seen", "mode": "The mode", "budgets": "Budgets", "support": "Support",
          "counted_apart": "Counted apart"}
QUIET = "Nothing broke that the probes could see"
#  review 1 of A03 - a quiet section is said honestly: "nothing broke" only when the rules were read against readings
QUIET_STOPPED = ("ATS is stopped (mode OFF): no alert rule was evaluated, so this section cannot say whether anything "
                 "broke")
QUIET_NO_READINGS = ("No observation was written in this window: no probe ran, so this section cannot say whether "
                     "anything broke")
NOT_SEEN = "CI, the cloud console and the machine's container are outside what the platform can see"
NO_ACTION = "No action can run: mode {mode}"
NOT_BUILT = "not built yet: {what}"
NOT_FOUND = "record not found"
SEVERITY_ORDER = ("critical", "high", "medium", "low")
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


# ── the window ─────────────────────────────────────────────────────────────────────────────────────────────────────

def set_time() -> Tuple[str, str]:
    raw = (os.environ.get(AT_SETTING) or "").strip()
    if _HHMM.match(raw):
        return raw, f"the server's setting {AT_SETTING}"
    return AT_DEFAULT, f"the recommended {AT_DEFAULT} UK (the setting {AT_SETTING} is not set as HH:MM)"


def check_day(day: Any) -> str:
    if not isinstance(day, str) or not _DAY.match(day):
        raise alerts.Refused(422, "a day is YYYY-MM-DD")
    try:
        _dt.date.fromisoformat(day)
    except ValueError:
        raise alerts.Refused(422, "a day is a date that exists (YYYY-MM-DD)") from None
    return day


def moment(day: str) -> float:
    """The set time on a UK day, as an instant."""
    hh, mm = map(int, set_time()[0].split(":"))
    d = _dt.date.fromisoformat(day)
    z = alerts._uk() or _dt.timezone.utc
    return _dt.datetime(d.year, d.month, d.day, hh, mm, tzinfo=z).timestamp()


def window(day: str) -> Tuple[float, float]:
    prev = (_dt.date.fromisoformat(day) - _dt.timedelta(days=1)).isoformat()
    return moment(prev), moment(day)


def _in(t: Optional[float], w: Tuple[float, float]) -> bool:
    return t is not None and w[0] <= t < w[1]


# ── the records a line may link, and how each is found again ──────────────────────────────────────────────────────

def _alert_exists(rid: str) -> bool:
    return any(a.get("id") == rid for a in alerts.read_doc()["alerts"])


def _observation(rid: str) -> Optional[Dict[str, Any]]:
    from agentic_core.ops import observations
    at, _, probe = rid.partition("#")
    rows = observations.read(limit=observations.CAP_ROWS).get("rows") or []
    for row in rows:
        if row.get("at") == at:
            for p in alerts._readings(row):
                if p["id"] == probe:
                    return p
    return None


def _mode_exists(rid: str) -> bool:
    from agentic_core.ops import mode
    return rid == mode.SCOPE and mode.read_mode().get("mode") in mode.MODES


def _alert_day_exists(rid: str) -> bool:
    return rid in alerts.read_doc()["days"]


def _ticket_exists(rid: str) -> bool:
    from agentic_core.support import tickets
    return isinstance(tickets.get(rid), dict)


def _sla_exists(rid: str) -> bool:
    from agentic_core.support import tickets
    return rid == SLA_ROUTE and tickets.rate().get("unreadable") is None


def _policy_day_exists(rid: str) -> bool:
    from agentic_core.ops import approvals
    return approvals.day_record(rid) is not None


SLA_ROUTE = "GET /api/v1/support/sla"
def _incident_exists(rid: str) -> bool:
    #  G06 (W2106) - an incident line is kept only when the incident is found again
    from agentic_core.ops import incidents
    return incidents.get(rid) is not None


def _entity_counts_exist(rid: str) -> bool:
    #  G18 (W2117) - an entities' count line is kept while an entity incident of that service kind is on record
    from agentic_core.ops import federation, incidents
    return any(federation.service_kind(i.get("service")) == rid for i in incidents.read_doc()["incidents"]
               if i.get("vsb_id") or i.get("scope") == "entity")


#  G145 (P18.6; FU-3175 (a), wave 4's draft row 4186) - WORKSTATION'S OWN ORGANISATION'S LOOPS, under "waiting for the
#  Owner": each open role proposal by its id, and its roles' work as counts. Workstation's own records only: no entity's
#  organisation is read into the Owner's brief, and no person is named.
ORG_WORK = "platform"
PROPOSALS_SHOWN = 10


def _org_proposals() -> List[Dict[str, Any]]:
    from agentic_core.org import platform_org
    return [p for p in platform_org.proposals() if p.get("state") == "proposed"]


def _org_card() -> Dict[str, int]:
    from agentic_core.org import learning
    rows = learning.scorecard(ORG_WORK)["seats"]
    return {k: sum(r[k] for r in rows) for k in ("waiting_for_a_check", "overdue", "returned", "failed",
                                                 "not_independently_verified")}


def _org_lines() -> List[Dict[str, Any]]:
    out = []
    n = _org_card()
    if any(n.values()):
        out.append(_line(f"Workstation's roles: {n['waiting_for_a_check']} draft(s) wait for a person's check, "
                         f"{n['overdue']} overdue; over the last 28 days {n['returned']} sent back, {n['failed']} failed, "
                         f"{n['not_independently_verified']} not independently verified", "org_work", ORG_WORK))
    props = _org_proposals()
    for p in props[:PROPOSALS_SHOWN]:
        out.append(_line(f"Role proposal {p['proposal_id']}: {p['seat_id']} to {p['propose']}, waits for a person's "
                         "Change Control decision", "org_proposal", p["proposal_id"]))
    if len(props) > PROPOSALS_SHOWN:
        out.append(_line(f"{len(props) - PROPOSALS_SHOWN} more role proposal(s) wait", "org_proposal",
                         props[PROPOSALS_SHOWN]["proposal_id"]))
    return out


RESOLVERS: Dict[str, Callable[[str], Any]] = {
    "org_work": lambda rid: rid == ORG_WORK and any(_org_card().values()),
    "org_proposal": lambda rid: any(p.get("proposal_id") == rid for p in _org_proposals()),
    "ops_alert": _alert_exists, "ops_observation": _observation, "ats_mode": _mode_exists,
    "ops_alert_day": _alert_day_exists, "support_ticket": _ticket_exists, "support_sla": _sla_exists,
    "ops_policy_day": _policy_day_exists, "ops_incident": _incident_exists,
    "ops_entity_counts": _entity_counts_exist,
}
LINKS = {
    "org_work": "/api/v1/org/platform/assignments", "org_proposal": "/api/v1/org/platform/duties",
    "ops_alert": "/api/v1/ops/alerts?alert_id={id}", "ops_observation": "/api/v1/ops/ready",
    "ats_mode": "/api/v1/ops/ats/mode", "ops_alert_day": "/api/v1/ops/alerts?day={id}",
    "support_ticket": None, "support_sla": "/api/v1/support/sla", "ops_policy_day": "/api/v1/ops/approvals",
    "ops_incident": "/api/v1/ops/incidents?incident_id={id}",
    "ops_entity_counts": "/api/v1/ops/incidents",
}


def _line(text: str, kind: str, rid: str) -> Dict[str, Any]:
    link = LINKS.get(kind)
    return {"text": text, "record_kind": kind, "record_id": rid, "link": link.format(id=rid) if link else None}


def _checked(line: Dict[str, Any]) -> Dict[str, Any]:
    """The line kept only when its record is found again; otherwise refused, and its text not kept."""
    found = False
    try:
        found = bool(RESOLVERS[line["record_kind"]](line["record_id"]))
    except Exception:                                   # noqa: BLE001 - a record that cannot be read is not found
        found = False
    if found:
        return line
    return {"refused": NOT_FOUND, "record_kind": line["record_kind"], "record_id": line["record_id"]}


# ── gathering (records only) ───────────────────────────────────────────────────────────────────────────────────────

def _is_review_owner(owner: Any) -> bool:
    from agentic_core.auth import core, review_accounts as ra
    try:
        acct = core._get_user(str(owner)) if owner else None
    except Exception:                                   # noqa: BLE001
        acct = None
    return ra.is_review_account(acct)


def _from_review_ticket(a: Dict[str, Any]) -> bool:
    """review 1 of A03 - an alert raised for a review account's ticket (an event's ref is the ticket's id) is a review
    record: counted apart, never under "what broke"."""
    from agentic_core.support import tickets
    if a.get("probe") or not a.get("ref"):
        return False
    try:
        if not (alerts.read_rules().get(a.get("rule")) or {}).get("reads", "").startswith("event:support."):
            return False
        t = tickets.get(a["ref"])
    except Exception:                                   # noqa: BLE001 - a ticket that cannot be read: not marked
        return False
    return isinstance(t, dict) and _is_review_owner(tickets.owner_of(t))


def _gather(day: str) -> Dict[str, Dict[str, Any]]:
    """Each section's candidate lines and its words (said, built), from the stores as they are."""
    from agentic_core.ops import mode as ats_mode
    from agentic_core.ops import observations
    from agentic_core.support import tickets
    w = window(day)
    s: Dict[str, Dict[str, Any]] = {k: {"title": TITLES[k], "lines": [], "said": None, "built": True}
                                    for k in SECTIONS}
    doc = alerts.read_doc()
    mine = [a for a in doc["alerts"] if _in(alerts.epoch(a.get("generated_at")), w)]
    review = {a["id"] for a in mine if not a.get("synthetic_record") and _from_review_ticket(a)}
    real = sorted([a for a in mine if not a.get("synthetic_record") and a["id"] not in review],
                  key=lambda a: (SEVERITY_ORDER.index(a["severity"]), a["generated_at"]))
    for a in real:
        s["what_broke"]["lines"].append(_line(f"Alert {a['id']}: {a['title']} ({a['severity']}), "
                                              f"{a['readings']} reading(s)", "ops_alert", a["id"]))
    for a in mine:
        if a.get("synthetic_record"):
            s["counted_apart"]["lines"].append(_line(f"Synthetic alert {a['id']}: {a['title']}", "ops_alert", a["id"]))
        elif a["id"] in review:
            s["counted_apart"]["lines"].append(_line(f"A review account's ticket's alert {a['id']}: {a['title']}",
                                                     "ops_alert", a["id"]))
    rows = [r for r in (observations.read(limit=observations.CAP_ROWS).get("rows") or [])
            if _in(alerts.epoch(r.get("at")), w) and alerts._readings(r)]
    last = rows[-1] if rows else None
    ran = [p for p in alerts._readings(last)] if last else []
    m = ats_mode.read_mode()
    if not real:
        s["what_broke"]["said"] = (QUIET_STOPPED if m["mode"] == "OFF" else QUIET if last else QUIET_NO_READINGS)
        for p in ran:
            if p.get("state") not in alerts.UNREAD_STATES:
                s["what_broke"]["lines"].append(_line(f"Probe {p['id']} read {p['state']}", "ops_observation",
                                                      f"{last['at']}#{p['id']}"))
    for p in ran:
        if p.get("state") in alerts.UNREAD_STATES:
            s["not_seen"]["lines"].append(_line(f"Probe {p['id']}: {p['state']}", "ops_observation",
                                                f"{last['at']}#{p['id']}"))
    s["not_seen"]["said"] = NOT_SEEN if last else (NOT_SEEN + ". No observation was written in this window.")
    s["what_ats_did"]["lines"].append(_line(NO_ACTION.format(mode=m["mode"]), "ats_mode", ats_mode.SCOPE))
    s["what_ats_did"]["said"] = ats_mode.ACTIONS_BASIS
    #  G06 (W2106, A04 landed) - the incidents opened in the window, by severity, under what broke; the incidents
    #  parked for the Owner under waiting; made-up incidents counted apart. Each line is an incident's own fields
    from agentic_core.ops import incidents as _inc2106
    try:
        _incs = _inc2106.read_doc()["incidents"]
    except _inc2106.Refused as exc:
        _incs = []
        s["what_broke"]["said"] = (s["what_broke"]["said"] or "") + f" Incidents could not be read: {exc.detail}"
    #  G18 (W2117, P8.15 clause 3) - an entity's incidents are counts only here (service kind and failure class, small
    #  counts said as "fewer than 5"): never its id, its service's name or its record
    _ent2117 = [i for i in _incs if i.get("vsb_id") or i.get("scope") == "entity"]
    _incs = [i for i in _incs if i not in _ent2117]
    from agentic_core.ops import federation as _fed2117
    #  review 1 of G18 - suppressed again where the group's records outside the window would give it by difference
    for _row in _fed2117.window_counts([i for i in _ent2117 if _in(alerts.epoch(i.get("opened_at")), w)],
                                       _ent2117)["rows"]:
        s["what_broke"]["lines"].append(_line(
            f"Entities' incidents: {_row['failure_class']} on {_row['service_kind']}, "
            f"{_row['count'] if _row['count'] is not None else _row['said']} (counts only: an entity's support is its "
            "own)", "ops_entity_counts", _row["service_kind"]))
    _sev = ("critical", "high", "medium", "low")
    for i in sorted([i for i in _incs if _in(alerts.epoch(i.get("opened_at")), w)],
                    key=lambda i: (_sev.index(i["severity"]) if i["severity"] in _sev else 9, i["opened_at"])):
        line = _line(f"Incident {i['id']}: {i['failure_class']} on {i['service']} ({i['severity']}, {i['priority']}), "
                     f"{i.get('event_count', 0)} event(s), {i['state']}", "ops_incident", i["id"])
        s["counted_apart" if i.get("made_up") else "what_broke"]["lines"].append(line)
    if s["what_broke"]["said"] == QUIET and any(x["record_kind"] == "ops_incident" for x in s["what_broke"]["lines"]):
        s["what_broke"]["said"] = None                  # an incident opened: the day was not quiet
    parked = [i for i in _incs if i.get("state") == "parked_for_owner" and not i.get("made_up")]
    for i in parked:
        s["waiting_for_owner"]["lines"].append(_line(f"Incident {i['id']} parked for the Owner since "
                                                     f"{i.get('state_since')}: {i['failure_class']} on {i['service']}",
                                                     "ops_incident", i["id"]))
    try:
        s["waiting_for_owner"]["lines"].extend(_org_lines())
        _org_said = "Workstation's own roles' drafts and role proposals (G145), its own records only"
    except Exception as exc:                            # noqa: BLE001 - said, never guessed
        _org_said = f"Workstation's own roles' work could not be read ({type(exc).__name__})"
    s["waiting_for_owner"].update(built=True, said=(
        f"incidents parked for the Owner (G06); {_org_said}; approvals pending are Change Control's records (A06 files them there, "
        "each with its own description), read in Change Control's queue"))
    who = f", set by {m['set_by']} at {m['at']}" if m.get("set_by") else f" ({m.get('basis')})"
    s["mode"]["lines"].append(_line(f"ATS mode {m['mode']}{who}", "ats_mode", ats_mode.SCOPE))
    if m["mode"] == "OFF" and m.get("source") == "record":
        s["mode"]["lines"].append(_line(f"Stopped by {m.get('set_by')} at {m.get('at')}: {m.get('reason') or 'no reason given'}",
                                        "ats_mode", ats_mode.SCOPE))
    cap, cap_basis = alerts.platform_cap()
    for d in sorted({alerts.uk_day(w[0]), alerts.uk_day(w[1] - 1)}):
        rec = doc["days"].get(d)
        if not rec:
            continue
        s["budgets"]["lines"].append(_line(f"Alerts delivered on {d}: {rec.get('delivered', 0)} of the cap {cap}",
                                           "ops_alert_day", d))
        if rec.get("kept"):
            s["budgets"]["lines"].append(_line(f"Alerts kept past the budget on {d}: {len(rec['kept'])}"
                                               + ("; its digest line was delivered" if rec.get("digest_delivered_at")
                                                  else "; its digest line is delivered with this brief"),
                                               "ops_alert_day", d))
    #  W2111 (merged round A06, P8.10) - the recovery reserve used and the executions refused by policy, per UK day
    from agentic_core.ops import approvals as _appr2111
    from agentic_core.organism import jobs as _jobs2111
    for d in sorted({alerts.uk_day(w[0]), alerts.uk_day(w[1] - 1)}):
        rec = _appr2111.day_record(d)
        if not rec:
            continue
        s["budgets"]["lines"].append(_line(f"Recovery reserve used on {d}: {int(rec.get('reserve_used') or 0)} "
                                           f"admission(s)", "ops_policy_day", d))
        s["budgets"]["lines"].append(_line(f"Refused by policy on {d}: {int(rec.get('refused') or 0)} execution(s) "
                                           f"or filing(s)", "ops_policy_day", d))
    _share, _share_basis = _jobs2111.reserve_share()
    s["budgets"]["said"] = (f"the cap is {cap_basis}; {alerts.day_basis()}. The recovery reserve is a share of {_share:g} "
                            f"of the work budget's window and one admission slot ({_share_basis}), for recovery kinds "
                            f"only")
    for t in tickets.owned(None):
        if not isinstance(t, dict):
            continue
        moved = [tickets._at(h.get("at")) for h in tickets.history_of(t)] + [tickets._at(t.get("created_at"))]
        if not any(_in(x, w) for x in moved):
            continue
        state = tickets.state_of(t)
        if _is_review_owner(tickets.owner_of(t)):
            s["counted_apart"]["lines"].append(_line(f"A review account's ticket {t['id']}: {state}",
                                                     "support_ticket", t["id"]))
        else:
            s["support"]["lines"].append(_line(f"Ticket {t['id']}: {state}", "support_ticket", t["id"]))
    rate = tickets.rate()
    if rate.get("unreadable") is None:
        s["support"]["lines"].append(_line(str(rate.get("basis")), "support_sla", SLA_ROUTE))
    else:
        s["support"]["said"] = str(rate.get("basis"))
    s["counted_apart"]["said"] = ("synthetic alerts, review accounts' tickets and the alerts those tickets raised are "
                                  "listed here only, never in the sections above")
    return s


def build(day: str) -> Dict[str, Any]:
    """The brief for a UK day: every section's lines, each line checked against its record. Writes nothing."""
    check_day(day)
    w = window(day)
    sections = _gather(day)
    for sec in sections.values():
        sec["lines"] = [_checked(x) for x in sec["lines"]]
    return {"day": day, "window": {"from": alerts.iso(w[0]), "to": alerts.iso(w[1])},
            "set_time": set_time()[0], "set_time_basis": set_time()[1], "day_basis": alerts.day_basis(),
            "sections": {k: sections[k] for k in SECTIONS},
            "basis": ("written from records only; every line names its record and was found again before it was kept; "
                      "no score, no traffic light, no recommendation of the brief's own")}


# ── the store ──────────────────────────────────────────────────────────────────────────────────────────────────────

def store_path():
    from agentic_core.config import data_path
    return data_path(STORE_NAME)


def _read() -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        doc = read_json_strict(store_path(), lambda: {"briefs": {}}, expect=dict)
    except StoreUnavailable as e:
        raise alerts.Refused(503, f"the briefs store could not be read whole ({e.problem})") from None
    if not isinstance(doc.get("briefs"), dict):
        raise alerts.Refused(503, "the briefs store is not in its shape")
    return doc


def write(day: str) -> Dict[str, Any]:
    """The brief for a UK day built and stored once: a second write for the day is refused (the first is kept)."""
    from agentic_core.config import atomic_write_json, store_lock
    check_day(day)
    with store_lock(store_path()):
        doc = _read()
        if day in doc["briefs"]:
            return {"written": False, "said": f"the brief for {day} was written at "
                                              f"{doc['briefs'][day].get('written_at')}; the first is kept",
                    "brief": doc["briefs"][day]}
        b = build(day)
        b["written_at"] = alerts.iso(alerts._clock())
        doc["briefs"][day] = b
        for old in sorted(doc["briefs"])[:-KEEP_DAYS]:
            doc["briefs"].pop(old, None)
        atomic_write_json(store_path(), doc)
    return {"written": True, "brief": b}


def latest() -> Optional[Dict[str, Any]]:
    doc = _read()
    return doc["briefs"][max(doc["briefs"])] if doc["briefs"] else None


def of_day(day: str) -> Optional[Dict[str, Any]]:
    return _read()["briefs"].get(check_day(day))


# ── the job (ops.morning_brief) ────────────────────────────────────────────────────────────────────────────────────

def today() -> str:
    return alerts.uk_day(alerts._clock())


def due() -> bool:
    """The set time has passed on this UK day and no brief is stored for it."""
    try:
        d = today()
        return alerts._clock() >= moment(d) and d not in _read()["briefs"]
    except Exception:                                   # noqa: BLE001 - a store that cannot be read is not due
        return False


def run_due() -> str:
    """The job's runner: when due, the brief written, its notice delivered, the window's digest lines delivered, the
    alerts' re-notify ticked. A short result (the job keeps it)."""
    if not due():
        return "not due"
    d = today()
    out = write(d)
    if not out["written"]:
        return "written already"
    got = alerts.notify_brief(d)
    w = window(d)
    for day in sorted({alerts.uk_day(w[0]), alerts.uk_day(w[1] - 1)}):
        if day != d:
            alerts.deliver_digest(day)
    alerts.tick()
    return f"ops_briefs.json: {d} written; notice accepted by {got} inbox(es)"
