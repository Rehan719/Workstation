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
Nothing here decides what may be run: the caller validates its argv (the sandbox's fixed table).

W2904 (MCP-A04, merged round G10): spawn_pipes() starts one contained process whose stdin and stdout stay open as a
line-by-line conversation (the outbound MCP client's stdio session), under the same envelope: an argv list, the
scrubbed environment the caller built, the POSIX limits, its own process group killed on close. Every line read back
is bounded (read_line: at most `cap` bytes held, the rest of an over-long line read away and dropped), and stderr is
drained and capped. MCP_CLIENT, the outbound client's switch, is one of SWITCHES, so no contained process ever
receives it."""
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
            "SOLE_TRADER_PACK_ENABLED", "MCP_CLIENT",
            #  W3302 (AP-03; merged round G13): the protocol listeners' switches, off at launch (OD-P3, decision C13)
            "A2A_LISTEN", "AGUI_LISTEN",
            #  W3304 (AP-05; merged round G19): the one switch for anything sent to an agent-protocol peer, off
            "PEER_OUTBOUND",
            #  W3308, W3309 (AP-09, AP-10; merged round G32): the A2A client and A2A push notifications, each off
            "A2A_OUTBOUND", "A2A_PUSH",
            #  G94 (W3311; P17.12, P17.39): the private mesh between the Owner's own instances, off
            "MESH_PRIVATE",
            #  G42 (W3310, W3331; P17.11, P17.31): the entity lane, one entity's A2A acts toward another, off
            "A2A_ENTITIES",
            #  merged round G39 (OS-07a W3016, P15.18): each separate service's switch, off (agentic_core/adapters/
            #  service.py SERVICES; starting a service is the Owner's act at Sitting 1)
            "SERVICE_TWENTY", "SERVICE_ERPNEXT",
            #  G46 (P6.1 clause 2, P6.12): outside sign-in and an institution's launch, each off by default
            "OUTSIDE_SIGNIN_ENABLED", "QEP_LAUNCH_ENABLED",
            #  G34 (W3323, AP-24, P17.23): the ACP agent's face over stdio, off (P17.37 is the Owner's)
            "ACP_AGENT",
            #  W3326 (AP-27; merged round G35): signed inbound commerce webhooks, off (inbound only)
            "COMMERCE_WEBHOOKS",
            #  G97 (W3327, AP-28; P17.27): the payment processor's test API answered from recorded fixtures only, off
            "PROCESSOR_SANDBOX",
            #  W2913 (MCP-D01; merged round G23): MCP Apps on the read-only stdio surface, off (agentic_core/mcp/apps.py)
            "MCP_APPS",
            #  G95 (MCP-B02, P14.10): remote access to the read-only MCP surface, off (agentic_core/mcp/remote.py)
            "MCP_HTTP",
            #  merged round G27 (OS-03b W3010, OS-03c W3011, AP-23 W3322; P15.14): one switch per coding-agent adapter,
            #  off (agentic_core/adapters/agents/kit.py AGENTS; switching one on is the Owner's word, P15.20)
            "AGENT_OPENHANDS", "AGENT_OPENCODE", "AGENT_GEMINI_CLI", "AGENT_CODEX_CLI", "AGENT_GROK_BUILD",
            #  merged round G60 (P16.34-P16.38): the heavy tools, each off (agentic_core/adapters/service.py
            #  HEAVY_SERVICES and WORKERS; installing and starting each is the Owner's act at a Sitting)
            "SERVICE_CDC", "SERVICE_TIKA", "SERVICE_PM4PY", "WORKER_OPENLINEAGE", "WORKER_DUCKDB",
            #  G96 (P16.18, P16.27): a migration pull from a source's own system, off (agentic_core/adapters/pull.py;
            #  switching it on is the Owner's word)
            "MIGRATION_PULL_ENABLED",
            #  G149 (FU-3073): the operator's allowances of private addresses for a pull, unset; (FU-3074) the folder on
            #  another disk where the ledger's witnesses are kept, unset. Settings, not switches: neither is ever handed on
            "MIGRATION_OWN_NETWORKS", "INTEROP_WITNESS_DIR",
            #  G195 (FU-3530): which mandate and host each pull credential is for, unset; a setting, never handed on
            "MIGRATION_CREDENTIALS_FOR",
            #  merged round G98 (W3013, OS-04b; P15.15): the evaluation harness's own environment, off
            #  (agentic_core/lab/harness.py; installing and pinning it is the Owner's act at a Sitting)
            "WORKER_INSPECT_AI",
            #  G156 (FU-3447): whether the platform asks the Qur'an text's publisher for a text it does not keep yet, off
            #  (agentic_core/religious_domain/api.py text_refusal; switching it on is the Owner's word)
            "QURAN_TEXT_FETCH")
DATA_ROOTS = ("DATA_DIR", "WORKSTATION_DATA_DIR", "WORKSTATION_UEG_PATH", "PROJECTS_DIR")
WINDOWS_LIMITS = "a timeout only on Windows: no CPU or memory limit is set there (no job object is made)"


#  W2111 item 10 and W2904 (merged round G10) - the marks a contained process carries: the one scrubbed_env writes, and
#  the sandbox block's own settings. contained() reads them: a contained process never decides an approval, reinstates
#  an MCP row or makes a grant (the Owner's console acts refuse inside one)
CONTAINED_MARKER = "WS_CONTAINED"
CONTAINED_MARKERS = (CONTAINED_MARKER, "WS_SANDBOX_BLOCK", "WS_SANDBOX_NET", "WS_SANDBOX_DENY", "WS_SANDBOX_WRITE")


def contained(env: Optional[Dict[str, str]] = None) -> bool:
    """Whether this process (or the environment given) carries a contained process's marks."""
    e = os.environ if env is None else env
    return any(str(e.get(k) or "").strip() for k in CONTAINED_MARKERS)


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
                           "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1", "LANG": "C.UTF-8",
                           CONTAINED_MARKER: "1"}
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


#  merged round G72 (FU-2681, P14.13) - THE ONE NAMED RULE THAT HANDS A CONNECTOR'S CREDENTIAL TO ITS CHILD. scrubbed_env
#  refuses every variable named as a key or secret, and that rule is not weakened: hand_credential is the only exception,
#  and it is exact. A row of docs/MCP_SERVERS.json may name, as its credential_ref, only the machine variable
#  credential_name(its own id) (WS_MCP_CREDENTIAL_<ROW ID>): never another row's, never a switch, never any other
#  variable. At launch its value is read from the machine environment, by that name, and handed to that row's child alone
#  as HANDED_AS (MCP_SERVER_CREDENTIAL), after the environment is built from nothing; the result names the variable read
#  and the name handed, never the value. Nothing is admitted before the audit and no named connector exists before launch
#  (the Owner's C15), so no row names one in this tree; the guard (test_fu2681_) plants a synthetic row and a made-up
#  value.
CREDENTIAL_PREFIX = "WS_MCP_CREDENTIAL_"
HANDED_AS = "MCP_SERVER_CREDENTIAL"
_CRED_ROW = __import__("re").compile(r"[A-Za-z0-9_]{1,48}")


def credential_name(row_id: Any) -> str:
    """The one machine variable a row's credential is read from: WS_MCP_CREDENTIAL_<ROW ID, upper case>."""
    if not isinstance(row_id, str) or not _CRED_ROW.fullmatch(row_id):
        raise Refused("a credential is named only for a row id of letters, digits and underscores")
    return CREDENTIAL_PREFIX + row_id.upper()


def hand_credential(env: Dict[str, str], *, row_id: Any, credential_ref: Any) -> Dict[str, str]:
    """FU-2681 - hand exactly this row's credential to exactly the child whose environment `env` is (built by
    scrubbed_env), as HANDED_AS. Refused (nothing handed) when credential_ref is not credential_name(row_id), names a
    switch, the machine holds no value by that name, or the environment already carries a credential. Returns
    {row, read_from, handed_as}: names only."""
    want = credential_name(row_id)
    if credential_ref != want:
        raise Refused(f"row {row_id} names a credential other than its own ({want}); nothing is handed")
    if want.upper() in SWITCHES or HANDED_AS.upper() in SWITCHES:
        raise Refused("a credential is never a switch")
    if any(str(k).upper() == HANDED_AS or str(k).upper().startswith(CREDENTIAL_PREFIX) for k in env):
        raise Refused("the child's environment already carries a credential; one child receives one row's only")
    value = os.environ.get(want)
    if not isinstance(value, str) or not value.strip():
        raise Refused(f"the machine holds no value for {want}; nothing is launched")
    env[HANDED_AS] = value
    return {"row": str(row_id), "read_from": want, "handed_as": HANDED_AS}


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


class Pipes:
    """One contained process spoken to line by line (spawn_pipes). send() writes one line; read_line() waits at most
    `timeout` seconds for the next one and holds at most `cap` bytes of it; close() kills the whole process group."""

    def __init__(self, p: subprocess.Popen, cap: int, limits: str):
        import queue
        self._p, self._cap, self.limits = p, int(cap), limits
        self._q: "queue.Queue" = queue.Queue(maxsize=64)
        self._err: Dict[str, Any] = {}
        self.t0 = time.monotonic()
        self._reader = threading.Thread(target=self._read, daemon=True)
        self._reader.start()
        self._errs = threading.Thread(target=_drain, args=(p.stderr, CAP_BYTES, self._err), daemon=True)
        self._errs.start()

    def _read(self) -> None:
        out = self._p.stdout
        try:
            while True:
                line = out.readline(self._cap + 1)
                if not line:
                    break
                if len(line) > self._cap and not line.endswith(b"\n"):
                    while line and not line.endswith(b"\n"):        # an over-long line: read away, kept as nothing
                        line = out.readline(65536)
                    self._q.put(("over", b""))
                    continue
                self._q.put(("line", line.rstrip(b"\r\n")))
        except (OSError, ValueError):
            pass
        finally:
            self._q.put(("end", b""))

    def send(self, line: bytes) -> bool:
        """One line written and flushed; False when the process no longer reads (it ended, or closed its stdin)."""
        try:
            self._p.stdin.write(line if line.endswith(b"\n") else line + b"\n")
            self._p.stdin.flush()
            return True
        except (OSError, ValueError):
            return False

    def read_line(self, timeout: float):
        """("line", bytes) | ("over", b"") for a line past the cap | ("end", b"") | ("timeout", b"")."""
        import queue
        try:
            kind, b = self._q.get(timeout=max(0.0, float(timeout)))
        except queue.Empty:
            return "timeout", b""
        if kind == "end":
            self._q.put(("end", b""))                      # every later read says the end too
        return kind, b

    def alive(self) -> bool:
        return self._p.poll() is None

    def close(self) -> Dict[str, Any]:
        """The process group killed (if still running), the pipes closed; {exit, seconds, stderr, stderr_cut}."""
        for s in (self._p.stdin,):
            try:
                s.close()
            except (OSError, ValueError):
                pass
        try:
            self._p.wait(timeout=1)                      # its stdin closed: a well-behaved server ends by itself
        except subprocess.TimeoutExpired:
            pass
        _kill(self._p)                                   # the whole group, whatever the server left behind
        try:
            self._p.wait(timeout=30)
        except subprocess.TimeoutExpired:
            _kill(self._p)
        self._errs.join(timeout=5)
        return {"exit": self._p.returncode, "seconds": round(time.monotonic() - self.t0, 3),
                "stderr": self._err.get("bytes", b"").decode("utf-8", "replace"),
                "stderr_cut": self._err.get("total", 0) > CAP_BYTES, "limits": self.limits}


def spawn_pipes(argv: List[str], cwd: str, env: Dict[str, str], *, cpu_seconds: int = 60, address_mb: int = 2048,
                cap: int = CAP_BYTES) -> Pipes:
    """W2904 - one contained process kept open for a line-by-line conversation: an argv list (never a shell), `env`
    exactly (scrubbed_env's), the POSIX limits, its own process group; stdin and stdout piped, stderr drained and
    capped. The caller validates the argv and closes it (Pipes.close) whatever happens."""
    if isinstance(argv, (str, bytes)) or not argv or not all(isinstance(a, str) for a in argv):
        raise Refused("a contained process is an argv list of strings, never a shell line")
    if any("\0" in a for a in argv):
        raise Refused("an argument carries a NUL")
    for k in env:
        if str(k).upper() in SWITCHES:
            raise Refused(f"the variable {k} is not handed to a contained process: it is one of the Owner's switches")
    kw: Dict[str, Any] = {}
    if POSIX:
        kw["preexec_fn"] = _limits(int(cpu_seconds), int(address_mb))
        limits = f"POSIX: CPU {int(cpu_seconds)} s, address space {int(address_mb)} MB, nice 19, its own session"
    else:
        kw["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        limits = WINDOWS_LIMITS
    try:
        p = subprocess.Popen(argv, cwd=cwd, env=env, shell=False, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, bufsize=0, **kw)
    except OSError as e:
        raise Refused(f"the program {os.path.basename(argv[0])} could not be started here "
                      f"({e.__class__.__name__}), so nothing ran") from None
    return Pipes(p, cap, limits)
