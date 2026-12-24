"""THE ONE RUNNER OF THE TYPED RECOVERY ACTIONS (W2110, P8.9 clauses 1-4; FU-2471 and FU-2719; merged round G59).

run() takes one typed action (agentic_core/ops/actions.py TYPED: the allowlist, each declared in full) and:
  1. refuses before anything: an action that is not typed (the allowlist), a target the registry guard refuses (the
     constitution, the audit chains, isolation checks, permissions, holds, the five switches, Change Control,
     deployment), a target that is not a row of its kind in the inventory ATS watches, and an argument that is not a
     typed value of its declaration (no command, path or payload from a model or a ticket);
  2. reads the preconditions AT THE MOMENT (validate before): one false refuses, and nothing runs;
  3. hands the execution to W2111's gate, agentic_core/ops/approvals.py execute(): the tier, the ATS mode, the standing
     approval bound to exact values, the reserve, the per-target lock, the hourly cap and W2111's retry-storm breaker.
     ONE BREAKER: W2110 adopts W2111's (FU-2471); this module keeps none of its own. A low action with no standing
     approval is PROPOSED there (a Change Control record a person decides), never run; no machine runs a HIGH one.
  4. inside the execution: the preconditions read AGAIN just before the effect (the TOCTOU leg: one false now refuses,
     and the effect does not run); the effect runs through the Resource Fabric's one runner
     (resource_fabric._run_real_resource_handler, "ops_action:<id>"), stopped at its maximum duration; its check (the
     declaration's P8.11 check id, read by this machine) is read after it; at most two retries with backoff; then
     the ROLLBACK (FU-2719): run when the action has one, its run and outcome RECORDED, and a rollback that fails is
     escalated (the operators' inboxes, remediation.failed) and said; whether a person verified it (P8.11, subject
     "rollback") is read from the verifications store, never claimed here.
The record of each run is data_path("ops_action_runs.json"): {"runs": [...]}, read whole and strictly, written
atomically under its lock, the newest RUNS_KEPT kept. A run holds action ids, target ids, typed argument values, the
approval's id, the executor's account name, instants, outcomes and sentences; no person's words.

The scorecard (agentic_core/ops/scorecard.py) counts rollback successes over the rollbacks run, from this record.
"""
from __future__ import annotations

import asyncio
import contextvars
import pathlib
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple

from agentic_core.ops import contracts as C

STORE_NAME = "ops_action_runs.json"
RUNS_KEPT = 2000
RETRIES = 2
BACKOFF_SECONDS = (0.5, 1.5)
PREFIX = "ops_action:"
ESCALATE_EVENT = "remediation.failed"
OUTSIDE_RUN = ("refused: a recovery action runs only inside agentic_core/ops/run.py's run (its checks, its approval and "
               "its rollback), never composed or called from anywhere else; nothing started")
NOT_RUN_HERE = {
    "lever.set": ("lever.set is decided per execution in Change Control (MEDIUM): its implement step applies it, and "
                  "run.rollback_lever() sets the recorded prior value back; nothing ran here"),
    "immune.defence": ("immune.defence is the immune reflex's engage, filed and held for a person (FU-2476), and its "
                       "revert; nothing ran here"),
}
_IN_RUN: "contextvars.ContextVar[Optional[str]]" = contextvars.ContextVar("ops_run_g59", default=None)


class Refused(Exception):
    def __init__(self, code: str, reason: str, status: int = 409):
        super().__init__(reason)
        self.code, self.reason, self.status = code, reason, status


class _Failed(Exception):
    """The action failed after its retries (its rollback is in the record): W2111's breaker counts it."""


def in_run() -> Optional[str]:
    """The id of the run whose effect is being performed now, or None (the fabric's branch reads it)."""
    return _IN_RUN.get()


# ── the record ─────────────────────────────────────────────────────────────────────────────────────────────────────

def store_path() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path(STORE_NAME))


def _read() -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        doc = read_json_strict(store_path(), lambda: {"runs": []}, expect=dict)
    except StoreUnavailable as e:
        raise Refused("record", f"the recovery runs record could not be read whole ({e.problem}); nothing ran",
                      503) from None
    if not isinstance(doc.get("runs"), list):
        raise Refused("record", "the recovery runs record's runs is not a list; nothing ran", 503)
    return doc


def _save(rec: Dict[str, Any]) -> None:
    """The run written (a new one appended, a known one replaced), under the record's lock."""
    from agentic_core.config import atomic_write_json, store_lock
    with store_lock(store_path()):
        doc = _read()
        doc["runs"] = [r for r in doc["runs"] if r.get("id") != rec["id"]] + [rec]
        doc["runs"] = doc["runs"][-RUNS_KEPT:]
        atomic_write_json(store_path(), doc)


def runs() -> List[Dict[str, Any]]:
    return list(_read()["runs"])


def get(run_id: str) -> Optional[Dict[str, Any]]:
    return next((r for r in _read()["runs"] if r.get("id") == run_id), None)


def _who(x: Any) -> Optional[str]:
    if isinstance(x, dict):
        return str(x.get("username") or x.get("user_id") or "")[:80] or None
    return str(x)[:80] if x is not None else None


def _new(decl: Dict[str, Any], targets: List[str], args: Dict[str, Any], approval_id: Any, executor: Any,
         made_up: bool) -> Dict[str, Any]:
    return {"id": "run-" + C.new_id("VerificationResult")[4:], "action_id": decl["action_id"], "tier": decl["tier"],
            "targets": list(targets), "args": dict(args), "approval_id": approval_id, "executor": _who(executor),
            "at": C.now_iso(), "state": "started", "attempts": [], "check": decl["verification"],
            "rollback": {"declared": decl["rollback"], "ran": False, "outcome": None, "said": None, "at": None},
            "escalated": [], "said": None, "made_up": bool(made_up)}


def rollback_verified(run_id: str) -> Dict[str, Any]:
    """Whether a person verified the rollback of this run (P8.11, subject "rollback"): read now, never claimed."""
    from agentic_core.ops import verify
    v = verify.latest_for("rollback", run_id)
    if v is None:
        return {"verified": None, "said": "not verified yet: a person other than its executor verifies it (P8.11)"}
    return {"verified": v["outcome"] == "PASS", "verification": v["id"], "outcome": v["outcome"]}


# ── the targets, the preconditions and the checks ──────────────────────────────────────────────────────────────────

def _endpoint(target: str) -> str:
    return target.split(":", 1)[1] if target.startswith("provider:") else target


def _target_known(decl: Dict[str, Any], target: str) -> Optional[str]:
    """None when the target is a row of the action's kind; else why not."""
    kind = decl["target_kind"]
    if kind in ("ats_store", "job_switch", "heartbeat", "job_lease", "immune"):
        fixed = decl["targets"] if isinstance(decl["targets"], (list, tuple)) else ()
        return None if target in fixed else f"{decl['action_id']} targets {', '.join(fixed)} only"
    if kind == "provider":
        from agentic_core.ops import inventory
        ids = {s["id"] for s in inventory.services()["services"] if s.get("kind") in ("provider", "gateway")}
        return None if target in ids else (f"{target[:60]!r} is not a provider or the gateway in the services ATS "
                                           "watches")
    if kind == "problem":
        from agentic_core.ops import incidents
        ids = {p.get("id") for p in incidents.read_doc()["problems"]}
        return None if target in ids else f"{target[:60]!r} is not a technical problem ATS keeps"
    if kind == "lever":
        from agentic_core.organism.reconfiguration import _GOVERNED_KEYS
        return None if tuple(target.split(".", 1)) in _GOVERNED_KEYS else f"{target[:60]!r} is not a governed lever"
    return f"{kind} has no inventory reading"


def _obs_rows() -> int:
    from agentic_core.config import read_json_strict
    from agentic_core.ops import observations
    return len(read_json_strict(observations.store_path(), [], expect=list))


def _alerts_rows() -> int:
    from agentic_core.ops import alerts
    return len(alerts.read_doc()["alerts"])


def _circuit(endpoint: str) -> Any:
    from agentic_core.organism.self_healing import self_healer
    return self_healer._circuits.get(endpoint)


def precondition(action_id: str, targets: List[str], args: Dict[str, Any]) -> Tuple[bool, str]:
    """The declaration's preconditions, read now (never cached)."""
    import time
    if action_id == "heartbeat.restart":
        from agentic_core.organism.heartbeat import heartbeat
        task = getattr(heartbeat, "_task", None)
        if not heartbeat.running or task is None or task.done():
            return True, "the heartbeat is not running"
        last = C.now_iso(0) if not heartbeat.last_beat else heartbeat.last_beat
        import calendar
        age = time.time() - calendar.timegm(time.strptime(last, "%Y-%m-%dT%H:%M:%SZ"))
        stale = age > 3 * float(heartbeat.effective_interval_seconds())
        return stale, (f"its last beat is {int(age)} s old" + ("" if stale else ", within its interval: it is "
                                                                                 "running, so it is not restarted"))
    if action_id == "circuit.probe":
        from agentic_core.organism.self_healing import self_healer
        if self_healer._quarantine_active():
            return False, "the immune quarantine holds: containment beats healing, no circuit is probed"
        c = _circuit(_endpoint(targets[0]))
        if c is None or c.state != "OPEN":
            return False, f"the circuit of {targets[0]} is not open"
        if time.monotonic() - c.last_failure <= self_healer._recovery:
            return False, f"the circuit of {targets[0]} is open and inside its recovery window"
        return True, f"the circuit of {targets[0]} is open past its recovery window"
    if action_id == "lock.release_expired":
        from agentic_core.organism import jobs
        n = len(jobs.expired_leases())
        return n > 0, f"{n} lease(s) past their expiry"
    if action_id == "ops.trim_own_store":
        from agentic_core.ops import alerts, observations
        over = {"store:ops_observations.json": _obs_rows() > observations.CAP_ROWS,
                "store:ops_alerts.json": _alerts_rows() > alerts.ALERTS_CAP}
        hit = [t for t in targets if over.get(t)]
        return bool(hit), (f"over its cap: {', '.join(hit)}" if hit else "no store named is over its cap")
    if action_id == "snapshot.pause":
        from agentic_core.organism.heartbeat import heartbeat
        on = heartbeat.job_switch("auto_ops_snapshot")
        return on, "the snapshot job's switch is " + ("on" if on else "off already")
    if action_id == "defect.file":
        from agentic_core.ops import problems
        try:
            problems.package(targets[0])
        except Exception as e:                          # noqa: BLE001 - no reproduction: not filed
            return False, str(getattr(e, "detail", e))[:200]
        return True, "the problem has a deterministic reproduction"
    return False, f"{action_id} has no precondition reader"


def check(action_id: str, targets: List[str], args: Dict[str, Any], got: Dict[str, Any]) -> Tuple[bool, str]:
    """The declaration's P8.11 check, read by this machine after the effect (a person's verification is P8.11's)."""
    if action_id == "heartbeat.restart":
        from agentic_core.organism.heartbeat import heartbeat
        return bool(heartbeat.running), "the heartbeat " + ("runs" if heartbeat.running else "does not run")
    if action_id == "circuit.probe":
        c = _circuit(_endpoint(targets[0]))
        ok = c is not None and c.state != "OPEN"
        return ok, f"the circuit of {targets[0]} is " + (c.state if c is not None else "unknown")
    if action_id == "lock.release_expired":
        from agentic_core.organism import jobs
        n = len(jobs.expired_leases())
        return n == 0, f"{n} lease(s) past their expiry remain"
    if action_id == "ops.trim_own_store":
        from agentic_core.ops import alerts, observations
        ok = _obs_rows() <= observations.CAP_ROWS and _alerts_rows() <= alerts.ALERTS_CAP
        return ok, "each store is within its cap" if ok else "a store is still over its cap"
    if action_id == "snapshot.pause":
        from agentic_core.organism.heartbeat import heartbeat
        off = not heartbeat.job_switch("auto_ops_snapshot")
        return off, "the snapshot job's switch is " + ("off" if off else "still on")
    if action_id == "defect.file":
        return bool(got.get("proposal")), "the proposal was filed" if got.get("proposal") else "no proposal was filed"
    return False, f"{action_id} has no check reader"


# ── the effects (each reached only through the fabric's one runner) ────────────────────────────────────────────────

async def _restart(targets, args, state):
    from agentic_core.organism.heartbeat import heartbeat
    heartbeat.stop()
    try:
        await asyncio.sleep(int(args.get("grace_seconds") or 0))      # a typed, bounded wait (0 to 30 s)
    finally:
        #  G59's review 1 - started again even when the run stops the effect at its maximum duration inside the wait
        #  (a grace at its bound is the duration itself): a recovery action never leaves the heartbeat stopped
        heartbeat.start()
    return {"running": bool(heartbeat.running)}


async def _probe(targets, args, state):
    from agentic_core.organism.self_healing import self_healer
    return dict(self_healer.attempt_heal(_endpoint(targets[0])))


async def _release(targets, args, state):
    from agentic_core.organism import jobs
    return {"released": jobs.release_expired()}


async def _trim(targets, args, state):
    from agentic_core.ops import alerts, observations
    out: Dict[str, Any] = {}
    if "store:ops_observations.json" in targets:
        out["observations_dropped"] = observations.trim()
    if "store:ops_alerts.json" in targets:
        out["alerts_dropped"] = alerts.trim()
    return out


async def _pause(targets, args, state):
    from agentic_core.organism.heartbeat import heartbeat
    state.setdefault("prior", heartbeat.job_switches.get("auto_ops_snapshot", "unset"))   # the first attempt's
    heartbeat.job_switches["auto_ops_snapshot"] = False
    return {"switch": "auto_ops_snapshot", "now": False}


async def _file(targets, args, state):
    from agentic_core.ops import problems
    return {"proposal": problems.proposal(targets[0], "ats (ops.run defect.file)").get("id")}


PERFORMERS: Dict[str, Callable[[List[str], Dict[str, Any], Dict[str, Any]], Awaitable[Dict[str, Any]]]] = {
    "heartbeat.restart": _restart, "circuit.probe": _probe, "lock.release_expired": _release,
    "ops.trim_own_store": _trim, "snapshot.pause": _pause, "defect.file": _file,
}


def _unpause(targets, args, state) -> Dict[str, Any]:
    from agentic_core.organism.heartbeat import heartbeat
    prior = state.get("prior", "unset")
    if prior == "unset":
        heartbeat.job_switches.pop("auto_ops_snapshot", None)
    else:
        heartbeat.job_switches["auto_ops_snapshot"] = bool(prior)
    return {"restored": prior}


ROLLBACKS: Dict[str, Callable[[List[str], Dict[str, Any], Dict[str, Any]], Dict[str, Any]]] = {
    "snapshot.pause": _unpause,
}


async def stage(rid: str, cfg: Dict[str, Any]) -> Dict[str, Any]:
    """The fabric's branch (resource_fabric._run_real_resource_handler): the effect of one typed action, only inside a
    run of this module; composed, or called from anywhere else, it refuses and starts nothing."""
    aid = rid[len(PREFIX):]
    if in_run() is None or aid not in PERFORMERS:
        return {"resource": rid, "refused": True, "error": OUTSIDE_RUN}
    got = await PERFORMERS[aid](list(cfg.get("targets") or []), dict(cfg.get("args") or {}),
                                cfg.get("state") if isinstance(cfg.get("state"), dict) else {})
    return {"resource": rid, "ran": "agentic_core/ops/run.py", **(got or {})}


# ── the run ────────────────────────────────────────────────────────────────────────────────────────────────────────

def _escalate(ref: str) -> List[str]:
    try:
        from agentic_core.ops import alerts
        return list(alerts.raise_event(ESCALATE_EVENT, ref).get("opened") or [])
    except Exception:                                   # noqa: BLE001 - the record says it was not told
        return []


async def _rollback(decl: Dict[str, Any], rec: Dict[str, Any], targets: List[str], args: Dict[str, Any],
                    state: Dict[str, Any]) -> None:
    """FU-2719 - the action's rollback, run when it has one, its run and outcome recorded; a failed one escalated."""
    rb = rec["rollback"]
    fn = ROLLBACKS.get(decl["action_id"])
    rb["at"] = C.now_iso()
    if fn is None:
        rb.update(ran=False, outcome="none needed", said=decl["rollback"])
        return
    rb["ran"] = True
    try:
        rb["result"] = fn(targets, args, state)
        rb.update(outcome="succeeded", said="the rollback ran and its effect was read back")
    except Exception as e:                              # noqa: BLE001 - a failed rollback is escalated and said
        rb.update(outcome="failed", said=f"the rollback failed ({e.__class__.__name__}: {str(e)[:120]}); escalated "
                                         "to the operators")
        rec["escalated"] += _escalate(rec["id"] + ":rollback")


async def run(action_id: str, targets: List[str], args: Optional[Dict[str, Any]] = None, *,
              approval_id: Optional[str] = None, digest_: Optional[str] = None, executor: Any = None,
              made_up: bool = False, requested_by: Optional[str] = None) -> Dict[str, Any]:
    """One typed recovery action, through W2111's gate, with its checks and its rollback; the run's record returned.
    Refused (nothing ran) raises Refused."""
    from agentic_core.ops import actions, approvals
    try:
        decl = actions.typed(action_id)
    except actions.Refused as r:
        raise Refused("not_typed", r.detail, 422) from None
    if action_id in NOT_RUN_HERE or not decl["runs"]:
        raise Refused("not_run_here", NOT_RUN_HERE.get(action_id, f"{action_id} is not run here"), 409)
    if not (isinstance(targets, list) and len(targets) == 1 and isinstance(targets[0], str)):
        raise Refused("execution", "a typed recovery action names exactly one target id; nothing ran", 422)
    why = actions.target_refusal(targets[0]) or _target_known(decl, targets[0])
    if why:
        raise Refused("registry_guard", why if why.startswith("refused") else f"refused: {why}; nothing ran", 403)
    try:
        args = actions.check_args(decl, args)
    except actions.Refused as r:
        raise Refused("arguments", r.detail, 422) from None
    ok, said = precondition(action_id, targets, args)
    if not ok:
        raise Refused("precondition", f"refused before it ran: a precondition is false now ({said}); nothing ran")
    rec = _new(decl, targets, args, approval_id, executor, made_up)
    if requested_by:                                    # G88 (FU-2941): the person who queued it never verifies it
        rec["requested_by"] = str(requested_by)[:120]
    state: Dict[str, Any] = {}

    async def perform() -> Dict[str, Any]:
        from agentic_core.api import resource_fabric as F
        token = _IN_RUN.set(rec["id"])
        try:
            for attempt in range(1 + RETRIES):
                #  the TOCTOU leg: read again, now, before the effect first runs (a retry follows the effect's own
                #  first run, which may have changed what the precondition reads)
                now_ok, now_said = precondition(action_id, targets, args) if attempt == 0 else (True, "")
                if not now_ok:
                    rec.update(state="refused_at_execute", said=f"a precondition was false at execute time "
                                                                f"({now_said}); the effect did not run")
                    return {"ran": False, "said": rec["said"]}
                step: Dict[str, Any] = {"attempt": attempt + 1, "at": C.now_iso()}
                rec["attempts"].append(step)
                try:
                    got = await asyncio.wait_for(
                        F._run_real_resource_handler(PREFIX + action_id, {"targets": targets, "args": args,
                                                                          "state": state}, "", "ops"),
                        timeout=decl["max_seconds"])
                except (asyncio.TimeoutError, TimeoutError):
                    step.update(outcome="stopped", said=f"it ran past its maximum duration ({decl['max_seconds']} "
                                                        "s) and was stopped")
                    rec["state"] = "stopped"
                    await _rollback(decl, rec, targets, args, state)
                    rec["escalated"] += _escalate(rec["id"])
                    _save(rec)
                    raise _Failed(step["said"])
                got = got or {}
                if got.get("error") or got.get("refused"):
                    step.update(outcome="failed", said=str(got.get("error"))[:200])
                else:
                    passed, why = check(action_id, targets, args, got)
                    step.update(outcome="checked" if passed else "check_failed", said=why,
                                result={k: v for k, v in got.items() if k not in ("resource", "ran")})
                    if passed:
                        rec["state"] = "succeeded"
                        return {"ran": True, "said": why}
                if attempt < RETRIES:
                    await asyncio.sleep(BACKOFF_SECONDS[min(attempt, len(BACKOFF_SECONDS) - 1)])
            rec["state"] = "failed"
            await _rollback(decl, rec, targets, args, state)
            rec["escalated"] += _escalate(rec["id"])
            _save(rec)
            raise _Failed(f"{action_id} failed its check {1 + RETRIES} times; its rollback "
                          f"{rec['rollback']['outcome']}; escalated")
        finally:
            _IN_RUN.reset(token)

    try:
        out = await approvals.execute(action_id, targets, args, approval_id=approval_id, digest_=digest_,
                                      executor=executor, perform=perform)
    except approvals.Refused as r:
        rec.update(state="refused", said=r.reason)
        _save(rec)
        raise Refused(r.code, r.reason, r.status) from None
    if not out.get("ran"):
        rec.update(state="proposed", said=f"proposed to Change Control ({out.get('proposed')}): {out.get('said')}; "
                                          "nothing ran until a person decides it", proposed=out.get("proposed"))
    elif not out.get("ok") and rec["state"] not in ("failed", "stopped"):
        rec.update(state="failed", said=str(out.get("error"))[:200])
    rec["circuits_opened"] = list(out.get("circuits_opened") or [])
    rec["lane"] = out.get("lane")
    _save(rec)
    return rec


def rollback_lever(cca_id: str, by: str) -> Dict[str, Any]:
    """lever.set's rollback (P8.9 ACCEPT): the lever a Change Control change set goes back to the value that change
    recorded as old_value, by the one write path; recorded as a run of lever.set's rollback, its outcome read back."""
    from agentic_core.api import change_control as CC
    from agentic_core.organism.reconfiguration import _load_config, apply_config_change
    c = CC._load_change(cca_id)
    spec = (c or {}).get("config_change") if isinstance(c, dict) else None
    applied = next((e.get("applied") for e in reversed((c or {}).get("audit_trail") or [])
                    if isinstance(e, dict) and isinstance(e.get("applied"), dict)), None)
    if not isinstance(spec, dict) or not isinstance(applied, dict) or "old_value" not in applied:
        raise Refused("rollback", f"change {str(cca_id)[:40]} set no lever with a recorded prior value; nothing was "
                                  "restored", 409)
    sec, key, old = spec.get("section"), spec.get("key"), applied.get("old_value")
    from agentic_core.ops import actions
    decl = actions.typed("lever.set")
    rec = _new(decl, [f"{sec}.{key}"], {}, cca_id, by, False)
    rec["state"] = "rollback"
    rb = rec["rollback"]
    rb.update(ran=True, at=C.now_iso())
    try:
        apply_config_change(sec, key, old, reason=f"the rollback of {cca_id} (lever.set, W2110)",
                            updated_by="ops.run rollback")
        now = ((_load_config() or {}).get(sec) or {}).get(key)
        ok = now == old
        rb.update(outcome="succeeded" if ok else "failed", restored=old,
                  said=f"{sec}.{key} read back as {now!r} after it was set back to {old!r}")
    except Exception as e:                              # noqa: BLE001 - a failed rollback is escalated and said
        rb.update(outcome="failed", said=f"the rollback failed ({e.__class__.__name__}); escalated to the operators")
    if rb["outcome"] == "failed":
        rec["escalated"] += _escalate(rec["id"] + ":rollback")
    _save(rec)
    return rec


async def run_job(job: Dict[str, Any], check_: Any) -> str:
    """The job kind ops.recover (W2111 registered it, off): one typed action the job's payload names, by its ids and
    typed values only (action_id, target, args, approval_id, digest)."""
    p = job.get("payload") if isinstance(job.get("payload"), dict) else {}
    try:
        rec = await run(str(p.get("action_id") or ""), [str(p.get("target") or "")],
                        p.get("args") if isinstance(p.get("args"), dict) else {}, approval_id=p.get("approval_id"),
                        digest_=p.get("digest"), executor="ats (ops.recover)",
                        requested_by=(str(p["requested_by"]) if p.get("requested_by") else None))
    except Refused as r:
        return f"refused: {r.reason[:160]}"
    return f"{rec['id']}: {rec['state']}"


def rollback_counts() -> Dict[str, Any]:
    """FU-2719 - the rollbacks that ran and those that succeeded (made-up runs counted apart), for the scorecard."""
    every = runs()
    real = [r for r in every if not r.get("made_up")]
    ran = [r for r in real if (r.get("rollback") or {}).get("ran")]
    return {"ran": len(ran), "succeeded": sum(1 for r in ran if r["rollback"].get("outcome") == "succeeded"),
            "made_up_apart": len(every) - len(real)}


def erase_hook(name: str, acct: Any) -> int:
    """The hook table's row (agentic_core/auth/erase_person.py HOOKS): the executor's account name or id taken out of
    every run ("an erased account"); every run and its rollback kept."""
    from agentic_core.config import atomic_write_json, store_lock
    from agentic_core.retention import Refused as _R
    keys = {str(k) for k in (name, (acct or {}).get("user_id"), (acct or {}).get("username")) if k}
    if not keys or not store_path().exists():
        return 0
    n = 0
    with store_lock(store_path()):
        try:
            doc = _read()
        except Refused as exc:
            raise _R(exc.reason) from None
        for r in doc["runs"]:
            if r.get("executor") in keys:
                r["executor"] = "an erased account"
                n += 1
            if r.get("requested_by") in keys:           # G88 (FU-2941): who queued it, taken out the same way
                r["requested_by"] = "an erased account"
                n += 1
        if n:
            atomic_write_json(store_path(), doc)
    return n
