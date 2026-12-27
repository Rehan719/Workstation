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
import contextlib
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from typing import Any, Dict, List, Optional, Tuple

from agentic_core.ivva import agency as A
from agentic_core.ivva import checks as C
from agentic_core.ivva import findings as F
from agentic_core.ivva import requests as R
from agentic_core.ivva import triggers as T
from agentic_core.ivva.evidence import CLASSES, COMMIT, MODEL_NONE, SUBJECT, model_line_for_record, verified_word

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
        #  batch P landing: a script that refuses says why on its own output, not always on the error stream
        raise C.NotRun(f"{rel} exited {done.returncode}: {(done.stderr.strip() or done.stdout.strip())[-200:]}")
    lines = [ln.strip() for ln in done.stdout.splitlines() if ln.strip()]
    #  G153 - the supply-chain script's own summary line ("supply_chain.x: FAIL {...}") is no finding either
    lines = [ln for ln in lines if not re.match(r"^(\d+ problem\(s\)|supply_chain\.\w+: (ok|FAIL) \{.*\})$",
                                                ln)][:FINDINGS_READ]
    return [{"title": ln[:200], "detail": ln[:600]} for ln in lines] or [
        {"title": f"{rel} failed and printed no line", "detail": done.stderr.strip()[-600:]}]


def _held(load):
    """A script read as a module through the one loader (agentic_core/api/registers.py _script), here on the development
    machine (G119a review 2: the registers' own rules are reused, never retyped)."""
    from agentic_core.api import registers as _reg
    try:
        return load(_reg)
    except _reg.NotHeld as e:
        raise C.NotRun(f"{e}, so the check did not run")


def acceptance_owned(root: pathlib.Path) -> List[Dict[str, Any]]:
    """docs/IVVA_ACCEPTANCE.json's 25 tests, each owned, by the assurance graph's own rule
    (scripts/assurance_graph.py acceptance_problems, the census's one reading): each problem it names is a finding."""
    p = root / "docs" / "IVVA_ACCEPTANCE.json"
    if not p.is_file():
        raise C.NotRun("docs/IVVA_ACCEPTANCE.json is not on this machine, so the check did not run")
    g = _held(lambda r: r._script("assurance_graph"))
    try:
        register = json.loads((root / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))
        doc = json.loads(p.read_text(encoding="utf-8")) or {}
    except (OSError, ValueError) as e:
        raise C.NotRun(f"the acceptance census or the register could not be read ({e.__class__.__name__})")
    return [{"title": f"IVVA acceptance: {pr}"[:200], "detail": pr[:600]}
            for pr in g.acceptance_problems(doc, g.guard_names(root), register)]


def slice_inspection(root: pathlib.Path, slice_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """G119b (FU-3204) - one slice of docs/AUDIT_SLICES.json: each module and page folder it names is there."""
    try:
        slices = json.loads((root / "docs" / "AUDIT_SLICES.json").read_text(encoding="utf-8"))
        table = json.loads((root / "docs" / "AUDIT_STALENESS.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise C.NotRun("docs/AUDIT_SLICES.json or docs/AUDIT_STALENESS.json is not here whole, so the check did not run")
    s = next((x for x in slices.get("slices") or [] if x.get("id") == slice_id), None)
    if s is None:
        return [{"title": f"slice {slice_id} is not in docs/AUDIT_SLICES.json", "detail": "a check names a slice "
                 "the slices file does not hold"}]
    out = []
    for mod in s.get("modules") or []:
        base = mod.replace(".", "/")
        if not ((root / (base + ".py")).is_file() or (root / base / "__init__.py").is_file()):
            out.append({"title": f"slice {slice_id}: module {mod} is not there", "detail": f"{base}.py is missing"})
    proot = str(table.get("pages_root") or "")
    for pg in s.get("pages") or []:
        if pg == "inline":
            continue
        folder = proot + (pg[2:] if pg.startswith("./") else pg)
        if not (root / folder).is_dir():
            out.append({"title": f"slice {slice_id}: page folder {pg} is not there", "detail": f"{folder} is missing"})
    return out


ENTITIES_READ = 50                         # at most this many entities' units are kept on one run's record


def entity_units(root: pathlib.Path) -> Dict[str, Any]:
    """G127 (G129 merged; FU-3228..FU-3230): each entity in this month's tally, its cost in units and its fair use. A
    finding is a unit price that would give a pound without its dated source or its person, a fair-use answer that bills
    or blocks, or one past the allowance that does not fall back to the native floor."""
    from agentic_core.economy import units as UN
    from agentic_core.economy import usage as U
    month = U.month_of()
    try:
        doc = U._read()
    except U.TallyUnread as e:
        raise C.NotRun(f"the model-work tally could not be read whole ({str(e)[:120]}), so no entity was measured")
    ids = sorted({v for o in doc["owners"].values() for v, ms in o.items() if month in ms})
    pr = UN.read_prices(root / "docs" / "UNIT_PRICES.json")
    found = [{"title": f"a unit price in docs/UNIT_PRICES.json (row {r['row']}) gives no pound: {r['why'][0][:120]}",
              "detail": "; ".join(r["why"])[:600]} for r in pr["refused"]]
    kept = []
    for vid in ids[:ENTITIES_READ]:
        cost, fair = UN.cost_of(vid, month), UN.fair_use(vid, month)
        if fair.get("billed") != UN.BILLED or fair.get("blocked") is not False:
            found.append({"title": f"fair use bills or blocks an entity's own work ({vid[:40]})",
                          "detail": f"billed {fair.get('billed')!r}, blocked {fair.get('blocked')!r}"})
        if fair.get("over") and fair.get("falls_back_to") != UN.FLOOR:
            found.append({"title": f"an entity past its allowance does not fall back to the native floor ({vid[:40]})",
                          "detail": str(fair.get("says"))[:600]})
        kept.append({"vsb_id": vid, "model_work": cost["model_work"], "jobs": cost["jobs"],
                     "storage_bytes": cost["storage_bytes"], "pounds": cost["money"]["pounds_total"],
                     "fair_use": {k: fair.get(k) for k in ("used", "over", "falls_back_to", "billed", "blocked")}})
    return {"findings": found, "measured": {"month": month, "entities": len(ids), "kept": kept,
                                            "beyond": max(0, len(ids) - ENTITIES_READ), "in": "units",
                                            "money": pr["said"] or "pounds beside units with a dated source price"}}


def _capacity(root: pathlib.Path) -> Dict[str, Any]:
    from agentic_core.ivva import capacity
    return capacity.capacity_check(root, commit()[0])


READS = {"acceptance_owned": acceptance_owned, "slice_inspection": slice_inspection, "capacity": _capacity,
         "entity_units": entity_units}


def run_check(spec: Dict[str, Any], root: pathlib.Path, run: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    return run_check_measured(spec, root, run)[0]


def run_check_measured(spec: Dict[str, Any], root: pathlib.Path,
                       run: Optional[Dict[str, Any]] = None) -> Tuple[List[Dict[str, Any]], Any]:
    """The check's findings, and what it measured: a reader may return {findings, measured} (G127), whose figures are
    kept on the run's record; any other returns its findings alone."""
    got = _run_check(spec, root, run)
    if isinstance(got, dict):
        return list(got.get("findings") or []), got.get("measured")
    return got, None


def _run_check(spec: Dict[str, Any], root: pathlib.Path, run: Optional[Dict[str, Any]] = None):
    one = (run or {}).get("slice") if spec.get("slice") else None
    if callable(spec.get("run")):                       # a guard's made-up check
        return spec["run"](root, one) if spec.get("slice") else spec["run"](root)
    if spec.get("script"):
        rel, args = spec["script"]
        return run_script(root, rel, args)
    if spec.get("reads") in READS:
        return READS[spec["reads"]](root, one) if spec.get("slice") else READS[spec["reads"]](root)
    raise C.NotRun("the check names nothing this worker runs")


# ── G119b (FU-3205): a re-verification, against the commit that fixed the finding ──────────────────────────────
@contextlib.contextmanager
def pinned(commit_id: str):
    """A read-only copy of the repository at exactly this commit (a detached worktree in a temporary folder, removed
    afterwards); C.NotRun when it cannot be made."""
    if not isinstance(commit_id, str) or not COMMIT.fullmatch(commit_id):
        raise C.NotRun("a re-verification names the exact commit that fixed the finding")
    where = pathlib.Path(tempfile.mkdtemp(prefix="ivva-pinned-"))
    try:
        made = subprocess.run(["git", "-C", str(C.ROOT), "worktree", "add", "--detach", str(where / "at"), commit_id],
                              capture_output=True, text=True, timeout=600)
    except (OSError, subprocess.TimeoutExpired) as e:
        shutil.rmtree(where, ignore_errors=True)
        raise C.NotRun(f"the fixing commit could not be read here ({e.__class__.__name__}), so nothing was measured")
    if made.returncode != 0:
        shutil.rmtree(where, ignore_errors=True)
        raise C.NotRun("the fixing commit is not in this repository, so nothing was measured")
    try:
        yield where / "at"
    finally:
        subprocess.run(["git", "-C", str(C.ROOT), "worktree", "remove", "--force", str(where / "at")],
                       capture_output=True, text=True, timeout=300)
        shutil.rmtree(where, ignore_errors=True)


def _title(f: Dict[str, Any]) -> str:
    return " ".join(str((f or {}).get("title") or "").split())[:200]


def _reverify(run: Dict[str, Any], spec: Dict[str, Any], tick) -> Dict[str, Any]:
    """The finding's own check run again on the commit that fixed it. Passing: recorded, the row left as the owning
    role has it. Still found: recorded, and a NEW open row (the one writer's add) and QMS record citing the row. IVVA
    closes, reopens and changes no row's status (the owning role closes it, citing this run)."""
    rv = run["reverify"]
    try:
        with pinned(rv["fixed_at"]) as root:
            found = run_check(spec, root, run)
    except C.NotRun as e:
        return {"state": "not run", "commit": rv["fixed_at"], "said": str(e)}
    tick()
    still = rv["key"] in {F.key_of(run["check"], _title(f)) for f in found}
    result = {"row": rv["row"], "fixed_at": rv["fixed_at"], "check": run["check"],
              "result": "still found at the fixing commit" if still else "not found again at the fixing commit",
              "closes": "nothing: the owning role closes the row, citing this re-verification (run "
                        f"{run['id']}); IVVA changes no row's status", "model": MODEL_NONE}
    if still:
        try:
            got = F.file_finding(run["id"], run["check"], {
                "title": f"re-verification of {rv['row']} failed at {rv['fixed_at'][:12]}: the finding is still found",
                "detail": f"ivva-reverifies:{rv['key']} "
                          + (f"ivva-reverifies-slice:{run['slice']} " if run.get("slice") else "")
                          + f"the finding of {rv['row']} (ivva-key {rv['key']}) is still found by {run['check']} at "
                            f"the commit that fixed it, {rv['fixed_at']}"}, rv["fixed_at"], spec["class"])
            result.update(new_row=got["row"], qms=got["qms"])
            A._update(run["id"], reverified=result)         # G153 review - as above
        except F.FindingRefused as e:
            result["not_filed"] = str(e)[:300]
    return {"state": "ran", "commit": rv["fixed_at"], "class": spec["class"], "seat": spec["seat"],
            "reverified": result, "found": len(found), "said": result["result"] + "; " + verified_word(spec["class"])}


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
    built, read = builder_sessions(v["commit"], v["packet"])    # G119b - the sessions that built the work, as digests
    if v.get("verifier_session_digest") and (not read or v["verifier_session_digest"] in built):
        raise R.RequestRefused(R.BUILDER if read else R.BUILDERS_UNREAD)
    return {"kind": v["kind"], "commit": v["commit"], "slices": v["slices"], "packet_digest": digest,
            "packet_files": len(v["packet"]), "state": "prepared", "model": MODEL_NONE, "built_in": sorted(built), "built_in_read": read,
            **({"checks": v["checks"]} if v.get("checks") else {}),
            **({"verifier_session_digest": v["verifier_session_digest"]} if v.get("verifier_session_digest") else {}),
            "started_by": "the Owner starts the session; IVVA never does",
            "session": "a separate verification session is started only by the Owner, never by IVVA and never in the "
                       "session that built the work (decision 7); nothing was started or sent"}


def builder_sessions(at: str, packet: List[str]) -> Tuple[set, bool]:
    """G119b - the digests of the sessions that built the work: each session id in the trailers of the commit named
    and of the last commit to touch each packet file at or before it (git log; nothing kept but digests); and whether
    they could be read (a commit not in this repository: not read, and no session may then be recorded for it)."""
    msgs = []
    for extra in ([],) + tuple(["--", rel] for rel in packet[:R.PACKET_CAP]):
        try:
            got = subprocess.run(["git", "-C", str(C.ROOT), "log", "-1", "--format=%B", at, *extra],
                                 capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            return set(), False
        if got.returncode != 0:
            return set(), False
        msgs.append(got.stdout)
    out = set()
    for m in msgs:
        for line in m.splitlines():
            if re.match(r"^\s*[A-Za-z-]*Session:\s*\S", line):
                out |= {R.session_digest(x) for x in R.SESSION.findall(line)}     # each one a line names
    return out, True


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
    try:
        ei = _held(lambda r: r._script("evidence_index"))     # CLASS_FROM, the index's one table (G119a review 2)
    except C.NotRun:
        raise R.RequestRefused("scripts/evidence_index.py is not on this machine, so no class is kept")
    may = (ei.CLASS_FROM.get(kind) or {}).get("classes") or () if isinstance(kind, str) else ()
    if cls not in CLASSES or cls not in may:
        raise R.RequestRefused(f"a {kind!r} record may not carry {cls!r} (E4 only from a reproduction, E5 a "
                               f"calibration result, E6-E7 the Owner's outside document)")
    if kind == "external_document" and (cls == "E7") != any(
            k in str(rec.get("doc_kind") or "").lower() for k in ei.CERTIFYING_KINDS):
        raise R.RequestRefused("E7 only for a certifying kind of outside document; any other outside document is E6")
    #  G120 (P18.13 clauses 1 and 3) - a counted run (E3), a reproduction (E4) and a calibration (E5) are taken back only as
    #  the evidence index would take them: the sealed return points at the audit's own record in the tree, and the index's
    #  rules decide (environment B or C, the calibration and holdout, the Owner's burn mark). The class word alone is none
    if kind in ("fidelity_run_record", "reproduction", "calibration_result") and cls in ("E3", "E4", "E5"):
        ptr = rec.get("pointer")
        why = ei.pointer_problem(ptr) or ei.class_problem(kind, cls, ptr, C.ROOT)
        if not why and ei.digest_of(ptr, C.ROOT) is None:
            why = "the record it points at is not in the tree"
        if why:
            raise R.RequestRefused(f"a sealed {kind} is {cls} only as the evidence index would take it: {why[:400]}")
    at = rec.get("commit")
    if not isinstance(at, str) or not COMMIT.fullmatch(at):
        raise R.RequestRefused("a sealed record names the exact commit it measured")
    about = rec.get("commission")                       # G145 (FU-3175 (b)) - the commission whose outcome it measured
    if about is not None and not (isinstance(about, str) and SUBJECT["commission"].fullmatch(about)):
        raise R.RequestRefused("a sealed record names a commission by its id (cm- and 12 hexadecimal characters)")
    return {"digest": digest, "record_kind": kind, "class": cls, "commit": at, "verified": verified_word(cls),
            **({"commission": about} if about else {}),
            "model": model_line_for_record(kind),          # G136b review: the audit's agents made it, else none
            "decides": "nothing: IVVA records the evidence; a person decides"}


# ── one run ────────────────────────────────────────────────────────────────────────────────────────────────────
def _check_run(run: Dict[str, Any], tick) -> Dict[str, Any]:
    spec = C.CHECKS.get(run.get("check"))
    if spec is None:
        return {"state": "refused", "said": "not a registered IVVA check; nothing ran"}
    if run.get("reverify"):
        return _reverify(run, spec, tick)
    at, how = commit()
    if at is None:
        return {"state": "not measured", "commit": None, "said": how}
    try:
        found, measured = run_check_measured(spec, C.ROOT, run)
    except C.NotRun as e:
        return {"state": "not run", "commit": at, "said": str(e)}
    tick()
    filed, refused = [], []
    for f in found[:F.FILE_CAP]:
        try:
            filed.append(F.file_finding(run["id"], run["check"], f, at, spec["class"]))
            A._update(run["id"], findings=list(filed))      # G153 review - named on the run at once, never only at its end
        except F.FindingRefused as e:
            refused.append(str(e)[:300])
        tick()
    beyond = len(found) - F.FILE_CAP
    return {"state": "ran", "commit": at, "worktree": how, "class": spec["class"], "seat": spec["seat"],
            **({"measured": measured} if measured is not None else {}),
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


NOT_FINISHED = "not finished"


async def _in_time(job: Dict[str, Any], run: Dict[str, Any], check, work) -> Dict[str, Any]:
    """G153 review (FU-3435) - WORK(tick) in a thread, and its run told when the job ends first. A job at its limit failed
    ("seconds") while its run read "queued" for ever: no person could see why, and an entity's own change never filed that
    check again. Now the run is "not finished" with the reason; the thread stops at its next tick, before it writes more."""
    ended = threading.Event()

    def tick() -> None:
        if ended.is_set():
            from agentic_core.organism import jobs
            raise jobs.JobStopped("its job has ended")
        check()
    try:
        return await asyncio.to_thread(work, tick)
    except BaseException as e:
        ended.set()
        why = (f"stopped at its time limit of {(job.get('limits') or {}).get('seconds')} seconds, or with the worker "
               "itself: a slow or busy machine reads the same as a check that hangs" if isinstance(e, asyncio.CancelledError)
               else f"{e.__class__.__name__}: {str(e)[:160]}")
        A._update(run["id"], finished_at=A._now(), state=NOT_FINISHED,
                  said=f"not finished, so nothing is measured: {why}. Any row it had filed is named on this run; start it again")
        raise


async def run_job(job: Dict[str, Any], check) -> str:
    """The runner of the three kinds (jobs.run calls it, running as the ivva identity): reads the run and does its one
    piece of work; it writes only its own run record, rows through the one writer and QMS records."""
    from agentic_core.auth import entity_service as es
    a = es.acting()
    if job.get("kind") == "ivva.entity_check":            # G130 - an entity's own check, as that entity's ivva identity
        from agentic_core.ivva import entity_ivva as E
        run = A.run_of((job.get("payload") or {}).get("run"))
        if run is None or run.get("kind") != E.RUN_KIND:
            raise RuntimeError("its run record is gone")
        out = await _in_time(job, run, check, lambda tick: E.run(run, tick))
        A._update(run["id"], finished_at=A._now(), **out)
        return f"{run['id']}: {out.get('state')}"
    if not a or a.get("kind") != es.IVVA_KIND or a.get("scope") != es.PLATFORM:
        raise RuntimeError("an IVVA job runs only as the platform's ivva identity")
    if job.get("kind") == T.CADENCE_KIND:                 # G119b - the cadence only files checks
        out = T.cadence()
        #  G153 review - what the cadence leaves to another trigger is named, never dropped with nothing said
        other = [k for k, v in C.CHECKS.items() if v.get("on_lock_change")]
        return (f"cadence: {len(out['filed'])} check(s) filed; left to a lock's change: {', '.join(other)}; "
                f"{out['said']}")[:300]
    run = A.run_of((job.get("payload") or {}).get("run"))
    if run is None:
        raise RuntimeError("its run record is gone")
    out = await _in_time(job, run, check, lambda tick: _run_now(run, tick))
    A._update(run["id"], finished_at=A._now(), **out)
    return f"{run['id']}: {out.get('state')}"


def _register() -> None:
    from agentic_core.organism import jobs
    for k in A.ALL_KINDS:
        jobs.RUNNERS[k] = run_job


_register()


# ── G119b (FU-3204, FU-3205): the landing's triggers - on a change, and on a fix ─────────────────────────────────
def _stale_module():
    if str(C.ROOT) not in sys.path:
        sys.path.insert(0, str(C.ROOT))
    from scripts import assurance_stale
    return assurance_stale


def _git(*args: str, timeout: int = 120) -> str:
    try:
        got = subprocess.run(["git", "-C", str(C.ROOT), *args], capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ValueError(f"git could not be read here ({e.__class__.__name__})")
    if got.returncode != 0:
        raise ValueError(f"git {args[0]} refused: {got.stderr.strip()[-160:]}")
    return got.stdout


def changed_files(since: str, head: str) -> List[str]:
    return [x for x in _git("diff", "--name-only", f"{since}..{head}").splitlines() if x.strip()]


def _register_at(rev: str) -> Dict[str, Dict[str, Any]]:
    try:
        items = json.loads(_git("show", f"{rev}:docs/FOLLOWUPS.json")).get("items") or []
    except (ValueError, AttributeError):
        return {}
    return {r["id"]: r for r in items if isinstance(r, dict) and r.get("id")}


def closed_findings(since: str, head: str) -> List[Dict[str, Any]]:
    """Each row IVVA found (ivva-key in its why) that was open at `since` and closed as fixed (status done, never
    dropped) by `head`, with the first commit of the range at which it reads closed: the commit that fixed it."""
    before = _register_at(since)
    found = {}
    for rid, r in before.items():
        got = T.finding_of(r) if r.get("status") == "open" else None
        if got:
            found[rid] = {"row": rid, **got}
    if not found:
        return []
    out = []
    for c in _git("rev-list", "--reverse", f"{since}..{head}", "--", "docs/FOLLOWUPS.json").split()[:60]:
        reg = _register_at(c)
        for rid in [r for r in found if r not in {o["row"] for o in out}]:
            if (reg.get(rid) or {}).get("status") == "done":
                out.append({**found[rid], "fixed_at": c})
    return out


def recalibration_due(files: List[str]) -> List[Dict[str, Any]]:
    """G120 (P18.13 clause 4) - the passing calibrations a landed change made not current: read only when the change
    touches an input of a fingerprint, and empty while none is recorded."""
    try:
        results = json.loads((C.ROOT / "docs" / "AUDIT_CALIBRATION_RESULTS.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        results = []
    if not results:
        return []
    ac = _held(lambda r: r._script("audit_calibration"))
    if not set(files) & ac.input_files(C.ROOT):
        return []
    return ac.not_current(results, C.ROOT)


def on_landing(since: str, head: str = "HEAD", changed=None, closed=None) -> Dict[str, Any]:
    """The Owner's landing command's two triggers. With auto_ivva off, NOTHING is read or filed, and it says so."""
    ok, why = T.armed("on_change")
    if not ok:
        return {"filed": [], "said": why}
    files = list(changed(since, head) if changed else changed_files(since, head))
    st = _stale_module()
    hit, every = set(), False
    for f in files:
        got = st.slices_for(f)
        if got == st.EVERY:
            every = True
        elif got:
            hit |= set(got)
    #  a CHECKED slice: one IVVA's slice check has run on
    checked = {r.get("slice") for r in A.runs() if r.get("check") == "slice_inspection" and r.get("slice")
               and r.get("state") == "ran"}
    targets = sorted(checked if every else hit & checked)
    cause = {"since": since[:40], "head": head[:40], "files": len(files)}
    filed = [T.file("on_change", "slice_inspection", {"slice": s}, cause) for s in targets[:T.FILE_CAP]]
    #  G153 (P18.17; FU-3442) - a lock changed: the four supply-chain checks are filed, whatever slices were checked
    locks = sorted(set(files) & set(C.LOCKS))
    filed += [T.file("on_change", k, {}, {**cause, "locks": locks}) for k, v in C.CHECKS.items()
              if locks and v.get("on_lock_change")]
    #  G120: a changed prompt (or another input of the fingerprint) asks for a re-calibration; a trigger files the
    #  CHECK that says so, and never runs a calibration
    due = recalibration_due(files)
    if due:
        filed.append(T.file("on_change", "calibration_currency", {}, {**cause, "not_current": len(due)}))
    rows = list(closed(since, head) if closed else closed_findings(since, head))
    filed += [T.file("on_fix", r["check"], {"reverify": {"row": r["row"], "key": r["key"], "fixed_at": r["fixed_at"]},
                                            **({"slice": r["slice"]} if r.get("slice") else {})},
                     {"row": r["row"]}) for r in rows[:T.FILE_CAP]]
    return {"filed": [f["filed"] for f in filed if f.get("filed")], "touched": sorted(hit) + (["every"] if every else []),
            "checked": sorted(checked), "fixed_rows": [r["row"] for r in rows],
            "said": "; ".join(sorted({f["said"] for f in filed})) or "no slice IVVA has checked was touched and no row "
                                                                      "it found was closed: nothing was filed"}


USAGE = ("usage: python -m agentic_core.ivva.worker [--once] | triggers --since OLD [--head REV] | "
         "session-started RUN SESSION | audit-intake [--write]")


def main(argv: Optional[List[str]] = None) -> int:
    from agentic_core.organism import jobs
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] == ["triggers"] and len(args) in (3, 5) and args[1] == "--since" and \
            (len(args) == 3 or args[3] == "--head"):
        try:
            print(json.dumps(on_landing(args[2], args[4] if len(args) == 5 else "HEAD"), indent=1))
        except ValueError as e:
            print(f"nothing was filed: {e}", file=sys.stderr)
            return 1
        return 0
    if args[:1] == ["session-started"] and len(args) == 3:
        try:
            print(json.dumps(R.record_session_start(args[1], args[2]), indent=1))
        except R.RequestRefused as e:
            print(str(e), file=sys.stderr)
            return 1
        return 0
    if args[:1] == ["audit-intake"] and args[1:] in ([], ["--write"]):
        from agentic_core.ivva import audit_intake
        print(json.dumps(audit_intake.intake(write=args[1:] == ["--write"]), indent=1))
        return 0
    if args not in ([], ["--once"]):
        print(USAGE, file=sys.stderr)
        return 2
    if not A.switch_on():
        print(A.OFF_SAID + ". Nothing was claimed.")
        return 0
    ran = 0
    while True:
        j = jobs.claim(A.ALL_KINDS)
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
