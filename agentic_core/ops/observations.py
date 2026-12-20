"""WHAT ATS SAW, KEPT ACROSS A RESTART (W2103, P8.4; merged round A02).

  the store          ops_observations.json under the data root: one row per observation (the readiness probes'
                     states, the route groups' latency and refusals since the last one, a restart, a clean stop),
                     capped by rows and by bytes (the oldest dropped first) and reporting its own size in every read.
                     It holds no person: no account name, no path parameter, no address, no client-supplied value.
  the restart        the first row this process writes says "restarted at T; in-memory signals before this are lost
                     (immune, nervous, circuits)": those live in a process's memory, and a restart forgets them.
  the request id     RequestIdMiddleware mints an id for every request (never taken from a client's header), sets
                     X-Request-Id on the answer and keeps it in a context variable that the outcome ledger's
                     route_failure row and both audit chains read (one optional field each), so a failure's records
                     can be joined.
  route latency      LatencyMiddleware counts each answer per route group (the module the matched route's handler is
                     written in: no path, so no path parameter), its time, and the refusals (401, 403, 423, and a 404
                     a matched route answered: an ownership check or a missing record, not told apart). The window is
                     emptied into the next observation as count, p50 and p95.
  the observation    observe_on_beat() runs the probes (agentic_core/ops/probes.py) in a thread with a time cap and
                     writes one row; it is called once a beat from the heartbeat until the job queue lands (W2006:
                     the job kind "ops.observe" moves it there).

Neither middleware ever breaks a request on its own failure (they observe; they decide nothing), and neither is
consulted for any decision about who may do what.
"""
from __future__ import annotations

import contextvars
import json
import secrets
import threading
import time
from collections import deque
from typing import Any, Dict, List, Optional

STORE_NAME = "ops_observations.json"
CAP_ROWS = 1000
CAP_BYTES = 1_000_000
SAMPLES_PER_GROUP = 512
OBSERVE_CAP_SECONDS = 20.0
REFUSALS = (401, 403, 423)
NO_ROUTE = "(no route matched)"
RESTART = "restarted at {at}; in-memory signals before this are lost (immune, nervous, circuits)"
CLEAN_STOP = "a clean stop: the server was told to shut down, and the heartbeat was stopped first"
JOB_KIND = "ops.observe"
NOT_A_JOB_YET = "called once a beat from the heartbeat; moves to the job queue (job kind ops.observe) when W2006 lands"
ROUTES_BASIS = ("per route group (the module the matched route's handler is written in), since the last observation: "
                "count, p50 and p95 of the time the application took to answer (milliseconds, over at most the last "
                f"{SAMPLES_PER_GROUP} answers of a group), and refusals: 401, 403 and 423, and a 404 that a matched "
                "route answered (an ownership check or a missing record; the two are not told apart). No path, path "
                "parameter or person is recorded")

_REQUEST_ID: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("ops_request_id", default=None)


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def current_request_id() -> Optional[str]:
    """The id this request was given here, or None outside a request."""
    try:
        return _REQUEST_ID.get()
    except Exception:                       # noqa: BLE001 - never raises into a writer
        return None


# ── the two middlewares (pure ASGI: no body read, no task spawned) ────────────────────────────────────────────────
class RequestIdMiddleware:
    """Mints an id per request (never a client's), sets X-Request-Id on the answer, and keeps it for the records."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            return await self.app(scope, receive, send)
        try:
            rid = secrets.token_hex(8)
            _REQUEST_ID.set(rid)
        except Exception:                   # noqa: BLE001 - fail open: observing never refuses a request
            return await self.app(scope, receive, send)

        async def _send(message):
            if message.get("type") == "http.response.start":
                try:
                    headers = [(k, v) for k, v in (message.get("headers") or []) if k.lower() != b"x-request-id"]
                    headers.append((b"x-request-id", rid.encode("ascii")))
                    message = {**message, "headers": headers}
                except Exception:           # noqa: BLE001
                    pass
            await send(message)
        await self.app(scope, receive, _send)


class _Window:
    """The route groups' answers since the last observation: counts and durations only."""

    def __init__(self):
        self.lock = threading.Lock()
        self.since = _now()
        self.groups: Dict[str, Dict[str, Any]] = {}

    def add(self, group: str, ms: float, status: Optional[int], matched: bool) -> None:
        with self.lock:
            g = self.groups.get(group)
            if g is None:
                g = self.groups[group] = {"count": 0, "samples": deque(maxlen=SAMPLES_PER_GROUP), "refusals": {}}
            g["count"] += 1
            g["samples"].append(ms)
            if status in REFUSALS or (status == 404 and matched):
                k = str(status)
                g["refusals"][k] = g["refusals"].get(k, 0) + 1

    def drain(self) -> Dict[str, Any]:
        with self.lock:
            groups, since = self.groups, self.since
            self.groups, self.since = {}, _now()
        out = {}
        for name, g in sorted(groups.items()):
            s = sorted(g["samples"])
            out[name] = {"count": g["count"], "p50_ms": _rank(s, 0.50), "p95_ms": _rank(s, 0.95),
                         "timed": len(s), "refusals": dict(sorted(g["refusals"].items()))}
        return {"since": since, "until": _now(), "groups": out, "basis": ROUTES_BASIS}


def _rank(s: List[float], q: float) -> Optional[float]:
    """Nearest-rank quantile of the sorted list, or None for no answer (nothing is said of nothing)."""
    if not s:
        return None
    import math
    return round(s[max(0, math.ceil(q * len(s)) - 1)], 3)


_WINDOW = _Window()


def route_group(scope) -> str:
    """The matched route's group: the module its handler is written in, as a census route_group id; no path."""
    ep = scope.get("endpoint")
    mod = getattr(ep, "__module__", None) if ep is not None else None
    return f"route_group:{mod.replace('.', '/')}.py" if mod else NO_ROUTE


class LatencyMiddleware:
    """Times each answer and counts the refusals, per route group, into the window."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            return await self.app(scope, receive, send)
        t0 = time.monotonic()
        seen: Dict[str, Any] = {}

        async def _send(message):
            if message.get("type") == "http.response.start" and "status" not in seen:
                seen["status"] = message.get("status")
            await send(message)
        try:
            await self.app(scope, receive, _send)
        except Exception:
            seen.setdefault("status", 500)
            raise
        finally:
            try:
                _WINDOW.add(route_group(scope), (time.monotonic() - t0) * 1000.0, seen.get("status"),
                            scope.get("endpoint") is not None)
            except Exception:               # noqa: BLE001 - a failure to observe is never a failure to serve
                pass


# ── the store ─────────────────────────────────────────────────────────────────────────────────────────────────────
class _Process:
    def __init__(self):
        self.started_at = _now()
        self.started_mono = time.monotonic()
        self.wrote = False
        self.last_write_error: Optional[str] = None
        self.last_whole_verify_mono: Optional[float] = None


_PROCESS = _Process()


def store_path():
    from agentic_core.config import data_path
    return data_path(STORE_NAME)


def _size(rows: List[Dict[str, Any]], raw: Optional[int] = None) -> Dict[str, Any]:
    return {"rows": len(rows), "bytes": raw if raw is not None else len(json.dumps(rows)),
            "cap_rows": CAP_ROWS, "cap_bytes": CAP_BYTES,
            "basis": "the oldest rows are dropped first once either cap is reached"}


def record(kind: str, body: Dict[str, Any]) -> Dict[str, Any]:
    """Appends one observation under the store's lock, read strictly (an unreadable store is kept as it is and
    nothing is written), the oldest dropped to stay within both caps. Never raises: {"written": bool, ...}."""
    from agentic_core.config import StoreUnavailable, atomic_write_json, read_json_strict, store_lock
    row = {"at": _now(), "kind": kind, **body}
    if not _PROCESS.wrote:
        row["restart"] = RESTART.format(at=_PROCESS.started_at)
    p = store_path()
    try:
        with store_lock(p):
            rows = read_json_strict(p, [], expect=list)
            rows.append(row)
            dropped = 0
            while len(rows) > CAP_ROWS:
                rows.pop(0)
                dropped += 1
            while len(rows) > 1 and len(json.dumps(rows)) > CAP_BYTES:
                rows.pop(0)
                dropped += 1
            atomic_write_json(p, rows, indent=None)
        _PROCESS.wrote = True
        _PROCESS.last_write_error = None
        return {"written": True, "dropped": dropped, "size": _size(rows)}
    except StoreUnavailable as exc:
        _PROCESS.last_write_error = f"the store could not be read whole ({exc.problem}); nothing was written"
    except Exception as exc:                # noqa: BLE001 - a full volume refuses the write; said, never raised
        _PROCESS.last_write_error = f"{type(exc).__name__}: nothing was written"
    return {"written": False, "why": _PROCESS.last_write_error}


def trim() -> int:
    """W2110 (P8.9, the typed action ops.trim_own_store) - the oldest rows past either cap dropped, as record() drops
    them, under the store's lock (a store that cannot be read whole raises: nothing is written). Returns how many."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    p = store_path()
    with store_lock(p):
        rows = read_json_strict(p, [], expect=list)
        n = len(rows)
        rows = rows[-CAP_ROWS:]
        while len(rows) > 1 and len(json.dumps(rows)) > CAP_BYTES:
            rows.pop(0)
        if len(rows) != n:
            atomic_write_json(p, rows, indent=None)
    return n - len(rows)


def read(limit: int = 50) -> Dict[str, Any]:
    """The last `limit` observations, with the store's size; an unreadable store is said, never read as empty."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    p = store_path()
    try:
        rows = read_json_strict(p, [], expect=list)
        raw = p.stat().st_size if p.exists() else 0
    except StoreUnavailable as exc:
        return {"rows": None, "size": None, "unreadable": f"the store could not be read whole ({exc.problem})"}
    return {"rows": rows[-max(0, int(limit)):] if limit else [], "size": _size(rows, raw),
            "process_started_at": _PROCESS.started_at, "last_write_error": _PROCESS.last_write_error}


def observe(chains_whole: bool = False) -> Dict[str, Any]:
    """One observation: the readiness probes (agentic_core/ops/probes.py) and the route window, written as a row."""
    from agentic_core.ops import probes
    ready = probes.ready(chains_whole=chains_whole)
    body = {"job": NOT_A_JOB_YET,
            "readiness": {"overall": ready["overall"]["state"], "basis": ready["overall"]["basis"],
                          "probes": [{k: p.get(k) for k in ("id", "service_id", "state", "basis", "took_ms")}
                                     for p in ready["probes"]]},
            "routes": _WINDOW.drain()}
    out = record("beat", body)
    #  W2104 (merged round A03, P8.5) - the observation's readings against ATS's alert rules (agentic_core/ops/alerts.py):
    #  told, never acted on; a failure is said in the answer and never stops the observation
    try:
        from agentic_core.ops import alerts
        out["alerts"] = alerts.evaluate({"readiness": body["readiness"]})
    except Exception as exc:                # noqa: BLE001 - said, never raised
        out["alerts"] = {"evaluated": False, "why": f"{type(exc).__name__}: nothing was evaluated"}
    #  W2107 (merged round G06, P8.7 clause 3) - the events the real writers queued become incidents (attached to the
    #  open one of their service and failure class), then the incidents' time box; said, never raised
    try:
        from agentic_core.ops import intake
        out["incidents"] = intake.drain()
    except Exception as exc:                # noqa: BLE001 - said, never raised
        out["incidents"] = {"drained": 0, "why": f"{type(exc).__name__}: nothing was drained"}
    return out


async def observe_on_beat() -> Dict[str, Any]:
    """The heartbeat's one call (until W2006): observe() in a thread, capped in time, so no strict read of a large
    store runs on the event loop; once a day the chains are verified whole instead of by their tails."""
    import asyncio
    now = time.monotonic()
    whole = _PROCESS.last_whole_verify_mono is None or now - _PROCESS.last_whole_verify_mono > 86400
    if whole:
        _PROCESS.last_whole_verify_mono = now
    return await asyncio.wait_for(asyncio.to_thread(observe, whole), timeout=OBSERVE_CAP_SECONDS)


def record_clean_stop() -> Dict[str, Any]:
    """The shutdown handler's row: the stop was asked for and the heartbeat stopped first."""
    return record("clean_stop", {"said": CLEAN_STOP, "routes": _WINDOW.drain()})
