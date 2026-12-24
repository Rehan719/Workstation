"""W3012 (OS-04a, P15.13; merged round G09) - EVERY ADDED LIBRARY IN ITS OWN ENVIRONMENT, BEHIND A SUBPROCESS BOUNDARY.

THE ONE SET OF PINNED WORKER ENVIRONMENTS (integration I4) is locks/worker/: one <lib>.txt per library, generated alone
by scripts/worker_lock.py and never resolved with the product's lock (poetry.lock and requirements.txt are not read
or written by it). A lock pins the version and the installed record's sha256 of a package already present on the
machine, or records the pin as pending; nothing is fetched. AP-02's SDKs, BM-14's drivers, OS-05's and OS-06's
libraries are rows of this one set, never a second one.

A LIBRARY IS NEVER IMPORTED INTO THE PRODUCT'S OWN PROCESS. install_refusal() puts a finder first on sys.meta_path
that refuses the import of any module a worker lock names (the server installs it at boot), and the guard reads the
tree for any import of one. A library runs only in its own process, started here:

  [python, -s, -B, agentic_core/lab/_ext_child.py, <lib>]

in a fresh work folder, with contain.scrubbed_env plus the sandbox block's settings (runner.block_env: the live
tree, the data root and the real home denied; writes only in the work folder) and WS_SANDBOX_NET=none (no
connection, bind, datagram or name lookup, the loopback included), as the outbound MCP client starts its servers
(agentic_core/mcp/client.py). Over a JSON boundary: one request line in, one answer line out, bounded. The child
(agentic_core/lab/_ext_child.py: the standard library only, reached by no import) asserts the block is loaded
before anything else, loads the lock's adapter file by its path (a file under agentic_core/lab/workers/ or the
guard's fixtures), puts the environment's own site folder on its path where one exists, and answers. The Resource Fabric reaches it through one adapter branch (resource_fabric.ext_registrations
and EXT_WORKER_PREFIX): only a pinned environment is registered, so none is while every pin is pending.

This module imports only the standard library at module level."""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import shutil
import sys
import tempfile
import time
from typing import Any, Dict, List, Optional

ROOT = pathlib.Path(__file__).resolve().parents[2]
LOCKS = ROOT / "locks" / "worker"
THIS = pathlib.Path(__file__).resolve()
CHILD = THIS.parent / "_ext_child.py"
NAME = re.compile(r"^[a-z][a-z0-9_]{0,40}$")
ADAPTER = re.compile(r"^(?:agentic_core/lab/workers|integration_tests/fixtures/lab_ext)/[a-z][a-z0-9_]{0,40}\.py$")
#  The allow-list (a fixed list, not a pattern): the repo-tracked adapter files a lock may name. A lock names its adapter
#  in a header line, and a lock can come from a folder a caller hands run(), so the name alone decides nothing: it must
#  be one of these, and its resolved real path must be that same file inside the repo (no link out, nothing planted
#  beside it). _ext_child.py keeps the same list (it imports nothing of the tree); the guard holds the two equal.
ADAPTERS = ("integration_tests/fixtures/lab_ext/g09_stats_worker.py", "agentic_core/lab/workers/docling_worker.py",
            "agentic_core/lab/workers/simpy_worker.py", "agentic_core/lab/workers/ortools_worker.py",
            "agentic_core/lab/workers/duckdb_worker.py",   # G40 (W3014); G60 (W3128) duckdb
            "agentic_core/lab/workers/inspect_worker.py",  # G98 (W3013; P15.15)
            "agentic_core/lab/workers/openlineage_worker.py")   # G102 (FU-2978) the lineage library's adapter
HEADER = re.compile(r"^#\s*([a-z_]+):\s*(.*)$")
STATUSES = ("pinned", "pending")
EXIT_NO_BLOCK = 3            # _ext_child.py's exits
EXIT_REFUSED = 4
NETWORK_SAID = ("the library ran in its own process under the sandbox's best-effort block with the network none (an "
                "audit hook from sitecustomize on PYTHONPATH: no connection, bind, datagram or name lookup, the "
                "loopback included; no read of the live tree, the data root or the real home; no write outside its "
                "work folder): it is a block, never isolation, and native code it does not start is not stopped by it")


class Refused(ValueError):
    """Nothing was started."""


# ── the locks ────────────────────────────────────────────────────────────────────────────────────────────────────
def read_lock(path: pathlib.Path) -> Dict[str, Any]:
    """A lock's header fields and its requirement lines. Refused when its header is not whole."""
    text = path.read_bytes().decode("utf-8")
    head: Dict[str, Any] = {"lib": path.stem, "file": f"locks/worker/{path.name}", "requirements": []}
    for line in text.splitlines():
        m = HEADER.match(line)
        if m:
            head[m.group(1)] = m.group(2).strip()
        elif line.strip() and not line.startswith("#"):
            head["requirements"].append(line.strip())
    if not NAME.match(head["lib"]) or head.get("status") not in STATUSES or not head.get("modules"):
        raise Refused(f"{path.name}: a worker lock names its library, its status (pinned or pending) and its modules")
    head["modules"] = [m.strip() for m in head["modules"].split(",") if m.strip()]
    if head["status"] == "pinned" and "pending" in head:
        #  review 1 of G09: a lock that still names a pending package is pending, whatever its status line says
        raise Refused(f"{path.name}: a lock naming a pending package is not pinned: nothing is started from it")
    if head["status"] == "pinned" and not all("==" in r and "record-sha256=" in r for r in head["requirements"]):
        raise Refused(f"{path.name}: a pinned lock pins every package by version and its installed record's sha256")
    if head.get("adapter") and (not ADAPTER.match(head["adapter"]) or head["adapter"] not in ADAPTERS):
        raise Refused(f"{path.name}: an adapter is one of the repo's adapter files (ext_runner.ADAPTERS), under "
                      "agentic_core/lab/workers/ or the guard's fixtures")
    return head


def _adapter_real(adapter: str) -> str:
    """The adapter's resolved real path: one of ADAPTERS, a regular file whose real path is that same file inside the
    repo. Refused otherwise."""
    if not isinstance(adapter, str) or adapter not in ADAPTERS or not ADAPTER.match(adapter):
        raise Refused("the adapter is not one of the repo's adapter files (ext_runner.ADAPTERS)")
    root = os.path.realpath(str(ROOT))
    real = os.path.realpath(os.path.join(root, adapter))
    if real != os.path.join(root, *adapter.split("/")) or not os.path.isfile(real):
        raise Refused("the adapter's real path is not that file inside the repo")
    return real


def locks(folder: Optional[pathlib.Path] = None) -> List[Dict[str, Any]]:
    folder = pathlib.Path(folder or LOCKS)
    return [read_lock(p) for p in sorted(folder.glob("*.txt"))] if folder.is_dir() else []


def lock(lib: str, folder: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    if not NAME.match(str(lib)):
        raise Refused("a worker environment is named by lower-case letters, digits and _")
    p = pathlib.Path(folder or LOCKS) / f"{lib}.txt"
    if not p.is_file():
        raise Refused(f"no worker lock locks/worker/{lib}.txt: a library runs only in its own pinned environment")
    return read_lock(p)


#  Merged round G13 (W3301; MCP-F01's lock): a worker environment whose module is ALSO the product's dev-group test
#  oracle, pinned with its hashes in poetry.lock. mcp_types (W2902) is the 2026-07-28 MCP revision's oracle, read by
#  scripts/mcp_conformance.py and the guards; locks/worker/mcp_types.txt is pending for the revision P14.14 moves to.
#  Its module is not refused in-process (the guards import the dev group's copy), and agentic_core/ never imports it
#  (test_w2901_'s static walk). A fixed table, never a lock's own header: a lock cannot exempt itself.
DEV_ORACLES = {"mcp_types": "mcp_types"}


def refused_modules(folder: Optional[pathlib.Path] = None) -> List[str]:
    """Every top-level module a worker lock names: none of them is imported into the product's own process (the
    dev-group oracles of DEV_ORACLES apart, each its own lock's module only)."""
    out: set = set()
    for h in locks(folder):
        out.update(m.split(".")[0] for m in h["modules"] if DEV_ORACLES.get(h["lib"]) != m.split(".")[0])
    return sorted(out)


class WorkerOnlyFinder:
    """First on sys.meta_path in the product's process: the import of a worker-only library is refused."""

    def __init__(self, names: List[str]) -> None:
        self.names = frozenset(names)

    def find_spec(self, name, path=None, target=None):
        if name.split(".")[0] in self.names:
            raise ImportError(f"{name} is a worker-only library (locks/worker/): it runs in its own process through "
                              "agentic_core/lab/ext_runner.py, never inside the product's process")
        return None


def install_refusal(folder: Optional[pathlib.Path] = None) -> WorkerOnlyFinder:
    """Install the refusal once (idempotent); a module already imported is named in the answer of loaded()."""
    for f in sys.meta_path:
        if isinstance(f, WorkerOnlyFinder):
            return f
    finder = WorkerOnlyFinder(refused_modules(folder))
    sys.meta_path.insert(0, finder)
    return finder


def loaded(folder: Optional[pathlib.Path] = None) -> List[str]:
    """Worker-only modules already in this process (should be none)."""
    names = set(refused_modules(folder))
    return sorted(m for m in sys.modules if m.split(".")[0] in names)


def env_data(lib: str) -> Optional[pathlib.Path]:
    """G25 (W3015) - the environment's own data folder (WS_WORKER_ENVS/<lib>/data: Docling's layout files, placed by the
    Owner at a sitting, never downloaded here), admitted to be read by its process alone; None where there is none."""
    base = os.environ.get("WS_WORKER_ENVS")
    if not base:
        return None
    p = pathlib.Path(base) / lib / "data"
    return p if p.is_dir() else None


def env_site(lib: str) -> Optional[pathlib.Path]:
    """The environment's own site folder, where the Owner's worker made one (never made here: nothing is fetched)."""
    base = os.environ.get("WS_WORKER_ENVS")
    if not base:
        return None
    p = pathlib.Path(base) / lib / "site"
    return p if p.is_dir() else None


# ── the parent: one contained process per call ─────────────────────────────────────────────────────────────────
def launch_spec(head: Dict[str, Any], work: pathlib.Path, folder: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    from agentic_core.sandbox import contain, runner
    block, cwd = work / "block", work / "cwd"
    block.mkdir()
    cwd.mkdir()
    shutil.copyfile(str(runner.BLOCK), str(block / "sitecustomize.py"))
    benv = runner.block_env(block, work, work, ROOT)
    reads = [p for p in benv["WS_SANDBOX_READ"].split(os.pathsep) if p]
    folder = pathlib.Path(folder or LOCKS)
    reads += [os.path.realpath(str(p)) for p in (CHILD, folder)] + [_adapter_real(head["adapter"])]
    site = env_site(head["lib"])
    if site is not None:
        reads.append(os.path.realpath(str(site)))
    data = env_data(head["lib"])                    # G25 (W3015): the Owner's placed files, read-only to its process
    if data is not None:
        reads.append(os.path.realpath(str(data)))
    benv.update({"WS_SANDBOX_READ": os.pathsep.join(reads), "WS_SANDBOX_NET": "none", "WS_EXT_LIB": head["lib"],
                 "WS_EXT_ADAPTER": head["adapter"], "WS_EXT_SITE": str(site or ""),
                 "WS_EXT_DATA": os.path.realpath(str(data)) if data is not None else "",
                 "WS_EXT_LOCKS": os.path.realpath(str(folder))})
    env = contain.scrubbed_env(str(work), benv)
    return {"argv": [contain.python(), "-s", "-B", str(CHILD), head["lib"]], "env": env, "cwd": str(cwd)}


INPUT_NAME = re.compile(r"^[a-z][a-z0-9_]{0,40}\.[a-z]{1,8}$")
INPUTS_MOST = 64 * 1024 * 1024


def run(lib: str, request: Dict[str, Any], *, seconds: float = 30.0, cap: int = 256 * 1024,
        folder: Optional[pathlib.Path] = None, allow_pending: bool = False,
        inputs: Optional[Dict[str, bytes]] = None) -> Dict[str, Any]:
    """One request to a worker environment's library, in its own contained process. Returns {outcome: answered |
    failed | outcome_unknown, result, why, exit, seconds, network, limits, lib, lock_status}. G25 (W3015): INPUTS,
    {plain file name: bytes}, are written into the process's own work folder before it starts (a document to read),
    each named by a plain name, together at most INPUTS_MOST bytes; the request names them."""
    from agentic_core.sandbox import contain
    head = lock(lib, folder)
    if head["status"] != "pinned" and not allow_pending:
        raise Refused(f"locks/worker/{lib}.txt is pending: its library is not present on this machine, so nothing "
                      "is started (a pin is written only for what is present; nothing is fetched)")
    if not head.get("adapter"):
        raise Refused(f"locks/worker/{lib}.txt names no adapter, so nothing would answer")
    if not contain.POSIX:
        raise Refused("a worker environment is launched on POSIX only: nothing was launched")
    body = json.dumps(request, ensure_ascii=True, separators=(",", ":"))
    if len(body) > cap:
        raise Refused("the request is past the call's ceiling")
    given = dict(inputs or {})
    if any(not isinstance(k, str) or not INPUT_NAME.match(k) or not isinstance(v, (bytes, bytearray))
           for k, v in given.items()) or sum(len(v) for v in given.values()) > INPUTS_MOST:
        raise Refused("an input is a plain file name with its bytes, together within the call's ceiling")
    work = pathlib.Path(tempfile.mkdtemp(prefix="ext-call-"))
    out: Dict[str, Any] = {"outcome": "failed", "result": None, "why": None, "exit": None, "network": NETWORK_SAID,
                           "limits": None, "lib": lib, "lock_status": head["status"], "sent": False}
    pipes = None
    t0 = time.monotonic()
    try:
        spec = launch_spec(head, work, folder)
        for name, data in given.items():
            (pathlib.Path(spec["cwd"]) / name).write_bytes(bytes(data))
        pipes = contain.spawn_pipes(spec["argv"], spec["cwd"], spec["env"], cap=cap + 4096,
                                    cpu_seconds=max(5, int(seconds) + 5))
        out["limits"] = pipes.limits
        if not pipes.send(body.encode("ascii")):
            raise EOFError("the worker stopped reading")
        out["sent"] = True
        kind, raw = pipes.read_line(float(seconds))
        if kind != "line":
            raise EOFError({"timeout": "no answer within the call's seconds", "end": "the worker ended without an "
                            "answer", "over": "an answer past the ceiling"}.get(kind, "no answer"))
        doc = json.loads(raw.decode("utf-8"))
        if not isinstance(doc, dict) or set(doc) - {"ok", "result", "why"} or not isinstance(doc.get("ok"), bool):
            raise ValueError("an answer that is not {ok, result, why}")
        out.update(outcome="answered" if doc["ok"] else "failed", result=doc.get("result"),
                   why=None if doc["ok"] else str(doc.get("why") or "")[:300],
                   result_sha256=hashlib.sha256(raw).hexdigest())
        return out
    except (EOFError, ValueError, TimeoutError, OverflowError) as e:
        out.update(outcome="outcome_unknown" if out["sent"] else "failed", why=str(e)[:200])
        return out
    finally:
        if pipes is not None:
            end = pipes.close()
            out["exit"], out["limits"] = end["exit"], end["limits"]
            out["stderr_tail"] = end["stderr"][-300:]
        out["seconds"] = round(time.monotonic() - t0, 3)
        shutil.rmtree(str(work), ignore_errors=True)
