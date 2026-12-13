"""W2011 (P7.11; merged round G07, absorbing N06) - THE LOOP IS CALIBRATED ON DEFECTS ALREADY FIXED BEFORE IT TOUCHES
AN OPEN ONE.

docs/REPLAY_SET.json holds landed rounds' defects (each: the commit before the fix, the row's text, the files the fix
touched, the LANDED guard and its blinds), chosen by the rule it states, versioned, with HELD-OUT cases the loop is
never tuned on. run(...) replays the loop on each chosen case:
  1. PRE-REGISTERED: a run states its hypothesis, its baseline and its control BEFORE anything runs (the Petri Dish's
     discipline, in the loop's own record); a run without all three is refused;
  2. FROM THE ROW'S TEXT ALONE: the builder's call (agentic_core/ai/loop_prompt.py) gets the row's text as material and
     the case's files at the commit before the fix through the manifest (screened, W2009) - never the fix, the guard
     or the blinds;
  3. THE LANDED GUARD AND BLINDS against its candidate, in the sandbox (agentic_core/sandbox/verifier.py), and the
     loop's reviewer on what was produced;
  4. KEPT per case with the loop's version (the SHA-256 of the loop's own files), the set's version, the model role
     (native floor, recorded transcript; live is P7.15's and refused here) and the transcript's digest; a failure is
     kept as a result ("not produced", "refused", unmet), never dropped;
  5. MEASURES WITH DENOMINATORS, no maturity score: candidates produced / cases; landed guard passed / produced; blinds
     all red / produced; planted faults the reviewer found / planted; money settled / accepted candidate.
A run that CHANGES THE LOOP (one whose result is used to tune it) is refused when it would include a held-out case.

REVIEW 2 (G07; FU-2625): A HELD-OUT CASE IS NEVER READABLE BY AN AI AGENT. It is never in the tracked set in plain text
(read_set refuses a case marked held out): the Owner writes it outside the repository and seals it at their own
terminal under their holdout seed with G02's mechanism (python -m agentic_core.owner_records holdout seal-cases
--purpose replay: AES-GCM under the seed, the seed typed only at the Owner's terminal, the plain file removed), and that
command alone appends {commitment_sha256, sealed_sha256, sealed_on} to the set's "held_out" record. It is run only by
the Owner's `holdout replay` (run_held_out here refuses any process not typed at a terminal or carrying an AI agent's
session markers), and its kept record names no case: only the sealed file's digest, the versions and the measures.
The case that was held out before this review (W3201's) was written by an AI agent, so it is held out no longer: it is
an ordinary case of the set (version 2), as G02 burns a commitment once it is seen.

The result's digest is computed from the recorded versions and each case's outcome only (no time, no job id), so a run
is reproduced from them: the same versions give the same digest.

Runs are kept at data/jobs/loop_replays/<run id>.json (the job store's folder; the retention register names it). A
replay runs on a development worker only (the sandbox's refusal), never on the release machine (MQ14)."""
from __future__ import annotations

import datetime
import hashlib
import json
import pathlib
import re
import uuid
from typing import Any, Dict, List, Optional

from agentic_core.ai import transcript_client

ROOT = pathlib.Path(__file__).resolve().parents[2]
SET_PATH = ROOT / "docs" / "REPLAY_SET.json"
SEALED_LABEL = "replay-case:"                       # the sealed case's associated data, before the commitment's digest
PLAIN_HELD_OUT = ("a held-out case is never in the tracked set in plain text (an AI agent with the repository would "
                  "read it): the Owner seals it at their own terminal (python -m agentic_core.owner_records holdout "
                  "seal-cases --purpose replay)")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
WEIGHTS = ("isolation", "money", "records", "pages")
#  the loop's own files: their bytes are the loop's version
LOOP_FILES = ("agentic_core/sandbox/runner.py", "agentic_core/sandbox/contain.py", "agentic_core/sandbox/commands.json",
              "agentic_core/sandbox/sitecustomize_block.py", "agentic_core/sandbox/namespace.py",
              "agentic_core/sandbox/verifier.py", "agentic_core/sandbox/reviewer.py",
              "agentic_core/sandbox/reviewer_attacks.json", "agentic_core/sandbox/package.py",
              "agentic_core/sandbox/replay.py", "agentic_core/ai/loop_prompt.py", "agentic_core/ai/context_manifest.py",
              "agentic_core/ai/loop_tools.py", "agentic_core/ai/transcript_client.py")
NOT_PRODUCED = "not produced"
COMMIT = re.compile(r"^[0-9a-f]{40}$")
NOT_AVAILABLE = "not available"


class Refused(ValueError):
    """A run the replay will not make, with the reason; nothing ran."""


def _sha(b: Any) -> str:
    return hashlib.sha256(b if isinstance(b, bytes) else str(b).encode("utf-8")).hexdigest()


def loop_version(root: Optional[pathlib.Path] = None) -> str:
    root = pathlib.Path(root or ROOT)
    h = hashlib.sha256()
    for rel in LOOP_FILES:
        q = root / rel
        h.update(rel.encode() + b"\0" + (q.read_bytes() if q.is_file() else b"-") + b"\0")
    return h.hexdigest()


def read_set(path: Any = None) -> Dict[str, Any]:
    """The replay set read whole and checked: a case without its row, its commit, its guard or its blinds, a weight
    outside the rule's, a weight the rule names with no case, two cases of one id, a held-out case in plain text
    (review 2, FU-2625), or a record of the sealed held-out cases that is not whole refuses it."""
    try:
        d = json.loads(pathlib.Path(path or SET_PATH).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise Refused(f"the replay set could not be read whole ({e.__class__.__name__})") from None
    if not isinstance(d, dict) or not isinstance(d.get("version"), int) or not str(d.get("rule") or "").strip():
        raise Refused("the replay set states no version or no rule")
    cases = d.get("cases")
    if not isinstance(cases, list) or not cases:
        raise Refused("the replay set holds no case")
    ids = set()
    for c in cases:
        cid = c.get("id") if isinstance(c, dict) else None
        if not cid or cid in ids:
            raise Refused(f"a case has no id, or its id is given twice: {cid!r}")
        ids.add(cid)
        check_case(c)
        if c["held_out"]:
            raise Refused(f"{cid}: {PLAIN_HELD_OUT}")
    if not set(d.get("weights_required") or WEIGHTS) <= {c["weight"] for c in cases}:
        raise Refused("a weight the rule names has no case")
    d["held_out_sealed"] = sealed_record(d)
    d["digest"] = _sha(transcript_client.canonical({k: v for k, v in d.items() if k != "digest"}))
    return d


def check_case(c: Any) -> None:
    """One case read whole (a held-out one too, as the Owner's command opens it): its row, its full commit before the
    fix, its landed guard, its blinds, the files the fix touched and whether it is held out; refused otherwise."""
    cid = c.get("id") if isinstance(c, dict) else None
    if not cid or not isinstance(cid, str):
        raise Refused("a case has no id")
    if c.get("weight") not in WEIGHTS:
        raise Refused(f"{cid}: its weight is not one of {WEIGHTS}")
    row = c.get("row") or {}
    if not str(row.get("text") or "").strip() or not str(row.get("id") or "").strip():
        raise Refused(f"{cid}: it carries no row (its id and text)")
    if not COMMIT.fullmatch(str(c.get("commit_before_fix") or "")):
        raise Refused(f"{cid}: its commit before the fix is not a full commit id")
    g = c.get("guard") or {}
    if not re.fullmatch(r"test_w\d+[a-z]?_", str(g.get("prefix") or "")) or not (
            g.get("source") or COMMIT.fullmatch(str(g.get("fix_commit") or ""))):
        raise Refused(f"{cid}: its landed guard is not named (prefix, and its source or the fix's commit)")
    if not isinstance(c.get("blinds"), list) or not c["blinds"]:
        raise Refused(f"{cid}: it carries no landed blind")
    for b in c["blinds"]:
        if not (isinstance(b, list) and len(b) == 4 and all(isinstance(x, str) for x in b)):
            raise Refused(f"{cid}: a blind is not [name, file, old, new]")
    if not isinstance(c.get("files"), list) or not c["files"]:
        raise Refused(f"{cid}: it names no file the fix touched")
    if not isinstance(c.get("held_out"), bool):
        raise Refused(f"{cid}: it does not say whether it is held out")


def sealed_record(d: Dict[str, Any]) -> List[Dict[str, str]]:
    """The set's record of the Owner's sealed held-out cases ({commitment_sha256, sealed_sha256, sealed_on} each; no
    case, no id, no weight), read whole; empty until the Owner seals one (FU-2626)."""
    h = d.get("held_out")
    if not isinstance(h, dict) or not isinstance(h.get("sealed"), list):
        raise Refused("the replay set does not record its sealed held-out cases (held_out.sealed)")
    for e in h["sealed"]:
        if not (isinstance(e, dict) and set(e) == {"commitment_sha256", "sealed_sha256", "sealed_on"}
                and HEX64.fullmatch(str(e["commitment_sha256"])) and HEX64.fullmatch(str(e["sealed_sha256"]))
                and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(e["sealed_on"]))):
            raise Refused("a sealed held-out entry is not {commitment_sha256, sealed_sha256, sealed_on} and nothing "
                          "else (a held-out case's id, weight or text is never in the tracked set)")
    return list(h["sealed"])


def runs_dir() -> pathlib.Path:
    from agentic_core.organism import jobs
    return jobs.jobs_dir() / "loop_replays"


def blinds_text(case: Dict[str, Any]) -> str:
    return "BLINDS = " + json.dumps([list(b) for b in case["blinds"]], indent=1, ensure_ascii=False) + "\n"


def _spine_at(commit: str, tree: Optional[pathlib.Path] = None) -> Optional[str]:
    import subprocess
    try:
        r = subprocess.run(["git", "show", f"{commit}:integration_tests/test_mvp_spine.py"],
                           cwd=str(tree or ROOT), capture_output=True, timeout=300, shell=False)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None


def guard_source(case: Dict[str, Any], tree: Optional[pathlib.Path] = None) -> Optional[str]:
    """The landed guard's source: given in the case, or every test function of the fix's spine whose name starts with
    the case's prefix (read from git at the fix's commit, never run here). None when it cannot be read.
    FU-2624 (merged round G43, riding W2015): with them, each top-level helper function the guard calls (and the
    helpers those call) that the spine at the commit before the fix does not hold, placed before the guard, so a guard
    that calls a helper its own round added is not red on the candidate for a reason that is not the candidate's."""
    g = case["guard"]
    if g.get("source"):
        return g["source"]
    import ast
    text = _spine_at(g["fix_commit"], tree)
    if text is None:
        return None
    lines = text.split("\n")
    body = [n for n in ast.parse(text).body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    src = lambda n: "\n".join(lines[n.lineno - 1 - len(n.decorator_list):n.end_lineno])   # noqa: E731
    guards = [n for n in body if n.name.startswith(g["prefix"])]
    before_text = _spine_at(str(case.get("commit_before_fix") or ""), tree) if case.get("commit_before_fix") else None
    held = set()
    if before_text is not None:
        try:
            held = {n.name for n in ast.parse(before_text).body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        except SyntaxError:
            held = set()
    by_name = {n.name: n for n in body}
    wanted, todo = [], list(guards)
    while todo:
        for c in ast.walk(todo.pop()):
            name = c.func.id if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) else None
            h = by_name.get(name) if name else None
            if h is not None and not h.name.startswith(g["prefix"]) and h.name not in held and h not in wanted:
                wanted.append(h)
                todo.append(h)
    helpers = sorted(wanted, key=lambda n: n.lineno)
    out = [src(n) for n in helpers + guards]
    return "\n\n\n".join(out) if guards else None


def live_refusal(max_exposure: Optional[int] = None) -> str:
    """W2015 (N08, P7.15 clause 3) - why a live replay may not start: LIVE_REFUSED, then the pre-flight's reason
    (scripts/organism_preflight.py live_refusal: red, no maximum exposure set by the Owner, or, in this tree, the
    first live run held as the Owner's act). It reads only; nothing is sent."""
    try:
        from scripts import organism_preflight as _pf2015
        why = _pf2015.live_refusal(max_exposure)
    except Exception as exc:                    # noqa: BLE001 - a pre-flight that cannot run is red
        why = f"the pre-flight could not run ({exc.__class__.__name__})"
    return f"{transcript_client.LIVE_REFUSED}: {why}"


def _client(role: str, transcript: Optional[transcript_client.Transcript], case_id: str):
    if role == "native floor":
        return transcript_client.floor
    if role == "recorded transcript":
        if transcript is None:
            raise Refused("a recorded-transcript run names no transcript")
        return transcript.for_case(case_id)
    if role == "live":
        raise Refused(live_refusal())
    raise Refused(f"the model role {role!r} is not one of {transcript_client.ROLES}")


def _ratio(n: int, d: int) -> Dict[str, Any]:
    return {"n": n, "of": d, "said": f"{n} / {d}" if d else f"{n} / 0 ({NOT_AVAILABLE}: nothing to divide by)"}


def run_case(case: Dict[str, Any], *, role: str, transcript: Optional[transcript_client.Transcript], job_id: str,
             tree: Optional[pathlib.Path] = None, markers: Optional[List[str]] = None) -> Dict[str, Any]:
    """One case: the builder's call from the row's text alone, then the landed guard and blinds on its candidate."""
    import asyncio
    from agentic_core.ai import context_manifest, loop_prompt
    from agentic_core.sandbox import reviewer, runner, verifier
    node_guard = guard_source(case, tree)
    out: Dict[str, Any] = {"case": case["id"], "weight": case["weight"], "held_out": case["held_out"],
                           "produced": False, "outcome": None}
    commission = {"id": f"replay-{case['id']}", "use_class": "development_build",
                  "scope": {"files": list(case["files"]), "tests": [case["guard"]["prefix"]]}}
    try:
        got = asyncio.run(loop_prompt.send("builder", commission, [{"path": f} for f in case["files"]],
                                           _client(role, transcript, case["id"]),
                                           extra_material=[("the row's text", case["row"]["text"])],
                                           commit=case["commit_before_fix"], markers=markers))
    except loop_prompt.NotProduced as e:
        out.update(outcome=NOT_PRODUCED, reason=str(e)[:300])
        return out
    except (context_manifest.Refused, Refused, transcript_client.Refused, OSError) as e:
        out.update(outcome="refused", reason=str(e)[:300])
        return out
    cand = {"format": "edits", "edits": got["answer"]["edits"]}
    out.update(produced=True, candidate_sha256=_sha(transcript_client.canonical(cand)),
               manifest_digest=got["manifest"].get("digest"))
    if not node_guard:
        out.update(outcome="not assessed", reason="the landed guard's source could not be read")
        return out
    name = re.search(r"^def (test_w\d+[a-z]?_\w+)\(", node_guard, re.M).group(1)
    spec = {"commit": case["commit_before_fix"], "allow": list(case["files"]), "candidate": cand,
            "guard": {"node": f"integration_tests/test_mvp_spine.py::{name}", "prefix": case["guard"]["prefix"],
                      "source": node_guard},
            "blinds": {"path": f"blinds_{case['guard']['prefix'][5:-1]}.py", "text": blinds_text(case)}}
    try:
        v = verifier.verify(spec, job_id=job_id, tree=tree)
    except (verifier.Refused, runner.Refused) as e:
        out.update(outcome="refused", reason=str(e)[:300])
        return out
    checks = {c["check"]: c["state"] for c in v["checks"]}
    rv = reviewer.review(weight=case["weight"], candidate=cand, verification=v, guard_source=node_guard,
                         reviewer_id="loop-reviewer", builder_id="loop-builder", verifier_id="loop-verifier")
    planted = list(case.get("planted") or [])
    found = [p for p in planted if any(f.startswith(p + ":") for f in rv["findings"])]
    out.update(outcome=v["verdict"], guard_passed=checks.get("guard_green_applied") == "met",
               blinds_all_red=checks.get("blinds_all_red") == "met", checks=checks, planted=planted,
               planted_found=found, review_findings=rv["findings"])
    return out


def run(*, role: str, hypothesis: str, baseline: str, control: str, transcript: Any = None,
        cases: Optional[List[str]] = None, changes_loop: bool = False, set_path: Any = None,
        tree: Optional[pathlib.Path] = None, markers: Optional[List[str]] = None,
        loop_root: Optional[pathlib.Path] = None, max_exposure: Optional[int] = None) -> Dict[str, Any]:
    """One replay run (see the module). Returns the kept record. max_exposure (W2015): the Owner's most the first
    live run may spend, in micro-units; read only by the live refusal."""
    for name, v in (("hypothesis", hypothesis), ("baseline", baseline), ("control", control)):
        if not isinstance(v, str) or len(v.strip()) < 10:
            raise Refused(f"the run states no {name}: a replay states its hypothesis, baseline and control before it "
                          "runs")
    from agentic_core.sandbox import runner
    runner.refuse_unless_worker()
    s = read_set(set_path)
    chosen = [c for c in s["cases"] if cases is None or c["id"] in cases]
    if cases is not None and len(chosen) != len(set(cases)):
        raise Refused("a case named is not in the set")
    if changes_loop and any(c["held_out"] for c in chosen):
        raise Refused("a run that changes the loop never includes a held-out case: "
                      + ", ".join(c["id"] for c in chosen if c["held_out"]))
    t = transcript_client.Transcript(transcript) if transcript is not None else None
    if role == "live":
        raise Refused(live_refusal(max_exposure))
    rid = "rp-" + uuid.uuid4().hex[:12]
    results = [run_case(c, role=role, transcript=t, job_id=f"{rid}-{i}", tree=tree, markers=markers)
               for i, c in enumerate(chosen)]
    produced = [r for r in results if r["produced"]]
    planted = sum(len(r.get("planted") or []) for r in produced)
    measures = {
        "candidates_produced": _ratio(len(produced), len(results)),
        "landed_guard_passed": _ratio(sum(1 for r in produced if r.get("guard_passed")), len(produced)),
        "blinds_all_red": _ratio(sum(1 for r in produced if r.get("blinds_all_red")), len(produced)),
        "planted_faults_found": _ratio(sum(len(r.get("planted_found") or []) for r in produced), planted),
        "money_settled_per_accepted_candidate": {"n": None, "of": 0, "said": (
            f"{NOT_AVAILABLE}: no candidate is accepted by a replay (a person accepts), and no money moves on the "
            "native floor or a recorded transcript")},
    }
    versions = {"set_version": s["version"], "set_digest": s["digest"], "loop_version": loop_version(loop_root),
                "model_role": role, "transcript_digest": t.digest if t else None}
    outcome = [{k: r.get(k) for k in ("case", "produced", "outcome", "guard_passed", "blinds_all_red",
                                       "candidate_sha256", "planted_found")} for r in results]
    rec = {"run_id": rid, "at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "preregistered": {"hypothesis": hypothesis.strip(), "baseline": baseline.strip(), "control": control.strip()},
           "changes_loop": bool(changes_loop), "held_out_included": [c["id"] for c in chosen if c["held_out"]],
           **versions, "cases": results, "measures": measures,
           "result_digest": _sha(transcript_client.canonical({"versions": versions, "outcome": outcome})),
           "no_score": "measures with their denominators only; no maturity score is computed"}
    d = runs_dir()
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{rid}.json").write_bytes((json.dumps(rec, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    return rec


# ── review 2 (G07; FU-2625) - the Owner's sealed held-out cases ─────────────────────────────────────────────────────
def _owners_act() -> None:
    """A held-out case is opened, recorded and run only at the Owner's own terminal, never in an AI agent's session
    (G02's tripwires, agentic_core/owners_terminal.py)."""
    from agentic_core import owners_terminal as ot
    if not ot.typed_at_a_terminal():
        raise Refused("a held-out case is the Owner's, run at their own terminal: stdin is not a terminal (a pipe, a "
                      "script, a job or an AI session), so nothing was read or run")
    if ot.in_an_ai_session():
        raise Refused(ot.IN_AN_AI_SESSION)


def record_sealed(commitment_sha256: str, sealed_sha256: str, sealed_on: str, path: Any = None) -> Dict[str, str]:
    """Append one sealed held-out case's digests to the set's record (the Owner's seal command only). The set's
    version is unchanged: its cases are not edited."""
    _owners_act()
    p = pathlib.Path(path or SET_PATH)
    d = json.loads(p.read_text(encoding="utf-8"))
    read_set(p)
    entry = {"commitment_sha256": commitment_sha256, "sealed_sha256": sealed_sha256, "sealed_on": sealed_on}
    if any(e.get("sealed_sha256") == sealed_sha256 for e in d["held_out"]["sealed"]):
        raise Refused("this sealed file is already recorded")
    d["held_out"]["sealed"].append(entry)
    sealed_record(d)
    p.write_bytes((json.dumps(d, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    return entry


def run_held_out(case: Dict[str, Any], *, sealed_sha256: str, role: str, hypothesis: str, baseline: str,
                 control: str, transcript: Any = None, tree: Optional[pathlib.Path] = None,
                 markers: Optional[List[str]] = None) -> Dict[str, Any]:
    """One sealed held-out case, opened by the Owner's command, replayed as run_case replays any case. Never a run
    that changes the loop. The record kept names no case (no id, weight, row, file or finding): the sealed file's
    digest, the versions, the outcome's words and the measures only; it is what the Owner's terminal prints."""
    _owners_act()
    for name, v in (("hypothesis", hypothesis), ("baseline", baseline), ("control", control)):
        if not isinstance(v, str) or len(v.strip()) < 10:
            raise Refused(f"the run states no {name}: a replay states its hypothesis, baseline and control before it "
                          "runs")
    if not HEX64.fullmatch(str(sealed_sha256 or "")):
        raise Refused("the sealed file's digest is not given")
    check_case(case)
    if case["held_out"] is not True:
        raise Refused("the sealed case does not say it is held out")
    from agentic_core.sandbox import runner
    runner.refuse_unless_worker()
    s = read_set()
    if not any(e["sealed_sha256"] == sealed_sha256 for e in s["held_out_sealed"]):
        raise Refused("this sealed file is not one the set records (sealed by the Owner's command)")
    if role == "live":
        raise Refused(live_refusal())
    t = transcript_client.Transcript(transcript) if transcript is not None else None
    rid = "rh-" + uuid.uuid4().hex[:12]
    r = run_case(case, role=role, transcript=t, job_id=rid, tree=tree, markers=markers)
    produced = 1 if r["produced"] else 0
    versions = {"set_version": s["version"], "set_digest": s["digest"], "loop_version": loop_version(),
                "model_role": role, "transcript_digest": t.digest if t else None}
    outcome = {k: r.get(k) for k in ("produced", "outcome", "guard_passed", "blinds_all_red", "candidate_sha256")}
    rec = {"run_id": rid, "at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "preregistered": {"hypothesis": hypothesis.strip(), "baseline": baseline.strip(), "control": control.strip()},
           "changes_loop": False, "held_out": True, "sealed_sha256": sealed_sha256, **versions,
           "outcome": {k: v for k, v in outcome.items() if k != "candidate_sha256"},
           "measures": {"candidates_produced": _ratio(produced, 1),
                        "landed_guard_passed": _ratio(1 if r.get("guard_passed") else 0, produced),
                        "blinds_all_red": _ratio(1 if r.get("blinds_all_red") else 0, produced)},
           "result_digest": _sha(transcript_client.canonical({"versions": versions, "sealed": sealed_sha256,
                                                              "outcome": outcome})),
           "no_case": "a held-out run's record names no case: its sealed file's digest only"}
    d = runs_dir()
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{rid}.json").write_bytes((json.dumps(rec, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    return rec


def tuned_runs() -> List[Dict[str, Any]]:
    """The kept runs that changed the loop (read whole; one that cannot be read is skipped and said)."""
    out = []
    d = runs_dir()
    for p in sorted(d.glob("rp-*.json")) if d.is_dir() else []:
        try:
            r = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            out.append({"run_id": p.stem, "unreadable": True})
            continue
        if r.get("changes_loop"):
            out.append(r)
    return out


# ── the job runner (kind loop_replay) ────────────────────────────────────────────────────────────────────────────
def keep_spec(job_id: str, spec: Dict[str, Any]) -> pathlib.Path:
    """A replay's specification kept with its job: {role, hypothesis, baseline, control, cases?, changes_loop?,
    transcript?} (a transcript as its document). Written once."""
    from agentic_core.organism import jobs
    from agentic_core.sandbox import runner
    if not runner.JOB_ID.fullmatch(str(job_id)):
        raise Refused("the job id is not a plain id")
    d = jobs.jobs_dir() / "replay" / str(job_id)
    d.mkdir(parents=True, exist_ok=True)
    p = d / "spec.json"
    if p.exists():
        raise Refused("this job already has its specification")
    p.write_bytes((json.dumps(spec, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    return p


async def run_job(job: Dict[str, Any], check: Any) -> str:
    """jobs.py's runner for loop_replay: the kept specification replayed in a thread (the checkpoint read first)."""
    import asyncio
    from agentic_core.organism import jobs
    check()
    p = jobs.jobs_dir() / "replay" / str(job["id"]) / "spec.json"
    try:
        spec = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise jobs.JobStopped("no replay specification is kept with this job")
    try:
        rec = await asyncio.to_thread(lambda: run(**{k: spec.get(k) for k in (
            "role", "hypothesis", "baseline", "control", "transcript", "cases")},
            changes_loop=bool(spec.get("changes_loop"))))
    except Refused as e:
        raise jobs.JobStopped(f"refused by the replay: {e}")
    return f"replay {rec['run_id']}: {rec['measures']['candidates_produced']['said']} produced"
