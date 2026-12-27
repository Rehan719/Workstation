"""THE PULLED SOURCES (G96: P16.17's server part, P16.18; FU-2372, FU-2373): A REST API, AN SFTP FOLDER AND A
POSTGRESQL OR MYSQL/MARIADB SERVER, EACH READ WHERE IT LIVES, READ ONLY, AS UNTRUSTED, BEHIND THE PULL SWITCH (OFF).

Each keeps the source contract (contract/1). NOTHING HERE OPENS A CONNECTION: every pull asks the one gate,
agentic_core/adapters/pull.py, which reads the switch (off: every pull refused before anything is opened, P16.27),
admits the host only from the mandate's own list (a loopback literal only, in a test), follows a redirect only to that
list, resolves a credential by its name at the call and reaches a driver (SFTP, PostgreSQL, MySQL/MariaDB) only in its
own environment. This module never reads the process environment and never names a switch.

  RestSource     a paged JSON API: {"url", "items", "next", "cursor", "credential_ref", "source", "object"}. Pages are
                 followed by the answer's own next address, each admitted by the gate again (an address off the list
                 is refused, as a redirect off it is), at most PAGES_MOST pages.
  SftpSource     the files of one folder (CSV or JSON lines): {"host", "port", "folder", "credential_ref", "source"}.
                 A name with a separator, "..", a leading dot or a control character is never opened.
  ServerSqlSource  {"dialect", "host", "port", "database", "schema", "cursors", "credential_ref", "source"}: the
                 session is opened READ ONLY (READ_ONLY_SESSION, fixed statements, first), and every other statement is
                 one SELECT built here from the server's own catalogue and checked by sources/sql.py's statement()
                 BEFORE it reaches the driver (server_statement; P16.17 clause 1). No free SQL.

A credential is a NAME only (credential_ref, MIGRATION_SECRET_<NAME>): a config that carries anything that looks like a
secret value (a key naming a password, token, secret, key or authorisation, or a value of the URL's user part) is
refused, and nothing here ever holds the value (P16.18 clause 3).

POLLING AND SCHEMA DRIFT (P16.17 clause 2; P16.18). The checkpoint of each (mandate, source, object) is kept in the
mandate's polling store (sources/sql.py's sql_cursors.json, under its store_lock, keyed "<kind>:<source>|<object>"),
with the object's schema (its field names and coarse kinds: never a value). A cursor whose newest value is below the
checkpoint, a count that falls, or a schema that differs from the one recorded PAUSES the source for a person: an
exception, never a silent reset or a silent new schema. Only a person (the mandate's representative) resumes it
(resume); a drift resumed adopts the new schema; the checkpoint is kept. A pause says what kind of change it saw and
how many fields, never a value or a field's content.

Records are {source_ref, object, values, bytes, disposition}; a value is a whole number, a truth value, null or text
(a float as its repr, a nested value as bounded JSON text, a cell longer than CELL_MAX refused). Nothing here calls a
model, sets a switch, writes to the source or deletes anything."""
from __future__ import annotations

import csv
import datetime
import hashlib
import io
import json
import re
import threading
from typing import Any, Dict, Iterator, List, Optional, Tuple

from agentic_core.adapters import pull as G
from agentic_core.migration import contract as C
from agentic_core.migration import mandate as M
from agentic_core.migration.sources import files as F
from agentic_core.migration.sources import sql as SQ

PAGES_MOST = 200
ITEMS_MOST = 100_000
FILES_MOST = 1_000
FILE_BYTES_MOST = 50 * 1024 * 1024
CELL_MAX = SQ.CELL_MAX
ROWS_MAX = SQ.ROWS_MAX
BATCH_MOST = SQ.BATCH_MOST
_NAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_. -]{0,119}\Z")
_SECRETISH = re.compile(r"pass|token|secret|key|auth|bearer|cookie|session", re.I)
READ_ONLY_SESSION = {
    "postgresql": ("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY", "START TRANSACTION READ ONLY"),
    "mysql": ("SET SESSION sql_mode = 'ANSI_QUOTES'", "SET SESSION TRANSACTION READ ONLY",
              "START TRANSACTION READ ONLY"),
}
LIMITATIONS_COMMON = [
    "a pull reaches the source's own system only through the platform's one pull gate, which is off on this machine "
    "until the Owner's word (P16.27): while it is off nothing is opened",
    "only a host on the mandate's own list is opened (a loopback literal only, in a test); a redirect or a next page "
    "off the list is refused",
    "a credential is named only; its value is never kept, logged or put in a record",
    "a schema that changes, a cursor that goes backwards or a count that falls pauses the source for a person",
]


class Refused(C.Refused):
    pass


class Paused(Refused):
    """A cursor went backwards, a count fell or the schema drifted: paused for a person; nothing is reset."""


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _gate(fn, *a: Any, **k: Any) -> Any:
    """A gate call, its refusal carried as this module's (the same fixed sentence)."""
    try:
        return fn(*a, **k)
    except G.Refused as e:
        raise Refused(str(e), e.status) from None


# ── the config: names only ──────────────────────────────────────────────────────────────────────────────────────

def _config(kind: str, config: Any, allowed: Tuple[str, ...]) -> Dict[str, Any]:
    if not isinstance(config, dict):
        raise Refused(f"a {kind} source is configured by named fields")
    extra = set(config) - set(allowed)
    if extra:
        raise Refused(f"a {kind} source takes {', '.join(allowed)} only (a credential by its name only)")
    for k, v in config.items():
        if k != "credential_ref" and _SECRETISH.search(k):
            raise Refused("a credential is named by credential_ref only; its value is never configured")
    _gate(G.credential_name, config.get("credential_ref"))
    return dict(config)


def _cell(v: Any) -> Any:
    if v is None or isinstance(v, (bool, int)):
        return v
    if isinstance(v, float):
        return repr(v)
    if isinstance(v, (bytes, bytearray, memoryview)):
        return f"(a blob of {len(bytes(v))} bytes, not read)"
    s = v if isinstance(v, str) else json.dumps(v, sort_keys=True, default=str)
    if len(s) > CELL_MAX:
        raise Refused(f"a cell longer than {CELL_MAX:,} characters (limit: cell)")
    return s


def _kind(v: Any) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, (int, float)):
        return "number"
    if isinstance(v, str):
        return "text"
    return "nested"


def _record(ref: str, obj: str, vals: Dict[str, Any]) -> Dict[str, Any]:
    return {"source_ref": ref, "object": obj, "values": vals,
            "bytes": len(json.dumps(vals, sort_keys=True, default=str)), "disposition": "read"}


# ── the polling store: checkpoint, count and schema; a regression or a drift pauses ─────────────────────────────

def _key(kind: str, source: str, obj: str) -> str:
    return f"{kind}:{source}|{obj}"


def _state(mandate_id: str, key: str) -> Dict[str, Any]:
    return SQ._cursors_read(mandate_id).get(key) or {}


def _pause(mandate_id: str, key: str, why: str, schema: Optional[List[List[str]]] = None) -> None:
    with SQ._cursors_lock(mandate_id):
        d = SQ._cursors_read(mandate_id)
        e = d.setdefault(key, {})
        e["paused"] = {"why": why, "at": _now(), "for": "a person", **({"schema": schema} if schema else {})}
        SQ._cursors_write(mandate_id, d)
    raise Paused(f"the source is paused: {why}; a person resumes it, and nothing is reset", 409)


def _drift(old: List[List[str]], new: List[List[str]]) -> Optional[str]:
    """What changed between two schemas, in counts only (never a field's name or a value), or None."""
    if old == new:
        return None
    o = {f: k for f, k in old}
    n = {f: k for f, k in new}
    added = len(set(n) - set(o))
    gone = len(set(o) - set(n))
    kinds = sum(1 for f in set(o) & set(n) if o[f] != n[f])
    return (f"the schema drifted ({added} field(s) added, {gone} removed, {kinds} changed kind) and waits for a "
            "person")


def _guard(mandate_id: str, key: str, *, schema: Optional[List[List[str]]], newest: Any = None,
           count: Optional[int] = None) -> Dict[str, Any]:
    """The state checked before a read is used: paused stays paused; a drift, a backwards cursor or a fallen count
    pauses now. Returns the state."""
    st = _state(mandate_id, key)
    if st.get("paused"):
        raise Paused("this source is paused for a person: " + str(st["paused"].get("why"))[:200], 409)
    if schema is not None and st.get("schema") is not None:
        why = _drift(st["schema"], schema)
        if why:
            _pause(mandate_id, key, why, schema)
    last = st.get("checkpoint")
    if last is not None and newest is not None and SQ._lt(newest, last["value"]):
        _pause(mandate_id, key, "the cursor went backwards (the newest value is below the checkpoint)")
    if last is not None and newest is None and count is not None and count > 0:
        _pause(mandate_id, key, "the cursor field holds no value now, after a checkpoint")
    if isinstance(st.get("count"), int) and count is not None and count < st["count"]:
        _pause(mandate_id, key, f"the object's records fell from {st['count']} to {count}")
    return st


def _commit(mandate_id: str, key: str, *, schema: Optional[List[List[str]]], newest: Any,
            count: Optional[int]) -> Dict[str, Any]:
    with SQ._cursors_lock(mandate_id):
        d = SQ._cursors_read(mandate_id)
        e = d.setdefault(key, {})
        if e.get("paused"):
            raise Paused("this source is paused for a person", 409)
        last = e.get("checkpoint")
        if last is not None and newest is not None and SQ._lt(newest, last["value"]):
            raise Paused("a checkpoint never moves backwards", 409)
        if newest is not None:
            e["checkpoint"] = {"value": newest, "at": _now()}
        if count is not None:
            e["count"] = count
        if schema is not None:
            e["schema"] = schema
        SQ._cursors_write(mandate_id, d)
    return {"checkpoint_at": _now()}


def resume(mandate_id: str, kind: str, source: str, obj: str, *, by: Any, reason: str) -> Dict[str, Any]:
    """A paused pulled source resumed by a PERSON, the mandate's representative: the checkpoint is kept; a drift
    resumed adopts the schema it paused on (the person has seen it)."""
    return _resume_key(mandate_id, _key(kind, source, obj), by=by, reason=reason)


#  G99 (FU-3044; W3446) - EVERY PAUSED SOURCE OF A MANDATE, for the Command Centre: the pulled ones (kept under
#  "<kind>:<source>|<object>") and the SQLite ones ("<source>|<table>") share the one polling store.
KINDS = ("rest", "sftp", "sql_server")


def _paused_id(key: str) -> str:
    """A paused source's id at the page: a digest of its key, so no imported name is ever sent back as an address."""
    return "ps-" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]


def paused(mandate_id: str) -> List[Dict[str, Any]]:
    """Each source waiting for a person: {paused_id, kind, source, object, why, since}. `source` and `object` are
    imported names; `why` is this package's own sentence, in counts only."""
    out = []
    for key, e in sorted(SQ._cursors_read(mandate_id).items()):
        p = e.get("paused") if isinstance(e, dict) else None
        if not isinstance(p, dict):
            continue
        kind, sep, rest = key.partition(":")
        if not (sep and kind in KINDS):
            kind, rest = SQ.KIND, key
        source, _, obj = rest.partition("|")
        out.append({"paused_id": _paused_id(key), "kind": kind, "source": source, "object": obj,
                    "why": str(p.get("why") or ""), "since": p.get("at")})
    return out


def resume_paused(mandate_id: str, paused_id: str, *, by: Any, reason: str) -> Dict[str, Any]:
    """resume() by the id paused() gave: the same person, the same rules, whichever kind the source is."""
    key = next((k for k in SQ._cursors_read(mandate_id) if _paused_id(k) == paused_id), None) \
        if M.valid_id(mandate_id) and isinstance(paused_id, str) else None
    if key is None:
        raise Refused("no paused source by that id", 404)
    return _resume_key(mandate_id, key, by=by, reason=reason)


def _resume_key(mandate_id: str, key: str, *, by: Any, reason: str) -> Dict[str, Any]:
    from agentic_core.migration.spec import person_refusal
    rec = M.current(mandate_id) if M.valid_id(mandate_id) else None
    if rec is None or not M.is_representative(by, rec):
        raise Refused("no such mandate", 404)
    why = person_refusal(by)
    if why:
        raise Refused(why, 403)
    with SQ._cursors_lock(mandate_id):
        d = SQ._cursors_read(mandate_id)
        e = d.get(key)
        if not isinstance(e, dict) or not e.get("paused"):
            raise Refused("this source is not paused", 409)
        p = e.pop("paused")
        if p.get("schema"):
            e["schema"] = p.pop("schema")
        e.setdefault("resumed", []).append({"at": _now(), "why": str(reason or "")[:200], "paused": p})
        e["count"] = None
        SQ._cursors_write(mandate_id, d)
    return {"resumed": True, "checkpoint": "kept"}


# ── a person's act: one source read once, landed, then its checkpoint (G195, FU-3530) ────────────────────────────

_PULLING: set = set()                            # the sources being read now in this process
_PULLING_LOCK = threading.Lock()
HELD = ("the records were kept in quarantine for a person to look at, so the checkpoint was not moved: the next pull reads "
        "them again")


def pull_now(mandate_id: str, source_id: Any, kind: Any, config: Any, obj: Any = None, *, by: Any) -> Dict[str, Any]:
    """One source of the mandate read through the pull gate by its representative, a person. What is new is landed as one
    file in the mandate's raw zone, each record with its own reference; ONLY THEN is the checkpoint moved. Refused, with
    nothing landed and nothing moved, for whatever the gate or the source refuses."""
    from agentic_core.migration import staging as ST
    from agentic_core.migration.spec import person_refusal
    why = person_refusal(by)
    if why:
        raise Refused(why, 403)
    rec = M.current(mandate_id) if M.valid_id(mandate_id) else None
    if rec is None or not M.is_representative(by, rec):
        raise Refused("no such mandate", 404)
    if not G.switch_on():                                       # said before anything of the request is read
        raise Refused(G.OFF, 403)
    made = {c.KIND: c for c in (RestSource, SftpSource, ServerSqlSource)}.get(kind if isinstance(kind, str) else "")
    if made is None:
        raise Refused(f"a pulled source is one of {', '.join(KINDS)}")
    named = next((s for s in (rec["versions"][-1].get("doc") or {}).get("sources") or [] if isinstance(s, dict)
                  and s.get("source_id") == source_id and s.get("hosts")), None)
    if named is None:
        raise Refused("the mandate names no such source with a system to read", 422)
    src = made(mandate_id, config)
    host = _gate(G._split, src.config.get("url"))[1] if kind == "rest" else src.config.get("host")
    if str(host or "").lower() not in {h.lower() for h in named["hosts"] if isinstance(h, str)}:
        raise Refused(G.OFF_LIST, 403)
    if (kind == "sql_server") != (isinstance(obj, str) and bool(obj)) or kind != "sql_server" and obj is not None:
        raise Refused("object names the one table of a database source to read, and is given for no other kind: an SFTP folder "
                      "or a REST address is read whole")
    one = (mandate_id, kind, src.source, obj)
    with _PULLING_LOCK:
        if one in _PULLING:
            raise Refused("this source is being read now: wait for that pull to end", 409)
        _PULLING.add(one)
    try:
        got = src.read_changes(obj)
        name = f"{re.sub(r'[^A-Za-z0-9_-]+', '-', src.source).strip('-') or kind}-{_now().replace(':', '')}.jsonl"
        out: Dict[str, Any] = {"kind": kind, "source": src.source, "records": len(got), "file": None, "item": None,
                               "checkpoint": "moved", "said": "nothing new since the last pull"}
        if got:
            field = "source_ref"
            while any(field in r["values"] for r in got):           # never written over a field of the customer's own
                field = "pulled_" + field
            item = ST.land_lines(mandate_id, name, ({field: r["source_ref"], **r["values"]} for r in got), by=by)
            out.update(file=name, item=item, reference_field=field, said="landed in the mandate's raw zone")
            if item.get("zone") != "raw":
                return {**out, "checkpoint": "kept", "said": HELD}
        src.checkpoint()
        return out
    except ST.Refused as e:
        raise Refused(str(e), e.status) from None
    finally:
        with _PULLING_LOCK:
            _PULLING.discard(one)
        src.close()


class _Base:
    KIND = ""
    CONFIG: Tuple[str, ...] = ()
    LIMITATIONS: List[str] = []

    def __init__(self, mandate_id: str, config: Any):
        cfg = _config(self.KIND, config, self.CONFIG)
        if not M.valid_id(mandate_id) or M.current(mandate_id) is None:
            raise Refused("no such mandate", 404)
        self.mandate_id = mandate_id
        self.config = cfg
        self.credential_ref = cfg.get("credential_ref")
        self.source = str(cfg.get("source") or self.KIND)[:80]
        if not _NAME.match(self.source):
            raise Refused("a source's name is letters, digits, spaces, dots, dashes and underscores")
        self.revoked = False
        self._pending: Optional[Tuple[str, Any, Optional[int], Optional[List[List[str]]]]] = None

    def describe(self) -> Dict[str, Any]:
        return {"contract": C.CONTRACT_VERSION, "kind": self.KIND, "capabilities": self.capabilities(),
                "limitations": LIMITATIONS_COMMON + list(self.LIMITATIONS),
                "limits": {"pages": PAGES_MOST, "items": ITEMS_MOST, "files": FILES_MOST,
                           "file_bytes": FILE_BYTES_MOST, "cell": CELL_MAX, "rows": ROWS_MAX}}

    def capabilities(self) -> Dict[str, Any]:
        return {"snapshot": True, "incremental": True, "attachments": False, "schema": True, "estimate": True,
                "revoke": True}

    def authorise(self) -> Dict[str, Any]:
        return M.check(self.mandate_id, "read")

    def _live(self) -> None:
        if self.revoked:
            raise Refused("this source was revoked")

    def read_attachment(self, *a: Any, **k: Any) -> Any:
        raise Refused(f"a {self.KIND} source declares no attachments")

    def snapshot(self) -> Dict[str, Any]:
        return {"snapshot": None, "at": _now(), "said": "a pulled source has no file to hash: its reads are counted"}

    def checkpoint(self, obj: Optional[str] = None) -> Dict[str, Any]:
        """The checkpoint moved to what the last read_changes read (never backwards), with its schema."""
        pend = self._pending
        if not pend or (obj is not None and pend[0] != obj):
            raise Refused("nothing read to checkpoint")
        o, newest, count, schema = pend
        out = _commit(self.mandate_id, _key(self.KIND, self.source, o), schema=schema, newest=newest, count=count)
        self._pending = None
        return {"object": o, **out}

    def health(self) -> Dict[str, Any]:
        return {"ok": not self.revoked, "said": "opened only through the pull gate; read only"}

    def revoke(self) -> Dict[str, Any]:
        self.close()
        self.revoked = True
        return {"revoked": True}

    def close(self) -> Dict[str, Any]:
        return {"closed": True}

    def _changes(self, obj: str, recs: List[Dict[str, Any]], cursor: Optional[str],
                 schema: List[List[str]]) -> List[Dict[str, Any]]:
        """The records past the checkpoint by the cursor field, the guard run first (paused, drift, regression)."""
        key = _key(self.KIND, self.source, obj)
        vals = [r["values"].get(cursor) for r in recs] if cursor else []
        present = [v for v in vals if v is not None]
        newest = max(present, key=_order) if present else None
        st = _guard(self.mandate_id, key, schema=schema, newest=newest, count=len(recs))
        last = st.get("checkpoint")
        got = recs if (last is None or not cursor) else \
            [r for r in recs if r["values"].get(cursor) is not None and SQ._lt(last["value"], r["values"][cursor])]
        if cursor:
            got = sorted(got, key=lambda r: _order(r["values"].get(cursor)))
        self._pending = (obj, newest, len(recs), schema)
        return got


def _order(v: Any) -> Any:
    return (0, v) if isinstance(v, (int, float)) and not isinstance(v, bool) else (1, str(v))


# ── REST ────────────────────────────────────────────────────────────────────────────────────────────────────────

class RestSource(_Base):
    """A paged JSON API read through the pull gate. The answer is an object whose `items` field is the page's list of
    records (objects) and whose `next` field is the next page's address or null; or a bare list (one page)."""
    KIND = "rest"
    CONFIG = ("url", "items", "next", "cursor", "credential_ref", "source", "object")
    LIMITATIONS = ["reads one paged JSON list; attachments and binary answers are not read",
                   f"at most {PAGES_MOST} pages and {ITEMS_MOST:,} records a read"]

    def __init__(self, mandate_id: str, config: Any):
        super().__init__(mandate_id, config)
        _gate(G._split, self.config.get("url"))
        for k in ("items", "next", "cursor", "object"):
            v = self.config.get(k)
            if v is not None and not (isinstance(v, str) and _NAME.match(v)):
                raise Refused(f"{k} names one field")
        self.object = str(self.config.get("object") or "records")

    def _pages(self) -> Iterator[List[Dict[str, Any]]]:
        self._live()
        url: Any = self.config["url"]
        began = _gate(G._split, url)[:3]
        seen = set()
        for _ in range(PAGES_MOST):
            if url in seen:
                raise Refused("the source's next page repeats a page already read")
            seen.add(url)
            #  the credential goes only to the scheme, host and port the pull began at: a next page elsewhere (or one
            #  reached through a redirect elsewhere) is a new GET, but the pull did not begin there
            at = _gate(G._split, url)[:3]
            ref = self.credential_ref if (at[0], at[1].lower(), at[2]) == (began[0], began[1].lower(), began[2]) \
                else None
            body, here = _gate(G.get_json, self.mandate_id, url, credential_ref=ref)
            items_key = self.config.get("items") or "items"
            if isinstance(body, list):
                items, nxt = body, None
            elif isinstance(body, dict) and isinstance(body.get(items_key), list):
                items, nxt = body[items_key], body.get(self.config.get("next") or "next")
            else:
                raise Refused("the source's answer is not a page of records")
            if not all(isinstance(i, dict) for i in items):
                raise Refused("a record of the page is not an object of named fields")
            yield items
            if not nxt:
                return
            if not isinstance(nxt, str):
                raise Refused("the source's next page is not an address")
            url = G.next_url(here, nxt)
        raise Refused(f"more than {PAGES_MOST} pages (limit: pages)")

    def _read(self) -> Tuple[List[Dict[str, Any]], List[List[str]]]:
        recs: List[Dict[str, Any]] = []
        fields: Dict[str, str] = {}
        n = 0
        for items in self._pages():
            for it in items:
                n += 1
                if n > ITEMS_MOST:
                    raise Refused(f"more than {ITEMS_MOST:,} records (limit: items)")
                for k, v in it.items():
                    k = str(k)[:120]
                    kk = _kind(v)
                    if kk != "null":
                        fields[k] = kk if fields.get(k) in (None, "null", kk) else "mixed"
                    else:
                        fields.setdefault(k, "null")
                vals = {str(k)[:120]: _cell(v) for k, v in it.items()}
                recs.append(_record(f"rest:{self.source}:{self.object}:{n}", f"{self.source}!{self.object}", vals))
        return recs, sorted([k, v] for k, v in fields.items())

    def discover(self) -> List[Dict[str, Any]]:
        return [C.Inspection(f"{self.source}!{self.object}", None, "discovered; not read yet")]

    def schema(self) -> List[Dict[str, Any]]:
        _, sch = self._read()
        return [{"object": self.object, "fields": [{"name": f, "kind": k} for f, k in sch]}]

    def estimate(self) -> Dict[str, Any]:
        return {self.object: len(self._read()[0])}

    def read_batch(self, obj: Optional[str] = None, offset: int = 0, limit: int = BATCH_MOST) -> List[Dict[str, Any]]:
        recs, sch = self._read()
        _guard(self.mandate_id, _key(self.KIND, self.source, self.object), schema=sch)
        o = max(0, int(offset))
        return recs[o:o + max(0, min(int(limit), BATCH_MOST))]

    def read_changes(self, obj: Optional[str] = None) -> List[Dict[str, Any]]:
        recs, sch = self._read()
        return self._changes(self.object, recs, self.config.get("cursor"), sch)


# ── SFTP ────────────────────────────────────────────────────────────────────────────────────────────────────────

_FILE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_. -]{0,199}\.(csv|jsonl)\Z")
_FOLDER = re.compile(r"^/?(?:[A-Za-z0-9_][A-Za-z0-9_. -]{0,99})(?:/[A-Za-z0-9_][A-Za-z0-9_. -]{0,99}){0,9}\Z")


class SftpSource(_Base):
    """The CSV and JSON-lines files of one folder of an SFTP server, read through the pull gate's SFTP driver (none is
    registered in this tree: refused after admission). The object is the folder; its records are the files' rows."""
    KIND = "sftp"
    CONFIG = ("host", "port", "folder", "credential_ref", "source")
    LIMITATIONS = ["reads only .csv and .jsonl files directly in one folder; nothing else is opened",
                   f"at most {FILES_MOST} files of at most {FILE_BYTES_MOST:,} bytes each",
                   "a file name with a separator, '..', a leading dot or a control character is never opened",
                   "the SFTP driver runs only in its own environment; none is registered on this machine yet"]

    def __init__(self, mandate_id: str, config: Any):
        super().__init__(mandate_id, config)
        folder = self.config.get("folder")
        if not isinstance(folder, str) or not _FOLDER.match(folder) or ".." in folder.split("/"):
            raise Refused("a folder is a plain path with no step up")
        self.folder = folder.rstrip("/") or "/"
        self._s: Any = None

    def _session(self) -> Any:
        self._live()
        if self._s is None:
            self._s = _gate(G.sftp_session, self.mandate_id, self.config.get("host"), self.config.get("port", 22),
                            self.credential_ref)
        return self._s

    def _files(self) -> List[Tuple[str, int, Any]]:
        s = self._session()
        names = list(s.listdir(self.folder))
        if len(names) > FILES_MOST:
            raise Refused(f"more than {FILES_MOST} files (limit: files)")
        out = []
        for n in names:
            if not isinstance(n, str) or not _FILE.match(n) or ".." in n:
                continue
            size, mtime = s.stat(f"{self.folder}/{n}")
            out.append((n, int(size), mtime))
        return sorted(out, key=lambda x: x[0])

    def _rows(self, name: str, size: int) -> Tuple[List[Dict[str, Any]], List[List[str]]]:
        if size > FILE_BYTES_MOST:
            raise Refused(f"a file larger than {FILE_BYTES_MOST:,} bytes (limit: file_bytes)")
        data = self._session().read(f"{self.folder}/{name}", FILE_BYTES_MOST + 1)
        if len(data) > FILE_BYTES_MOST:
            raise Refused(f"a file larger than {FILE_BYTES_MOST:,} bytes (limit: file_bytes)")
        try:
            text = bytes(data).decode("utf-8-sig")
        except UnicodeDecodeError:
            raise Refused("a file is not UTF-8 text") from None
        obj = f"{self.source}!{self.folder}/{name}"[:200]
        rows: List[Dict[str, Any]] = []
        if name.endswith(".csv"):
            rd = csv.reader(io.StringIO(text, newline=""))
            #  G44b's review 1: a column named twice keeps both columns (files._headers), and a cell past the header is kept
            #  and said, as an uploaded file's are; before, the last column of a name took the others' place, silently
            head = F._headers([str(h)[:120] for h in next(rd, None) or []])
            for i, r in enumerate(rd, 1):
                if len(rows) >= ROWS_MAX:
                    raise Refused(f"more than {ROWS_MAX:,} rows (limit: rows)")
                rec = _record(f"sftp:{self.source}:{name[:80]}:{i}", obj,
                              {head[k] if k < len(head) else f"extra_{k + 1}": _cell(v) for k, v in enumerate(r)})
                if len(r) != len(head):
                    rec["disposition"] = f"ragged: {len(r)} cells for {len(head)} columns"
                rows.append(rec)
            return rows, sorted([h, "text"] for h in head)
        fields: Dict[str, str] = {}
        for i, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                continue
            try:
                it = json.loads(line, object_pairs_hook=F._pairs)
            except F.LimitPassed as e:
                raise Refused(f"{e.why} (limit: {e.limit})") from None
            except ValueError:
                raise Refused("a line of a JSON-lines file is not JSON") from None
            if not isinstance(it, dict):
                raise Refused("a line of a JSON-lines file is not an object")
            for k, v in it.items():
                fields.setdefault(str(k)[:120], _kind(v))
            rows.append(_record(f"sftp:{self.source}:{name[:80]}:{i}", obj, {str(k)[:120]: _cell(v)
                                                                              for k, v in it.items()}))
        return rows, sorted([k, v] for k, v in fields.items())

    def discover(self) -> List[Dict[str, Any]]:
        return [C.Inspection(f"{self.source}!{self.folder}/{n}", None, "discovered; not read yet")
                for n, _, _ in self._files()]

    def schema(self) -> List[Dict[str, Any]]:
        return [{"object": n, "fields": [{"name": f, "kind": k} for f, k in self._rows(n, s)[1]]}
                for n, s, _ in self._files()]

    def estimate(self) -> Dict[str, Any]:
        return {n: s for n, s, _ in self._files()}

    def read_batch(self, name: str, offset: int = 0, limit: int = BATCH_MOST) -> List[Dict[str, Any]]:
        f = next((x for x in self._files() if x[0] == name), None)
        if f is None:
            raise Refused("no such file in the folder", 404)
        rows, sch = self._rows(f[0], f[1])
        _guard(self.mandate_id, _key(self.KIND, self.source, name), schema=sch)
        o = max(0, int(offset))
        return rows[o:o + max(0, min(int(limit), BATCH_MOST))]

    def read_changes(self, obj: Optional[str] = None) -> List[Dict[str, Any]]:
        """The rows of the files changed since the checkpoint (the folder's newest modification time is the cursor;
        a file count that falls, or a newest time below the checkpoint, pauses). Every file read is one schema."""
        files = self._files()
        key = _key(self.KIND, self.source, self.folder)
        newest = max((m for _, _, m in files), default=None)
        st = _guard(self.mandate_id, key, schema=None, newest=newest, count=len(files))
        last = st.get("checkpoint")
        out: List[Dict[str, Any]] = []
        for n, s, m in files:
            if last is not None and not SQ._lt(last["value"], m):
                continue
            rows, sch = self._rows(n, s)
            _guard(self.mandate_id, _key(self.KIND, self.source, f"{self.folder}/{n}"), schema=sch)
            _commit(self.mandate_id, _key(self.KIND, self.source, f"{self.folder}/{n}"), schema=sch, newest=None,
                    count=None)
            out.extend(rows)
        self._pending = (self.folder, newest, len(files), None)
        return out

    def close(self) -> Dict[str, Any]:
        if self._s is not None:
            try:
                self._s.close()
            finally:
                self._s = None
        return {"closed": True}


# ── PostgreSQL and MySQL/MariaDB ────────────────────────────────────────────────────────────────────────────────

#  G96 review 1: sources/sql.py's statement() is SQLite's door, with SQLite's own authorizer as its floor. A server has
#  no such floor, and a SELECT there can still write (SELECT ... INTO a new table, INTO OUTFILE or DUMPFILE, nextval,
#  setval, set_config, lo_export, a lock) or hide a statement in a comment, a string or a dollar quote. So a server's
#  SELECT is held to the shape this module builds: quoted identifiers aside, only these characters, none of these words,
#  and no function but these.
_SERVER_CHARS = re.compile(r"^[A-Za-z0-9_ ,.*()=<>?]*\Z")
_SERVER_WORDS = re.compile(r"\b(INTO|OUTFILE|DUMPFILE|FOR|LOCK|SHARE|NOWAIT|TRUNCATE|GRANT|REVOKE|COPY|CALL|EXEC|"
                           r"EXECUTE|DO|SET|MERGE|HANDLER|LOAD|PREPARE|DEALLOCATE|LISTEN|NOTIFY|ANALYZE|REINDEX|"
                           r"CLUSTER|REFRESH|COMMIT|ROLLBACK|SAVEPOINT|BEGIN|START|RESET|DISCARD|KILL|SHUTDOWN|FLUSH|"
                           r"PROCEDURE|PRAGMA)\b", re.I)
_SERVER_CALL = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*\(")
SERVER_FUNCTIONS = ("count", "max", "min")


def server_statement(dialect: str, sql: str) -> str:
    """The one door to a server driver: one of the dialect's fixed read-only session statements, exactly, or one SELECT
    checked by sources/sql.py's statement() and held to the shape this module builds (no comment, string, write word
    or function but count, max and min); anything else is Refused BEFORE the driver is reached."""
    if dialect in READ_ONLY_SESSION and sql in READ_ONLY_SESSION[dialect]:
        return sql
    if dialect not in READ_ONLY_SESSION or not isinstance(sql, str) or not sql.startswith("SELECT "):
        raise Refused("a statement that is not one SELECT is refused before it reaches the driver")
    try:
        s = SQ.statement(sql)
    except SQ.Refused as e:
        raise Refused(str(e)) from None
    bare = re.sub(r'"(?:[^"]|"")*"', " ", s)
    if not _SERVER_CHARS.match(bare):
        raise Refused("a server's statement holds no comment, string or other quoting; refused before the driver")
    bad = _SERVER_WORDS.search(bare)
    if bad:
        raise Refused(f"a statement naming {bad.group(1).upper()} is refused before it reaches the driver")
    for f in _SERVER_CALL.findall(bare):
        if f.lower() not in SERVER_FUNCTIONS:
            raise Refused("a server's statement calls no function but count, max and min; refused before the driver")
    return s


class ServerSqlSource(_Base):
    """A PostgreSQL or MySQL/MariaDB database read through the pull gate's driver (none is registered in this tree:
    refused after admission), its session read only before the first SELECT."""
    KIND = "sql_server"
    CONFIG = ("dialect", "host", "port", "database", "schema", "cursors", "credential_ref", "source")
    LIMITATIONS = ["reads the tables of one schema; views, routines and triggers are never run",
                   "the session is read only before any statement; no free SQL: every statement is a SELECT built "
                   "from the server's own catalogue",
                   "the PostgreSQL and MySQL/MariaDB drivers run only in their own environments; none is registered on "
                   "this machine yet"]

    def __init__(self, mandate_id: str, config: Any):
        super().__init__(mandate_id, config)
        self.dialect = self.config.get("dialect")
        if self.dialect not in READ_ONLY_SESSION:
            raise Refused("a SQL server source is postgresql or mysql")
        sch = self.config.get("schema") or ("public" if self.dialect == "postgresql" else self.config.get("database"))
        if not isinstance(sch, str) or not re.match(r"^[A-Za-z0-9_]{1,63}\Z", sch):
            raise Refused("a schema is named by letters, digits and underscores")
        self.schema_name = sch
        cur = self.config.get("cursors") or {}
        if not isinstance(cur, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in cur.items()):
            raise Refused("cursors name one column per table")
        self.cursors = dict(cur)
        self._d: Any = None

    def _run(self, sql: str, params: Tuple[Any, ...] = ()) -> List[Tuple[Any, ...]]:
        s = server_statement(self.dialect, sql)
        d = self._session()
        return list(d.execute(s, params))[:ROWS_MAX + 1]

    def _session(self) -> Any:
        self._live()
        if self._d is None:
            d = _gate(G.sql_session, self.mandate_id, self.dialect, self.config.get("host"), self.config.get("port"),
                      self.config.get("database"), self.credential_ref)
            for s in READ_ONLY_SESSION[self.dialect]:
                d.execute(server_statement(self.dialect, s), ())
            self._d = d
        return self._d

    def _tables(self) -> Dict[str, List[Tuple[str, str]]]:
        rows = self._run('SELECT "table_name", "column_name", "data_type" FROM "information_schema"."columns" '
                         'WHERE "table_schema" = ? ORDER BY "table_name", "ordinal_position"', (self.schema_name,))
        out: Dict[str, List[Tuple[str, str]]] = {}
        for t, c, ty in rows:
            out.setdefault(str(t), []).append((str(c), str(ty or "")))
        if len(out) > SQ.TABLES_MAX:
            raise Refused(f"more than {SQ.TABLES_MAX} tables (limit: tables)")
        return out

    def _table(self, name: str) -> List[Tuple[str, str]]:
        t = self._tables().get(name)
        if t is None:
            raise Refused("no such readable table", 404)
        return t

    def _select(self, table: str, cols: List[Tuple[str, str]], where: str = "", order: Optional[str] = None) -> str:
        sql = (f"SELECT {', '.join(SQ.quote(c) for c, _ in cols)} FROM {SQ.quote(self.schema_name)}."
               f"{SQ.quote(table)}")
        if where:
            sql += f" WHERE {where}"
        if order:
            sql += f" ORDER BY {order}"
        return sql + f" LIMIT {ROWS_MAX + 1}"

    def _records(self, table: str, cols: List[Tuple[str, str]], rows: List[Tuple[Any, ...]]) -> List[Dict[str, Any]]:
        if len(rows) > ROWS_MAX:
            raise Refused(f"more than {ROWS_MAX:,} rows (limit: rows)")
        names = [c for c, _ in cols]
        return [_record(f"sql:{self.source}:{table[:60]}:{i}", f"{self.source}!{table}",
                        {n: _cell(v) for n, v in zip(names, r)}) for i, r in enumerate(rows, 1)]

    def discover(self) -> List[Dict[str, Any]]:
        return [C.Inspection(f"{self.source}!{t}", None, "discovered; not read yet") for t in self._tables()]

    def schema(self) -> List[Dict[str, Any]]:
        return [{"table": t, "columns": [{"name": c, "type": ty} for c, ty in cols]}
                for t, cols in self._tables().items()]

    def estimate(self) -> Dict[str, Any]:
        return {t: self._run(f"SELECT count(*) FROM {SQ.quote(self.schema_name)}.{SQ.quote(t)}")[0][0]
                for t in self._tables()}

    def read_batch(self, table: str, offset: int = 0, limit: int = BATCH_MOST) -> List[Dict[str, Any]]:
        cols = self._table(table)
        sch = sorted([c, ty] for c, ty in cols)
        _guard(self.mandate_id, _key(self.KIND, self.source, table), schema=sch)
        recs = self._records(table, cols, self._run(self._select(table, cols)))
        o = max(0, int(offset))
        return recs[o:o + max(0, min(int(limit), BATCH_MOST))]

    def read_changes(self, table: str) -> List[Dict[str, Any]]:
        """The rows past the checkpoint by the declared cursor column; a regression, a fallen count or a drifted
        schema pauses the source (P16.17 clause 2)."""
        col = self.cursors.get(table)
        if not col:
            raise Refused("no cursor column is declared for this table")
        cols = self._table(table)
        if col not in [c for c, _ in cols]:
            raise Refused("the declared cursor column is not a column of the table")
        sch = sorted([c, ty] for c, ty in cols)
        key = _key(self.KIND, self.source, table)
        newest, count = self._run(f"SELECT max({SQ.quote(col)}), count(*) FROM {SQ.quote(self.schema_name)}."
                                  f"{SQ.quote(table)}")[0]
        st = _guard(self.mandate_id, key, schema=sch, newest=newest, count=count)
        last = st.get("checkpoint")
        if last is None:
            rows = self._run(self._select(table, cols, order=SQ.quote(col)))
        else:
            rows = self._run(self._select(table, cols, where=f"{SQ.quote(col)} > ?", order=SQ.quote(col)),
                             (last["value"],))
        self._pending = (table, newest, count, sch)
        return self._records(table, cols, rows)

    def close(self) -> Dict[str, Any]:
        if self._d is not None:
            try:
                self._d.close()
            finally:
                self._d = None
        return {"closed": True}
