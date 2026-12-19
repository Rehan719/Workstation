"""W2318 (merged round G15; P10.20 clauses 1-4) - EVERY COMPUTATION HAS A MANIFEST AND AN ENVELOPE; A RERUN IS COMPARED,
AND A RERUN IS NOT A REPLICATION.

A RUN is one declared model run (agentic_core/science/model.py, P10.19) or one declared statistics method
(agentic_core/science/stats.py, P10.18), kept in the caller's own Science store (the evidence file of their account id,
agentic_core/science/evidence.py: its own map "runs", in the scope it was made in, erased with the file). Its MANIFEST
(runs_manifest.SCIENCE_FIELDS, beside the lab's fields, never a second manifest): the question, the data's digests, the
code revision (git describe, read once per process), the dependency lock digest (the sha256 of requirements.txt) and
the libraries' versions the child reported, the environment (Python and platform), the parameters with their units,
the assumptions, the solver and its settings, the seed, the start and end, the resources used (wall time, and the peak
memory the child process measured of itself), the outputs' digest, the uncertainty, the validation reference, the
envelope and the outcome with why.

THE SCREEN FIRST. The words of a run (the question, a model's names and sources, a statistics run's column names) pass
the hazardous-research screen (agentic_core/science/hazard.py) before anything starts: held while the screen is not
configured (it FAILS CLOSED), refused when it refuses, and nothing is run or kept either way.

THE ENVELOPE (docs/SCIENCE_ENVELOPES.json). A run is computed in a contained child process (agentic_core/sandbox/
contain.py: an argv list, an environment built from nothing, CPU and address-space limits on POSIX, a wall-time timeout)
under the sandbox's block with the network none, as the lab's worker children are (review 1, G15: the first child ran
with no block, so it could read the live tree, write outside its folder and reach the loopback): the audit hook of
agentic_core/sandbox/sitecustomize_block.py first on PYTHONPATH, the live tree, the data root and the real home denied
(every path by its real path, so neither ".." nor a link leaves the folder), writes only in the run's own work folder,
every connection, bind and lookup refused. The child reads the package's code through a folder of this process (a link
to agentic_core/, never the tree's root, so no .env or store beside it) and the benchmark table, nothing else of the
tree, and it refuses to compute unless it finds the block loaded with the network none. It runs no code of a person or
a request: only model.py's fold over an accepted grammar or one of stats.py's named methods. Under its profile: "inline" in the request, or "long", queued as the job kind science_compute (organism/jobs.py, its
switch the Owner's and off by default), cancellable. Admission is the work budget's (jobs.admit("science_compute")): a
budget that does not admit the work refuses it. A run past a limit is STOPPED and says which limit. CPU only.

RERUN (rerun): the same request computed again and compared field by field ("identical", or "differs: <fields>"),
labelled RERUN_SAID: a rerun on this platform is not an independent replication, and nothing here says otherwise.
"""
from __future__ import annotations

import copy
import datetime
import hashlib
import json
import os
import pathlib
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from typing import Any, Callable, Dict, List, Optional

from agentic_core import runs_manifest

ROOT = pathlib.Path(__file__).resolve().parents[2]
ENVELOPES = ROOT / "docs" / "SCIENCE_ENVELOPES.json"
LOCK = ROOT / "requirements.txt"
KINDS = ("model", "stats", "engine")     # G40 (W3014, P15.16): "engine", a named case of an engine pack
PROFILES = ("inline", "long")
JOB_KIND = "science_compute"
RERUN_SAID = "rerun on this platform; not an independent replication"
COMPARED = ("inputs", "parameters", "code", "dependencies", "environment", "outputs")
_RUN_ID = re.compile(r"run-[0-9a-f]{16}")
_TEMP_PREFIX = "ws-science-run-"
#  the statistics methods a run may call, each with the names of its arguments (a value or "column:<name>")
STATS_CALLS = {
    "t_one_sample": ("x", "mu0"), "t_paired": ("x", "y"), "t_two_sample": ("x", "y", "welch"),
    "mann_whitney": ("x", "y"), "chi_square": ("table",), "fisher_exact": ("table",),
    "correlation": ("x", "y", "kind"), "linear_regression": ("x", "y"), "logistic_regression": ("x", "y"),
    "proportion": ("k", "n", "level"), "power_t_two_sample": ("d", "n_per_group", "alpha"),
    "power_two_proportions": ("p1", "p2", "n_per_group", "alpha"), "meta_analysis": ("studies", "model", "level"),
}
_CODE_REVISION: Dict[str, str] = {}


class Refused(ValueError):
    pass


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode("utf-8")).hexdigest()


def envelopes() -> Dict[str, Any]:
    """The declared table (docs/SCIENCE_ENVELOPES.json), read whole; one not read whole runs nothing."""
    try:
        doc = json.loads(ENVELOPES.read_text(encoding="utf-8"))
        for name in PROFILES:
            p = doc["profiles"][name]
            for k in ("wall_seconds", "cpu_seconds", "address_mb"):
                if type(p[k]) is not int or p[k] <= 0:
                    raise ValueError(k)
            if p["address_mb"] >= int(doc["machine_memory_mb"]):
                raise ValueError("an address space not under the machine's memory")
        if doc.get("network") != "none":                # review 1 (G15): the child's network is none, declared
            raise ValueError("network")
        return doc
    except Exception as exc:                            # noqa: BLE001 - an envelope not read whole admits nothing
        raise Refused(f"the science envelopes (docs/SCIENCE_ENVELOPES.json) could not be read whole "
                      f"({exc.__class__.__name__}), so nothing is run") from None


def code_revision() -> str:
    """`git describe --always --dirty` of this tree, read once per process; said as not known where git is absent."""
    if "rev" not in _CODE_REVISION:
        try:
            r = subprocess.run(["git", "describe", "--always", "--dirty"], cwd=str(ROOT), capture_output=True,
                               text=True, timeout=10, shell=False)
            _CODE_REVISION["rev"] = r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else \
                "not known: git could not describe this tree"
        except (OSError, subprocess.SubprocessError):
            _CODE_REVISION["rev"] = "not known: git is not on this machine"
    return _CODE_REVISION["rev"]


def lock_digest() -> Optional[str]:
    try:
        return hashlib.sha256(LOCK.read_bytes()).hexdigest()
    except OSError:
        return None


def _owner(user: Any) -> Optional[str]:
    from agentic_core.auth import core, owner_ids
    return owner_ids.account_id_of(user) if core.auth_enabled() else None


# ── the request, checked and screened before anything runs ─────────────────────────────────────────────────────────
def _check(req: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(req, dict) or req.get("kind") not in KINDS:
        raise Refused(f"a run is {{kind: {' | '.join(KINDS)}, question, ...}}")
    q = req.get("question")
    if not isinstance(q, str) or not q.strip() or len(q) > 2000:
        raise Refused("a run names the person's question (1 to 2000 characters)")
    if req.get("profile", "inline") not in PROFILES:
        raise Refused(f"the profile is one of {', '.join(PROFILES)}")
    if req["kind"] == "model":
        from agentic_core.science import model
        m = req.get("model")
        model.declare(m)                                # units and grammar refused before anything runs
        span = req.get("t_span")
        if not isinstance(span, list) or len(span) != 2:
            raise Refused("a model run names its span: two numbers")
        settings = req.get("settings") or {}
        if not isinstance(settings, dict) or set(settings) - {"points", "method", "rtol", "atol", "max_step",
                                                               "benchmark"}:
            raise Refused("a model run's settings are points, method, rtol, atol, max_step and benchmark")
    elif req["kind"] == "engine":
        #  G40 (W3014, P15.16) - a named case of an engine pack (agentic_core/science/engines.py): its problem read from
        #  the table into the request; a primary whose worker lock is pending is refused here, honestly: not installed
        from agentic_core.science import engines
        if set(req) - {"kind", "question", "profile", "pack", "case", "engine", "seed", "problem"}:
            raise Refused("an engine run names its pack, its case and its engine (primary or incumbent) only")
        req.pop("problem", None)                        # never the caller's: read from the table below
        engines.check(req)
    else:
        from agentic_core.science import stats
        if req.get("method") not in STATS_CALLS:
            raise Refused(f"a statistics run calls one of {', '.join(STATS_CALLS)}")
        data = req.get("data")
        if data is not None:
            stats.accept(data)
        args = req.get("args") or {}
        if not isinstance(args, dict) or set(args) - set(STATS_CALLS[req["method"]]):
            raise Refused(f"{req['method']} takes {', '.join(STATS_CALLS[req['method']])}")
        for v in args.values():
            if isinstance(v, str) and v.startswith("column:") and (
                    not data or v[len("column:"):] not in (data.get("columns") or {})):
                raise Refused(f"the argument {v} names a column the data does not hold")
    return req


def _words(node: Any, out: List[str], seen: set) -> List[str]:
    """review 2 (G15): every text of a request - each string value and each key, however deep (a model's
    assumptions, a statistics method's text arguments, a column's text values) - once each, in order."""
    if isinstance(node, dict):
        for k, v in node.items():
            _words(k, out, seen)
            _words(v, out, seen)
    elif isinstance(node, (list, tuple)):
        for v in node:
            _words(v, out, seen)
    elif isinstance(node, str) and node.strip() and node not in seen:
        seen.add(node)
        out.append(node)
    return out


def _screen(req: Dict[str, Any]) -> Dict[str, Any]:
    """The screen on the run's words before anything runs (held, refused or not refused; never a clearance).
    review 2 (G15): on EVERY text the request carries, all of which is kept in the run's record: before, only the
    question, a model's names and sources and a statistics run's column names were screened, so a refused word in a
    model's assumptions, a method's text argument or a column's values was kept and shown back unscreened."""
    from agentic_core.science import hazard
    if req["kind"] == "model":
        from agentic_core.science import model
        try:
            model._screen(req["model"])
        except model.Refused as r:
            return {"outcome": "held" if str(r) == hazard.NOT_CONFIGURED else "refused", "said": str(r)}
    return hazard.screen(_words(req, [], set()), "model_request")


# ── the contained child ────────────────────────────────────────────────────────────────────────────────────────────
def _resolve(args: Dict[str, Any], data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    cols = (data or {}).get("columns") or {}
    return {k: (cols[v[len("column:"):]] if isinstance(v, str) and v.startswith("column:") else v)
            for k, v in args.items()}


def _child_compute(req: Dict[str, Any]) -> Dict[str, Any]:
    """In the child: the computation only (its parent screened and checked the request)."""
    import numpy
    import scipy
    libs = {"numpy": numpy.__version__, "scipy": scipy.__version__, "python": platform.python_version()}
    if req["kind"] == "model":
        from agentic_core.science import model
        out = model._compute(req["model"], req["t_span"], **(req.get("settings") or {}))
        solver = out.pop("solver")
        return {"outputs": out, "solver": solver, "libraries": libs}
    if req["kind"] == "engine":                         # G40 (W3014): the pack's incumbent, here in the child only
        from agentic_core.science import engines
        out = engines.child_compute(req)
        return {"outputs": out, "solver": {"name": out["engine"].get("call"), "library": out["engine"].get("library"),
                                           "status": out["result"].get("solver_status")}, "libraries": libs}
    from agentic_core.science import stats
    fn = getattr(stats, req["method"])
    out = fn(**_resolve(req.get("args") or {}, req.get("data")))
    return {"outputs": out, "solver": {"name": out.get("calls"), "library": out.get("library")}, "libraries": libs}


def _peak_mb() -> Optional[float]:
    try:
        import resource
        kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return round(kb / 1024.0, 1) if sys.platform != "darwin" else round(kb / 1048576.0, 1)
    except Exception:                                   # noqa: BLE001 - not measured where resource is absent
        return None


def _block_loaded() -> bool:
    """In the child: the sandbox block is this process's sitecustomize (the one WS_SANDBOX_BLOCK names), the network is
    none, and every denied root (the live tree, the data root, the real home) is refused to it."""
    block = os.environ.get("WS_SANDBOX_BLOCK") or ""
    if not block or (os.environ.get("WS_SANDBOX_NET") or "").strip().lower() != "none":
        return False
    sc, bm = sys.modules.get("sitecustomize"), sys.modules.get(BLOCK_MODULE)
    here = os.path.realpath(block)
    if not sc or os.path.dirname(os.path.realpath(getattr(sc, "__file__", "") or "")) != here:
        return False
    if not bm or os.path.realpath(getattr(bm, "__file__", "") or "") != os.path.join(here, BLOCK_FILE) or \
            not getattr(bm, "_NET_NONE", False):
        return False
    denied = list(getattr(bm, "_DENY", None) or [])
    if not denied:
        return False
    for root in denied:
        try:
            os.listdir(root)                            # the live tree and the data root are denied: refused here
        except PermissionError:
            continue
        except OSError:
            continue                                    # a denied root this machine does not hold
        return False
    return True


def _child_main(path: str) -> int:
    if not _block_loaded():
        print(json.dumps({"ok": False, "error": "refused: the sandbox block is not loaded with the network none, so "
                                                "nothing was computed"}))
        return 3
    try:
        req = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        got = _child_compute(req)
        got["peak_memory_mb"] = _peak_mb()
        print(json.dumps({"ok": True, **got}, default=str))
    except MemoryError:
        print(json.dumps({"ok": False, "limit": "memory", "peak_memory_mb": _peak_mb()}))
    except Exception as exc:                            # noqa: BLE001 - the child says why, the parent records it
        print(json.dumps({"ok": False, "error": f"{exc.__class__.__name__}: {str(exc)[:300]}",
                          "peak_memory_mb": _peak_mb()}))
    return 0


_LIB: Dict[str, str] = {}
#  review 1 (G15): numpy's and SciPy's own imports load ctypes, whose import on POSIX opens the running process
#  (dlopen(NULL)) - native code the block refuses - so they could not be imported under it. The child's sitecustomize
#  therefore imports exactly these libraries (from the interpreter's own folders, before any of the tree or the request
#  is read) and then loads the block itself (sitecustomize_block.py, unchanged, as BLOCK_FILE beside it), whose audit
#  hook is in place before the child reads its request or imports anything of agentic_core. Nothing is loosened in the
#  block: a later dlopen, dlsym, connection or write outside the folder is refused as everywhere else
BLOCK_FILE = "ws_sandbox_block.py"
BLOCK_MODULE = "ws_sandbox_block"
PRELOAD = ("numpy", "numpy.linalg", "scipy", "scipy.integrate", "scipy.optimize", "scipy.stats", "scipy.special",
           "scipy.linalg")
_PRELOAD = (
    "import importlib, importlib.util, os, sys\n"
    f"for _m in {PRELOAD!r}:\n"
    "    importlib.import_module(_m)\n"
    f"_spec = importlib.util.spec_from_file_location({BLOCK_MODULE!r}, "
    f"os.path.join(os.path.dirname(os.path.abspath(__file__)), {BLOCK_FILE!r}))\n"
    "_mod = importlib.util.module_from_spec(_spec)\n"
    f"sys.modules[{BLOCK_MODULE!r}] = _mod\n"
    "_spec.loader.exec_module(_mod)\n")
_LIB_LOCK = threading.Lock()


def _lib() -> str:
    """review 1 (G15): a folder of this process holding only a link to agentic_core/ (a copy where links cannot be
    made), put on the child's PYTHONPATH after the block. The tree's root is denied to the child, so the package is
    reached through this folder and nothing else of the tree is (no .env, no store). The child cannot write here."""
    with _LIB_LOCK:
        got = _LIB.get("dir")
        if got and (pathlib.Path(got) / "agentic_core" / "__init__.py").exists():
            return got
        lib = pathlib.Path(tempfile.mkdtemp(prefix="ws-science-lib-"))
        import atexit
        atexit.register(shutil.rmtree, str(lib), True)      # the link (or copy) goes with this process
        try:
            os.symlink(str(ROOT / "agentic_core"), str(lib / "agentic_core"), target_is_directory=True)
        except (OSError, NotImplementedError):
            shutil.copytree(str(ROOT / "agentic_core"), str(lib / "agentic_core"),
                            ignore=shutil.ignore_patterns("__pycache__"))
            #  a copy's modules read their tables beside it (lib/docs/): model.py its benchmarks and, Owner Sitting 1
            #  (fault 4, Windows), engines.py the engine packs' cases, which the copy lacked
            from agentic_core.science import engines, model
            (lib / "docs").mkdir()
            for table in (model.BENCHMARKS, engines.CASES):
                shutil.copyfile(str(table), str(lib / "docs" / table.name))
        _LIB["dir"] = str(lib)
        return str(lib)


def launch_spec(work: pathlib.Path) -> Dict[str, Any]:
    """The child's argv, environment and folder: contain.scrubbed_env plus the sandbox block's settings (runner.block_env:
    the live tree, the data root and the real home denied; writes only in `work`) and WS_SANDBOX_NET=none; the package's
    code and the benchmark table the only reads admitted under the tree."""
    from agentic_core.sandbox import contain, runner
    block, cwd = work / "block", work / "cwd"
    block.mkdir()
    cwd.mkdir()
    shutil.copyfile(str(runner.BLOCK), str(block / BLOCK_FILE))
    (block / "sitecustomize.py").write_text(_PRELOAD, encoding="utf-8", newline="\n")
    lib = _lib()
    benv = runner.block_env(block, work, work, ROOT)
    reads = [p for p in benv["WS_SANDBOX_READ"].split(os.pathsep) if p]
    reads += [os.path.realpath(str(ROOT / "agentic_core")), os.path.realpath(lib)]
    from agentic_core.science import engines, model
    reads.append(os.path.realpath(str(model.BENCHMARKS)))
    reads.append(os.path.realpath(str(engines.CASES)))     # G40 (W3014): the engine packs' named cases, read only
    benv.update({"WS_SANDBOX_READ": os.pathsep.join(reads), "WS_SANDBOX_NET": "none",
                 "PYTHONPATH": os.pathsep.join([benv["PYTHONPATH"], lib]),
                 "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"})
    env = contain.scrubbed_env(str(work), benv)
    return {"argv": [contain.python(), "-s", "-B", "-m", "agentic_core.science.runs", "--child",
                     str(work / "request.json")], "env": env, "cwd": str(cwd)}


def _contained(req: Dict[str, Any], profile: Dict[str, Any], stop: Optional[threading.Event]) -> Dict[str, Any]:
    from agentic_core.sandbox import contain
    work = pathlib.Path(tempfile.mkdtemp(prefix=_TEMP_PREFIX))
    try:
        (work / "request.json").write_text(json.dumps(req), encoding="utf-8", newline="\n")
        spec = launch_spec(work)
        r = contain.run_argv(spec["argv"], spec["cwd"], spec["env"], float(profile["wall_seconds"]),
                             cpu_seconds=int(profile["cpu_seconds"]), address_mb=int(profile["address_mb"]),
                             stop=stop)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    line = (r["stdout"].strip().splitlines() or [""])[-1]
    try:
        got = json.loads(line) if line else None
    except ValueError:
        got = None
    return {"proc": r, "got": got if isinstance(got, dict) else None}


def _verdict(c: Dict[str, Any], profile: Dict[str, Any]) -> Dict[str, Any]:
    """(outcome, why) from the child's end: completed, stopped at a named limit, cancelled or failed."""
    r, got = c["proc"], c["got"]
    if r["stopped"]:
        return {"outcome": "cancelled", "why": "cancelled before it finished; nothing of it is kept as a result"}
    if r["timed_out"]:
        return {"outcome": "stopped", "why": f"stopped: the wall-time limit of {profile['wall_seconds']} s was "
                                             f"reached", "limit": "wall_seconds"}
    if got and got.get("limit") == "memory":
        return {"outcome": "stopped", "why": f"stopped: the memory limit of {profile['address_mb']} MB of address "
                                             f"space was reached", "limit": "address_mb"}
    if r["exit"] in (-24, 152) or (r["exit"] and r["exit"] < 0 and not got):
        return {"outcome": "stopped", "why": f"stopped: the CPU-time limit of {profile['cpu_seconds']} s was "
                                             f"reached, or the process was ended by a signal ({r['exit']})",
                "limit": "cpu_seconds"}
    if got and got.get("ok") is True:
        return {"outcome": "completed", "why": "computed in a contained child process within its envelope"}
    if got and got.get("error"):
        return {"outcome": "failed", "why": f"the computation refused or failed: {got['error']}"}
    return {"outcome": "failed", "why": f"the child ended with code {r['exit']} and said nothing"}


# ── the manifest ───────────────────────────────────────────────────────────────────────────────────────────────────
def _parameters(req: Dict[str, Any]) -> Any:
    if req["kind"] == "model":
        m = req["model"]
        return {"parameters": [{k: p.get(k) for k in ("name", "value", "unit", "source")}
                               for p in m.get("parameters") or []],
                "variables": [{k: v.get(k) for k in ("name", "unit", "initial")} for v in m.get("variables") or []],
                "independent": m.get("independent"), "t_span": req["t_span"]}
    if req["kind"] == "engine":
        return {"pack": req.get("pack"), "case": req.get("case"), "engine": req.get("engine"),
                "problem": req.get("problem")}
    return {"method": req["method"], "args": {k: v for k, v in (req.get("args") or {}).items()
                                              if not isinstance(v, (list, dict))}}


def _assumptions(req: Dict[str, Any], outputs: Optional[Dict[str, Any]]) -> Any:
    if req["kind"] == "model":
        m = req["model"]
        return {"declared": m.get("assumptions") or [], "illustrative": bool(m.get("illustrative")),
                "classification": (outputs or {}).get("classification")}
    if req["kind"] == "engine":                         # G40 (W3014, P15.16 ACCEPT 2): from the case, with its answer
        o = outputs or {}
        return {"assumptions": o.get("assumptions"), "units": o.get("units"), "limits": o.get("limits")} if o else None
    return (outputs or {}).get("assumptions") or []


def _uncertainty(req: Dict[str, Any], outputs: Optional[Dict[str, Any]]) -> Any:
    o = outputs or {}
    if req["kind"] == "stats":
        return {"interval": o.get("interval"), "p_value": o.get("p_value")} if o else None
    if req["kind"] == "engine":
        return ({"reference_check": o.get("reference_check"),
                 "said": "the case's reference and its tolerance only; no other uncertainty was computed"} if o else None)
    return ("the solver's tolerances only (rtol and atol in the solver's settings); no other uncertainty was "
            "computed for this run") if o else None


def _new_record(req: Dict[str, Any], vsb_id: Optional[str], profile_name: str,
                profile: Dict[str, Any]) -> Dict[str, Any]:
    data_digests = {"inputs": _digest({k: req.get(k) for k in ("model", "t_span", "settings", "method", "args",
                                                                 "data", "pack", "case", "engine", "problem")})}
    if req.get("data") is not None:
        data_digests["data"] = _digest(req["data"])
    return {"id": f"run-{uuid.uuid4().hex[:16]}", "kind": req["kind"], "vsb_id": vsb_id,
            "question": req["question"].strip(), "request": copy.deepcopy(req), "data_digests": data_digests,
            "code_revision": code_revision(), "dependency_lock_digest": lock_digest(), "libraries": None,
            "environment": {"python": platform.python_version(), "platform": platform.platform(terse=True)},
            "parameters": _parameters(req), "assumptions": None,
            "solver": None, "seed": req.get("seed"), "started_at": None, "ended_at": None,
            "resources": {"wall_seconds": None, "peak_memory_mb": None,
                          "measured_by": "the child process's own getrusage (peak resident memory); the wall time by "
                                         "its parent"},
            "outputs_digest": None, "outputs": None, "uncertainty": None,
            "validation_reference": ((req.get("settings") or {}).get("benchmark") or
                                     (f"docs/SCIENCE_ENGINE_CASES.json case {req.get('case')}: its reference"
                                      if req["kind"] == "engine" else None) or
                                     "none: no recorded benchmark was named for this run"),
            "envelope": {"profile": profile_name, **{k: profile[k] for k in ("wall_seconds", "cpu_seconds",
                                                                            "address_mb")},
                         "said": profile.get("said"), "cpu_only": True},
            "outcome": "queued", "why": "", "reruns": [], "label": None}


def _fill(rec: Dict[str, Any], c: Dict[str, Any], started: str, wall: float, profile: Dict[str, Any]) -> None:
    v = _verdict(c, profile)
    got = c["got"] or {}
    outputs = got.get("outputs") if v["outcome"] == "completed" else None
    rec.update(started_at=started, ended_at=_now(), outcome=v["outcome"], why=v["why"],
               libraries=got.get("libraries"), solver=got.get("solver"),
               outputs=outputs, outputs_digest=_digest(outputs) if outputs is not None else None,
               assumptions=_assumptions(rec["request"], outputs), uncertainty=_uncertainty(rec["request"], outputs))
    rec["resources"].update(wall_seconds=round(wall, 3), peak_memory_mb=got.get("peak_memory_mb"),
                            limits=c["proc"].get("limits"))
    if v.get("limit"):
        rec["stopped_at_limit"] = v["limit"]


def _store(owner_id: Optional[str], rec: Dict[str, Any]) -> Dict[str, Any]:
    from agentic_core.science import evidence

    def put(doc):
        doc.setdefault("runs", {})
        if not isinstance(doc["runs"], dict):
            raise evidence.Refused("store_shape", "the runs in this file are not a map")
        doc["runs"][rec["id"]] = copy.deepcopy(rec)
        return copy.deepcopy(rec)
    return evidence.mutate(owner_id, put)


def get(owner_id: Optional[str], vsb_id, run_id: str) -> Dict[str, Any]:
    """One of the caller's runs in the scope given (evidence.ANY: any of theirs); another's answered as unknown."""
    from agentic_core.science import evidence
    scope = evidence.check_scope(owner_id, vsb_id)
    if not isinstance(run_id, str) or not _RUN_ID.fullmatch(run_id):
        raise evidence.Unknown("run")
    rec = (evidence.read(owner_id).get("runs") or {}).get(run_id)
    if not isinstance(rec, dict) or (scope is not evidence.ANY and rec.get("vsb_id") != scope):
        raise evidence.Unknown("run")
    return copy.deepcopy(rec)


def _admit() -> Dict[str, Any]:
    from agentic_core.organism import jobs
    return jobs.admit(JOB_KIND)


def start(owner_id: Optional[str], vsb_id: Optional[str], req: Dict[str, Any], *,
          stop: Optional[threading.Event] = None) -> Dict[str, Any]:
    """A run checked, screened, admitted and then computed inline, or queued as science_compute (profile "long").
    Answers the kept record; a refusal (unchecked request, screen held or refused, budget not admitting) keeps
    nothing and raises Refused with its sentence."""
    from agentic_core.science import evidence, hazard
    scope = evidence.check_scope(owner_id, vsb_id)
    req = copy.deepcopy(req)
    try:
        _check(req)
    except Refused:
        raise
    except Exception as exc:                            # noqa: BLE001 - the engines' own refusals, said
        raise Refused(str(exc)) from None
    _screen_first = _screen(req)
    if _screen_first["outcome"] == "held":
        raise Refused(hazard.NOT_CONFIGURED)
    if _screen_first["outcome"] != "not_refused":
        raise Refused(_screen_first["said"])
    adm = _admit()
    if not adm.get("admitted"):
        raise Refused(f"not admitted by the work budget: {adm.get('reason') or adm.get('basis')}")
    env = envelopes()
    name = req.get("profile", "inline")
    profile = env["profiles"][name]
    rec = _new_record(req, scope, name, profile)
    rec["screen"] = {"outcome": _screen_first["outcome"], "said": _screen_first["said"]}
    rec["admission"] = {"lane": adm.get("lane"), "basis": adm.get("basis")}
    if name == "long":
        from agentic_core.organism import jobs
        job = jobs.enqueue(JOB_KIND, commission_id=f"{evidence.owner_key(owner_id)}:{rec['id']}",
                           limits={"seconds": int(profile["wall_seconds"]) + 60})
        rec.update(outcome="queued", job_id=job["id"],
                   why=f"queued as {JOB_KIND}; it runs only while the Owner's switch "
                       f"{jobs.JOB_KINDS[JOB_KIND]['switch']} is on, and it can be cancelled")
        return _store(owner_id, rec)
    return _store(owner_id, execute(rec, profile, stop=stop))


def execute(rec: Dict[str, Any], profile: Dict[str, Any], stop: Optional[threading.Event] = None) -> Dict[str, Any]:
    """The record's request computed in the contained child under PROFILE; the record filled (not stored)."""
    rec = copy.deepcopy(rec)
    started, t0 = _now(), time.monotonic()
    req = rec["request"]
    if req.get("kind") == "engine" and req.get("engine") == "primary":
        #  G40 (W3014, P15.16 ACCEPT 1) - a pack's primary engine only through its adapter: ext_runner, its own
        #  process under the sandbox's block with the network none (never this process, never runs.py's child)
        from agentic_core.science import engines
        c = engines.worker_compute(req, float(profile["wall_seconds"]))
    else:
        c = _contained(req, profile, stop)
    _fill(rec, c, started, time.monotonic() - t0, profile)
    return rec


def compare(a: Dict[str, Any], b: Dict[str, Any]) -> List[str]:
    """The fields of COMPARED in which two runs' manifests differ."""
    def deps(r):
        return {"lock": r.get("dependency_lock_digest"), "libraries": r.get("libraries")}
    pairs = {"inputs": lambda r: r.get("data_digests"), "parameters": lambda r: r.get("parameters"),
             "code": lambda r: r.get("code_revision"), "dependencies": deps,
             "environment": lambda r: r.get("environment"), "outputs": lambda r: r.get("outputs_digest")}
    return [f for f in COMPARED if _digest(pairs[f](a)) != _digest(pairs[f](b))]


def rerun(owner_id: Optional[str], vsb_id, run_id: str, *, stop: Optional[threading.Event] = None) -> Dict[str, Any]:
    """The run's request computed again (screened and admitted again), compared with the original, and both kept: the
    rerun as a run of its own, its comparison on the original. Labelled RERUN_SAID, never a replication."""
    first = get(owner_id, vsb_id, run_id)
    if first["outcome"] != "completed":
        raise Refused(f"only a completed run is rerun; this one is {first['outcome']}")
    req = dict(first["request"], profile="inline")
    again = start(owner_id, first.get("vsb_id"), req, stop=stop)
    diff = compare(first, again)
    said = "identical" if not diff else "differs: " + ", ".join(diff)
    entry = {"rerun_id": again["id"], "at": _now(), "compared": said, "fields": diff, "label": RERUN_SAID}
    from agentic_core.science import evidence

    def note(doc):
        runs = doc.get("runs") or {}
        runs[run_id].setdefault("reruns", []).append(entry)
        runs[again["id"]]["rerun_of"] = run_id
        runs[again["id"]]["label"] = RERUN_SAID
        return copy.deepcopy(runs[again["id"]])
    kept = evidence.mutate(owner_id, note)
    return {"run": kept, "compared": said, "fields": diff, "label": RERUN_SAID, "original": run_id}


def cancel(owner_id: Optional[str], vsb_id, run_id: str) -> Dict[str, Any]:
    """A queued long run marked cancelled (its job then runs nothing); a run already ended is left as it is."""
    from agentic_core.science import evidence
    get(owner_id, vsb_id, run_id)

    def mark(doc):
        r = doc["runs"][run_id]
        if r["outcome"] != "queued":
            raise evidence.Refused("not_queued", f"only a queued run is cancelled; this one is {r['outcome']}")
        r.update(outcome="cancelled", why="cancelled by its owner before it ran", ended_at=_now())
        return copy.deepcopy(r)
    return evidence.mutate(owner_id, mark)


# ── the long lane: the science_compute job's runner (organism/jobs.py RUNNERS) ─────────────────────────────────────
def _owner_of_key(key: str) -> Any:
    from agentic_core.config import read_json_strict
    from agentic_core.science import evidence
    if not re.fullmatch(r"[0-9a-f]{32}|_single", key or ""):
        raise Refused("the job names no owner")
    doc = read_json_strict(evidence._path(key), missing=dict, expect=dict)
    if "owner_id" not in doc:
        raise Refused("the job's owner holds no Science store")
    return doc["owner_id"]


async def run_job(job: Dict[str, Any], check: Callable[[], Any]) -> str:
    """science_compute: the queued run the job names, computed under the long profile; the job's stop (or the run's
    cancellation) ends the child. The run's record says what happened."""
    import asyncio
    key, _, run_id = str(job.get("commission_id") or "").partition(":")
    owner_id = _owner_of_key(key)
    from agentic_core.science import evidence
    rec = get(owner_id, evidence.ANY, run_id)
    if rec["outcome"] != "queued":
        return f"{run_id}: {rec['outcome']}; nothing run"
    profile = envelopes()["profiles"]["long"]
    halt = threading.Event()
    task = asyncio.ensure_future(asyncio.to_thread(execute, rec, profile, halt))
    try:
        while not task.done():
            await asyncio.sleep(0.25)
            try:
                check()
            except Exception:
                halt.set()
                raise
            if get(owner_id, evidence.ANY, run_id)["outcome"] == "cancelled":
                halt.set()
        done = await task
    finally:
        if not task.done():
            halt.set()

    def put(doc):
        cur = doc["runs"][run_id]
        if cur["outcome"] == "cancelled":
            return copy.deepcopy(cur)
        doc["runs"][run_id] = copy.deepcopy(done)
        return copy.deepcopy(done)
    out = evidence.mutate(owner_id, put)
    return f"{run_id}: {out['outcome']}"


def defects(rec: Dict[str, Any]) -> List[str]:
    return runs_manifest.science_defects(rec)


if __name__ == "__main__":                              # the contained child (never a person's or a model's code)
    if len(sys.argv) == 3 and sys.argv[1] == "--child" and os.environ.get("WS_CONTAINED") == "1" and \
            os.environ.get("WS_SANDBOX_BLOCK"):
        raise SystemExit(_child_main(sys.argv[2]))
    print(json.dumps({"ok": False, "error": "this module runs as a child only inside its contained envelope"}))
    raise SystemExit(2)
