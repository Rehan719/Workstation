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
        and CLAUDE_MODEL are read for one release as its aliases), or "" when none is named. There is no default."""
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


def atomic_write_json(path, data, indent: int = 2) -> None:
    """Atomic JSON write (the W241 pattern from ai/memory.py, shared): write to a temp file in the
    SAME directory, then os.replace() it in — atomic on Windows and POSIX — so a reader never
    observes a half-written file and a crash cannot truncate the live store. The heartbeat writes
    stores in the background while API handlers write the same files; bare write_text() interleaves
    and corrupts under that concurrency (the documented memory.json/UEG incident)."""
    import json as _json
    import os as _os
    import tempfile as _tempfile
    from pathlib import Path as _Path
    p = _Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = _tempfile.mkstemp(dir=str(p.parent), prefix=f".{p.name}.", suffix=".tmp")
    try:
        with _os.fdopen(fd, "w", encoding="utf-8") as f:
            _json.dump(data, f, indent=indent)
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
_STORE_HANDOFF: dict = {}          # lockfile path -> monotonic time until which this process lets a waiter go first
_STORE_LOCKS_GUARD = None
_HANDOFF_FOR = 0.25                # how long a releasing process lets a marked waiter go first (s)
#  The 40 s ceiling (four timeouts) is for background work. A request's thread is held for as long as it waits, and a
#  client or proxy gives up long before 40 s, so inside a request the wait while the lock changes hands is capped at
#  the timeout plus this grace - 15 s at the default - and the request is answered with its retryable refusal.
_REQUEST_GRACE = 5.0


def _in_request() -> bool:
    """True inside an HTTP request (the ops middleware gave it an id). Read without importing: config is imported
    first, and a process that never served a request has no such module loaded."""
    import sys
    m = sys.modules.get("agentic_core.ops.observations")
    try:
        return bool(m is not None and m.current_request_id())
    except Exception:                       # noqa: BLE001 - never raises into a writer
        return False


def _read_token(path: str) -> bytes:
    """The token a ".break" file holds, or b"" when it is gone or unreadable."""
    try:
        with open(path, "rb") as f:
            return f.read(128)
    except OSError:
        return b""


def _set_handoff(key: str, until: float) -> None:
    """Remember a hand-over, and drop every one already over: an entry lives at most _HANDOFF_FOR seconds past the
    last release of a contended store, so the dict holds only the stores contended in the last quarter second."""
    import time as _time
    now = _time.monotonic()
    for k in [k for k, v in list(_STORE_HANDOFF.items()) if v <= now]:
        _STORE_HANDOFF.pop(k, None)
    _STORE_HANDOFF[key] = until


def _thread_lock_for(path) -> "object":
    import threading
    global _STORE_LOCKS_GUARD
    if _STORE_LOCKS_GUARD is None:
        _STORE_LOCKS_GUARD = threading.Lock()
    key = str(path)
    with _STORE_LOCKS_GUARD:
        lk = _STORE_THREAD_LOCKS.get(key)
        if lk is None:
            lk = _STORE_THREAD_LOCKS[key] = threading.RLock()
        return lk


class store_lock:
    """§12/§8 (W348/W349/W351) — a per-store CROSS-PROCESS + cross-thread lock guarding the whole
    load→modify→write critical section of a hot JSON store. The atomic_write_json primitive stops a
    reader seeing a half-written file, but does NOT stop two writers each doing load→modify→write
    and the second clobbering the first (the audit reproduced ~89% recognised-revenue loss and a
    marketplace oversell under concurrent writers). This lock serialises that section.

    In-process: a per-path threading.RLock. Cross-process (production uvicorn workers + the
    heartbeat process): an O_CREAT|O_EXCL lockfile beside the store, spin-acquired with a bounded
    timeout, released in __exit__. Honest failure: if the lockfile cannot be acquired within the
    timeout (a crashed holder left a stale file), it is broken after `stale_after` and acquired —
    logged, never a silent deadlock. Use via `with store_lock(path): ...`."""

    def __init__(self, path, timeout: float = 10.0, stale_after: float = 30.0):
        from pathlib import Path as _P
        self._store = _P(path)
        self._lockpath = self._store.with_suffix(self._store.suffix + ".lock")
        self._timeout = timeout
        self._stale_after = stale_after
        self._tlock = _thread_lock_for(path)
        self._fd = None
        #  PR 479 (Windows CI) - FAIR HAND-OVER. A process that released the lock took it straight back in its next
        #  cycle (microseconds after the unlink) while every waiter only looked again after its poll sleep, so one
        #  process ran its whole batch while the others waited out the timeout and refused to write (reproduced on
        #  Linux: one worker ran 25 cycles back to back; 16 workers lost 50 of 400 writes). A waiter now marks this
        #  file, and a holder that sees the mark at release steps aside until a waiter has taken the lock.
        self._waitpath = self._store.with_suffix(self._store.suffix + ".waiters.lock")
        self._acquired_ns = 0
        self._marked_ns = None

    def _mark_waiting(self):
        import os as _os, time as _time
        now = _time.time_ns()
        try:
            _os.utime(str(self._waitpath), ns=(now, now))
            self._marked_ns = now
        except FileNotFoundError:
            try:
                _os.close(_os.open(str(self._waitpath), _os.O_CREAT | _os.O_WRONLY))
                _os.utime(str(self._waitpath), ns=(now, now))
                self._marked_ns = now
            except OSError:
                pass
        except OSError:
            pass

    def _unmark_if_last(self):
        """A waiter that gives up takes its mark away unless another waiter has marked the file since."""
        import os as _os
        try:
            if self._marked_ns is not None and _os.stat(str(self._waitpath)).st_mtime_ns == self._marked_ns:
                _os.unlink(str(self._waitpath))
        except OSError:
            pass

    def _break_stale(self, holder) -> bool:
        """Remove the stale lockfile `holder` named, and only that one. Two waiters that both saw it stale used to
        race: the first removed it and took the lock, then the second's removal took away the FIRST's new lockfile
        and it took the lock too (two holders of a money store at once). Breaking now happens under a second
        O_EXCL file, and the lockfile is re-read there: only the file judged stale, still stale, is removed.

        The ".break" file carries its breaker's token. A breaker removes it only while it holds its own token, and
        goes on to remove the lockfile only if the token there is still its own; a dead breaker's file is cleared by
        _clear_dead_break, which never removes a live one. Judging a file by name (stale, then unlink) let a waiter
        remove a breaker's FRESH file another waiter had put there in between, so two breakers ran at once and the
        later one removed the earlier one's new lockfile - two holders again (reproduced by interleaving)."""
        import os as _os, secrets as _secrets, time as _time
        brk = str(self._lockpath) + ".break"
        token = f"{_os.getpid()}.{_time.time_ns()}.{_secrets.token_hex(8)}".encode("ascii")
        try:
            bfd = _os.open(brk, _os.O_CREAT | _os.O_EXCL | _os.O_RDWR)
        except (FileExistsError, PermissionError):
            self._clear_dead_break(brk)          # another process is breaking it, or died doing so
            return False
        except OSError:
            return False
        try:
            try:
                _os.write(bfd, token)
            except OSError:
                token = b""                      # unwritten: still this breaker's own (empty) file, removed below
                return False
            st = _os.stat(str(self._lockpath))
            if (st.st_ino, st.st_mtime_ns) != holder or _time.time() - st.st_mtime <= self._stale_after:
                return False
            if _read_token(brk) != token:        # this breaker was judged dead and its file taken: it stops here
                return False
            _os.unlink(str(self._lockpath))
            return True
        except OSError:
            return False
        finally:
            try:
                _os.close(bfd)
            except OSError:
                pass
            try:
                if _read_token(brk) == token:
                    _os.unlink(brk)
            except OSError:
                pass

    def _clear_dead_break(self, brk: str) -> None:
        """A breaker that died inside its few calls leaves ".break" behind; once it is stale it is taken away. It is
        moved aside FIRST and judged there, so the file judged is the file removed: a fresh one (a live breaker put it
        there after this waiter looked) is put back, without overwriting, and that breaker carries on."""
        import os as _os, secrets as _secrets, time as _time
        try:
            if _time.time() - _os.stat(brk).st_mtime <= self._stale_after:
                return
            aside = f"{brk}.{_os.getpid()}.{_secrets.token_hex(6)}.dead"
            _os.rename(brk, aside)               # unique target; on Windows a breaker's open file cannot be moved
        except OSError:
            return
        try:
            if _time.time() - _os.stat(aside).st_mtime > self._stale_after:
                _os.unlink(aside)
                return
            if _os.name == "nt":
                _os.rename(aside, brk)           # does not overwrite on Windows
            else:
                _os.link(aside, brk)             # does not overwrite; the live breaker's token is back in place
                _os.unlink(aside)
        except OSError:
            #  not put back (another breaker's file is there now): the live breaker finds its token gone and stops
            try:
                _os.unlink(aside)
            except OSError:
                pass

    def _step_aside(self):
        """Wait (bounded) for another process to take the lock after this one let a waiter's turn come."""
        import os as _os, time as _time
        until = _STORE_HANDOFF.pop(str(self._lockpath), 0.0)
        while _time.monotonic() < until:
            if _os.path.exists(str(self._lockpath)):
                return
            _time.sleep(0.003)

    def __enter__(self):
        import os as _os, random as _random, time as _time
        self._tlock.acquire()
        #  W1710 - found by its guard: a store whose folder cannot be made (a file in its way, a read-only disk) raised
        #  here with the in-process lock still held, so every later caller in another thread waited on it for ever (a
        #  sign-in whose day could not be written hung the next one). The lock is let go before the error is raised.
        try:
            self._store.parent.mkdir(parents=True, exist_ok=True)
        except BaseException:
            self._tlock.release()
            raise
        self._step_aside()
        started = _time.monotonic()
        deadline = started + self._timeout
        #  The timeout says the HOLDER is stuck, not that the store is busy: while the lock keeps changing hands the
        #  deadline moves on, up to a hard ceiling of four timeouts, after which the write is still refused.
        ceiling = started + (min(4 * self._timeout, self._timeout + _REQUEST_GRACE) if _in_request()
                             else 4 * self._timeout)
        seen = None
        while True:
            try:
                self._fd = _os.open(str(self._lockpath), _os.O_CREAT | _os.O_EXCL | _os.O_RDWR)
                self._acquired_ns = _time.time_ns()
                return self
            except (FileExistsError, PermissionError):
                # W371 — PermissionError means HELD, not failed. On Windows a lockfile another
                # process has just unlinked sits in a delete-pending state, and O_CREAT|O_EXCL then
                # raises PermissionError (EACCES) rather than FileExistsError. Catching only
                # FileExistsError made the ACQUIRE raise under contention, so the caller's write was
                # destroyed by the very primitive meant to protect it. Reproduced with 10 concurrent
                # processes: 3 of 10 workers died and 109 of 400 increments were lost.
                # a live holder — or a stale lockfile from a crashed process
                self._mark_waiting()
                try:
                    st = _os.stat(str(self._lockpath))
                    holder = (st.st_ino, st.st_mtime_ns)
                    if seen is not None and holder != seen:
                        deadline = min(ceiling, max(deadline, _time.monotonic() + self._timeout))
                    seen = holder
                    if _time.time() - st.st_mtime > self._stale_after:
                        # W472 (register FU-021) — `continue` only once the stale file is gone; a stale lockfile
                        # that cannot be removed used to be retried without sleeping and without the deadline
                        if self._break_stale(holder):
                            continue
                except OSError:
                    pass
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
                    self._unmark_if_last()
                    self._tlock.release()
                    import logging
                    logging.getLogger("config.store_lock").error(
                        "store_lock timeout on %s after %.1fs — refusing to write unserialised",
                        self._lockpath, _time.monotonic() - started)
                    raise TimeoutError(f"store_lock timeout on {self._lockpath.name}")
                _time.sleep(0.01 + 0.015 * _random.random())     # jittered, so waiters do not poll in step
            except OSError:                       # W1710 - any other failure to take the file lock: let go, then raise
                self._tlock.release()
                raise

    def __exit__(self, *exc):
        import os as _os, time as _time
        try:
            if self._fd is not None:
                _os.close(self._fd)
                #  A lockfile that cannot be removed is a lock nobody holds that every other process waits on until
                #  it is stale. On Windows a sharing violation (a scanner or indexer with the new file open) is
                #  transient, so the removal is retried, bounded, as atomic_write_json retries its replace.
                for _attempt in range(25):
                    try:
                        _os.unlink(str(self._lockpath))
                        break
                    except FileNotFoundError:
                        break
                    except PermissionError:
                        _time.sleep(0.004 * (_attempt + 1))
                    except OSError:
                        break
                try:
                    marked = _os.stat(str(self._waitpath)).st_mtime_ns
                    #  a mark dated ahead of now (the wall clock was stepped back) is a dead one, not a waiter
                    if self._acquired_ns <= marked <= _time.time_ns() + 1_000_000_000:
                        _set_handoff(str(self._lockpath), _time.monotonic() + _HANDOFF_FOR)
                    else:                                # nobody is waiting: the mark is not left behind
                        _os.unlink(str(self._waitpath))
                except OSError:
                    pass
        finally:
            self._fd = None
            self._tlock.release()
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
