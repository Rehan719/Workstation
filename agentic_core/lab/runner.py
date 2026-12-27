"""W2503, W2505 (O02, O03, P12.4, P12.6; merged round G09) - THE LAB'S RUNNER: `python -m agentic_core.lab run EXP`
and `python -m agentic_core.lab env SET [--model SLOT]`. A command the Owner runs on a development worker; no route
runs it, and CI runs only its guards' small runs.

A RUN (P12.4 clause 2): one tester sandbox per arm, made with scripts/tester_sandbox.py's make (the arm's commit's
archive, a synthetic seed, its own loopback server where the drive needs one, no keys, AI_ALLOW_EXTERNAL never set);
each trial driven (agentic_core/lab/drives.py) and verified against that sandbox's stores
(agentic_core/lab/verifiers.py); each sandbox stopped and removed by its literal path.

IT REFUSES (clause 3), before anything is made: on the release machine or off a worker (the sandbox's own
availability, which reads the release marker W2008 reads); a sandbox that does not carry the tester sandbox's marker;
free disk under the definition's floor; a drive or verifier whose source differs from the definition's digest.

THE DATA ROOT (clause 4): the real data root's digest (every store file's size and sha256) is read before and after,
and the record says whether they are equal. KEPT WHOLE (clause 5): every trial is kept (pass, fail, error, timeout,
stopped) with its seed; per arm the count of passing trials and an interval from science/stats.py, or "not
computed" with the reason. STOP (clause 7): the stop file the Owner's `stop` command writes ends the run at the next
trial; the trials not run are recorded "stopped"."""
from __future__ import annotations

import copy
import json
import math
import os
import pathlib
import re
import shutil
import statistics
import time
import uuid
from typing import Any, Callable, Dict, List, Optional

from agentic_core.lab import record
from agentic_core.runs_manifest import stamp, trial as _trial

DEFAULT_DISK_FLOOR_MB = 2048
SLOT = re.compile(r"^[a-z][a-z0-9_]{1,40}$")
Refused = record.Refused


def stop_file() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path("lab", "STOP"))


def request_stop(why: str = "the Owner's stop command") -> pathlib.Path:
    """The Owner's Stop: the running experiment ends at its next trial."""
    from agentic_core.config import atomic_write_json, store_lock
    p = stop_file()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        atomic_write_json(p, {"stop": True, "why": str(why)[:200], "at": stamp()})
    return p


def _stopped() -> bool:
    return stop_file().exists()


def refusals(root: pathlib.Path, defn: Dict[str, Any], worker: Optional[Callable[[], Dict[str, Any]]] = None
             ) -> None:
    """Every refusal of clause 3 that can be read before anything is made."""
    from agentic_core.sandbox import runner as _sbx
    a = (worker or _sbx.availability)()
    if not a.get("available"):
        raise Refused("the lab runs only on a development worker, never the release machine: " + str(a.get("why")))
    record.check_functions(defn)
    floor = int(((defn.get("caps") or {}).get("disk_mb")) or DEFAULT_DISK_FLOOR_MB)
    near = pathlib.Path(root)
    while not near.exists() and near != near.parent:
        near = near.parent
    free_mb = shutil.disk_usage(str(near)).free // (1024 * 1024)
    if free_mb < floor:
        raise Refused(f"free disk is {free_mb} MB, under the definition's floor of {floor} MB: nothing was made")
    if defn.get("data") != "synthetic":
        raise Refused("an experiment's data is synthetic: no copy of a person's records is run")


#  W3408 (Owner sitting part A, 19 Dec 2026: AE02 on the slot arm, "TimeoutError: timed out") - AN ENVIRONMENT'S
#  REQUEST WAITS AS LONG AS ITS CASE ALLOWS. The arm's transport was made with tester_sandbox's default of 60 seconds,
#  so a case capped at 120 (caps.seconds, docs/AGENT_ENVIRONMENTS.json) was cut off at half its own cap. An arm named by
#  no environment (an experiment's arm) keeps the transport's default.
TRANSPORT_SECONDS = 60.0
WAIT_AT_MOST = 3600                     # G153 - the longest a run's own command may wait for one case


def case_seconds(arm: str) -> float:
    from agentic_core.lab import fixtures
    try:
        envs = fixtures.environments()
    except Exception:                                       # noqa: BLE001 - an unread set changes no wait
        return TRANSPORT_SECONDS
    for e in envs:
        if e.get("id") == arm:
            s = (e.get("caps") or {}).get("seconds")
            if isinstance(s, (int, float)) and not isinstance(s, bool) and s > 0:
                return float(s)
    return TRANSPORT_SECONDS


#  G153 (FU-3423; P12.6) - A REQUEST NOT FINISHED IN TIME IS A STATED VERDICT. AE02 on a model slot was kept twice as
#  "error: TimeoutError: timed out": no seconds, no place, nothing of what the arm had done. Its cause, read from the code
#  and the kept runs: one /tree request is a planning answer and then one model answer a node, at least three of them one
#  after another, each allowed local_model_budget_s() (180 s) by the platform itself, while the case waits 120 s for all of
#  them: a cap the floor meets in seconds and a small local model cannot. The set's cap is the Owner's to change (the set
#  is signed); here the case is said as "timeout", with its seconds and the model answers the arm's own server had finished
def timed_out(x: BaseException) -> bool:
    """A request (or its connection) that ran out of time, whatever wrapped it."""
    seen = 0
    while x is not None and seen < 6:
        if isinstance(x, TimeoutError) or isinstance(getattr(x, "reason", None), TimeoutError):
            return True
        x, seen = x.__cause__, seen + 1
    return False


def answers_so_far(data: Any) -> Optional[Dict[str, Any]]:
    """What the arm's own server recorded of its local model by now: the seconds of each answer finished, and how many
    attempts failed; no model's name. None when its record cannot be read (said, never read as none)."""
    import json
    from agentic_core.lab import drives
    try:
        p = drives._store_file(pathlib.Path(data), "operations_outcomes.json")
        if not p.exists():
            return {"finished_seconds": [], "failed": 0}
        rows = json.loads(p.read_text(encoding="utf-8"))
        rows = [r for r in rows if isinstance(r, dict) and r.get("kind") == "model_attempt"
                and str(r.get("served_by") or "").split(":", 1)[0] == "ollama"]
        return {"finished_seconds": [round(float(r.get("duration_ms") or 0) / 1000.0, 1) for r in rows
                                     if r.get("success")],
                "failed": sum(1 for r in rows if not r.get("success"))}
    except (OSError, ValueError, TypeError):
        return None


def _did(got: Dict[str, Any], when: str) -> str:
    n = len(got["finished_seconds"])
    return (f"{n} model answer(s) finished {when} (" + ", ".join(f"{x:g}" for x in got["finished_seconds"][:20]) + " s)" if n
            else f"no model answer finished {when}") + f", {got['failed']} failed"


def not_finished(seconds: float, cap: float, made: Optional[Dict[str, Any]]) -> tuple:
    """(why, measures) of a case whose request did not finish in the time it was given."""
    m: Dict[str, Any] = {"seconds": round(seconds, 1), "cap_seconds": cap}
    if made is None:
        return (f"not finished in {cap:g} seconds: the arm's own server did not start and sign its people in, so the "
                "case's request was not sent"), m
    got = answers_so_far(made.get("data"))
    if got is None:
        return f"not finished in {cap:g} seconds; what the arm's server had done by then could not be read", m
    m.update(model_answers=len(got["finished_seconds"]), model_answer_seconds=got["finished_seconds"][:20],
             model_answers_failed=got["failed"])
    return f"not finished in {cap:g} seconds: {_did(got, 'by then')}", m


def _default_make(root: pathlib.Path, arm: str, setting: str, seed: str, serve: bool = False,
                  model_tag: Optional[str] = None, wait_seconds: Optional[float] = None) -> Dict[str, Any]:
    #  W1251 - loaded through registers._script, the one loader of a script by path (the image does not hold it:
    #  registers.NOT_IN_THE_IMAGE says what the lab does without it)
    from agentic_core.api.registers import _script
    ts = _script("tester_sandbox")
    box = root / arm
    #  W2508 (O04, P12.8 clause 3; merged round G20) - A SHADOW RUN: a named slot's model serves only this arm's own
    #  loopback server, in the sandbox's local_model configuration (loopback runtime, external off); no person's request
    #  reaches it. With no slot the arm is on the floor
    configuration = "local_model" if model_tag else "floor"
    ts.make(box, 0, configuration, commit=setting, seed=seed)
    #  Owner Sitting 1 (fault 2, AE03) - the arm's data root is the one its server reads (tester_sandbox.env:
    #  DATA_DIR is R/box/data, made by make), so an environment's initial stores are seeded where the server reads them
    made: Dict[str, Any] = {"root": box, "code": box / "code", "data": box / "box" / "data", "marker": ts.marker(box),
                            "_ts": ts}
    if serve:                                               # its own loopback server, from the copy, no keys
        people = _arm_people(made["data"])                  # Owner Sitting 1 (fault 2): before the server reads it
        prior = os.environ.get("OLLAMA_MODEL")
        if model_tag:
            os.environ["OLLAMA_MODEL"] = model_tag          # read by the sandbox's env() for this one server only
        try:
            port = ts.serve(box)["port"]
        finally:
            if model_tag:
                if prior is None:
                    os.environ.pop("OLLAMA_MODEL", None)
                else:
                    os.environ["OLLAMA_MODEL"] = prior
        #  W3408 - the case's own cap, not the transport's; G153 - or the longer wait the run's own command gave
        send = ts.http_transport(timeout=max(case_seconds(arm), wait_seconds or 0))
        base = f"http://127.0.0.1:{port}"
        try:
            #  G63 (FU-2685, P12.6): every synthetic person of the arm signs in through the sandbox's own route, and
            #  an environment's request is sent as the person it names ("as"): AE09 as one who owns no sibling
            signed = {as_: _bearer(ts.sign_in(send, base, name, pw)) for as_, (name, pw, _uid) in people.items()}
        except Exception:
            _default_teardown(made)                         # its server is stopped and its sandbox removed
            raise
        made.update(base=base, transport=lambda m, u, body, headers: ts._json(send, m, u, body, headers),
                    headers=signed, people={as_: uid for as_, (_n, _pw, uid) in people.items()},
                    #  G84 (FU-2870) - each person's username, for a seed's "{arm person: NAME}" placeholder
                    person_names={as_: n for as_, (n, _pw, _uid) in people.items()})
        if model_tag:
            #  G84 (FU-2901, P12.6) - THE MODEL THE RUN NAMED. A slot arm's server serves the slot as its one local
            #  model (OLLAMA_MODEL above), which answers as "ollama"; AE07 admits that and nothing else nobody named
            made["named_model"] = "ollama"
    return made


#  Owner Sitting 1 (fault 2) - an environment's request is sent "as" its person ("first"); with no headers every
#  request was unauthenticated (401 on every case). The person is a synthetic account written into the arm's OWN
#  users store before its server starts, as the in-process guards write theirs (_people in test_g09_lab.py): role
#  user, a password made at random here and held in memory only, hashed as the platform hashes (pbkdf2_sha256); it
#  signs in through the sandbox's own /api/v1/auth/token. The store is the arm's (R/box/data/users.json): no real key,
#  account or password is read or named, and nothing is written outside the arm's sandbox.
ARM_PERSON = "lab-arm-first"
#  G63 (FU-2685, P12.6) - the arm's synthetic people, by the name an environment's request carries in "as": the first
#  (every case but AE09) and a second, who owns nothing the first owns, so AE09's "not found" is an isolation measure
ARM_PEOPLE = {"first": ARM_PERSON, "second": "lab-arm-second"}


def _arm_people(data: pathlib.Path) -> Dict[str, tuple]:
    """Each synthetic person of ARM_PEOPLE written into the arm's own users store before its server starts: {as:
    (username, password, user_id)}. The passwords are made at random here and held in memory only."""
    import json
    import secrets as _secrets
    from passlib.hash import pbkdf2_sha256
    store = pathlib.Path(data) / "users.json"
    if store.exists():
        raise Refused("the arm's sandbox already holds a users store: its person is not written over it")
    out, rows = {}, {}
    for as_, name in ARM_PEOPLE.items():
        pw, uid = _secrets.token_urlsafe(24), f"{name}-{uuid.uuid4().hex[:12]}"
        rows[name] = {"user_id": uid, "username": name, "role": "user", "hashed_password": pbkdf2_sha256.hash(pw),
                      "created_at": stamp(), "api_keys": [], "synthetic": True}
        out[as_] = (name, pw, uid)
    store.parent.mkdir(parents=True, exist_ok=True)
    store.write_text(json.dumps(rows), encoding="utf-8", newline="\n")
    return out



def _bearer(signed: Dict[str, Any]) -> Dict[str, str]:
    return {"Authorization": f"Bearer {signed['access_token']}"}


def _default_teardown(arm: Dict[str, Any]) -> bool:
    ts = arm.get("_ts")
    if ts is not None:
        try:
            ts.stop(arm["root"])
        except Exception:                                   # noqa: BLE001 - removal below is by literal path
            pass
    box = pathlib.Path(arm["root"])
    shutil.rmtree(str(box), ignore_errors=True)            # the sandbox this run made, by its literal path
    return not box.exists()


#  G98 (W3334, P17.34) - A DRIVE'S OWN FIGURES AND DATA. A drive may return `measures` (figures, by name) and `data` (what
#  it observed, as JSON): the trial keeps both, whole, and the arm's measure of each figure is the median over its trials
#  that passed. A figure named like a score, a figure that is no number, or data past the ceiling is refused:
#  the trial is kept as an error, with no figure (record.scored_keys: no weighted total is computed, stored or shown)
MOST_TRIAL_DATA = 256 * 1024
OWN_MEASURES = ("seconds", "passing_fraction")


def drive_measures(state: Any) -> Dict[str, Any]:
    """{measures, data} of a drive's end state, checked; {} when it returned none."""
    if not isinstance(state, dict):
        return {}
    out: Dict[str, Any] = {}
    figures, data = state.get("measures"), state.get("data")
    if figures is not None:
        if not isinstance(figures, dict) or not all(
                isinstance(k, str) and k not in OWN_MEASURES and isinstance(v, (int, float))
                and not isinstance(v, bool) and math.isfinite(v) for k, v in figures.items()):
            raise ValueError("a drive's measures are finite numbers by name, none of the runner's own names")
        out["measures"] = dict(figures)
    if data is not None:
        if len(json.dumps(data, ensure_ascii=True)) > MOST_TRIAL_DATA:
            raise ValueError("a trial's data is past the record's ceiling")
        out["data"] = data
    bad = record.scored_keys(out)
    if bad:
        raise ValueError(f"a trial's result holds {', '.join(bad[:4])}: no weighted total, score or rank is kept")
    return out


def _medians(trials: List[Dict[str, Any]]) -> Dict[str, float]:
    """Each figure the drive measured: its median over the arm's trials that PASSED (a trial whose figures its verifier
    refused gives the arm none)."""
    got: Dict[str, List[float]] = {}
    for t in trials:
        for k, v in t["measures"].items() if t["outcome"] == "pass" else ():
            if k not in OWN_MEASURES:
                got.setdefault(k, []).append(v)
    return {k: round(statistics.median(v), 3) for k, v in got.items()}


def _arms(defn: Dict[str, Any]) -> List[Dict[str, str]]:
    out = [{"arm": "baseline", "setting": str((defn.get("baseline") or {}).get("commit")
                                              or (defn.get("baseline") or {}).get("setting") or "")}]
    for i, c in enumerate(defn.get("candidates") or []):
        out.append({"arm": f"candidate_{i + 1}", "setting": str(c.get("commit") or c.get("setting") or "")})
    return out


def run_experiment(exp_id: str, root: os.PathLike, *, owner: str = record.OWNER,
                   maker: Optional[Callable[..., Dict[str, Any]]] = None,
                   teardown: Optional[Callable[[Dict[str, Any]], bool]] = None,
                   worker: Optional[Callable[[], Dict[str, Any]]] = None,
                   register: Optional[pathlib.Path] = None, keep: bool = True) -> Dict[str, Any]:
    """Run one experiment of the register; return its record (kept under the data root when keep)."""
    from agentic_core.lab import drives, verifiers
    root = pathlib.Path(root)
    reg = record.load_register(register)
    defn = record.experiment(exp_id, register)
    refusals(root, defn, worker)
    maker, teardown = maker or _default_make, teardown or _default_teardown
    drive = drives.DRIVES[defn["drive"]["name"]]
    verify = verifiers.VERIFIERS[defn["verifier"]["name"]]
    before = record.data_root_digest()
    started = stamp()
    trials: List[Dict[str, Any]] = []
    arms_out: Dict[str, Any] = {}
    stopped = False
    per_trial_s = float((defn.get("caps") or {}).get("seconds_per_trial") or 600)
    for arm in _arms(defn):
        arm_trials: List[Dict[str, Any]] = []
        made: Optional[Dict[str, Any]] = None
        try:
            for seed in defn.get("seeds") or []:
                for n in range(int(defn.get("trials") or 1)):
                    if stopped or _stopped():
                        stopped = True
                        arm_trials.append(_trial(exp_id, arm["arm"], arm["setting"], seed, n, "stopped",
                                                 "the Owner's stop file was present before this trial"))
                        continue
                    t0, own = time.monotonic(), {}
                    try:
                        if made is None:
                            #  W2508 (E2) - an experiment whose arms are settings, not commits, makes each arm's
                            #  sandbox from HEAD; the drive reads the arm's setting
                            made = maker(root, arm["arm"], "HEAD" if defn.get("arms_are") == "settings"
                                         else arm["setting"], str(seed))
                            if not (made.get("marker") or {}).get("synthetic"):
                                raise Refused("the arm's sandbox carries no tester sandbox marker: nothing is driven")
                        state = drive({**made, "setting": arm["setting"]}, str(seed), n)
                        took = time.monotonic() - t0
                        own = drive_measures(state)
                        if isinstance(state, dict) and state.get("not_run"):
                            #  W2508 (E2) - a drive that says this arm does not run here: kept as "not run", never pass
                            outcome, why = "not run", str(state["not_run"])[:300]
                        else:
                            v = verify(state)
                            outcome = ("timeout" if took > per_trial_s else
                                       "pass" if v["verdict"] == verifiers.PASS else "fail")
                            why = v["why"] if outcome != "timeout" else f"the trial took {took:.1f}s, past its cap"
                    except Refused:
                        raise
                    except drives.NotRun as e:
                        #  Owner Sitting 1 (fault 1) - a drive that could not run here: "not run" with the reason,
                        #  never "fail", and outside the denominator (record.arm_summary counts pass and fail only)
                        outcome, why, took = "not run", str(e)[:300], time.monotonic() - t0
                    except Exception as e:                  # noqa: BLE001 - an errored trial is kept, as error
                        if timed_out(e):                    # G153 (FU-3423) - out of time is said as that
                            took = time.monotonic() - t0
                            outcome, why = "timeout", f"not finished in {took:.1f} seconds"
                        else:
                            outcome, why, took = "error", f"{e.__class__.__name__}: {str(e)[:200]}", time.monotonic() - t0
                    arm_trials.append(_trial(exp_id, arm["arm"], arm["setting"], seed, n, outcome, why,
                                             {"seconds": round(took, 3), **own.get("measures", {})},
                                             verifier=defn["verifier"]["name"],
                                             verifier_digest=defn["verifier"]["digest"],
                                             drive=defn["drive"]["name"], drive_digest=defn["drive"]["digest"]))
                    if "data" in own:
                        arm_trials[-1]["data"] = own["data"]
        finally:
            removed = teardown(made) if made is not None else None
        summary = record.arm_summary(arm_trials)
        arms_out[arm["arm"]] = {"setting": arm["setting"], **summary, "sandbox_removed": removed,
                                "measures": {"passing_fraction": (summary["passing"] / summary["denominator"])
                                             if summary["denominator"] else None, **_medians(arm_trials)}}
        trials += arm_trials
    after = record.data_root_digest()
    cal, cal_why = calibration(defn, arms_out)
    rec = {"run_id": f"lab-{exp_id}-{uuid.uuid4().hex[:10]}", "kind": "experiment", "experiment": exp_id,
           "definition_digest": record.digest_of(defn), "register_digest": reg.get("digest"), "owner": owner,
           "data": "synthetic", "nondeterminism": defn.get("nondeterminism"), "trials": trials, "arms": arms_out,
           "data_root_digest_before": before, "data_root_digest_after": after,
           "data_root_unchanged": before == after, "stopped": stopped, "started_at": started, "ended_at": stamp(),
           "calibrated": cal, "calibrated_why": cal_why}
    if keep:
        record.write_run(rec)
    return rec


def calibration(defn: Dict[str, Any], arms: Dict[str, Any]) -> tuple:
    """E1's rule (clause 6): calibrated only if the baseline failed (lost an update) in at least one trial and the
    candidate in none. Other experiments are not calibration runs."""
    if not defn.get("calibrates"):
        return None, "this experiment is not a calibration run"
    #  Owner Sitting 1 (fault 1) - a verdict is never computed from an arm with a trial that did not run
    idle = {k: ((arms.get(k) or {}).get("counts") or {}).get("not run", 0) for k in ("baseline", "candidate_1")}
    if any(idle.values()):
        return None, ("not computed: " + " and ".join(f"the {k} arm has {n} trial(s) not run" for k, n in idle.items()
                                                      if n) + " on this machine, so no calibration is read from it")
    base = (arms.get("baseline") or {}).get("counts") or {}
    cand = (arms.get("candidate_1") or {}).get("counts") or {}
    if base.get("fail", 0) >= 1 and cand.get("fail", 0) == 0 and cand.get("pass", 0) >= 1:
        return True, "the baseline reproduced the known defect in at least one trial and the candidate in none"
    return False, (f"not calibrated: the baseline failed in {base.get('fail', 0)} trial(s) and the candidate in "
                   f"{cand.get('fail', 0)} (with {cand.get('pass', 0)} passing)")


def _pool_tag_ref(tag: Optional[str]) -> Optional[str]:
    from agentic_core.ai.native import pool as _pool
    return _pool.tag_ref(tag)


def run_environments(set_name: str, root: os.PathLike, *, model: Optional[str] = None, owner: str = record.OWNER,
                     maker: Optional[Callable[..., Dict[str, Any]]] = None,
                     teardown: Optional[Callable[[Dict[str, Any]], bool]] = None,
                     worker: Optional[Callable[[], Dict[str, Any]]] = None,
                     envs: Optional[List[Dict[str, Any]]] = None, keep: bool = True,
                     require_signed: bool = False,
                     observe: Optional[Callable[[str, Dict[str, Any]], None]] = None,
                     wait_seconds: Optional[float] = None) -> Dict[str, Any]:
    """P12.6 clause 2: run a set of environments through this runner, on the floor or a named local slot, external
    off. Every case is kept with its denominator; a case not run is "not run", never pass. G98 (W3013, P15.15): OBSERVE,
    where given, is handed a copy of each end state the verifier read (the evaluation harness judges the same states);
    it changes no verdict and nothing of it is kept here.

    G84 (FU-2924): a run with the real sandbox maker (or require_signed) sends only requests the Owner signed: the
    signed record is verified against the pinned key before any sandbox is made (lab/signing.py).

    G153 (FU-3423): SET_NAME may be one environment's id. A case whose request does not finish in its cap is "timeout",
    said with its seconds, never "error" and never pass. WAIT_SECONDS waits longer than the cap to MEASURE the case: one
    that finishes past its cap is still "timeout", with the seconds it took."""
    from agentic_core.lab import drives, fixtures, verifiers
    from agentic_core.sandbox import runner as _sbx
    if model is not None and not SLOT.match(str(model)):
        raise Refused("a model is named by a slot key (lower case, digits and _), never a model's name")
    #  W2508 (O04, P12.8; merged round G20) - a named slot is one of the pool's, its runtime tag read now (the Owner's
    #  setting, else the dated register's); a merged or trained slot is held (MQ41); a slot with no tag is refused
    model_tag = None
    if model is not None:
        from agentic_core.ai.native import pool as _pool
        try:
            model_tag = _pool.slot_tag_for_run(model)
        except _pool.Refused as x:
            raise Refused(str(x)) from None
    a = (worker or _sbx.availability)()
    if not a.get("available"):
        raise Refused("the lab runs only on a development worker, never the release machine: " + str(a.get("why")))
    if os.environ.get("AI_ALLOW_EXTERNAL", "").strip().lower() in ("1", "true", "yes", "on"):
        raise Refused("an environment runs with external off: this process has the outside switch on")
    envs_given = envs is not None
    envs = fixtures.environments() if envs is None else envs
    if wait_seconds is not None and not (isinstance(wait_seconds, (int, float)) and 0 < wait_seconds <= WAIT_AT_MOST):
        raise Refused(f"a run waits between 1 and {WAIT_AT_MOST} seconds for each case")
    chosen = [e for e in envs if set_name in ("all", e.get("set"), e.get("id"))]
    if not chosen:
        raise Refused(f"no environment is in the set {set_name!r}")
    for e in chosen:
        record.check_functions({"drive": e.get("drive"), "verifier": e.get("verifier")})
    #  G84 (FU-2924, P12.6) - THE LAB'S REQUESTS ARE THE OWNER'S ACT: verified before anything is made, sent or
    #  recorded. A run of the real sandboxes cannot skip it (require_signed only adds it to a run with a made-up maker)
    signed: Optional[Dict[str, str]] = None
    if maker is None or require_signed:
        from agentic_core.lab import signing
        try:
            signed = signing.verified(chosen, None if envs_given else fixtures.set_version()["version"])
        except signing.Refused as x:
            raise Refused(str(x)) from None
    #  review 1 (G29, W3020) - A RUN OF A MODEL SLOT EVALUATES A MODEL: it is a use of data, so it passes the
    #  training-data gate and is one lineage record BEFORE any case runs; a refusal there (or a lineage store not read
    #  whole) runs nothing. The floor is the platform's own code, not a model.
    if model is not None:
        from agentic_core import training_gate as _tg
        try:
            _tg.admit("evaluate", [{"digest": record.digest_of(chosen), "provenance": "synthetic",
                                    "made_by": "test" if envs_given else "lab_fixture", "subject": [],
                                    "about_a_person": False, "about_a_child": False}],
                      model_ref=str(model), by="the lab's environment run (W2507)")
        except _tg.Refused as x:
            raise Refused(f"the training-data gate refused this run: {x}") from None
    if envs_given:
        set_version = {"version": None, "digest": record.digest_of(envs)}
    else:
        set_version = fixtures.set_version()
    try:
        set_cal = fixtures.calibrate(envs)
    except Exception as x:                                  # noqa: BLE001 - not calibrated, said
        set_cal = {"calibrated": False, "basis": f"the calibration could not be read ({x.__class__.__name__})"}
    maker, teardown = maker or _default_make, teardown or _default_teardown
    root = pathlib.Path(root)
    before = record.data_root_digest()
    started = stamp()                                       # review 2 - when the run began, not when it was kept
    cases, stopped = [], False
    for e in chosen:
        if stopped or _stopped():
            stopped = True
            cases.append({"environment": e["id"], "outcome": "stopped", "why": "the Owner's stop file was present"})
            continue
        made, measures, t0 = None, {}, time.monotonic()
        cap = float((e.get("caps") or {}).get("seconds") or TRANSPORT_SECONDS)
        try:
            made = maker(root, e["id"], "HEAD", "0" * 32, serve=True, **({"model_tag": model_tag} if model_tag else {}),
                         **({"wait_seconds": float(wait_seconds)} if wait_seconds else {}))
            arm = made if signed is None else {**made, "signed_request": signed[e["id"]]}     # G84 (FU-2924)
            t0 = time.monotonic()
            state = drives.DRIVES[e["drive"]["name"]](arm, "0" * 32, 0, e)
            took = time.monotonic() - t0
            measures = {"seconds": round(took, 1), "cap_seconds": cap}
            state.setdefault("expected_token", (e.get("initial_state") or {}).get("token"))
            v = verifiers.VERIFIERS[e["verifier"]["name"]](state)
            if observe is not None:
                observe(e["id"], copy.deepcopy(state))
            late = took > cap                   # G153 - a run told to wait longer, or a case of several requests
            got = answers_so_far(arm.get("data")) if late else None     # G153 review - a slow model, or its fallback
            cases.append({"environment": e["id"], "measures": measures,
                          "outcome": "timeout" if late else "pass" if v["verdict"] == verifiers.PASS else "fail",
                          "why": (f"not finished in {cap:g} seconds: it finished in {took:.1f}, and its end state then "
                                  f"read {v['verdict']} ({v['why']})"
                                  + (f"; {_did(got, 'in it')}" if got else "")) if late else v["why"]})
        except drives.NotRun as x:                          # Owner Sitting 1 (fault 1): not run, never fail
            cases.append({"environment": e["id"], "outcome": "not run", "why": str(x)[:300]})
        except Exception as x:                              # noqa: BLE001 - kept as error, never as pass
            if timed_out(x):                                # G153 (FU-3423) - a stated verdict, never an error
                why, measures = not_finished(time.monotonic() - t0, max(cap, wait_seconds or 0), made)
                measures["cap_seconds"] = cap                   # G153 review - the case's own cap, not the wait
                cases.append({"environment": e["id"], "outcome": "timeout", "why": why, "measures": measures})
            else:
                cases.append({"environment": e["id"], "outcome": "error",
                              "why": f"{x.__class__.__name__}: {str(x)[:160]}"})
        finally:
            if made is not None:
                teardown(made)
    ran = [c for c in cases if c["outcome"] in ("pass", "fail")]
    after = record.data_root_digest()
    rec = {"run_id": f"lab-env-{uuid.uuid4().hex[:10]}", "kind": "environments", "experiment": f"env:{set_name}",
           "definition_digest": record.digest_of(chosen), "register_digest": None, "owner": owner,
           "data": "synthetic", "nondeterminism": "nondeterministic", "model_slot": model or "floor",
           "trials": [_trial(f"env:{set_name}", c["environment"], model or "floor", "0" * 32, 0, c["outcome"],
                             c["why"], c.get("measures") or {}) for c in cases],
           "arms": {"environments": {"cases": cases, "passing": sum(c["outcome"] == "pass" for c in cases),
                                     "denominator": len(ran), "of": len(cases),
                                     "not_finished": [c["environment"] for c in cases if c["outcome"] == "timeout"],
                                     "not_run": [e["id"] for e in envs if e not in chosen]}},
           "data_root_digest_before": before, "data_root_digest_after": after, "data_root_unchanged": before == after,
           "stopped": stopped, "started_at": started, "ended_at": stamp(), "calibrated": None,
           **({"wait_seconds": float(wait_seconds)} if wait_seconds else {}),
           "calibrated_why": "an environment run is not a calibration; `calibrate` reads the plants",
           #  W2508 (P12.8 clause 1) - the set version the run was on, and whether the set was calibrated then
           #  (P12.6 clause 4: every plant fails and every clean reference passes, read by fixtures.calibrate)
           "set_version": set_version, "set_calibrated": set_cal["calibrated"],
           #  G84 (FU-2924) - whether every request sent was verified against the Owner's signature before sending
           "requests_signed": signed is not None,
           "set_calibrated_basis": set_cal["basis"], "shadow": True,
           #  review 1 (G20) - the slot's runtime tag, by reference (pool.tag_ref: a hash, never the name): a promotion
           #  counts this run only while the slot names the same tag
           "model_tag_sha256": _pool_tag_ref(model_tag),
           "shadow_basis": ("the environment set only, each request sent by the lab to the arm's own loopback server: "
                            "no person's request is served by a candidate (P12.8 clause 3)")}
    if keep:
        record.write_run(rec)
    return rec
