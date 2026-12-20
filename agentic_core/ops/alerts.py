"""ATS'S ALERTS: RULES AS DATA, EACH ALERT FOUR FACTS KEPT APART, DELIVERED ONLY TO THE OPERATORS' INBOX (W2104, P8.5;
merged round A03 with W2105).

THE RULES are docs/OPS_ALERT_RULES.json, read whole and strictly (read_rules: one rule out of shape refuses the table,
so no rule is half-read). A rule reads one probe of an observation (agentic_core/ops/observations.py writes one a beat,
through the job kind ops.observe) or one kind of event (raise_event: a support ticket escalated or reopened today; a
remediation failed (A06) and a verification FAIL (A07) once those rounds emit them).

AN ALERT is a record in data_path("ops_alerts.json") holding four facts that are never folded into one:
  generated_at      when the rule's condition held (two readings in a row over its floor, say);
  delivered_at      when an operator's inbox ACCEPTED it (the notification centre stored it for at least one
                    operator), never at generation: an alert no inbox accepted stays undelivered and says why;
  acknowledged_at   when an administrator acknowledged it, with acknowledged_by (the account id, never a name) and
                    ack_kind "acted" or "not a problem";
  recovered_at      when the condition cleared for the rule's clear_readings in a row (an event's alert does not
                    recover: an acknowledgement closes it, closed_at).
One open alert per dedup key (the rule and the probe, or the rule and the event's record id): later readings are
counted on it (readings), never a second alert. One re-notify (escalations) of an alert not acknowledged by its rule's
escalate_after_minutes, never two.

DELIVERY goes through the platform's one notification centre (agentic_core/notifications.py, R04): the kind
"operations_alert" is registered here, with this module as its only emitter and the audience "operators" (the
administrator, and the Owner's adult owner-review accounts, which see it marked "Review access: not released to the
public"); the centre refuses every other account and a child's always, keeps nothing with sign-in off, and stores a
notice only for an operator who switched the kind on (every kind is off until then). No channel is built here: the
centre's other channels are reached only when the Owner's setting names them (WORKSTATION_NOTIFY_CHANNELS; none in the
tree), and the one this round adds (agentic_core/ops/channels.py) is a synthetic sink that sends nowhere. Nothing
leaves the machine.

FATIGUE: a daily budget per rule and a platform cap (the server's setting OPS_ALERT_DAILY_CAP, recommended 8; read
from the process's settings, never from a request), counted over the UK day (Europe/London; said in every answer).
Past either an alert is kept, not delivered, and counted for the one digest line the next morning brief delivers
(agentic_core/ops/brief.py). A suppression is set by an administrator on an alert with an expiry no later than 7 days
(open-ended refused); while it runs the alert is generated and counted and nothing is delivered.

ATS TELLS; IT DECIDES AND STOPS NOTHING. Nothing here acts on a platform service, files a change or reads a model.
With ATS's mode OFF (the Owner's stop, agentic_core/ops/mode.py) nothing is evaluated and nothing is emitted (no
alert, re-notify, digest line or "brief is ready" notice): the stop holds alerts too.
An alert says its rule's title, ids and counts only: never a ticket's words, a person's name or a probe's basis.
"""
from __future__ import annotations

import calendar
import datetime as _dt
import json
import logging
import os
import pathlib
import re
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

_log = logging.getLogger("agentic_core.ops.alerts")

RULES_PATH = pathlib.Path(__file__).resolve().parents[2] / "docs" / "OPS_ALERT_RULES.json"
STORE_NAME = "ops_alerts.json"
KIND = "operations_alert"
TEMPLATE = "Operations alert: {title} ({severity}, {ref})"
LABEL = "Operations alert"
AUDIENCE = "operators"
SEVERITIES = ("low", "medium", "high", "critical")
ACK_KINDS = ("acted", "not a problem")
CAP_SETTING = "OPS_ALERT_DAILY_CAP"
CAP_DEFAULT = 8
CAP_MOST = 100
SUPPRESS_MOST_DAYS = 7
ALERTS_CAP = 2000
DAYS_KEPT = 60
RATE_FLOOR = 5
UK = "Europe/London"
UNREAD_STATES = ("unknown", "not_assessed")
NOT_MEASURED = "not measured: {n} acknowledgement(s), fewer than {floor}"
NOT_ACCEPTED = ("no operator's inbox accepted it: sign-in is off, or no administrator or owner-review account has "
                "switched the kind \"Operations alert\" on in their notification settings")
SUPPRESSED = "suppressed until {until} by an administrator: generated and counted, not delivered"
SYNTHETIC_SAID = "synthetic: counted apart, never delivered to an inbox"
KEPT = "kept past {which} on {day}: not delivered; counted for the next morning brief's digest line"
STOPPED = "ATS is stopped (mode OFF): nothing is evaluated until a Board-ratified change raises it"
#  FU-2292 (closed by W2107, merged round G06 absorbing A04) - a rule past its budget is counted on its day as a "noisy
#  rule" AND opens one problem record "noisy rule" per rule and UK day (agentic_core/ops/incidents.py), linked here
NOISY_RULE_MOVES = ("a rule past its daily budget opens one problem record \"noisy rule\" per rule and UK day "
                    "(agentic_core/ops/incidents.py; noisy_rule_problems links each)")


class Refused(Exception):
    """A refusal said as it is: (status, detail). Nothing was written when it is raised."""

    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


# ── the kind, registered in the centre's registry (one call) ──────────────────────────────────────────────────────

def register_kind() -> Dict[str, Any]:
    """The kind "operations_alert" in the notification centre's registry: this module its only emitter, the audience
    "operators". Registered once per process (a second call finds it and checks it is this module's)."""
    from agentic_core import notifications as nt
    row = nt.KINDS.get(KIND)
    if row is None:
        return nt.register(KIND, TEMPLATE, (__name__,), audience=AUDIENCE, label=LABEL)
    if row.get("emitters") != (__name__,) or row.get("audience") != AUDIENCE or row.get("template") != TEMPLATE:
        raise RuntimeError(f"the centre's kind {KIND} is not the one ATS registers")
    return row


register_kind()
from agentic_core.ops import channels as _sink  # noqa: E402,F401 - the synthetic sink, registered (off)


# ── the rules ──────────────────────────────────────────────────────────────────────────────────────────────────────

_RULE_KEYS = {"id", "title", "reads", "condition", "severity", "dedup_key", "suppress_until", "escalate_after_minutes",
              "recovery_notice", "daily_budget", "reads_built_by"}


def read_rules(path: Optional[pathlib.Path] = None) -> Dict[str, Dict[str, Any]]:
    """Every rule by id, checked whole: a rule out of shape (an unknown key, a state no probe says, an open-ended or
    written suppression, a budget below 0) refuses the whole table (ValueError)."""
    from agentic_core.ops.probes import STATES
    doc = json.loads((path or RULES_PATH).read_text(encoding="utf-8"))
    rules = doc.get("rules")
    if not isinstance(rules, list) or not rules:
        raise ValueError("the alert rules table holds no rules")
    out: Dict[str, Dict[str, Any]] = {}
    for r in rules:
        if not isinstance(r, dict) or set(r) != _RULE_KEYS:
            raise ValueError(f"a rule is not in the table's shape: {str(r)[:120]}")
        rid = r["id"]
        if not isinstance(rid, str) or not re.match(r"^[a-z][a-z0-9_]{1,47}$", rid) or rid in out:
            raise ValueError(f"a rule's id is lower-case words, once: {str(rid)[:60]}")
        reads, cond = r["reads"], r["condition"]
        if not isinstance(reads, str) or not re.match(r"^(probe:[a-z_]+(:\*)?|event:[a-z]+\.[a-z_]+)$", reads):
            raise ValueError(f"rule {rid}: reads is probe:<id> or event:<kind>")
        if reads.startswith("probe:"):
            if (not isinstance(cond, dict) or set(cond) - {"states", "for_readings", "clear_readings", "for_minutes"}
                    or not cond.get("states") or any(s not in STATES or s in UNREAD_STATES for s in cond["states"])
                    or not isinstance(cond.get("for_readings"), int) or cond["for_readings"] < 1
                    or not isinstance(cond.get("clear_readings"), int) or cond["clear_readings"] < 1
                    or not isinstance(cond.get("for_minutes", 0), int) or cond.get("for_minutes", 0) < 0):
                raise ValueError(f"rule {rid}: a probe's condition is {{states, for_readings, clear_readings, "
                                 "for_minutes}}, the states read ones")
        elif cond != {"events": 1}:
            raise ValueError(f"rule {rid}: an event's condition is {{\"events\": 1}}")
        if r["severity"] not in SEVERITIES:
            raise ValueError(f"rule {rid}: severity is one of {', '.join(SEVERITIES)}")
        if r["suppress_until"] is not None:
            raise ValueError(f"rule {rid}: a suppression is set on an alert by an administrator, with its expiry, "
                             "never in this table")
        if not (r["escalate_after_minutes"] is None or (isinstance(r["escalate_after_minutes"], int)
                                                        and r["escalate_after_minutes"] > 0)):
            raise ValueError(f"rule {rid}: escalate_after_minutes is minutes or null")
        if not isinstance(r["daily_budget"], int) or r["daily_budget"] < 0 or not isinstance(r["recovery_notice"],
                                                                                              bool):
            raise ValueError(f"rule {rid}: daily_budget is a count; recovery_notice true or false")
        if not isinstance(r["dedup_key"], list) or r["dedup_key"] not in (["rule", "probe"], ["rule", "ref"]):
            raise ValueError(f"rule {rid}: dedup_key is [rule, probe] or [rule, ref]")
        out[rid] = r
    return out


def _matches(reads: str, probe_id: str) -> bool:
    want = reads.split(":", 1)[1]
    return probe_id == want or (want.endswith(":*") and probe_id.startswith(want[:-1]))


# ── time: the clock, the UK day ────────────────────────────────────────────────────────────────────────────────────

def _clock() -> float:
    """Now (the guard moves it)."""
    return time.time()


def iso(t: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def epoch(at: Any) -> Optional[float]:
    try:
        return float(calendar.timegm(time.strptime(str(at), "%Y-%m-%dT%H:%M:%SZ")))
    except (TypeError, ValueError):
        return None


def _uk():
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(UK)
    except Exception:                                   # noqa: BLE001 - no zone data: said, UTC used
        return None


def uk_day(t: float) -> str:
    """The UK date of the instant t (Europe/London; UTC when the machine has no zone data, said by day_basis())."""
    z = _uk()
    d = _dt.datetime.fromtimestamp(t, tz=z or _dt.timezone.utc)
    return d.strftime("%Y-%m-%d")


def day_basis() -> str:
    return ("a day is the UK day (Europe/London), midnight to midnight" if _uk() is not None else
            "a day is the UTC day: this machine has no zone data for Europe/London, so the UK day could not be read")


def platform_cap() -> Tuple[int, str]:
    """The platform's daily cap: the server's setting OPS_ALERT_DAILY_CAP (0-100), else 8; with where it came from."""
    raw = (os.environ.get(CAP_SETTING) or "").strip()
    if not raw:
        return CAP_DEFAULT, f"the recommended {CAP_DEFAULT} (the setting {CAP_SETTING} is not set)"
    try:
        n = int(raw)
    except ValueError:
        return CAP_DEFAULT, f"the recommended {CAP_DEFAULT} (the setting {CAP_SETTING} is not a whole number)"
    if not 0 <= n <= CAP_MOST:
        return CAP_DEFAULT, f"the recommended {CAP_DEFAULT} (the setting {CAP_SETTING} is outside 0-{CAP_MOST})"
    return n, f"the server's setting {CAP_SETTING}"


# ── the store ──────────────────────────────────────────────────────────────────────────────────────────────────────

def store_path() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path(STORE_NAME))


def _new() -> Dict[str, Any]:
    return {"alerts": [], "streaks": {}, "days": {}, "suppressions": {}}


def _read() -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        doc = read_json_strict(store_path(), _new, expect=dict)
    except StoreUnavailable as e:
        raise Refused(503, f"the alerts store could not be read whole ({e.problem}); nothing was written") from None
    for k, kind in (("alerts", list), ("streaks", dict), ("days", dict), ("suppressions", dict)):
        if not isinstance(doc.get(k), kind):
            raise Refused(503, f"the alerts store's {k} is not in its shape; nothing was written")
    return doc


def _write(doc: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    p = store_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    _trim(doc)
    atomic_write_json(p, doc)


def _lock():
    from agentic_core.config import store_lock
    return store_lock(store_path())


def _trim(doc: Dict[str, Any]) -> None:
    extra = len(doc["alerts"]) - ALERTS_CAP
    if extra > 0:
        closed = [a["id"] for a in doc["alerts"] if not is_open(a)][:extra]
        doc["alerts"] = [a for a in doc["alerts"] if a["id"] not in set(closed)]
    for d in sorted(doc["days"])[:-DAYS_KEPT]:
        doc["days"].pop(d, None)


def trim() -> int:
    """W2110 (P8.9, the typed action ops.trim_own_store) - the closed alerts past the store's cap dropped, as every
    write drops them (an open alert is never dropped). Returns how many."""
    with _lock():
        doc = _read()
        n = len(doc["alerts"])
        _write(doc)
        return n - len(doc["alerts"])


def is_open(a: Dict[str, Any]) -> bool:
    return not a.get("recovered_at") and not a.get("closed_at")


def _day(doc: Dict[str, Any], day: str) -> Dict[str, Any]:
    d = doc["days"].setdefault(day, {})
    d.setdefault("delivered", 0)
    d.setdefault("by_rule", {})
    d.setdefault("kept", [])
    d.setdefault("generated", 0)
    d.setdefault("noisy_rules", [])
    return d


# ── delivery: the centre's own emit, to operators only ─────────────────────────────────────────────────────────────

def _operators() -> List[Dict[str, Any]]:
    """Every account of the users store (the centre itself decides who of them is an operator)."""
    from agentic_core.auth import core
    try:
        users = core._load_users()
    except Exception:                                   # noqa: BLE001 - an unreadable store reaches no one
        return []
    return [a for a in users.values() if isinstance(a, dict) and a.get("user_id")]


def _emit_to_operators(title: str, severity: str, ref: str, link: Optional[str]) -> int:
    """The notice emitted through the centre to each account; the centre stores it only for an operator who switched
    the kind on (an administrator, or an adult owner-review account - marked as review). How many inboxes accepted."""
    from agentic_core import notifications as nt
    from agentic_core.auth import review_accounts as ra
    from agentic_core import holds
    accepted = 0
    for acct in _operators():
        facts = {"title": title, "severity": severity, "ref": ref}
        if ra.is_review_account(acct):
            facts["marked"] = holds.BAND
        try:
            got = nt.emit(acct["user_id"], KIND, facts, link)
        except nt.Refused:
            got = None
        if got is not None:
            accepted += 1
    return accepted


def _channels(request: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The delivery request handed to each channel the Owner's setting switched on beyond in-app (none in the tree):
    the centre's send_through decides; each delivery record it returns is kept."""
    from agentic_core import notifications as nt
    out = []
    for name in nt.channel_settings()["on"]:
        if name == "in_app":
            continue
        rec = nt.send_through(name, dict(request))
        out.append({"channel": rec.channel, "state": rec.state, "said": rec.said, "at": iso(_clock())})
    return out


def _request(a: Dict[str, Any], what: str) -> Dict[str, Any]:
    return {"alert_id": a["id"], "rule": a["rule"], "severity": a["severity"], "title": a["title"], "what": what}


def _deliver(doc: Dict[str, Any], a: Dict[str, Any], what: str, now: float) -> bool:
    """One delivery of an alert (its first, its one re-notify, or its recovery), through the budget and any
    suppression. True when an operator's inbox accepted it."""
    if a.get("synthetic_record"):
        a["delivery"] = SYNTHETIC_SAID
        return False
    sup = doc["suppressions"].get(a["dedup_key"])
    if sup and (epoch(sup.get("until")) or 0) > now:
        a["delivery"] = SUPPRESSED.format(until=sup["until"])
        return False
    day = uk_day(now)
    d = _day(doc, day)
    cap, _ = platform_cap()
    rule = (read_rules().get(a["rule"]) or {})
    budget = rule.get("daily_budget", 0)
    which = ("the platform's cap" if d["delivered"] >= cap else
             "the rule's daily budget" if d["by_rule"].get(a["rule"], 0) >= budget else None)
    if which:
        a.setdefault("kept_past_budget", []).append({"day": day, "which": which, "what": what})
        a["delivery"] = KEPT.format(which=which, day=day)
        d["kept"].append(a["id"])
        _noisy_rule(d, a["rule"], which, day)
        return False
    accepted = _emit_to_operators(a["title"], a["severity"], a["id"], f"/api/v1/ops/alerts?alert_id={a['id']}")
    a.setdefault("channel_records", []).extend(_channels(_request(a, what)))
    if not accepted:
        a["delivery"] = NOT_ACCEPTED
        return False
    d["delivered"] += 1
    d["by_rule"][a["rule"]] = d["by_rule"].get(a["rule"], 0) + 1
    a["delivery"] = f"accepted by {accepted} operator inbox(es)"
    return True


def _noisy_rule(d: Dict[str, Any], rule_id: str, which: str, day: str = "") -> None:
    """A rule past its budget is counted as noisy on its day, and (FU-2292, W2107) opens one problem record "noisy
    rule" for the rule and the day, linked from the day's record; a problem store that cannot be written is said."""
    if which == "the rule's daily budget" and rule_id not in d["noisy_rules"]:
        d["noisy_rules"].append(rule_id)
    if which == "the rule's daily budget" and day and rule_id not in d.setdefault("noisy_rule_problems", {}):
        try:
            from agentic_core.ops import incidents
            d["noisy_rule_problems"][rule_id] = incidents.noisy_rule_problem(rule_id, day)["problem"]
        except Exception as exc:                        # noqa: BLE001 - said on the day, never raised into delivery
            d.setdefault("noisy_rule_problem_failures", []).append(f"{rule_id}: {type(exc).__name__}")


def _new_alert(doc: Dict[str, Any], rule: Dict[str, Any], key: str, now: float, readings: int, synthetic: bool,
               probe: Optional[str] = None, ref: Optional[str] = None) -> Dict[str, Any]:
    a = {"id": f"al-{uuid.uuid4().hex[:12]}", "rule": rule["id"], "title": rule["title"], "dedup_key": key,
         "severity": rule["severity"], "probe": probe, "ref": ref, "generated_at": iso(now), "delivered_at": None,
         "acknowledged_at": None, "acknowledged_by": None, "ack_kind": None, "recovered_at": None,
         "closed_at": None, "escalations": [], "readings": readings, "last_reading_at": iso(now),
         "synthetic_record": bool(synthetic), "day": uk_day(now)}
    doc["alerts"].append(a)
    _day(doc, a["day"])["generated"] += 1
    if _deliver(doc, a, "generated", now):
        a["delivered_at"] = iso(now)
    return a


def _open_for(doc: Dict[str, Any], key: str) -> Optional[Dict[str, Any]]:
    return next((a for a in reversed(doc["alerts"]) if a["dedup_key"] == key and is_open(a)), None)


def _intake2107(p: Dict[str, Any], rule: Dict[str, Any], a: Dict[str, Any], synthetic: bool) -> None:
    """W2107 (merged round G06) - a probe's alert opened is an incident's event (agentic_core/ops/intake.py): its
    service, the rule as the failure class, the alert's id; queued, never raised."""
    from agentic_core.ops import intake
    intake.note("alert", p.get("service_id") or p["id"], rule["id"], rule["severity"], a["id"], synthetic)


def _stopped() -> Optional[str]:
    from agentic_core.ops import mode
    try:
        return STOPPED if mode.read_mode().get("mode") == "OFF" else None
    except Exception:                                   # noqa: BLE001 - a mode that cannot be read is OFF (fail closed)
        return STOPPED


# ── evaluating ─────────────────────────────────────────────────────────────────────────────────────────────────────

def _readings(observation: Dict[str, Any]) -> List[Dict[str, Any]]:
    ready = observation.get("readiness") if isinstance(observation.get("readiness"), dict) else observation
    probes = ready.get("probes") if isinstance(ready, dict) else None
    return [p for p in (probes or []) if isinstance(p, dict) and isinstance(p.get("id"), str)]


def evaluate(observation: Dict[str, Any], synthetic: bool = False) -> Dict[str, Any]:
    """One observation's readings against every probe rule: alerts opened, readings counted on the open one, recovery
    after the clear readings in a row; then the one re-notify due, and a delivery a passed suppression let through.
    Never raises for a reading; an unreadable store or table is refused (Refused)."""
    why = _stopped()
    if why:
        return {"evaluated": False, "why": why}
    try:
        rules = read_rules()
    except (OSError, ValueError) as e:
        raise Refused(503, f"the alert rules could not be read whole ({e}); nothing was evaluated") from None
    now = _clock()
    out: Dict[str, List[str]] = {"opened": [], "counted": [], "recovered": [], "renotified": [], "delivered": []}
    with _lock():
        doc = _read()
        for p in _readings(observation):
            for rule in rules.values():
                if not rule["reads"].startswith("probe:") or not _matches(rule["reads"], p["id"]):
                    continue
                cond, key = rule["condition"], f"{rule['id']}|{p['id']}" + ("|synthetic" if synthetic else "")
                st = doc["streaks"].setdefault(key, {"bad": 0, "clear": 0, "since": None})
                state = p.get("state")
                if state in UNREAD_STATES:
                    continue                            # not read: neither bad nor clear
                a = _open_for(doc, key)
                if state in cond["states"]:
                    st["bad"], st["clear"] = st["bad"] + 1, 0
                    st["since"] = st["since"] or iso(now)
                    if a is not None:
                        a["readings"] += 1
                        a["last_reading_at"] = iso(now)
                        out["counted"].append(a["id"])
                    elif st["bad"] >= cond["for_readings"] and (
                            now - (epoch(st["since"]) or now) >= 60 * cond.get("for_minutes", 0)):
                        a = _new_alert(doc, rule, key, now, st["bad"], synthetic, probe=p["id"])
                        out["opened"].append(a["id"])
                        _intake2107(p, rule, a, synthetic)
                        if a["delivered_at"]:
                            out["delivered"].append(a["id"])
                else:
                    st["bad"], st["since"] = 0, None
                    st["clear"] += 1
                    if a is not None and st["clear"] >= cond["clear_readings"]:
                        a["recovered_at"] = iso(now)
                        out["recovered"].append(a["id"])
                        if rule["recovery_notice"] and a.get("delivered_at"):
                            _deliver(doc, a, "recovered", now)
        _tick(doc, rules, now, out)
        _write(doc)
    return {"evaluated": True, **out}


def _tick(doc: Dict[str, Any], rules: Dict[str, Dict[str, Any]], now: float, out: Dict[str, List[str]]) -> None:
    """The one re-notify of an open alert not acknowledged by its rule's escalate_after_minutes (delivered first, never
    twice); a first delivery a suppression held, once the suppression has passed."""
    for a in doc["alerts"]:
        if not is_open(a) or a.get("synthetic_record"):
            continue
        rule = rules.get(a["rule"]) or {}
        if a.get("delivered_at") is None and not a.get("kept_past_budget"):
            sup = doc["suppressions"].get(a["dedup_key"])
            if sup and (epoch(sup.get("until")) or 0) <= now and _deliver(doc, a, "generated", now):
                a["delivered_at"] = iso(now)
                out["delivered"].append(a["id"])
            continue
        mins = rule.get("escalate_after_minutes")
        #  review 1 of A03 - a suppression that runs holds the one re-notify too (it is not spent unseen while the
        #  administrator said "not now"); once the suppression passes, the re-notify is due as before
        held = doc["suppressions"].get(a["dedup_key"])
        if held and (epoch(held.get("until")) or 0) > now:
            continue
        if (mins and a.get("delivered_at") and not a.get("acknowledged_at") and not a["escalations"]
                and now - (epoch(a["generated_at"]) or now) >= 60 * mins):
            done = _deliver(doc, a, "re-notified", now)
            a["escalations"].append({"at": iso(now), "delivered_at": iso(now) if done else None,
                                     "delivery": a.get("delivery")})
            out["renotified"].append(a["id"])


def tick() -> Dict[str, Any]:
    """The re-notify and the passed suppressions, with no new reading (the brief's job calls it)."""
    if _stopped():
        return {"evaluated": False, "why": STOPPED}
    out: Dict[str, List[str]] = {"renotified": [], "delivered": []}
    with _lock():
        doc = _read()
        _tick(doc, read_rules(), _clock(), out)
        _write(doc)
    return {"evaluated": True, **out}


def raise_event(kind: str, ref: str, synthetic: bool = False) -> Dict[str, Any]:
    """An event of a kind a rule reads (support.escalated, remediation.failed, verification.failed): one alert per
    record id, its later events counted on it. The ref is a record's id, never its words."""
    if _stopped():
        return {"evaluated": False, "why": STOPPED}
    if not isinstance(ref, str) or not re.match(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}$", ref):
        raise Refused(422, "an event names its record by id only")
    now = _clock()
    out: Dict[str, Any] = {"evaluated": True, "opened": [], "counted": []}
    with _lock():
        doc = _read()
        for rule in read_rules().values():
            if rule["reads"] != f"event:{kind}":
                continue
            key = f"{rule['id']}|{ref}" + ("|synthetic" if synthetic else "")
            a = _open_for(doc, key)
            if a is not None:
                a["readings"] += 1
                a["last_reading_at"] = iso(now)
                out["counted"].append(a["id"])
            else:
                out["opened"].append(_new_alert(doc, rule, key, now, 1, synthetic, ref=ref)["id"])
        _write(doc)
    return out


# ── an administrator's acts ────────────────────────────────────────────────────────────────────────────────────────

def get(alert_id: str) -> Optional[Dict[str, Any]]:
    if not isinstance(alert_id, str) or not re.match(r"^al-[0-9a-f]{12}$", alert_id):
        return None
    return next((a for a in _read()["alerts"] if a["id"] == alert_id), None)


def acknowledge(alert_id: str, kind: str, by: str) -> Dict[str, Any]:
    """An administrator's acknowledgement: "acted" or "not a problem", once (a second is refused, the first kept). An
    event's alert is closed by it."""
    if kind not in ACK_KINDS:
        raise Refused(422, "kind is \"acted\" or \"not a problem\"; nothing was written")
    now = _clock()
    with _lock():
        doc = _read()
        a = next((x for x in doc["alerts"] if x["id"] == alert_id), None)
        if a is None:
            raise Refused(404, f"no alert {str(alert_id)[:40]}")
        if a.get("acknowledged_at"):
            raise Refused(409, f"this alert was acknowledged at {a['acknowledged_at']}; the first acknowledgement is "
                               "kept and nothing was written")
        a["acknowledged_at"], a["acknowledged_by"], a["ack_kind"] = iso(now), str(by)[:120], kind
        if a.get("ref") and not a.get("probe"):
            a["closed_at"] = iso(now)
        _write(doc)
    return shown(a)


def suppress(alert_id: str, until: Any, reason: Any, by: str) -> Dict[str, Any]:
    """An administrator's suppression of an alert's dedup key: an expiry is required, in the future and no later than
    7 days from now; a reason is required. Nothing is delivered for the key until it passes."""
    now = _clock()
    if until is None or str(until).strip() == "":
        raise Refused(422, "a suppression needs its expiry (until); an open-ended one is refused and nothing was "
                           "written")
    t = _instant(until)
    if t is None:
        raise Refused(422, "until is an instant with its offset (2026-12-07T09:00:00Z); nothing was written")
    if t <= now or t > now + SUPPRESS_MOST_DAYS * 86400:
        raise Refused(422, f"until is after now and no later than {SUPPRESS_MOST_DAYS} days from now; nothing was "
                           "written")
    if not isinstance(reason, str) or not reason.strip() or len(reason) > 300:
        raise Refused(422, "a suppression says why (at most 300 characters); nothing was written")
    with _lock():
        doc = _read()
        a = next((x for x in doc["alerts"] if x["id"] == alert_id), None)
        if a is None:
            raise Refused(404, f"no alert {str(alert_id)[:40]}")
        doc["suppressions"][a["dedup_key"]] = {"until": iso(t), "reason": reason.strip(), "by": str(by)[:120],
                                               "at": iso(now)}
        a["suppressed_until"] = iso(t)
        _write(doc)
    return shown(a)


def _instant(v: Any) -> Optional[float]:
    try:
        s = str(v).strip()
        d = _dt.datetime.fromisoformat(s[:-1] + "+00:00" if s.endswith("Z") else s)
    except ValueError:
        return None
    if d.tzinfo is None:
        return None
    return d.timestamp()


# ── reading ────────────────────────────────────────────────────────────────────────────────────────────────────────

def false_alert_rate(alerts: List[Dict[str, Any]], rule_id: str) -> Dict[str, Any]:
    """"not a problem" acknowledgements over all acknowledgements of the rule, with its denominator; "not measured"
    under 5 acknowledgements."""
    acks = [a for a in alerts if a.get("rule") == rule_id and a.get("ack_kind") and not a.get("synthetic_record")]
    nap = sum(1 for a in acks if a["ack_kind"] == "not a problem")
    if len(acks) < RATE_FLOOR:
        return {"rule": rule_id, "measured": False, "acks": len(acks),
                "said": NOT_MEASURED.format(n=len(acks), floor=RATE_FLOOR)}
    return {"rule": rule_id, "measured": True, "not_a_problem": nap, "acks": len(acks),
            "said": f"{nap} of {len(acks)} acknowledgements said \"not a problem\""}


def shown(a: Dict[str, Any]) -> Dict[str, Any]:
    return {k: a.get(k) for k in ("id", "rule", "title", "severity", "probe", "ref", "generated_at", "delivered_at",
                                   "delivery", "acknowledged_at", "acknowledged_by", "ack_kind", "recovered_at",
                                   "closed_at", "escalations", "readings", "last_reading_at", "synthetic_record", "day",
                                   "suppressed_until", "kept_past_budget", "channel_records")}


def listing(alert_id: Optional[str] = None, day: Optional[str] = None, limit: int = 100) -> Dict[str, Any]:
    """Open alerts and the most recent ones (or one alert, or one UK day's), each rule's false-alert rate, the day's
    budget used, the platform's cap with where it came from. Reads; writes nothing."""
    doc = _read()
    rows = doc["alerts"]
    if alert_id:
        rows = [a for a in rows if a["id"] == alert_id]
    elif day:
        rows = [a for a in rows if a.get("day") == day]
    else:
        rows = [a for a in rows if is_open(a)] + [a for a in rows if not is_open(a)][-limit:]
    cap, cap_basis = platform_cap()
    today = uk_day(_clock())
    d = doc["days"].get(day or today) or {}
    try:
        rule_ids = sorted(read_rules())
    except (OSError, ValueError):
        rule_ids = sorted({a["rule"] for a in doc["alerts"]})
    return {"alerts": [shown(a) for a in rows][::-1][:max(1, limit)], "open": sum(1 for a in doc["alerts"]
                                                                               if is_open(a)),
            "day": day or today, "day_basis": day_basis(),
            "budget": {"delivered": d.get("delivered", 0), "cap": cap, "cap_basis": cap_basis,
                       "by_rule": d.get("by_rule", {}), "kept": len(d.get("kept", [])),
                       "noisy_rules": d.get("noisy_rules", []), "noisy_rule_problem": NOISY_RULE_MOVES,
                       "noisy_rule_problems": d.get("noisy_rule_problems", {})},
            "false_alert_rates": [false_alert_rate(doc["alerts"], r) for r in rule_ids],
            "basis": ("each alert keeps four facts apart: generated, delivered (an operator's inbox accepted it), "
                      "acknowledged, recovered; one open alert per dedup key")}


def read_doc() -> Dict[str, Any]:
    """The whole store, read strictly (the morning brief reads it)."""
    return _read()


# ── what the morning brief delivers through the same kind (not counted against the budget) ─────────────────────────

def notify_brief(day: str) -> int:
    """"Your morning brief is ready", severity low, to the operators' inboxes: how many accepted it. With ATS stopped
    (mode OFF) nothing is emitted (0): the brief is still written and read on the Operations page (review 1 of A03)."""
    if _stopped():
        return 0
    return _emit_to_operators("Your morning brief is ready", "low", f"brief {day}", f"/api/v1/ops/brief/{day}")


def deliver_digest(day: str) -> Dict[str, Any]:
    """The one digest line for the alerts kept past the budget on a UK day, delivered once (at the next morning
    brief); the day records when. With ATS stopped (mode OFF) nothing is emitted: the stop holds the digest too, and
    the day's kept alerts stay listed (review 1 of A03)."""
    if _stopped():
        return {"day": day, "kept": None, "delivered": False, "said": STOPPED}
    with _lock():
        doc = _read()
        d = doc["days"].get(day)
        if not d or not d.get("kept"):
            return {"day": day, "kept": 0, "delivered": False, "said": "no alert was kept past the budget that day"}
        if d.get("digest_delivered_at"):
            return {"day": day, "kept": len(d["kept"]), "delivered": False,
                    "said": f"the digest line was delivered at {d['digest_delivered_at']}"}
        n = len(d["kept"])
        accepted = _emit_to_operators(f"{n} alert(s) kept past the budget on {day}", "low", f"day {day}",
                                      f"/api/v1/ops/alerts?day={day}")
        if accepted:
            d["digest_delivered_at"] = iso(_clock())
        _write(doc)
    return {"day": day, "kept": n, "delivered": bool(accepted),
            "said": f"accepted by {accepted} operator inbox(es)" if accepted else NOT_ACCEPTED}


# ── the erasure (agentic_core/retention.py calls it) ──────────────────────────────────────────────────────────────

def erase(account_id: Optional[str]) -> int:
    """The person's account id taken out of every acknowledgement and suppression ("an erased account"): how many."""
    if not account_id or not store_path().exists():
        return 0
    n = 0
    with _lock():
        doc = _read()
        for a in doc["alerts"]:
            if a.get("acknowledged_by") == account_id:
                a["acknowledged_by"] = "an erased account"
                n += 1
        for s in doc["suppressions"].values():
            if s.get("by") == account_id:
                s["by"] = "an erased account"
                n += 1
        if n:
            _write(doc)
    return n
