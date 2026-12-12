"""W2904 (MCP-A04, P14.5; merged round G10) - THE FIXED LAUNCHER: the only way an outbound MCP server's process starts.

The client (agentic_core/mcp/client.py) starts it as
    [python, "-s", "-B", <tree>/agentic_core/mcp/_launch.py, <module>]
in a fresh work folder, with contain.scrubbed_env plus the block's settings (runner.block_env: sitecustomize_block.py
first on PYTHONPATH, the live tree, the data root and the real home denied, writes only to the work folder) and
WS_SANDBOX_NET=none. Never -I or -E, which would drop the block (and which W2907's block refuses anyway).

This file, before anything else is imported:
  1. asserts the block is loaded: WS_SANDBOX_BLOCK and WS_SANDBOX_NET=none are set, the block's sitecustomize module
     is the one in that folder, and its audit hook answers (a listing of the tree root is refused); otherwise exit 3;
  2. checks <module>: a module name under integration_tests.fixtures.mcp_ref or agentic_core.mcp.ref (the register's
     own pattern), equal to WS_MCP_MODULE (what the client's admission named), and the module of a row of
     docs/MCP_SERVERS.json read whole; otherwise exit 4. Admission itself (the PERMITTED_USE row, the Owner's dated
     decision, the runtime lifecycle) is the client's, read before the process starts: a child is never trusted to
     decide its own admission;
  3. takes the working folder and this file's folder off sys.path, puts ONLY the tree root first, and resolves the
     module's parent packages by a fixed finder (each a namespace with its one folder, so no parent __init__ runs and
     no folder outside what the block lets it read is listed), then runs the module with runpy as __main__.
It imports only the standard library."""
import importlib.machinery
import importlib.util
import json
import os
import re
import runpy
import sys

EXIT_NO_BLOCK = 3
EXIT_NOT_ADMITTED = 4
MODULE = re.compile(r"^(?:agentic_core\.mcp\.ref|integration_tests\.fixtures\.mcp_ref)(?:\.[a-z_][a-z0-9_]*)+$")
TREE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))


def _die(code, why):
    sys.stderr.write("mcp launcher: refused: " + why + "\n")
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
        os.listdir(TREE)                         # the live tree is denied: the hook must refuse this
    except PermissionError:
        return True
    except OSError:
        return False
    return False


def _rows_modules():
    path = os.path.join(TREE, "docs", "MCP_SERVERS.json")
    try:
        with open(path, "rb") as f:
            doc = json.loads(f.read().decode("utf-8"))
        return {r["module"] for r in doc["rows"] if isinstance(r, dict) and isinstance(r.get("module"), str)}
    except Exception:                            # noqa: BLE001 - a register not read whole admits nothing
        return set()


class _Finder:
    """The module's parent packages, each found in its one folder under the tree (never by listing the tree root)."""

    def __init__(self, module):
        self.parents = {}
        parts = module.split(".")[:-1]
        for i in range(1, len(parts) + 1):
            name = ".".join(parts[:i])
            self.parents[name] = os.path.join(TREE, *parts[:i])
        self.deepest = ".".join(parts)

    def find_spec(self, name, path=None, target=None):
        folder = self.parents.get(name)
        if folder is None:
            return None
        init = os.path.join(folder, "__init__.py")
        if name == self.deepest and os.path.isfile(init):
            return importlib.util.spec_from_file_location(name, init, submodule_search_locations=[folder])
        spec = importlib.machinery.ModuleSpec(name, None, is_package=True)
        spec.submodule_search_locations = [folder]
        return spec


def main(argv):
    if not _block_loaded():
        _die(EXIT_NO_BLOCK, "the sandbox's block is not loaded with the network none")
    module = argv[1] if len(argv) == 2 else ""
    if not MODULE.fullmatch(module) or os.environ.get("WS_MCP_MODULE") != module or module not in _rows_modules():
        _die(EXIT_NOT_ADMITTED, "not a module the client's admission named")
    here = os.path.dirname(os.path.realpath(__file__))
    keep = [p for p in sys.path[1:] if p and os.path.realpath(p) not in (here, os.path.realpath(os.getcwd()))]
    sys.path[:] = [TREE] + keep
    sys.meta_path.insert(0, _Finder(module))
    sys.argv = [module]
    runpy.run_module(module, run_name="__main__", alter_sys=True)


if __name__ == "__main__":
    main(sys.argv)
