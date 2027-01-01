"""
Workstation environment configuration.

Validates required env vars at startup and surfaces missing config clearly.
Provides a single source of truth for all runtime settings.

Usage:
    from agentic_core.config import settings
"""
from __future__ import annotations

import os
import warnings
from dataclasses import dataclass, field


def _positive_int_env(name: str, default: int) -> int:
    """W2100 - a whole number above zero from the environment, or the default (a bad value never stops the boot)."""
    try:
        v = int(str(os.getenv(name, "")).strip() or default)
    except ValueError:
        return default
    return v if v > 0 else default


@dataclass(frozen=True)
class Settings:
    #  A SECRET FIELD IS NEVER PRINTED (repr=False). A failing assertion printed this object, keys included, into a
    #  test log; a field whose name says it is a secret is left out of the printed form, and a guard computes that.
    # AI providers — at least one should be set in production
    anthropic_api_key: str = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY", ""), repr=False)
    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""), repr=False)
    ollama_base_url: str = field(default_factory=lambda: os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"))
    #  W704 - the Quran Foundation content API. Both are held on the server only and neither is ever printed;
    #  the reading module reads them from the environment at the call. Pre-production unless the Owner sets otherwise.
    quran_foundation_client_id: str = field(default_factory=lambda: os.getenv("QURAN_FOUNDATION_CLIENT_ID", ""), repr=False)
    quran_foundation_client_secret: str = field(default_factory=lambda: os.getenv("QURAN_FOUNDATION_CLIENT_SECRET", ""), repr=False)
    quran_foundation_env: str = field(default_factory=lambda: os.getenv("QURAN_FOUNDATION_ENV", "prelive"))

    # Auth
    auth_enabled: bool = field(default_factory=lambda: os.getenv("AUTH_ENABLED", "false").lower() == "true")
    jwt_secret: str = field(default_factory=lambda: os.getenv("JWT_SECRET", ""), repr=False)
    # SECURITY: no hardcoded default — empty means "unset"; the auth bootstrap generates a random
    # admin password and self-heals from this env var once set (agentic_core/auth/core.py).
    admin_password: str = field(default_factory=lambda: os.getenv("ADMIN_PASSWORD", ""), repr=False)

    # CORS — comma-separated allowed origins; "*" set on purpose allows all (dev only). W1712 (FU-1855): unset or
    # empty is the local default (localhost, 127.0.0.1 and [::1] on any port: request_guard.cors_arguments), not "*"
    cors_origins: list[str] = field(default_factory=lambda: [
        o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()
    ])

    # Storage
    data_dir: str = field(default_factory=lambda: os.getenv("DATA_DIR", "data"))
    projects_dir: str = field(default_factory=lambda: os.getenv("PROJECTS_DIR", "data/projects"))

    # Gateway
    gateway_rpm: int = field(default_factory=lambda: int(os.getenv("GATEWAY_RPM", "20")))
    #  W2100 (P8.1) - the days an answered support ticket nobody confirmed is read as closed_unconfirmed (never as
    #  resolved): the Owner's setting, 30 unless set; a value that is not a whole number above zero reads 30
    support_unconfirmed_close_days: int = field(default_factory=lambda: _positive_int_env("SUPPORT_UNCONFIRMED_CLOSE_DAYS", 30))
    #  W2002 (P7.2) - default_model is no longer a field with a default: it is the property below, read at each call

    # Environment
    environment: str = field(default_factory=lambda: os.getenv("ENVIRONMENT", "development"))

    @property
    def default_model(self) -> str:
        """W2002 (P7.2) - the runtime role's model as the Owner's setting names it now (WS_MODEL_RUNTIME_SMALL; DEFAULT_MODEL
        and CLAUDE_MODEL, its aliases for one release, are refused since G83, FU-2231), or "" when none is named. There is no default."""
        from agentic_core.ai.model_roles import model_for
        return model_for("runtime_small") or ""

    @property
    def is_production(self) -> bool:
        return self.environment.lower() in ("production", "prod")

    @property
    def has_ai_provider(self) -> bool:
        return bool(self.anthropic_api_key or self.openai_api_key)

    def validate(self) -> list[str]:
        """Return a list of validation warnings (not errors — degraded mode is acceptable)."""
        issues = []
        if not self.has_ai_provider:
            #  ledger v17 (FU-968) - this said the AI features stop without an external key. They do not: an
            #  owned local model serves when reachable, and the native floor always answers.
            issues.append("No external AI key is configured (ANTHROPIC_API_KEY / OPENAI_API_KEY), so external "
                          "accelerants cannot be used. The owned local model and the native floor are unaffected.")
        if self.is_production and "*" in self.cors_origins:
            issues.append("CORS is set to '*' in production. Set CORS_ORIGINS to specific frontend domains.")
        if self.is_production and not self.auth_enabled:
            issues.append("AUTH_ENABLED is false in production. Consider enabling JWT auth.")
        if self.is_production and self.auth_enabled and not self.admin_password:
            #  W1191 - this told the operator to put the password in an environment variable, where the container's
            #  configuration would show it: the release machine's password is set on the machine, read twice and
            #  kept only as a hash (docs/DEPLOYMENT.md, step 7)
            issues.append("Sign-in is on in production: the admin's password is the one set on the machine with "
                          "`python -m agentic_core.auth.set_password admin`; until it is set, the bootstrap admin's is "
                          "random and no one is told it.")
        return issues


settings = Settings()


#  W753 (FU-1048, the Owner's ruling of 2026-10-14) - WHOSE A NEW RECORD IS WHILE SIGN-IN IS OFF. A single-user
#  deployment serves one person, and every entity it made carried the label below, which an owner-name read then
#  sorted with the test-era entities. A NEW entity record carries this identity instead; a record already made is
#  never rewritten (its reader labels it at the read). It is read from the environment at each call, as AUTH_ENABLED
#  is, and no person's name is written in the code: unset, it is the role word.
SINGLE_USER_LABEL = "default"
SINGLE_USER_OWNER_ENV = "WORKSTATION_OWNER_ID"
SINGLE_USER_OWNER_ROLE = "owner"


def single_user_owner() -> dict:
    """The owner a new record carries while sign-in is off, and where that identity came from:
    {"owner_id", "source": "configured" | "role_word", "basis"}. The old label is not an identity, so a setting
    equal to it is read as no setting."""
    raw = os.getenv(SINGLE_USER_OWNER_ENV, "")
    val = raw.strip()[:80] if isinstance(raw, str) else ""
    if val and val != SINGLE_USER_LABEL:
        return {"owner_id": val, "source": "configured",
                "basis": f"the single-user owner configured for this deployment ({SINGLE_USER_OWNER_ENV})"}
    return {"owner_id": SINGLE_USER_OWNER_ROLE, "source": "role_word",
            "basis": (f"{SINGLE_USER_OWNER_ENV} is not set to an identity, so the record carries the role word "
                      f"'{SINGLE_USER_OWNER_ROLE}': the one person this single-user deployment serves (no name is "
                      f"written in the code)")}


def read_text_steady(path) -> str:
    """A file's text (UTF-8). On Windows a read that meets another writer's atomic replace is refused for that moment, which says nothing
    about the file: it is asked again for about a fifth of a second, and one that stays refused is raised as it was."""
    import time
    from pathlib import Path
    for attempt in range(6):
        try:
            return Path(path).read_text(encoding="utf-8")
        except PermissionError:
            if attempt == 5:
                raise
            time.sleep(0.015 * (attempt + 1))
    raise AssertionError("not reached")


def atomic_write_json(path, data, indent: int = 2, *, newline=None, final_newline: bool = False) -> None:
    """Atomic JSON write (the W241 pattern from ai/memory.py, shared): write to a temp file in the
    SAME directory, then os.replace() it in — atomic on Windows and POSIX — so a reader never
    observes a half-written file and a crash cannot truncate the live store. The heartbeat writes
    stores in the background while API handlers write the same files; bare write_text() interleaves
    and corrupts under that concurrency (the documented memory.json/UEG incident).

    G67 (FU-2884; the Owner's laptop sitting of 2026-12-20): a TRACKED file written by a command keeps its own convention
    on Windows and POSIX alike: newline="\n" writes LF (no CRLF translation on Windows) and final_newline=True ends the
    file with one newline, as the repository's JSON files are. The defaults are unchanged for every store."""
    import json as _json
    import os as _os
    import tempfile as _tempfile
    from pathlib import Path as _Path
    p = _Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = _tempfile.mkstemp(dir=str(p.parent), prefix=f".{p.name}.", suffix=".tmp")
    try:
        with _os.fdopen(fd, "w", encoding="utf-8", newline=newline) as f:
            _json.dump(data, f, indent=indent)
            if final_newline:
                f.write("\n")
            #  W1517 (FU-1912 to FU-1920) - FLUSHED AND FSYNCED BEFORE IT IS PUT IN PLACE: the temporary file's bytes
            #  reach the disk before os.replace names it the store, so a machine that stops just after the replace
            #  does not find the store named and empty. A write that fails anywhere before the replace removes the
            #  temporary file and leaves the old file whole.
            f.flush()
            _os.fsync(f.fileno())
        # W348/W349 — Windows os.replace raises PermissionError under reader/writer contention
        # (a sharing violation, transient): the Round-10 concurrency audit measured 170/200
        # writes DYING on it (money-shaped loss — purchases charged-then-crashed, recognised
        # revenue destroyed). Bounded retry with backoff makes the replace robust; a persistent
        # failure still raises honestly.
        import time as _time
        for _attempt in range(12):
            try:
                _os.replace(tmp, str(p))
                break
            except PermissionError:
                if _attempt == 11:
                    raise
                _time.sleep(0.01 * (_attempt + 1))
    except Exception:
        try:
            _os.unlink(tmp)
        except OSError:
            pass
        raise


# W371 — a SECOND `store_lock` (a contextmanager) used to live here, shadowed by the class below
# (a later definition wins), so it was dead code that still read as the implementation. It has been
# removed: two implementations of one primitive is how the class of defect fixed in W368 arises —
# one copy gets hardened and the other silently does not.


class StoreUnavailable(RuntimeError):
    """W472 (P1.15, the store class W442→W468) — a JSON store that EXISTS but cannot be read whole. Every writer
    that meets it saves nothing and the caller says so; it is never answered as empty, as defaults, or as a valid
    prefix (each of those, written back, replaced the store: the ledger W468, the revenue events W467, the owner
    payments W465 — and the roster, the compliance history, the overrides, the portfolio and the UEG chain here)."""

    def __init__(self, path, problem: str):
        from pathlib import Path as _Path
        self.path = str(path)
        self.problem = problem
        super().__init__(f"{_Path(path).name} could not be read whole ({problem}) — nothing was written")
        _strict_read_refused(_Path(path).name, problem)          # W2107 (merged round G06): one hook, never raises


def _strict_read_refused(name: str, problem: str) -> None:
    """W2107 (P8.7 clause 3; merged round G06) - a store the strict reader refused is an event of ATS's intake
    (agentic_core/ops/intake.py): queued in this process, never raised, nothing written; named by the file's name and
    the kind of refusal only."""
    try:
        from agentic_core.ops import intake as _intake2107
        _intake2107.note("strict_read", f"store:{name}", str(problem).split(":", 1)[0].split("(", 1)[0].strip()[:60])
    except Exception:                                    # noqa: BLE001 - a refusal is never failed by its note
        pass


def read_json_strict(path, missing, expect=None):
    """W472 — the ONE strict read a writer uses. A file that does not exist is a new store (`missing`, deep-copied,
    or called when callable). A file that exists is read whole or refused with StoreUnavailable: a byte-order mark,
    bytes that are not UTF-8, text that is not JSON, a non-finite number (NaN/Infinity), a nesting too deep to parse,
    a value not of `expect`'s type, or a file the OS would not hand over after retries (a sharing violation that
    lasts). A file seen missing during another writer's replace is retried, not read as new."""
    import codecs as _codecs
    import copy as _copy
    import json as _json
    import time as _time
    from pathlib import Path as _Path
    p = _Path(path)

    def _new():
        return missing() if callable(missing) else _copy.deepcopy(missing)

    raw = None
    for attempt in range(5):
        try:
            if not p.exists():
                if attempt == 0:
                    return _new()
                _time.sleep(0.05)                 # seen missing while a replace was in flight: look again
                if not p.exists():
                    return _new()
            raw = p.read_bytes()
            break
        except FileNotFoundError:
            if attempt == 4:
                return _new()
            _time.sleep(0.05)
        except PermissionError as e:
            if attempt == 4:
                raise StoreUnavailable(p, f"stayed locked by another process ({e.__class__.__name__})") from e
            _time.sleep(0.05 * (attempt + 1))
        except OSError as e:
            raise StoreUnavailable(p, f"{e.__class__.__name__}: {str(e)[:80]}") from e
    if raw is None:
        return _new()
    if raw.startswith(_codecs.BOM_UTF8):
        raise StoreUnavailable(p, "a byte-order mark in front of the JSON")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        raise StoreUnavailable(p, f"not valid UTF-8 (byte {e.start})") from e

    def _no_constant(name):
        raise ValueError(f"a non-finite number ({name})")

    try:
        data = _json.loads(text, parse_constant=_no_constant)
    except RecursionError as e:
        raise StoreUnavailable(p, "nested too deep to parse") from e
    except ValueError as e:
        raise StoreUnavailable(p, f"not valid JSON: {str(e)[:80]}") from e
    if expect is not None and not isinstance(data, expect):
        want = getattr(expect, "__name__", str(expect))
        raise StoreUnavailable(p, f"wrong shape: a {type(data).__name__}, expected a {want}")
    return data


#  W577 (FU-298 / FU-075) — `load_json_tolerant` WAS HERE AND IS GONE.
#
#  W575 kept it deliberately and wrote the reason into the function: its purpose was that a corrupt
#  cache must not take a live subsystem down, and "the twelve readers that call it" were the stated
#  condition for keeping it. THAT CONDITION IS WHAT THIS ROUND REMOVED, so the deletion is the
#  retention decision being honoured rather than reversed. Nothing about the W575 reasoning was wrong
#  except one conflation: deleting this wrapper was read as making its readers STRICT, and it never
#  was. The function's whole body delegated to `read_json_reported` and logged. Every caller now
#  calls that directly, which is EQUALLY TOLERANT - no subsystem goes down - and additionally hands
#  the caller the reason, so the reader can state it instead of a log line nobody reads.
#
#  REACHABILITY, as P2.18 clause (2) requires of a removal: zero calls and zero imports across
#  agentic_core (a per-line scan with comments and docstrings separated, not a bare grep), zero in
#  scripts/ and apps/, no dynamic reference (no getattr on this module and no string naming it), and
#  not re-exported from any package __init__. The suite's own uses were converted in the same commit,
#  INCLUDING one inside a generated subprocess script where the name lives in a string literal and no
#  import error would ever have surfaced it.


def read_json_reported(path, default):
    """Read a store TOLERANTLY and report whether it could be read whole: `(value, unreadable_reason)`.

    W506 (P2.4/FU-075) - the read-only readers used `load_json_tolerant`, which returns the recoverable prefix
    of a truncated store or the caller's default and says NOTHING. So a summary built on a partial store
    reported a smaller number and nobody was told, and the reader could not tell "empty" from "unreadable".

    Making those readers STRICT was the obvious move and the wrong one: 18 call sites, mostly list and summary
    endpoints, would answer 500 whenever a store was truncated - a silent wrong answer traded for an outage.

    So the VALUE keeps the tolerant behaviour (nothing goes down) and the REASON travels with it, so a caller
    can state that the figure it just printed is incomplete. `reason` is None when the store was read whole or
    is simply absent; a missing store is not an error.

    The same shape as this repo's existing `roster_unavailable` and the ledger's `load_error`, deliberately.
    """
    import json as _json
    from pathlib import Path as _Path
    p = _Path(path)
    if not p.exists():
        return default, None
    try:
        return _json.loads(p.read_text(encoding="utf-8")), None
    except OSError as e:
        return default, f"the store could not be opened ({e.__class__.__name__}: {e})"
    except UnicodeDecodeError as e:
        return default, f"the store is not valid UTF-8 ({e})"
    except _json.JSONDecodeError as e:
        try:
            raw = p.read_text(encoding="utf-8", errors="replace")
            val, end = _json.JSONDecoder().raw_decode(raw.lstrip())
            return val, (f"the store is not valid JSON ({e.msg} at line {e.lineno}); a recoverable prefix of "
                         f"{end} of {len(raw)} characters was used, so anything after it is MISSING from this "
                         f"result")
        except Exception:
            return default, (f"the store is not valid JSON ({e.msg} at line {e.lineno}) and no prefix could be "
                             f"recovered, so this result is the caller's default and holds none of the stored "
                             f"data")


_STORE_THREAD_LOCKS: dict = {}
_STORE_HANDOFF: dict = {}          # lock file path -> (until when this process lets a waiter go first, its token)
_STORE_LOCKS_GUARD = None
_HANDOFF_FOR = 0.25                # how long a releasing process lets a marked waiter go first (s)
#  The 40 s ceiling (four timeouts) is for background work. A request's thread is held for as long as it waits, and a
#  client or proxy gives up long before 40 s, so inside a request the wait while the lock changes hands is capped at
#  the timeout plus this grace - 15 s at the default - and the request is answered with its retryable refusal.
_REQUEST_GRACE = 5.0
#  The lock file's bytes, ASCII text. Byte 0 is a marker the holder writes. The 16 hex digits after it are a random
#  token the holder writes when it takes the lock, and the 16 after those a random stamp each waiter writes while it
#  waits. Neither says who anyone is: they only tell a releaser that someone waited, and tell it when another process
#  has taken the lock after it.
_HOLDER_AT, _WAITER_AT, _TOKEN_LEN = 1, 17, 16
#  PR 479 (Windows CI) - the byte Windows locks (a byte-range lock; flock on POSIX locks the whole file, and a read of a
#  flocked file is never refused). It was byte 0, inside the file, so while one process held a store's lock every other
#  reader of the whole lock file - a test's scan of the data folder, a backup, a scanner - was refused (EACCES, a lock
#  violation). It lies far past the bytes above: Windows lets a range past the end of a file be locked, and no read of
#  the file's own bytes meets it. Under 2**31, as the C runtime's _locking reads its offset as a 32-bit long.
_OS_LOCK_AT = 1 << 30


def _in_request() -> bool:
    """True inside an HTTP request (the ops middleware gave it an id). Read without importing: config is imported
    first, and a process that never served a request has no such module loaded."""
    import sys
    m = sys.modules.get("agentic_core.ops.observations")
    try:
        return bool(m is not None and m.current_request_id())
    except Exception:                       # noqa: BLE001 - never raises into a writer
        return False


def _set_handoff(key: str, until: float, token: bytes) -> None:
    """Remember a hand-over, and drop every one already over: an entry lives at most _HANDOFF_FOR seconds past the
    last release of a contended store, so the dict holds only the stores contended in the last quarter second."""
    import time as _time
    now = _time.monotonic()
    for k in [k for k, v in list(_STORE_HANDOFF.items()) if v[0] <= now]:
        _STORE_HANDOFF.pop(k, None)
    _STORE_HANDOFF[key] = (until, token)


class _PathLock:
    """One store path's in-process state: the RLock that orders this process's threads, and - read and written only by
    the thread holding that RLock - the OS lock it holds: its fd, how deeply it is entered, its token, the waiter stamp
    it saw, and the process and asyncio task that took it."""
    __slots__ = ("rlock", "fd", "depth", "token", "seen", "pid", "task")

    def __init__(self):
        import threading
        self.rlock = threading.RLock()
        self.fd, self.depth, self.token, self.seen, self.pid, self.task = None, 0, b"", b"", 0, None


def _current_task():
    """The running asyncio task, or None. Two coroutines on one event loop share a thread, so the thread's RLock does
    not tell them apart; only the task that took the OS lock re-enters it."""
    import sys
    aio = sys.modules.get("asyncio")
    if aio is None:
        return None
    try:
        return aio.current_task()
    except RuntimeError:                    # no running loop in this thread
        return None


def _thread_lock_for(path) -> "_PathLock":
    import threading
    global _STORE_LOCKS_GUARD
    if _STORE_LOCKS_GUARD is None:
        _STORE_LOCKS_GUARD = threading.Lock()
    key = os.path.abspath(str(path))        # one entry however the path is spelt, so a nested entry finds its outer one
    with _STORE_LOCKS_GUARD:
        lk = _STORE_THREAD_LOCKS.get(key)
        if lk is None:
            lk = _STORE_THREAD_LOCKS[key] = _PathLock()
        return lk


def _os_try_lock(fd: int) -> bool:
    """Take the OS lock on `fd` without waiting: True when taken, False when another open file holds it. Any other
    failure raises. POSIX flock belongs to the open file, so two opens of one path conflict even in one process."""
    import errno as _errno
    if os.name == "nt":
        import msvcrt
        os.lseek(fd, _OS_LOCK_AT, os.SEEK_SET)
        try:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            return True
        except OSError as e:
            if e.errno in (_errno.EACCES, _errno.EDEADLK, getattr(_errno, "EDEADLOCK", 36)):
                return False
            raise
    import fcntl
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except BlockingIOError:
        return False


def _os_unlock(fd: int) -> None:
    if os.name == "nt":
        import msvcrt
        os.lseek(fd, _OS_LOCK_AT, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
    else:
        import fcntl
        fcntl.flock(fd, fcntl.LOCK_UN)


def _new_token() -> bytes:
    import random as _random
    return b"%016x" % _random.getrandbits(64)


def _lock_bytes(fd: int, at: int, data: bytes = b"") -> bytes:
    """Write `data` at `at` (when given), else read the token there; b"" for a file too short or unreadable."""
    try:
        os.lseek(fd, at, os.SEEK_SET)
        if data:
            os.write(fd, data)
            return data
        return os.read(fd, _TOKEN_LEN)
    except OSError:
        return b""


class store_lock:
    """§12/§8 (W348/W349/W351) — a per-store CROSS-PROCESS + cross-thread lock guarding the whole
    load→modify→write critical section of a hot JSON store. The atomic_write_json primitive stops a
    reader seeing a half-written file, but does NOT stop two writers each doing load→modify→write
    and the second clobbering the first (the audit reproduced ~89% recognised-revenue loss and a
    marketplace oversell under concurrent writers). This lock serialises that section.

    In-process: a per-path threading.RLock. Cross-process (production uvicorn workers + the heartbeat process): an
    OS lock held by the kernel on "<store>.lock" (flock on POSIX, a byte-range lock past the file's end on Windows),
    polled with a bounded timeout and released in __exit__. The kernel lets go of it when its holder dies, however
    it dies, so no lock is ever stale and nothing is ever broken: the lock file is created once and never removed, so no
    process can delete a lock another holds. Honest failure: a lock still held at the timeout raises TimeoutError —
    logged, never a silent deadlock and never a write without the lock. Use via `with store_lock(path): ...`.

    PR 479 review 3 - this replaced an O_EXCL lockfile that a waiter removed once it looked stale. Each of three
    reviews found a race in that breaking which gave a money store two holders; with a kernel lock there is nothing
    to break. `stale_after` is accepted and ignored, so callers that pass it keep working.

    Re-entrant: the thread (and asyncio task) that holds a store's lock may take it again; the OS lock is let go only
    at the outermost exit. The lock file's fd is not inherited by a subprocess (Python opens it close-on-exec, and
    subprocess closes the rest); a child made by a bare fork() inside a held section shares the parent's open file,
    so it never unlocks it.

    Where it holds: a local disk on Linux, macOS and Windows, and a folder shared by containers of one host (one
    kernel). Not promised: DATA_DIR on a network filesystem. Linux NFS turns flock into a byte-range lock through the
    NFS lock manager, which separates hosts only when that is running (a `nolock` mount keeps it on one machine), and
    is held per process rather than per open file; macOS refuses flock on some network mounts, and that failure is
    raised (the write is refused, never made without the lock). Every process that writes the stores keeps DATA_DIR on
    one machine's own disk."""

    def __init__(self, path, timeout: float = 10.0, stale_after: float = 30.0):
        from pathlib import Path as _P
        self._store = _P(path)
        self._lockpath = self._store.with_suffix(self._store.suffix + ".lock")
        self._timeout = timeout
        self._entry = _thread_lock_for(path)
        self._tlock = self._entry.rlock
        #  PR 479 (Windows CI) - FAIR HAND-OVER. A process that released the lock took it straight back in its next
        #  cycle while every waiter only looked again after its poll sleep, so one process ran its whole batch while
        #  the others waited out the timeout and refused to write. A waiter stamps the lock file while it waits; a
        #  holder that finds a new stamp at release steps aside, for at most _HANDOFF_FOR, until another process has
        #  taken the lock (its token in the file changes).

    def _step_aside(self, fd: int):
        import time as _time
        until, mine = _STORE_HANDOFF.pop(str(self._lockpath), (0.0, b""))
        while _time.monotonic() < until and _lock_bytes(fd, _HOLDER_AT) == mine:
            _time.sleep(0.003)

    def _give_up(self, fd):
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
        self._tlock.release()

    def _refuse(self, started: float, what: str):
        import logging, time as _time
        logging.getLogger("config.store_lock").error(
            "store_lock timeout on %s after %.1fs (%s) — refusing to write unserialised",
            self._lockpath, _time.monotonic() - started, what)
        raise TimeoutError(f"store_lock timeout on {self._lockpath.name}")

    def __enter__(self):
        import random as _random, time as _time
        started = _time.monotonic()
        #  The timeout says the HOLDER is stuck, not that the store is busy: while the lock keeps changing hands the
        #  deadline moves on, up to a hard ceiling - four timeouts for background work, the timeout plus the request
        #  grace inside a request - after which the write is still refused. The ceiling counts from here, so the wait
        #  for this process's other threads and the wait for the OS lock share it.
        ceiling = started + (min(4 * self._timeout, self._timeout + _REQUEST_GRACE) if _in_request()
                             else 4 * self._timeout)
        #  Review 2 - THE IN-PROCESS WAIT IS BOUNDED TOO. It waited on the thread lock with no timeout, so a holder in
        #  this process that was stuck (or a request queued behind it) hung for ever, while a holder in another process
        #  was refused at the cap. The thread lock is now waited on up to the same ceiling and refused the same way.
        #  Re-entry (this thread already holds it) is immediate.
        if not self._tlock.acquire(timeout=max(0.0, ceiling - started)):
            self._refuse(started, "another thread of this process held it")
        ent = self._entry
        #  Review 1 - RE-ENTRY. flock belongs to the open file and a Windows byte-range lock to its handle, so a nested
        #  store_lock on a store this thread already holds would open a second fd, be refused by its own outer lock, and
        #  time out. The thread that holds the OS lock re-enters it by counting; only the outermost exit lets it go.
        #  Another asyncio task on the same thread is not the holder: it waits, and is refused at its timeout.
        if ent.depth and ent.pid == os.getpid() and ent.task is _current_task():
            ent.depth += 1
            return self
        if ent.depth and ent.pid != os.getpid():
            #  a child made by fork() inside a held section: the fd is the parent's open file, still the parent's lock.
            #  The child neither unlocks it nor counts it as its own.
            ent.fd, ent.depth = None, 0
        #  W1710 - found by its guard: a store whose folder cannot be made (a file in its way, a read-only disk) raised
        #  here with the in-process lock still held, so every later caller in another thread waited on it for ever (a
        #  sign-in whose day could not be written hung the next one). The lock is let go before every error raised.
        fd = None
        try:
            self._store.parent.mkdir(parents=True, exist_ok=True)
            deadline = min(ceiling, _time.monotonic() + self._timeout)
            seen = None
            while True:
                if fd is None:
                    try:
                        fd = os.open(str(self._lockpath), os.O_RDWR | os.O_CREAT | getattr(os, "O_BINARY", 0), 0o666)
                        self._step_aside(fd)
                    except PermissionError:
                        #  Windows: a scanner or indexer with the file open for a moment refuses the open; wait it out
                        fd = None
                if fd is not None and _os_try_lock(fd):
                    ent.fd, ent.depth, ent.pid, ent.task = fd, 1, os.getpid(), _current_task()
                    ent.token = _lock_bytes(fd, 0, b"#" + _new_token())[1:]
                    ent.seen = _lock_bytes(fd, _WAITER_AT)
                    return self
                if fd is not None:
                    _lock_bytes(fd, _WAITER_AT, _new_token())
                    holder = _lock_bytes(fd, _HOLDER_AT)
                    if seen is not None and holder != seen:
                        deadline = min(ceiling, max(deadline, _time.monotonic() + self._timeout))
                    seen = holder
                if _time.monotonic() >= deadline:
                    # W371 — this used to proceed WITHOUT the file lock ("thread-serialised only"),
                    # logging a warning. Within one process that is fine; across processes — the
                    # heartbeat and the API workers write the same stores — it is precisely the
                    # unserialised read-modify-write this lock exists to prevent, and it failed
                    # SILENTLY apart from a log line. The money paths, the constitutional ledger,
                    # the AI memory and the account store all sit behind this lock, so a lost update
                    # here is exactly the class of defect W348/W349/W367-W369 closed. Raising lets
                    # the caller decide honestly (surface an error, skip the write, or retry);
                    # every caller that cares already handles TimeoutError.
                    self._refuse(started, "another process held it")
                _time.sleep(0.01 + 0.015 * _random.random())     # jittered, so waiters do not poll in step
        except BaseException:                 # W1710 - a timeout or any other failure: let go, then raise
            self._give_up(fd)
            raise

    def __exit__(self, *exc):
        import time as _time
        ent = self._entry
        try:
            if ent.depth > 1:                        # a nested exit: the outer holder still holds the OS lock
                ent.depth -= 1
                return False
            fd, ent.fd, ent.depth, ent.task = ent.fd, None, 0, None
            if fd is not None:
                try:
                    if ent.pid != os.getpid():
                        pass                         # fork()'s child: the lock is the parent's, so it is not unlocked here
                    else:
                        if _lock_bytes(fd, _WAITER_AT) != ent.seen:     # someone waited while this one held it
                            _set_handoff(str(self._lockpath), _time.monotonic() + _HANDOFF_FOR, ent.token)
                        try:
                            _os_unlock(fd)
                        except OSError:              # the write has landed; closing below lets go of the lock anyway
                            pass
                finally:
                    os.close(fd)                     # closing lets go of the OS lock too, should the unlock have failed
        finally:
            self._tlock.release()
        return False


#  whether the system refuses to remove a file that any program has open. A name of its own, so that a test elsewhere can stand in
_OPEN_STAYS = os.name == "nt"
LOCK_REMOVE_WAIT = 2.0


def remove_lock(store) -> "bool | None":
    """The lock file of a store that is gone for good, removed, because its NAME holds whose the store was (person_rows.sweep_locks).
    True when it is gone, None when the store stands (its lock is then needed), False when a program still has it open.
    Under the lock where an open file may be removed, so nobody holds what is taken away. Windows refuses that, this process's
    own handle first of all: there it is removed once the lock is let go, for no file any other has open can be, and tried
    until LOCK_REMOVE_WAIT is over."""
    import time as _time
    held = store_lock(store)
    lock = held._lockpath
    try:
        with held:
            if held._store.exists():
                return None
            if not _OPEN_STAYS:
                lock.unlink(missing_ok=True)
                return True
        until = _time.monotonic() + LOCK_REMOVE_WAIT
        while not held._store.exists():
            try:
                lock.unlink(missing_ok=True)
                return True
            except PermissionError:
                if _time.monotonic() >= until:
                    return False
            _time.sleep(0.05)
        return None
    except OSError:                         # its holder never let go, or the folder may not be changed
        return False


def mutate_json(path, mutator, default):
    """§12 (W349) — the atomic read-modify-write a hot store needs: acquire the per-store lock, load
    the current value (corruption-tolerant), apply `mutator(current) -> new_value`, and atomic-write
    the result — the whole section serialised so no concurrent writer clobbers it. Returns the new
    value. `mutator` must be pure w.r.t. the store (side-effect-free apart from producing the new
    value)."""
    with store_lock(path):
        current = read_json_strict(path, default)      # W472 — a store that cannot be read whole is never mutated
        new_value = mutator(current)
        atomic_write_json(path, new_value)
        return new_value


def file_identity(path) -> tuple:
    """G193 (FU-3570) - what a cache compares to know that a file is the one it read: (device, inode, size, modified, changed), asked
    of an open descriptor and never of the path. On Windows os.stat gives the time a file was MADE as its change time, and os.fstat
    the time it was CHANGED, so a file edited in place with its size and modified time put back is seen there too. Raises OSError,
    as os.stat does."""
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0))
    try:
        st = os.fstat(fd)
    finally:
        os.close(fd)
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns


def data_path(*parts: str):
    """Resolve a path under the configured DATA_DIR (default 'data').

    Single source of truth for persistent storage locations so a deployment can point all data at a
    durable volume via the DATA_DIR env var (data survives redeploys). Behaviour is unchanged when
    DATA_DIR is unset — it defaults to 'data', so data_path('vsb_entities') == Path('data/vsb_entities').
    Returns a pathlib.Path (works with open()/Path()/.mkdir()).
    """
    from pathlib import Path
    return Path(settings.data_dir).joinpath(*parts)


# Emit validation warnings at import time — never crash, just warn
for _issue in settings.validate():
    warnings.warn(f"[Workstation Config] {_issue}", stacklevel=2)
