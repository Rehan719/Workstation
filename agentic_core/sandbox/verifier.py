"""W2010 (P7.10 clause 1; merged round G07, absorbing N06) - THE ROUND VERIFIER: the checks a round's package must pass,
run in the loop's sandbox, each read as met, unmet or not assessed.

verify(spec, job_id=...) runs the sandbox (agentic_core/sandbox/runner.py) TWICE on fresh copies at the named commit:
  1. THE BASE: no candidate, the package's guard placed (runner's `placed`): the guard must be RED there (a guard green
     on the base tests nothing the candidate changed);
  2. APPLIED: the candidate applied, the guard and the blinds file placed: the guard GREEN; every blind RED
     (scripts/round_tools/blinds.py, whose exit is the count of vacuous and bad blinds: each named); then the register's
     own checks - scripts/followups.py check, scripts/fix_rule_check.py --guard <the guard>, scripts/literal_outcomes.py,
     scripts/readme_figures.py --check.
Each check is MET (the command answered as the check needs), UNMET (it answered otherwise: the reason names what, a
vacuous blind by its name), or NOT ASSESSED (the sandbox refused it, it timed out or was stopped, or the copy does not
hold the tool) - never met by default. The verdict is "met" only when every check is met.

The verifier is the platform's code run by the loop's VERIFIER principal (W2005): it decides nothing - its result is
evidence a commission's verified move reads (a loop principal's verified is held for a person, W3000), and the package
(package.py) carries it to the chain. It writes nothing outside the sandbox's copies and the job's record."""
from __future__ import annotations

import re
import threading
from typing import Any, Callable, Dict, List, Optional

from agentic_core.sandbox import runner

MET, UNMET, NOT_ASSESSED = "met", "unmet", "not assessed"
CHECKS = ("guard_red_on_base", "guard_green_applied", "blinds_all_red", "followups_check", "fix_rule_check",
          "literal_outcomes", "readme_figures_check")
REGISTER_CHECKS = ("followups_check", "fix_rule_check", "literal_outcomes", "readme_figures_check")
NODE = re.compile(r"^integration_tests/test_mvp_spine\.py::(test_w\d+[a-z]?_\w+)$")
PREFIX = re.compile(r"^test_w\d+[a-z]?_$")
#  review 1 (G07): pytest's own summary is the evidence - a guard that FAILED (base), one that PASSED and was neither
#  skipped nor expected to fail (applied)
FAILED = re.compile(r"\b[1-9]\d* failed\b")
PASSED = re.compile(r"\b[1-9]\d* passed\b")
NOT_RUN = re.compile(r"\b(skipped|xfailed|xpassed|deselected|no tests ran)\b")
NO_TOOL = re.compile(r"can't open file|No such file or directory|ModuleNotFoundError", re.I)


class Refused(ValueError):
    """A verification the verifier will not run, with the reason; nothing was run."""


def _spec(spec: Any) -> Dict[str, Any]:
    if not isinstance(spec, dict):
        raise Refused("the verification's specification is not an object")
    g = spec.get("guard") or {}
    node, prefix = g.get("node"), g.get("prefix")
    m = NODE.fullmatch(str(node or ""))
    if not m or not PREFIX.fullmatch(str(prefix or "")) or not m.group(1).startswith(prefix):
        raise Refused("the guard is not named as integration_tests/test_mvp_spine.py::test_w<N>_... with its prefix")
    if not isinstance(g.get("source"), str) or f"def {m.group(1)}(" not in g["source"]:
        raise Refused("the guard's source does not define the guard it names")
    b = spec.get("blinds")
    if not isinstance(b, dict) or not isinstance(b.get("path"), str) or not isinstance(b.get("text"), str):
        raise Refused("the package carries no blinds file ({path, text}): a guard no blind drives red is not verified")
    return {"commit": spec.get("commit"), "allow": spec.get("allow"), "candidate": spec.get("candidate"),
            "node": node, "prefix": prefix, "guard": g["source"], "blinds": {"path": b["path"], "text": b["text"]},
            "seconds": spec.get("seconds"), "disk_mb": spec.get("disk_mb")}


def _cmd(result: Dict[str, Any], name: str) -> Optional[Dict[str, Any]]:
    return next((c for c in result.get("commands") or [] if c.get("name") == name), None)


def _not_ran(result: Dict[str, Any], name: str) -> Optional[str]:
    """Why a command's answer cannot be read as met or unmet (not assessed), or None."""
    if result.get("state") in ("refused", "stopped", "timed_out"):
        return f"the sandbox's run was {result['state']}: {str(result.get('reason'))[:200]}"
    c = _cmd(result, name)
    if c is None:
        return "the command did not run"
    if c.get("timed_out") or c.get("stopped"):
        return "the command ran past its time or was stopped"
    if c.get("exit") not in (0,) and NO_TOOL.search((c.get("stderr") or "") + (c.get("stdout") or "")[-400:]) and \
            name in REGISTER_CHECKS:
        return "the copy does not hold this check's tool"
    return None


def _row(check: str, state: str, basis: str) -> Dict[str, Any]:
    return {"check": check, "state": state, "basis": basis[:400]}


def read_blinds(out: str) -> Dict[str, Any]:
    """blinds.py's lines: {red: [names], vacuous: [names], bad: [names], of: the count its summary says it drove}."""
    got: Dict[str, Any] = {"red": [], "vacuous": [], "bad": [], "of": None}
    for ln in (out or "").splitlines():
        s = re.match(r"^bad:\s*\d+\s+of\s+(\d+)\s+blind", ln.strip())
        if s:
            got["of"] = int(s.group(1))
        m = re.match(r"^(BLIND\(red\)|VACUOUS|BAD BLIND)\s+(.+?)(?:\s+->|:\s+anchor|$)", ln.strip())
        if m:
            got[{"BLIND(red)": "red", "VACUOUS": "vacuous", "BAD BLIND": "bad"}[m.group(1)]].append(m.group(2).strip())
    return got


def assess(base: Dict[str, Any], applied: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The seven checks read from the two runs' results (pure: the tests read it on made-up results too)."""
    rows: List[Dict[str, Any]] = []
    why = _not_ran(base, "pytest_node")
    bc = None if why else _cmd(base, "pytest_node")
    if why:
        rows.append(_row("guard_red_on_base", NOT_ASSESSED, why))
    elif bc["exit"] == 1 and FAILED.search(bc.get("stdout") or ""):
        rows.append(_row("guard_red_on_base", MET, "the guard failed on the base, as it must"))
    elif bc["exit"] != 0:
        #  review 1 (G07): pytest's other exits (collection error, no test collected, usage) are not a guard that FAILED
        rows.append(_row("guard_red_on_base", NOT_ASSESSED, f"the guard did not run to a failure on the base (pytest "
                                                            f"exit {bc['exit']}): no test failed"))
    else:
        rows.append(_row("guard_red_on_base", UNMET, "the guard PASSED on the base: it tests nothing the candidate "
                                                     "changed"))
    why = _not_ran(applied, "pytest_node")
    ac = None if why else _cmd(applied, "pytest_node")
    if why:
        rows.append(_row("guard_green_applied", NOT_ASSESSED, why))
    elif ac["exit"] == 0 and PASSED.search(ac.get("stdout") or "") and not NOT_RUN.search(ac.get("stdout") or ""):
        rows.append(_row("guard_green_applied", MET, "the guard passed with the candidate applied"))
    elif ac["exit"] == 0:
        #  review 1 (G07): exit 0 with the guard skipped (or nothing passed) is no evidence: never met
        rows.append(_row("guard_green_applied", NOT_ASSESSED, "pytest answered 0 but the guard did not pass (skipped "
                                                              "or not run): no evidence"))
    else:
        rows.append(_row("guard_green_applied", UNMET, "the guard failed with the candidate applied"))
    why = _not_ran(applied, "blinds")
    if why:
        rows.append(_row("blinds_all_red", NOT_ASSESSED, why))
    else:
        c = _cmd(applied, "blinds")
        b = read_blinds(c.get("stdout") or "")
        #  review 2 (G07): every blind the file holds is named red - the driver's own count, never fewer red lines
        if c["exit"] == 0 and b["red"] and not b["vacuous"] and not b["bad"] and b["of"] == len(b["red"]):
            rows.append(_row("blinds_all_red", MET, f"every blind drove the guard red ({len(b['red'])})"))
        elif b["vacuous"] or b["bad"]:
            rows.append(_row("blinds_all_red", UNMET, "; ".join(
                [f"a blind left green (vacuous): {n}" for n in b["vacuous"]] +
                [f"a blind whose anchor did not match once: {n}" for n in b["bad"]])))
        else:
            rows.append(_row("blinds_all_red", NOT_ASSESSED if c["exit"] == 0 else UNMET,
                             f"the blinds run named {len(b['red'])} red of {b['of']} it said it drove (exit "
                             f"{c['exit']}): "
                             f"{(c.get('stdout') or c.get('stderr') or '')[-200:]}"))
    for name in REGISTER_CHECKS:
        why = _not_ran(applied, name)
        if why:
            rows.append(_row(name, NOT_ASSESSED, why))
            continue
        c = _cmd(applied, name)
        rows.append(_row(name, MET if c["exit"] == 0 else UNMET,
                         f"exit {c['exit']}" + ("" if c["exit"] == 0 else f": {(c.get('stdout') or '')[-200:]}")))
    return rows


def verify(spec: Any, *, job_id: str, tree: Any = None, stop: Optional[threading.Event] = None,
           check: Optional[Callable[[], None]] = None) -> Dict[str, Any]:
    """The two sandbox runs and the seven checks. Returns {job_id, verdict, checks, base, applied}; the copies are gone
    whatever happened (the runner's)."""
    s = _spec(spec)
    base_spec = {"commit": s["commit"], "allow": s["allow"], "candidate": None,
                 "commands": [{"name": "pytest_node", "args": [s["node"]]}]}
    applied_spec = {"commit": s["commit"], "allow": s["allow"], "candidate": s["candidate"],
                    "commands": [{"name": "pytest_node", "args": [s["node"]]},
                                 {"name": "blinds", "args": [s["blinds"]["path"], "-k", s["prefix"]]},
                                 {"name": "followups_check", "args": []},
                                 {"name": "fix_rule_check", "args": [s["node"]]},
                                 {"name": "literal_outcomes", "args": []},
                                 {"name": "readme_figures_check", "args": []}]}
    for sp in (base_spec, applied_spec):
        for k in ("seconds", "disk_mb"):
            if s.get(k):
                sp[k] = s[k]
    base = runner.run(base_spec, job_id=f"{job_id}-base", tree=tree, stop=stop, check=check,
                      placed={"guard": s["guard"]})
    applied = runner.run(applied_spec, job_id=f"{job_id}-applied", tree=tree, stop=stop, check=check,
                         placed={"guard": s["guard"], "blinds": s["blinds"]})
    rows = assess(base, applied)
    verdict = MET if all(r["state"] == MET for r in rows) else (
        UNMET if any(r["state"] == UNMET for r in rows) else NOT_ASSESSED)

    def brief(r: Dict[str, Any]) -> Dict[str, Any]:
        return {k: r.get(k) for k in ("state", "reason", "commit", "candidate_sha256", "diff_sha256", "placed",
                                      "copy_removed", "seconds")} | {
            "commands": [{k: c.get(k) for k in ("name", "exit", "timed_out", "stopped", "stdout_sha256", "seconds")}
                         for c in r.get("commands") or []]}
    return {"job_id": job_id, "verdict": verdict, "checks": rows, "base": brief(base), "applied": brief(applied),
            "decides": "nothing: a verdict is evidence for the commission's verified move, which a person accepts"}


# ── the job's record and the job runner (kind loop_verify) ───────────────────────────────────────────────────────
def job_folder(job_id: str):
    from agentic_core.organism import jobs
    if not runner.JOB_ID.fullmatch(str(job_id)):
        raise Refused("the job id is not a plain id")
    return jobs.jobs_dir() / "verify" / str(job_id)


def keep_spec(job_id: str, spec: Dict[str, Any]):
    """The verification's specification kept with its job (checked first; written once)."""
    import json
    _spec(spec)
    d = job_folder(job_id)
    d.mkdir(parents=True, exist_ok=True)
    p = d / "spec.json"
    if p.exists():
        raise Refused("this job already has its specification")
    p.write_bytes((json.dumps(spec, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    return p


async def run_job(job: Dict[str, Any], check: Callable[[], None]) -> str:
    """jobs.py's runner for loop_verify: the kept specification verified in a thread; the result kept beside it."""
    import asyncio
    import json
    import os
    from agentic_core.organism import jobs
    d = job_folder(job["id"])
    try:
        spec = json.loads((d / "spec.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise jobs.JobStopped("no verification specification is kept with this job")
    stop = threading.Event()
    fut = asyncio.ensure_future(asyncio.to_thread(verify, spec, job_id=job["id"], stop=stop, check=check))
    try:
        result = await asyncio.shield(fut)
    except asyncio.CancelledError:
        stop.set()
        try:
            await asyncio.wait_for(asyncio.shield(fut), timeout=120)
        except BaseException:                    # noqa: BLE001 - the stop is the answer; the copies are removed
            pass
        raise
    except (Refused, runner.Refused) as e:
        raise jobs.JobStopped(f"refused by the verifier: {e}")
    raw = (json.dumps(result, indent=1, ensure_ascii=False) + "\n").encode("utf-8")
    tmp = d / "result.json.tmp"
    tmp.write_bytes(raw)
    os.replace(tmp, d / "result.json")
    return f"verification {result['verdict']} ({sum(1 for c in result['checks'] if c['state'] == MET)} of " \
           f"{len(result['checks'])} checks met)"
