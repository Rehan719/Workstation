"""W3012 (OS-04a, P15.13; merged round G09) - A WORKER ENVIRONMENT'S PROCESS. Started only by
agentic_core/lab/ext_runner.py as [python, -s, -B, agentic_core/lab/_ext_child.py, <lib>], with the sandbox block's
settings and WS_SANDBOX_NET=none. No module imports this file; it imports only the standard library.

Before anything else it asserts the block is loaded (its sitecustomize is the one in WS_SANDBOX_BLOCK, the network is
none, and a listing of the live tree is refused): otherwise exit 3. It reads the lock the parent admitted
(WS_EXT_LOCKS/<lib>.txt) and checks the adapter is the lock's and one of ADAPTERS, the repo's adapter files, its
resolved real path that same file inside the repo: otherwise exit 4. It takes the tree and its own folder off sys.path, puts the environment's own site
folder first where one exists, loads the adapter by its file path, reads one JSON request line, and writes one JSON
answer line {ok, result | why}."""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
HERE = os.path.dirname(os.path.realpath(__file__))
NAME = re.compile(r"^[a-z][a-z0-9_]{0,40}$")
ADAPTER = re.compile(r"^(?:agentic_core/lab/workers|integration_tests/fixtures/lab_ext)/[a-z][a-z0-9_]{0,40}\.py$")
#  The allow-list, as ext_runner.ADAPTERS (this file imports nothing of the tree; the guard holds the two equal): the
#  path the parent hands over (WS_EXT_ADAPTER, the lock in WS_EXT_LOCKS) is run only when it is one of these and its
#  resolved real path is that same repo-tracked file inside the repo.
ADAPTERS = ("integration_tests/fixtures/lab_ext/g09_stats_worker.py", "agentic_core/lab/workers/docling_worker.py",
            "agentic_core/lab/workers/simpy_worker.py", "agentic_core/lab/workers/ortools_worker.py",
            "agentic_core/lab/workers/duckdb_worker.py",   # G40 (W3014); G60 (W3128) duckdb
            "agentic_core/lab/workers/inspect_worker.py",  # G98 (W3013; P15.15)
            "agentic_core/lab/workers/openlineage_worker.py")   # G102 (FU-2978) the lineage library's adapter
EXIT_NO_BLOCK = 3
EXIT_REFUSED = 4


def _die(code, why):
    sys.stderr.write("ext runner: refused: " + why + "\n")
    sys.stderr.flush()
    os._exit(code)


def _block_loaded():
    block = os.environ.get("WS_SANDBOX_BLOCK") or ""
    if not block or (os.environ.get("WS_SANDBOX_NET") or "").strip().lower() != "none":
        return False
    sc = sys.modules.get("sitecustomize")
    where = os.path.realpath(getattr(sc, "__file__", "") or "")
    if not sc or os.path.dirname(where) != os.path.realpath(block):
        return False
    try:
        os.listdir(ROOT)                         # the live tree is denied: the hook must refuse this
    except PermissionError:
        return True
    except OSError:
        return False
    return False


def _adapter_of(lock_path):
    with open(lock_path, "rb") as f:
        text = f.read().decode("utf-8")
    head = {}
    for line in text.splitlines():
        m = re.match(r"^#\s*([a-z_]+):\s*(.*)$", line)
        if m:
            head[m.group(1)] = m.group(2).strip()
    return head


def main(argv):
    if not _block_loaded():
        _die(EXIT_NO_BLOCK, "the sandbox block is not loaded with the network none")
    lib = argv[1] if len(argv) == 2 else ""
    if not NAME.match(lib) or lib != os.environ.get("WS_EXT_LIB"):
        _die(EXIT_REFUSED, "the library is not the one the parent admitted")
    adapter = os.environ.get("WS_EXT_ADAPTER") or ""
    try:
        head = _adapter_of(os.path.join(os.environ.get("WS_EXT_LOCKS") or "", lib + ".txt"))
    except (OSError, ValueError):
        _die(EXIT_REFUSED, "the worker lock could not be read whole")
    if head.get("adapter") != adapter or not ADAPTER.match(adapter) or head.get("status") not in ("pinned", "pending"):
        _die(EXIT_REFUSED, "the adapter is not the lock's")
    real_root = os.path.realpath(ROOT)
    path = os.path.realpath(os.path.join(real_root, adapter))
    if adapter not in ADAPTERS or path != os.path.join(real_root, *adapter.split("/")):
        _die(EXIT_REFUSED, "the adapter is not one of the repo's adapter files")
    sys.path[:] = [p for p in sys.path if p and os.path.realpath(p) not in (ROOT, HERE)]
    site = os.environ.get("WS_EXT_SITE") or ""
    if site:
        sys.path.insert(0, site)
    #  W1251 - this process imports nothing of the tree (it is the contained child, not the serving process), so it
    #  cannot reach registers._script: the adapter is read whole and run as a module of its own, as privacy_facts runs
    #  the tree's filter. Which file it is was fixed above (the lock's adapter, one of ADAPTERS, by its resolved real
    #  path inside the repo), and the sandbox block admits that one file to be read.
    import types
    try:
        with open(path, "rb") as f:
            src = f.read()
    except OSError:
        _die(EXIT_REFUSED, "the adapter could not be read")
    mod = types.ModuleType("ext_worker_" + lib)
    mod.__file__ = path
    sys.modules[mod.__name__] = mod
    exec(compile(src, path, "exec"), mod.__dict__)          # noqa: S102 - one of ADAPTERS, by real path, checked above
    line = sys.stdin.buffer.readline(256 * 1024 + 2)
    try:
        ans = {"ok": True, "result": mod.handle(json.loads(line.decode("utf-8")))}
    except Exception as e:                       # noqa: BLE001 - the child says why, never a traceback's text
        ans = {"ok": False, "why": e.__class__.__name__ + ": " + str(e)[:200]}
    sys.stdout.write(json.dumps(ans, ensure_ascii=True, separators=(",", ":")) + "\n")
    sys.stdout.flush()


if __name__ == "__main__":
    main(sys.argv)
