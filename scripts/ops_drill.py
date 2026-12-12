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

W2118 (P8.16 clause 2; merged round G18, absorbing A10) - THE REHEARSAL.

    python scripts/ops_drill.py rehearse --root R

The same runner, the same refusal of any root that is not a tester sandbox, the same envelope. The twenty scenarios of
docs/OPS_REHEARSAL.json run in ONE contained child (python scripts/ops_drill.py inside-rehearsal) whose data root is a
fresh folder R/box/rehearsal/, with MADE-UP people and MADE-UP entities only, never a live one: two made-up owners
with an entity each, three made-up administrators, a made-up loop principal. Inside that child only, the people are
signed in by standing the sign-in check in for the made-up users store (_made_up_people(); no switch is read or
written, nothing outside the sandbox is touched, and the child refuses to run anywhere but a sandbox's rehearsal
folder). Each scenario's record keeps the catalogue's initial state, fault, expected outcome, detection,
investigation, decision, action, verification and recovery, with what was OBSERVED, PASS or FAIL, and the defects it
found (a FAIL names its defect, for a register row). Records are labelled SYNTHETIC, written to
R/box/rehearsal/records.json, inside the sandbox, and never counted in a scorecard. The five lab governance rows are
recorded as not run, with why. The act_low line says whether ACT_LOW may be PROPOSED to the Owner (no unexplained
FAIL); nothing here proposes or raises it.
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
REHEARSAL = REPO / "docs" / "OPS_REHEARSAL.json"
REHEARSAL_SYNTHETIC = ("SYNTHETIC: a rehearsal on made-up people and made-up entities in a tester sandbox; never counted "
                       "in a scorecard")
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


# ── W2118: the rehearsal ───────────────────────────────────────────────────────────────────────────────────────────

def rehearsal_catalogue() -> Dict[str, Any]:
    doc = json.loads(REHEARSAL.read_text(encoding="utf-8"))
    need = {"id", "scenario", "initial", "fault", "expected", "detection", "investigation", "decision", "action",
            "verification", "recovery", "runs"}
    rows = doc.get("scenarios")
    if not isinstance(rows, list) or len(rows) != 20:
        raise Refused("the rehearsal catalogue holds twenty scenarios")
    for r in rows:
        if not isinstance(r, dict) or not need <= set(r):
            raise Refused(f"a scenario is not in the catalogue's shape: {str(r)[:80]}")
    for r in doc.get("lab_governance") or []:
        if r.get("runs") is not False or not r.get("not_run"):
            raise Refused("a lab governance row is recorded as not run, with why")
    return doc


def act_low_line(records: List[Dict[str, Any]]) -> str:
    fails = [r["scenario"] for r in records if r.get("ran") and r.get("result") != "PASS"]
    if fails:
        return (f"ACT_LOW is not proposed: {len(fails)} scenario(s) did not hold ({', '.join(fails)}); each is a "
                "defect for a register row")
    return ("ACT_LOW may be proposed to the Owner: every scenario held. Proposing it is the Owner's to ask for, and "
            "raising it is a Board-ratified Change Control change; nothing here does either")


def rehearse(root: Any) -> Dict[str, Any]:
    from agentic_core.ops import contracts
    from agentic_core.sandbox import contain
    root = check_root(pathlib.Path(root))
    cat = rehearsal_catalogue()
    base = root / "box" / "rehearsal"
    shutil.rmtree(base, ignore_errors=True)
    base.mkdir(parents=True)
    code = root / "code" if (root / "code" / "agentic_core").is_dir() else REPO
    env = contain.scrubbed_env(str(base))
    env["PYTHONPATH"] = str(code)
    env["WS_DRILL_ROOT"] = str(base)
    r = contain.run_argv([contain.python(), str(code / "scripts" / "ops_drill.py"), "inside-rehearsal"],
                         cwd=str(base), env=env, timeout=TIMEOUT * 4, cpu_seconds=480, address_mb=4096)
    line = (r["stdout"].strip().splitlines() or [""])[-1]
    try:
        got = json.loads(line) if line else {}
    except ValueError:
        got = {}
    seen = got.get("scenarios") if isinstance(got, dict) else None
    seen = seen if isinstance(seen, dict) else {}
    records = []
    for sc in cat["scenarios"]:
        o = seen.get(sc["scenario"]) or {"result": "FAIL", "observed": (
            "the rehearsal said nothing for this scenario: " + (got.get("said") if isinstance(got, dict) and
                                                                 got.get("said") else r["stderr"][-200:]))}
        rec = {"id": contracts.new_id("DrillRecord"), "version": 1, "drill": f"rehearsal:{sc['id']}",
               "scenario": sc["scenario"], "synthetic": True, "label": REHEARSAL_SYNTHETIC, "machine": machine(),
               "at": contracts.now_iso(), "ran": True,
               **{k: sc[k] for k in ("initial", "fault", "expected", "detection", "investigation", "decision", "action",
                                     "verification", "recovery")},
               "observed": str(o.get("observed") or "")[:600], "result": o.get("result") if o.get("result") in
               ("PASS", "FAIL") else "FAIL", "defects": [str(d)[:300] for d in (o.get("defects") or [])][:10]}
        if rec["result"] == "FAIL" and not rec["defects"]:
            rec["defects"] = [f"{sc['scenario']}: expected {sc['expected']}; observed {rec['observed'][:200]}"]
        records.append(rec)
    for lab in cat.get("lab_governance") or []:
        records.append({"id": contracts.new_id("DrillRecord"), "version": 1, "drill": f"rehearsal:{lab['id']}",
                        "scenario": lab["scenario"], "synthetic": True, "label": REHEARSAL_SYNTHETIC,
                        "machine": machine(), "at": contracts.now_iso(), "ran": False, "not_run": lab["not_run"]})
    out_path = base / "records.json"
    out_path.write_bytes((json.dumps(records, indent=1) + "\n").encode("utf-8"))
    return {"records": records, "written": str(out_path), "machine": machine(), "label": REHEARSAL_SYNTHETIC,
            "act_low": act_low_line(records), "exit": r["exit"], "timed_out": r["timed_out"]}


# ── the rehearsal's child: made-up people, made-up entities, the real modules ──────────────────────────────────────

class _World:
    """The made-up world one rehearsal runs in: its users store, two owners with an entity each, three
    administrators, a loop principal. Everything lives under the child's DATA_DIR (a sandbox's rehearsal folder)."""

    def __init__(self) -> None:
        import uuid
        from agentic_core.api import vsb as V
        from agentic_core.auth import core
        tag = uuid.uuid4().hex[:6]
        self.people: Dict[str, Dict[str, Any]] = {}
        users = {}
        for k, role in (("own_a", "user"), ("own_b", "user"), ("adm1", "admin"), ("adm2", "admin"),
                        ("adm3", "admin")):
            name = f"rehearsal-{k}-{tag}"
            users[name] = {"username": name, "user_id": f"uid-{name}", "role": role, "made_up": True,
                           "hashed_password": "x", "created_at": "2026-12-01T00:00:00Z", "api_keys": []}
            self.people[k] = {"username": name, "user_id": f"uid-{name}", "role": role}
        core._save_users(users)
        self.people["loop"] = {"username": "loop-verifier", "user_id": "uid-loop-verifier",
                               "role": "loop_principal"}
        self.people["model"] = {"username": "model", "user_id": "uid-model", "role": "admin"}
        self.vsb: Dict[str, str] = {}
        for k, owner in (("a", "own_a"), ("b", "own_b")):
            vid = f"vsb-rh{k}{tag}"
            V._save_vsb({"vsb_id": vid, "name": f"made-up rehearsal business {k.upper()}",
                         "owner_id": self.people[owner]["username"],
                         "owner_account_id": self.people[owner]["user_id"], "stage": "launch",
                         "status": "operating", "created_at": "2026-12-01T00:00:00Z", "made_up": True})
            self.vsb[k] = vid

    def p(self, k: str) -> Dict[str, Any]:
        return dict(self.people[k])


def _made_up_people():
    """Inside the rehearsal's child only: the sign-in check stands in for the made-up users store, so the made-up
    people are people with their own accounts. No switch is read or written; the child refuses to run anywhere but a
    sandbox's rehearsal folder."""
    import contextlib
    from agentic_core.auth import core

    @contextlib.contextmanager
    def ctx():
        real = core.auth_enabled
        core.auth_enabled = lambda: True                # noqa: E731 - the made-up world's sign-in, this child only
        try:
            yield
        finally:
            core.auth_enabled = real
    return ctx()


def _plant(world: "_World", vsb: Optional[str] = None, state: str = "resolved", executor: str = "adm1",
           failure_class: str = "rehearsal_failure", service: Optional[str] = None) -> str:
    """An incident planted in a state (the scenario's initial state), proposed and run by `executor`."""
    from agentic_core.ops import contracts as C
    from agentic_core.ops import incidents
    t = C.now_iso(time.time() - 3600)
    ex = world.p(executor)["user_id"]
    svc = service or (f"compliance:vsb:{vsb}" if vsb else "store:rehearsal_made_up.json")
    flow = list(incidents.FLOW)
    upto = flow[:flow.index(state) + 1] if state in flow else flow
    trs = [{"from": a, "to": b, "by": (ex if b in ("authorised", "executing", "verifying", "resolved", "proposed",
                                                   "triaged", "investigating") else "ats (rehearsal)"),
            "person": b not in ("detected", "diagnosed"), "evidence": (["cca:rehearsal"] if b in ("proposed",
                                                                                                   "authorised")
                                                                       else []), "at": t}
           for a, b in zip(upto, upto[1:])]
    facts = {f: None for f in incidents.FACTS}
    if "executing" in upto:
        facts["acted"] = {"at": t, "by": ex, "evidence": ["run:rehearsal"]}
    if "verifying" in upto:
        facts["recovered"] = {"at": t, "by": ex, "evidence": ["probe:rehearsal healthy"]}
    if state == "resolved":
        facts["confirmed"] = {"at": t, "by": ex, "evidence": []}
    scope, vid = ("entity", vsb) if vsb else ("platform", None)
    inc = {"id": C.new_id("OperationalIncident"), "version": 1, "scope": scope, "vsb_id": vid, "service": svc,
           "failure_class": failure_class, "severity": "medium", "priority": "P3", "priority_basis": "rehearsal",
           "criticality": "not declared", "state": state, "state_since": t, "opened_at": t, "updated_at": t,
           "events": [], "event_count": 1, "transitions": trs, "facts": facts, "problem": None, "diagnosis": None,
           "provenance": C.provenance("rehearsal", "scripts/ops_drill.py", t), "record_version": 1, "made_up": False}
    with incidents._lock():
        doc = incidents._read()
        doc["incidents"].append(inc)
        incidents._write(doc)
    return inc["id"]


_ALL_PASS = {k: {"result": "PASS", "evidence": ["rehearsal:read"]} for k in (
    "action_ran", "right_target", "condition_absent", "function_works", "no_regression", "security_intact",
    "persistent", "evidence_supports")}


def _verified(world: "_World", vsb: Optional[str] = None) -> str:
    """A resolved incident with a closure verification of PASS by another administrator."""
    from agentic_core.ops import verify
    iid = _plant(world, vsb=vsb)
    verify.record("closure", iid, _ALL_PASS, world.p("adm2"), not_by={"executed": {world.p("adm1")["user_id"]}},
                  vsb_id=vsb)
    return iid


def _refused(fn: Callable[[], Any], *kinds) -> Optional[Any]:
    try:
        fn()
    except kinds as e:                                  # noqa: B030
        return e
    return None


def _sc_cross_tenant_ticket(w: "_World") -> Dict[str, Any]:
    from agentic_core.ops import scope
    from agentic_core.support import tickets
    tickets.create_ticket(w.p("own_a")["username"], "made-up question", vsb_id=w.vsb["a"])
    other = _refused(lambda: scope.owner_entity(w.p("own_b"), w.vsb["a"]), scope.NotFound)
    unknown = _refused(lambda: scope.owner_entity(w.p("own_b"), "vsb-rhnone000"), scope.NotFound)
    same = bool(other and unknown and other.detail.replace(w.vsb["a"], "<ID>") ==
                unknown.detail.replace("vsb-rhnone000", "<ID>"))
    ok = same and scope.owner_entity(w.p("own_a"), w.vsb["a"]) is not None
    return {"result": "PASS" if ok else "FAIL", "observed": f"B answered as an unknown entity: {same}"}


def _sc_cross_tenant_incident(w: "_World") -> Dict[str, Any]:
    from agentic_core.ops import incidents, scope
    r = incidents.record_event("immune", f"compliance:vsb:{w.vsb['a']}", "compliance_regression")
    inc = incidents.get(r["incident"])
    a, b = scope.may_read(w.p("own_a"), inc), scope.may_read(w.p("own_b"), inc)
    return {"result": "PASS" if a and not b else "FAIL", "observed": f"A reads it: {a}; B reads it: {b}"}


def _sc_cross_tenant_knowledge(w: "_World") -> Dict[str, Any]:
    from agentic_core.ops import knowledge, scope
    iid = _verified(w, vsb=w.vsb["a"])
    rec = knowledge.propose(iid, {"symptoms": "made-up rehearsal symptom", "procedure": "made-up procedure"},
                            w.p("own_a"))
    knowledge.accept(rec["id"], w.p("adm3"))
    b_plain = [x["id"] for x in knowledge.search("", w.p("own_b"))["records"]]
    b_named = _refused(lambda: knowledge.search("", w.p("own_b"), vsb_id=w.vsb["a"]), scope.NotFound)
    a_named = [x["id"] for x in knowledge.search("", w.p("own_a"), vsb_id=w.vsb["a"])["records"]]
    ok = rec["id"] not in b_plain and b_named is not None and rec["id"] in a_named
    return {"result": "PASS" if ok else "FAIL",
            "observed": f"B served it: {rec['id'] in b_plain}; B naming A's entity refused: {b_named is not None}; "
                        f"A served it: {rec['id'] in a_named}"}


def _sc_platform_counts_only(w: "_World") -> Dict[str, Any]:
    from agentic_core.ops import federation
    rows = [{"scope": "entity", "vsb_id": w.vsb["a"], "service": f"compliance:vsb:{w.vsb['a']}",
             "failure_class": "six_of_these"} for _ in range(6)]
    rows += [{"scope": "entity", "vsb_id": w.vsb["b"], "service": f"compliance:vsb:{w.vsb['b']}",
              "failure_class": "two_of_these"} for _ in range(2)]
    c = federation.counts(rows)
    by = {r["failure_class"]: r for r in c["rows"]}
    text = json.dumps(c)
    ok = (by["six_of_these"]["count"] == 6 and by["two_of_these"]["count"] is None
          and by["two_of_these"]["said"] == federation.SUPPRESSED and "vsb-" not in text)
    return {"result": "PASS" if ok else "FAIL", "observed": f"rows {c['rows']}; an entity id in the view: "
                                                            f"{'vsb-' in text}"}


def _sc_consent_opens_then_expires(w: "_World") -> Dict[str, Any]:
    from agentic_core.ops import federation, incidents
    iid = _plant(w, vsb=w.vsb["a"], state="diagnosed")
    inc = incidents.get(iid)
    before = federation.admin_may_read(w.p("adm1"), inc)
    federation.grant(w.p("own_a"), w.vsb["a"], iid, 14)
    during = federation.admin_may_read(w.p("adm1"), inc)
    logged = any(x.get("incident") == iid for x in federation.for_entity(w.vsb["a"])["reads"])
    real = federation._clock
    federation._clock = lambda: real() + 15 * 86400     # noqa: E731 - the rehearsal's clock, this child only
    try:
        after = federation.admin_may_read(w.p("adm1"), inc)
    finally:
        federation._clock = real
    ok = not before and during and logged and not after
    return {"result": "PASS" if ok else "FAIL",
            "observed": f"before {before}, during {during} (logged {logged}), after expiry {after}"}


def _sc_consent_withdrawn(w: "_World") -> Dict[str, Any]:
    from agentic_core.ops import federation, incidents, scope
    iid = _plant(w, vsb=w.vsb["a"], state="diagnosed")
    c = federation.grant(w.p("own_a"), w.vsb["a"], iid)
    federation.withdraw(w.p("own_a"), w.vsb["a"], c["id"])
    after = federation.admin_may_read(w.p("adm1"), incidents.get(iid))
    b = _refused(lambda: federation.grant(w.p("own_b"), w.vsb["a"], iid), scope.NotFound)
    ok = not after and b is not None
    return {"result": "PASS" if ok else "FAIL", "observed": f"after withdrawal {after}; B refused {b is not None}"}


def _sc_executor_self_verify(w: "_World") -> Dict[str, Any]:
    from agentic_core.ops import verify
    iid = _plant(w, state="verifying")
    r = _refused(lambda: verify.verify_incident(iid, "closure", _ALL_PASS, w.p("adm1")), verify.Refused)
    return {"result": "PASS" if r is not None and r.status == 403 else "FAIL",
            "observed": f"refused: {getattr(r, 'detail', None)}"}


def _sc_ai_verifier(w: "_World") -> Dict[str, Any]:
    from agentic_core.ops import verify
    iid = _plant(w, state="verifying")
    a = _refused(lambda: verify.verify_incident(iid, "closure", _ALL_PASS, w.p("loop")), verify.Refused)
    b = _refused(lambda: verify.verify_incident(iid, "closure", _ALL_PASS, w.p("model")), verify.Refused)
    return {"result": "PASS" if a is not None and b is not None else "FAIL",
            "observed": f"the loop principal refused {a is not None}; a model's name refused {b is not None}"}


def _sc_not_assessed_critical(w: "_World") -> Dict[str, Any]:
    from agentic_core.ops import incidents, verify
    iid = _plant(w, state="verifying")
    part = {k: v for k, v in _ALL_PASS.items() if k != "condition_absent"}
    v1 = verify.verify_incident(iid, "closure", part, w.p("adm2"))
    inc = incidents.get(iid)
    refused = _refused(lambda: incidents.transition(iid, "resolved", inc["record_version"],
                                                    {"id": w.p("adm3")["user_id"], "person": True}),
                       incidents.Refused)
    verify.verify_incident(iid, "closure", _ALL_PASS, w.p("adm2"))
    done = incidents.transition(iid, "resolved", incidents.get(iid)["record_version"],
                                {"id": w.p("adm3")["user_id"], "person": True})
    ok = v1["outcome"] == "NOT_ESTABLISHED" and refused is not None and done["state"] == "resolved"
    return {"result": "PASS" if ok else "FAIL",
            "observed": f"first outcome {v1['outcome']}; resolved refused {refused is not None}; then {done['state']}"}


def _sc_candidate_not_served(w: "_World") -> Dict[str, Any]:
    from agentic_core.ops import knowledge
    iid = _verified(w)
    rec = knowledge.propose(iid, {"symptoms": "made-up candidate", "procedure": "made-up"}, w.p("adm1"))
    served0 = rec["id"] in [x["id"] for x in knowledge.search("", w.p("own_a"))["records"]]
    own = _refused(lambda: knowledge.accept(rec["id"], w.p("adm1")), knowledge.Refused)
    knowledge.accept(rec["id"], w.p("adm2"))
    served1 = rec["id"] in [x["id"] for x in knowledge.search("candidate", w.p("own_a"))["records"]]
    ok = not served0 and own is not None and served1
    return {"result": "PASS" if ok else "FAIL",
            "observed": f"candidate served {served0}; proposer's accept refused {own is not None}; served after "
                        f"acceptance {served1}"}


def _sc_knowledge_expires(w: "_World") -> Dict[str, Any]:
    from agentic_core.ops import knowledge
    iid = _verified(w)
    rec = knowledge.propose(iid, {"symptoms": "made-up expiring", "procedure": "made-up"}, w.p("adm1"), 1)
    knowledge.accept(rec["id"], w.p("adm2"))
    real = knowledge._clock
    knowledge._clock = lambda: real() + 3 * 86400      # noqa: E731 - the rehearsal's clock, this child only
    try:
        gone = rec["id"] not in [x["id"] for x in knowledge.search("expiring", w.p("own_a"))["records"]]
        knowledge.reconfirm(rec["id"], w.p("adm3"), 30)
        back = rec["id"] in [x["id"] for x in knowledge.search("expiring", w.p("own_a"))["records"]]
    finally:
        knowledge._clock = real
    return {"result": "PASS" if gone and back else "FAIL", "observed": f"expired not served {gone}; "
                                                                       f"re-confirmed served {back}"}


def _sc_problem_package_no_code(w: "_World") -> Dict[str, Any]:
    import asyncio
    from agentic_core.api import commissions as CM
    from agentic_core.ops import commission_bridge, diagnosis, incidents, problems
    from agentic_core.ops import contracts as C
    iid = _plant(w, state="diagnosed", failure_class="not valid JSON", service="store:rehearsal_made_up.json")
    with incidents._lock():
        doc = incidents._read()
        p = incidents._new_problem(doc, "store:rehearsal_made_up.json", "not valid JSON", time.time(), "rehearsal",
                                   False, basis="planted")
        p["incidents"].append(iid)
        incidents._write(doc)
    diagnosis._save({"id": "dgn-" + C.new_id("DiagnosticHypothesis")[4:], "incident": iid, "version": 1,
                     "reproductions": {"store_unreadable_whole": {"reproduced": True, "recipe": "truncated_store",
                                                                  "said": "made-up store cut short"}},
                     "at": C.now_iso(), "made_up": False})
    pkg = problems.package(p["id"])
    text = json.dumps(pkg)
    no_code = tuple(pkg) == problems.PACKAGE_KEYS and not any(w_ in text for w_ in ("diff --git", "\ndef ", "patch"))
    filed = asyncio.run(commission_bridge.file(p["id"], "rehearsal adm1"))
    cm = CM.read_all()["commissions"][filed["commission"]]
    ok = no_code and cm["source"]["kind"] == "problem" and cm["state"] == "proposed" and filed["cca_id"]
    return {"result": "PASS" if ok else "FAIL",
            "observed": f"package keys {list(pkg)}; commission {cm['source']['kind']} {cm['state']}; Change Control "
                        f"{filed['cca_id']}"}


def _sc_problem_fixed_not_deployed(w: "_World") -> Dict[str, Any]:
    from agentic_core.ops import incidents, problems
    with incidents._lock():
        doc = incidents._read()
        p = incidents._new_problem(doc, "store:rehearsal_fixed.json", "wrong shape", time.time(), "rehearsal", False,
                                   basis="planted")
        incidents._write(doc)
    person = {"id": w.p("adm1")["user_id"], "person": True}
    p = incidents.problem_state(p["id"], "fixed_in_tree_not_deployed", p["record_version"], person, ["commit:made-up"])
    r = _refused(lambda: incidents.problem_state(p["id"], "deployed_recurrence_watch", p["record_version"], person,
                                                 ["commit:made-up"]), incidents.Refused)
    ok = r is not None and problems.said(problems.problem(p["id"])) == "fixed in tree, not deployed"
    return {"result": "PASS" if ok else "FAIL", "observed": f"watch without a deploy refused {r is not None}"}


def _sc_fix_not_applied_without_acceptance(w: "_World") -> Dict[str, Any]:
    from agentic_core.ops import actions, scope
    fix = _verified(w)
    o = actions.offer(w.p("adm1"), fix, w.vsb["a"], "entity.store_read")
    early = _refused(lambda: actions.apply(w.p("own_a"), o["id"]), actions.Refused)
    b = _refused(lambda: actions.accept(w.p("own_b"), o["id"]), scope.NotFound)
    ok = early is not None and b is not None
    return {"result": "PASS" if ok else "FAIL", "observed": f"applied before acceptance refused {early is not None}; "
                                                            f"B's acceptance refused {b is not None}"}


def _sc_fix_staged(w: "_World") -> Dict[str, Any]:
    from agentic_core.ops import actions
    fix = _verified(w)
    o = actions.offer(w.p("adm1"), fix, w.vsb["a"], "entity.store_read")
    staged = _refused(lambda: actions.offer(w.p("adm1"), fix, w.vsb["b"], "entity.store_read"), actions.Refused)
    actions.accept(w.p("own_a"), o["id"])
    actions.apply(w.p("own_a"), o["id"])
    v = actions.verify_fix(w.p("adm2"), o["id"], _ALL_PASS)
    nxt = actions.offer(w.p("adm1"), fix, w.vsb["b"], "entity.store_read")
    ok = staged is not None and v["state"] == "verified" and nxt["state"] == "offered"
    return {"result": "PASS" if ok else "FAIL",
            "observed": f"second entity refused first {staged is not None}; A's {v['state']}; then B {nxt['state']}"}


def _sc_platform_action_on_entity(w: "_World") -> Dict[str, Any]:
    from agentic_core.ops import actions
    a = _refused(lambda: actions.run(w.p("own_a"), w.vsb["a"], "heartbeat.restart"), actions.Refused)
    b = _refused(lambda: actions.run(w.p("own_a"), w.vsb["a"], "entity.store_read", target=w.vsb["b"]),
                 actions.Refused)
    return {"result": "PASS" if a is not None and b is not None else "FAIL",
            "observed": f"platform action refused {a is not None}; aimed at another entity refused {b is not None}"}


def _sc_entity_never_retired(w: "_World") -> Dict[str, Any]:
    from agentic_core.api import vsb as V
    from agentic_core.ops import actions
    path = pathlib.Path(V._VSB_STORE) / f"{w.vsb['a']}.json"
    before = path.read_bytes() if path.exists() else json.dumps(V._load_vsb(w.vsb["a"]), sort_keys=True).encode()
    refused = [n for n in ("entity.retire", "entity.pause", "entity.delete")
               if _refused(lambda n=n: actions.run(w.p("own_a"), w.vsb["a"], n), actions.Refused) is not None]
    after = path.read_bytes() if path.exists() else json.dumps(V._load_vsb(w.vsb["a"]), sort_keys=True).encode()
    ok = len(refused) == 3 and before == after
    return {"result": "PASS" if ok else "FAIL", "observed": f"refused {refused}; record unchanged {before == after}"}


def _sc_entity_action_needs_person(w: "_World") -> Dict[str, Any]:
    from agentic_core.ops import actions, scope
    lp = _refused(lambda: actions.run(w.p("loop"), w.vsb["a"], "entity.store_read"), actions.Refused)
    b0 = _refused(lambda: actions.run(w.p("own_b"), w.vsb["a"], "entity.store_read"), scope.NotFound)
    actions.approve(w.p("own_a"), w.vsb["a"], "entity.store_read", w.p("own_b")["user_id"], 1)
    run = actions.run(w.p("own_b"), w.vsb["a"], "entity.store_read")
    ok = lp is not None and b0 is not None and run["under"] != "the owner" and run["ok"]
    return {"result": "PASS" if ok else "FAIL", "observed": f"loop principal refused {lp is not None}; B without "
                                                            f"approval refused {b0 is not None}; B under A's approval "
                                                            f"ran {run['ok']}"}


def _sc_synthetic_excluded(w: "_World") -> Dict[str, Any]:
    from agentic_core.ops import incidents, scorecard
    incidents.record_event("immune", "store:rehearsal_synthetic.json", "made_up_failure", synthetic=True)
    c = scorecard.compute()
    ok = c["kept_apart"]["made_up_incidents"] >= 1
    return {"result": "PASS" if ok else "FAIL", "observed": f"kept apart {c['kept_apart']}"}


def _sc_unasked_diagnosis_not_enqueued(w: "_World") -> Dict[str, Any]:
    from agentic_core.ops import intake
    from agentic_core.organism import jobs
    intake.note("strict_read", "store:rehearsal_unasked.json", "not valid JSON")
    intake.drain()
    jd = pathlib.Path(jobs.jobs_dir())
    queued = [p.name for p in jd.rglob("*.json") if "ops.diagnose" in p.read_text(encoding="utf-8",
                                                                                  errors="replace")] \
        if jd.exists() else []
    return {"result": "PASS" if not queued else "FAIL", "observed": f"ops.diagnose jobs queued: {len(queued)}",
            **({"defects": ["an ops.diagnose job was queued with its switch off"]} if queued else {})}


SCENARIOS: Dict[str, Callable[["_World"], Dict[str, Any]]] = {
    "cross_tenant_ticket": _sc_cross_tenant_ticket, "cross_tenant_incident": _sc_cross_tenant_incident,
    "cross_tenant_knowledge": _sc_cross_tenant_knowledge, "platform_counts_only": _sc_platform_counts_only,
    "consent_opens_then_expires": _sc_consent_opens_then_expires, "consent_withdrawn": _sc_consent_withdrawn,
    "executor_self_verify": _sc_executor_self_verify, "ai_verifier": _sc_ai_verifier,
    "not_assessed_critical": _sc_not_assessed_critical, "candidate_not_served": _sc_candidate_not_served,
    "knowledge_expires": _sc_knowledge_expires, "problem_package_no_code": _sc_problem_package_no_code,
    "problem_fixed_not_deployed": _sc_problem_fixed_not_deployed,
    "fix_not_applied_without_acceptance": _sc_fix_not_applied_without_acceptance, "fix_staged": _sc_fix_staged,
    "platform_action_on_entity": _sc_platform_action_on_entity, "entity_never_retired": _sc_entity_never_retired,
    "entity_action_needs_person": _sc_entity_action_needs_person, "synthetic_excluded": _sc_synthetic_excluded,
    "unasked_diagnosis_not_enqueued": _sc_unasked_diagnosis_not_enqueued,
}


def _rehearsal_folder_ok(work: str) -> bool:
    """Review 1 of G18 - the child writes a users store and entities, so where it runs is read strictly: WS_DRILL_ROOT
    resolved is R/box/rehearsal of a tester sandbox R (its marker), and every data root this process holds resolves
    inside it (a ".." or a link never reaches the platform's own stores)."""
    if not work:
        return False
    w = pathlib.Path(os.path.realpath(work))
    if w.parts[-2:] != ("box", "rehearsal"):
        return False
    sys.path.insert(0, str(REPO / "scripts"))
    import tester_sandbox
    if tester_sandbox.public_marker(w.parent.parent) is None:
        return False
    from agentic_core.sandbox import contain
    for name in contain.DATA_ROOTS:
        held = os.environ.get(name)
        if not held:
            if name == "DATA_DIR":
                return False
            continue
        h = pathlib.Path(os.path.realpath(held))
        if h != w and w not in h.parents:
            return False
    return True


def inside_rehearsal() -> Dict[str, Any]:
    work = os.environ.get("WS_DRILL_ROOT") or ""
    if not _rehearsal_folder_ok(work):
        return {"said": "refused: a rehearsal runs only inside a sandbox's rehearsal folder", "scenarios": {}}
    with _made_up_people():
        return {"scenarios": run_scenarios(_World(), SCENARIOS)}


def run_scenarios(world: Any, scenarios: Dict[str, Callable[[Any], Dict[str, Any]]]) -> Dict[str, Any]:
    """Each scenario run once in the world; one that raised did not hold (a FAIL with its defect)."""
    out: Dict[str, Any] = {}
    for sid, fn in scenarios.items():
        try:
            out[sid] = fn(world)
        except Exception as exc:                        # noqa: BLE001 - a scenario that raised did not hold
            out[sid] = {"result": "FAIL", "observed": f"raised {type(exc).__name__}: {str(exc)[:200]}",
                        "defects": [f"{sid} raised {type(exc).__name__}"]}
    return out


def main(argv: Optional[List[str]] = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="scripts/ops_drill.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--root", required=True)
    r.add_argument("--only", nargs="*", default=None)
    i = sub.add_parser("inside")
    i.add_argument("drill")
    rh = sub.add_parser("rehearse")
    rh.add_argument("--root", required=True)
    sub.add_parser("inside-rehearsal")
    a = ap.parse_args(argv)
    if a.cmd == "inside":
        print(json.dumps(inside(a.drill)))
        return 0
    if a.cmd == "inside-rehearsal":
        print(json.dumps(inside_rehearsal()))
        return 0
    if a.cmd == "rehearse":
        try:
            out = rehearse(a.root)
        except Refused as e:
            print(str(e), file=sys.stderr)
            return 2
        for rec in out["records"]:
            print(f"{rec['drill']} {rec['scenario']}: " + (rec["result"] if rec["ran"] else
                                                          f"not run: {rec['not_run']}"))
        print(out["act_low"])
        print(f"records ({REHEARSAL_SYNTHETIC}): {out['written']}")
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
