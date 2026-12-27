"""G151 (FU-3072, FU-2979, FU-2763; the Owner's ruling of 26 Dec 2026, "Keep the block": DuckDB and Docling run only in
their own worker environments and in CI, never under the sandbox's ctypes block) - A WORKER ADAPTER'S PROCESS IN CI.

Started only by scripts/heavy_ci.py, on a GitHub runner, for .github/workflows/heavy_tools_live.yml. The product never
starts it: the product's one door to a worker library stays agentic_core/lab/ext_runner.py, under the block. Here the
process is held by the operating system instead (systemd: a network namespace of its own holding the loopback interface
only, the whole file system read only but its own work folder, the checkout and the data root not readable). Before the
adapter is read it checks from the inside that this holds, and ends with exit 3 when it does not:
- the one network interface is the loopback, and no route leads anywhere;
- a file cannot be made beside its work folder;
- the checkout (WS_OWN_DENIED) cannot be listed.
Then it reads the adapter's copy in its work folder, puts the environment's own site folder first on the path, takes one
JSON request line and answers one JSON line {ok, result | why}, as agentic_core/lab/_ext_child.py does. The standard
library only."""
import json
import os
import socket
import sys
import types


def held():
    """Why this process is not held, or None."""
    if [n for _, n in socket.if_nameindex()] != ["lo"]:
        return "an interface beyond the loopback"
    with open("/proc/net/route", encoding="ascii") as f:
        if len([ln for ln in f if ln.strip()]) > 1:
            return "a route leads out"
    beside = os.path.join(os.environ["WS_OWN_BESIDE"], "own-env-probe-%d" % os.getpid())
    try:
        with open(beside, "xb"):
            pass
        os.unlink(beside)
        return "a file could be made outside the work folder"
    except OSError:
        pass
    try:
        os.listdir(os.environ["WS_OWN_DENIED"])
        return "the checkout could be read"
    except OSError:
        return None


def main(argv):
    out = os.fdopen(os.dup(1), "w", encoding="ascii")
    os.dup2(2, 1)                                   # what a library prints never mixes with the answer
    why = held()
    if why:
        sys.stderr.write("own environment: refused: " + why + "\n")
        return 3
    site = os.environ.get("WS_EXT_SITE") or ""
    sys.path[:] = ([site] if site else []) + [p for p in sys.path if p and os.path.realpath(p) !=
                                              os.path.dirname(os.path.realpath(__file__))]
    with open(argv[1], "rb") as f:
        src = f.read()
    mod = types.ModuleType("own_env_adapter")
    mod.__file__ = argv[1]
    sys.modules[mod.__name__] = mod
    exec(compile(src, argv[1], "exec"), mod.__dict__)        # noqa: S102 - the parent's copy of one of ext_runner.ADAPTERS
    try:
        ans = {"ok": True, "result": mod.handle(json.loads(sys.stdin.buffer.readline().decode("utf-8")))}
    except Exception as e:                          # noqa: BLE001 - the child says why, never a traceback's text
        ans = {"ok": False, "why": e.__class__.__name__ + ": " + str(e)[:200]}
    out.write(json.dumps(ans, ensure_ascii=True, separators=(",", ":")) + "\n")
    out.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
