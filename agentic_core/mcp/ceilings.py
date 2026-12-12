"""W2905 (MCP-A05, P14.7; merged round G10) - THE CEILINGS on outbound MCP calls. NON-OPTIONAL: fixed here, read from
no setting, and held whatever WORKSTATION_WORK_BUDGET says (the work budget on or off changes none of them).

  CALL_SECONDS       a call's whole time, launch to answer                                  30 s
  RESULT_BYTES       an answer's size (a row's own max_result_bytes may be smaller)          256 KB
  STAGES_PER_RUN     MCP stages in one composition run                                       6
  ROW_PER_HOUR       calls to one row in any hour (a row's own max_calls_per_hour, if lower) 30
  ROW_PER_DAY        calls to one row in any 24 hours                                        200
  PLATFORM_PER_HOUR  calls to every row together in any hour                                 60
  CHILDREN           server processes running at once                                        2
  DEPTH              a call made while another is running in this context is refused          1

A CALL IS COUNTED WHEN IT IS TAKEN, before its server starts, and never uncounted: a call whose consumption is not
reported (an outcome not known, a timeout, a crash) counts exactly as one that answered. The store,
data_path("mcp", "ceilings.json"), under store_lock, keeps the instants of the last 24 hours' calls by row and the
processes running (each with its holder, so a dead holder's slot is not held for ever). A store that cannot be read
whole refuses every call (fail closed)."""
from __future__ import annotations

import contextvars
import datetime
from contextlib import contextmanager
from typing import Any, Dict, Iterator, Optional

CALL_SECONDS = 30
RESULT_BYTES = 256 * 1024
STAGES_PER_RUN = 6
ROW_PER_HOUR = 30
ROW_PER_DAY = 200
PLATFORM_PER_HOUR = 60
CHILDREN = 2
DEPTH = 1
STORE = ("mcp", "ceilings.json")
#  set by the fabric for a composition run: how many MCP stages the run holds (None outside a run: one stage)
RUN_STAGES: contextvars.ContextVar = contextvars.ContextVar("mcp_run_stages", default=None)
_DEPTH: contextvars.ContextVar = contextvars.ContextVar("mcp_call_depth", default=0)


class Over(Exception):
    """A ceiling refused the call; nothing was started. `ceiling` names which."""

    def __init__(self, ceiling: str, why: str):
        super().__init__(why)
        self.ceiling, self.why = ceiling, why


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def _iso(t: datetime.datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _at(s: Any) -> Optional[datetime.datetime]:
    try:
        return datetime.datetime.strptime(str(s), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        return None


def store_path():
    from agentic_core.config import data_path
    return data_path(*STORE)


def _new() -> Dict[str, Any]:
    return {"calls": [], "running": {},
            "about": "W2905: the outbound MCP calls of the last 24 hours (row and instant) and the server processes "
                     "running; counted when taken, never uncounted"}


def _read() -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    d = read_json_strict(store_path(), _new, expect=dict)
    for k, v in _new().items():
        d.setdefault(k, v)
    return d


def row_hourly(row: Dict[str, Any]) -> int:
    own = (row.get("caps") or {}).get("max_calls_per_hour")
    return min(ROW_PER_HOUR, own) if isinstance(own, int) and own > 0 else ROW_PER_HOUR


def result_bytes(row: Dict[str, Any]) -> int:
    own = (row.get("caps") or {}).get("max_result_bytes")
    return min(RESULT_BYTES, own) if isinstance(own, int) and own > 0 else RESULT_BYTES


def call_seconds(row: Dict[str, Any]) -> float:
    own = (row.get("timeouts") or {}).get("call_s")
    return float(min(CALL_SECONDS, own)) if isinstance(own, int) and own > 0 else float(CALL_SECONDS)


def stages_refusal() -> Optional[str]:
    n = RUN_STAGES.get()
    if n is not None and n > STAGES_PER_RUN:
        return f"a composition run holds {n} MCP stages; at most {STAGES_PER_RUN} run"
    return None


def depth_refusal() -> Optional[str]:
    if _DEPTH.get() >= DEPTH:
        return f"an MCP call made inside another (depth {_DEPTH.get() + 1}); the depth is at most {DEPTH}"
    return None


def take(row: Dict[str, Any]) -> None:
    """Count one call to this row now, or raise Over (nothing counted). Under the store's lock."""
    from agentic_core.config import StoreUnavailable, atomic_write_json, store_lock
    why = stages_refusal()
    if why:
        raise Over("stages_per_run", why)
    why = depth_refusal()
    if why:
        raise Over("depth", why)
    rid = str(row.get("id"))
    t = _now()
    p = store_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        with store_lock(p):
            d = _read()
            calls = [c for c in d["calls"] if isinstance(c, dict) and (_at(c.get("at")) or t) > t
                     - datetime.timedelta(days=1)]
            hour = [c for c in calls if (_at(c.get("at")) or t) > t - datetime.timedelta(hours=1)]
            mine_h = sum(1 for c in hour if c.get("row") == rid)
            mine_d = sum(1 for c in calls if c.get("row") == rid)
            if len(hour) >= PLATFORM_PER_HOUR:
                raise Over("platform_per_hour", f"{len(hour)} MCP calls in the last hour, the platform's ceiling of "
                                                f"{PLATFORM_PER_HOUR}")
            if mine_h >= row_hourly(row):
                raise Over("row_per_hour", f"{mine_h} calls to {rid} in the last hour, its ceiling of "
                                           f"{row_hourly(row)}")
            if mine_d >= ROW_PER_DAY:
                raise Over("row_per_day", f"{mine_d} calls to {rid} in 24 hours, its ceiling of {ROW_PER_DAY}")
            calls.append({"at": _iso(t), "row": rid})
            d["calls"] = calls
            atomic_write_json(p, d)
    except StoreUnavailable as e:
        raise Over("store", f"the ceilings' store could not be read whole ({e.problem}); nothing was called") from None


def daily_refusal(row_id: str) -> Optional[str]:
    """Admission's last step: the row's 24-hour count already at its ceiling (read only; take() counts)."""
    try:
        d = _read()
    except Exception as e:                              # noqa: BLE001 - unread is not room
        return f"the ceilings' store could not be read whole ({e.__class__.__name__})"
    t = _now()
    n = sum(1 for c in d["calls"] if isinstance(c, dict) and c.get("row") == row_id
            and (_at(c.get("at")) or t) > t - datetime.timedelta(days=1))
    return f"{n} calls to {row_id} in 24 hours, its ceiling of {ROW_PER_DAY}" if n >= ROW_PER_DAY else None


def _alive(h: Any) -> bool:
    from agentic_core.organism import jobs
    try:
        return isinstance(h, dict) and (h.get("host") != jobs.this_holder().get("host") or jobs._alive(h))
    except Exception:                                   # noqa: BLE001 - a holder that cannot be read still holds
        return True


@contextmanager
def child(token: str) -> Iterator[None]:
    """One server process slot (at most CHILDREN at once, dead holders' slots freed) and the depth, for one call."""
    from agentic_core.config import StoreUnavailable, atomic_write_json, store_lock
    from agentic_core.organism import jobs
    if _DEPTH.get() >= DEPTH:
        raise Over("depth", depth_refusal() or "depth")
    p = store_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        with store_lock(p):
            d = _read()
            live = {k: v for k, v in d["running"].items() if _alive((v or {}).get("holder"))}
            if len(live) >= CHILDREN:
                raise Over("children", f"{len(live)} MCP server processes are running, the ceiling of {CHILDREN}")
            live[token] = {"holder": jobs.this_holder(), "at": _iso(_now())}
            d["running"] = live
            atomic_write_json(p, d)
    except StoreUnavailable as e:
        raise Over("store", f"the ceilings' store could not be read whole ({e.problem}); nothing was called") from None
    depth = _DEPTH.set(_DEPTH.get() + 1)
    try:
        yield
    finally:
        _DEPTH.reset(depth)
        try:
            with store_lock(p):
                d = _read()
                d["running"].pop(token, None)
                atomic_write_json(p, d)
        except Exception:                               # noqa: BLE001 - a dead holder's slot is freed by the next
            pass
