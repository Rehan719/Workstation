"""LEVEL 4 OF A DIAGNOSIS: A FAILURE CLASS REPRODUCED ON MADE-UP DATA IN A SANDBOX DATA ROOT, THEN THE ROOT DELETED
(W2108, P8.8 clause 2; merged round G06, absorbing A05).

A reproduction is one of RECIPES, named by the known-error catalogue (docs/OPS_KNOWN_ERRORS.json "reproduce"). It runs
in a child process inside agentic_core/sandbox/contain.py (an argv list, an environment built from nothing, the four
data roots fresh temporary folders, no key or switch, resource limits, a timeout that kills its process group). The
child writes only made-up data under its own fresh data root, plants the failure class, reads it back the way the
platform reads (the strict reader, the readiness probe) and prints one line of JSON: whether the class reproduced and
the refusal's kind. No live store is copied and nothing of a person reaches the child; nothing leaves it but that line.

THE ROOT IS GONE AFTER SUCCESS, FAILURE AND KILL: the sandbox folder is made under the system's temporary folder with
the prefix ROOT_PREFIX, and removed in a finally (a child killed by its timeout included). A parent that was itself
killed leaves its folder behind; the next reproduction sweeps every folder of the prefix older than STALE_SECONDS
(sweep_stale), and says how many it removed.

Run directly (the child's side): python -m agentic_core.ops.sandbox <recipe> (inside the envelope only: it refuses to
run unless DATA_DIR is a folder under a ROOT_PREFIX sandbox).
"""
from __future__ import annotations

import json
import os
import pathlib
import shutil
import sys
import tempfile
import time
from typing import Any, Dict, Optional

ROOT_PREFIX = "ws-ats-repro-"
STALE_SECONDS = 3600
TIMEOUT_SECONDS = 60.0
RECIPES = ("truncated_store", "data_volume_floor")
NOT_RECIPE = "no reproduction recipe for this class: not reproduced (a reproduction is one of {recipes})"


def _rm(path: pathlib.Path) -> bool:
    shutil.rmtree(path, ignore_errors=True)
    if path.exists():                                   # a read-only file (Windows): cleared and tried again
        for p in sorted(path.rglob("*"), reverse=True):
            try:
                os.chmod(p, 0o700)
            except OSError:
                pass
        shutil.rmtree(path, ignore_errors=True)
    return not path.exists()


def sweep_stale(now: Optional[float] = None) -> int:
    """Remove every sandbox folder of the prefix older than STALE_SECONDS (a parent killed mid-reproduction)."""
    t = time.time() if now is None else now
    n = 0
    base = pathlib.Path(tempfile.gettempdir())
    for p in base.glob(ROOT_PREFIX + "*"):
        try:
            if p.is_dir() and t - p.stat().st_mtime > STALE_SECONDS and _rm(p):
                n += 1
        except OSError:
            continue
    return n


def reproduce(recipe: Optional[str], timeout: float = TIMEOUT_SECONDS) -> Dict[str, Any]:
    """Run one recipe in the envelope; the sandbox root is removed whatever happens. Never raises."""
    from agentic_core.sandbox import contain
    swept = sweep_stale()
    if recipe not in RECIPES:
        return {"ran": False, "reproduced": None, "said": NOT_RECIPE.format(recipes=", ".join(RECIPES)),
                "swept_stale": swept}
    root = pathlib.Path(tempfile.mkdtemp(prefix=ROOT_PREFIX))
    out: Dict[str, Any] = {"ran": True, "recipe": recipe, "root": root.name, "swept_stale": swept}
    try:
        env = contain.scrubbed_env(str(root))
        env["PYTHONPATH"] = str(pathlib.Path(__file__).resolve().parents[2])
        r = contain.run_argv([contain.python(), "-m", "agentic_core.ops.sandbox", recipe], cwd=str(root), env=env,
                             timeout=timeout, cpu_seconds=60, address_mb=2048)
        out.update({"exit": r["exit"], "timed_out": r["timed_out"], "seconds": r["seconds"], "limits": r["limits"]})
        line = (r["stdout"].strip().splitlines() or [""])[-1]
        try:
            got = json.loads(line) if line else {}
        except ValueError:
            got = {}
        out["reproduced"] = bool(got.get("reproduced")) if isinstance(got, dict) and not r["timed_out"] else None
        out["refusal_kind"] = got.get("refusal_kind") if isinstance(got, dict) else None
        out["said"] = ("killed at its timeout: not reproduced" if r["timed_out"] else
                       got.get("said") if isinstance(got, dict) and got.get("said") else "the child said nothing")
    except Exception as exc:                            # noqa: BLE001 - said, never raised
        out.update({"reproduced": None, "said": f"the reproduction could not run ({type(exc).__name__})"})
    finally:
        out["root_removed"] = _rm(root)
    return out


# ── the child's side ───────────────────────────────────────────────────────────────────────────────────────────────

def _child(recipe: str) -> Dict[str, Any]:
    data = os.environ.get("DATA_DIR") or ""
    if not data or ROOT_PREFIX not in data:
        return {"reproduced": False, "said": "refused: this runs only inside a reproduction sandbox's data root"}
    if recipe == "truncated_store":
        from agentic_core.config import StoreUnavailable, atomic_write_json, read_json_strict
        p = pathlib.Path(data) / "made_up_store.json"
        atomic_write_json(p, {"rows": [{"id": i, "made_up": True} for i in range(20)]})
        raw = p.read_bytes()
        p.write_bytes(raw[: len(raw) // 2])            # the failure class: a store cut short
        try:
            read_json_strict(p, None)
            return {"reproduced": False, "said": "the made-up store cut short was read whole"}
        except StoreUnavailable as e:
            return {"reproduced": True, "refusal_kind": e.problem.split(":", 1)[0],
                    "said": "a made-up store cut short is refused whole by the strict reader"}
    if recipe == "data_volume_floor":
        import shutil as _sh
        free = _sh.disk_usage(data).free
        os.environ["OPS_VOLUME_UNHEALTHY_FREE_BYTES"] = str(free + 10 ** 12)   # the floor set above free space
        from agentic_core.ops import probes
        st = probes.data_volume()[0]["state"]
        return {"reproduced": st == "unhealthy", "refusal_kind": st,
                "said": f"the data volume probe reads {st} with its floor above the free space"}
    return {"reproduced": False, "said": "no such recipe"}


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else ""
    print(json.dumps(_child(name)))
