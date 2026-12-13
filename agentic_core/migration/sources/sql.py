"""THE SQLITE SOURCE (W3115 in part, merged round G24 BM-14; P16.17): A CUSTOMER'S SQLITE FILE, READ ONLY, AS
UNTRUSTED.

A SQLite database a person uploaded under a mandate (staging.py: it lands in quarantine, the screens check its magic
bytes and size, and it reaches the raw zone only when they pass or a person releases it). This source keeps the source
contract (contract/1) and reads it through the standard library's sqlite3 only: no driver is added and the product's
lock is unchanged (PostgreSQL and MySQL/MariaDB through drivers behind ext_runner are BM-14's other part, held until a
customer's records are in such a database: OD-B9, OD-B11).

THE FILE IS UNTRUSTED:
  * the path is under the mandate's raw zone only: a part with "..", an absolute or a drive part, a backslash, or any
    link on the way is refused before anything is opened (path_of);
  * it is opened by URI "file:...?mode=ro&immutable=1" (read only; the raw zone's copy never changes while it is
    read, so SQLite's immutable flag is true of it), with uri=True, and then:
      - PRAGMA query_only=ON and PRAGMA trusted_schema=OFF;
      - where the interpreter offers it (setconfig, Python 3.12), defensive on and triggers, views, the extension
        loader and a trusted schema off;
      - enable_load_extension(False): no extension is ever loaded;
      - an AUTHORIZER (the floor every interpreter has) that allows only a SELECT, a read of the main database's own
        tables made by the statement itself (never inside a trigger or a view), the functions FUNCTIONS and the
        pragmas PRAGMAS: ATTACH, DETACH, every write, every schema change, a transaction and any other pragma or
        function are denied by SQLite before they run;
      - a progress handler that stops any statement past TIME_BUDGET_S seconds (bounded in time);
  * stored code never runs: a view, a trigger and a virtual table are never read (each a "not inspected" object with
    the reason), and a generated column is never selected;
  * NO FREE SQL: every statement is built here from the catalogue the file reported, identifiers quoted; statement()
    refuses anything that is not one SELECT before it reaches sqlite3 (P16.17 clause 1);
  * bounded: the file's bytes (SQLITE_BYTES_MAX), tables (TABLES_MAX), columns (COLUMNS_MAX), rows per table and
    in the whole file (ROWS_MAX; each table counted before it is read), a cell's text (CELL_MAX); a blob is never read as text (its size is said).

INCREMENTAL POLLING (read_changes): a cursor column declared per table (a monotonic id or an updated_at); the
checkpoint is kept per (mandate, source, table) in data/migrations/<mandate_id>/sql_cursors.json. A cursor that goes
backwards or a row count that falls PAUSES the source (P16.17 clause 2): an exception for a person, never a silent
reset; only a person (the mandate's representative) resumes it, and the checkpoint is kept.

No credential is taken (a SQLite file has none; a server dialect's credential is only ever a credential_ref, BM-14's
other part). Nothing here calls a model, sets a switch, reaches the network or writes to the customer's file."""
from __future__ import annotations

import datetime
import hashlib
import os
import pathlib
import re
import sqlite3
import time
from typing import Any, Dict, Iterator, List, Optional, Tuple

from agentic_core.migration import contract as C
from agentic_core.migration import mandate as M

KIND = "sqlite"
EXTENSIONS = (".sqlite", ".sqlite3", ".db")
MAGIC = b"SQLite format 3\x00"
SQLITE_BYTES_MAX = 250 * 1024 * 1024
TABLES_MAX = 512
COLUMNS_MAX = 512
ROWS_MAX = 1_000_000
CELL_MAX = 32_767
TIME_BUDGET_S = 30.0
PROGRESS_EVERY = 1_000
BATCH_MOST = 5_000
LIMITS = {"bytes": SQLITE_BYTES_MAX, "tables": TABLES_MAX, "columns": COLUMNS_MAX, "rows": ROWS_MAX,
          "cell": CELL_MAX, "time_seconds": TIME_BUDGET_S}
FUNCTIONS = ("count", "max")
PRAGMAS = ("table_xinfo",)
LIMITATIONS = [
    "reads only a SQLite file a person uploaded under this mandate, read only; it reaches no server and no network",
    "the file is untrusted: no stored code runs (views, triggers and virtual tables are not read; generated columns "
    "are not selected), nothing is attached and no extension is loaded",
    "no free SQL: every statement is a SELECT built from the file's own catalogue",
    "a blob is never read as text: its size is said",
    "PostgreSQL and MySQL/MariaDB are not read here (BM-14's drivers, held until a customer's records are in one)",
]
_IDENT = re.compile(r"^[^\x00]{1,128}\Z")
_SELECT = re.compile(r"^SELECT [^;]*\Z", re.S)


class Refused(C.Refused):
    pass


class Paused(Refused):
    """A cursor went backwards or a table's rows fell: the source is paused for a person; nothing is reset."""


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ── the path: under the mandate's raw zone only, no step up, no link ─────────────────────────────────────────────

def path_of(mandate_id: str, rel: Any) -> pathlib.Path:
    """The file at rel under data/migrations/<mandate_id>/raw/: refused for a part with "..", an absolute or drive
    part, a backslash or an empty part, a link anywhere on the way, a path outside the raw zone, or no regular file."""
    if not isinstance(rel, str) or not rel or "\\" in rel or "\x00" in rel or rel.startswith("/") \
            or re.match(r"^[A-Za-z]:", rel):
        raise Refused("a SQLite source names a path inside the mandate's raw zone")
    parts = rel.split("/")
    if any(p in ("", ".", "..") for p in parts) or parts[0] != "raw":
        raise Refused("a SQLite source's path has no step up, no empty part and starts in the raw zone")
    base = pathlib.Path(M.zone_path(mandate_id))
    here = base
    for p in parts:
        here = here / p
        if os.path.islink(here):
            raise Refused("a link on a SQLite source's path is refused; links are never followed")
    p = M.zone_path(mandate_id, *parts)
    if not p.is_file() or os.path.islink(p):
        raise Refused("no such file in the raw zone", 404)
    return p


# ── statements: built here, one SELECT, checked before they reach sqlite3 ────────────────────────────────────────

def quote(name: str) -> str:
    if not isinstance(name, str) or not _IDENT.match(name):
        raise Refused("an identifier the catalogue reported, at most 128 characters")
    return '"' + name.replace('"', '""') + '"'


def statement(sql: str) -> str:
    """The one door to sqlite3: one SELECT and nothing else (no second statement, no write, no ATTACH, no PRAGMA but
    the catalogue's own), or Refused BEFORE the driver is reached."""
    s = str(sql).strip()
    if s.startswith("PRAGMA main.table_xinfo("):
        if ";" in s:
            raise Refused("one statement only")
        return s
    if not _SELECT.match(s):
        raise Refused("a statement that is not one SELECT is refused before it reaches the driver")
    bad = re.search(r"\b(ATTACH|DETACH|INSERT|UPDATE|DELETE|REPLACE|CREATE|DROP|ALTER|VACUUM|PRAGMA|"
                    r"load_extension|readfile|writefile|edit)\b", re.sub(r'"(?:[^"]|"")*"', '""', s), re.I)
    if bad:
        raise Refused(f"a statement naming {bad.group(1).upper()} is refused before it reaches the driver")
    return s


# ── opening ──────────────────────────────────────────────────────────────────────────────────────────────────────

_ALLOW = {sqlite3.SQLITE_SELECT}


def _authorizer(action: int, a1: Optional[str], a2: Optional[str], db: Optional[str], inner: Optional[str]) -> int:
    """SQLite's own floor: a SELECT, a read of the main database's own tables by the statement itself (never from
    inside a trigger or a view: inner names one), FUNCTIONS and PRAGMAS; everything else denied before it runs."""
    if action in _ALLOW:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ:
        return sqlite3.SQLITE_OK if db == "main" and inner is None else sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_FUNCTION:
        return sqlite3.SQLITE_OK if str(a2 or "").lower() in FUNCTIONS else sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_PRAGMA:
        return sqlite3.SQLITE_OK if str(a1 or "").lower() in PRAGMAS and a2 is not None else sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_DENY


def open_readonly(path: pathlib.Path) -> sqlite3.Connection:
    """The file opened read only and immutable by URI, every defence on before the first statement."""
    p = pathlib.Path(path)
    if os.path.islink(p) or not p.is_file():
        raise Refused("no such file")
    size = p.stat().st_size
    if size > SQLITE_BYTES_MAX:
        raise Refused(f"a SQLite file larger than {SQLITE_BYTES_MAX:,} bytes (limit: bytes)")
    with open(p, "rb") as f:
        if f.read(len(MAGIC)) != MAGIC:
            raise Refused("the file's magic bytes are not a SQLite database's")
    uri = p.resolve().as_uri() + "?mode=ro&immutable=1"
    con = sqlite3.connect(uri, uri=True, isolation_level=None, check_same_thread=True, timeout=0)
    try:
        if hasattr(con, "enable_load_extension"):
            con.enable_load_extension(False)
        setconfig = getattr(con, "setconfig", None)
        if setconfig is not None:
            for name, on in (("SQLITE_DBCONFIG_DEFENSIVE", True), ("SQLITE_DBCONFIG_ENABLE_TRIGGER", False),
                             ("SQLITE_DBCONFIG_ENABLE_VIEW", False), ("SQLITE_DBCONFIG_TRUSTED_SCHEMA", False),
                             ("SQLITE_DBCONFIG_ENABLE_LOAD_EXTENSION", False)):
                op = getattr(sqlite3, name, None)
                if op is not None:
                    setconfig(op, on)
        con.execute("PRAGMA query_only=ON")
        con.execute("PRAGMA trusted_schema=OFF")
        con.set_authorizer(_authorizer)
    except Exception:
        con.close()
        raise
    return con


def _run(con: sqlite3.Connection, sql: str, params: Tuple[Any, ...] = ()) -> List[Tuple[Any, ...]]:
    """One checked statement, bounded in time by the progress handler; rows fetched at most ROWS_MAX + 1."""
    s = statement(sql)
    deadline = time.monotonic() + TIME_BUDGET_S
    con.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, PROGRESS_EVERY)
    try:
        cur = con.execute(s, params)
        out = cur.fetchmany(ROWS_MAX + 1)
    except sqlite3.OperationalError as e:
        if "interrupt" in str(e).lower():
            raise Refused(f"a statement ran past {TIME_BUDGET_S:g} seconds (limit: time_seconds)") from None
        raise Refused(f"the file refused the read ({str(e)[:80]})") from None
    except sqlite3.DatabaseError as e:
        raise Refused(f"the file is not a database that can be read ({type(e).__name__})") from None
    finally:
        con.set_progress_handler(None, 0)
    return out


def _cell(v: Any) -> Any:
    if v is None or isinstance(v, (int, bool)):
        return v
    if isinstance(v, float):
        return repr(v)
    if isinstance(v, (bytes, bytearray, memoryview)):
        return f"(a blob of {len(bytes(v))} bytes, not read)"
    s = str(v)
    if len(s) > CELL_MAX:
        raise Refused(f"a cell longer than {CELL_MAX:,} characters (limit: cell)")
    return s


# ── the catalogue ────────────────────────────────────────────────────────────────────────────────────────────────

def catalogue(con: sqlite3.Connection) -> List[Dict[str, Any]]:
    """Every object of the file: a table is readable (its ordinary columns named, generated columns left out); a
    view, a trigger and a virtual table are stored code, never read; an index is the file's own."""
    rows = _run(con, 'SELECT "type", "name", "tbl_name", "sql" FROM "main"."sqlite_master"')
    if len(rows) > TABLES_MAX * 4:
        raise Refused(f"more than {TABLES_MAX} tables (limit: tables)")
    out: List[Dict[str, Any]] = []
    for typ, name, _tbl, sql in rows:
        if typ == "index" or not isinstance(name, str):
            continue
        if name.startswith("sqlite_"):
            continue
        text = str(sql or "")
        if typ in ("view", "trigger"):
            out.append({"name": name, "kind": typ, "readable": False,
                        "why": f"a {typ} is stored code: it is never run"})
            continue
        if re.match(r"\s*CREATE\s+VIRTUAL\s+TABLE", text, re.I):
            out.append({"name": name, "kind": "virtual table", "readable": False,
                        "why": "a virtual table runs a module's code: it is never read"})
            continue
        if typ != "table":
            continue
        cols = _run(con, f"PRAGMA main.table_xinfo({quote(name)})")
        if len(cols) > COLUMNS_MAX:
            out.append({"name": name, "kind": "table", "readable": False, "why": f"more than {COLUMNS_MAX} columns",
                        "limit": "columns"})
            continue
        plain = [(c[1], str(c[2] or "")) for c in cols if (c[6] if len(c) > 6 else 0) == 0]
        gen = [c[1] for c in cols if (c[6] if len(c) > 6 else 0) != 0]
        rowid = not re.search(r"\bWITHOUT\s+ROWID\b", text, re.I)
        out.append({"name": name, "kind": "table", "readable": True, "columns": plain, "generated_left_out": gen,
                    "rowid": rowid})
    if sum(1 for o in out if o["kind"] == "table") > TABLES_MAX:
        raise Refused(f"more than {TABLES_MAX} tables (limit: tables)")
    return out


def _select(t: Dict[str, Any], where: str = "", order: Optional[str] = None) -> str:
    cols = ", ".join(quote(c) for c, _ in t["columns"]) or "1"
    key = '"rowid", ' if t["rowid"] else ""
    sql = f"SELECT {key}{cols} FROM \"main\".{quote(t['name'])}"
    if where:
        sql += f" WHERE {where}"
    if order:
        sql += f" ORDER BY {order}"
    return sql + f" LIMIT {ROWS_MAX + 1}"


def rows_of(con: sqlite3.Connection, t: Dict[str, Any], obj: str, ref0: str, where: str = "",
            params: Tuple[Any, ...] = (), order: Optional[str] = None) -> Iterator[Dict[str, Any]]:
    """Every row of one readable table, as records {source_ref, object, values, bytes, disposition}."""
    import json
    got = _run(con, _select(t, where, order), params)
    if len(got) > ROWS_MAX:
        raise Refused(f"more than {ROWS_MAX:,} rows (limit: rows)")
    names = [c for c, _ in t["columns"]]
    for i, row in enumerate(got, 1):
        k = row[0] if t["rowid"] else i
        vals = {n: _cell(v) for n, v in zip(names, row[1:] if t["rowid"] else row)}
        yield {"source_ref": f"{ref0}:{t['name'][:60]}:{k}", "object": obj, "values": vals,
               "bytes": len(json.dumps(vals, sort_keys=True, default=str)), "disposition": "read"}


def read_upload(path: pathlib.Path, name: str, ref0: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """staging's reader for a SQLite upload in the raw zone: (each object's inspection, every record). An object
    not read says why (it is never reported empty); a file that cannot be opened is one object not inspected."""
    try:
        con = open_readonly(path)
    except (Refused, sqlite3.Error) as e:
        return [C.Inspection(name, False, f"the SQLite file was not read ({str(e)[:160]})")], []
    insp: List[Dict[str, Any]] = []
    recs: List[Dict[str, Any]] = []
    total = 0
    try:
        try:
            objs = catalogue(con)
        except Refused as e:
            return [C.Inspection(name, False, f"the catalogue was not read ({str(e)[:160]})")], []
        for t in objs:
            obj = f"{name}!{t['name']}"
            if not t["readable"]:
                insp.append(C.Inspection(obj, False, t["why"], **({"limit": t["limit"]} if t.get("limit") else {})))
                continue
            #  review 1 of G24 - THE ROWS BOUND IS THE FILE'S, NOT ONLY EACH TABLE'S: every table is counted before a
            #  row of it is fetched, and a table that would take the file past ROWS_MAX rows in all is not read (a
            #  250 MB file of many small tables otherwise became tens of millions of records in memory at once)
            try:
                n = _run(con, f"SELECT count(*) FROM \"main\".{quote(t['name'])}")[0][0]
            except Refused as e:
                insp.append(C.Inspection(obj, False, str(e)[:200]))
                continue
            if not isinstance(n, int) or n > ROWS_MAX:
                insp.append(C.Inspection(obj, False, f"more than {ROWS_MAX:,} rows (limit: rows)", limit="rows"))
                continue
            if total + n > ROWS_MAX:
                insp.append(C.Inspection(obj, False, f"the file's tables together hold more than {ROWS_MAX:,} rows "
                                                     "(limit: rows)", limit="rows"))
                continue
            try:
                got = list(rows_of(con, t, obj, ref0))
            except Refused as e:
                insp.append(C.Inspection(obj, False, str(e)[:200]))
                continue
            insp.append(C.Inspection(obj, True, "read whole by the SQLite source (read only)", len(got)))
            recs.extend(got)
            total += len(got)
    finally:
        con.close()
    return insp, recs


# ── the source (contract/1) ──────────────────────────────────────────────────────────────────────────────────────

def _cursors_path(mandate_id: str) -> pathlib.Path:
    return M.zone_path(mandate_id, "sql_cursors.json")


def _cursors_read(mandate_id: str) -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    return read_json_strict(_cursors_path(mandate_id), dict, expect=dict)


def _cursors_write(mandate_id: str, d: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    p = _cursors_path(mandate_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(p, d)


def _cursors_lock(mandate_id: str):
    from agentic_core.config import store_lock
    return store_lock(_cursors_path(mandate_id))


class SqliteSource:
    """One SQLite file of a mandate's raw zone, through contract/1. config: {"path": "raw/files/<item>/<file>",
    "source": a name for the checkpoints, "cursors": {table: column}}; nothing else (no credential is taken)."""

    CONFIG = ("path", "source", "cursors")

    def __init__(self, mandate_id: str, config: Dict[str, Any]):
        if not isinstance(config, dict) or set(config) - set(self.CONFIG):
            raise Refused(f"a SQLite source takes {', '.join(self.CONFIG)} only (no credential, no SQL)")
        if not M.valid_id(mandate_id) or M.current(mandate_id) is None:
            raise Refused("no such mandate", 404)
        self.mandate_id = mandate_id
        self.path = path_of(mandate_id, config.get("path"))
        self.source = str(config.get("source") or self.path.name)[:80]
        cur = config.get("cursors") or {}
        if not isinstance(cur, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in cur.items()):
            raise Refused("cursors name one column per table")
        self.cursors = dict(cur)
        self._con: Optional[sqlite3.Connection] = None
        self.revoked = False

    # contract/1 ---------------------------------------------------------------------------------------------------
    def describe(self) -> Dict[str, Any]:
        return {"contract": C.CONTRACT_VERSION, "kind": KIND,
                "capabilities": {"snapshot": True, "incremental": bool(self.cursors), "attachments": False,
                                 "schema": True, "estimate": True, "revoke": True},
                "limitations": list(LIMITATIONS), "limits": dict(LIMITS)}

    def _open(self) -> sqlite3.Connection:
        if self.revoked:
            raise Refused("this source was revoked")
        chk = M.check(self.mandate_id, "read")
        if not chk["allowed"]:
            raise Refused(f"the mandate does not allow reading now: {chk['why']}", 403)
        if self._con is None:
            self._con = open_readonly(self.path)
        return self._con

    def authorise(self) -> Dict[str, Any]:
        return M.check(self.mandate_id, "read")

    def capabilities(self) -> Dict[str, Any]:
        return self.describe()["capabilities"]

    def _tables(self) -> List[Dict[str, Any]]:
        return catalogue(self._open())

    def discover(self) -> List[Dict[str, Any]]:
        out = []
        for t in self._tables():
            obj = f"{self.source}!{t['name']}"
            if not t["readable"]:
                out.append(C.Inspection(obj, False, t["why"]))
            else:
                out.append(C.Inspection(obj, None, "discovered; not read yet"))
        return out

    def schema(self) -> List[Dict[str, Any]]:
        return [{"table": t["name"], "columns": [{"name": c, "type": ty} for c, ty in t["columns"]]}
                for t in self._tables() if t["readable"]]

    def _table(self, name: str) -> Dict[str, Any]:
        t = next((x for x in self._tables() if x["name"] == name), None)
        if t is None or not t["readable"]:
            raise Refused("no such readable table", 404)
        return t

    def estimate(self) -> Dict[str, Any]:
        con = self._open()
        return {t["name"]: _run(con, f"SELECT count(*) FROM \"main\".{quote(t['name'])}")[0][0]
                for t in self._tables() if t["readable"]}

    def snapshot(self) -> Dict[str, Any]:
        h = hashlib.sha256()
        with open(self.path, "rb") as f:
            for b in iter(lambda: f.read(64 * 1024), b""):
                h.update(b)
        return {"snapshot": h.hexdigest(), "at": _now()}

    def read_batch(self, table: str, offset: int = 0, limit: int = BATCH_MOST) -> List[Dict[str, Any]]:
        t = self._table(table)
        rows = list(rows_of(self._open(), t, f"{self.source}!{table}", f"sql:{self.source}"))
        return rows[max(0, int(offset)):max(0, int(offset)) + max(0, min(int(limit), BATCH_MOST))]

    def read_attachment(self, *a: Any, **k: Any) -> Any:
        raise Refused("a SQLite source declares no attachments")

    def _state(self, table: str) -> Tuple[str, Dict[str, Any]]:
        key = f"{self.source}|{table}"
        return key, _cursors_read(self.mandate_id).get(key) or {}

    def read_changes(self, table: str) -> List[Dict[str, Any]]:
        """The rows past the checkpoint by the declared cursor column, in its order. A cursor whose newest value is
        below the checkpoint, or a table whose rows fell, PAUSES the source (Paused): never a silent reset."""
        col = self.cursors.get(table)
        if not col:
            raise Refused("no cursor column is declared for this table")
        t = self._table(table)
        if col not in [c for c, _ in t["columns"]]:
            raise Refused("the declared cursor column is not an ordinary column of the table")
        key, st = self._state(table)
        if st.get("paused"):
            raise Paused("this source is paused for a person: " + str(st["paused"].get("why"))[:200], 409)
        con = self._open()
        newest, count = _run(con, f"SELECT max({quote(col)}), count(*) FROM \"main\".{quote(table)}")[0]
        last = st.get("checkpoint")
        why = None
        if last is not None and newest is not None and _lt(newest, last["value"]):
            why = "the cursor went backwards (the newest value is below the checkpoint)"
        elif last is not None and newest is None:
            why = "the cursor column holds no value now, after a checkpoint"
        elif isinstance(st.get("count"), int) and count < st["count"]:
            why = f"the table's rows fell from {st['count']} to {count}"
        if why:
            with _cursors_lock(self.mandate_id):
                d = _cursors_read(self.mandate_id)
                e = d.setdefault(key, {})
                e["paused"] = {"why": why, "at": _now(), "for": "a person"}
                _cursors_write(self.mandate_id, d)
            raise Paused(f"the source is paused: {why}; a person resumes it, and nothing is reset", 409)
        if last is None:
            got = list(rows_of(con, t, f"{self.source}!{table}", f"sql:{self.source}", order=quote(col)))
        else:
            got = list(rows_of(con, t, f"{self.source}!{table}", f"sql:{self.source}", where=f"{quote(col)} > ?",
                               params=(last["value"],), order=quote(col)))
        self._pending = (table, newest, count)
        return got

    def checkpoint(self, table: Optional[str] = None) -> Dict[str, Any]:
        """The checkpoint moved to what the last read_changes read (never backwards)."""
        pend = getattr(self, "_pending", None)
        if not pend or (table is not None and pend[0] != table):
            raise Refused("nothing read to checkpoint")
        tbl, newest, count = pend
        key, _ = self._state(tbl)
        with _cursors_lock(self.mandate_id):
            d = _cursors_read(self.mandate_id)
            e = d.setdefault(key, {})
            last = e.get("checkpoint")
            if e.get("paused"):
                raise Paused("this source is paused for a person", 409)
            if last is not None and newest is not None and _lt(newest, last["value"]):
                raise Paused("a checkpoint never moves backwards", 409)
            if newest is not None:
                e["checkpoint"] = {"value": newest, "at": _now()}
            e["count"] = count
            _cursors_write(self.mandate_id, d)
        self._pending = None
        return {"table": tbl, "checkpoint_at": _now()}

    def health(self) -> Dict[str, Any]:
        return {"ok": self.path.is_file() and not self.revoked, "said": "read only; nothing reaches the network"}

    def revoke(self) -> Dict[str, Any]:
        self.close()
        self.revoked = True
        return {"revoked": True}

    def close(self) -> Dict[str, Any]:
        if self._con is not None:
            self._con.close()
            self._con = None
        return {"closed": True}


def _lt(a: Any, b: Any) -> bool:
    try:
        return a < b
    except TypeError:
        return str(a) < str(b)


def resume(mandate_id: str, source: str, table: str, *, by: Any, reason: str) -> Dict[str, Any]:
    """A paused source resumed by a PERSON, the mandate's representative: the checkpoint is kept (never reset)."""
    from agentic_core.migration.spec import person_refusal
    rec = M.current(mandate_id) if M.valid_id(mandate_id) else None
    if rec is None or not M.is_representative(by, rec):
        raise Refused("no such mandate", 404)
    why = person_refusal(by)
    if why:
        raise Refused(why, 403)
    key = f"{source}|{table}"
    with _cursors_lock(mandate_id):
        d = _cursors_read(mandate_id)
        e = d.get(key)
        if not isinstance(e, dict) or not e.get("paused"):
            raise Refused("this source is not paused", 409)
        e.setdefault("resumed", []).append({"at": _now(), "why": str(reason or "")[:200], "paused": e.pop("paused")})
        e["count"] = None
        _cursors_write(mandate_id, d)
    return {"resumed": True, "checkpoint": "kept"}


def erase_hook(mandate_id: str, source_refs: Optional[List[str]], who: Dict[str, Any], reason: str) -> int:
    """The journal's data-subject row "migrations/sql_cursors" (erase_person.SUBJECT_HOOKS): a checkpoint is a value
    of the customer's records (an id or a time), so the whole mandate's erasure replaces each with the erased
    marker; one subject's erasure finds no subject here (a checkpoint is a table's, not a person's)."""
    if source_refs is not None or not M.valid_id(mandate_id) or not _cursors_path(mandate_id).exists():
        return 0
    n = 0
    with _cursors_lock(mandate_id):
        d = _cursors_read(mandate_id)
        for e in d.values():
            cp = e.get("checkpoint") if isinstance(e, dict) else None
            if isinstance(cp, dict) and cp.get("value") != "(erased)":
                cp["value"] = "(erased)"
                n += 1
            if isinstance(e, dict) and e.get("count") is not None:
                e["count"] = None
        if n:
            _cursors_write(mandate_id, d)
    return n
