"""IVVA'S WORKER: THE OWNER'S COMMAND THAT RUNS THE AGENCY'S QUEUED JOBS, ON A DEVELOPMENT MACHINE (G119a, P18.12).

    python -m agentic_core.ivva.worker            # claim and run every IVVA job a person started, while auto_ivva is on
    python -m agentic_core.ivva.worker --once     # at most one

The server never runs an IVVA job: its heartbeat leaves the three kinds alone (agentic_core/organism/jobs.py on_beat), and
no module the server reaches imports this one, because a check runs repository scripts and the row writer
(scripts/followups.py), which the release image does not hold and a route never runs. Here, on the development machine,
the Owner's command claims from the ONE queue (jobs.claim: the switch auto_ivva read as the Owner saved it; with it
off nothing is claimed and the command says so), and runs each job through jobs.run, which reads the job again
(agency.job_refusal: a person started it; the identity is the platform's ivva, live) and runs it AS the ivva identity.
Importing this module registers the three runners on jobs.RUNNERS.

A CHECK reads the repository at the commit git reports (and whether tracked files differ), runs its script in its own
read-only check mode or reads its files, and files each finding (findings.file_finding: a row through the one row
writer and a QMS record, each with its class and commit). A REQUEST is prepared (its packet's digest; no session is
started). An INGEST reads a sealed record by its digest from data_path("ivva", "returns") and keeps its class only when
its record kind may carry it. Nothing is sent, published, approved, released, signed, decided or closed.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import pathlib
import re
import subprocess
import sys
from typing import Any, Dict, List, Optional, Tuple

from agentic_core.ivva import agency as A
from agentic_core.ivva import checks as C
from agentic_core.ivva import findings as F
from agentic_core.ivva import requests as R
from agentic_core.ivva.evidence import CLASSES, COMMIT, verified_word

SCRIPT_SECONDS = 240                       # one script's check, at most (the job's own seconds bound the run)
FINDINGS_READ = 40                         # at most this many lines of one check's output are read as findings


# ── the commit a run measures ──────────────────────────────────────────────────────────────────────────────────
def commit() -> Tuple[Optional[str], str]:
    """(the exact commit the repository is at, whether its tracked files are as committed), or (None, why)."""
    try:
        head = subprocess.run(["git", "-C", str(C.ROOT), "rev-parse", "HEAD"], capture_output=True, text=True,
                              timeout=20)
        if head.returncode != 0 or not COMMIT.fullmatch(head.stdout.strip()):
            return None, "the repository's commit could not be read here, so nothing was measured"
        dirty = subprocess.run(["git", "-C", str(C.ROOT), "status", "--porcelain", "--untracked-files=no"],
                               capture_output=True, text=True, timeout=60)
        return head.stdout.strip(), ("as committed" if dirty.returncode == 0 and not dirty.stdout.strip() else
                                     "tracked files changed since the commit: the measure is of the working tree on it")
    except (OSError, subprocess.TimeoutExpired):
        return None, "git is not on this machine, so the commit was not read and nothing was measured"


# ── what each check runs ───────────────────────────────────────────────────────────────────────────────────────
def run_script(root: pathlib.Path, rel: str, args) -> List[Dict[str, Any]]:
    """A repository script in its read-only check mode: exit 0, nothing found; exit 1, each line it printed (its summary
    line left out) is one finding; anything else is the check not run, said."""
    path = root / rel
    if not path.is_file():
        raise C.NotRun(f"{rel} is not on this machine, so the check did not run")
    try:
        done = subprocess.run([sys.executable, str(path), *args], cwd=str(root), capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=SCRIPT_SECONDS)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise C.NotRun(f"{rel} did not finish ({e.__class__.__name__}), so the check did not run")
    if done.returncode == 0:
        return []
    if done.returncode != 1:
        raise C.NotRun(f"{rel} exited {done.returncode}: {done.stderr.strip()[-200:]}")
    lines = [ln.strip() for ln in done.stdout.splitlines() if ln.strip()]
    lines = [ln for ln in lines if not re.match(r"^\d+ problem\(s\)$", ln)][:FINDINGS_READ]
    return [{"title": ln[:200], "detail": ln[:600]} for ln in lines] or [
        {"title": f"{rel} failed and printed no line", "detail": done.stderr.strip()[-600:]}]


def acceptance_owned(root: pathlib.Path) -> List[Dict[str, Any]]:
    """docs/IVVA_ACCEPTANCE.json's 25 tests: each owned (its guards existing in integration_tests/, or a round, the
    suite, or an after-launch move with its trigger), as the assurance graph's rule reads them."""
    p = root / "docs" / "IVVA_ACCEPTANCE.json"
    if not p.is_file():
        raise C.NotRun("docs/IVVA_ACCEPTANCE.json is not on this machine, so the check did not run")
    tests = (json.loads(p.read_text(encoding="utf-8")) or {}).get("tests") or []
    names = set()
    for f in sorted((root / "integration_tests").glob("*.py")):
        names |= set(re.findall(r"^\s*(?:async\s+)?def (test_\w+)\s*\(", f.read_text(encoding="utf-8",
                                                                                   errors="ignore"), re.M))
    out = []
    if len(tests) != 25:
        out.append({"title": f"IVVA_ACCEPTANCE holds {len(tests)} tests, not 25",
                    "detail": "the 25 IVVA acceptance tests are the agency's own; one went or one was added"})
    for t in tests:
        o = t.get("owner") or {}
        guards = [g for g in (o.get("guards") or []) if isinstance(g, str)]
        missing = [g for g in guards if not any(n.startswith(g) for n in names)]
        owned = bool(guards) or o.get("round") is not None or str(o.get("suite") or "").strip() != "" or \
            (o.get("after_launch") is not None and str(o.get("trigger") or "").strip() != "")
        if not owned or missing:
            out.append({"title": f"IVVA acceptance test {t.get('n')} is not owned"
                                 + (" by a guard that exists" if missing else ""),
                        "detail": f"test {t.get('n')} ({str(t.get('test'))[:120]}): "
                                  + (f"its guards {missing} name no test function" if missing else
                                     "it names no guard, round, suite or after-launch trigger")})
    return out


READS = {"acceptance_owned": acceptance_owned}


def run_check(spec: Dict[str, Any], root: pathlib.Path) -> List[Dict[str, Any]]:
    if callable(spec.get("run")):                       # a guard's made-up check
        return spec["run"](root)
    if spec.get("script"):
        rel, args = spec["script"]
        return run_script(root, rel, args)
    if spec.get("reads") in READS:
        return READS[spec["reads"]](root)
    raise C.NotRun("the check names nothing this worker runs")


# ── a request's packet, and a sealed record taken back ─────────────────────────────────────────────────────────
def packet_digest(root: pathlib.Path, packet: List[str]) -> Tuple[str, List[str]]:
    """The packet's digest (sha256 over each path and its bytes' sha256, in order) and the paths not found."""
    h, missing = hashlib.sha256(), []
    for rel in packet:
        p = root / rel
        if not p.is_file():
            missing.append(rel)
            continue
        h.update(rel.encode("utf-8") + b"\0" + hashlib.sha256(p.read_bytes()).hexdigest().encode("ascii") + b"\n")
    return h.hexdigest(), missing


def prepare(req: Dict[str, Any]) -> Dict[str, Any]:
    """ivva.request's work: the request checked again and its packet's digest; digests only kept."""
    v = R.validate(req)
    digest, missing = packet_digest(C.ROOT, v["packet"])
    if missing:
        raise R.RequestRefused(f"the packet names files not in the repository: {', '.join(m[:60] for m in missing[:3])}")
    return {"kind": v["kind"], "commit": v["commit"], "slices": v["slices"], "packet_digest": digest,
            "packet_files": len(v["packet"]), "state": "prepared",
            "session": "a separate verification session is started only by the Owner, never by IVVA and never in the "
                       "session that built the work (decision 7); nothing was started or sent"}


def returns_dir() -> pathlib.Path:
    from agentic_core.config import data_path
    return data_path("ivva", "returns")


def ingest(digest: Any) -> Dict[str, Any]:
    """ivva.ingest's work: the sealed record read by its digest, its bytes hashed again, its class kept only when its
    record kind may carry it. Raises RequestRefused."""
    if not isinstance(digest, str) or not R.DIGEST.fullmatch(digest):
        raise R.RequestRefused("a sealed record is named by its sha256 digest (64 hexadecimal characters)")
    p = returns_dir() / f"{digest}.json"
    if not p.is_file():
        raise R.RequestRefused("no sealed record with that digest has been returned")
    raw = p.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise R.RequestRefused("the record's bytes do not hash to its digest: it was changed after it was sealed, so "
                               "it counts for nothing")
    try:
        rec = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise R.RequestRefused("the sealed record is not JSON")
    cls, kind = rec.get("class"), rec.get("record_kind")
    if cls not in CLASSES or kind not in R.MAY_CARRY or cls not in R.MAY_CARRY[kind]:
        raise R.RequestRefused(f"a {kind!r} record may not carry {cls!r} (E4 only from a reproduction, E5 a "
                               f"calibration result, E6-E7 the Owner's outside document)")
    at = rec.get("commit")
    if not isinstance(at, str) or not COMMIT.fullmatch(at):
        raise R.RequestRefused("a sealed record names the exact commit it measured")
    return {"digest": digest, "record_kind": kind, "class": cls, "commit": at, "verified": verified_word(cls),
            "decides": "nothing: IVVA records the evidence; a person decides"}


# ── one run ────────────────────────────────────────────────────────────────────────────────────────────────────
def _check_run(run: Dict[str, Any], tick) -> Dict[str, Any]:
    spec = C.CHECKS.get(run.get("check"))
    if spec is None:
        return {"state": "refused", "said": "not a registered IVVA check; nothing ran"}
    at, how = commit()
    if at is None:
        return {"state": "not measured", "commit": None, "said": how}
    try:
        found = run_check(spec, C.ROOT)
    except C.NotRun as e:
        return {"state": "not run", "commit": at, "said": str(e)}
    tick()
    filed, refused = [], []
    for f in found[:F.FILE_CAP]:
        try:
            filed.append(F.file_finding(run["id"], run["check"], f, at, spec["class"]))
        except F.FindingRefused as e:
            refused.append(str(e)[:300])
        tick()
    beyond = len(found) - F.FILE_CAP
    return {"state": "ran", "commit": at, "worktree": how, "class": spec["class"], "seat": spec["seat"],
            "findings": filed, "found": len(found), "not_filed": refused,
            "said": (f"{len(found)} found, {len(filed)} filed"
                     + (f", {beyond} beyond this run's cap of {F.FILE_CAP}" if beyond > 0 else "")
                     + f"; {verified_word(spec['class'])}")}


def _run_now(run: Dict[str, Any], tick) -> Dict[str, Any]:
    if run["kind"] == "check":
        return _check_run(run, tick)
    try:
        if run["kind"] == "request":
            return {"state": "prepared", "request": {**(run.get("request") or {}), **prepare(run["request"])},
                    "said": "prepared; the Owner starts a separate session, never IVVA"}
        got = ingest(run.get("digest"))
        return {"state": "ingested", "ingested": got, "said": f"recorded at {got['class']}; {got['verified']}"}
    except R.RequestRefused as e:
        return {"state": "refused", "said": str(e)[:300]}


async def run_job(job: Dict[str, Any], check) -> str:
    """The runner of the three kinds (jobs.run calls it, running as the ivva identity): reads the run and does its one
    piece of work; it writes only its own run record, rows through the one writer and QMS records."""
    from agentic_core.auth import entity_service as es
    a = es.acting()
    if not a or a.get("kind") != es.IVVA_KIND:
        raise RuntimeError("an IVVA job runs only as the platform's ivva identity")
    run = A.run_of((job.get("payload") or {}).get("run"))
    if run is None:
        raise RuntimeError("its run record is gone")
    out = await asyncio.to_thread(_run_now, run, check)
    A._update(run["id"], finished_at=A._now(), **out)
    return f"{run['id']}: {out.get('state')}"


def _register() -> None:
    from agentic_core.organism import jobs
    for k in A.IVVA_KINDS:
        jobs.RUNNERS[k] = run_job


_register()


def main(argv: Optional[List[str]] = None) -> int:
    from agentic_core.organism import jobs
    args = list(sys.argv[1:] if argv is None else argv)
    if args not in ([], ["--once"]):
        print("usage: python -m agentic_core.ivva.worker [--once]", file=sys.stderr)
        return 2
    if not A.switch_on():
        print(A.OFF_SAID + ". Nothing was claimed.")
        return 0
    ran = 0
    while True:
        j = jobs.claim(A.IVVA_KINDS)
        if j is None:
            break
        out = asyncio.run(jobs.run(j))
        print(json.dumps({"job": j["id"], "kind": j["kind"], "ok": bool((out or {}).get("ok"))}))
        ran += 1
        if args == ["--once"]:
            break
    print(f"{ran} IVVA job(s) run")
    return 0


if __name__ == "__main__":
    sys.exit(main())
