"""W2503, W2504 (O02, P12.4, P12.5; merged round G09) - THE LAB'S RECORDS: the one experiment register, digests, the
data root's digest, the kept runs and the comparison.

THE ONE EXPERIMENT REGISTER (integration I13) is docs/LAB_EXPERIMENTS.json: versioned and digested (its `digest` is
sha256 over RFC 8785 JSON of its `experiments`). OS-02a's, BM-21's and O05's scenario rows are rows of it, with a
`kind`, never a second register. A definition names its drive (agentic_core/lab/drives.py) and its verifier
(agentic_core/lab/verifiers.py), each with the digest of its source: a run whose function differs from the
definition's digest is refused.

RUNS are kept under the data root (data/lab/runs/<run_id>.json, one file each, written under the OS file lock); the
calibration record of E1 is kept in the tree under docs/lab_runs/ (synthetic, no person's data). A reader sees only
records whose owner is their own account; the Owner's own experiments (owner "the Owner") are an administrator's.

THE COMPARISON (P12.5) reads records and runs nothing: per arm each criterion's value with its units, each hard
constraint met / unmet / not assessed, and the non-dominated set over the objectives among arms that meet every hard
constraint. No weighted total is computed. With no candidate dominating the baseline the answer is "keep the
incumbent". A criterion not measured in an arm is "not assessed", and that arm is in no dominance relation on it.

W3005 (OS-02a, P15.8; merged round G20) - LEAD ARMS. An experiment may name `lead_id` (the capability lead its
candidate arm is: a slot or a lead id) and `incumbent_ref` (what its baseline is: the incumbent's id, or "floor"); the
comparison reads them with no change to its rules. A definition, or an arm's measures, holding a key named score,
weight, total, rank or rating (agentic_core/capability_lifecycle.py score_like) is REFUSED, whole: no weighted total,
score or rank is computed, stored or shown (a planted field is refused, never ignored)."""
from __future__ import annotations

import hashlib
import inspect
import json
import os
import pathlib
import re
from typing import Any, Dict, Iterable, List, Optional

ROOT = pathlib.Path(__file__).resolve().parents[2]
REGISTER = ROOT / "docs" / "LAB_EXPERIMENTS.json"
TRACKED_RUNS = ROOT / "docs" / "lab_runs"
OWNER = "the Owner"
KEEP_INCUMBENT = "keep the incumbent"
NOT_ASSESSED = "not assessed"
RUN_ID = re.compile(r"^lab-[A-Za-z0-9_-]{1,80}$")


class Refused(ValueError):
    """Nothing was run, written or read."""


def jcs(value: Any) -> str:
    from agentic_core.api.instrument_cell import jcs as _jcs
    return _jcs(value)


def digest_of(value: Any) -> str:
    return hashlib.sha256(jcs(value).encode("utf-8")).hexdigest()


def source_digest(fn) -> str:
    """sha256 of a function's own source text (its newlines read as LF, so a Windows checkout digests the same)."""
    return hashlib.sha256(inspect.getsource(fn).replace("\r\n", "\n").encode("utf-8")).hexdigest()


def load_register(path: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """The register read whole, its digest checked; refused otherwise."""
    p = pathlib.Path(path or REGISTER)
    try:
        doc = json.loads(p.read_bytes().decode("utf-8"))
    except (OSError, ValueError) as e:
        raise Refused(f"the experiment register could not be read whole ({e.__class__.__name__})") from None
    if not isinstance(doc, dict) or not isinstance(doc.get("experiments"), list):
        raise Refused("the experiment register holds no list of experiments")
    if doc.get("digest") != digest_of(doc["experiments"]):
        raise Refused("the experiment register's digest differs from its experiments: it was changed without "
                      "re-digesting, so nothing is run from it")
    ids = [e.get("id") for e in doc["experiments"]]
    if len(ids) != len(set(ids)):
        raise Refused("the experiment register holds an id twice")
    for e in doc["experiments"]:
        check_definition(e)
    return doc


LEAD_REF = re.compile(r"^(?:lead_[a-z0-9_\-]{1,72}|floor)$")


def scored_keys(value: Any, path: str = "") -> List[str]:
    """W3005 (P15.8 ACCEPT 1) - every key named score, weight, total, rank or rating, anywhere in value (the one test,
    capability_lifecycle.score_like). The comparison's own answer field weighted_total (None, said) is not read here."""
    from agentic_core.capability_lifecycle import score_like
    out: List[str] = []
    if isinstance(value, dict):
        for k, v in value.items():
            here = f"{path}.{k}" if path else str(k)
            if score_like(str(k)):
                out.append(here)
            out += scored_keys(v, here)
    elif isinstance(value, list):
        for i, v in enumerate(value):
            out += scored_keys(v, f"{path}[{i}]")
    return out


def check_definition(defn: Dict[str, Any]) -> None:
    """W3005 - refuse a definition that holds a score-like key, or a lead arm without its incumbent."""
    if not isinstance(defn, dict):
        raise Refused("an experiment's definition is an object")
    bad = scored_keys(defn)
    if bad:
        raise Refused(f"the experiment {defn.get('id')!r} holds {', '.join(bad[:4])}: no weighted total, score or rank "
                      "is computed, stored or shown (P12.5 clause 2, P15.8), so nothing is run from it")
    if "lead_id" in defn or "incumbent_ref" in defn:
        if not (isinstance(defn.get("lead_id"), str) and LEAD_REF.match(defn["lead_id"])
                and isinstance(defn.get("incumbent_ref"), str) and LEAD_REF.match(defn["incumbent_ref"])):
            raise Refused(f"the experiment {defn.get('id')!r} names a lead arm: lead_id and incumbent_ref are each a "
                          "lead's id or slot (lead_...), or the incumbent \"floor\"")


def experiment(exp_id: str, path: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    for e in load_register(path)["experiments"]:
        if e.get("id") == exp_id:
            return e
    raise Refused(f"no experiment {exp_id!r} is in the register")


def check_functions(defn: Dict[str, Any]) -> None:
    """Refuse a definition whose drive or verifier source differs from the digest it names."""
    from agentic_core.lab import drives, verifiers
    for kind, mod, table in (("drive", drives, drives.DRIVES), ("verifier", verifiers, verifiers.VERIFIERS)):
        spec = defn.get(kind) or {}
        fn = table.get(spec.get("name"))
        if fn is None:
            raise Refused(f"the {kind} {spec.get('name')!r} is not a named function in {mod.__name__}")
        if source_digest(fn) != spec.get("digest"):
            raise Refused(f"the {kind} {spec.get('name')}'s source differs from the digest the definition names: "
                          "nothing was run")


# ── the real data root's digest ───────────────────────────────────────────────────────────────────────────────
def data_root_digest(root: Optional[os.PathLike] = None) -> Dict[str, Any]:
    """The set of store files under the data root, each by size and sha256, digested. Read only."""
    if root is None:
        from agentic_core import store_paths
        root = store_paths.DATA_DIR
    base = pathlib.Path(root)
    rows: List[List[Any]] = []
    if base.is_dir():
        for dirpath, dirnames, files in os.walk(base):
            dirnames.sort()
            for f in sorted(files):
                p = pathlib.Path(dirpath) / f
                try:
                    data = p.read_bytes()
                except OSError:
                    rows.append([p.relative_to(base).as_posix(), None, "unreadable"])
                    continue
                rows.append([p.relative_to(base).as_posix(), len(data), hashlib.sha256(data).hexdigest()])
    return {"files": len(rows), "digest": digest_of(rows)}


# ── runs ──────────────────────────────────────────────────────────────────────────────────────────────────────
def runs_dir() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path("lab", "runs"))


def write_run(record: Dict[str, Any]) -> pathlib.Path:
    from agentic_core.config import atomic_write_json, store_lock
    from agentic_core.runs_manifest import defects
    rid = str(record.get("run_id") or "")
    if not RUN_ID.match(rid):
        raise Refused("a run id is lab-<letters, digits, _ or ->")
    bad = defects(record)
    if bad:
        raise Refused("the run record is not whole: " + "; ".join(bad[:5]))
    #  G98 (P17.34 clause 2) - no run is kept with a score-like measure, whoever computed it
    scored = scored_keys([(a or {}).get("measures") for a in (record.get("arms") or {}).values()]
                         + [[t.get("measures"), t.get("data")] for t in record.get("trials") or []])
    if scored:
        raise Refused(f"the run record holds {', '.join(scored[:4])}: no weighted total, score or rank is kept")
    d = runs_dir()
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{rid}.json"
    with store_lock(p):
        if p.exists():
            raise Refused(f"a run {rid} is already kept: a run is never rewritten")
        atomic_write_json(p, record)
    return p


def _read(paths: Iterable[pathlib.Path]) -> List[Dict[str, Any]]:
    out = []
    for p in sorted(paths):
        try:
            doc = json.loads(p.read_bytes().decode("utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(doc, dict) and doc.get("run_id"):
            out.append(doc)
    return out


def all_runs() -> List[Dict[str, Any]]:
    d = runs_dir()
    kept = _read(d.glob("*.json")) if d.is_dir() else []
    tracked = _read(TRACKED_RUNS.glob("*.json")) if TRACKED_RUNS.is_dir() else []
    return tracked + kept


def may_read(user: Optional[Dict[str, Any]], record: Dict[str, Any]) -> bool:
    """A run's reader: its owner by account id, or an administrator. The Owner's own runs are an administrator's.
    With sign-in off there is one person, the Owner, who reads them."""
    from agentic_core.auth.core import auth_enabled
    if not auth_enabled():
        return True
    if not isinstance(user, dict):
        return False
    if user.get("role") == "admin":
        return True
    from agentic_core.auth import owner_ids
    owner = record.get("owner")
    return bool(owner) and owner != OWNER and owner == owner_ids.account_id_of(user)


def runs_for(user: Optional[Dict[str, Any]], experiment_id: Optional[str] = None) -> List[Dict[str, Any]]:
    return [r for r in all_runs() if may_read(user, r)
            and (experiment_id is None or r.get("experiment") == experiment_id)]


# ── summaries and the comparison ──────────────────────────────────────────────────────────────────────────────
def arm_summary(trials: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Per arm: every outcome counted with its denominator, and an interval from science/stats.py or why not."""
    counts = {o: 0 for o in ("pass", "fail", "error", "timeout", "stopped", "not run")}
    for t in trials:
        counts[t.get("outcome")] = counts.get(t.get("outcome"), 0) + 1
    ran = counts["pass"] + counts["fail"]
    out: Dict[str, Any] = {"trials": len(trials), "counts": counts, "passing": counts["pass"],
                           "denominator": ran, "denominator_basis": "trials that reached a verdict (pass or fail)"}
    if ran == 0:
        out["interval"] = "not computed: no trial reached a verdict"
        return out
    try:
        from agentic_core.science import stats
        r = stats.proportion(counts["pass"], ran)
        out["interval"] = {**r["interval"], "method": r.get("method", "proportion_wilson")}
    except Exception as e:                                  # noqa: BLE001 - said, never substituted
        out["interval"] = f"not computed: science/stats.py could not compute it ({e.__class__.__name__})"
    return out


def _value(arm: Dict[str, Any], criterion: str) -> Optional[float]:
    v = (arm.get("measures") or {}).get(criterion)
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _met(c: Dict[str, Any], v: Optional[float]) -> str:
    if v is None:
        return NOT_ASSESSED
    if "at_most" in c:
        return "met" if v <= float(c["at_most"]) else "unmet"
    if "at_least" in c:
        return "met" if v >= float(c["at_least"]) else "unmet"
    return NOT_ASSESSED


def _dominates(a: Dict[str, Any], b: Dict[str, Any], objectives: List[Dict[str, Any]]) -> bool:
    """a dominates b: assessed on every objective in both, no worse on any and better on one. An objective not
    assessed in either arm puts them in no dominance relation."""
    better = False
    for o in objectives:
        va, vb = _value(a, o["name"]), _value(b, o["name"])
        if va is None or vb is None:
            return False
        if o.get("direction") == "minimise":
            va, vb = -va, -vb
        if va < vb:
            return False
        if va > vb:
            better = True
    return better


def compare(defn: Dict[str, Any], arms: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """arms: {arm_name: {measures: {criterion: number}}} with "baseline" among them. Reads; runs nothing."""
    check_definition(defn)
    bad = scored_keys({n: (a or {}).get("measures") for n, a in arms.items()})
    if bad:
        raise Refused(f"an arm's measures hold {', '.join(bad[:4])}: no weighted total, score or rank is compared")
    crit = defn.get("criteria") or {}
    hard, objectives = list(crit.get("hard") or []), list(crit.get("objectives") or [])
    rows: Dict[str, Any] = {}
    for name, arm in arms.items():
        rows[name] = {
            "values": {c["name"]: ({"value": _value(arm, c["name"]), "units": c.get("units")}
                                   if _value(arm, c["name"]) is not None else {"value": NOT_ASSESSED,
                                                                               "units": c.get("units")})
                       for c in hard + objectives},
            "hard": {c["name"]: _met(c, _value(arm, c["name"])) for c in hard}}
        rows[name]["meets_every_hard"] = all(v == "met" for v in rows[name]["hard"].values())
    eligible = [n for n in arms if rows[n]["meets_every_hard"]]
    front = [n for n in eligible if not any(_dominates(arms[m], arms[n], objectives) for m in eligible if m != n)]
    base = "baseline"
    beaten = [n for n in eligible if n != base and base in arms and _dominates(arms[n], arms[base], objectives)]
    return {"experiment": defn.get("id"), "lead_id": defn.get("lead_id"), "incumbent_ref": defn.get("incumbent_ref"),
            "arms": rows, "non_dominated": sorted(front),
            "dominating_the_baseline": sorted(beaten),
            "verdict": (KEEP_INCUMBENT if not beaten else "a candidate dominates the baseline: "
                        + ", ".join(sorted(beaten)) + " (a person decides; nothing is adopted here)"),
            "weighted_total": None,
            "weighted_total_basis": "none is computed: the criteria are compared one by one (P12.5 clause 2)"}


def arms_of(records: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """The latest record's arms, each with its measures (the arm's own figures, said by the run)."""
    if not records:
        return {}
    rec = sorted(records, key=lambda r: str(r.get("ended_at") or ""))[-1]
    return {name: {"measures": dict((a or {}).get("measures") or {})} for name, a in (rec.get("arms") or {}).items()}
