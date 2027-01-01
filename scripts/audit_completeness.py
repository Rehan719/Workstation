"""P5.22 (W973) - WHEN THE FINAL AUDIT IS COMPLETE (ACCEPT properties 3, 4, 5 and 7).

The final audit runs one assessor per slice of the census (docs/AUDIT_SLICES.json, held to the census by
scripts/audit_census_partition.py), in two configurations: the native floor and the local model. This check reads the
audit's run record and says whether the audit is complete, or gives each reason it is not:
  (3) no region is capped: every slice says it did not stop at a cap (hit_the_cap false), and left no finding unlisted;
  (4) a failed or empty region blocks completeness: every declared slice has exactly one result, the result says it
      completed (status "ok"), and it lists at least one surface it exercised. A result for a slice nobody declared
      is refused too;
  (5) the measured commit is reported: the record names the commit it measured, that commit is in this repository,
      every slice measured it, and it is the commit the ledger names;
  (7) both configurations ran, or the one that did not says why.

The run record:
    {"measured_commit": "<the full commit id>",
     "configurations": {"floor": {"ran": true, "slices": [<slice result>, ...]},
                        "local_model": {"ran": false, "why_not": "<why it did not run>"}}}
A slice result carries the fields the ledger renderer reads (region - the slice's id -, findings, verdicts,
hit_the_cap, unlisted_findings, surfaces_exercised), and two more: status ("ok", or anything else with an error) and
measured_commit.

    python scripts/audit_completeness.py <run.json> <commit the ledger names>
        COMPLETE (exit 0), INCOMPLETE with each reason (1), or REFUSING when there is nothing to judge (2); W2801: a
        run complete in one configuration whose other did not run is its own state, "COMPLETE FOR floor ONLY —
        local_model NOT QUALIFIED (not run: <why>)" (3), never COMPLETE
    python scripts/audit_completeness.py record FLOOR.json [LOCAL_MODEL.json] [--not-run CONFIGURATION WHY]
                                                [--environment CONFIGURATION ENVIRONMENT.json]
                                                [--auditors CONFIGURATION SCAN.json]
        G120b: and its auditors' scan (python scripts/audit_auditors.py scan): a counted record without one, or with one
        that is not clean, is never complete
        G120 (P18.13): a counted configuration's record states the environment it was taken on (python
        scripts/audit_environments.py measure); one rooted in a working tree is refused here, and a counted record not
        on environment B is never complete
        W977: the run record above, joined from the records scripts/workflows/fidelity_audit_final.js returns (one
        per configuration, each naming its own) and the reason a configuration did not run; refused (2) when they
        cannot be one record. W1790 (M20): a calibration run's record (pass 0, on a planted sandbox) is refused: it
        is scored by scripts/audit_calibration.py, and never joined as an audit run
    python scripts/audit_completeness.py parts --slices SLICES.json --part SEALED.json STATEMENT.json SCAN.json [--part ...]
                                               [--not-run CONFIGURATION WHY]
        G207: the same run record, of a configuration run in parts (audit_auditors.py args --part N --of M). Every other counted
        launch of the commit is read from the launcher's own ledger, and must have been declared void (audit_auditors.py void);
        refused (2) when one was not, or the parts are not one whole run (audit_environments.parts_problems). A whole run that was
        launched again after a void one is joined here too, as its one --part"""
from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess
import sys
from typing import Any, Callable, Dict, List

ROOT = pathlib.Path(__file__).resolve().parents[1]
SLICES = ROOT / "docs" / "AUDIT_SLICES.json"
CONFIGURATIONS = ("floor", "local_model")
#  W2805 (V05, merged round G02; P13.5 gate A) - the joined record's end marker, written LAST by record(): a record cut
#  short has none (it marks a whole join, not who wrote it), and gate A (scripts/audit_gates.py) refuses it
END_MARKER = "w2805: the joined run record ends here"
_COMMIT = re.compile(r"^[0-9a-f]{40}$")
#  the repository is the one the tree is in, whatever a caller's environment points git at
_GIT_ENV_DROPPED = ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE")


def in_repository(commit: str, root: pathlib.Path = ROOT) -> bool:
    """Whether this repository holds the commit."""
    env = {k: v for k, v in os.environ.items() if k not in _GIT_ENV_DROPPED}
    out = subprocess.run(["git", "cat-file", "-e", f"{commit}^{{commit}}"], cwd=root, env=env, capture_output=True,
                         text=True)
    return out.returncode == 0


def declared_slices(doc: dict) -> List[str]:
    """The ids of the slices the census is partitioned into."""
    return [str(s["id"]) for s in (doc.get("slices") or [])]


def _exercised(result: dict) -> int:
    se = result.get("surfaces_exercised")
    if not isinstance(se, dict):
        return 0
    return len(se.get("routes") or []) + len(se.get("files") or [])


def _short(value) -> str:
    return str(value)[:12] if value else repr(value)


def reasons(run: dict, declared: List[str], ledger_commit: str,
            known: Callable[[str], bool] = in_repository) -> List[str]:
    """Every reason the audit is not complete. Empty means complete."""
    out: List[str] = []
    commit = run.get("measured_commit")
    #  (5) the measured commit is reported, is this repository's, and is the one the ledger names
    if not (isinstance(commit, str) and _COMMIT.match(commit)):
        out.append(f"the run does not report the commit it measured as a full commit id (it says {commit!r})")
        commit = None
    elif not known(commit):
        out.append(f"the run measured {commit[:12]}, which is not a commit in this repository")
    if commit and ledger_commit != commit:
        out.append(f"the ledger names {_short(ledger_commit)} and the run measured {commit[:12]}")
    #  (7) both configurations ran, or the one that did not says why
    configs = run.get("configurations") if isinstance(run.get("configurations"), dict) else {}
    for name in sorted(set(configs) - set(CONFIGURATIONS)):
        out.append(f"the run names a configuration that is neither the floor nor the local model: {name}")
    for name in CONFIGURATIONS:
        conf = configs.get(name)
        if not isinstance(conf, dict):
            out.append(f"the {name} configuration is not in the run, and nothing says why")
            continue
        if conf.get("ran") is not True:
            why = conf.get("why_not")
            if not (isinstance(why, str) and why.strip()):
                out.append(f"the {name} configuration did not run, and it does not say why")
            continue
        by_slice: Dict[str, List[dict]] = {}
        for r in conf.get("slices") or []:
            if isinstance(r, dict):
                by_slice.setdefault(str(r.get("region")), []).append(r)
        #  (4) every declared slice has exactly one result, which completed and examined something
        for sid in declared:
            got = by_slice.get(sid, [])
            if not got:
                out.append(f"{name}: slice {sid} has no result, and a slice the run did not return is a failed one")
                continue
            if len(got) > 1:
                out.append(f"{name}: slice {sid} has {len(got)} results, and which one counts is not said")
                continue
            r = got[0]
            if r.get("status") != "ok":
                out.append(f"{name}: slice {sid} did not complete (status {r.get('status')!r}: "
                           f"{str(r.get('error') or 'no error was given')[:200]})")
                continue
            if _exercised(r) == 0:
                out.append(f"{name}: slice {sid} examined nothing: it lists no route or page it exercised")
            #  G210: an assessor who wrote no check of any surface did not do the work, whatever the slice says of itself
            for who, checks in sorted(r["checks"].items()) if isinstance(r.get("checks"), dict) else []:
                if not checks:
                    out.append(f"{name}: slice {sid}: assessor {who} wrote no check of any surface")
            #  (3) no region is capped
            cap = r.get("hit_the_cap")
            if cap is True:
                out.append(f"{name}: slice {sid} stopped at a cap")
            elif cap is not False:
                out.append(f"{name}: slice {sid} does not say whether it stopped at a cap")
            unlisted = r.get("unlisted_findings")
            if isinstance(unlisted, bool) or not isinstance(unlisted, int):
                out.append(f"{name}: slice {sid} does not say how many findings it left unlisted")
            elif unlisted:
                out.append(f"{name}: slice {sid} left {unlisted} finding(s) unlisted")
            #  (5) every slice measured the run's commit
            if commit and r.get("measured_commit") != commit:
                out.append(f"{name}: slice {sid} measured {_short(r.get('measured_commit'))}, not the run's "
                           f"{commit[:12]}")
        for sid in sorted(set(by_slice) - set(declared)):
            out.append(f"{name}: there is a result for {sid}, which is not a declared slice")
    _environments()                                          # the repository on the path
    from scripts.audit_calibration import arabic_in
    if arabic_in(run):
        out.append("the run record holds Arabic script, and a run record never does")
    #  G120 (P18.13 clause 1) - a counted record is taken on environment B, and one rooted in a working tree is refused
    #  (an uncounted run is judged by the reasons above alone, and gate D counts nothing not marked counted)
    if run.get("counted") is True or any(isinstance(c, dict) and c.get("counted") is True for c in configs.values()):
        out += _environments().run_problems(run)
    return out


def not_reached(result: dict) -> Dict[str, List[str]]:
    """G210 - {assessor: the surfaces its written checks say it could not reach}."""
    checks = result.get("checks") if isinstance(result.get("checks"), dict) else {}
    said = {who: [str(c.get("surface")) for c in cs or [] if isinstance(c, dict) and str(c.get("not_reached") or "").strip()]
            for who, cs in sorted(checks.items())}
    return {who: at for who, at in said.items() if at}


def unwritten(run: dict) -> List[str]:
    """G210 - the surfaces an assessor wrote no check for, and those it says it could not reach, a line for each assessor of a slice that
    has one. Said, and refusing nothing."""
    configs = run.get("configurations") if isinstance(run.get("configurations"), dict) else {}
    return [f"{name}: slice {r.get('region')}: assessor {who} wrote no check of {len(gone)} surface(s): {', '.join(map(str, gone))}"
            for name, c in sorted(configs.items()) if isinstance(c, dict)
            for r in c.get("slices") or [] if isinstance(r, dict) and isinstance(r.get("checks_missing"), dict)
            for who, gone in sorted(r["checks_missing"].items()) if gone] + [
                f"{name}: slice {r.get('region')}: assessor {who} could not reach {len(at)} surface(s): {', '.join(at)}"
                for name, c in sorted(configs.items()) if isinstance(c, dict)
                for r in c.get("slices") or [] if isinstance(r, dict) for who, at in not_reached(r).items()]


def _environments():
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from scripts import audit_environments
    return audit_environments


def record(runs: List[dict], not_run: Dict[str, str],
           environments: Dict[str, dict] | None = None, auditors: Dict[str, dict] | None = None) -> Dict[str, Any]:
    """W977 - the run record, from each configuration's workflow record and the reason any other did not run.
    G120: `environments` holds each configuration's measured environment (scripts/audit_environments.py), kept with it.
    Raises ValueError with the sentence when they cannot be one record."""
    if not runs:
        raise ValueError("examined nothing - no configuration's record was given, so there is no run to record")
    by: Dict[str, dict] = {}
    for r in runs:
        name = r.get("configuration") if isinstance(r, dict) else None
        if name not in CONFIGURATIONS:
            raise ValueError(f"a record names {name!r}, which is neither the floor nor the local model")
        if name in by:
            raise ValueError(f"two records are of the {name} configuration, and which one counts is not said")
        if r.get("calibration"):
            raise ValueError(f"the {name} record is a calibration run ({r.get('calibration')}): a calibration is "
                             "never counted as an audit run (W1790)")
        by[name] = r
    commits = sorted({str(r.get("measured_commit")) for r in by.values()})
    if len(commits) != 1:
        raise ValueError(f"the configurations measured different commits ({', '.join(c[:12] for c in commits)}): "
                         "one run record measures one commit")
    configurations: Dict[str, Any] = {n: {"ran": True, "slices": r.get("slices") or []} for n, r in by.items()}
    for name, why in not_run.items():
        if name not in CONFIGURATIONS:
            raise ValueError(f"{name!r} is neither the floor nor the local model")
        if name in by:
            raise ValueError(f"the {name} configuration is given as run and as not run")
        configurations[name] = {"ran": False, "why_not": why}
    joined: Dict[str, Any] = {"measured_commit": commits[0], "configurations": configurations}
    #  W1790 (M20) - whether each configuration's run was counted, and at which instrument digest, kept for the check
    #  python scripts/audit_calibration.py check-run makes; a record from before W1790 carries neither and is joined
    for n, r in by.items():
        if "counted" in r or "instrument_digest" in r:
            configurations[n].update(counted=r.get("counted") is True, instrument_digest=r.get("instrument_digest"))
        #  W2801 (V02) - and its sealed fingerprint (scripts/audit_calibration.py seal): its run id, its agents' slot
        #  labels and keyed tags, and the correlation it states, for check-run and gate D
        for k in ("run_id", "fingerprint", "agents", "correlation", "arabic_left_out"):
            if k in r:
                configurations[n][k] = r[k]
    #  G120 (P18.13 clause 1) - the environment each configuration was taken on; a counted one in a working tree is no
    #  record at all (one that states none is joined, and reasons() above says it is not on environment B)
    for n, st in (environments or {}).items():
        if n not in by:
            raise ValueError(f"an environment is stated for the {n} configuration, whose record was not given")
        if isinstance(st, dict) and "part" in st:            # G207
            raise ValueError(f"the {n} record is of one part of a run: parts are joined by python scripts/audit_completeness.py parts")
        configurations[n]["environment"] = st
    for n, scan in (auditors or {}).items():
        if n not in by:
            raise ValueError(f"an auditors' scan is given for the {n} configuration, whose record was not given")
        configurations[n]["auditors"] = scan                  # G120b: digests and counts only
    for n, r in by.items():
        if r.get("counted") is True and _environments().rooted_in_worktree(r, configurations[n]):
            raise ValueError(f"the {n} record is rooted in a working tree (environment A), and a counted record is "
                             "taken on environment B only (docs/assurance/ENVIRONMENTS.json)")
    #  W2801 - the run-record writer refuses a model id: a tracked record holds slot labels and keyed tags only
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from scripts.audit_calibration import arabic_in, model_ids_in
    if arabic_in(joined):                                    # G210: seal leaves it out, and nothing may put it back
        raise ValueError("a record holds Arabic script, and a run record never does: seal each configuration's record first")
    if model_ids_in(joined):
        raise ValueError("a record names a model, and a run record holds only opaque slot labels and keyed model "
                         "tags: seal each configuration's record first (python scripts/audit_calibration.py seal)")
    joined["end_marker"] = END_MARKER                         # W2805 - last, so a record cut short has none
    return joined


def numbered(joined: Dict[str, Any], key: Any = None) -> Dict[str, Any]:
    """G207 - a joined record of runs in one piece, each numbered launch with what else the launcher's ledger holds; ValueError for one
    that was declared void. One made before the launches were numbered stays as it is."""
    _environments()                                          # the repository on the path
    from scripts import audit_auditors as aa
    for n, cfg in joined["configurations"].items():
        st = cfg.get("environment")
        if isinstance(st, dict) and "launch_number" in st:
            with aa.ledger(key or aa.key_path()) as (rows, _add):
                if st.get("launch_id") in aa.voided(rows):
                    raise ValueError(f"the {n} launch was declared void, and is never taken back")
                cfg["launches"] = aa.launches(rows, joined["measured_commit"], key or aa.key_path())
    return joined


def parts(given: List[tuple], not_run: Dict[str, str], slices: dict, key: Any) -> Dict[str, Any]:
    """G207 - the run record of configurations run in parts. `given`: each part's (sealed record, statement, scan); `slices`: the
    slices file every part was cut from; `key`: the launcher's, whose ledger says which counted launches there were. ValueError
    with each reason when they are not one whole run. What is shared is written once; what is a launch's own stays with its part."""
    from scripts import audit_auditors as aa
    if not given:
        raise ValueError("examined nothing - no part was given")
    if [str(s.get("id")) for s in slices.get("slices") or []] != declared_slices(json.loads(SLICES.read_text(encoding="utf-8"))):
        raise ValueError("--slices is not every declared slice in its order (docs/AUDIT_SLICES.json)")
    by: Dict[str, List[tuple]] = {}
    for r, st, scan in given:
        p = st.get("part") if isinstance(st, dict) else None
        whole = isinstance(st, dict) and "part" not in st and "launch_number" in st
        if not isinstance(r, dict) or r.get("counted") is not True or not isinstance(r.get("slices"), list) or aa.sealed_problem(
                st, aa.STATEMENT) or not (whole or isinstance(p, dict)):
            raise ValueError("each --part is a counted launch of one part: its sealed record, its statement and its scan")
        if not whole and p.get("slices_sha256") != aa.digest(slices) or not whole and p.get("given_sha256") != aa.digest(
                {**slices, "slices": aa.share(slices["slices"], p["of"])[p["part"] - 1]}):
            raise ValueError(f"{aa.part_name(p)} was not given the slices this file gives it")
        by.setdefault(str(r.get("configuration")), []).append((r, st, scan))
    merged, own = [], {}
    with aa.ledger(key) as (rows, _add):
        void = aa.voided(rows)
        for name, held in by.items():
            held.sort(key=lambda x: (x[1].get("part") or {"part": 0})["part"])
            first = held[0][0]
            for k in ("measured_commit", "instrument_digest", "fingerprint", "agents", "correlation", "calibration"):
                if any(r.get(k) != first.get(k) for r, _st, _scan in held):
                    raise ValueError(f"the {name} parts do not share one {k}")
            ids = {st.get("launch_id") for _r, st, _scan in held}
            made = aa.launched(rows, first.get("measured_commit"), name)
            if not ids <= {m["launch_id"] for m in made} or ids & set(void):
                raise ValueError(f"a {name} part's launch is not in the launcher's ledger for this commit, or was declared void")
            if not ids <= {r.get("ended") for r in rows if r.get("left")}:
                raise ValueError(f"a {name} part's session was not seen to end with a whole record, so it never counts")
            left = [m for m in made if m["launch_id"] not in ids]
            loose = [f"number {m['launch_number']} ({aa.part_name(m.get('part'))})" for m in left if m["launch_id"] not in void]
            if loose:
                raise ValueError(f"counted launch {', '.join(loose)} is neither given nor void: give it, or, if it broke off, declare it "
                                 "void (python scripts/audit_auditors.py void its folder)")
            own[name] = {"parts": [{"run_id": r.get("run_id"), "slices": [str(s.get("region")) for s in r.get("slices") or []],
                                    "environment": st, "auditors": scan,
                                    **({"arabic_left_out": r["arabic_left_out"]} if "arabic_left_out" in r else {})} for r, st, scan in held],
                         "void": [void[m["launch_id"]] for m in left],
                         "launches": aa.launches(rows, first.get("measured_commit"), key)}
            left = sum(r.get("arabic_left_out") or 0 for r, _st, _scan in held)          # G210: every part's
            merged.append({**{k: v for k, v in first.items() if k not in ("run_id", "arabic_left_out")},
                           **({"arabic_left_out": left} if left else {}), "slices": [s for r, _st, _scan in held for s in r["slices"]]})
    joined = record(merged, not_run)
    for name, x in own.items():
        joined["configurations"][name].update(x)
    from scripts.audit_calibration import model_ids_in
    bad = _environments().run_problems(joined) + (["a part names a model"] if model_ids_in(joined) else [])
    if bad:
        raise ValueError("; ".join(bad))
    return joined


def _parts_main(argv: List[str]) -> int:
    given, not_run, slices, i = [], {}, None, 0
    try:
        _environments()                                      # the repository on the path
        from scripts.audit_auditors import key_path, read
        while i < len(argv):
            if argv[i] == "--part" and i + 3 < len(argv):
                given.append(tuple(read(f) for f in argv[i + 1:i + 4]))
                i += 4
            elif argv[i] == "--not-run" and i + 2 < len(argv):
                not_run[argv[i + 1]] = argv[i + 2]
                i += 3
            elif argv[i] == "--slices" and i + 1 < len(argv):
                slices = read(argv[i + 1])
                i += 2
            else:
                raise ValueError(f"{argv[i]} is not read: --slices FILE, --part SEALED STATEMENT SCAN, --not-run CONFIGURATION WHY")
        if not isinstance(slices, dict):
            raise ValueError("--slices names the slices file the parts were cut from")
        joined = parts(given, not_run, slices, key_path())
    except Exception as e:                                   # noqa: BLE001 - said, never written as a record
        print(f"REFUSING: no run record is written ({type(e).__name__}: {e}).", file=sys.stderr)
        return 2
    print(json.dumps(joined, indent=1, ensure_ascii=False))
    return 0


def _record_main(argv: List[str]) -> int:
    files, not_run, envs, scans, i = [], {}, {}, {}, 0
    while i < len(argv):
        if argv[i] == "--not-run" and i + 2 < len(argv):
            not_run[argv[i + 1]] = argv[i + 2]
            i += 3
        elif argv[i] == "--environment" and i + 2 < len(argv):
            envs[argv[i + 1]] = argv[i + 2]
            i += 3
        elif argv[i] == "--auditors" and i + 2 < len(argv):
            scans[argv[i + 1]] = argv[i + 2]
            i += 3
        else:
            files.append(argv[i])
            i += 1
    try:
        runs = [json.loads(pathlib.Path(f).read_text(encoding="utf-8")) for f in files]
        joined = record(runs, not_run, *({n: json.loads(pathlib.Path(f).read_text(encoding="utf-8"))
                                          for n, f in given.items()} for given in (envs, scans)))
        joined = numbered(joined)
    except Exception as e:                                   # noqa: BLE001 - said, never written as a record
        print(f"REFUSING: no run record is written ({type(e).__name__}: {e}).", file=sys.stderr)
        return 2
    print(json.dumps(joined, indent=1, ensure_ascii=False))
    return 0


def main(argv: List[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "record":
        return _record_main(argv[1:])
    if argv and argv[0] == "parts":
        return _parts_main(argv[1:])
    if len(argv) != 2:
        print("usage: python scripts/audit_completeness.py <run.json> <commit the ledger names>")
        return 2
    try:
        run = json.loads(pathlib.Path(argv[0]).read_text(encoding="utf-8"))
        if not isinstance(run, dict):
            raise ValueError("the run record is not an object")
        declared = declared_slices(json.loads(SLICES.read_text(encoding="utf-8")))
    except Exception as e:                                   # noqa: BLE001 - said, never read as a verdict
        print(f"REFUSING: the run record or the declared slices could not be read ({type(e).__name__}: {e}). "
              "That is not a verdict.")
        return 2
    configs = run.get("configurations") if isinstance(run.get("configurations"), dict) else {}
    ran = sorted(n for n, c in configs.items() if isinstance(c, dict) and c.get("ran") is True and c.get("slices"))
    if not declared or not ran:
        print("REFUSING: examined nothing - " + ("no slice is declared" if not declared else
                                                 "no configuration ran a slice")
              + ", so there is no audit to call complete or incomplete. That is not a verdict.")
        return 2
    for r in unwritten(run):
        _say(f"  note: {r}")
    found = reasons(run, declared, argv[1].strip())
    if found:
        for r in found:
            print(f"  {r}")
        print(f"INCOMPLETE - {len(found)} reason(s). The final audit is not complete until each one is answered.")
        return 1
    said = state(run, declared)
    _say(said["sentence"])
    return 0 if said["state"] == COMPLETE else 3


#  W2801 (V02; P13.1, P13.5 (6); the design's acceptance test 7, "a skipped configuration is never qualified") - THE
#  FLOOR-ONLY STATE. A run complete in one configuration, the other not run (and saying why), was printed COMPLETE with
#  the skip as a trailing clause, and exited 0 like a run of both. It is its own state now, with its own exit code (3):
#  "COMPLETE FOR floor ONLY - local_model NOT QUALIFIED (not run: <why>)". Nothing reads it as complete.
COMPLETE = "complete"
COMPLETE_FOR_ONE_ONLY = "complete_for_one_configuration_only"


def state(run: dict, declared: List[str]) -> Dict[str, Any]:
    """The state of a run that has no reason to be incomplete: COMPLETE when every configuration ran, else
    COMPLETE_FOR_ONE_ONLY, naming the one that ran and, for each that did not, NOT QUALIFIED with its reason."""
    configs = run.get("configurations") if isinstance(run.get("configurations"), dict) else {}
    ran = [n for n in CONFIGURATIONS if isinstance(configs.get(n), dict) and configs[n].get("ran") is True]
    skipped = {n: str((configs.get(n) or {}).get("why_not") or "").strip() for n in CONFIGURATIONS if n not in ran}
    at = (f"{len(declared)} slice(s) in {' and '.join(ran)}, none capped, failed or empty, all measured at "
          f"{str(run.get('measured_commit'))[:12]}")
    if not skipped:
        return {"state": COMPLETE, "ran": ran, "not_qualified": {}, "sentence": f"COMPLETE - {at}"}
    head = (f"COMPLETE FOR {' and '.join(ran)} ONLY \u2014 " +
            "; ".join(f"{n} NOT QUALIFIED (not run: {why})" for n, why in skipped.items()))
    return {"state": COMPLETE_FOR_ONE_ONLY, "ran": ran, "not_qualified": skipped, "sentence": f"{head}. {at}"}


def _say(text: str) -> None:
    """print, and on a console that cannot show a character (a Windows code page), the same with it replaced."""
    try:
        print(text)
    except UnicodeEncodeError:
        print(text.encode("ascii", "replace").decode("ascii"))


if __name__ == "__main__":
    sys.exit(main())
