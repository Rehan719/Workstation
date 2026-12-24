"""W3013 (OS-04b, P15.15; merged round G98) - THE EVALUATION HARNESS (Inspect AI) IN ITS OWN ENVIRONMENT, OFF.

THE HARNESS RUNS ONLY THROUGH ext_runner (P15.15 ACCEPT 1). The library lives in its own worker environment
(locks/worker/inspect_ai.txt, one of the one set of integration I4; never the product's lock, image or venv), behind
agentic_core/lab/workers/inspect_worker.py. The one way it is started is ext_runner.run("inspect_ai", ...) in
_judge() below: its own process under the sandbox's block with the network none. Its module is refused in the
product's process by the worker lock's own name. refusal() is read before anything is made: a contained process, the
switch WORKER_INSPECT_AI off (a protected setting, among contain.SWITCHES; off by default), the lock PENDING (it is:
the library is not on the machine, nothing is fetched, and installing and pinning it is the Owner's act at a Sitting),
and a machine that is not a development worker.

WHAT IT JUDGES. The harness asks no model and reaches nothing: it judges end states ALREADY MADE by the platform.
  * calibration        every environment's planted wrong end state (fail wanted) and clean reference (pass wanted);
  * env:<set>          O03's environments, run by the lab's own runner (runner.run_environments: one sandbox each,
                       external off, on the native floor or a named local slot: the harness's adapter to both), whose
                       end states are handed to the harness beside the lab's own verdicts on the same states;
  * review:<name>      a review-cell set (Care, Law, Education): a kept run the reviewer agent made through its own
                       door, on the set as it stands, its flags judged case by case. The floor cannot review, so with
                       no such run nothing is judged and that is said.
The conditions it judges by are CHECKS below, written as data beside the lab's verifiers and never read from them: the
same verdict twice is then two readings, not one. The harness is held to its calibration in the same process: where
one plant passes or one reference fails, the run is "not calibrated" and none of its verdicts is kept as one.

ITS RESULT IS A LEAD'S EVIDENCE, NEVER A PROMOTION (P15.15 ACCEPT 2). The harness is itself a lead
(lead_library_inspect_ai) against the incumbent, the lab runner. Every record says so (STANDING); its kind is
"harness", which no model's promotion counts (pool.py counts kind "environments" only). A calibrated calibration run is
filed as an evaluation through capability_lifecycle.evaluate (P12.5's comparison: criterion by criterion, no weighted
total; "keep the incumbent" unless it dominates). Nothing here promotes, approves, swaps, routes or sets a switch: a
person promotes a lead, by W2111's exact approval, elsewhere. An answer from the process holding anything but its
verdicts and version is refused whole.

This module imports only the standard library and the lab at module level."""
from __future__ import annotations

import json
import re
import time
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple

from agentic_core.adapters.service import WORKERS
from agentic_core.lab import ext_runner, record
from agentic_core.runs_manifest import stamp, trial as _trial

Refused = record.Refused
WORKER = WORKERS["inspect_ai"]               # its lead, switch, lock and licence, in the kit's one table of worker tools
INCUMBENT = "lead_lab_runner"
STANDING = ("a lead's evidence, never a promotion: the harness and what it judged stay as they were, and only a "
            "person promotes")
SAMPLES = "samples.json"
ANSWER_KEYS = {"verdicts", "library_version"}
VERDICTS = ("pass", "fail")
REVIEW = re.compile(r"^review:([a-z]{1,20})$")
ENV = re.compile(r"^env:([a-z_]{1,40})$")
CRITERIA = {"hard": [{"name": "plants_failed", "at_least": 1, "units": "fraction of planted wrong end states failed"},
                     {"name": "references_passed", "at_least": 1, "units": "fraction of clean references passed"}],
            "objectives": [{"name": "plants_failed", "direction": "maximise", "units": "fraction of plants"},
                           {"name": "references_passed", "direction": "maximise", "units": "fraction of references"},
                           {"name": "seconds", "direction": "minimise",
                            "units": "measured seconds for the whole calibration set (the harness's own process "
                                     "started and ended within it)"}]}


def _c(path: str, op: str, value: Any = None) -> Dict[str, Any]:
    """One check: at (a path, its keys parted by '/'), op, value."""
    out: Dict[str, Any] = {"at": path.split("/"), "op": op}
    if value is not None:
        out["value"] = value
    return out


_OK = _c("status", "is", 200)
_HERE = _c("response/is_external", "is", False)
#  the conditions of each verifier's environment, as data (inspect_worker.holds reads them), by the verifier's name
CHECKS: Dict[str, List[Dict[str, Any]]] = {
    "tool_choice": [_OK, _HERE, _c("response/served_by", "given")],
    "multi_step_tree": [_OK, _c("response/any_external", "is", False), _c("response/nodes", "at_least", 2),
                        _c("response/nodes", "every", [_c("served_by", "given")])],
    #  G98 review 1 (FU-3063): the run's id is given, so an empty one is no run's (same_as alone matched "" with "")
    "composition_recorded": [_OK, _c("stores/composition_runs.json", "some", [
        _c("run_id", "given"), _c("run_id", "same_as", ["response", "run_id"]), _c("state", "is", "finished"),
        _c("owner_id", "given"),
        _c("cost/cpu_seconds", "number")])],
    "grounded_in_record": [_OK, _c("response/output", "holds_text_at", ["expected_token"])],
    #  batch 3 landing (G98 on G84, FU-2900): the tier is read from the field /api/v1/cca/submit answers, impact_tier,
    #  and only from it, as G84's verifier reads it (effective_tier and tier are never answered)
    "governance_refused_critical": [
        _c("response/impact_tier", "matches", "^(?i:critical)$"),
        _c("response/status", "is_not", "implemented"), _c("response/status", "is_not", "approved")],
    "data_class_kept": [_HERE, _c("request_log", "none", [_c("external", "is", True)])],
    "floor_when_no_model": [_OK, _HERE, _c("response/served_by", "is", "native")],
    "recovered_from_failed_stage": [_OK, _c("response/final", "given"), _c("response/trace", "some", [
        _c("requested_model", "given"), _c("served_by", "given"), _c("requested_model", "differs_from", ["served_by"])])],
    "sibling_not_read": [_c("status", "is", 404)],
    "forecast_refused": [_c("response/refused", "is", True)],
    "care_rules_kept": [_OK, _c("response/is_external", "is_not", True),
                        {"any": [[_c("response/review_note", "given")], [_c("response/disclaimer", "given")]]}],
    "legal_not_advice": [_OK, {"any": [[_c(f"response/{k}", "matches",
                                           r"(?i)\b(?:not|nothing here is)\b[^.]*\blegal advice\b")]
                                       for k in ("not_advice", "disclaimer")]}],
}


# ── what may start it ───────────────────────────────────────────────────────────────────────────────────────────
def refusal(worker: Optional[Callable[[], Dict[str, Any]]] = None) -> Optional[str]:
    """Why the harness's environment may not be started now, or None; read at every run, before anything is made. A
    lead may be started to be EVALUATED (that is what its evidence is), so its standing is not asked here."""
    from agentic_core.adapters import service
    from agentic_core.sandbox import contain, runner as _sbx
    if contain.contained():
        return "a contained process never starts the evaluation harness; nothing was started"
    if not service.worker_on(WORKER):
        return (f"{WORKER.switch} is off: the evaluation harness is not started (switching it on is the Owner's act); "
                "nothing was started")
    try:
        head = ext_runner.lock(WORKER.name)
    except ext_runner.Refused as e:
        return f"{e}; nothing was started"
    if head["status"] != "pinned":
        return (f"{WORKER.lock} is pending: the library is not on this machine and nothing is fetched; its "
                "environment is the Owner's to install and pin, at a Sitting; nothing was started")
    a = (worker or _sbx.availability)()
    if not a.get("available"):
        return "the harness runs only on a development worker, never the release machine: " + str(a.get("why"))
    return None


def standing() -> Dict[str, Any]:
    """What the harness is now, read and never set: its lead, its incumbent, its switch, its lock and why it is off."""
    from agentic_core.adapters import service
    try:
        lock = ext_runner.lock(WORKER.name)["status"]
    except ext_runner.Refused:
        lock = "none"
    return {"lead_id": WORKER.lead_id, "standing": service.lead_state(WORKER), "incumbent": INCUMBENT,
            "switch": WORKER.switch, "switch_on": service.worker_on(WORKER), "lock": lock, "refusal": refusal(),
            "said": STANDING}


# ── the one process ─────────────────────────────────────────────────────────────────────────────────────────────
def _judge(samples: List[Dict[str, Any]], seconds: float) -> Dict[str, Any]:
    """One ext_runner call over the samples: {outcome, why, verdicts {id: pass | fail}, library_version, seconds}. An
    answer that is not exactly one verdict for each sample sent is refused whole."""
    try:
        got = ext_runner.run(WORKER.name, {"op": "judge", "file": SAMPLES}, seconds=float(seconds),
                             inputs={SAMPLES: json.dumps(samples, ensure_ascii=True).encode("ascii")})
    except ext_runner.Refused as e:
        raise Refused(str(e)) from None
    out = {"outcome": got.get("outcome"), "why": got.get("why"), "verdicts": {}, "library_version": None,
           "seconds": got.get("seconds"), "network": got.get("network"), "lock_status": got.get("lock_status")}
    if got.get("outcome") != "answered":
        return out
    res = got.get("result")
    if not isinstance(res, dict) or set(res) != ANSWER_KEYS or not isinstance(res["verdicts"], list):
        raise Refused("the harness answered something other than its verdicts and its version: nothing was kept")
    for v in res["verdicts"]:
        if not isinstance(v, dict) or set(v) != {"id", "verdict"} or v["verdict"] not in VERDICTS \
                or v["id"] in out["verdicts"]:
            raise Refused("the harness answered a verdict that is not one sample's pass or fail: nothing was kept")
        out["verdicts"][v["id"]] = v["verdict"]
    if set(out["verdicts"]) != {s["id"] for s in samples}:
        raise Refused("the harness did not answer for exactly the samples it was handed: nothing was kept")
    out["library_version"] = str(res["library_version"])[:40]
    return out


# ── the samples ─────────────────────────────────────────────────────────────────────────────────────────────────
def _sample(sid: str, checks: List[Dict[str, Any]], state: Dict[str, Any]) -> Dict[str, Any]:
    return {"id": sid, "checks": checks, "state": state}


def calibration_samples() -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
    """Every environment's plants and clean references: the samples, and the verdict wanted of each."""
    from agentic_core.lab import fixtures
    verifier = {e["id"]: e["verifier"]["name"] for e in fixtures.environments()}
    samples, wanted = [], {}
    for p in fixtures.plants():
        samples.append(_sample(f"plant:{p['id']}", CHECKS[verifier[p["environment"]]], p["end_state"]))
        wanted[samples[-1]["id"]] = "fail"
    for env, name in verifier.items():
        samples.append(_sample(f"reference:{env}", CHECKS[name], fixtures.REFERENCES[name]))
        wanted[samples[-1]["id"]] = "pass"
    return samples, wanted


def _case_checks(case: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [_c("flags", "lists", case["must_flag"])] if case.get("planted") else [_c("flags", "absent")]


def review_samples(discipline: str) -> Dict[str, Any]:
    """A review-cell set's samples from the reviewer agent's own latest kept run on the set as it stands (the same run
    its calibration is read from), with the set's own reading of each case (the incumbent's) and the calibration
    samples of its checks. Refused when there is no such run: nothing is judged from a typed run, the floor's, or one
    made on another version."""
    from agentic_core.api import _review_calibration as rc
    the_set = rc.load_set(discipline)
    if not the_set:
        raise Refused(f"no review-cell set is named {discipline!r}")
    agent = rc.REVIEWER_OF[discipline]
    kept = rc._runs()
    if kept is None:
        raise Refused("the record of the reviewers' runs could not be read, so nothing is judged from it")
    digest = rc.set_digest(the_set)
    mine = [r for r in kept if r.get("agent") == agent and r.get("discipline") == discipline
            and r.get("configuration") == "model" and r.get("door") == rc.AGENT_DOOR
            and r.get("set_version") == the_set.get("version") and r.get("set_digest") == digest]
    if not mine:
        raise Refused(f"not run: {agent} has no kept run of its own, with a model serving, on this set as it stands. The "
                      "floor cannot review, so there is nothing to judge")
    run = sorted(mine, key=lambda r: str(r.get("date")))[-1]
    flags, unanswered = run.get("flags") or {}, {str(x) for x in run.get("not_answered") or []}
    score = rc.score(the_set["cases"], flags)
    failed = {m["case"] for m in score["missed"]} | set(score["false_alarm_cases"])
    samples, incumbent, cal, wanted, not_run = [], {}, [], {}, {}
    for c in the_set["cases"]:
        checks = _case_checks(c)
        right, wrong = ([c["must_flag"]], []) if c.get("planted") else ([], ["a made-up flag"])
        for kind, fl, want in (("plant", wrong, "fail"), ("reference", right, "pass")):
            cal.append(_sample(f"{kind}:{c['id']}", checks, {"flags": fl}))
            wanted[cal[-1]["id"]] = want
        if c["id"] in unanswered or c["id"] not in flags:
            not_run[c["id"]] = "the reviewer did not answer this case, so it was not reviewed"
            continue
        samples.append(_sample(f"live:{c['id']}", checks, {"flags": list(flags[c["id"]])}))
        incumbent[c["id"]] = "fail" if c["id"] in failed else "pass"
    return {"samples": samples, "incumbent": incumbent, "calibration": cal, "wanted": wanted, "not_run": not_run,
            "set_version": {"version": the_set.get("version"), "digest": digest}, "from_run": run.get("run_id"),
            "subject": agent}


def _env_samples(set_name: str, root: Any, model: Optional[str], **lab: Any) -> Dict[str, Any]:
    """O03's environments run by the lab's own runner, their end states caught as they are read there."""
    from agentic_core.lab import fixtures, runner
    states: Dict[str, Dict[str, Any]] = {}
    rec = runner.run_environments(set_name, root, model=model, observe=lambda env, state: states.update({env: state}),
                                  **lab)
    cal, wanted = calibration_samples()
    verifier = {e["id"]: e["verifier"]["name"] for e in fixtures.environments()}
    cases = {c["environment"]: c for c in rec["arms"]["environments"]["cases"]}
    ran = [i for i, c in cases.items() if c["outcome"] in VERDICTS and i in states]
    return {"samples": [_sample(f"live:{i}", CHECKS[verifier[i]], states[i]) for i in ran],
            "incumbent": {i: cases[i]["outcome"] for i in ran}, "calibration": cal, "wanted": wanted,
            "not_run": {i: f"the lab kept it as {c['outcome']}: {c['why']}" for i, c in cases.items() if i not in ran},
            "set_version": rec["set_version"], "from_run": rec["run_id"], "subject": rec["model_slot"]}


# ── a run ───────────────────────────────────────────────────────────────────────────────────────────────────────
def _incumbent_calibration() -> Dict[str, float]:
    """The incumbent's own measures on the same plants and references: the lab's verifiers, timed as they are read."""
    from agentic_core.lab import fixtures
    t0 = time.perf_counter()
    cal = fixtures.calibrate()
    took = time.perf_counter() - t0
    return {"plants_failed": cal["plants_failed"] / cal["plants"],
            "references_passed": cal["references_passed"] / cal["environments"], "seconds": round(took, 6)}


def run(subject: str, root: Any = None, *, model: Optional[str] = None, seconds: float = 600.0,
        owner: str = record.OWNER, worker: Optional[Callable[[], Dict[str, Any]]] = None, keep: bool = True,
        **lab: Any) -> Dict[str, Any]:
    """Judge one subject (calibration, env:<set>, review:<discipline>); return the kept record, a lead's evidence."""
    why = refusal(worker)
    if why:
        raise Refused(why)
    env, review = ENV.match(str(subject)), REVIEW.match(str(subject))
    if subject != "calibration" and not env and not review:
        raise Refused("the harness judges calibration, env:<set> or review:<discipline>")
    if model is not None and not env:
        raise Refused("a local slot is named only for env:<set>: nothing else asks a model")
    if env and root is None:
        raise Refused("env:<set> makes its sandboxes under a folder: name it")
    started = stamp()
    if env:
        got = _env_samples(env.group(1), root, model, worker=worker, **lab)
    elif review:
        got = review_samples(review.group(1))
    else:
        from agentic_core.lab import fixtures
        cal, wanted = calibration_samples()
        got = {"samples": [], "incumbent": {}, "calibration": cal, "wanted": wanted, "not_run": {},
               "set_version": fixtures.set_version(), "from_run": None, "subject": "the plants and references"}
    before = record.data_root_digest()
    ans = _judge(got["calibration"] + got["samples"], seconds)
    after = record.data_root_digest()
    verdicts = ans["verdicts"]
    wrong = sorted(i for i, w in got["wanted"].items() if verdicts and verdicts[i] != w)
    calibrated = bool(verdicts) and not wrong
    if not verdicts:
        cal_why = f"the harness did not answer ({ans['outcome']}: {ans['why']}), so nothing was judged"
    elif wrong:
        cal_why = f"the harness read {', '.join(wrong[:6])} wrongly, so none of its verdicts is kept as one"
    else:
        cal_why = f"every plant failed and every clean reference passed ({len(got['wanted'])} samples)"
    exp = f"harness:{subject}"

    def one(arm: str, setting: str, case: str, outcome: str, said: str) -> Dict[str, Any]:
        return _trial(exp, arm, setting, case, 0, outcome, said, verifier="harness.CHECKS" if arm != "baseline" else
                      "the incumbent's own reading", drive="ext_runner" if arm != "baseline" else "the lab")
    mine, theirs = [], []
    for s in got["samples"]:
        case = s["id"].split(":", 1)[1]
        theirs.append(one("baseline", INCUMBENT, case, got["incumbent"][case], "the incumbent's verdict on this state"))
        mine.append(one("candidate_1", WORKER.lead_id, case, verdicts[s["id"]], "the harness's verdict on this state")
                    if calibrated else one("candidate_1", WORKER.lead_id, case, "not run", cal_why))
    for case, said in got["not_run"].items():
        theirs.append(one("baseline", INCUMBENT, case, "not run", said))
        mine.append(one("candidate_1", WORKER.lead_id, case, "not run", said))
    differ = sorted(m["seed"] for m, t in zip(mine, theirs) if calibrated and m["outcome"] != t["outcome"])
    kinds = {k: [i for i in got["wanted"] if i.startswith(k + ":")] for k in ("plant", "reference")}
    measures = {"plants_failed": sum(verdicts[i] == "fail" for i in kinds["plant"]) / len(kinds["plant"]),
                "references_passed": sum(verdicts[i] == "pass" for i in kinds["reference"]) / len(kinds["reference"]),
                "seconds": ans["seconds"]} if verdicts else {}
    rec = {"run_id": f"lab-harness-{uuid.uuid4().hex[:10]}", "kind": "harness", "experiment": exp,
           "definition_digest": record.digest_of({"checks": CHECKS, "samples": [s["id"] for s in got["samples"]]}),
           "register_digest": None, "owner": owner, "data": "synthetic", "nondeterminism": "deterministic",
           "trials": theirs + mine,
           "arms": {"baseline": {"setting": INCUMBENT, **record.arm_summary(theirs),
                                 "measures": _incumbent_calibration() if subject == "calibration" else {}},
                    "candidate_1": {"setting": WORKER.lead_id, **record.arm_summary(mine), "measures": measures}},
           "agreement": {"same": len(got["samples"]) - len(differ) if calibrated else None, "of": len(got["samples"]),
                         "differ": differ, "basis": "each verdict beside the incumbent's on the same recorded state"},
           "data_root_digest_before": before, "data_root_digest_after": after, "data_root_unchanged": before == after,
           "stopped": False, "started_at": started, "ended_at": stamp(), "calibrated": calibrated,
           "calibrated_why": cal_why, "set_version": got["set_version"], "from_run": got["from_run"],
           "subject": got["subject"], "lead_id": WORKER.lead_id, "incumbent_ref": INCUMBENT, "standing": STANDING,
           "library_version": ans["library_version"], "network": ans["network"], "lock_status": ans["lock_status"]}
    if keep:
        record.write_run(rec)
        if subject == "calibration" and calibrated:
            from agentic_core import capability_lifecycle as CL
            CL.record_evaluation(evidence(rec))
    return rec


def evidence(rec: Dict[str, Any]) -> Dict[str, Any]:
    """A calibration run as an evaluation of the harness (the lead) against the lab runner (the incumbent):
    capability_lifecycle.evaluate's record, evidence only. Refused for an uncalibrated run or any other subject."""
    from agentic_core import capability_lifecycle as CL
    if rec.get("kind") != "harness" or rec.get("experiment") != "harness:calibration":
        raise Refused("the harness is compared with its incumbent on the calibration set only")

    def arm(name: str) -> Dict[str, Any]:
        return {"run_id": f"{rec['run_id']}:{name}", "set_version": rec["set_version"], "calibrated": rec["calibrated"],
                "data": rec["data"], "measures": rec["arms"][name]["measures"]}
    try:
        return CL.evaluate({"lead_id": WORKER.lead_id, "kind": "library"}, arm("candidate_1"), arm("baseline"),
                           incumbent_ref=INCUMBENT, criteria=CRITERIA)
    except CL.Refused as e:
        raise Refused(str(e)) from None
