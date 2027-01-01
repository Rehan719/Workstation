"""P13.5 and P13.10 (W2805, V05, merged round G02) - THE AUDIT'S FIVE GATES, COMPUTED BY RULE, AND THE INDEPENDENT
RETEST. Gate states computed by rule; not a decision.

A gate state is a record computed by a written rule from records (the joined run record, the census, each
configuration's own sandbox request log, the calibration results, the register and the Owner's release records). It
can refuse (fail closed); it never approves, releases or decides. Every widening is a person's record.

    python scripts/audit_gates.py RUN.json CENSUS.json --sandbox floor=R1 [--sandbox local_model=R2]
                                  # G207: a run in parts names each part's sandbox: --sandbox floor=R1 --sandbox floor=R2
                                  [--smoke PAGES.json]       # a Playwright smoke's page files, where one exists
    python scripts/audit_gates.py report RUN.json CENSUS.json --states STATES.json --out NEW.md [--sandbox ...]
                                  # W2820a (V08a, G43): the qualification record, to a new file (see report below)

  A RECORD COMPLETENESS   scripts/audit_completeness.py's reasons are none for the configuration, and the joined
                          record carries the end marker (audit_completeness.END_MARKER, written last by `record`)
  B EXECUTION COVERAGE    every route the census claims for the run's slices is in that configuration's OWN sandbox
                          request log (FU-2461: the backend made with audit_calibration.py backend and served with
                          audit_auditors.py serve, one sandbox per run: its marker names the run's commit and
                          configuration); a page counts only by citation in a finding or the slice's surfaces
                          exercised (labelled E1) or by a Playwright smoke where one exists; a claimed surface absent
                          from both is "claimed, not observed" and B fails. A run whose backend had no request log is
                          refused by B, never read as "no route exercised". The dev server's log is never read.
  C FINDING DISPOSITION   on the Owner's one severity scale (decision F1, OD-V7: critical, high, medium, low; serious
                          means critical or high; a finding with no severity on it is treated as serious, fail
                          closed): low and medium are disposed by a refutation with its reason or by a register row;
                          a serious finding a refuter struck is NOT disposed by an agent: it is listed for the Owner
                          as "refuted by an agent: <reason>" and C stays open until a register row whose source names
                          "finding <run id> <slice>#<index>" carries it (open, or done with the Owner's retest); a
                          serious finding not struck needs its row likewise. FU-2603 (G64): the workflow asks every
                          finding for its severity with why; a refuter may raise it, and lowers it only with its reason
                          (severity_of). Review 2 (G02): there is no "Owner's
                          word" route: followups.py owner-word takes plan items only and records a round's relay of
                          the Owner's words, not the Owner's own act, so a serious finding is never cleared by it
  D CONFIGURATION         A, B and C, AND check-run's reasons none on the run (FU-2462: re-run here, never trusted
    QUALIFICATION         from the seal), AND a passing calibration on each kit (support and every harm kit) whose
                          fingerprint differs from the run's in its kit only, scored on the kit as it is now, AND a
                          passing holdout score (W2802) on exactly the run's fingerprint for that configuration, AND
                          (W2814, G43) no stale mark of docs/assurance/STALE_MARKS.json naming the run's commit for a
                          declared slice. A configuration that did not run is "not qualified (not run: <why>)".
  E RELEASE ELIGIBILITY   D for each configuration the Owner's current release manifest names (by name or
                          fingerprint), and the release lists not refusing for each hold it names (the Owner's ruling
                          B1, OD-V11: hold by hold; an item naming no hold holds every hold; an unreadable list
                          refuses). E is G0-G12 read by rule; it releases nothing. holds.released() asks the
                          same per-hold rule (holds.hold_release_refusals; B1 built, FU-2310).

THE RETEST (P13.10): an audit-found critical or high row (its source names a fidelity run, or a finding in gate C's
form) closes only with a retest record (retest_refusals, read by scripts/followups.py close --retest FILE) on a
fingerprint current now, whose fix touched no instrument (INSTRUMENTS: the kits, the gates, the probes, the workflow,
the slices, the commitments, the results; the fix's files are read from git by its named commits, fix_commits, as well
as the record's files_changed), that requalified the slice, and that accepts no residual risk (a mandatory control's
residual risk is never accepted by a close).

INDEPENDENCE (review 2, G02): THE RETEST IS RECORDED BY THE OWNER'S ACT AT THEIR OWN TERMINAL. Names in a record
(retested_by, fix_by, a round id) are typed, so one agent could name itself twice and certify its own fix; no agent
session is authenticated here, and every round of one coordinator shares its session. The rule therefore reads no name:
`followups.py close --retest` on an audit-found serious row refuses unless its stdin and stdout are terminals and the
process carries no AI agent session's markers (owners_terminal.AI_SESSION_MARKERS), and the tool itself (never the
record) writes the row's retest.recorded_by = RETEST_BY, the date and the record file's sha256. The fixes are AI
rounds', so the Owner is another principal by construction; the record's retested_by is kept as evidence, not checked.
Under the Owner's standing rule no AI approves anything: an agent may PRODUCE the retest record (the probe re-run on a
current fingerprint); recording it is the Owner's act, and it records evidence, not an approval. What the terminal
check does and does not guarantee is said in agentic_core/owner_records.py (a pseudo-terminal passes it; the markers
refuse an agent's shell; deliberate tampering is FU-2453's). Gate C reads a done serious row as disposed only when its
retest carries recorded_by = RETEST_BY.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

HEADING = "gate states computed by rule; not a decision"
SEVERITIES = ("critical", "high", "medium", "low")         # the Owner's decision F1 (OD-V7, FU-2306)
SERIOUS = ("critical", "high")
PASS, FAIL, OPEN, NOT_QUALIFIED = "pass", "fail", "open", "not qualified"
RETEST_KIND = "w2805-retest"
RETEST_BY = "the Owner, at their own terminal (followups.py close --retest)"     # written by the tool, never typed
INSTRUMENTS = ("docs/audit_kits/", "docs/AUDIT_CALIBRATION.json", "docs/AUDIT_CALIBRATION_RESULTS.json",
               "docs/AUDIT_HOLDOUT_COMMITMENTS.json", "docs/AUDIT_SLICES.json", "scripts/audit_gates.py",
               "scripts/audit_calibration.py", "scripts/audit_mutations.py", "scripts/audit_completeness.py",
               "scripts/workflows/fidelity_audit_final.js")


def _ac():
    from scripts import audit_calibration as ac
    return ac


def finding_item(run_id: str, slice_id: str, index: int) -> str:
    return f"finding {run_id} {slice_id}#{index}"


# ── A ────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def gate_a(run: Dict[str, Any], conf: str, declared: List[str]) -> Dict[str, Any]:
    from scripts import audit_completeness as comp
    others = [c for c in comp.CONFIGURATIONS if c != conf]
    reasons = [r for r in comp.reasons(run, declared, str(run.get("measured_commit") or ""))
               if not any(r.startswith(f"{o}:") or f"the {o} configuration" in r for o in others)]
    if run.get("end_marker") != comp.END_MARKER:
        reasons.append("the record has no end marker: it may have been cut short (join it with audit_completeness.py "
                       "record)")
    return {"state": FAIL if reasons else PASS, "reasons": reasons}


# ── B ────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def sandbox_log(root: Optional[Path], run: Dict[str, Any], conf: str) -> Dict[str, Any]:
    """The configuration's own request log, or why there is none to read (FU-2461)."""
    from scripts import tester_sandbox as sb
    if root is None:
        return {"rows": None, "why": f"no sandbox is named for {conf}: its backend was not a tester sandbox, so it has "
                                     "no request log"}
    said = sb.marker(Path(root))
    if said is None:
        return {"rows": None, "why": f"{root} is not a tester sandbox: its backend had no request log"}
    if said.get("made_from_commit") != run.get("measured_commit"):
        return {"rows": None, "why": "the sandbox was made from another commit than the run measured: its log is not "
                                     "this run's"}
    if said.get("configuration") != conf:
        return {"rows": None, "why": f"the sandbox is of the {said.get('configuration')} configuration, not {conf}"}
    if not (Path(root) / sb.REQUEST_LOG).is_file():
        return {"rows": None, "why": "the sandbox has no request log: its server did not run as a tester sandbox"}
    return {"rows": sb.request_log(Path(root)), "why": None}


def gate_b_of(run: Dict[str, Any], conf: str, census: Dict[str, Any], roots: Any, smoke: Optional[List[str]] = None) -> Dict[str, Any]:
    """G207 - gate B of a run in one piece (its one sandbox), or of each part by its own slices, results and sandbox, which is
    found by the digest its signed statement names it by: what one part's auditors asked for shows nothing of another's."""
    from scripts import audit_environments as ae, tester_sandbox as sb
    cfg = (run.get("configurations") or {}).get(conf) or {}
    roots = list(roots) if isinstance(roots, (list, tuple)) else [roots]
    if "parts" not in cfg:
        log = sandbox_log(roots[0], run, conf) if len(roots) == 1 else {"rows": None, "why": "a run in one piece has one sandbox, and more are named"}
        return gate_b(run, conf, census, log, smoke)
    slices = census.get("slices") or []
    slices = slices if isinstance(slices, list) else [{"id": k, **v} for k, v in slices.items()]
    named = {ae.sandbox_id(said): r for r in roots if r is not None for said in [sb.marker(Path(r))] if said}
    reasons, observed, taken = [], {}, set()
    for n, part in enumerate(ae.pieces(cfg), 1):
        ids = {s.get("region") for s in part["slices"]}
        taken |= ids
        root = named.get((part.get("environment") or {}).get("sandbox_id"))
        log = sandbox_log(root, run, conf) if root is not None else {"rows": None, "why": "its own sandbox is not among those named (--sandbox)"}
        got = gate_b({**run, "configurations": {conf: part}}, conf, {"slices": [s for s in slices if s.get("id") in ids]}, log, smoke)
        reasons += [f"part {n}: {r}" for r in got["reasons"]]
        observed.update(got["observed"])
    reasons += [f"{s.get('id')}: no part was given this slice" for s in slices if s.get("id") not in taken]
    return {"state": FAIL if reasons else PASS, "reasons": reasons, "observed": observed}


def gate_b(run: Dict[str, Any], conf: str, census: Dict[str, Any], log: Dict[str, Any],
           smoke: Optional[List[str]] = None) -> Dict[str, Any]:
    if log.get("rows") is None:
        return {"state": FAIL, "reasons": [f"gate B cannot read what was exercised: {log.get('why')}"],
                "observed": {}}
    seen = {f"{str(r.get('method') or '').upper()} {r.get('route')}" for r in log["rows"]}
    cfg = (run.get("configurations") or {}).get(conf) or {}
    cited_text = json.dumps([(s.get("findings") or [], s.get("surfaces_exercised") or {})
                             for s in cfg.get("slices") or [] if isinstance(s, dict)], ensure_ascii=False)
    smoke = set(smoke or [])
    observed: Dict[str, str] = {}
    missing = []
    slices = census.get("slices") or []
    for s in (slices if isinstance(slices, list) else [{"id": k, **v} for k, v in slices.items()]):
        for r in s.get("routes") or []:
            if r in seen:
                observed[r] = "E3: in the run's own request log"
            else:
                missing.append(f"{s.get('id')}: {r} claimed, not observed")
        for p in s.get("pages") or []:
            if p in smoke:
                observed[p] = "E3: a Playwright smoke"
            elif p in cited_text or p.rsplit("/", 1)[-1] in cited_text:
                observed[p] = "E1: by citation"
            else:
                missing.append(f"{s.get('id')}: {p} claimed, not observed")
    return {"state": FAIL if missing else PASS, "reasons": missing, "observed": observed}


# ── C ────────────────────────────────────────────────────────────────────────────────────────────────────────────────
_FINDING_SOURCE = re.compile(r"\bfinding \S+ \S+#\d+")


def _names_item(source: Any, item: str) -> bool:
    """Review 1 (G02): a row's source names exactly this finding ("... s#1" is not "... s#10")."""
    return re.search(re.escape(item) + r"(?!\d)", str(source or "")) is not None


def _row_for(register: Dict[str, Any], item: str, serious: bool = False) -> Optional[Dict[str, Any]]:
    """The register row whose source names this finding. For a serious finding (review 1, G02) the row is open, or
    closed done with its retest recorded by the Owner's act (review 2: retest.recorded_by == RETEST_BY, which only
    followups.py close --retest writes): a dropped row, or one closed without that retest, disposes nothing."""
    for r in register.get("items") or []:
        if isinstance(r, dict) and _names_item(r.get("source"), item):
            if not serious or r.get("status") == "open" or (
                    r.get("status") == "done" and isinstance(r.get("retest"), dict)
                    and r["retest"].get("recorded_by") == RETEST_BY):
                return r
    return None


def severity_of(f: Any, v: Any) -> Tuple[str, str]:
    """FU-2603 (merged round G64) - the severity gate C reads for one finding, on the Owner's one scale, and how it was
    read: the assessor's (scripts/workflows/fidelity_audit_final.js asks every finding for one, with its why); a
    refuter's corrected_severity RAISES it as given, and LOWERS it only with why_severity_changed (its reason), else
    the assessor's stands. No word on the scale: "" (serious, fail closed)."""
    sev = str((f or {}).get("severity") or "").strip().lower()
    sev = sev if sev in SEVERITIES else ""
    cs = str((v or {}).get("corrected_severity") or "").strip().lower()
    why = str((v or {}).get("why_severity_changed") or "").strip()
    if cs not in SEVERITIES or not sev or cs == sev:
        return sev, "the assessor's" if sev else "none on the scale"
    rank = {w: i for i, w in enumerate(SEVERITIES)}                       # critical 0 ... low 3
    if rank[cs] < rank[sev]:
        return cs, f"raised by the refuter from {sev}"
    if why:
        return cs, f"lowered by the refuter from {sev}: {why}"
    return sev, f"the assessor's (the refuter's {cs} gave no reason, so it is not read)"


def gate_c(run: Dict[str, Any], conf: str, register: Dict[str, Any]) -> Dict[str, Any]:
    from scripts import audit_environments as ae
    cfg = (run.get("configurations") or {}).get(conf) or {}
    open_, for_owner = [], []
    for run_id, s in [(str(p.get("run_id") or "unsealed"), s) for p in ae.pieces(cfg) for s in p.get("slices") or []]:
        if not isinstance(s, dict):
            continue
        verdicts = {v.get("index"): v for v in s.get("verdicts") or [] if isinstance(v, dict)}
        for i, f in enumerate(s.get("findings") or []):
            item = finding_item(run_id, str(s.get("region")), i)
            v = verdicts.get(i) or {}
            sev, _read = severity_of(f, v)                     # FU-2603: the assessor's, a refuter's with its reason
            serious = sev not in ("medium", "low")             # no severity on the scale: serious (fail closed)
            refuted, reason = v.get("refuted") is True, str(v.get("reason") or v.get("why") or "").strip()
            row = _row_for(register, item, serious)
            if not serious:
                if not ((refuted and reason) or row):
                    open_.append(f"{item} ({sev}): neither refuted with a reason nor a register row")
                continue
            if refuted:
                said = f"{item} ({sev or 'no severity'}): refuted by an agent: {reason or 'no reason given'}"
                if not row:                            # review 2 (G02): no "Owner's word" route
                    for_owner.append(said)
            elif not row:
                open_.append(f"{item} ({sev or 'no severity'}): serious, and no register row")
    reasons = open_ + [f"for the Owner: {x}" for x in for_owner]
    return {"state": OPEN if reasons else PASS, "reasons": reasons, "for_the_owner": for_owner}


# ── D ────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _committed_digests() -> set:
    """Review 1 (G02): the digests of the Owner's holdout commitments (docs/AUDIT_HOLDOUT_COMMITMENTS.json), so a
    holdout entry typed into the results file for no commitment qualifies nothing. Unreadable: none (fail closed)."""
    try:
        from scripts import audit_mutations as am
        doc = am.load_commitments()
        if am.validate_commitments(doc):
            return set()
        return {am.commitment_digest(c) for c in doc.get("commitments") or [] if isinstance(c, dict)}
    except Exception:                                          # noqa: BLE001 - not read whole: fail closed
        return set()


def calibration_refusals(cfg: Dict[str, Any], results: List[Dict[str, Any]], conf: str,
                         local_model: Optional[Path] = None, repo: Path = REPO,
                         measured: Optional[str] = None) -> List[str]:
    """check-run's reasons (FU-2462), a passing calibration on each kit on the run's fingerprint but its kit, and a
    passing holdout on exactly it."""
    ac = _ac()
    out = list(ac.check_run(cfg, results, repo=repo, local_model=local_model))
    fp = cfg.get("fingerprint") if isinstance(cfg.get("fingerprint"), dict) else {}
    for name in ac.kit_names():
        kit = ac.load_kit(ac.kit_path(name, repo))
        now = ac.kit_sha256(kit)
        ok = [r for r in ac.latest(results) if ac.is_calibration(r) and r.get("passed") is True
              and isinstance(r.get("fingerprint"), dict) and r.get("kit_sha256") == now
              and r["fingerprint"].get("kit") == now
              and ac.fingerprint_digest(r["fingerprint"]) == r["fingerprint"].get("digest")
              and [d for d in ac.fingerprint_differences(r["fingerprint"], fp) if d != "kit"] == []]
        if not ok:
            out.append(f"no passing calibration on the {name} kit as it is now, on the run's fingerprint")
    committed = _committed_digests()
    if not any(r.get("kind") == "holdout" and r.get("passed") is True and r.get("configuration") == conf
               and isinstance(r.get("fingerprint"), dict) and r["fingerprint"].get("digest") == fp.get("digest")
               and r.get("commitment_sha256") in committed and r.get("dry") is not True
               and r.get("measured_commit") == (measured or cfg.get("measured_commit"))
               for r in ac.not_failed_since(results)):        # G210: a later holdout that failed takes the pass away
        out.append("no passing holdout is recorded on the run's fingerprint for this configuration (the Owner's "
                   "holdout run and score)")
    return out


def gates(run: Dict[str, Any], census: Dict[str, Any], sandboxes: Dict[str, Any],
          results: List[Dict[str, Any]], register: Dict[str, Any], smoke: Optional[List[str]] = None,
          release: Optional[Dict[str, Any]] = None, manifest: Optional[Dict[str, Any]] = None,
          repo: Path = REPO, stale_marks: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    from scripts import audit_completeness as comp
    slices = census.get("slices") or []
    declared = [s.get("id") for s in slices] if isinstance(slices, list) else list(slices)
    if not declared:
        raise ValueError("examined nothing - the census names no slice, so no gate can be computed "
                         "(give the slices: scripts/audit_census_partition.py CENSUS.json --surfaces)")
    out: Dict[str, Any] = {"heading": HEADING, "measured_commit": run.get("measured_commit"), "configurations": {}}
    for conf in comp.CONFIGURATIONS:
        cfg = (run.get("configurations") or {}).get(conf)
        if not isinstance(cfg, dict) or cfg.get("ran") is not True:
            why = (cfg or {}).get("why_not") if isinstance(cfg, dict) else None
            out["configurations"][conf] = {"D": {"state": NOT_QUALIFIED, "reasons": [
                f"not qualified (not run: {why or 'no reason given'})"]}}
            continue
        a = gate_a(run, conf, declared)
        b = gate_b_of(run, conf, census, sandboxes.get(conf), smoke)
        c = gate_c(run, conf, register)
        d_reasons = [f"gate {g} is {x['state']}" for g, x in (("A", a), ("B", b), ("C", c)) if x["state"] != PASS]
        d_reasons += calibration_refusals(cfg, results, conf, repo=repo, measured=run.get("measured_commit"))
        #  W2814 (V13, P13.14 ACCEPT 2; merged round G43): a slice whose evidence on the run's commit a stale mark names
        #  (scripts/assurance_stale.py: a product file changed after it) cannot support D
        from scripts import assurance_stale as _st2814
        d_reasons += _st2814.stale_refusals(run.get("measured_commit"), declared, stale_marks)
        out["configurations"][conf] = {"A": a, "B": b, "C": c, "D": {
            "state": NOT_QUALIFIED if d_reasons else "qualified", "reasons": d_reasons}}
    out["E"] = gate_e(out, run, release, manifest)
    return out


def hold_release_refusals(hold_ids: List[str]) -> List[str]:
    """The Owner's ruling B1 (2026-12-11, OD-V11, FU-2310): public release goes hold by hold. For each hold the
    manifest names: refused while its row is not on either list (a religious delivery: not on the scholar list), while
    an item gating it is not signed off, or while an item that names no hold is not signed off (it holds every hold,
    fail closed). An unreadable register or list refuses every hold. The rule is holds.hold_release_refusals, the one
    holds.released() asks (B1 built, FU-2310): gate E and the release path read the lists the same way."""
    from agentic_core import holds as H
    return H.hold_release_refusals(hold_ids)


CORE_SCOPE = "core"                     # agentic_core/holds.py CORE_SCOPE (a guard holds the two equal)


def core_release_refusals() -> List[str]:
    """G123 - the un-held core's gate, the one agentic_core/holds.py core_gate and the account-making paths ask."""
    from agentic_core import holds as H
    return H.core_release_refusals()


# ── E ────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def gate_e(computed: Dict[str, Any], run: Dict[str, Any], release: Optional[Dict[str, Any]],
           manifest: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    reasons = []
    if manifest is None:
        try:
            from agentic_core import holds
            manifest = holds.current_manifest()
        except Exception:                                      # noqa: BLE001 - unreadable: fail closed
            manifest = None
    if not manifest:
        reasons.append("no current release manifest of the Owner's names a configuration")
    else:
        #  B1 (FU-2310): the lists are read for the holds this manifest names, each on its own; given a release gate's
        #  answer instead (one for every hold), it is read as given
        if release is not None:
            if release.get("refused") is not False:
                reasons.append("the release gate refuses: " + str(release.get("said") or "the lists are not signed off"))
        else:
            named = [str(h) for h in manifest.get("holds") or []]
            reasons += hold_release_refusals([h for h in named if h != CORE_SCOPE])
            #  G123 (P18.14 clause 4) - a manifest that names the core is read against the core's own gate
            from agentic_core.holds import manifest_data_refusals           # G182 (FU-3487)
            reasons += manifest_data_refusals(manifest)
            if CORE_SCOPE in named:
                reasons += ["the core: " + w for w in core_release_refusals()]
        for name in manifest.get("configurations") or []:
            hit = [c for c, g in computed["configurations"].items()
                   if name in (c, ((run.get("configurations") or {}).get(c) or {}).get("fingerprint", {}).get("digest"))]
            if not hit:
                reasons.append(f"the manifest names {name}, which is no configuration of this run")
            for c in hit:
                if computed["configurations"][c]["D"]["state"] != "qualified":
                    reasons.append(f"the manifest names {c}, which is not qualified (gate D)")
    return {"state": FAIL if reasons else "eligible by rule (the release is still the Owner's act)",
            "reasons": reasons}


# ── the retest (P13.10) ──────────────────────────────────────────────────────────────────────────────────────────────
def audit_found(row: Dict[str, Any]) -> bool:
    """An audit-found critical or high row: its source names a fidelity run, or (review 1, G02) a finding of one in
    gate C's form ("finding <run id> <slice>#<index>"), so the row that disposes a serious finding closes only with an
    independent retest."""
    raw = str(row.get("source") or "")
    src = raw.lower()
    return str(row.get("severity") or "").lower() in SERIOUS and (
        "fidelity run" in src or "fidelity_runs/" in src or _FINDING_SOURCE.search(raw) is not None)


def fix_files(commits: List[str], repo: Path = REPO) -> List[str]:
    """Review 1 (G02): the files the fix's commits changed, read from git (a retest record's own files_changed is a
    claim; these are the record). Raises ValueError for a commit git does not hold."""
    files: set = set()
    for c in commits:
        r = subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"{c}^{{commit}}"], cwd=repo,
                           capture_output=True, text=True, timeout=60)
        if r.returncode != 0 or not r.stdout.strip():
            raise ValueError(f"the fix commit {c[:12]} is not a commit of this repository")
        got = subprocess.run(["git", "diff-tree", "--no-commit-id", "--name-only", "-r", "-m", "--root",
                              r.stdout.strip()], cwd=repo, capture_output=True, text=True, timeout=120)
        files.update(x for x in got.stdout.split("\n") if x.strip())
    return sorted(files)


def owners_terminal_refusal() -> Optional[str]:
    """Review 2 (G02): why this process is not the Owner's act at their own terminal (stdin and stdout terminals, no
    AI agent session's markers), or None. Not an authentication: see agentic_core/owners_terminal.py, which only
    reads the process; this tool never imports the writer of the Owner's records (W2808)."""
    from agentic_core import owners_terminal as ot
    if not (ot.typed_at_a_terminal() and ot.prints_to_a_terminal()):
        return ("the retest of an audit-found serious row is recorded by the Owner's act at their own terminal: stdin "
                "or stdout is not a terminal (a pipe, a script or an AI session)")
    if ot.in_an_ai_session():
        return ot.IN_AN_AI_SESSION
    return None


def retest_refusals(row: Dict[str, Any], retest: Optional[Dict[str, Any]], closing_round: str,
                    local_model: Optional[Path] = None, repo: Path = REPO,
                    owners_act: Optional[bool] = None) -> List[str]:
    """Why an audit-found critical or high row may not close on this retest record. Empty for any other row.
    owners_act: whether this close is the Owner's act at their terminal (None: asked of this process). closing_round
    is the round recorded as closed_by; no name (it, retested_by or fix_by) decides independence (review 2, G02)."""
    if not audit_found(row):
        return []
    if owners_act is None:
        why_not = owners_terminal_refusal()
    else:
        why_not = None if owners_act else "the retest is recorded by the Owner's act at their own terminal"
    if why_not:
        return [f"{row.get('id')} is an audit-found {row.get('severity')} row: {why_not}"]
    if not isinstance(retest, dict):
        return [f"{row.get('id')} is an audit-found {row.get('severity')} row: it closes only with an independent "
                "retest record (--retest FILE)"]
    ac = _ac()
    out = []
    if retest.get("kind") != RETEST_KIND or retest.get("row") != row.get("id"):
        out.append(f"the retest record is not a {RETEST_KIND} record for {row.get('id')}")
    commits = retest.get("fix_commits")
    from_git: List[str] = []
    if not isinstance(commits, list) or not commits:
        out.append("the retest names the fix's commits (fix_commits): its files are read from git, not typed in")
    else:
        try:
            from_git = fix_files([str(c) for c in commits], repo)
        except ValueError as why:
            out.append(str(why))
    touched = [f for f in list(retest.get("files_changed") or []) + from_git if str(f).startswith(INSTRUMENTS)]
    if not isinstance(retest.get("files_changed"), list):
        out.append("the retest lists the fix's files (files_changed)")
    elif touched:
        out.append("the fix touched an instrument (" + ", ".join(sorted(touched)[:3]) + "): a fix round may not edit "
                   "the kit, the gates or the finding's probe")
    if retest.get("residual_risk_accepted"):
        out.append("an accepted residual risk on a mandatory control is refused: the row closes only when the slice "
                   "is requalified")
    if retest.get("requalified") is not True:
        out.append("the retest did not requalify the slice (its probe re-run)")
    try:
        stale = ac.fingerprint_stale(retest, ac.load_kit(), local_model, repo)
    except ValueError as why:
        stale = str(why)
    if stale:
        out.append(f"the retest is not on a current fingerprint: {stale}")
    return out


# ── W2820a, W2821a (V08a, merged round G43; the replan's P13.24): THE AUDIT'S RECORD-MAKERS, BUILT BEFORE IT ─────────
#  `report` writes the qualification record of a counted run to a NEW file the caller names (gates A-E per
#  configuration, the coverage matrix, the estimate for each two assessors on the harm slices, and the completion states with
#  their minimum evidence classes); it never writes over a file, and never a pinned edition of the ledger, so the earlier
#  ledgers stay byte-identical (P13.20 ACCEPT 2). Built and guarded on a synthetic record before the audit; the records
#  step after it (V08b) fills it from the counted audit. A state written "reached" without its minimum class is refused,
#  and nothing is written (P13.21 ACCEPT 1); FU-1990 stays conditional (ACCEPT 2). Gate states computed by rule; not a
#  decision: nothing here sets a switch, releases a hold, sends anything or claims a certification.
CLASS_ORDER = ("E0", "E1", "E2", "E3", "E4", "E5", "E6", "E7")
COMPLETION_STATES = {        # P13.21: each state and the minimum evidence class it is "reached" with
    "ivva_engineering": "E2", "product_engineering": "E2", "autonomous_verification": "E5",
    "segregated_assurance": "E4", "external_assessment": "E6", "certification": "E7",
    "regulatory_authorisation": "E7", "production_qualification": "E3", "commercial_release": "E0",
}
COMMERCIAL_RELEASE_NEEDS = ("an Owner release record (the release manifest's fingerprint, owner_release_record) and "
                            "every row of docs/REGULATORY_APPLICABILITY.json resolved by a professional (E7 where the "
                            "register requires it)")
FU_1990 = ("FU-1990 (inviting the first outside reviewer) stays conditional: after the audit, its arising items and the "
           "AI tester passes (decision F4); this record decides nothing about it")
REPORT_HEADING = "The audit's qualification record: gate states computed by rule; not a decision"
_REGISTER = REPO / "docs" / "REGULATORY_APPLICABILITY.json"


def _class_at_least(given: Any, minimum: str) -> bool:
    return given in CLASS_ORDER and CLASS_ORDER.index(given) >= CLASS_ORDER.index(minimum)


def state_refusals(states: Dict[str, Any], register: Optional[Dict[str, Any]] = None) -> List[str]:
    """P13.21 ACCEPT (1) and (2): why these completion states may not be written. A state is {reached: bool,
    evidence_class: E0-E7, evidence: a pointer}; "reached" needs at least its minimum class; commercial release needs
    the Owner's release record and the applicability register resolved; FU-1990 is never written anything but
    conditional."""
    out: List[str] = []
    if not isinstance(states, dict):
        return ["the completion states are not a mapping of state to {reached, evidence_class, evidence}"]
    for k in sorted(set(states) - set(COMPLETION_STATES) - {"fu_1990"}):
        out.append(f"{k} is not a completion state of P13.21")
    if "fu_1990" in states and states["fu_1990"] != "conditional":
        out.append("FU-1990 stays conditional: no record writes it otherwise")
    for name, minimum in COMPLETION_STATES.items():
        s = states.get(name)
        if not isinstance(s, dict) or s.get("reached") is not True:
            continue
        if not _class_at_least(s.get("evidence_class"), minimum):
            out.append(f"{name} is written reached with {s.get('evidence_class')!r}; its minimum is {minimum}")
        if not str(s.get("evidence") or "").strip():
            out.append(f"{name} is written reached with no evidence named")
        if name == "commercial_release":
            if not re.fullmatch(r"[0-9a-f]{64}", str(s.get("owner_release_record") or "")):
                out.append("commercial_release is written reached without the Owner's release record")
            try:
                reg = register if register is not None else json.loads(_REGISTER.read_text(encoding="utf-8"))
                open_rows = [r["id"] for r in reg.get("rows") or [] if r.get("status") == "unresolved"]
            except (OSError, ValueError, KeyError, TypeError):
                open_rows = ["(the register could not be read whole)"]
            if open_rows:
                out.append(f"commercial_release is written reached with {len(open_rows)} applicability row(s) "
                           "unresolved: " + ", ".join(open_rows[:5]))
    return out


def coverage_matrix(computed: Dict[str, Any], census: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Per slice and configuration: the surfaces the census claims, those gate B observed, and those not observed."""
    slices = census.get("slices") or []
    slices = slices if isinstance(slices, list) else [{"id": k, **v} for k, v in slices.items()]
    out: Dict[str, Dict[str, Any]] = {}
    for s in slices:
        claimed = list(s.get("routes") or []) + list(s.get("pages") or [])
        row: Dict[str, Any] = {"claimed": len(claimed)}
        for conf, g in (computed.get("configurations") or {}).items():
            seen = (g.get("B") or {}).get("observed") or {}
            row[conf] = ({"observed": sum(1 for c in claimed if c in seen),
                          "not_observed": [c for c in claimed if c not in seen]} if "B" in g else "not run")
        out[str(s.get("id"))] = row
    return out


def harm_estimates(run: Dict[str, Any]) -> Dict[str, Any]:
    """The estimate for two assessors (W1791) on each harm slice whose result carries several assessors' findings: for one of three
    (G210), each pair's."""
    ac = _ac()
    harm = {v[0] for v in ac.HARM_KITS.values()}
    out: Dict[str, Any] = {}
    for conf, cfg in (run.get("configurations") or {}).items():
        for s in (cfg or {}).get("slices") or [] if isinstance(cfg, dict) else []:
            if isinstance(s, dict) and s.get("region") in harm:
                key = f"{conf}:{s['region']}"
                out[key] = (ac.several_assessors(s) if ac.assessors_of(s) > 2 else ac.two_assessor(s) if "findings_a" in s and "findings_b" in s else
                            "not estimated: the slice's result carries one assessor's findings")
    return out


def _pinned_editions() -> List[Path]:
    try:
        n = json.loads((REPO / "docs" / "LEDGER_BLOBS.json").read_text(encoding="utf-8"))["editions"]
    except (OSError, ValueError, KeyError):
        n = {}
    return [REPO / "docs" / "VISION_FIDELITY_LEDGER.md"] + [REPO / "docs" / f"VISION_FIDELITY_LEDGER_v{k}.md" for k in n]


def carried_lines() -> List[str]:
    """G177 - what this audit's scope carries open by the Owner's word, as read now: never a pass."""
    from agentic_core import plan_followups as pf
    return [f"- {c['said']}" for c in pf.audit_gate_carried()] or ["- none: no item is carried open by the Owner's word"]


def render_report(computed: Dict[str, Any], census: Dict[str, Any], run: Dict[str, Any],
                  states: Dict[str, Any]) -> str:
    lines = [f"# {REPORT_HEADING}", "", f"Measured commit: {computed.get('measured_commit')}", "",
             "## Gates A-E per configuration", ""]
    for conf, g in (computed.get("configurations") or {}).items():
        for gate in ("A", "B", "C", "D"):
            if gate in g:
                lines.append(f"- {conf} gate {gate}: {g[gate]['state']}"
                             + (f" ({len(g[gate]['reasons'])} reason(s))" if g[gate].get("reasons") else ""))
                lines += [f"  - {r}" for r in g[gate].get("reasons") or []]
    e = computed.get("E") or {}
    lines += [f"- gate E: {e.get('state')}"] + [f"  - {r}" for r in e.get("reasons") or []]
    lines += ["", "## The coverage matrix", "", "| slice | claimed | " + " | ".join(
        computed.get("configurations") or {}) + " |", "|---|---|" + "---|" * len(computed.get("configurations") or {})]
    for sid, row in coverage_matrix(computed, census).items():
        cells = [(f"{v['observed']} observed" if isinstance(v, dict) else v)
                 for k, v in row.items() if k != "claimed"]
        lines.append(f"| {sid} | {row['claimed']} | " + " | ".join(cells) + " |")
    lines += ["", "## The estimate for each two assessors on the harm slices (an estimate, never a count of defects)", ""]
    est = harm_estimates(run)
    lines += [f"- {k}: " + (v if isinstance(v, str) else json.dumps(v.get("estimate") or v["pairs"], sort_keys=True))
              for k, v in sorted(est.items())] or ["- no harm slice's result is in the record"]
    lines += ["", "## The completion states (P13.21), each with its minimum evidence class", ""]
    for name, minimum in COMPLETION_STATES.items():
        s = states.get(name) if isinstance(states.get(name), dict) else {}
        said = (f"reached ({s.get('evidence_class')}: {s.get('evidence')})" if s.get("reached") is True else
                "not reached")
        need = COMMERCIAL_RELEASE_NEEDS if name == "commercial_release" else minimum
        lines.append(f"- {name.replace('_', ' ')}: {said}; minimum: {need}")
    lines += ["", "## Carried open and switched off by the Owner's word, not passed", ""] + carried_lines()
    lines += ["", FU_1990, ""]
    return "\n".join(lines)


def report(computed: Dict[str, Any], census: Dict[str, Any], run: Dict[str, Any], states: Dict[str, Any],
           out: Path, register: Optional[Dict[str, Any]] = None) -> Path:
    """Write the qualification record to `out`, a NEW file: refused (ValueError, nothing written) over an existing
    file, a pinned ledger edition, or a completion state written beyond its evidence."""
    out = Path(out)
    if out.exists():
        raise ValueError(f"{out} exists: the record is written to a new file, never over one")
    if out.resolve() in {p.resolve() for p in _pinned_editions()} or re.match(r"VISION_FIDELITY_LEDGER", out.name):
        raise ValueError("an edition of the vision fidelity ledger is never written by the report: earlier ledgers "
                         "stay byte-identical")
    bad = state_refusals(states, register)
    if bad:
        raise ValueError("; ".join(bad))
    out.write_text(render_report(computed, census, run, states), encoding="utf-8", newline="\n")
    return out


def _boxes(given: List[str]) -> Dict[str, List[Optional[Path]]]:
    """{configuration: the sandboxes named for it}, one for each launch."""
    out: Dict[str, List[Optional[Path]]] = {}
    for x in given:
        k, _, v = x.partition("=")
        out.setdefault(k, []).append(Path(v) if v else None)
    return out


def _not_there(files: List[str]) -> Optional[str]:
    """G183: which file named is missing or not a JSON record, in words, before any gate is computed."""
    for f in files:
        try:
            json.loads(Path(f).read_text(encoding="utf-8"))
        except OSError:
            return f"{f} is not there"
        except ValueError:
            return f"{f} is not a whole JSON record"
    return None


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["report"]:
        return _report_main(argv[1:])
    ap = argparse.ArgumentParser(description=HEADING)
    ap.add_argument("run")
    ap.add_argument("census")
    ap.add_argument("--sandbox", action="append", default=[], metavar="CONF=R")
    ap.add_argument("--smoke")
    a = ap.parse_args(argv)
    missing = _not_there([a.run, a.census, *([a.smoke] if a.smoke else [])])
    if missing:
        print(f"REFUSED: {missing}")
        return 2
    ac = _ac()
    boxes = _boxes(a.sandbox)
    from agentic_core import plan_followups as pf
    try:
        got = gates(json.loads(Path(a.run).read_text(encoding="utf-8")),
                    json.loads(Path(a.census).read_text(encoding="utf-8")), boxes,
                    json.loads(ac.RESULTS.read_text(encoding="utf-8")), pf.load(),
                    json.loads(Path(a.smoke).read_text(encoding="utf-8")) if a.smoke else None)
    except ValueError as exc:
        print(f"REFUSED: {exc}")
        return 2
    print(json.dumps(got, indent=1, ensure_ascii=False))
    return 0


def _report_main(argv: List[str]) -> int:
    """python scripts/audit_gates.py report RUN.json CENSUS.json --states STATES.json --out NEW.md [--sandbox ...]"""
    ap = argparse.ArgumentParser(description=REPORT_HEADING)
    ap.add_argument("run")
    ap.add_argument("census")
    ap.add_argument("--sandbox", action="append", default=[], metavar="CONF=R")
    ap.add_argument("--smoke")
    ap.add_argument("--states", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    missing = _not_there([a.run, a.census, a.states, *([a.smoke] if a.smoke else [])])
    if missing:
        print(f"REFUSED: {missing}")
        return 2
    ac = _ac()
    boxes = _boxes(a.sandbox)
    from agentic_core import plan_followups as pf
    run = json.loads(Path(a.run).read_text(encoding="utf-8"))
    census = json.loads(Path(a.census).read_text(encoding="utf-8"))
    try:
        got = gates(run, census, boxes, json.loads(ac.RESULTS.read_text(encoding="utf-8")), pf.load(),
                    json.loads(Path(a.smoke).read_text(encoding="utf-8")) if a.smoke else None)
        out = report(got, census, run, json.loads(Path(a.states).read_text(encoding="utf-8")), Path(a.out))
    except ValueError as exc:
        print(f"REFUSED: {exc}")
        return 2
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
