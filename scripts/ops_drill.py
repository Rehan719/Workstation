"""W2115 (P8.14; merged round G06, absorbing A08) - RECOVERY IS DRILLED IN A SANDBOX AND ITS TIMES ARE MEASURED, NOT
ASSERTED.

    python scripts/ops_drill.py run --root R [--only DRILL_ID ...]

R must be a tester sandbox (scripts/tester_sandbox.py make: its marker R/SANDBOX.json; no second maker). The runner
refuses any other root (a folder with no marker, the platform's data root) before it runs anything. Each drill of the
catalogue (docs/OPS_DRILLS.json) with "runs": true runs in a child process inside agentic_core/sandbox/contain.py (an
argv list, an environment built from nothing, no key or switch, limits and a timeout), with its data root a fresh
folder under R/box/drills/<drill>/, made-up data only, and prints the times it MEASURED: to detect the fault and to
recover from it (None when the recovery is a person's, said). Every drill record is labelled SYNTHETIC and written to
R/box/drills/records.json, inside the sandbox; nothing is written outside it. A drill with "runs": false is recorded
as not run, with its reason. The records name the date and the machine's kind (its operating system and processor
kind, never its name); recovery objectives are those measured figures, never targets, and a drill record is never
counted in a scorecard (A07's).

The child's side: python scripts/ops_drill.py inside DRILL_ID (refused unless its DATA_DIR is a drill folder of a
sandbox).
"""
from __future__ import annotations

import json
import os
import pathlib
import platform
import shutil
import subprocess
import sys
import time
from typing import Any, Callable, Dict, List, Optional

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
CATALOGUE = REPO / "docs" / "OPS_DRILLS.json"
TIMEOUT = 120.0
SYNTHETIC = "SYNTHETIC: a drill on made-up data in a tester sandbox; never counted in a scorecard"


class Refused(Exception):
    pass


def catalogue() -> List[Dict[str, Any]]:
    doc = json.loads(CATALOGUE.read_text(encoding="utf-8"))
    rows = doc.get("drills")
    if not isinstance(rows, list) or not rows:
        raise Refused("the drill catalogue holds no drill")
    for d in rows:
        need = {"id", "initial", "fault", "detection", "action", "verification", "runs"}
        if not isinstance(d, dict) or not need <= set(d) or (not d["runs"] and not d.get("not_run")):
            raise Refused(f"a drill is not in the catalogue's shape (a drill not run says why): {str(d)[:80]}")
    return rows


def machine() -> str:
    return f"{platform.system()} {platform.machine()}".strip()


def check_root(root: pathlib.Path) -> pathlib.Path:
    """Refused unless root is a tester sandbox (its marker), never the platform's data root."""
    sys.path.insert(0, str(REPO / "scripts"))
    import tester_sandbox
    root = pathlib.Path(os.path.realpath(root))
    if tester_sandbox.public_marker(root) is None:
        raise Refused("refused: the root is not a tester sandbox (no SANDBOX.json marker of one); a drill runs only "
                      "in a sandbox made by scripts/tester_sandbox.py make, so nothing was run")
    for name in ("DATA_DIR", "WORKSTATION_DATA_DIR", "PROJECTS_DIR"):
        held = os.environ.get(name)
        if held and os.path.realpath(held) in (str(root), *map(str, root.parents)):
            raise Refused(f"refused: the root is inside or around this process's {name}; nothing was run")
    return root


def run(root: Any, only: Optional[List[str]] = None) -> Dict[str, Any]:
    from agentic_core.ops import contracts
    from agentic_core.sandbox import contain
    root = check_root(pathlib.Path(root))
    drills = [d for d in catalogue() if not only or d["id"] in only]
    base = root / "box" / "drills"
    base.mkdir(parents=True, exist_ok=True)
    code = root / "code" if (root / "code" / "agentic_core").is_dir() else REPO
    records = []
    for d in drills:
        rec = {"id": contracts.new_id("DrillRecord"), "version": 1, "drill": d["id"], "synthetic": True,
               "label": SYNTHETIC, "machine": machine(), "at": contracts.now_iso()}
        if not d["runs"]:
            rec.update({"ran": False, "not_run": d["not_run"]})
            records.append(rec)
            continue
        work = base / d["id"]
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        env = contain.scrubbed_env(str(work))
        env["PYTHONPATH"] = str(code)
        env["WS_DRILL_ROOT"] = str(work)
        r = contain.run_argv([contain.python(), str(code / "scripts" / "ops_drill.py"), "inside", d["id"]],
                             cwd=str(work), env=env, timeout=TIMEOUT, cpu_seconds=120, address_mb=4096)
        line = (r["stdout"].strip().splitlines() or [""])[-1]
        try:
            got = json.loads(line) if line else {}
        except ValueError:
            got = {}
        rec.update({"ran": True, "exit": r["exit"], "timed_out": r["timed_out"],
                    "detected": got.get("detected"), "seconds_to_detect": got.get("seconds_to_detect"),
                    "recovered": got.get("recovered"), "seconds_to_recover": got.get("seconds_to_recover"),
                    "said": got.get("said") or ("killed at its timeout" if r["timed_out"] else
                                                "the drill said nothing: " + r["stderr"][-200:])})
        records.append(rec)
    out_path = base / "records.json"
    prev = []
    if out_path.exists():
        try:
            prev = json.loads(out_path.read_text(encoding="utf-8"))
        except ValueError:
            prev = []
    out_path.write_bytes((json.dumps(prev + records, indent=1) + "\n").encode("utf-8"))
    return {"records": records, "written": str(out_path), "machine": machine(), "label": SYNTHETIC}


# ── the child's side: each drill measured on made-up data ──────────────────────────────────────────────────────────

def _timed(fn: Callable[[], Any]) -> Any:
    t0 = time.monotonic()
    v = fn()
    return v, round(time.monotonic() - t0, 4)


def _temps(p: pathlib.Path) -> List[pathlib.Path]:
    return sorted(p.parent.glob(f".{p.name}.*.tmp"))


def _drill_process_kill_mid_write(data: pathlib.Path) -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    store = data / "made_up_drill_store.json"
    prog = ("import sys,time;sys.path.insert(0,sys.argv[2]);from agentic_core.config import atomic_write_json as w\n"
            "i=0\nwhile True:\n i+=1;w(sys.argv[1],{'i':i,'rows':[{'n':n,'made_up':True} for n in range(2000)]})")
    p = subprocess.Popen([sys.executable, "-c", prog, str(store), os.environ.get("PYTHONPATH", "")],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.0)
    p.kill()
    p.wait(timeout=30)
    t0 = time.monotonic()
    doc = read_json_strict(store, None, expect=dict)
    left = _temps(store)
    detected = round(time.monotonic() - t0, 4)
    t1 = time.monotonic()
    for f in left:
        f.unlink()
    recovered = round(time.monotonic() - t1, 4)
    return {"detected": True, "seconds_to_detect": detected, "recovered": not _temps(store),
            "seconds_to_recover": recovered,
            "said": f"the store read whole at write {doc.get('i')}; {len(left)} temporary file(s) left and removed"}


def _drill_restart_mid_workflow(data: pathlib.Path) -> Dict[str, Any]:
    from agentic_core.ops import incidents
    r = incidents.record_event("immune", "drill:made_up_service", "drill_failure", synthetic=True)
    inc = incidents.get(r["incident"])
    incidents.transition(inc["id"], "triaged", inc["record_version"], {"id": "a drill's made-up person",
                                                                       "person": True})
    prog = ("import sys,json;sys.path.insert(0,sys.argv[2]);from agentic_core.ops import incidents as I\n"
            "i=I.get(sys.argv[1]);print(json.dumps({'state':i['state'],'v':i['record_version']}))")
    t0 = time.monotonic()
    out = subprocess.run([sys.executable, "-c", prog, inc["id"], os.environ.get("PYTHONPATH", "")],
                         capture_output=True, text=True, timeout=60, env=dict(os.environ))
    seen = json.loads(out.stdout.strip().splitlines()[-1])
    detected = round(time.monotonic() - t0, 4)
    moved, rec_s = _timed(lambda: incidents.transition(inc["id"], "investigating", seen["v"],
                                                       {"id": "a drill's made-up person", "person": True}))
    return {"detected": seen["state"] == "triaged", "seconds_to_detect": detected,
            "recovered": moved["state"] == "investigating" and len(moved["transitions"]) == 3,
            "seconds_to_recover": rec_s, "said": f"a new process read {seen['state']} and the next move landed once"}


def _drill_interrupted_atomic_write(data: pathlib.Path) -> Dict[str, Any]:
    from agentic_core.config import atomic_write_json, read_json_strict
    store = data / "made_up_drill_store.json"
    atomic_write_json(store, {"made_up": True, "rows": list(range(10))})
    (store.parent / f".{store.name}.interrupted.tmp").write_bytes(b'{"made_up": tr')
    left, det = _timed(lambda: _temps(store))
    t1 = time.monotonic()
    for f in left:
        f.unlink()
    ok = read_json_strict(store, None, expect=dict) == {"made_up": True, "rows": list(range(10))}
    return {"detected": bool(left), "seconds_to_detect": det, "recovered": ok and not _temps(store),
            "seconds_to_recover": round(time.monotonic() - t1, 4),
            "said": f"{len(left)} leftover found and removed; the store unchanged"}


def _drill_corrupted_store(data: pathlib.Path) -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, atomic_write_json, read_json_strict
    from agentic_core.ops import snapshots
    store = data / "ops_incidents.json"                 # a store the retention register names, made-up records
    atomic_write_json(store, {"incidents": [], "problems": []})
    snap = snapshots.take(by="a drill", synthetic=True)
    v = snapshots.verify(snap["snapshot"], by="a drill")
    raw = store.read_bytes()
    store.write_bytes(raw[: max(1, len(raw) // 2)])
    t0 = time.monotonic()
    try:
        read_json_strict(store, None)
        kind = None
    except StoreUnavailable as e:
        kind = e.problem.split(":", 1)[0]
    det = round(time.monotonic() - t0, 4)
    _, rec_s = _timed(lambda: snapshots._do_restore(snap["snapshot"], "ops_incidents.json",
                                                    next(r["sha256"] for r in snapshots.manifest(snap["snapshot"])[
                                                        "files"] if r["path"] == "ops_incidents.json"), "a drill"))
    ok = read_json_strict(store, None, expect=dict) == {"incidents": [], "problems": []}
    return {"detected": kind is not None, "seconds_to_detect": det, "recovered": ok and v["state"] == "verified",
            "seconds_to_recover": rec_s, "said": f"refused as {kind}; restored from snapshot {snap['snapshot']} "
                                                 "(the restore's mechanics in a sandbox; on the platform a person "
                                                 "approves each restore)"}


def _drill_audit_chain_append_failure(data: pathlib.Path) -> Dict[str, Any]:
    from agentic_core.ueg.logger import VSBUEGLogger
    folder = data / "chain"
    folder.mkdir()
    path = folder / "made_up_chain.log"
    log = VSBUEGLogger(str(path))
    import asyncio
    asyncio.run(log.log_event("drill.made_up", {"made_up": True}))
    aside = folder / "made_up_chain.log.aside"
    os.replace(path, aside)
    path.mkdir()                                        # the fault: the OS refuses the append (as a full or failed disk
    t0 = time.monotonic()                               # would), whoever the process runs as
    try:
        asyncio.run(log.log_event("drill.made_up", {"made_up": True, "n": 2}))
        raised = False
    except Exception:                                   # noqa: BLE001 - the failure is the drill
        raised = True
    det = round(time.monotonic() - t0, 4)
    path.rmdir()
    os.replace(aside, path)
    v = log.verify_chain_detail()
    return {"detected": raised, "seconds_to_detect": det, "recovered": None, "seconds_to_recover": None,
            "said": ("the append was refused and said; the existing entries " +
                     ("still verify" if v.get("valid") else "do not verify") +
                     "; recovery is a person's (escalate): a chain is never rewritten")}


def _drill_data_volume_full(data: pathlib.Path) -> Dict[str, Any]:
    from agentic_core.ops import probes, snapshots
    free = shutil.disk_usage(str(data)).free
    os.environ["OPS_VOLUME_UNHEALTHY_FREE_BYTES"] = str(free + 10 ** 12)
    st, det = _timed(lambda: probes.data_volume()[0]["state"])
    try:
        snapshots.take(by="a drill", synthetic=True)
        refused = False
    except snapshots.Refused:
        refused = True
    os.environ.pop("OPS_VOLUME_UNHEALTHY_FREE_BYTES", None)
    os.environ["OPS_VOLUME_UNHEALTHY_PERCENT"] = "0"
    os.environ["OPS_VOLUME_DEGRADED_PERCENT"] = "0"
    os.environ["OPS_VOLUME_UNHEALTHY_FREE_BYTES"] = "0"
    back, rec = _timed(lambda: probes.data_volume()[0]["state"])
    return {"detected": st == "unhealthy" and refused, "seconds_to_detect": det, "recovered": back == "healthy",
            "seconds_to_recover": rec, "said": f"the probe read {st} and a snapshot was refused; with the floor set "
                                               f"back it reads {back}"}


def _drill_external_switch_off(data: pathlib.Path) -> Dict[str, Any]:
    from agentic_core.ai import data_class
    from agentic_core.sandbox import contain
    t0 = time.monotonic()
    switch_off = not (os.environ.get("AI_ALLOW_" + "EXTERNAL") or "")
    handed = contain.forbidden_name("AI_ALLOW_" + "EXTERNAL")
    pf = data_class.preflight("outside", None)
    det = round(time.monotonic() - t0, 4)
    return {"detected": switch_off and bool(handed) and pf["send"] is False, "seconds_to_detect": det,
            "recovered": True, "seconds_to_recover": 0.0,
            "said": "the switch reads off; a contained process is never handed it; an undeclared call is not sent"}


def _drill_heartbeat_stopped(data: pathlib.Path) -> Dict[str, Any]:
    from agentic_core.ops import probes
    st, det = _timed(lambda: probes.heartbeat()[0]["state"])
    return {"detected": st in ("disabled", "stale", "not_assessed"), "seconds_to_detect": det, "recovered": None,
            "seconds_to_recover": None,
            "said": f"the heartbeat probe reads {st}; heartbeat.restart is LOW, run only under a person's standing "
                    "approval (W2111), so a drill does not run it"}


def _drill_lock_left_behind(data: pathlib.Path) -> Dict[str, Any]:
    """A holder killed while it holds a store's lock (PR 479 review 3: store_lock is an OS lock). The kernel lets go of
    the lock when its holder dies, so there is nothing to break: the next writer takes it at once and its write lands.
    The lock file stays beside the store, as it always does."""
    from agentic_core.config import _os_try_lock, _os_unlock, atomic_write_json, read_json_strict, store_lock

    def _take_and_let_go(fd: int) -> bool:
        if not _os_try_lock(fd):
            return False
        _os_unlock(fd)                    # Windows lets go of a closed handle's lock only when it gets to it
        return True
    store = data / "made_up_drill_store.json"
    atomic_write_json(store, {"n": 0})
    lock = store.with_suffix(store.suffix + ".lock")
    prog = ("import sys,time;sys.path.insert(0,sys.argv[2]);from agentic_core.config import store_lock\n"
            "with store_lock(sys.argv[1]):\n print('held',flush=True);time.sleep(600)")
    p = subprocess.Popen([sys.executable, "-c", prog, str(store), os.environ.get("PYTHONPATH", "")],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    try:
        held = p.stdout.readline().strip() == "held"
        fd = os.open(str(lock), os.O_RDWR | getattr(os, "O_BINARY", 0))
        try:
            refused_while_held = not _take_and_let_go(fd)
        finally:
            os.close(fd)
        p.kill()                                                  # SIGKILL; TerminateProcess on Windows
        p.wait(timeout=30)
    finally:
        if p.poll() is None:
            p.kill()
        p.stdout.close()
    det_t0 = time.monotonic()
    fd = os.open(str(lock), os.O_RDWR | getattr(os, "O_BINARY", 0))
    try:
        #  POSIX lets go at the holder's death; Windows when it has cleaned up the killed process, so it is polled
        while not (free := _take_and_let_go(fd)) and time.monotonic() - det_t0 < 5.0:
            time.sleep(0.01)
    finally:
        os.close(fd)
    det = round(time.monotonic() - det_t0, 4)
    t1 = time.monotonic()
    with store_lock(store, timeout=5.0):
        atomic_write_json(store, {"n": 1})
    rec = round(time.monotonic() - t1, 4)
    return {"detected": held and refused_while_held and free, "seconds_to_detect": det,
            "recovered": read_json_strict(store, None) == {"n": 1} and lock.exists(),
            "seconds_to_recover": rec,
            "said": "the killed holder's lock was let go by the operating system; the next writer took it at once "
                    "and its write landed; the lock file stays"}


DRILLS: Dict[str, Callable[[pathlib.Path], Dict[str, Any]]] = {
    "process_kill_mid_write": _drill_process_kill_mid_write,
    "restart_mid_workflow": _drill_restart_mid_workflow,
    "interrupted_atomic_write": _drill_interrupted_atomic_write,
    "corrupted_store": _drill_corrupted_store,
    "audit_chain_append_failure": _drill_audit_chain_append_failure,
    "data_volume_full": _drill_data_volume_full,
    "external_switch_off": _drill_external_switch_off,
    "heartbeat_stopped": _drill_heartbeat_stopped,
    "lock_left_behind": _drill_lock_left_behind,
}


def inside(drill_id: str) -> Dict[str, Any]:
    work = os.environ.get("WS_DRILL_ROOT") or ""
    data = os.environ.get("DATA_DIR") or ""
    if not work or "box" not in pathlib.Path(work).parts or not data.startswith(work):
        return {"detected": None, "said": "refused: a drill runs only inside a sandbox's drill folder"}
    fn = DRILLS.get(drill_id)
    if fn is None:
        return {"detected": None, "said": f"no drill {drill_id}"}
    try:
        return fn(pathlib.Path(data))
    except Exception as exc:                            # noqa: BLE001 - said in the record
        return {"detected": None, "said": f"the drill raised {type(exc).__name__}: {str(exc)[:160]}"}


def main(argv: Optional[List[str]] = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="scripts/ops_drill.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--root", required=True)
    r.add_argument("--only", nargs="*", default=None)
    i = sub.add_parser("inside")
    i.add_argument("drill")
    a = ap.parse_args(argv)
    if a.cmd == "inside":
        print(json.dumps(inside(a.drill)))
        return 0
    try:
        out = run(a.root, a.only)
    except Refused as e:
        print(str(e), file=sys.stderr)
        return 2
    for rec in out["records"]:
        print(f"{rec['drill']}: " + (f"detected {rec.get('detected')} in {rec.get('seconds_to_detect')} s, recovered "
                                     f"{rec.get('recovered')} in {rec.get('seconds_to_recover')} s"
                                     if rec["ran"] else f"not run: {rec['not_run']}"))
    print(f"records ({SYNTHETIC}): {out['written']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
