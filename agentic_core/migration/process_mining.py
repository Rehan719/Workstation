"""PROCESS MINING AS A SEPARATE AGPL SERVICE, SWITCH OFF (BM-25, W3126; merged round G60; P16.36).

An AGPL process-mining library (PM4Py) runs ONLY as a separate service over loopback, on the OS-07 pattern
(agentic_core/adapters/service.py HEAVY_SERVICES["pm4py"]): its own image, on the Owner's own machine. It is never
imported, linked, copied or vendored into the product, and no product build file, lock or manifest names it (clause 1:
static guards in integration_tests/test_g60_heavy_tools.py read every tracked module and build file). This module
imports nothing of it: it sends a JSON event log and reads a JSON answer. Production use waits on the Owner's licence
choice at release (OD-O4). Its switch, SERVICE_PM4PY, is a protected setting, among contain.SWITCHES, off (clause 3);
recorded fixtures are the default and the only transport any test uses.

MADE-UP EVENT LOGS ONLY (clause 2). discover() sends a log only when log_refusal() passes it: the event-log kit's own
shape with the fixture maker's synthetic marker, word for word; every case id of the form "case-<n>"; every resource
a name of the fixture name list and every value passing the kit's synthetic screen (no real address, number or name);
at most EVENTS_MOST events. A log built from a customer's staged records carries no marker and is refused, whatever it
holds; so is a log that names a mandate. The answer (a directly-follows graph: activities and counted edges) passes
the same screen and is returned, not stored.

Nothing here calls a model, sets a switch, deletes anything or reaches anything but a loopback literal."""
from __future__ import annotations

import pathlib
import re
from typing import Any, Dict, List, Optional

from agentic_core.adapters import recorded as R
from agentic_core.adapters import service as SV

SERVICE = "pm4py"
SEND = ("POST", "/discover")
LOG_KIT = "event-log/1"
EVENTS_MOST = 10_000
CASE = re.compile(r"^case-\d{1,6}$")
ACTIVITY = re.compile(r"^[A-Za-z][A-Za-z ]{0,60}$")
STAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
EVENT_KEYS = {"case", "activity", "timestamp", "resource"}
ROOT = pathlib.Path(__file__).resolve().parents[2]
ACTIVITIES = ("Receive order", "Check stock", "Pick items", "Pack parcel", "Send invoice", "Receive payment")


class Refused(ValueError):
    def __init__(self, why: str, status: int = 422):
        super().__init__(why)
        self.status = status


def client(*, live: bool = False, host: str = "127.0.0.1", recording: Optional[Dict[str, Any]] = None) -> SV.Client:
    svc = SV.HEAVY_SERVICES[SERVICE]
    if live:
        return SV.Client(svc, live=True, host=host)
    return SV.Client(svc, recording=recording if recording is not None else R.load(ROOT / svc.recording))


def synthetic_log(cases: int = 3) -> Dict[str, Any]:
    """A made-up event log: each case walks the same small order process; resources from the fixture name list."""
    events: List[Dict[str, Any]] = []
    for c in range(1, int(cases) + 1):
        steps = ACTIVITIES if c % 3 else ACTIVITIES[:2] + ACTIVITIES[3:]
        for i, a in enumerate(steps):
            events.append({"case": f"case-{c}", "activity": a,
                           "timestamp": f"2026-11-{c:02d}T{9 + i:02d}:00:00Z",
                           "resource": R.FIRST_NAMES[(c + i) % len(R.FIRST_NAMES)]})
    return {"kit": LOG_KIT, "marker": R.MARKER, "events": events}


def log_refusal(log: Any) -> Optional[str]:
    """Why this event log may not be sent, or None (clause 2). Names the field, never a value."""
    if not isinstance(log, dict) or log.get("kit") != LOG_KIT:
        return f"an event log is the kit's own ({LOG_KIT})"
    if log.get("marker") != R.MARKER:
        return "synthetic event logs only: a log without the fixture maker's marker is refused"
    if set(log) - {"kit", "marker", "events"}:
        return "an event log holds its kit, its marker and its events only (no mandate, source or customer field)"
    ev = log.get("events")
    if not isinstance(ev, list) or not ev or len(ev) > EVENTS_MOST:
        return f"an event log holds 1 to {EVENTS_MOST} events"
    for e in ev:
        if not isinstance(e, dict) or set(e) != EVENT_KEYS:
            return "an event is {case, activity, timestamp, resource}"
        if not isinstance(e["case"], str) or not CASE.match(e["case"]):
            return "a case id is case-<n>"
        if not isinstance(e["activity"], str) or not ACTIVITY.match(e["activity"]):
            return "an activity is a short plain name"
        if not isinstance(e["timestamp"], str) or not STAMP.match(e["timestamp"]):
            return "a timestamp is YYYY-MM-DDTHH:MM:SSZ"
        if e["resource"] not in R.FIRST_NAMES:
            return "a resource is a name of the fixture name list (synthetic only)"
    why = R.synthetic_refusal(ev, ("resource",), ())
    if why:
        return f"synthetic event logs only ({why})"
    return None


def discover(log: Any, cl: SV.Client) -> Dict[str, Any]:
    """A directly-follows graph of a synthetic event log, from the separate service (recorded, or live on the
    Owner's switch)."""
    why = log_refusal(log)
    if why:
        raise Refused(why, 422)
    if not isinstance(cl, SV.Client) or cl.svc.name != SERVICE:
        raise Refused("a log is sent only to the process-mining service's client")
    try:
        ans = cl.send(SEND[0], SEND[1], body=log)
    except R.Unrecorded:
        raise Refused("no model was answered for this log: nothing is guessed", 404) from None
    if not isinstance(ans, dict) or not isinstance(ans.get("activities"), list) \
            or not isinstance(ans.get("edges"), list):
        raise Refused("the service's answer is not a directly-follows graph", 502)
    return {"kind": "directly-follows graph", "activities": ans["activities"], "edges": ans["edges"],
            "events": len(log["events"]), "data_class": SV.DATA_CLASS, "licence_boundary": SV.LICENCE_BOUNDARY}
