"""W3313 (AP-14, P17.14; merged round G21) - THE DURABLE PER-RUN LOG of AG-UI events, kept for ONE OWNER.

WHERE: data/agui/<owner>/<run_id>.jsonl. <owner> is never an account's id or a peer's id: "local" with sign-in off (the
one person's install), "a-" and a digest of the account's id with it on, "p-" and a digest of a peer's id for a remote
run (remote.py). A run is found ONLY under its owner's own folder: owner_of(the caller) names the folder, and a run id
another owner holds is answered exactly as an id that names no run (None here; 404 at every route). The run's first
row states its owner, its entity (or none) and its route; header() reads them back and refuses a row that names another
owner, so a file copied into the wrong folder is no one's.

WHAT: the first row {"row": "run", ...}; then one row per event {"row": "ev", "id": N, "at", "event"}, ids 1, 2, 3 ...
monotonic within the run (Last-Event-ID is that number). Every event is built by events.make() before it is written:
a reasoning event, or any family not listed there, is refused by the writer.

BOUNDS (W3313; the retention register's row "agui_runs"): a run holds at most MAX_EVENTS (10,000) events and MAX_BYTES
(16 MB); past either, only its ending is written (the run ends with RUN_ERROR "the run's log is full"). A run's log is
kept KEEP_DAYS (30) days from its start, then removed by sweep() (run as each new run of the owner opens, and over
every owner's folder at most once an hour as any run opens). Review 1 of G21: a run past KEEP_DAYS is no one's from
that moment (header() answers Unknown, so every route's 404), whether or not a sweep has removed its file yet: an owner
who never opens another run no longer keeps a replayable run past the register's period.

WRITES: under one store_lock per owner folder; each row appended whole with its newline (O_APPEND), fsynced at a run's
end and every FSYNC_EVERY rows; a final line left torn by a killed process is cut off at the next write (a row is
written whole or not at all, so a resume never reads half an event).

ERASURE: the logs hold streamed text (a care or a children's page's answer included), so a person's erasure removes
their folder whole (erase_hook, the hook table's row "agui_runs" in agentic_core/auth/erase_person.py), and a peer's
runs go with its folder at the Owner's say. No entity is touched; nothing else is deleted."""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import pathlib
import re
import secrets
import shutil
from typing import Any, Dict, List, Optional, Tuple

from agentic_core.interop.agui import events as E

ROOT = "agui"
MAX_EVENTS = 10_000
MAX_BYTES = 16 * 1024 * 1024
KEEP_DAYS = 30
FSYNC_EVERY = 32
SWEEP_ALL_EVERY = 3600.0
_LAST_SWEEP_ALL = [0.0]
RUN_ID = re.compile(r"^run-[0-9a-f]{32}\Z")
OWNER = re.compile(r"^(local|a-[0-9a-f]{40}|p-[0-9a-f]{40})\Z")
LOCAL = "local"
FULL = "the run's log is full (10,000 events or 16 MB), so the run ended here"


class Unknown(LookupError):
    """No run by that id for this owner (another owner's run is answered exactly so)."""


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)


def _stamp(t: datetime.datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(s: Any) -> Optional[datetime.datetime]:
    try:
        return datetime.datetime.strptime(str(s), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        return None


def _expired(first: Any, now: Optional[datetime.datetime] = None) -> bool:
    """Whether a run's first row says it started more than KEEP_DAYS ago (an unreadable start is not expired here;
    sweep() falls back to the file's time for it)."""
    made = _parse((first or {}).get("made_at")) if isinstance(first, dict) else None
    return made is not None and made < (now or _now()) - datetime.timedelta(days=KEEP_DAYS)


def _digest(v: str) -> str:
    return hashlib.sha256(v.encode("utf-8")).hexdigest()[:40]


# ── whose ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def owner_of(user: Any) -> Optional[str]:
    """The log folder of the caller: "local" with sign-in off (the one person's install); with it on, "a-" and a digest
    of the account's id; None for a call with no account (nothing is kept for it and nothing is replayed to it)."""
    from agentic_core.auth.core import auth_enabled
    if not auth_enabled():
        return LOCAL
    from agentic_core.auth import owner_ids
    uid = owner_ids.account_id_of(user)
    return ("a-" + _digest("account:" + uid)) if isinstance(uid, str) and uid else None


def account_folder(uid: Any) -> Optional[str]:
    return ("a-" + _digest("account:" + uid)) if isinstance(uid, str) and uid else None


def peer_owner(peer_id: str) -> str:
    """A remote run's folder: "p-" and a digest of the peer's id (remote.py)."""
    return "p-" + _digest("peer:" + str(peer_id))


def root() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path(ROOT))


def _folder(owner: Any) -> pathlib.Path:
    if not isinstance(owner, str) or not OWNER.match(owner):
        raise Unknown("no such run")
    return root().joinpath(owner)


def _path(owner: Any, run_id: Any) -> pathlib.Path:
    if not isinstance(run_id, str) or not RUN_ID.match(run_id):
        raise Unknown("no such run")
    return _folder(owner).joinpath(run_id + ".jsonl")


def _lock(owner: str):
    from agentic_core.config import store_lock
    f = _folder(owner)
    f.mkdir(parents=True, exist_ok=True)
    return store_lock(f.joinpath("runs"))


# ── reading ───────────────────────────────────────────────────────────────────────────────────────────────────────
def _rows(p: pathlib.Path) -> List[Dict[str, Any]]:
    """Every whole row of a run's file (a torn final line, left by a killed process, is not a row)."""
    raw = p.read_bytes()
    out = []
    lines = raw.split(b"\n")
    if lines and lines[-1] != b"":
        lines = lines[:-1]                                # torn: never read
    for ln in lines:
        if not ln.strip():
            continue
        out.append(json.loads(ln.decode("utf-8")))
    return out


def _first_row(p: pathlib.Path) -> Optional[Dict[str, Any]]:
    with open(p, "rb") as fh:
        ln = fh.readline()
    if not ln.endswith(b"\n"):
        return None
    return json.loads(ln.decode("utf-8"))


def _last_row(p: pathlib.Path) -> Optional[Dict[str, Any]]:
    """The last whole row of a run's file (a torn final line skipped), read from its end."""
    with open(p, "rb") as fh:
        fh.seek(0, os.SEEK_END)
        end = fh.tell()
        buf = b""
        pos = end
        while pos > 0:
            step = min(8192, pos)
            pos -= step
            fh.seek(pos)
            buf = fh.read(step) + buf
            whole = buf[:buf.rfind(b"\n") + 1] if b"\n" in buf else b""
            lines = [x for x in whole.split(b"\n") if x.strip()]
            if len(lines) >= 2 or (pos == 0 and lines):
                return json.loads(lines[-1].decode("utf-8"))
    return None


def header(owner: Any, run_id: Any) -> Dict[str, Any]:
    """The run's first row, for this owner only; Unknown otherwise (another owner's run included)."""
    p = _path(owner, run_id)
    if not p.is_file():
        raise Unknown("no such run")
    try:
        first = _first_row(p)
    except (OSError, ValueError):
        raise Unknown("no such run") from None
    if not isinstance(first, dict) or first.get("row") != "run" or first.get("owner") != owner \
            or first.get("run_id") != run_id:
        raise Unknown("no such run")
    if _expired(first):
        raise Unknown("no such run")                     # review 1 of G21: past KEEP_DAYS, no one's (swept later)
    return dict(first)


def events(owner: Any, run_id: Any, after: int = 0) -> List[Tuple[int, Dict[str, Any]]]:
    """(id, event) for each event of this owner's run with an id above `after`, in order."""
    header(owner, run_id)
    out = []
    for r in _rows(_path(owner, run_id)):
        if r.get("row") == "ev" and isinstance(r.get("id"), int) and r["id"] > after:
            out.append((r["id"], r["event"]))
    return out


def last_id(owner: Any, run_id: Any) -> int:
    evs = events(owner, run_id)
    return evs[-1][0] if evs else 0


def is_interrupt(ev: Any) -> bool:
    """A RUN_FINISHED whose 1.0 outcome is the interrupt outcome (the run is paused for a person)."""
    oc = ev.get("outcome") if isinstance(ev, dict) else None
    return isinstance(oc, dict) and oc.get("type") == "interrupt"


def next_status(st: str, ev: Dict[str, Any]) -> str:
    """A run's status after one more of its events."""
    t = ev.get("type")
    if t == "RUN_FINISHED":
        return "paused" if is_interrupt(ev) else "finished"
    if t == "RUN_ERROR":
        return "error"
    if t == "CUSTOM" and ev.get("name") == "ws.resumed":
        return "running"
    return st


def status(owner: Any, run_id: Any) -> str:
    """running | paused (an interrupt waits for a person) | finished | error."""
    st = "running"
    for _i, ev in events(owner, run_id):
        st = next_status(st, ev)
    return st


def state(owner: Any, run_id: Any) -> Dict[str, Any]:
    """The server's own state of the run: its snapshots and deltas folded in order (never a client's)."""
    h = header(owner, run_id)
    keys = tuple(h.get("state_keys") or ())
    doc: Dict[str, Any] = {}
    for _i, ev in events(owner, run_id):
        if ev.get("type") == "STATE_SNAPSHOT":
            doc = dict(ev["snapshot"])
        elif ev.get("type") == "STATE_DELTA":
            doc = E.apply_delta(doc, ev["delta"], keys or None)
    return doc


def runs(owner: Any) -> List[Dict[str, Any]]:
    """This owner's runs' first rows, oldest first."""
    try:
        f = _folder(owner)
    except Unknown:
        return []
    if not f.is_dir():
        return []
    out = []
    for p in sorted(f.glob("run-*.jsonl")):
        try:
            out.append(header(owner, p.stem))
        except Unknown:
            continue
    return sorted(out, key=lambda h: (h.get("made_at") or "", h.get("run_id")))


# ── writing ───────────────────────────────────────────────────────────────────────────────────────────────────────
def _append_row(p: pathlib.Path, row: Dict[str, Any], sync: bool) -> None:
    data = (json.dumps(row, separators=(",", ":"), ensure_ascii=True) + "\n").encode("utf-8")
    if p.exists():
        raw = p.read_bytes()
        if raw and not raw.endswith(b"\n"):
            with open(p, "r+b") as fh:                    # a torn final line (a killed writer) is cut off first
                fh.truncate(raw.rfind(b"\n") + 1)
    fd = os.open(str(p), os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_BINARY", 0), 0o600)
    try:
        os.write(fd, data)
        if sync:
            os.fsync(fd)
    finally:
        os.close(fd)


def open_run(owner: str, *, route: str, entity: Any = None, thread_id: Any = None, parent: Any = None,
             state_keys: Tuple[str, ...] = (), data_class: str = "streamed_answer",
             producer: str = "process") -> Dict[str, Any]:
    """A new run of this owner: its first row written, and RUN_STARTED (id 1). Returns the first row."""
    if not isinstance(owner, str) or not OWNER.match(owner):
        raise Unknown("no such owner")
    sweep(owner)
    import time as _time
    if _time.monotonic() - _LAST_SWEEP_ALL[0] >= SWEEP_ALL_EVERY or _LAST_SWEEP_ALL[0] == 0.0:
        _LAST_SWEEP_ALL[0] = _time.monotonic()
        sweep()                                           # review 1 of G21: every owner's, not only this one's
    run_id = "run-" + secrets.token_hex(16)
    tid = thread_id if isinstance(thread_id, str) and E.ID.match(thread_id) else "thread-" + run_id[4:]
    h = {"row": "run", "run_id": run_id, "owner": owner, "entity": entity, "route": str(route)[:200],
         "thread_id": tid, "parent": parent, "state_keys": list(state_keys), "data_class": data_class, "producer": producer,
         "made_at": _stamp(_now())}
    with _lock(owner):
        _append_row(_path(owner, run_id), h, sync=True)
    append(owner, run_id, "RUN_STARTED", threadId=tid, runId=run_id, parentRunId=parent)
    return h


def append(owner: str, run_id: str, kind: str, **fields: Any) -> int:
    """One event appended to this owner's run (built by events.make: a reasoning event is refused here). Returns its
    id. Past MAX_EVENTS or MAX_BYTES only an ending is written: the run ends with RUN_ERROR FULL (raised as Full)."""
    ev = E.make(kind, **{k: v for k, v in fields.items() if v is not None})
    p = _path(owner, run_id)
    with _lock(owner):
        header(owner, run_id)
        last = _last_row(p) or {}
        if last.get("row") == "ev" and last["event"].get("type") in E.TERMINAL \
                and not is_interrupt(last["event"]):
            raise Ended("the run has ended; nothing more is written to it")
        n = (last["id"] if last.get("row") == "ev" else 0) + 1
        row = {"row": "ev", "id": n, "at": _stamp(_now()), "event": ev}
        size = p.stat().st_size + len(json.dumps(row)) + 1
        if (n >= MAX_EVENTS or size > MAX_BYTES - 4096) and kind not in E.TERMINAL:
            _append_row(p, {"row": "ev", "id": n, "at": _stamp(_now()),
                            "event": E.make("RUN_ERROR", message=FULL, code="log_full")}, sync=True)
            raise Full(FULL)
        _append_row(p, row, sync=kind in E.TERMINAL or kind == "CUSTOM" and fields.get("name") in (
            "ws.interrupt", "ws.resumed") or n % FSYNC_EVERY == 0)
    return n


class Ended(RuntimeError):
    """The run has ended: nothing more is written to it."""


class Full(RuntimeError):
    """The run's log reached its bound: its ending was written."""


# ── retention and erasure ─────────────────────────────────────────────────────────────────────────────────────────
def sweep(owner: Optional[str] = None, now: Optional[datetime.datetime] = None) -> int:
    """Runs kept past KEEP_DAYS from their start removed (the owner's folder, or every folder). Returns how many."""
    cutoff = (now or _now()) - datetime.timedelta(days=KEEP_DAYS)
    folders = [_folder(owner)] if owner else ([p for p in root().iterdir() if p.is_dir() and OWNER.match(p.name)]
                                              if root().is_dir() else [])
    n = 0
    for f in folders:
        if not f.is_dir():
            continue
        with _lock(f.name):
            for p in f.glob("run-*.jsonl"):
                try:
                    first = _first_row(p)                 # review 1 of G21: read directly (header() refuses expired)
                except (OSError, ValueError):
                    first = None
                made = _parse(first.get("made_at")) if isinstance(first, dict) else None
                if made is None:
                    made = datetime.datetime.fromtimestamp(p.stat().st_mtime, datetime.timezone.utc)
                if made is not None and made < cutoff:
                    p.unlink()
                    n += 1
    return n


def remove_owner(owner: Any) -> int:
    """An owner's folder removed whole (their runs are theirs alone). Returns how many runs it held."""
    f = _folder(owner)
    if not f.is_dir():
        return 0
    n = len(list(f.glob("run-*.jsonl")))
    shutil.rmtree(f)
    return n


def erase_hook(name: str, acct: Any) -> int:
    """retention.erase's row "agui_runs": the erased account's run logs removed whole (found by its account id).
    Returns how many runs were removed."""
    uid = (acct or {}).get("user_id") if isinstance(acct, dict) else None
    folder = account_folder(uid)
    return remove_owner(folder) if folder else 0


def files_of(account_id: str) -> List[str]:
    """The run files kept for an account (for the erasure's guard)."""
    folder = account_folder(account_id)
    if not folder or not _folder(folder).is_dir():
        return []
    return sorted(p.name for p in _folder(folder).glob("run-*.jsonl"))


def tail(owner: Any, run_id: Any, offset: int = 0) -> Tuple[List[Tuple[int, Dict[str, Any]]], int]:
    """The events written to this owner's run after byte `offset` (whole rows only), and the offset to read from next:
    a live reader's poll reads only what is new."""
    header(owner, run_id)
    p = _path(owner, run_id)
    with open(p, "rb") as fh:
        fh.seek(offset)
        raw = fh.read()
    cut = raw.rfind(b"\n") + 1
    out = []
    for ln in raw[:cut].split(b"\n"):
        if not ln.strip():
            continue
        r = json.loads(ln.decode("utf-8"))
        if r.get("row") == "ev":
            out.append((r["id"], r["event"]))
    return out, offset + cut
