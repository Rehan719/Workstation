"""W2003 (P7.3; merged round N02, 2026-12-05) - EVERY OUTSIDE CALL IS ADMITTED ONCE, IN MONEY, BEFORE IT IS SENT.

The work budget is seconds and tokens (the Owner's ruling of 2026-09-30, s.18.1). This adds the provider's MONEY as a
record of its own; tokens are never relabelled as money. Every figure here is an integer of micro-units of the price
table's currency (1 USD = 1000000): no float, no division but floor division, no currency conversion, no price in code.

  docs/PROVIDER_PRICES.json  the price table by ROLE (no model's name); each version digested and pinned below
                             (VERSION_PINS), never edited in place
  the balance record         the Owner's attested record (agentic_core/ai/balance_record.py, an Owner command run on the
                             machine; no route writes it): amount, expiry, the billing cycle's start day, the two
                             attestations, the workspace spend limit as set, the role-to-price-row bindings, the
                             period's ceiling (default 0), the staleness limit and when it was entered
  the ledger                 append-only JSON lines under the data folder, one file lock taken by every process
                             (fcntl on POSIX, msvcrt on Windows), fsync after each line

reserve(commission, use_class, role, max_input_tokens, max_output_tokens, batch=False, ...) -> Reservation or Refused
  computes the most the call can cost, ceil((input x the dearest input-side rate + output x the output rate) x the
  batch fraction / 1000000), rounded up once, and refuses unless EVERY constraint holds, under the lock, the record and
  the ledger read once: the record present, fresh, unexpired, both attestations "yes", the role bound to an entered row
  of the current price version for the model the Owner's setting names now, the currencies the same; reserved + settled
  + uncertain + this <= the period's ceiling; <= the record's amount less what was spent since it was entered; <= the
  workspace spend limit for the calendar month when its currency is the table's (else said, not compared); <= the
  commission's maximum when one is given (W2004's field); the use class permitted for the call's data class and its
  features approved (W2001's registers). The lowest constraint wins. The hourly call cap stays where it is (the
  orchestrator's). The period is the billing cycle from the record's start day, in UTC instants (a start day past a
  month's end starts the cycle on that month's last day), never the calendar month.
settle(reservation, usage)  the exact cost from the response's usage (input, output, cache writes by their TTL, cache
  reads), rounded up once; no usage, or usage that cannot be read whole: settled at the reservation and UNCERTAIN.
  A row already uncertain is never lowered by a settle: only the Owner's reconcile changes it.
release(reservation, reason)  nothing was sent.
recover()  reservations with no settle or release whose process is gone become UNCERTAIN, counted as spent, until the
  Owner reconciles them (python -m agentic_core.ai.balance_record reconcile <id> <amount> --from-console).
repair()  the Owner's (python -m agentic_core.ai.spend_ledger repair, review 2): a last line torn by a crash mid-write
  stops every reading, so nothing is admitted; repair moves that torn last line, byte for byte, into a dated file beside
  the ledger (spend/ledger.torn-<UTC instant>.jsonl), cuts the ledger back to its last whole line and records the move
  as a row. Nothing is deleted. A torn reserve line was never sent (reserve returns only after its line is whole); a
  torn settle line leaves its reservation open, so it becomes uncertain, counted, until the Owner reconciles it. Any
  other unreadable line is refused, for the Owner to read.

GET /api/v1/organism/ledger (an administrator's; app_mvp mounts it behind require_admin): the period, reserved, settled,
uncertain, the ceiling, the record's age and its two attestations. No route writes the record, the ceiling or the
ledger. Neither store holds a person's data: the role names, amounts and instants of the platform's own calls."""
from __future__ import annotations

import contextvars
import datetime
import hashlib
import json
import os
import pathlib
import threading
import uuid
from contextlib import contextmanager
from typing import Any, Dict, Iterator, List, Optional, Tuple

from fastapi import APIRouter

ROOT = pathlib.Path(__file__).resolve().parents[2]
PRICES = ROOT.joinpath("docs", "PROVIDER_PRICES.json")   # joinpath: no division operator in this file (L7)
#  a version's digest as entered: a version edited in place, its digest made again, is refused by this pin
VERSION_PINS: Dict[str, str] = {
    "p1": "sha256:0962c275e3cb106522bffff138ed29a16d13a904bbc92089eebbe6f8a6607111",
}
MICRO = 1000000
LEDGER_CAP = 64 * 1024 * 1024        # a ledger larger than this cannot be read whole here, so nothing is admitted
RATE_KEYS = ("input_per_mtok", "output_per_mtok", "cache_write_5m_per_mtok", "cache_write_1h_per_mtok",
             "cache_read_per_mtok")
YES_NO = ("yes", "no")

router = APIRouter(prefix="/api/v1/organism", tags=["spend-ledger"])
_LOCK = threading.Lock()                # the process's own, inside the file lock every process takes
_CACHE_LOCK = threading.Lock()          # held only while the price table's cache is read or written
_PRICE_CACHE: Dict[tuple, Any] = {}     # the price table's last reading, keyed on what the file is
_RECOVERED: Dict[str, bool] = {}        # the ledger paths this process has recovered since it started


class Refused(str):
    """A refusal: the call is not admitted, and the text says why. Nothing is sent; the floor serves."""


def ledger_dir() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path("spend"))


def ledger_path() -> pathlib.Path:
    return ledger_dir().joinpath("ledger.jsonl")


def record_path() -> pathlib.Path:
    return ledger_dir().joinpath("balance_record.json")


# ── strict JSON: no float, no NaN, no key given twice ──────────────────────────────────────────────────────────────
def _pairs(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"the key {k!r} is given twice")
        out[k] = v
    return out


def _no_float(text: str) -> Any:
    raise ValueError(f"{text!r} is not an integer: no figure here is a fraction")


def _no_constant(name: str) -> Any:
    raise ValueError(f"{name} is not a number")


def strict_loads(text: str) -> Any:
    return json.loads(text, object_pairs_hook=_pairs, parse_float=_no_float, parse_constant=_no_constant)


def _int(v: Any) -> bool:
    return type(v) is int and v >= 0


def ceil_div(a: int, b: int) -> int:
    return -((-a) // b)


# ── instants and periods, always UTC ───────────────────────────────────────────────────────────────────────────────
def utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def instant(v: Any) -> datetime.datetime:
    """An ISO instant WITH its offset, read as an instant and turned to UTC (never read as text)."""
    if isinstance(v, datetime.datetime):
        d = v
    else:
        s = str(v)
        d = datetime.datetime.fromisoformat(s[:-1] + "+00:00" if s.endswith("Z") else s)
    if d.tzinfo is None:
        raise ValueError("an instant with no offset is not read: it could be any time zone's")
    return d.astimezone(datetime.timezone.utc)


def iso(d: datetime.datetime) -> str:
    return d.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _last_day(y: int, m: int) -> int:
    nxt = datetime.date(y + (m == 12), 1 if m == 12 else m + 1, 1)
    return (nxt - datetime.timedelta(days=1)).day


def _cycle_start(y: int, m: int, day: int) -> datetime.datetime:
    return datetime.datetime(y, m, min(day, _last_day(y, m)), tzinfo=datetime.timezone.utc)


def period(now: datetime.datetime, start_day: int) -> Tuple[datetime.datetime, datetime.datetime]:
    """The billing cycle holding the instant `now` (UTC): from the start day at 00:00 UTC to the next one."""
    n = instant(now)
    s = _cycle_start(n.year, n.month, start_day)
    if n < s:
        y, m = (n.year - 1, 12) if n.month == 1 else (n.year, n.month - 1)
        s = _cycle_start(y, m, start_day)
    y, m = (s.year + 1, 1) if s.month == 12 else (s.year, s.month + 1)
    return s, _cycle_start(y, m, start_day)


def calendar_month(now: datetime.datetime) -> Tuple[datetime.datetime, datetime.datetime]:
    n = instant(now)
    s = datetime.datetime(n.year, n.month, 1, tzinfo=datetime.timezone.utc)
    return s, datetime.datetime(n.year + (n.month == 12), 1 if n.month == 12 else n.month + 1, 1,
                                tzinfo=datetime.timezone.utc)


# ── the price table ────────────────────────────────────────────────────────────────────────────────────────────────
def canonical(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def version_digest(v: Dict[str, Any]) -> str:
    return "sha256:" + hashlib.sha256(canonical({k: x for k, x in v.items() if k != "digest"})).hexdigest()


def _row_faults(r: Any) -> List[str]:
    if not isinstance(r, dict) or not isinstance(r.get("id"), str) or not isinstance(r.get("role"), str):
        return ["a row with no id or role"]
    if r.get("state") != "entered":
        if r.get("state") not in ("not entered", "not checked") or not isinstance(r.get("why"), str):
            return [f"{r['id']}: a row not entered says neither so nor why"]
        if any(k in r for k in RATE_KEYS):
            return [f"{r['id']}: a row not entered carries a figure"]
        return []
    out = [f"{r['id']}: {k} is not a whole number of micro-units" for k in RATE_KEYS if not _int(r.get(k))]
    if not (_int(r.get("batch_factor_num")) and _int(r.get("batch_factor_den")) and r["batch_factor_den"] > 0
            and r["batch_factor_num"] <= r["batch_factor_den"]):
        out.append(f"{r['id']}: the batch fraction is not a fraction of one")
    if not (isinstance(r.get("currency"), str) and len(r["currency"]) == 3 and r["currency"].isascii()
            and r["currency"].isupper()):
        out.append(f"{r['id']}: no currency")
    return out


def prices() -> Dict[str, Any]:
    """The table, read whole and strictly, cached on the file's path, inode, size, mtime and ctime. A version that is
    not pinned, or whose digest is not its pin, refuses the whole table."""
    from agentic_core.config import file_identity
    try:
        key = (str(PRICES), *file_identity(PRICES))        # G193 (FU-3570): through a descriptor
    except OSError as exc:
        return {"ok": False, "why": f"the price table could not be read ({exc.__class__.__name__})"}
    with _CACHE_LOCK:
        if key in _PRICE_CACHE:
            return _PRICE_CACHE[key]
    try:
        raw = PRICES.read_bytes()
        doc = strict_loads(raw.decode("utf-8"))
        faults: List[str] = []
        vers = doc.get("versions") if isinstance(doc, dict) else None
        if not isinstance(vers, list) or not vers:
            faults.append("no versions")
            vers = []
        ids = set()
        for v in vers:
            vid = v.get("id") if isinstance(v, dict) else None
            if vid in ids or not isinstance(vid, str):
                faults.append(f"a version given twice or with no id ({vid!r})")
                continue
            ids.add(vid)
            if VERSION_PINS.get(vid) is None:
                faults.append(f"{vid}: not pinned in spend_ledger.VERSION_PINS")
            elif v.get("digest") != VERSION_PINS[vid] or version_digest(v) != VERSION_PINS[vid]:
                faults.append(f"{vid}: its digest is not its pin: a version is never edited in place")
            if not (isinstance(v.get("read"), str) and isinstance(v.get("source"), str)
                    and v["source"].startswith("https://")):
                faults.append(f"{vid}: no read date or source")
            try:
                datetime.date.fromisoformat(str(v.get("read")))
            except ValueError:
                faults.append(f"{vid}: its read date is no calendar day")
            rows = v.get("rows")
            if not isinstance(rows, list):
                faults.append(f"{vid}: no rows")
                continue
            rids = [r.get("id") for r in rows if isinstance(r, dict)]
            if len(set(rids)) != len(rows):
                faults.append(f"{vid}: a row given twice")
            for r in rows:
                faults += [f"{vid}/{f}" for f in _row_faults(r)]
        if not isinstance(doc, dict) or doc.get("current") not in ids:
            faults.append("the current version is not one of the versions")
        out = ({"ok": False, "why": "the price table is refused: " + "; ".join(faults[:4])} if faults else
               {"ok": True, "current": doc["current"], "versions": {v["id"]: v for v in vers}})
    except (OSError, ValueError, UnicodeDecodeError, AttributeError, TypeError) as exc:
        out = {"ok": False, "why": f"the price table could not be read whole ({exc.__class__.__name__}: {exc})"[:300]}
    with _CACHE_LOCK:
        _PRICE_CACHE.clear()
        _PRICE_CACHE[key] = out
    return out


def price_row(ref: str) -> Dict[str, Any]:
    """`ref` is "<version>/<row id>"; only a row of the CURRENT version admits."""
    t = prices()
    if not t["ok"]:
        return {"ok": False, "why": t["why"]}
    vid, _, rid = str(ref).partition("/")
    if vid != t["current"]:
        return {"ok": False, "why": f"the bound row {ref!r} is not of the current price version ({t['current']})"}
    rows = {r["id"]: r for r in t["versions"][vid]["rows"]}
    r = rows.get(rid)
    if r is None:
        return {"ok": False, "why": f"the price table holds no row {ref!r}"}
    if r.get("state") != "entered":
        return {"ok": False, "why": f"the price row {ref!r} is {r.get('state')}: {r.get('why')}"}
    return {"ok": True, "row": r, "ref": ref}


def exposure(row: Dict[str, Any], max_input: int, max_output: int, batch: bool = False, caching: bool = False) -> int:
    """The most a call can cost: every input token at the dearest input-side rate (the one-hour cache write when the
    call caches, else input), every output token at the output rate, the batch fraction applied, rounded up once."""
    dear = row["cache_write_1h_per_mtok"] if caching else row["input_per_mtok"]
    num = max_input * dear + max_output * row["output_per_mtok"]
    bn, bd = (row["batch_factor_num"], row["batch_factor_den"]) if batch else (1, 1)
    return ceil_div(num * bn, MICRO * bd)


def _u(usage: Any, name: str) -> Any:
    if isinstance(usage, dict):
        return usage.get(name)
    return getattr(usage, name, None)


def usage_cost(row: Dict[str, Any], usage: Any, batch: bool = False) -> Tuple[Optional[int], str]:
    """The exact cost of a call from the usage its provider reported, rounded up once; None and why when it cannot be
    read whole."""
    if usage is None:
        return None, "no usage was reported"
    stu = _u(usage, "server_tool_use")
    if stu is not None and any(_int(_u(stu, k)) and _u(stu, k) > 0 for k in
                               ("web_search_requests", "web_fetch_requests", "code_execution_requests")):
        return None, "a server tool was used, which is not approved and has no price here"
    inp, out = _u(usage, "input_tokens"), _u(usage, "output_tokens")
    if inp is None and out is None:                                 # the second provider's names
        inp, out = _u(usage, "prompt_tokens"), _u(usage, "completion_tokens")
    if not (_int(inp) and _int(out)):
        return None, "the usage did not carry whole input and output counts"
    cr = _u(usage, "cache_read_input_tokens") or 0
    cw = _u(usage, "cache_creation_input_tokens") or 0
    by_ttl = _u(usage, "cache_creation")
    w5 = _u(by_ttl, "ephemeral_5m_input_tokens") if by_ttl is not None else None
    w1 = _u(by_ttl, "ephemeral_1h_input_tokens") if by_ttl is not None else None
    if not (_int(cr) and _int(cw)):
        return None, "the cache counts are not whole numbers"
    if _int(w5) and _int(w1) and w5 + w1 == cw:
        basis = "the cache writes priced by their TTL"
    else:
        w5, w1 = 0, cw
        basis = ("the cache writes priced at the one-hour rate, the dearer, since the usage did not split them by TTL"
                 if cw else "no cache write")
    num = (inp * row["input_per_mtok"] + out * row["output_per_mtok"] + w5 * row["cache_write_5m_per_mtok"]
           + w1 * row["cache_write_1h_per_mtok"] + cr * row["cache_read_per_mtok"])
    bn, bd = (row["batch_factor_num"], row["batch_factor_den"]) if batch else (1, 1)
    return ceil_div(num * bn, MICRO * bd), basis


# ── the balance record (written only by the Owner's command, balance_record.py) ────────────────────────────────────
def read_record() -> Dict[str, Any]:
    p = record_path()
    if not p.exists():
        return {"ok": False, "present": False, "why": "no balance record: the Owner has entered none"}
    try:
        rec = strict_loads(p.read_bytes().decode("utf-8"))
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        return {"ok": False, "present": True, "why": f"the balance record could not be read whole ({exc.__class__.__name__})"}
    faults = record_faults(rec)
    if faults:
        return {"ok": False, "present": True, "why": "the balance record is malformed: " + "; ".join(faults[:3])}
    return {"ok": True, "present": True, "record": rec}


def record_faults(rec: Any) -> List[str]:
    if not isinstance(rec, dict):
        return ["not an object"]
    out = []
    for k in ("amount", "ceiling", "staleness_days"):
        if not _int(rec.get(k)):
            out.append(f"{k} is not a whole number")
    if not (_int(rec.get("cycle_start_day")) and 1 <= rec["cycle_start_day"] <= 31):
        out.append("cycle_start_day is not a day of a month")
    for k in ("purchased_balance_zero", "auto_reload_off"):
        if rec.get(k) not in YES_NO:
            out.append(f"{k} is not attested yes or no")
    cur = rec.get("currency")
    if not (isinstance(cur, str) and len(cur) == 3 and cur.isascii() and cur.isupper()):
        out.append("no currency")
    try:
        datetime.date.fromisoformat(str(rec.get("expiry")))
        instant(rec.get("entered_at"))
    except (ValueError, TypeError):
        out.append("expiry or entered_at is not a date and an instant")
    wl = rec.get("workspace_limit")
    if wl is not None and not (isinstance(wl, dict) and _int(wl.get("amount")) and isinstance(wl.get("currency"), str)
                               and wl.get("window") == "calendar month"):
        out.append("the workspace spend limit is not an amount, a currency and \"calendar month\"")
    for k in ("ci_minutes", "weekly_allowance"):          # W2007 - the Owner's words, optional
        v = rec.get(k)
        if v is not None and not (isinstance(v, str) and v.strip() and len(v) <= 80 and v.isprintable()):
            out.append(f"{k} is not a short line of text")
    b = rec.get("bindings")
    if not isinstance(b, dict) or any(not (isinstance(x, dict) and isinstance(x.get("model"), str)
                                           and isinstance(x.get("row"), str)) for x in b.values()):
        out.append("the bindings are not role -> {model, row}")
    return out


def _windows() -> bool:
    """Whether the lock is taken, and a process's life read, the Windows way (msvcrt, kernel32); read at each use, so
    a test can drive that branch."""
    return os.name == "nt"


# ── the ledger and its lock ────────────────────────────────────────────────────────────────────────────────────────
@contextmanager
def locked() -> Iterator[None]:
    """One file lock every process takes (and this process's own lock inside it). Blocking: no reservation is made
    outside it."""
    d = ledger_dir()
    d.mkdir(parents=True, exist_ok=True)
    with _LOCK:
        fd = os.open(str(d.joinpath("ledger.lock")), os.O_RDWR | os.O_CREAT, 0o600)
        try:
            if _windows():
                import msvcrt
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_LOCK, 1)       # retries for about ten seconds, then raises: refused
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX)
            try:
                yield
            finally:
                if _windows():
                    import msvcrt
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def _read_lines() -> List[Dict[str, Any]]:
    p = ledger_path()
    if not p.exists():
        return []
    if p.stat().st_size > LEDGER_CAP:
        raise ValueError("the ledger is larger than this reader reads whole")
    out = []
    for i, ln in enumerate(p.read_bytes().decode("utf-8").split("\n")):
        if ln.strip():
            row = strict_loads(ln)
            if not isinstance(row, dict) or row.get("kind") not in ("reserve", "settle", "release", "uncertain",
                                                                     "reconcile", "repair"):
                raise ValueError(f"line {i + 1} is not a ledger row")
            out.append(row)
    return out


def _append(row: Dict[str, Any]) -> None:
    fd = os.open(str(ledger_path()), os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_BINARY", 0), 0o600)
    try:
        os.write(fd, (json.dumps(row, sort_keys=True, ensure_ascii=True) + "\n").encode("utf-8"))
        os.fsync(fd)
    finally:
        os.close(fd)


def fold(rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Each reservation's state: open (its reservation counted), settled, released, uncertain, reconciled."""
    st: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        rid = r.get("id")
        if r["kind"] == "reserve":
            st[rid] = {**r, "state": "open", "counted": r["amount"]}
        elif rid in st:
            s = st[rid]
            if r["kind"] == "settle" and s["state"] == "open":
                s.update(state="uncertain" if r.get("uncertain") else "settled", counted=r["amount"])
            elif r["kind"] == "release" and s["state"] == "open":
                s.update(state="released", counted=0)
            elif r["kind"] == "uncertain" and s["state"] == "open":
                s.update(state="uncertain", counted=s["amount"])
            elif r["kind"] == "reconcile" and s["state"] in ("uncertain", "reconciled"):
                s.update(state="reconciled", counted=r["amount"])
    return st


def totals(st: Dict[str, Dict[str, Any]], start: datetime.datetime, end: datetime.datetime,
           where=lambda s: True) -> Dict[str, int]:
    t = {"reserved": 0, "settled": 0, "uncertain": 0}
    for s in st.values():
        if not where(s) or not (start <= instant(s["at"]) < end):
            continue
        if s["state"] == "open":
            t["reserved"] += s["counted"]
        elif s["state"] in ("settled", "reconciled"):
            t["settled"] += s["counted"]
        elif s["state"] == "uncertain":
            t["uncertain"] += s["counted"]
    return t


def _start_token(pid: int) -> Optional[str]:
    try:
        with open(f"/proc/{pid}/stat", "rb") as fh:
            return fh.read().rsplit(b")", 1)[1].split()[19].decode("ascii")
    except (OSError, IndexError, UnicodeDecodeError):
        return None


def _kernel32() -> Any:
    """Windows' kernel32 with its handle types declared (a HANDLE is pointer-wide, never read as a C int); a test
    stands it in to drive the Windows branch of _alive on any system."""
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    k.OpenProcess.restype = wintypes.HANDLE
    k.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    k.GetExitCodeProcess.restype = wintypes.BOOL
    k.CloseHandle.argtypes = (wintypes.HANDLE,)
    k.CloseHandle.restype = wintypes.BOOL
    return k


def _alive(pid: Any, start: Any) -> bool:
    if not isinstance(pid, int) or isinstance(pid, bool):
        return False
    if _windows():
        # a process that has ended stays openable while any handle to it is held (its parent's, for one); only its
        # exit code says whether it still runs (STILL_ACTIVE, 259)
        import ctypes
        from ctypes import wintypes
        k = _kernel32()
        h = k.OpenProcess(0x1000, False, pid)            # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        try:
            code = wintypes.DWORD()
            return bool(k.GetExitCodeProcess(h, ctypes.byref(code))) and code.value == 259
        finally:
            k.CloseHandle(h)
    if os.path.isdir("/proc"):
        now = _start_token(pid)
        return now is not None and (start is None or now == start)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _recover_locked(rows: List[Dict[str, Any]], now: datetime.datetime) -> List[str]:
    made = []
    for rid, s in fold(rows).items():
        if s["state"] == "open" and not _alive(s.get("pid"), s.get("pid_start")):
            row = {"kind": "uncertain", "id": rid, "at": iso(now),
                   "reason": "the process that reserved it is gone, with no settle or release: counted as spent "
                             "until the Owner reconciles it"}
            _append(row)
            rows.append(row)
            made.append(rid)
    _RECOVERED[str(ledger_path())] = True
    return made


def recover(now: Optional[datetime.datetime] = None) -> List[str]:
    """Reservations whose process is gone become uncertain. Run once per process before its first reservation, and
    by the ledger's route."""
    with locked():
        return _recover_locked(_read_lines(), instant(now or utc_now()))


# ── admission ──────────────────────────────────────────────────────────────────────────────────────────────────────
ENTITY_REFUSAL = ("an entity's commission never uses an outside model: its work runs on the native floor or the local "
                  "model (W2013, P7.14)")


def entity_refusal(commission: Any) -> Optional[str]:
    """W2013 - why a call for this commission is refused for being an entity's (or its store unread), or None."""
    try:
        from agentic_core.api import commissions as _cm2013
        scope = _cm2013.scope_of(commission)
    except Exception as exc:                     # noqa: BLE001 - a store not read whole admits nothing
        return f"the commission store could not be read whole ({exc.__class__.__name__}), so nothing is admitted"
    if scope is not None and scope != "platform":
        return ENTITY_REFUSAL
    return None


def delegation_cap(commission: Any, currency: Any, commission_max: Optional[int],
                   now: Optional[datetime.datetime] = None) -> Any:
    """G73 (FU-2840, P17.22) - A CALL COMMISSIONED BY A PROTOCOL DELEGATION (its N04 job's commission is the
    delegation's id, "dlg-..."): the commission's maximum lowered to the chain's budget, read now
    (interop/delegation.spend_max), or Refused: nothing when the budget is nothing or the chain no longer holds, and
    nothing across currencies. Any other commission's maximum is returned as given. It only ever lowers the maximum;
    reserve()'s period ceiling and balance still bind (the cap untouched)."""
    if not (isinstance(commission, str) and commission.startswith("dlg-")):
        return commission_max
    from agentic_core.interop import delegation as _dl73
    dmax = _dl73.spend_max(commission, currency, now)
    if isinstance(dmax, str):
        return Refused(dmax)
    return dmax if commission_max is None else min(commission_max, dmax)


def delegation_tree_refusal(commission: Any, st: Dict[str, Dict[str, Any]], amount: int,
                            now: Optional[datetime.datetime] = None) -> Optional[str]:
    """G73 review 1 (FU-2840): why a call commissioned by a protocol delegation would pass the budget of a link of its
    chain, counting every call held or spent under that link's whole tree (its children and theirs, each a commission
    of its own), or None. Any other commission: None. A chain not read whole admits nothing."""
    if not (isinstance(commission, str) and commission.startswith("dlg-")):
        return None
    from agentic_core.interop import delegation as _dl73
    try:
        links = _dl73.tree_budgets(commission, now)
    except Exception as exc:                     # noqa: BLE001 - a chain not read whole admits nothing
        return str(exc) if isinstance(exc, _dl73.Refused) else (
            f"the delegation ledger could not be read whole ({exc.__class__.__name__}), so nothing is admitted")
    lo = datetime.datetime.min.replace(tzinfo=datetime.timezone.utc)
    hi = (now or utc_now()) + datetime.timedelta(days=36600)
    for lid, budget, members in links:
        held = sum(totals(st, lo, hi, lambda s: s.get("commission") in members).values())
        if held + amount > budget:
            return (f"the delegation's budget: {held} held or spent under {lid}'s tree and {amount} more would pass "
                    f"{budget}")
    return None


def reserve(commission: Optional[str], use_class: str, role: str, max_input_tokens: int, max_output_tokens: int,
            batch: bool = False, *, provider: str = "anthropic", data_class: Optional[str] = None,
            features: Tuple[str, ...] = ("messages",), caching: bool = False, commission_max: Optional[int] = None,
            model: Optional[str] = None, now: Optional[datetime.datetime] = None) -> Any:
    """A reservation's id, or Refused(why). Every check is made under the lock, the record and the ledger read once."""
    if not (_int(max_input_tokens) and _int(max_output_tokens)):
        return Refused("the call's token bounds are not whole numbers, so its cost cannot be bounded")
    #  W2007 (P7.12) - THE OWNER'S STOP, read now, first of every check: every development use of an outside model is
    #  refused while the loop is stopped (an answer to a person is not the loop's, and is unaffected)
    from agentic_core.organism import loop_stop as _ls2007
    if _ls2007.refuses_use(use_class):
        return Refused(f"{_ls2007.LEDGER_REFUSAL}: the Owner's stop holds every development use, and {use_class!r} "
                       "is one")
    #  W2013 (P7.14 clause 2; merged round G07) - AN ENTITY'S COMMISSION NEVER USES AN OUTSIDE MODEL, whatever the switch
    #  says: an entity's work runs on the native floor or the local model (credits are the account holder's; resale
    #  waits for the solicitor). A commission named here is read now; a store not read whole admits nothing
    if commission is not None:
        why2013 = entity_refusal(commission)
        if why2013:
            return Refused(why2013)
    from agentic_core.ai import model_roles, use_register
    from agentic_core.ai import data_class as _dc
    cls = data_class if data_class is not None else _dc.current()
    if not (isinstance(cls, str) and use_register.permitted(use_class, cls)):
        return Refused(f"the use {use_class!r} is not registered permitted for the class {cls!r} (W2001's register)")
    for f in features:
        if not use_register.feature_approved(f, use_class):
            return Refused(f"the provider feature {f!r} is not approved for {use_class!r} (W2001's register)")
    model = model or model_roles.model_for(role, provider, [provider])
    if not model:
        return Refused(model_roles.NO_MODEL)
    try:
        with locked():
            at = instant(now or utc_now())
            #  W2007 (N04's review) - the stop read AGAIN under the ledger's lock: a call that waited for the lock
            #  while the Owner stopped the loop is refused, never admitted after the stop
            if _ls2007.refuses_use(use_class):
                return Refused(f"{_ls2007.LEDGER_REFUSAL}: the Owner's stop holds every development use, and "
                               f"{use_class!r} is one")
            rows = _read_lines()
            if not _RECOVERED.get(str(ledger_path())):
                _recover_locked(rows, at)
            got = read_record()
            if not got["ok"]:
                return Refused(got["why"])
            rec = got["record"]
            age = at - instant(rec["entered_at"])
            if age > datetime.timedelta(days=rec["staleness_days"]) or age < datetime.timedelta(0):
                return Refused(f"the balance record is stale: entered {iso(instant(rec['entered_at']))}, older than its "
                               f"limit of {rec['staleness_days']} day(s), or entered after now")
            if at.date() >= datetime.date.fromisoformat(rec["expiry"]):
                return Refused("the balance has expired by the record's expiry date")
            if rec["purchased_balance_zero"] != "yes":
                return Refused("the purchased balance is not attested zero, so a call could draw on it")
            if rec["auto_reload_off"] != "yes":
                return Refused("auto-reload is not attested off, so a call could buy more")
            bind = rec["bindings"].get(f"{role}.{provider}") or rec["bindings"].get(role)
            if not bind:
                return Refused(f"the balance record binds no price row to the role {role} on {provider}")
            if bind["model"] != model:
                return Refused(f"the role {role}'s model has changed since the record bound it to a price row, so "
                               "no row is bound to the model named now")
            pr = price_row(bind["row"])
            if not pr["ok"]:
                return Refused(pr["why"])
            row = pr["row"]
            if row.get("role") != role or row.get("provider") != provider:
                return Refused(f"the bound row {bind['row']} is not {role}'s on {provider}")
            if row["currency"] != rec["currency"]:
                return Refused(f"the record is in {rec['currency']} and the price row in {row['currency']}: nothing "
                               "here converts a currency")
            amount = exposure(row, max_input_tokens, max_output_tokens, batch, caching)
            st = fold(rows)
            p0, p1 = period(at, rec["cycle_start_day"])
            used = sum(totals(st, p0, p1).values())
            if used + amount > rec["ceiling"]:
                return Refused(f"the period's ceiling: {used} spent or held and {amount} more would pass "
                               f"{rec['ceiling']} ({rec['currency']} micro-units)")
            since = sum(totals(st, instant(rec["entered_at"]), at + datetime.timedelta(days=36600)).values())
            if since + amount > rec["amount"]:
                return Refused(f"the balance: {since} spent or held since the record was entered and {amount} more "
                               f"would pass its {rec['amount']}")
            wl = rec.get("workspace_limit")
            if wl and wl["currency"] == row["currency"]:
                m0, m1 = calendar_month(at)
                month = sum(totals(st, m0, m1).values())
                if month + amount > wl["amount"]:
                    return Refused(f"the workspace spend limit for the calendar month: {month} and {amount} more "
                                   f"would pass {wl['amount']}")
            #  G73 (FU-2840, P17.22) - a call commissioned by a protocol delegation holds at most its chain's budget
            commission_max = delegation_cap(commission, row["currency"], commission_max, at)
            if isinstance(commission_max, Refused):
                return commission_max
            if commission_max is not None:
                if not _int(commission_max):
                    return Refused("the commission's maximum is not a whole number")
                mine = sum(totals(st, datetime.datetime.min.replace(tzinfo=datetime.timezone.utc),
                                  at + datetime.timedelta(days=36600),
                                  lambda s: s.get("commission") == commission).values())
                if mine + amount > commission_max:
                    return Refused(f"the commission's maximum: {mine} and {amount} more would pass {commission_max}")
            #  G73 review 1 (FU-2840) - a delegation's budget is its whole tree's: each link of the chain holds every
            #  call commissioned anywhere under it (siblings and the link itself) within that link's budget
            why_tree = delegation_tree_refusal(commission, st, amount, at)
            if why_tree:
                return Refused(why_tree)
            rid = "r-" + uuid.uuid4().hex
            _append({"kind": "reserve", "id": rid, "at": iso(at), "pid": os.getpid(),
                     "pid_start": _start_token(os.getpid()), "commission": commission, "use_class": use_class,
                     "role": role, "provider": provider, "price_row": bind["row"], "batch": bool(batch),
                     "caching": bool(caching), "max_input_tokens": max_input_tokens,
                     "max_output_tokens": max_output_tokens, "amount": amount, "currency": row["currency"]})
            return rid
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return Refused(f"the ledger could not be read whole or written ({exc.__class__.__name__}), so nothing is "
                       "admitted")


def _finish(rid: str, row: Dict[str, Any]) -> Dict[str, Any]:
    with locked():
        rows = _read_lines()
        s = fold(rows).get(rid)
        if s is None:
            return {"ok": False, "why": f"no reservation {rid}"}
        if s["state"] != "open":
            return {"ok": False, "why": f"the reservation is {s['state']} already; only the Owner's reconcile changes "
                                        "an uncertain one", "state": s["state"], "counted": s["counted"]}
        _append({**row, "id": rid, "at": iso(utc_now())})
        return {"ok": True, "state": fold(rows + [{**row, "id": rid}])[rid]["state"], "reserved": s["amount"],
                "currency": s["currency"], "row": s}


def settle(rid: Any, usage: Any) -> Dict[str, Any]:
    """The exact cost from the usage, once; with no usage readable, settled at the reservation and marked uncertain."""
    if isinstance(rid, Refused) or not rid:
        return {"ok": False, "why": "nothing was reserved"}
    with locked():
        s = fold(_read_lines()).get(rid)
    if s is None:
        return {"ok": False, "why": f"no reservation {rid}"}
    pr = price_row(s["price_row"])
    cost, basis = (usage_cost(pr["row"], usage, s.get("batch")) if pr["ok"] else
                   (None, f"its price row can no longer be read ({pr['why']})"))
    row = ({"kind": "settle", "amount": cost, "uncertain": False, "basis": basis} if cost is not None else
           {"kind": "settle", "amount": s["amount"], "uncertain": True,
            "basis": f"settled at the reservation and uncertain: {basis}"})
    out = _finish(rid, row)
    if out.get("ok"):
        out.update(settled=row["amount"] if not row["uncertain"] else "uncertain", amount=row["amount"],
                   basis=row["basis"])
    return out


def release(rid: Any, reason: str) -> Dict[str, Any]:
    """Nothing was sent: the reservation counts nothing."""
    if isinstance(rid, Refused) or not rid:
        return {"ok": False, "why": "nothing was reserved"}
    return _finish(rid, {"kind": "release", "amount": 0, "reason": str(reason)[:300]})


def reconcile(rid: str, amount: int, source: str = "console") -> Dict[str, Any]:
    """The Owner's: an uncertain row set to the amount the provider's console shows for it."""
    if not _int(amount):
        return {"ok": False, "why": "the amount is not a whole number of micro-units"}
    with locked():
        rows = _read_lines()
        s = fold(rows).get(rid)
        if s is None or s["state"] not in ("uncertain", "reconciled"):
            return {"ok": False, "why": f"{rid} is not an uncertain reservation"}
        _append({"kind": "reconcile", "id": rid, "at": iso(utc_now()), "amount": amount, "from": source})
        return {"ok": True, "id": rid, "amount": amount}


def repair(now: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    """The Owner's: a torn LAST line moved aside into a dated file and the move recorded; never a deletion."""
    with locked():
        p = ledger_path()
        if not p.exists():
            return {"ok": True, "repaired": False, "why": "there is no ledger, so nothing to repair"}
        if p.stat().st_size > LEDGER_CAP:
            return {"ok": False, "repaired": False, "why": "the ledger is larger than this reader reads whole"}
        data = p.read_bytes()
        cut = data.rfind(b"\n") + 1                 # the end of the last whole line (0 when there is none)
        head, tail = data[:cut], data[cut:]
        try:
            for i, ln in enumerate(head.decode("utf-8").split("\n")):
                if ln.strip():
                    row = strict_loads(ln)
                    if not isinstance(row, dict) or "kind" not in row:
                        raise ValueError(f"line {i + 1} is not a ledger row")
        except (ValueError, UnicodeDecodeError) as exc:
            return {"ok": False, "repaired": False,
                    "why": f"a line before the last is not whole ({exc.__class__.__name__}): only a torn last line is "
                           "moved aside; the Owner reads the file, and nothing was changed"}
        if not tail:
            return {"ok": True, "repaired": False, "why": "the last line is whole, so nothing to repair"}
        at = instant(now or utc_now())
        aside = ledger_dir().joinpath("ledger.torn-" + at.strftime("%Y%m%dT%H%M%S%fZ") + ".jsonl")
        if aside.exists():
            return {"ok": False, "repaired": False, "why": f"{aside.name} exists already; nothing was changed"}
        with open(aside, "xb") as fh:
            fh.write(tail)
            fh.flush()
            os.fsync(fh.fileno())
        with open(p, "r+b") as fh:
            fh.truncate(cut)
            fh.flush()
            os.fsync(fh.fileno())
        row = {"kind": "repair", "at": iso(at), "moved_to": aside.name, "bytes": len(tail),
               "reason": "a torn last line (a crash mid-write) moved aside, byte for byte, by the Owner's repair; a torn "
                         "reserve was never sent, and a torn settle leaves its reservation to become uncertain"}
        _append(row)
        return {"ok": True, "repaired": True, "moved_to": aside.name, "bytes": len(tail)}


def evidence(rid: Any, settled: Optional[Dict[str, Any]] = None, commission: Optional[str] = None,
             use_class: Optional[str] = None) -> Dict[str, Any]:
    """The call evidence's money fields."""
    if isinstance(rid, Refused) or not rid:
        return {"commission_id": commission, "use_class": use_class, "reservation_id": None, "settled": None,
                "currency": None, "admission": "refused", "admission_why": str(rid) if rid else "not reserved"}
    st = (settled or {})
    return {"commission_id": commission, "use_class": use_class, "reservation_id": rid,
            "settled": st.get("settled"), "currency": st.get("currency"), "admission": "admitted",
            "settle_basis": st.get("basis") or st.get("why")}


def state(now: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    at = instant(now or utc_now())
    got = read_record()
    if not got["ok"]:
        return {"state": "no record" if not got.get("present") else "refused", "why": got["why"]}
    rec = got["record"]
    with locked():
        rows = _read_lines()
        _recover_locked(rows, at)
    p0, p1 = period(at, rec["cycle_start_day"])
    t = totals(fold(rows), p0, p1)
    age = at - instant(rec["entered_at"])
    wl = rec.get("workspace_limit")
    return {"state": "read", "period": {"from": iso(p0), "to": iso(p1), "basis": "the billing cycle from the record's "
                                        f"start day ({rec['cycle_start_day']}), in UTC"},
            **t, "ceiling": rec["ceiling"], "currency": rec["currency"],
            "record_age_days": age.days, "staleness_limit_days": rec["staleness_days"],
            "stale": age > datetime.timedelta(days=rec["staleness_days"]),
            "purchased_balance_zero": rec["purchased_balance_zero"], "auto_reload_off": rec["auto_reload_off"],
            "workspace_limit": (None if not wl else {**wl, "compared": wl["currency"] == rec["currency"]}),
            #  W2007 (P7.12) - the Owner's two optional figures, entered with the record (never fetched: no API reads
            #  either), said with the day they were entered
            "entered_by_the_owner": {"ci_minutes": rec.get("ci_minutes"),
                                     "weekly_allowance": rec.get("weekly_allowance"),
                                     "entered_on": str(rec["entered_at"])[:10],
                                     "basis": "typed by the Owner with the balance record; no route or API reads them"},
            "said": ("figures are integers of micro-units of the record's currency (1 = one millionth); reserved is "
                     "held for calls in flight, uncertain is counted as spent until the Owner reconciles it; no "
                     "route writes the record, the ceiling or the ledger")}


# ── one outside call, admitted and closed: the gateway's stream, the orchestrator's query and the avatar's image ───────
USE_RUNTIME = "runtime_answer_for_a_person"       # W2001's use for an answer to a person's request
INPUT_OVERHEAD = 256       # tokens allowed for the message's own framing, beside the text
#  review 1 (2026-12-05): material whose tokens its bytes do not bound. An image is priced by its size in pixels and an
#  audio clip by its length, not by its bytes, so input_bound could reserve less than the call costs: a call carrying
#  either is refused here, before reserve, until a round prices it by its own measure
NOT_BOUNDED_BY_BYTES = {"vision_pdf": "an image or a document read as pixels", "audio": "an audio clip"}


def input_bound(*texts: Any) -> int:
    """The most input tokens the texts can be: no more than their UTF-8 bytes (a token stands for at least one byte),
    and INPUT_OVERHEAD for the message's framing. A bound, never an estimate: it is reserved, then settled exactly."""
    return sum(len(str(t or "").encode("utf-8")) for t in texts) + INPUT_OVERHEAD


#  G99 (FU-3065; W3446) - WHOSE BUDGET A CALL IS WITHIN. The gateway's one way in (admit_call) named no commission, so a
#  call made inside a protocol job was held by the Owner's period ceiling alone. The job runner (organism/jobs.run) marks
#  every call made inside a job a protocol delegation commissioned; a mark is only ever a delegation's id, and an inner
#  block never lifts it. Everything else reserve() checks (the Owner's ceiling and balance) still binds.
_COMMISSIONED: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("g99_commissioned", default=None)


@contextmanager
def commissioned(commission: Any) -> Iterator[None]:
    """Every call admitted inside is commissioned by this protocol delegation ("dlg-..."); any other id marks nothing."""
    if not (isinstance(commission, str) and commission.startswith("dlg-")):
        yield
        return
    token = _COMMISSIONED.set(commission)
    try:
        yield
    finally:
        _COMMISSIONED.reset(token)


def admit_call(provider: str, *texts: Any, max_output: int, features: Tuple[str, ...] = ("messages",),
               role: str = "runtime_small", use_class: str = USE_RUNTIME,
               keyed: Optional[List[str]] = None, data_class: Optional[str] = None) -> Dict[str, Any]:
    """The role (W2002) and then the money (W2003): {"send", "why", "model", "rid", "evidence"}. send False is a skip:
    nothing was sent, and the evidence says why."""
    from agentic_core.ai import model_roles
    a = model_roles.admit_provider(role, provider, keyed)
    ev: Dict[str, Any] = {"role": role, "provider": provider, "model_named": a["model_named"],
                          "setting": a["setting"], "effort": a.get("effort"),
                          "commission_id": _COMMISSIONED.get(),
                          "use_class": use_class, "reservation_id": None, "settled": None, "currency": None,
                          "provider_reported_model": None}
    if not a["send"]:
        return {"send": False, "why": a["why"], "evidence": {**ev, "skipped_because": a["why"]}}
    unbounded = [NOT_BOUNDED_BY_BYTES[f] for f in features if f in NOT_BOUNDED_BY_BYTES]
    if unbounded:
        why = ("not admitted in money: the call carries " + " and ".join(unbounded) + ", whose tokens its bytes do not "
               "bound, so the most it can cost is not known and nothing is reserved")
        return {"send": False, "why": why, "evidence": {**ev, "skipped_because": why}}
    rid = reserve(_COMMISSIONED.get(), use_class, role, input_bound(*texts), max_output, provider=provider, features=features,
                  model=a["model"], data_class=data_class)
    if isinstance(rid, Refused):
        why = "not admitted in money: " + str(rid)
        return {"send": False, "why": why, "evidence": {**ev, "skipped_because": why}}
    return {"send": True, "why": "admitted", "model": a["model"], "rid": rid,
            "evidence": {**ev, "reservation_id": rid}}


def close_call(adm: Dict[str, Any], usage: Any = None, sent: bool = True, reported_model: Any = None,
               reason: str = "") -> Dict[str, Any]:
    """After the call: settled from its usage (uncertain without one) when it was sent, released when nothing was."""
    ev = adm["evidence"]
    if not adm.get("rid"):
        return ev
    out = settle(adm["rid"], usage) if sent else release(adm["rid"], reason or "nothing was sent")
    ev.update(settled=(out.get("settled") if sent else 0) if out.get("ok") else ev.get("settled"),
              currency=out.get("currency"), settle_basis=out.get("basis") or out.get("why") or reason or None,
              provider_reported_model=reported_model if isinstance(reported_model, str) else None)
    return ev


@router.get("/ledger")
async def spend_ledger_state():
    """The money ledger's period and figures, for an administrator (mounted behind require_admin)."""
    try:
        return state()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return {"state": "refused", "why": f"the ledger could not be read whole ({exc.__class__.__name__})"}


@router.get("/gateway-pacing")
async def gateway_pacing():
    """W2015 (N08; FU-2132) - the AI gateway's wait record, for an administrator (mounted behind require_admin): read
    only, so scripts/release_caps_measure.py over HTTP keeps the gateway's pacing apart from a route's time."""
    from agentic_core.ai import gateway as _gw2015
    return _gw2015.pacing_record()


#  W2015 (N08, P7.15 clause 3) - THE RECONCILIATION OF A LIVE RUN, THE OWNER'S: the ledger's figures over a window
#  against the figure the Owner reads in the provider's Console and types, the difference RECORDED WHATEVER IT IS (a
#  zero difference too, a negative one too). Appended to data/spend/reconciliations.jsonl, never edited; nothing is
#  admitted or refused differently by it, and nothing reads the Console (no API gives it).
RECONCILIATIONS = "reconciliations.jsonl"


def reconciliations_path() -> pathlib.Path:
    return ledger_dir().joinpath(RECONCILIATIONS)


def reconcile_window(console: int, start: datetime.datetime, end: datetime.datetime, note: str = "") -> Dict[str, Any]:
    """The ledger's settled and uncertain figures in [start, end), the Owner's Console figure, and the difference
    (console - counted), recorded whatever it is. Refused only when a figure is not a whole number of micro-units or
    the window is empty."""
    if not _int(console):
        return {"ok": False, "why": "the Console figure is not a whole number of micro-units"}
    if not start < end:
        return {"ok": False, "why": "the window is empty: its start is not before its end"}
    got = read_record()
    with locked():
        rows = _read_lines()
        t = totals(fold(rows), start, end)
        counted = t["settled"] + t["uncertain"]
        rec = {"kind": "window-reconciliation", "at": iso(utc_now()), "from": iso(start), "to": iso(end),
               "console": console, "ledger_settled": t["settled"], "ledger_uncertain": t["uncertain"],
               "ledger_reserved_open": t["reserved"], "difference": console - counted,
               "currency": (got.get("record") or {}).get("currency") if got.get("ok") else None,
               "note": str(note or "")[:200],
               "said": ("the difference is the Console's figure less the ledger's settled and uncertain figures in the "
                        "window, in micro-units; it is recorded whatever it is, and changes no admission")}
        d = reconciliations_path()
        d.parent.mkdir(parents=True, exist_ok=True)
        with open(d, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(rec, sort_keys=True, ensure_ascii=True) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
    return {"ok": True, **rec}


def main(argv: Optional[List[str]] = None) -> int:
    """python -m agentic_core.ai.spend_ledger repair: the Owner's, on the machine (no route runs it)."""
    import sys
    args = list(sys.argv[1:] if argv is None else argv)
    if args != ["repair"]:
        print("usage: python -m agentic_core.ai.spend_ledger repair", file=sys.stderr)
        return 2
    out = repair()
    print(json.dumps(out, sort_keys=True))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
