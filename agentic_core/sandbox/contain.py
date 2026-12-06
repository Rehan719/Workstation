"""W2008 (P7.8; merged round N05) - THE CHILD-PROCESS ENVELOPE, one module for every round that starts a process of its
own (the consolidation of 4 Dec 2026, section h: W2314, W2108, W2318 and the lab adopt it; the worker-only refusal stays
on the loop's sandbox, agentic_core/sandbox/runner.py).

A process started here:
  * is an argv list, never a shell (shell=False always; a string is refused);
  * runs with an environment BUILT FROM SCRATCH (scrubbed_env): PATH, a temporary HOME, the four data roots as fresh
    temporary folders, AI_DISABLE_LOCAL=1, and nothing else the caller does not name - no variable whose name ends in
    _KEY or carries TOKEN, SECRET or PASSWORD, no AI_ALLOW_EXTERNAL or other switch, no proxy setting (a named extra
    with one of those names is refused, never passed);
  * has resource limits on POSIX (setrlimit: CPU seconds and address space) and nice 19; on Windows a timeout only
    (said in the result's `limits`: no job object is made here);
  * has a timeout, and on it, or on the caller's stop, its whole process group is killed;
  * has its stdout and stderr each capped (1 MB by default) WHILE they are read: past the cap the bytes are read and
    dropped, so a child cannot fill this process's memory, and the result says it was cut.
Nothing here decides what may be run: the caller validates its argv (the sandbox's fixed table)."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Dict, List, Optional

CAP_BYTES = 1024 * 1024
POSIX = os.name == "posix"
SWITCHES = ("AUTH_ENABLED", "SELF_SERVE_SIGNUP", "SELF_SERVE_SIGNUP_ENABLED", "AI_ALLOW_EXTERNAL", "REAL_MONEY_ENABLED",
            "SOLE_TRADER_PACK_ENABLED")
DATA_ROOTS = ("DATA_DIR", "WORKSTATION_DATA_DIR", "WORKSTATION_UEG_PATH", "PROJECTS_DIR")
WINDOWS_LIMITS = "a timeout only on Windows: no CPU or memory limit is set there (no job object is made)"


class Refused(ValueError):
    """A process this envelope will not start, with the reason; nothing was started."""


def forbidden_name(name: str) -> Optional[str]:
    """Why a variable may never be handed to a contained process, or None."""
    up = str(name).upper()
    if up.endswith("_KEY") or up.endswith("KEY_ID") or any(w in up for w in ("TOKEN", "SECRET", "PASSWORD", "CREDENTIAL")):
        return "it names a key or a secret"
    if up in SWITCHES:
        return "it is one of the Owner's switches"
    if "PROXY" in up:
        return "it is a proxy setting"
    return None


def scrubbed_env(work: str, extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """An environment built from nothing for a process whose temporary folders live under `work` (made here): PATH as
    this process has it, HOME and the four data roots fresh, AI_DISABLE_LOCAL=1, and the caller's named extras, each
    checked by forbidden_name. Never a copy of os.environ."""
    env: Dict[str, str] = {"PATH": os.environ.get("PATH") or os.defpath, "AI_DISABLE_LOCAL": "1",
                           "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1", "LANG": "C.UTF-8"}
    if not POSIX:
        for k in ("SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT"):      # Windows starts no program without these
            if os.environ.get(k):
                env[k] = os.environ[k]
    for name in ("HOME",) + DATA_ROOTS:
        env[name] = tempfile.mkdtemp(prefix=name.lower() + "-", dir=work)
    if not POSIX:
        env["USERPROFILE"] = env["HOME"]
    env["TMPDIR"] = env["TEMP"] = env["TMP"] = tempfile.mkdtemp(prefix="tmp-", dir=work)
    for k, v in (extra or {}).items():
        why = forbidden_name(k)
        if why:
            raise Refused(f"the variable {k} is not handed to a contained process: {why}")
        env[str(k)] = str(v)
    return env


def _limits(cpu_seconds: int, address_mb: int):
    def _set() -> None:                                  # in the child, before it runs anything
        import resource
        os.setsid()
        os.nice(19)
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 5))
        if address_mb:
            b = address_mb * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_AS, (b, b))
    return _set


def _drain(stream, cap: int, out: Dict[str, Any]) -> None:
    kept, total = bytearray(), 0
    try:
        while True:
            chunk = stream.read(65536)
            if not chunk:
                break
            total += len(chunk)
            if len(kept) < cap:
                kept += chunk[:cap - len(kept)]
    finally:
        out["bytes"], out["total"] = bytes(kept), total


def _kill(p: subprocess.Popen) -> None:
    try:
        if POSIX:
            import signal
            os.killpg(p.pid, signal.SIGKILL)
        else:
            p.kill()
    except (OSError, ProcessLookupError):
        pass


def run_argv(argv: List[str], cwd: str, env: Dict[str, str], timeout: float, *, cpu_seconds: int = 600,
             address_mb: int = 8192, cap: int = CAP_BYTES, stop: Optional[threading.Event] = None) -> Dict[str, Any]:
    """Run one argv list in `cwd` with `env` exactly (scrubbed_env's), bounded as the module says. Returns {argv,
    exit, seconds, stdout, stderr (text, each capped), stdout_cut, stderr_cut, timed_out, stopped, limits}."""
    if isinstance(argv, (str, bytes)) or not argv or not all(isinstance(a, str) for a in argv):
        raise Refused("a contained process is an argv list of strings, never a shell line")
    if any("\0" in a for a in argv):
        raise Refused("an argument carries a NUL")
    kw: Dict[str, Any] = {}
    if POSIX:
        kw["preexec_fn"] = _limits(int(cpu_seconds), int(address_mb))
        limits = f"POSIX: CPU {int(cpu_seconds)} s, address space {int(address_mb)} MB, nice 19, its own session"
    else:
        kw["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        limits = WINDOWS_LIMITS
    t0 = time.monotonic()
    try:
        p = subprocess.Popen(argv, cwd=cwd, env=env, shell=False, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, **kw)
    except OSError as e:                         # a program this machine does not hold (the image holds no git)
        raise Refused(f"the program {os.path.basename(argv[0])} could not be started here "
                      f"({e.__class__.__name__}), so nothing ran") from None
    o: Dict[str, Any] = {}
    e: Dict[str, Any] = {}
    readers = [threading.Thread(target=_drain, args=(p.stdout, cap, o), daemon=True),
               threading.Thread(target=_drain, args=(p.stderr, cap, e), daemon=True)]
    for r in readers:
        r.start()
    timed_out = stopped = False
    while p.poll() is None:
        if time.monotonic() - t0 > timeout:
            timed_out = True
        elif stop is not None and stop.is_set():
            stopped = True
        if timed_out or stopped:
            _kill(p)
            break
        time.sleep(0.05)
    try:
        p.wait(timeout=30)
    except subprocess.TimeoutExpired:
        _kill(p)
    for r in readers:
        r.join(timeout=10)
    return {"argv": list(argv), "exit": p.returncode, "seconds": round(time.monotonic() - t0, 3),
            "stdout": o.get("bytes", b"").decode("utf-8", "replace"), "stderr": e.get("bytes", b"").decode("utf-8", "replace"),
            "stdout_cut": o.get("total", 0) > cap, "stderr_cut": e.get("total", 0) > cap,
            "timed_out": timed_out, "stopped": stopped, "limits": limits}


def python() -> str:
    """The interpreter a contained Python command runs under (this process's own)."""
    return sys.executable
