"""READINESS: WHAT CAN ACTUALLY FAIL HERE, READ (W2103, P8.4; merged round A02).

Each probe returns {id, service_id, state, basis, measured_at, took_ms}; one function, overall(), decides the whole.

STATE WORDS: healthy, degraded, unhealthy, unavailable, disabled, stale, unknown, not_assessed.
  healthy       it was read, and what was read is within its floors
  degraded      it was read and works, short of its floors (a volume filling, an open circuit, a holding throttle)
  unhealthy     it was read and fails (a store the strict reader refuses, a chain whose tail does not verify)
  unavailable   it could not be reached at all (the data root is not there; the OS refused the file)
  disabled      it is switched off or stopped on purpose
  stale         its last sign of life is older than it should be (the heartbeat past three intervals)
  unknown       the probe itself failed (its exception's class is said)
  not_assessed  there was nothing to read (a store not yet written, no circuit that carried a call)
"Missing telemetry is not health": nothing unread is ever called healthy.

THE OVERALL is the worst state among the services the criticality table (docs/SERVICE_CRITICALITY.json) names
critical, in this order: healthy, disabled, degraded, stale, unknown, unhealthy, unavailable; unknown and
not_assessed on a critical service make it "unknown", never "healthy". The table's rows are proposed until the Owner
declares them, and the overall's basis says so.

PROBES: data_volume (free space of the data root's volume, floors are settings), stores (each critical store of the
retention register read strictly, read only), chains (both audit chains' last entries verified, whole once a day from
the observation), heartbeat (the last beat's age against its effective interval), circuits (an open provider
circuit), immune (the threat level in this process's memory), work_budget (the throttle's gate) and route_failures
(route_failure rows in the outcome ledger's recent window). /health is not one of them and is never changed.

SETTINGS (read when a probe runs; the Owner's, never set in the tree): OPS_VOLUME_DEGRADED_PERCENT (15),
OPS_VOLUME_UNHEALTHY_PERCENT (5), OPS_VOLUME_UNHEALTHY_FREE_BYTES (2 GiB), OPS_ROUTE_FAILURE_WINDOW_SECONDS (3600),
OPS_ROUTE_FAILURE_DEGRADED (5).
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import shutil
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

STATES = ("healthy", "degraded", "unhealthy", "unavailable", "disabled", "stale", "unknown", "not_assessed")
ORDER = ("healthy", "disabled", "degraded", "stale", "unknown", "unhealthy", "unavailable")
TAIL_ENTRIES = 50
TAIL_BYTES = 4 * 1024 * 1024
STORE_BYTES = 64 * 1024 * 1024
DIR_FILES = 500
STALE_INTERVALS = 3


def _setting(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, "") or default)
    except ValueError:
        return float(default)


def floors() -> Dict[str, float]:
    return {"volume_degraded_percent": _setting("OPS_VOLUME_DEGRADED_PERCENT", 15),
            "volume_unhealthy_percent": _setting("OPS_VOLUME_UNHEALTHY_PERCENT", 5),
            "volume_unhealthy_free_bytes": _setting("OPS_VOLUME_UNHEALTHY_FREE_BYTES", 2 * 1024 ** 3),
            "route_failure_window_seconds": _setting("OPS_ROUTE_FAILURE_WINDOW_SECONDS", 3600),
            "route_failure_degraded": _setting("OPS_ROUTE_FAILURE_DEGRADED", 5)}


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _res(pid: str, service_id: str, state: str, basis: str, **more) -> Dict[str, Any]:
    assert state in STATES, state
    return {"id": pid, "service_id": service_id, "state": state, "basis": basis, **more}


def _root() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(os.path.abspath(str(data_path())))      # a relative DATA_DIR made absolute (Windows too)


# ── the probes ────────────────────────────────────────────────────────────────────────────────────────────────────
def data_volume() -> List[Dict[str, Any]]:
    root, f = _root(), floors()
    if not root.is_dir():
        return [_res("data_volume", "volume:data", "unavailable", "the data root is not there, so nothing can be "
                     "written to it")]
    u = shutil.disk_usage(str(root))
    pct = round(100.0 * u.free / u.total, 2) if u.total else 0.0
    said = (f"free {u.free} of {u.total} bytes ({pct} in a hundred) on the data root's volume; floors: degraded "
            f"under {f['volume_degraded_percent']} in a hundred, unhealthy under {f['volume_unhealthy_percent']} in a "
            f"hundred or under {int(f['volume_unhealthy_free_bytes'])} bytes free (an atomic write needs room for a "
            "temporary copy beside its store)")
    if u.free < f["volume_unhealthy_free_bytes"] or pct < f["volume_unhealthy_percent"]:
        state = "unhealthy"
    elif pct < f["volume_degraded_percent"]:
        state = "degraded"
    else:
        state = "healthy"
    return [_res("data_volume", "volume:data", state, said, free_bytes=u.free, total_bytes=u.total)]


def _critical(kind_prefix: str) -> List[str]:
    from agentic_core.ops import inventory as inv
    table = inv.read_table()
    return sorted(r["service_id"] for r in table["rows"] if r.get("criticality") == "critical"
                  and str(r.get("service_id", "")).startswith(kind_prefix))


def _read_strict(p: pathlib.Path) -> Optional[str]:
    """None when the file is read whole; else why not (the strict reader's reason, or a size over the cap)."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    if p.stat().st_size > STORE_BYTES:
        return f"larger than {STORE_BYTES} bytes: not read here"
    try:
        read_json_strict(p, None)
        return None
    except StoreUnavailable as exc:
        return exc.problem


def stores() -> List[Dict[str, Any]]:
    """Each critical store of the table (but the two chains, which `chains` reads), read strictly, read only."""
    from agentic_core.ops import inventory as inv
    root, out = _root(), []
    for sid in _critical("store:"):
        name = sid[len("store:"):]
        if name in inv.CHAIN_STORES:
            continue
        t0 = time.monotonic()
        p = root / name
        if not p.exists():
            out.append(_res(f"stores:{name}", sid, "not_assessed", "not there yet: a store not yet written; nothing "
                            "was read"))
            continue
        files = sorted(p.rglob("*.json"))[:DIR_FILES] if p.is_dir() else [p]
        if not files:
            out.append(_res(f"stores:{name}", sid, "not_assessed", "a folder with no JSON file in it: nothing was "
                            "read"))
            continue
        bad, unread = [], []
        for f in files:
            try:
                why = _read_strict(f)
            except OSError as exc:
                out.append(_res(f"stores:{name}", sid, "unavailable", f"the system would not hand over "
                                f"{f.relative_to(root).as_posix()} ({type(exc).__name__})"))
                break
            if why and why.startswith("larger than"):
                unread.append(f.relative_to(root).as_posix())
            elif why:
                bad.append(f"{f.relative_to(root).as_posix()}: {why}")
        else:
            took = round((time.monotonic() - t0) * 1000, 1)
            if bad:
                out.append(_res(f"stores:{name}", sid, "unhealthy", "refused by the strict reader: " + "; ".join(
                    bad[:5]), read_ms=took))
            elif unread:
                out.append(_res(f"stores:{name}", sid, "not_assessed", f"{len(unread)} file(s) over the size cap "
                                "were not read", read_ms=took))
            else:
                out.append(_res(f"stores:{name}", sid, "healthy", f"{len(files)} file(s) read whole by the strict "
                                "reader, read only", read_ms=took))
    return out


def _tail_lines(path: str) -> Tuple[List[bytes], bool]:
    """The file's last lines (at most TAIL_BYTES read) and whether the read began at the file's start."""
    with open(path, "rb") as f:
        f.seek(0, os.SEEK_END)
        size = f.tell()
        start = max(0, size - TAIL_BYTES)
        f.seek(start)
        data = f.read()
    lines = data.split(b"\n")
    if start > 0:
        lines = lines[1:]                   # a partial first line
    return [ln for ln in lines if ln.strip()], start == 0


def _anchor_head(path: str) -> Tuple[str, Optional[str]]:
    from agentic_core.integrity import anchor_state
    st = anchor_state(path + ".anchor")
    return st.get("state"), (st.get("anchor") or {}).get("head")


def _native_chain(whole: bool) -> Dict[str, Any]:
    from agentic_core.ueg.logger import _ser_default
    from agentic_core.ueg.registry import ueg_ledger            # the chain's own writer names its file
    path, sid = str(ueg_ledger.log_path), "store:ueg_native_ai.log"
    if not os.path.exists(path):
        return _res("chains:ueg_native_ai.log", sid, "not_assessed", "the native AI log is not there yet: nothing "
                    "was read")
    if whole:
        from agentic_core.ueg.logger import VSBUEGLogger
        d = VSBUEGLogger.__new__(VSBUEGLogger)
        d.log_path = path
        v = d.verify_chain_detail()
        st = "healthy" if v.get("valid") and v.get("anchor_state") == "present" else (
            "degraded" if v.get("valid") else "unhealthy")
        return _res("chains:ueg_native_ai.log", sid, st, "verified whole (once a day): " + str(
            v.get("verified_basis") or v.get("reason") or v.get("outcome")))
    lines, from_start = _tail_lines(path)
    entries = [json.loads(ln) for ln in lines][-TAIL_ENTRIES:]
    prev = "0" * 128 if from_start and len(lines) <= TAIL_ENTRIES else None
    for i, e in enumerate(entries):
        h = hashlib.sha3_512(json.dumps(e["payload"], sort_keys=True, default=_ser_default).encode()).hexdigest()
        if h != e.get("hash"):
            return _res("chains:ueg_native_ai.log", sid, "unhealthy", f"entry {i + 1} of the last {len(entries)} "
                        "does not match its recomputed hash")
        if prev is not None and e["payload"].get("parent_hash") != prev:
            return _res("chains:ueg_native_ai.log", sid, "unhealthy", f"entry {i + 1} of the last {len(entries)} "
                        "does not name the entry before it")
        prev = e["hash"]
    return _anchored("chains:ueg_native_ai.log", sid, path, prev, len(entries))


def _anchored(pid: str, sid: str, path: str, head: Optional[str], n: int) -> Dict[str, Any]:
    state, anchored = _anchor_head(path)
    if n == 0:
        return _res(pid, sid, "not_assessed", "the chain holds no entry yet")
    if state == "present" and anchored != head:
        return _res(pid, sid, "unhealthy", f"the last {n} entries verify, and the chain's head is not the anchored "
                    "head (truncation or rollback suspected)")
    if state != "present":
        return _res(pid, sid, "degraded", f"the last {n} entries verify; the tail anchor is {state}, so truncation "
                    "and rollback are not ruled out")
    return _res(pid, sid, "healthy", f"the last {n} entries verify (each hash recomputed, each naming the one "
                "before it) and the head matches the tail anchor; the whole chain is verified once a day")


def _gaas_chain(whole: bool) -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    from agentic_core.gaas.v5.ueg import UEGLogger, _default_ueg_path
    path, sid = _default_ueg_path(), "store:meta/gaas_v5_ueg.json"
    pid = "chains:meta/gaas_v5_ueg.json"
    if not os.path.exists(path):
        return _res(pid, sid, "not_assessed", "the constitutional ledger is not there yet: nothing was read")
    if os.path.getsize(path) > STORE_BYTES:
        return _res(pid, sid, "not_assessed", f"larger than {STORE_BYTES} bytes: not read here")
    try:
        graph = read_json_strict(path, None, expect=dict)
    except StoreUnavailable as exc:
        return _res(pid, sid, "unhealthy", f"refused by the strict reader: {exc.problem}")
    nodes = graph.get("nodes") if isinstance(graph, dict) else None
    if not isinstance(nodes, list):
        return _res(pid, sid, "unhealthy", "its nodes are not a list")
    if whole:
        v = UEGLogger(path).verify_chain()
        st = "healthy" if v.get("valid") and v.get("anchor_state") == "present" else (
            "degraded" if v.get("valid") else "unhealthy")
        return _res(pid, sid, st, "verified whole (once a day): " + str(v.get("verified_basis") or v.get("reason")))
    tail = nodes[-TAIL_ENTRIES:]
    prev = nodes[-len(tail) - 1].get("hash") if len(nodes) > len(tail) else None
    for n in tail:
        base = {"id": n.get("id"), "timestamp": n.get("timestamp"), "data": n.get("data"),
                "previous_hash": n.get("previous_hash")}
        if n.get("previous_hash") != prev:
            return _res(pid, sid, "unhealthy", f"node {n.get('id')} does not name the node before it")
        if hashlib.sha3_512(json.dumps(base, sort_keys=True).encode("utf-8")).hexdigest() != n.get("hash"):
            return _res(pid, sid, "unhealthy", f"node {n.get('id')} does not match its recomputed hash")
        prev = n.get("hash")
    if tail and graph.get("root_hash") != prev:
        return _res(pid, sid, "unhealthy", "the ledger's root hash is not its last node's hash")
    return _anchored(pid, sid, path, prev, len(tail))


def chains(whole: bool = False) -> List[Dict[str, Any]]:
    return [_native_chain(whole), _gaas_chain(whole)]


def heartbeat() -> List[Dict[str, Any]]:
    from agentic_core.ops import observations as obs
    from agentic_core.organism.heartbeat import heartbeat as hb
    interval = float(hb.effective_interval_seconds())
    limit = STALE_INTERVALS * interval
    last = hb.last_beat
    #  W2006 (A02's found row) - the stop made through the route is recorded with who made it (an account id) and when
    _ls = getattr(hb, "last_stop", None)
    stop_said = ("it is not running (running is false: stopped, or never started in this process); " + (
        f"the last stop in this process was made through {_ls.get('via')} by {_ls.get('by')} at {_ls.get('at')}"
        if isinstance(_ls, dict) else "no stop was made through POST /api/v1/heartbeat/stop in this process"))
    if last is None:
        up = time.monotonic() - obs._PROCESS.started_mono
        if up > limit:
            return [_res("heartbeat", "heartbeat", "stale", f"no beat in this process since it started at "
                         f"{obs._PROCESS.started_at}, more than three intervals ({round(limit)} s) ago"
                         + ("; " + stop_said if not hb.running else ""))]
        return [_res("heartbeat", "heartbeat", "disabled" if not hb.running else "not_assessed",
                     (stop_said if not hb.running else "no beat yet in this process") +
                     f" (it started at {obs._PROCESS.started_at}; a beat from before a restart is not read as this "
                     "process's)")]
    import calendar
    age = time.time() - calendar.timegm(time.strptime(last, "%Y-%m-%dT%H:%M:%SZ"))
    said = f"the last beat was {round(age)} s ago at {last}; the effective interval is {round(interval)} s"
    if age > limit:
        return [_res("heartbeat", "heartbeat", "stale", said + f", so past three intervals ({round(limit)} s)"
                     + ("; " + stop_said if not hb.running else ""), age_seconds=round(age))]
    if not hb.running:
        return [_res("heartbeat", "heartbeat", "disabled", said + "; " + stop_said, age_seconds=round(age))]
    return [_res("heartbeat", "heartbeat", "healthy", said + ", within three intervals", age_seconds=round(age))]


def circuits() -> List[Dict[str, Any]]:
    from agentic_core.ops import inventory as inv
    from agentic_core.organism.self_healing import self_healer
    st = self_healer.status()
    provs = inv.providers()
    by_circuit = {c: p for p, c in provs.items()}
    open_p = sorted(by_circuit[ep] for ep, c in (st.get("circuits") or {}).items()
                    if ep in by_circuit and str(c.get("state", "")).startswith("OPEN"))
    others = sum(1 for ep, c in (st.get("circuits") or {}).items()
                 if ep not in by_circuit and str(c.get("state", "")).startswith("OPEN"))
    scope = " (in this process's memory since it started)"
    if open_p:
        return [_res("circuits", "gateway", "degraded", "open provider circuit(s): " + ", ".join(open_p) +
                     f"; the gateway answers from what remains, the native floor last; {others} other open" + scope)]
    if not st.get("measured_endpoints"):
        return [_res("circuits", "gateway", "not_assessed", "no circuit has carried a call" + scope)]
    return [_res("circuits", "gateway", "healthy", f"no provider circuit is open; {others} other open circuit(s), "
                 f"{st.get('measured_endpoints')} carried calls" + scope)]


def immune() -> List[Dict[str, Any]]:
    from agentic_core.organism.immune import immune as im
    level = str(im.status().get("threat_level"))
    state = {"NOMINAL": "healthy", "CRITICAL": "unhealthy"}.get(level, "degraded")
    return [_res("immune", "check:immune", state, f"threat level {level}, from the failures recorded in this "
                 "process's memory (a restart forgets them)")]


def work_budget() -> List[Dict[str, Any]]:
    from agentic_core.molecular import work_budget as wb
    g = wb.gate()
    sid = "store:work_budget.json"
    if g.get("holds"):
        return [_res("work_budget", sid, "degraded", f"the throttle holds: {g.get('reason')}")]
    if not g.get("enabled"):
        return [_res("work_budget", sid, "disabled", "the work budget's switch is off: nothing is throttled")]
    return [_res("work_budget", sid, "healthy", f"the throttle does not hold ({g.get('basis')})")]


def route_failures() -> List[Dict[str, Any]]:
    from agentic_core.api.operational_excellence import _STORE      # the ledger's own writer names its file
    from agentic_core.config import StoreUnavailable, read_json_strict
    f, p = floors(), pathlib.Path(_STORE)
    sid = "store:operations_outcomes.json"
    if not p.exists():
        return [_res("route_failures", sid, "not_assessed", "the outcome ledger is not there yet: nothing was read")]
    if p.stat().st_size > STORE_BYTES:
        return [_res("route_failures", sid, "not_assessed", f"larger than {STORE_BYTES} bytes: not read here")]
    try:
        rows = read_json_strict(p, [], expect=list)
    except StoreUnavailable as exc:
        return [_res("route_failures", sid, "unhealthy", f"refused by the strict reader: {exc.problem}")]
    since = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - f["route_failure_window_seconds"]))
    n = sum(1 for r in rows if isinstance(r, dict) and r.get("kind") == "route_failure"
            and str(r.get("created_at") or "") >= since)
    state = "degraded" if n > f["route_failure_degraded"] else "healthy"
    return [_res("route_failures", sid, state, f"{n} route failure(s) recorded since {since} (the last "
                 f"{int(f['route_failure_window_seconds'])} s); degraded past {int(f['route_failure_degraded'])}",
                 count=n)]


PROBES: Dict[str, Callable[..., List[Dict[str, Any]]]] = {
    "data_volume": data_volume, "stores": stores, "chains": chains, "heartbeat": heartbeat, "circuits": circuits,
    "immune": immune, "work_budget": work_budget, "route_failures": route_failures}


def run(name: str, fn: Callable[..., List[Dict[str, Any]]], **kw) -> List[Dict[str, Any]]:
    """One probe, timed; a probe that raises is "unknown" with its exception's class, never healthy."""
    t0 = time.monotonic()
    try:
        out = fn(**kw)
    except Exception as exc:                # noqa: BLE001 - said, never substituted
        out = [_res(name, f"probe:{name}", "unknown", f"the probe failed with {type(exc).__name__}; nothing it "
                    "reads was assessed")]
    took = round((time.monotonic() - t0) * 1000, 1)
    at = _now()
    for r in out:
        r.setdefault("measured_at", at)
        r.setdefault("took_ms", took)
    return out


def overall(results: List[Dict[str, Any]], table: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The worst state among the critical services' probes; unknown and not_assessed make it "unknown"."""
    from agentic_core.ops import inventory as inv
    try:
        table = table if table is not None else inv.read_table()
    except inv.Refused as r:
        return {"state": "unknown", "basis": f"the criticality table could not be read ({r}), so no service is "
                "known to be critical and nothing is called healthy", "critical": []}
    crit = {r["service_id"] for r in table["rows"] if r.get("service_id") and r.get("criticality") == "critical"}
    crit_kinds = {r["kind"] for r in table["rows"] if r.get("kind") and r.get("criticality") == "critical"}
    proposed = any(r.get("declared") != "the Owner" for r in table["rows"] if r.get("criticality") == "critical")
    mine = [r for r in results if r["service_id"] in crit or r["service_id"].split(":", 1)[0] in crit_kinds
            or r["service_id"].startswith("probe:") and _probe_is_critical(r["id"], crit)]
    said = (" The critical services are the table's proposed ones: the Owner has not declared them yet (ATS question 3)."
            if proposed else "")
    read = {r["service_id"] for r in mine}
    unprobed = sorted(c for c in crit if c not in read and not (c.startswith("store:") and any(
        r["id"] == "stores" for r in mine)))
    mine = mine + [_res(f"not_probed:{c}", c, "not_assessed", "no probe reads it yet (its health contract is \"none "
                        "yet\")") for c in unprobed]
    if not mine:
        return {"state": "unknown", "basis": "no service is named critical by the table, so nothing is called "
                "healthy." + said, "critical": sorted(crit), "not_probed": []}
    worst = "healthy"
    for r in mine:
        s = "unknown" if r["state"] in ("unknown", "not_assessed") else r["state"]
        if ORDER.index(s) > ORDER.index(worst):
            worst = s
    named = [f"{r['id']} {r['state']}" for r in mine if r["state"] != "healthy"]
    return {"state": worst,
            "basis": (f"the worst of {len(mine)} reading(s) of critical services"
                      + (": " + "; ".join(named) if named else ", each healthy")
                      + ". unknown and not_assessed make the whole unknown, never healthy." + said),
            "critical": sorted(crit), "not_probed": unprobed}


_PROBE_SERVICES = {"data_volume": ("volume:data",), "heartbeat": ("heartbeat",), "circuits": ("gateway",),
                   "immune": ("check:immune",), "work_budget": ("store:work_budget.json",),
                   "route_failures": ("store:operations_outcomes.json",),
                   "chains": ("store:ueg_native_ai.log", "store:meta/gaas_v5_ueg.json")}


def _probe_is_critical(pid: str, crit: set) -> bool:
    """A probe that raised read no service; it counts as critical when any service it reads is (stores: any store)."""
    if pid == "stores":
        return any(c.startswith("store:") for c in crit)
    return any(s in crit for s in _PROBE_SERVICES.get(pid, ()))


def timed_out(seconds: float) -> Dict[str, Any]:
    """The answer when the probes did not finish in time: nothing read, so nothing is called healthy."""
    return {"overall": {"state": "unknown", "basis": f"the probes did not finish within {seconds} s, so nothing is "
                        "called healthy", "critical": [], "not_probed": []},
            "probes": [], "words": list(STATES), "floors": floors(), "measured_at": _now()}


def ready(chains_whole: bool = False) -> Dict[str, Any]:
    """Every probe, and the overall with its basis. Reads only; writes nothing."""
    t0 = time.monotonic()
    results: List[Dict[str, Any]] = []
    for name, fn in PROBES.items():
        results += run(name, fn, **({"whole": chains_whole} if name == "chains" else {}))
    return {"overall": overall(results), "probes": results, "words": list(STATES), "floors": floors(),
            "measured_at": _now(), "took_ms": round((time.monotonic() - t0) * 1000, 1),
            "health_route": "GET /health is unchanged: a constant answer that the process is up, read by the uptime "
                            "check; this readiness is separate and is not it"}
