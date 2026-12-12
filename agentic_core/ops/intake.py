"""WHERE INCIDENTS COME FROM: THE REAL WRITERS THAT EXIST, EACH WIRED BY ONE CALL (W2107, P8.7 clause 3; merged round
G06, absorbing A04).

note() is the one call each writer makes. It never raises into its caller and writes nothing: it puts the event (a
source, a service id, a failure class, a severity, a record's id or a route group, the request's id) into this
process's bounded queue (QUEUE_CAP, the oldest dropped first and counted). drain(), on the beat (the job kind
ops.observe, agentic_core/ops/observations.py), turns each queued event into an incident (agentic_core/ops/incidents.py:
attached to the open incident of its service and failure class, or a new one) and then runs the incidents' time box.
A restart forgets what was queued and not drained, as the observations' restart row says of every in-memory signal;
nothing queued is a person's words.

THE SOURCES (SOURCES below names each writer and where its one call is):
  route_failure    an unhandled exception at the application boundary (agentic_core/app_mvp.py, beside the outcome
                   ledger's route_failure row and the chain's line; the same request id)
  immune           an error the immune system recorded (agentic_core/organism/immune.py record()); a compliance
                   regression arrives here too (the heartbeat records it as "compliance_regression" for its entity)
  circuit_open     a circuit that opened (agentic_core/organism/self_healing.py record_failure)
  heartbeat_step   a beat step that failed or reported its own failure (agentic_core/organism/heartbeat.py)
  strict_read      a store the strict reader refused (agentic_core/config.py StoreUnavailable)
  work_budget      the work budget's gate holding (agentic_core/molecular/work_budget.py gate)
  alert            a probe's alert opened (agentic_core/ops/alerts.py)
  ticket           a person's ticket escalated or reopened (agentic_core/api/support.py)
  CI runs and container events are not assessed in the product (incidents.NOT_ASSESSED).

With ATS stopped (mode OFF) drain() evaluates nothing: the queue keeps its bounded events until the mode is raised.
"""
from __future__ import annotations

import re
import threading
import time
from collections import deque
from typing import Any, Deque, Dict, List, Optional

QUEUE_CAP = 1000
SOURCES = {
    "route_failure": ("agentic_core/app_mvp.py", "high"),
    "immune": ("agentic_core/organism/immune.py", "medium"),
    "circuit_open": ("agentic_core/organism/self_healing.py", "high"),
    "heartbeat_step": ("agentic_core/organism/heartbeat.py", "medium"),
    "strict_read": ("agentic_core/config.py", "high"),
    "work_budget": ("agentic_core/molecular/work_budget.py", "low"),
    "alert": ("agentic_core/ops/alerts.py", None),
    "ticket": ("agentic_core/api/support.py", "medium"),
}
_SAFE = re.compile(r"[^A-Za-z0-9_.:/|@ -]")
_QUEUE: Deque[Dict[str, Any]] = deque(maxlen=QUEUE_CAP)
_LOCK = threading.Lock()
_DROPPED = [0]


def _clean(v: Any, n: int) -> str:
    return _SAFE.sub("_", str(v))[:n]


def note(source: str, service: Any, failure_class: Any, severity: Optional[str] = None, ref: Any = None,
         synthetic: bool = False) -> None:
    """One event of a real writer, queued for the next drain. Never raises; writes nothing."""
    try:
        if source not in SOURCES:
            return
        rid = None
        try:
            from agentic_core.ops.observations import current_request_id
            rid = current_request_id()
        except Exception:                               # noqa: BLE001 - no request: none
            rid = None
        ev = {"source": source, "service": _clean(service, 160) or "unknown", "failure_class":
              _clean(failure_class, 120) or "unknown", "severity": severity or SOURCES[source][1] or "medium",
              "ref": (_clean(ref, 160) if ref is not None else None), "request_id": rid, "at": time.time(),
              "made_up": bool(synthetic)}
        with _LOCK:
            if len(_QUEUE) == QUEUE_CAP:
                _DROPPED[0] += 1
            _QUEUE.append(ev)
    except Exception:                                   # noqa: BLE001 - a writer is never failed by its note
        return


def pending() -> Dict[str, Any]:
    with _LOCK:
        return {"queued": len(_QUEUE), "dropped_since_start": _DROPPED[0], "cap": QUEUE_CAP}


def drain(limit: int = QUEUE_CAP) -> Dict[str, Any]:
    """Every queued event into an incident (stops at the first store refusal, the rest kept queued), then the time
    box. With ATS stopped, nothing is evaluated."""
    from agentic_core.ops import incidents, mode
    try:
        if mode.read_mode().get("mode") == "OFF":
            return {"drained": 0, "why": "ATS is stopped (mode OFF): nothing is evaluated", **pending()}
    except Exception:                                   # noqa: BLE001 - an unreadable mode is OFF
        return {"drained": 0, "why": "the ATS mode could not be read: nothing is evaluated", **pending()}
    done: List[str] = []
    opened: List[str] = []
    stopped = None
    for _ in range(max(0, limit)):
        with _LOCK:
            if not _QUEUE:
                break
            ev = _QUEUE.popleft()
        try:
            r = incidents.record_event(ev["source"], ev["service"], ev["failure_class"], ev["severity"], ev["ref"],
                                       ev["request_id"], ev["at"], ev["made_up"])
        except incidents.Refused as exc:
            with _LOCK:
                _QUEUE.appendleft(ev)
            stopped = exc.detail
            break
        done.append(r["incident"])
        if r["opened"]:
            opened.append(r["incident"])
    out: Dict[str, Any] = {"drained": len(done), "opened": opened, "stopped": stopped, **pending()}
    if stopped is None:
        try:
            out["timebox"] = incidents.sweep()
        except incidents.Refused as exc:
            out["timebox"] = {"parked": [], "said": exc.detail}
    return out


def clear() -> None:
    """The guards' reset (a test process's queue)."""
    with _LOCK:
        _QUEUE.clear()
        _DROPPED[0] = 0
