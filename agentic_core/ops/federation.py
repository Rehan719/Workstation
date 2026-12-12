"""FEDERATED ASSISTANCE: THE PLATFORM SEES AN ENTITY'S INCIDENTS AS COUNTS, UNLESS ITS OWNER CONSENTS (W2117, P8.15
clause 3; merged round G18, absorbing A09).

COUNTS ONLY. The platform's views (GET /api/v1/ops/incidents, the morning brief, the scorecard) show an entity's
incidents as counts of (service kind, failure class) and nothing else: no text, no person, no entity id or name (the
service "compliance:vsb:<id>" is counted as "compliance:vsb"; any entity id in a service or class is cut out). A count
below SUPPRESS_BELOW (5) is never shown as a number: the row says "fewer than 5", and no total is given that would let
a suppressed count be worked out (so every platform figure, count or denominator is taken over the platform's own
records only: platform_only). Records never leave: federation shares counts, never records.

CONSENT. The entity's owner (a person, by account id: owner_ids.person_refusal, never a model or a loop principal)
records a dated consent for ONE incident of their entity: it lasts the days they give, at most MOST_DAYS (30), by
default the setting OPS_SUPPORT_CONSENT_DAYS or 14 (MQ16, ruled 4 Dec); they withdraw it at any time. While it is
current, that incident's record is open to the platform's administrators for whom G08's admin_reach also holds (a
customer business needs its owner's access grant), and every read is logged on the consent (the administrator's
account id, when, what); the entity owner reads that log. Expired or withdrawn, the incident is a count again.

THE STORE is data_path("ops_support_consents.json"): {"consents": [...], "log": [...]}, read whole and strictly,
written atomically under its lock. It holds entity ids, incident ids, account ids and instants; no words.
"""
from __future__ import annotations

import calendar
import os
import pathlib
import re
import time
from typing import Any, Dict, List, Optional

from agentic_core.ops import contracts as C

STORE_NAME = "ops_support_consents.json"
SUPPRESS_BELOW = 5
SUPPRESSED = "fewer than 5"
DAYS_SETTING = "OPS_SUPPORT_CONSENT_DAYS"
DAYS_DEFAULT = 14
MOST_DAYS = 30
LOG_CAP = 5000
ERASED = "an erased account"
_ENTITY = re.compile(r"vsb-[A-Za-z0-9_-]+")
BASIS = ("an entity's incidents are counted by service kind and failure class only (no text, no person, no entity); a "
         "count below 5 is said as \"fewer than 5\"; one incident's record opens to the platform only under its "
         "owner's current consent")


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
        doc = read_json_strict(store_path(), lambda: {"consents": [], "log": []}, expect=dict)
    except StoreUnavailable as e:
        raise Refused(503, f"the consents store could not be read whole ({e.problem}); nothing was opened") from None
    if not isinstance(doc.get("consents"), list) or not isinstance(doc.get("log"), list):
        raise Refused(503, "the consents store is not in its shape; nothing was opened")
    return doc


def _write(doc: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    doc["log"] = doc["log"][-LOG_CAP:]
    atomic_write_json(store_path(), doc)


def _lock():
    from agentic_core.config import store_lock
    return store_lock(store_path())


def default_days() -> int:
    raw = (os.environ.get(DAYS_SETTING) or "").strip()
    return int(raw) if raw.isdigit() and 1 <= int(raw) <= MOST_DAYS else DAYS_DEFAULT


# ── counts ─────────────────────────────────────────────────────────────────────────────────────────────────────────

def service_kind(service: Any) -> str:
    s = str(service or "")
    if s.startswith("compliance:vsb:"):
        return "compliance:vsb"
    return _ENTITY.sub("<entity>", s)[:160]


def counts(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """The entity-scoped records among rows as counts of (service kind, failure class), small counts suppressed; the
    made-up ones counted apart, suppressed the same way."""
    real: Dict[tuple, int] = {}
    made_up = 0
    for r in rows:
        if r.get("scope") != "entity" and not r.get("vsb_id"):
            continue
        if r.get("made_up"):
            made_up += 1
            continue
        k = (service_kind(r.get("service")), _ENTITY.sub("<entity>", str(r.get("failure_class") or ""))[:120])
        real[k] = real.get(k, 0) + 1
    out = [{"service_kind": k[0], "failure_class": k[1],
            "count": (n if n >= SUPPRESS_BELOW else None), **({} if n >= SUPPRESS_BELOW else {"said": SUPPRESSED})}
           for k, n in sorted(real.items())]
    return {"rows": out, "suppressed_below": SUPPRESS_BELOW,
            "made_up_apart": (made_up if made_up >= SUPPRESS_BELOW else (SUPPRESSED if made_up else 0)),
            "basis": BASIS}


def is_entity(r: Any) -> bool:
    """Whether a record is an entity's (its scope or its vsb_id)."""
    return isinstance(r, dict) and (r.get("scope") == "entity" or bool(r.get("vsb_id")))


def platform_only(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Review 1 of G18 - the platform's own records among rows. A platform view's totals, medians and denominators are
    computed over these only: a total that also held an entity's records would give, by difference with the platform's
    listing, a count the federation suppresses."""
    return [r for r in rows if not is_entity(r)]


def window_counts(in_window: List[Dict[str, Any]], every: List[Dict[str, Any]]) -> Dict[str, Any]:
    """counts() of the entity records in a window (a brief's day), each number also suppressed when the same group's
    records OUTSIDE the window are 1 to 4: the all-time view (GET /ops/incidents) shows the group's whole count, and
    the difference of the two would say a suppressed count."""
    out = counts(in_window)
    whole = {(r["service_kind"], r["failure_class"]): r for r in counts(every)["rows"]}
    for r in out["rows"]:
        w = whole.get((r["service_kind"], r["failure_class"]))
        if r["count"] is None:
            continue
        if w is None or w["count"] is None or 0 < w["count"] - r["count"] < SUPPRESS_BELOW:
            r.update(count=None, said=SUPPRESSED)
    return out


def platform_rows(user: Any, rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The rows a platform view lists: every platform record, and an entity's incident only under current consent (each
    one logged as read)."""
    out = []
    for r in rows:
        if r.get("scope") != "entity" and not r.get("vsb_id"):
            out.append(r)
        elif "events" in r and admin_may_read(user, r):
            out.append(r)
    return out


# ── consent ────────────────────────────────────────────────────────────────────────────────────────────────────────

def _current(c: Dict[str, Any], t: float) -> bool:
    return not c.get("withdrawn_at") and (_epoch(c.get("expires_at")) or 0) > t


def current(incident_id: Any, t: Optional[float] = None) -> Optional[Dict[str, Any]]:
    t = _clock() if t is None else t
    return next((c for c in reversed(_read()["consents"]) if c.get("incident") == incident_id and _current(c, t)),
                None)


def _person_owner(user: Any, vsb_id: str) -> str:
    from agentic_core.ops import scope, verify
    if verify.person_refusal(user):
        raise Refused(403, "refused: a consent is the entity owner's own act, made by a person; nothing was written")
    if not scope.owns(user, vsb_id):
        raise scope.NotFound(scope.NOT_FOUND.format(vsb_id=str(vsb_id)[:200]))
    return verify.actor(user)


def grant(user: Any, vsb_id: str, incident_id: str, days: Optional[int] = None) -> Dict[str, Any]:
    """The entity owner's dated consent for one incident of their entity."""
    who = _person_owner(user, vsb_id)
    from agentic_core.ops import incidents, scope
    inc = incidents.get(incident_id)
    if inc is None or inc.get("vsb_id") != vsb_id:
        raise scope.NotFound(scope.NOT_FOUND_RECORD.format(kind="incident", rid=str(incident_id)[:40]))
    n = default_days() if days is None else days
    if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= MOST_DAYS:
        raise Refused(422, f"a consent lasts 1 to {MOST_DAYS} days; nothing was written")
    t = _clock()
    rec = {"id": C.new_id("EntitySupportConsent"), "version": 1, "vsb_id": vsb_id, "incident": inc["id"], "by": who,
           "at": C.now_iso(t), "expires_at": C.now_iso(t + n * 86400), "days": n, "withdrawn_at": None,
           "said": (f"the platform's administrators may read incident {inc['id']} until {C.now_iso(t + n * 86400)} "
                    "or until you withdraw this; every read is logged here")}
    with _lock():
        doc = _read()
        doc["consents"].append(rec)
        _write(doc)
    return rec


def withdraw(user: Any, vsb_id: str, consent_id: str) -> Dict[str, Any]:
    _person_owner(user, vsb_id)
    from agentic_core.ops import scope
    with _lock():
        doc = _read()
        c = next((x for x in doc["consents"] if x.get("id") == consent_id and x.get("vsb_id") == vsb_id), None)
        if c is None:
            raise scope.NotFound(scope.NOT_FOUND_RECORD.format(kind="consent", rid=str(consent_id)[:40]))
        if not c.get("withdrawn_at"):
            c["withdrawn_at"] = C.now_iso(_clock())
            _write(doc)
    return c


def admin_may_read(user: Any, inc: Dict[str, Any]) -> bool:
    """An administrator reads an entity's incident only under its owner's current consent and G08's admin_reach for
    the entity; the read is logged on the consent."""
    vid = inc.get("vsb_id") if isinstance(inc, dict) else None
    if not vid:
        return False
    from agentic_core.auth.core import auth_enabled
    from agentic_core.auth import owner_ids
    if not isinstance(user, dict):
        if auth_enabled():
            return False
        user = {"role": "admin", "username": "the administrator (sign-in is off)"}   # the one person
    try:
        c = current(inc.get("id"))
    except Refused:
        return False                                    # an unreadable consent store opens nothing
    if c is None or c.get("vsb_id") != vid:
        return False
    if not owner_ids.admin_reach(user, vid, "record", "read"):
        return False
    from agentic_core.ops import verify
    with _lock():
        doc = _read()
        doc["log"].append({"consent": c["id"], "vsb_id": vid, "incident": inc.get("id"), "by": verify.actor(user),
                           "at": C.now_iso(_clock()), "what": "read the incident's record"})
        _write(doc)
    return True


def for_entity(vsb_id: str) -> Dict[str, Any]:
    """The entity owner's view: their consents and every read logged under them."""
    doc = _read()
    t = _clock()
    mine = [dict(c, current=_current(c, t)) for c in doc["consents"] if c.get("vsb_id") == vsb_id]
    return {"consents": mine, "reads": [x for x in doc["log"] if x.get("vsb_id") == vsb_id][-200:],
            "default_days": default_days(), "most_days": MOST_DAYS}


def erase(account_id: Optional[str]) -> int:
    if not account_id or not store_path().exists():
        return 0
    n = 0
    with _lock():
        doc = _read()
        for row in doc["consents"] + doc["log"]:
            if row.get("by") == account_id:
                row["by"] = ERASED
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
