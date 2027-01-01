"""THE AUDIT'S RECORDS READ INTO THE EVIDENCE INDEX BY CLASS, INVALIDATED ON CHANGE, AND THE CASES RE-GRADED (G119b,
P18.13 as reshaped; FU-3208; G120 merged into G119b by the re-plan of 24 Dec 2026).

The final audit (G44/G45) runs after wave 4, so of G120's riders only READING THEIR RECORDS AFTERWARDS remains. This is
built now and idle until those records exist: with none, it says "no audit records yet" and adds nothing.

    python -m agentic_core.ivva.<the worker> audit-intake            # what would be read, invalidated and re-graded
    python -m agentic_core.ivva.<the worker> audit-intake --write    # the Owner's command: appended to the index

WHAT IS READ, BY CLASS (scripts/evidence_index.py's record kinds and rules, unchanged):
  E3  a counted run record of the audit (docs/fidelity_runs/*.json in scripts/audit_completeness.py's record shape: the
      measured commit and its configurations' slices), taken on environment B only: a record not on B, or one rooted
      in a worktree, is refused (P18.13 ACCEPT 1; G120: by its measured environment, scripts/audit_environments.py);
  E4  each finding a reproduction record says was reproduced (docs/assurance/reproductions/*.json, written by
      scripts/audit_reproduce.py; its rule, reproduced(), decides), made on environment C, the reproducer's own;
  E5  a calibration with its holdout passing on the same fingerprint (docs/AUDIT_CALIBRATION_RESULTS.json; the index's
      own rule) AND the Owner's burn mark on that holdout: E5 without a burn mark is refused (ACCEPT 3). G120: the mark
      is the one in docs/AUDIT_HOLDOUT_COMMITMENTS.json (digests and dates only), never a word in the results file.
Each is appended as a pointer and a digest (never a copy), by "IVVA".

INVALIDATED ON CHANGE: an entry of IVVA's whose pointer's digest moved, or whose slice changed after the commit its
record measured (scripts/assurance_stale.py's table maps the changed files to slices; a record naming no slice is
taken as every slice, fail closed), gets an APPENDED invalidation: it counts for nothing from then on. G120 (P18.13
clause 4): so does an entry resting on a calibration that is no longer current: an input of the fingerprint it ran on (a
prompt, the slices, a kit, the sandbox recipe, the native floor) changed since (scripts/audit_calibration.py
inputs_changed). The local model's own file is not here to read, and is said by check-run --local-model.

THE CASES RE-GRADED: a case of docs/ASSURANCE_CASES.json citing a record (an evidence row of kind "record" whose ref is
an index entry's id) carries that record's class only while the entry is counted; its strength is the weakest class on
its critical path (scripts/assurance_graph.py, whose cases check reads the same counted entries).

Nothing here sets a switch, sends anything, reads a calibration's answer key or holdout answers, or decides anything.
"""
from __future__ import annotations

import json
import pathlib
import sys
from typing import Any, Callable, Dict, List, Optional

from agentic_core.ivva import checks as C
from agentic_core.ivva.evidence import COMMIT, MODEL_NONE, model_line_for_record

BY = "IVVA"
NONE_YET = "no audit records yet"
RUNS_DIR = "docs/fidelity_runs"
REPRO_DIR = "docs/assurance/reproductions"
CALIBRATIONS = "docs/AUDIT_CALIBRATION_RESULTS.json"
CASES = "docs/ASSURANCE_CASES.json"
EVERY = "every"


def _scripts():
    if str(C.ROOT) not in sys.path:
        sys.path.insert(0, str(C.ROOT))
    from scripts import assurance_stale, audit_reproduce, evidence_index
    return evidence_index, assurance_stale, audit_reproduce


def _json(p: pathlib.Path) -> Any:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _regions(doc: Dict[str, Any]) -> List[str]:
    out = set()
    for cfg in (doc.get("configurations") or {}).values():
        for s in (cfg or {}).get("slices") or [] if isinstance(cfg, dict) else []:
            if isinstance(s, dict) and isinstance(s.get("region"), str):
                out.add(s["region"])
    return sorted(out)


def discover(root: pathlib.Path = C.ROOT) -> Dict[str, List[Dict[str, Any]]]:
    """{"records": [...], "refused": [...]}: what the audit's records would add, by class."""
    ei, _st, ar = _scripts()
    recs: List[Dict[str, Any]] = []
    refused: List[str] = []
    for f in sorted((root / RUNS_DIR).glob("*.json")):
        doc = _json(f)
        if not isinstance(doc, dict) or not COMMIT.fullmatch(str(doc.get("measured_commit") or "")) or \
                not isinstance(doc.get("configurations"), dict):
            continue                                    # not an audit run record (a ledger, a census)
        rel = f"{RUNS_DIR}/{f.name}"
        ran = [c for c in doc["configurations"].values() if isinstance(c, dict) and c.get("ran") is True]
        if doc.get("counted") is False or not any(c.get("counted") is True for c in ran):
            continue                                    # a run nobody marked counted is not evidence of the audit
        why = ei.environment_problem("fidelity_run_record", "E3", rel, root)
        if why:
            refused.append(f"{rel}: a counted record is taken on environment B only; this one is not on B or is "
                           f"rooted in a worktree, so it counts for nothing ({why[:200]})")
            continue
        recs.append({"record_kind": "fidelity_run_record", "class": "E3", "pointer": rel,
                     "commit": doc["measured_commit"], "slices": _regions(doc) or EVERY,
                     "says": f"the audit's counted run on environment B at {doc['measured_commit'][:12]}"})
    for f in sorted((root / REPRO_DIR).glob("*.json")):
        doc = _json(f)
        if not isinstance(doc, dict) or doc.get("kind") != "reproduction":
            continue
        rel = f"{REPRO_DIR}/{f.name}"
        at = str(doc.get("measured_commit") or "")
        why = ei.environment_problem("reproduction", "E4", rel, root)
        if why:
            refused.append(f"{rel}: {why[:260]}")
            continue
        for x in doc.get("results") or []:
            fid = str((x or {}).get("finding") or "")
            if fid and ar.reproduced(doc, fid):
                recs.append({"record_kind": "reproduction", "class": "E4", "pointer": f"{rel}#{fid}",
                             "commit": at if COMMIT.fullmatch(at) else None, "slices": EVERY,
                             "says": f"finding {fid[:60]} reproduced by the reproducer in a fresh sandbox"})
    results = _json(root / CALIBRATIONS)
    fps = sorted({r["fingerprint"]["digest"] for r in results or [] if isinstance(r, dict)
                  and isinstance(r.get("fingerprint"), dict) and isinstance(r["fingerprint"].get("digest"), str)})
    for fp in fps:
        ptr = f"{CALIBRATIONS}#{fp}"
        if not ei._e5_supported(ptr, root):
            continue
        why = ei.class_problem("calibration_result", "E5", ptr, root)
        if why and "auditors" in why:                   # G120b: the auditors' own scan, missing or not clean
            refused.append(f"{ptr[:90]}: {why}")
            continue
        if not ei.burn_marked(ptr, root):
            refused.append(f"{ptr[:90]}: E5 needs the Owner's burn mark on its holdout "
                           f"(docs/AUDIT_HOLDOUT_COMMITMENTS.json); without it the calibration is not E5")
            continue
        recs.append({"record_kind": "calibration_result", "class": "E5", "pointer": ptr, "commit": None, "slices": [],
                     "says": f"a passing calibration and burned holdout on fingerprint {fp[:12]}"})
    return {"records": recs, "refused": refused}


def _record_scope(e: Dict[str, Any], root: pathlib.Path) -> Dict[str, Any]:
    """The commit and slices an entry's record measured, read from the record itself."""
    rel = e["pointer"].split("#", 1)[0]
    doc = _json(root / rel)
    if e["record_kind"] == "fidelity_run_record" and isinstance(doc, dict):
        return {"commit": doc.get("measured_commit"), "slices": _regions(doc) or EVERY}
    if e["record_kind"] == "reproduction" and isinstance(doc, dict):
        return {"commit": doc.get("measured_commit"), "slices": EVERY}
    return {"commit": None, "slices": []}


def _git_changed(commit: str, root: pathlib.Path) -> Optional[List[str]]:
    import subprocess
    try:
        got = subprocess.run(["git", "-C", str(root), "diff", "--name-only", f"{commit}..HEAD"], capture_output=True,
                             text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return [x for x in got.stdout.splitlines() if x.strip()] if got.returncode == 0 else None


def slice_changed(e: Dict[str, Any], root: pathlib.Path, changed_since: Callable) -> Optional[str]:
    """Why an entry's evidence no longer stands for its slice (a slice it measured changed since its commit), or None."""
    _ei, st, _ar = _scripts()
    sc = _record_scope(e, root)
    if not sc["slices"]:
        return None
    if not COMMIT.fullmatch(str(sc["commit"] or "")):
        return "its record names no measured commit, so no change since it can be ruled out"
    files = changed_since(sc["commit"], root)
    if files is None:
        return f"the change since {sc['commit'][:12]} could not be read, so it is not taken as current"
    hit = set()
    for f in files:
        got = st.slices_for(f)
        if not got:
            continue                                    # not product: no slice changes
        if got == st.EVERY:
            hit |= {EVERY} if sc["slices"] == EVERY else set(sc["slices"])
        else:
            hit |= set(got) if sc["slices"] == EVERY else set(got) & set(sc["slices"])
    if hit:
        return (f"slice(s) {', '.join(sorted(hit))[:120]} changed since the measured commit {sc['commit'][:12]}: the "
                f"evidence is stale and counts for nothing")
    return None


def _fingerprints(e: Dict[str, Any], root: pathlib.Path) -> List[Any]:
    """The configuration fingerprints an entry's record rests on: a run's own, a reproduction's run's, or the
    calibration's and its holdout's."""
    rel, _, part = e["pointer"].partition("#")
    doc = _json(root / rel)
    if e["record_kind"] == "calibration_result":
        return [r["fingerprint"] for r in doc or [] if isinstance(r, dict) and isinstance(r.get("fingerprint"), dict)
                and r["fingerprint"].get("digest") == part] or [None]
    if e["record_kind"] == "reproduction":
        ids = set((doc or {}).get("run_ids") or []) if isinstance(doc, dict) else set()
        runs = [_json(f) for f in sorted((root / RUNS_DIR).glob("*.json"))]
    else:
        ids, runs = None, [doc]
    from scripts import audit_environments as ae
    try:                                                # G207: a part by its own run id
        got = {p.get("run_id"): p.get("fingerprint") for d in runs if isinstance(d, dict)
               and isinstance(d.get("configurations"), dict) for c in d["configurations"].values()
               if isinstance(c, dict) and c.get("ran") is True for p in ae.pieces(c) if ids is None or p.get("run_id") in ids}
    except ValueError:                                  # a shape that is not known rests on nothing known
        return [None]
    return list(got.values()) if got and (ids is None or set(got) == ids) else [None]


def calibration_moved(e: Dict[str, Any], root: pathlib.Path, now: Dict[str, Any]) -> Optional[str]:
    """G120 (P18.13 clause 4) - why the calibration an entry rests on is no longer current, or None. The instrument read
    is this tree's (C.ROOT), the records' folder is root."""
    from scripts import audit_calibration as ac
    changed = sorted({k for fp in _fingerprints(e, root) for k in ac.inputs_changed(fp, C.ROOT, now)})
    return (f"the calibration it rests on is not current: {', '.join(changed)[:160]} changed since, so it is stale and "
            f"counts for nothing until it is calibrated again") if changed else None


def regrade(root: pathlib.Path, counted_ids: set, cases_doc: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Each case citing a record, graded on the records counted now (weakest class on its critical path)."""
    if str(C.ROOT) not in sys.path:
        sys.path.insert(0, str(C.ROOT))
    from scripts import assurance_graph as G
    doc = cases_doc if cases_doc is not None else (_json(root / CASES) or {})
    out = []
    for c in doc.get("cases") or []:
        rows = [e for e in c.get("evidence") or [] if isinstance(e, dict)]
        if not any(e.get("kind") == "record" for e in rows):
            continue
        now_rows = []
        for e in rows:
            if e.get("kind") == "record" and e.get("ref") not in counted_ids:
                if e.get("critical", True) is not False:
                    now_rows = None
                    break
                continue
            now_rows.append(e)
        out.append({"case": c.get("id"), "was": G.strength(c),
                    "now": G.strength({"evidence": now_rows}) if now_rows is not None else "none",
                    **({"said": "a record it cites is not counted (invalidated or never ingested)"}
                       if now_rows is None else {})})
    return {"cases": out, "said": None if out else "no case cites an audit record yet"}


def intake(root: pathlib.Path = C.ROOT, index: Optional[pathlib.Path] = None, write: bool = False,
           changed_since: Optional[Callable] = None) -> Dict[str, Any]:
    """Read the audit's records in by class, invalidate IVVA's entries that changed, re-grade the cases."""
    ei, _st, _ar = _scripts()
    index = pathlib.Path(index or ei.INDEX)
    changed_since = changed_since or _git_changed
    doc = ei.load(index)
    found = discover(root)
    added, refused = [], list(found["refused"])
    #  G119b review 1 - a record once invalidated is not added again unchanged: an entry stale since its slice changed
    #  would otherwise be appended afresh (and invalidated again) at every intake, the index growing with stale evidence
    gone = ei.invalidated(doc)
    have = {(e["pointer"], e["sha256"]) for e in doc["entries"]
            if "invalidates" not in e and (e.get("by") == BY or e["id"] not in gone)}
    for r in found["records"]:
        if (r["pointer"], ei.digest_of(r["pointer"], root)) in have:
            continue
        try:
            ml = model_line_for_record(r["record_kind"])   # G136b (FU-3211; review: the agents' records say so)
            added.append(ei.add(doc, r["record_kind"], r["pointer"], r["class"],
                                r["says"][:300 - len(ml) - 2] + "; " + ml, BY, root=root)["id"])
        except ei.Refused as x:
            refused.append(f"{r['pointer'][:90]}: {x}")
    invalidated = []
    now_inputs = None
    for e in [x for x in ei.live(doc) if x.get("by") == BY]:
        now = ei.digest_of(e["pointer"], root)
        why = (f"digest mismatch: recorded {e['sha256'][:12]}, now " + (now[:12] if now else "not there")
               if now != e["sha256"] else slice_changed(e, root, changed_since))
        if not why:
            if now_inputs is None:
                from scripts import audit_calibration as ac
                now_inputs = ac.inputs_now(C.ROOT)
            why = calibration_moved(e, root, now_inputs)
        if why:
            why = why[:300 - len(MODEL_NONE) - 2] + "; " + MODEL_NONE                    # G136b (FU-3211)
            ei._append(doc, {"kind": "invalidation", "invalidates": e["id"], "reason": why[:300],
                             "added": __import__("time").strftime("%Y-%m-%d", __import__("time").gmtime()), "by": BY})
            invalidated.append({"entry": e["id"], "reason": why[:300]})
    counted = [e for e in ei.current(doc, root) if e.get("by") == BY]
    graded = regrade(root, {e["id"] for e in ei.current(doc, root)})      # G120: a case may cite any counted entry
    if write and (added or invalidated):
        ei.save(doc, index)
    by_class: Dict[str, int] = {}
    for e in counted:
        by_class[e["class"]] = by_class.get(e["class"], 0) + 1
    return {"said": NONE_YET if not found["records"] and not counted else
            f"{len(counted)} audit record(s) counted", "added": added, "invalidated": invalidated,
            "refused": refused, "counted_by_class": by_class, "counted": [e["id"] for e in counted],
            "regraded": graded, "written": bool(write and (added or invalidated)),
            "decides": "nothing: the index records evidence by class; a person decides", "model": MODEL_NONE}
