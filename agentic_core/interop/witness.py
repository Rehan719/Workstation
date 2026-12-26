"""G149 (FU-3074, beside P17.39) - WHAT THE LEDGER'S APPEND-ONLY RECORDS SAID LAST, KEPT WHERE THE DATA DISK IS NOT.

THE LIMIT IT NARROWS. mcp/grants.ends.jsonl (ledger_ends.py) and interop/peer_revocations.jsonl (revocations.py) keep
every end, stop and revocation whatever is put over the ledger, and each is a chain. But a chain has no secret in it: a
hand on the data disk that puts an older copy of a record AND of the ledger back together, or cuts the last lines off
both, leaves two files that agree, and an ended grant or a lifted-out stop was back.

WHAT WITNESSES IT. For each record, how many lines it had and the hash of the last one:
  1. IN THIS PROCESS'S MEMORY, always: the longest record it has read or written. While the platform runs, a record that
     is shorter, or whose line at that place is another, is a rollback.
  2. IN A FOLDER ON ANOTHER DISK, when the operator names one (INTEROP_WITNESS_DIR, a protected setting, unset by
     default): the same two values, written after every append and read whenever the record is, so a rollback made while
     the platform was stopped, or before a restart, is seen too. A named folder that is not there, or a witness not read
     whole, is a refusal. A folder that is there and holds no witness of a record yet (a new one, one emptied, or another
     disk mounted in its place) has nothing to say: the record is taken as it stands and witnessed from then on.
A record that does not hold its witness's line raises StoreUnavailable, as a broken chain does: nothing in the ledger is
granted, delegated or admitted, and stop.py reads as stopped, until the Owner puts the true record back (or, having
read what happened, removes that witness file by hand and starts the platform again). Nothing here does that for them.

WHAT IT CANNOT PROVE, said plainly (state()): with no folder named, a rollback made while no process of the platform was
running is not seen: nothing on the data disk can prove what the data disk used to say. A folder on the same disk proves
as little (state() says so when it is). A hand that reaches both disks, or a restore of the whole machine that puts both
back, is not seen either; that needs a witness outside the machine.

ONE CALL FOR ANY STORE. chained(path, load) reads an append-only chain (each line with its "h"); whole(path, load) reads a
file that is written whole and carries a whole number "revision", raised by one at every write (none reads as 0). load()
is the store's own reader. Each returns what load() read, held to its witnesses, or raises Broken; called again after a
write, it moves them on. The witnesses are read BEFORE the file, so a write made meanwhile is never taken for a rollback.

It holds a number and a digest a record: no person, account, id or key. Nothing here listens, connects or decides."""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import threading
from typing import Any, Callable, Dict, List, Optional, Tuple

SETTING = "INTEROP_WITNESS_DIR"
#  G149 review 2 - each refusal says what the operator does next; the steps are in docs/DEPLOYMENT.md
STEPS = "docs/DEPLOYMENT.md, An older copy of the ledger put back"
ROLLED_BACK = ("it is older than what this platform last read of it (put back or cut short). What to do: put the newest "
               f"copy of the ledger's files back; if there is none, follow the steps in {STEPS}")
_HEX = re.compile(r"^[0-9a-f]{64}\Z")
_SEEN: Dict[str, Tuple[int, str]] = {}
_LOCK = threading.Lock()


class Broken(ValueError):
    """The record does not hold what its witness says, or the witness is not read; the message is a fixed sentence."""


def folder() -> Optional[pathlib.Path]:
    said = (os.environ.get(SETTING) or "").strip()
    return pathlib.Path(said) if said else None


def _file(record: Any) -> Optional[pathlib.Path]:
    """The record's witness: its name and a digest of where it lies in the data folder, so two stores of one name (one an
    entity, say) have one each, and no path is written."""
    from agentic_core.config import data_path
    d = folder()
    if d is None:
        return None
    if not d.is_absolute() or not d.is_dir():
        raise Broken(f"the folder its witness is kept in is not there. What to do: connect that disk, or correct {SETTING}, "
                     "and start the platform again")
    p = pathlib.Path(os.path.abspath(str(record)))
    try:
        said = p.relative_to(os.path.abspath(str(data_path()))).as_posix()
    except ValueError:
        said = p.as_posix()
    return d / f"{p.name}.{hashlib.sha256(said.encode('utf-8')).hexdigest()[:16]}.witness.json"


def _kept(f: Optional[pathlib.Path]) -> Optional[Tuple[int, str]]:
    if f is None or not os.path.lexists(f):
        return None
    try:
        if f.is_symlink() or not f.is_file():
            raise ValueError
        got = json.loads(f.read_text(encoding="utf-8"))
        n, h = got["n"], got["h"]
        if isinstance(n, bool) or not isinstance(n, int) or n < 1 or not _HEX.match(str(h)):
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError):
        raise Broken(f"its witness could not be read whole. What to do: follow the steps in {STEPS}") from None
    return n, h


def _read(record: Any, load: Callable[[], Any], marked: Callable[[Any], Tuple[int, str]],
          holds: Callable[[Any, Tuple[int, str]], bool]) -> Any:
    key = os.path.abspath(str(record))
    f = _file(record)
    with _LOCK:
        seen = _SEEN.get(key)
    kept = _kept(f)                                  # both before the file: what is read next is never older than they are
    got = load()
    if any(m is not None and not holds(got, m) for m in (seen, kept)):
        raise Broken(ROLLED_BACK)
    n, h = marked(got)
    if n:
        with _LOCK:
            if n > (_SEEN.get(key) or (0, ""))[0]:
                _SEEN[key] = (n, h)
        if f is not None and (kept is None or n > kept[0]):
            _write(f, n, h)
    return got


def chained(record: Any, load: Callable[[], List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """An append-only chain's lines (load checks the chain itself), held to its witnesses: each one's line still there."""
    return _read(record, load, lambda rows: (len(rows), rows[-1]["h"] if rows else ""),
                 lambda rows, m: len(rows) >= m[0] and rows[m[0] - 1]["h"] == m[1])


def whole(record: Any, load: Callable[[], Dict[str, Any]]) -> Dict[str, Any]:
    """A file written whole, held to its witnesses: never an earlier revision, nor another content at the same one."""
    def marked(doc: Dict[str, Any]) -> Tuple[int, str]:
        n = doc.get("revision", 0)
        if isinstance(n, bool) or not isinstance(n, int) or n < 0:
            raise Broken("its revision is not a whole number")
        return n, hashlib.sha256(json.dumps(doc, sort_keys=True, ensure_ascii=True).encode("utf-8")).hexdigest()

    def holds(doc: Dict[str, Any], m: Tuple[int, str]) -> bool:
        n, h = marked(doc)
        return n > m[0] or (n == m[0] and h == m[1])
    return _read(record, load, marked, holds)


def _write(f: pathlib.Path, n: int, h: str) -> None:
    """The witness moved on, never back: another process may have moved it further meanwhile."""
    from agentic_core.config import atomic_write_json, store_lock
    try:
        with store_lock(f):
            now = _kept(f)
            if now is None or now[0] < n:
                atomic_write_json(f, {"n": n, "h": h})
    except OSError:
        raise Broken(f"its witness could not be written. What to do: see that the {SETTING} folder can be written") from None


def state() -> Dict[str, Any]:
    """What a rollback of the two records would meet on this machine, for a person to read; no path is said."""
    from agentic_core.config import data_path
    d = folder()
    try:
        there = d is not None and d.is_absolute() and d.is_dir()
        apart = there and os.stat(d).st_dev != os.stat(data_path()).st_dev
    except OSError:
        there = apart = False
    if d is None:
        said = ("a rollback made while the platform runs is refused; one made while it was stopped is not seen, as no "
                f"folder on another disk is named ({SETTING})")
    elif not there:
        said = ("the witness folder is named and is not there, so nothing in the ledger is current: connect that disk, or "
                f"correct {SETTING}, and start the platform again")
    elif not apart:
        said = ("the witness folder is on the data's own disk, so a hand on that disk reaches both: a rollback made while "
                "the platform was stopped is not proved")
    else:
        said = ("a rollback of the data disk is refused, made while the platform runs or while it was stopped; a hand "
                "that reaches both disks, or empties the witness folder, is not seen")
    return {"named": d is not None, "there": there, "on_another_disk": apart, "said": said}
