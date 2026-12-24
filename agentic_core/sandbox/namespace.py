"""W3009 (P15.14; OS-03a; merged round G07) - THE NAMESPACE LAYER: the shell sandbox's operating-system boundary.

W2008's block (sitecustomize_block.py) is a Python audit hook: it sees what a Python process asks for, never what a
shell or any other native program asks the kernel for. So a command the table marks "namespace" runs inside a sealed
box made by bubblewrap (the Owner's decision C20 of 11 Dec, OD-N4: the development machine only), on top of everything
W2008's runner already does (the copy, the allowlist and PROTECTED_PATHS, the fixed table, contain.py's environment
built from nothing, its limits and process group) and W2907's refusals (a Python child inside still carries the block):

  * NETWORK: none. --unshare-all gives the box its own network namespace whose only interface is its own loopback; no
    host loopback port (the platform's server, the local model's runtime, any other service) and no outside address is
    reachable. The one stub endpoint OS-03b replays fixtures from is started INSIDE the box, on its loopback, on the
    port named by WS_STUB_PORT, and is told to the command as WS_STUB_ENDPOINT.
  * FILES: the system's read-only program folders (/usr, and /bin, /lib, /lib64, /sbin as the system lays them out),
    the interpreter's own folders read-only, the copy READ-ONLY at its own path, ONE writable work folder at its own
    path, a fresh /tmp and an EMPTY home on a tmpfs, a fresh /proc (the box's own processes only: the parent's
    /proc/<pid>/environ is not there) and a minimal /dev. Never the live tree, the data root, the four data roots or
    the real home: none is bound, and a bind that would reach one (a folder holding it) is refused.
  * ENVIRONMENT: --clearenv, then only contain.scrubbed_env's names (no key, no secret, no switch, no proxy setting),
    HOME and TMPDIR pointed inside the box, and the box's marker WS_IN_BOX=1 (merged round G27: a marker, never a
    proof on its own; a fixture that tries a way out also reads its user namespace and no-new-privileges flag).
  * PROCESSES: its own PID, IPC, UTS and user namespaces, no capability (--cap-drop ALL), its own session, ended with
    its parent (--die-with-parent). Review 2 (G07): NO NESTED USER NAMESPACE (--unshare-user --disable-userns): run as
    an ordinary account, a process in the box could otherwise make a user namespace of its own and be root in it
    (driven: `unshare -r` inside the box answered uid 0), the kernel surface most container escapes start from.

It REFUSES ("not evaluable here", never a weaker box) on Windows and any system that is not Linux, on the release
machine and wherever the runner refuses (WS_LOOP_WORKER), when bubblewrap is absent, and (review 2) when the
bubblewrap present cannot disable user namespaces inside the box (--disable-userns: bubblewrap 0.8 or later). Nothing
is installed by the platform: the Owner installs bubblewrap on the development machine (FU-2620). Nothing here
weakens W2907's block: a Python command inside the box still runs under it.

Merged round G72 (FU-2622): vitest_file is a namespace command too. Its box binds, read-only at their own real paths,
the tree's linked node_modules folders and Node's own install folder (runner.box_reads, passed as extra_ro): nothing
else of the live tree, so a candidate's test reads neither the parent's /proc/<pid>/environ (a fresh /proc) nor the
live tree's .env (never bound). Two things more, each the work folder's: vite bundles the app's config into
node_modules/.vite-temp, so a folder of the work folder is shown there, writable (work_at; the live node_modules gains
only that empty folder as its mount point), and Node's tools look localhost up, so the box has its OWN hosts file
(localhost only; the machine's /etc/hosts is never bound). Tried 2026-12-22 with the app's own vitest 3.2: a planted
test ran in the box and read neither the parent's environ nor the live .env. A test importing a workspace package
(node_modules/@workstation/*, a link into the live tree's packages/) does not resolve inside the box: the link's target
is never bound. Merged round G85 (FU-3021): it does now. The COPY's own packages/<name> is shown read-only at each
link's target (runner.box_packages, passed as copy_at), so the link resolves to the candidate's package and never the
live tree's; no build is made, because each workspace package vitest reads is its source (shared and auth name an
index.ts as their entry, and the app's vite.config.js routes @workstation/ui to packages/ui/src).

  availability()                  -> {available, why, bwrap}
  wrap(argv, copy, work, env, ...) -> the bubblewrap argv (pure; refused where a bind would reach a denied root)
  run(argv, copy, work, ...)      -> contain.run_argv's result, inside the box (used by the snoop fixture's guard)"""
from __future__ import annotations

import os
import pathlib
import shutil
import sys
from typing import Any, Dict, List, Optional

from agentic_core.sandbox import contain

BWRAP = "bwrap"
STUB_PORT_SETTING = "WS_STUB_PORT"
DEFAULT_STUB_PORT = 18089
HOME_IN_BOX = "/home/sandbox"
NOT_EVALUABLE = "not evaluable here"
SYSTEM_RO = ("/usr", "/bin", "/sbin", "/lib", "/lib64", "/lib32", "/libx32")
#  never /etc/passwd or /etc/group: the machine's account names are not the box's to read
ETC_RO = ("/etc/ld.so.cache", "/etc/ld.so.conf", "/etc/ld.so.conf.d", "/etc/alternatives", "/etc/localtime")
#  the flags the box is made with, each a reason above; --share-net never appears
FLAGS = ("--unshare-all", "--unshare-user", "--disable-userns", "--die-with-parent", "--new-session", "--cap-drop",
         "ALL", "--clearenv")


class Refused(ValueError):
    """The box will not be made, with the reason; nothing was started."""


def _linux() -> bool:
    return os.name == "posix" and sys.platform.startswith("linux")


def bwrap_path() -> Optional[str]:
    return shutil.which(BWRAP)


def _disables_userns(b: str) -> bool:
    """Review 2 (G07): whether this bubblewrap can disable user namespaces inside the box (--disable-userns, 0.8 or
    later), read NOW from its own --help (as availability is). False when it cannot be asked."""
    import subprocess
    try:
        r = subprocess.run([b, "--help"], capture_output=True, text=True, timeout=30, shell=False,
                           stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return False
    return "--disable-userns" in (r.stdout or "") + (r.stderr or "")


def availability() -> Dict[str, Any]:
    """Whether the namespace layer can run a command here, read NOW: {available, why, bwrap}."""
    if not _linux():
        return {"available": False, "bwrap": None,
                "why": f"{NOT_EVALUABLE}: the namespace layer is Linux's (bubblewrap); this system is {sys.platform}"}
    from agentic_core.sandbox import runner
    a = runner.availability()
    if not a["available"]:
        return {"available": False, "bwrap": None, "why": f"{NOT_EVALUABLE}: {a['why']}"}
    b = bwrap_path()
    if not b:
        return {"available": False, "bwrap": None,
                "why": (f"{NOT_EVALUABLE}: bubblewrap is absent on this machine (the Owner's decision C20: it is "
                        "installed on the development machine only)")}
    if not _disables_userns(b):
        return {"available": False, "bwrap": None,
                "why": (f"{NOT_EVALUABLE}: the bubblewrap at {b} cannot disable user namespaces inside the box "
                        "(--disable-userns, bubblewrap 0.8 or later), and a weaker box is never made")}
    return {"available": True, "bwrap": b, "why": "a Linux worker with bubblewrap"}


def _real(p: Any) -> str:
    return os.path.realpath(str(p))


def _inside(child: str, parent: str) -> bool:
    return child == parent or child.startswith(parent.rstrip(os.sep) + os.sep)


def denied(tree: Optional[pathlib.Path] = None) -> List[str]:
    """What the box never sees: the runner's denied roots (the live tree, this platform's tree, the data root, the real
    home, each data root the environment names)."""
    from agentic_core.sandbox import runner
    return runner._denied_roots(pathlib.Path(tree or runner.TREE))


def _check_bind(src: str, deny: List[str], what: str) -> None:
    """A bind is refused when it IS a denied root, lies inside one, or HOLDS one (binding a folder above the data root
    would show the data root)."""
    for d in deny:
        if _inside(src, d) or _inside(d, src):
            raise Refused(f"{what} ({src}) would reach a folder the box never sees ({d}), so no box is made")


def ro_prefixes(extra_ro: Optional[List[str]] = None) -> List[str]:
    """The folders the box binds read-only at their own real paths beside the system's: the interpreter's own folders
    and any extra read (extra_ro), each by its real path, less any already inside a system folder bound read-only.
    Merged round G92 (FU-2954): one list, the one wrap binds, so the snoop fixture's real-home leg is told exactly
    these (SNOOP_RO_PREFIXES): a virtual environment under /home makes bubblewrap lay the folders down to it on the
    empty home, and only those folders may be listed there."""
    pres = sorted({_real(p) for p in (sys.prefix, sys.base_prefix, sys.exec_prefix, sys.base_exec_prefix) if p}
                  | {_real(p) for p in (extra_ro or [])})
    #  one already bound read-only with the system's folders is not bound again
    return [p for p in pres if not any(_inside(p, s) for s in SYSTEM_RO if not os.path.islink(s))]


def stub_port() -> int:
    v = (os.environ.get(STUB_PORT_SETTING) or "").strip()
    if v.isdigit() and 1024 <= int(v) <= 65535:
        return int(v)
    return DEFAULT_STUB_PORT


def wrap(argv: List[str], *, copy: pathlib.Path, work: pathlib.Path, env: Dict[str, str],
         cwd: Optional[pathlib.Path] = None, tree: Optional[pathlib.Path] = None, bwrap: Optional[str] = None,
         extra_ro: Optional[List[str]] = None, work_at: Optional[List[tuple]] = None,
         own_hosts: bool = False, copy_at: Optional[List[tuple]] = None) -> List[str]:
    """The bubblewrap argv that runs `argv` in the box (see the module). Pure: nothing is started. The copy and the work
    folder are bound at their own paths (so the W2008 block's settings, written for the copy, stay true inside)."""
    if isinstance(argv, (str, bytes)) or not argv or not all(isinstance(a, str) for a in argv):
        raise Refused("a command in the box is an argv list of strings, never a shell line")
    deny = denied(tree)
    c, w = _real(copy), _real(work)
    _check_bind(c, deny, "the copy")
    _check_bind(w, deny, "the work folder")
    if _inside(c, w) or _inside(w, c):
        raise Refused("the copy and the work folder overlap, so the copy would not be read-only")
    out: List[str] = [bwrap or bwrap_path() or BWRAP, *FLAGS]
    #  review 1 (G07): the fresh mounts come FIRST - bubblewrap mounts in order, so a tmpfs laid on /tmp or /home after
    #  a bind beneath it (the interpreter's folder, the copy) would hide that bind
    out += ["--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", "/home", "--dir", HOME_IN_BOX]
    for d in SYSTEM_RO:
        if os.path.islink(d):
            out += ["--symlink", os.readlink(d), d]
        elif os.path.isdir(d):
            out += ["--ro-bind", d, d]
    for f in ETC_RO:
        out += ["--ro-bind-try", f, f]
    for pre in ro_prefixes(extra_ro):
        #  the interpreter's own folder may lie under a denied root (a home's virtual environment), as W2008's block
        #  lets it be read; it is refused only when binding it would SHOW a denied root (one inside it)
        for d in deny:
            if _inside(d, pre):
                raise Refused(f"the interpreter's folder ({pre}) holds a folder the box never sees ({d}), so no box "
                              "is made")
        out += ["--ro-bind", pre, pre]
    out += ["--ro-bind", c, c, "--bind", w, w]
    #  merged round G72 (FU-2622) - a folder OF THE WORK FOLDER shown, writable, at a path inside a read-only bind (vite
    #  writes its bundled config to node_modules/.vite-temp): the source is the work folder's, never the tree's, and the
    #  place it is shown at must already be a folder inside one of the read-only binds above
    for src, dst in (work_at or []):
        s, d = _real(src), _real(dst)
        if not _inside(s, w) or s == w:
            raise Refused(f"a writable folder shown in the box ({s}) is not inside the work folder, so no box is made")
        if not os.path.isdir(d) or not any(_inside(d, _real(r)) and d != _real(r) for r in (extra_ro or [])):
            raise Refused(f"a writable folder is shown only at a folder inside a read-only bind ({d}), so no box is made")
        out += ["--bind", s, d]
    #  merged round G85 (FU-3021, P15.14) - a folder OF THE COPY shown, read-only, at another path: a workspace
    #  package's link (node_modules/@workstation/<name>, read-only above) leads into the live tree's packages/,
    #  which the box never binds, so the COPY's own packages/<name> (the candidate's, never the live tree's) is shown
    #  at the link's target. The source lies inside the copy (by its real path); the place shown at never holds a
    #  denied root, nor the copy or the work folder
    for src, dst in (copy_at or []):
        s, d = _real(src), os.path.abspath(str(dst))
        if not _inside(s, c) or s == c:
            raise Refused(f"a folder shown from the copy ({s}) is not inside the copy, so no box is made")
        if any(_inside(x, d) for x in deny) or _inside(c, d) or _inside(d, c) or _inside(w, d) or _inside(d, w):
            raise Refused(f"a copy's folder would be shown over a denied root or another binding ({d}), so no box "
                          "is made")
        out += ["--ro-bind", s, d]
    if own_hosts:
        #  merged round G72 (FU-2622) - the box's OWN hosts file (localhost only, the box's own loopback): Node's tools
        #  look localhost up, and the machine's /etc/hosts (its names) is never bound
        hosts = pathlib.Path(w) / ".box_hosts"
        hosts.write_text("127.0.0.1 localhost\n::1 localhost\n", encoding="utf-8")
        out += ["--ro-bind", str(hosts), "/etc/hosts"]
    block = env.get("WS_SANDBOX_BLOCK")
    if block:
        b = _real(block)
        if not (_inside(b, w) or _inside(b, c)):
            _check_bind(b, deny, "the block's folder")
            out += ["--ro-bind", b, b]
    port = stub_port()
    inner = {k: v for k, v in env.items() if not contain.forbidden_name(k)}
    inner.update(HOME=HOME_IN_BOX, TMPDIR="/tmp", TEMP="/tmp", TMP="/tmp", WS_STUB_PORT=str(port),
                 WS_IN_BOX="1",
                 WS_STUB_ENDPOINT=f"http://127.0.0.1:{port}")
    for k in sorted(inner):
        out += ["--setenv", k, inner[k]]
    out += ["--chdir", _real(cwd or copy), "--"]
    return out + list(argv)


def run(argv: List[str], *, copy: pathlib.Path, work: pathlib.Path, extra_env: Optional[Dict[str, str]] = None,
        timeout: float = 120, tree: Optional[pathlib.Path] = None, cwd: Optional[pathlib.Path] = None,
        cpu_seconds: int = 120, address_mb: int = 4096) -> Dict[str, Any]:
    """One command in the box, through contain.run_argv (an environment built from nothing, limits, a timeout, capped
    output). Refused where the layer is not evaluable."""
    a = availability()
    if not a["available"]:
        raise Refused(a["why"])
    env = contain.scrubbed_env(str(work), extra_env)
    full = wrap(argv, copy=copy, work=work, env=env, cwd=cwd, tree=tree, bwrap=a["bwrap"])
    return contain.run_argv(full, str(cwd or copy), env, timeout, cpu_seconds=cpu_seconds, address_mb=address_mb)
