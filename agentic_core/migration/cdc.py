"""DATABASE CHANGE CAPTURE AS A SEPARATE SERVICE, SWITCH OFF (BM-23, W3124; merged round G60; P16.34).

A Java change-capture service (Debezium on Kafka Connect) is run by the Owner as a separate service, on the Owner's own
machine, never in the product's image, venv or lock (clause 1). The platform reaches it only through the separate-
service kit (agentic_core/adapters/service.py HEAVY_SERVICES["cdc"]): plain HTTP to a loopback literal, recorded
fixtures by default, live only while SERVICE_CDC is exactly "true" (a protected setting, among contain.SWITCHES, off;
clause 3). Starting it, and installing Java, is the Owner's act at a Sitting.

ONLY LOOPBACK REFERENCE DATABASES, READ ONLY (clause 2). Before any change is read, the connector's own configuration
is read through the kit and checked (config_refusal): its database host is the literal 127.0.0.1 or ::1, its database
is one of REFERENCE_DATABASES (made-up records only), the connector says read.only "true", and its password is never
in clear (only a configuration provider's reference such as "${file:...}" is accepted). A refusal names the setting,
never its value; nothing of the configuration is kept. The kit itself never writes to the connector set (every
restart, pause, resume and offset path is a refused path).

THE DATABASE'S CREDENTIALS (secrets). The product never holds, reads, sends or stores the reference database's user
or password: they live only in the Owner's connector configuration on the Owner's machine. A configuration that shows a
password in clear is refused, so a credential never passes through this process into a record, a log or an answer.

THE CHANGE LOG'S READER (GET /changes). Kafka Connect does not serve the change log (read live in CI, 26 Dec 2026: 404);
the log is Kafka's topics. The service bundle therefore holds a small reader in front of the two: it passes on Kafka
Connect's configuration and status reads, and answers GET /changes from the topics, by table and offset
(.github/heavy/changes_service.py, run in CI only; it is no part of the product).

A CAPTURED CHANGE LANDS IN STAGING AS A POLLED CURSOR'S WOULD (clause 4). CdcSource keeps the source contract
(contract/1) with only "incremental" declared: read_changes(table) reads the changes past the table's checkpoint (the
change log's offset, kept per (mandate, connector, table) in data/migrations/<mandate_id>/cdc_cursors.json under
store_lock, exactly as sources/sql.py keeps a polled cursor's); an offset that goes backwards, or a repeated offset,
PAUSES the source for a person (never a silent reset); only the mandate's representative resumes it, and the checkpoint
is kept. land_changes() writes the rows read (each change's after-image, values only) as one JSON-lines upload into
the mandate's quarantine and lands it through staging.land: the screens run on it, and only a passed upload reaches
raw, by the rule "screens passed"; a record never skips a zone. A delete at the source deletes nothing here: it is
counted and not landed. The checkpoint moves only after the upload landed.

Every answer passes the kit's synthetic screen. Nothing here calls a model, sets a switch, deletes anything or reaches
anything but a loopback literal."""
from __future__ import annotations

import datetime
import json
import re
from typing import Any, Dict, List, Optional

from agentic_core.adapters import recorded as R
from agentic_core.adapters import service as SV
from agentic_core.migration import contract as C
from agentic_core.migration import mandate as M

KIND = "cdc"
SERVICE = "cdc"
CONNECTOR = "workstation-reference"
CONFIG_PATH = f"/connectors/{CONNECTOR}/config"
STATUS_PATH = f"/connectors/{CONNECTOR}/status"
CHANGES_PATH = "/changes"
REFERENCE_DATABASES = ("workstation_reference",)
OPS_LANDED = ("c", "u", "r")
OP_DELETE = "d"
CHANGES_MOST = 5_000
TABLE = re.compile(r"^[a-z][a-z0-9_]{0,62}$")
PROVIDER_REF = re.compile(r"^\$\{[a-z]+:[^}\s]{1,200}\}$")
PASSWORD_KEYS = ("database.password", "password")
POSTGRES_CONNECTOR = "io.debezium.connector.postgresql.PostgresConnector"
POSTGRES_WRITES = ("heartbeat.action.query", "signal.data.collection")
CURSORS = "cdc_cursors.json"
LIMITATIONS = [
    "reads only the changes a separate change-capture service captured from a loopback reference database of made-up "
    "records, read only; it reaches no other host",
    "a delete at the source deletes nothing here: it is counted and not landed",
    "the service, its runtime (Java) and its connector are the Owner's, on the Owner's machine; with SERVICE_CDC off "
    "only the recorded fixtures are read",
    "no snapshot: an initial load is a file upload or the SQLite source",
]


class Refused(C.Refused):
    pass


class Paused(Refused):
    """The offset went backwards or repeated: the source is paused for a person; nothing is reset."""


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def client(*, live: bool = False, host: str = "127.0.0.1", recording: Optional[Dict[str, Any]] = None) -> SV.Client:
    """The kit's client for the change-capture service: recorded (the fixture maker's recording) unless live."""
    svc = SV.HEAVY_SERVICES[SERVICE]
    if live:
        return SV.Client(svc, live=True, host=host)
    if recording is None:
        from agentic_core.adapters.service_load import ROOT
        recording = R.load(ROOT / svc.recording)
    return SV.Client(svc, recording=recording)


def config_refusal(cfg: Any) -> Optional[str]:
    """Why the connector's configuration is refused, or None (clause 2, and the credential rule). Names the setting,
    never its value."""
    if not isinstance(cfg, dict):
        return "the connector's configuration is not an object"
    host = cfg.get("database.hostname")
    if not SV.is_loopback(host):
        return "database.hostname is not a loopback literal (127.0.0.1 or ::1): only a loopback reference database"
    if cfg.get("database.dbname") not in REFERENCE_DATABASES:
        return "database.dbname is not a reference database of made-up records"
    if str(cfg.get("read.only", "")) != "true":
        return "read.only is not \"true\": the connector reads only"
    #  G151 (FU-2977; read live in CI, 26 Dec 2026): Debezium's PostgreSQL connector (3.0.0.Final) names no setting
    #  "read.only", so that line alone states an intent it does not act on. For that connector the settings it does
    #  name and that would make it write to the database are read too: it makes no publication, and runs no heartbeat
    #  statement and no signalling table
    if cfg.get("connector.class") == POSTGRES_CONNECTOR:
        if cfg.get("publication.autocreate.mode") != "disabled":
            return "publication.autocreate.mode is not \"disabled\": the connector would write to the database"
        for k in POSTGRES_WRITES:
            if cfg.get(k) not in (None, ""):
                return f"{k} is set: the connector would write to the database"
    for k in PASSWORD_KEYS:
        v = cfg.get(k)
        if v is not None and not (isinstance(v, str) and PROVIDER_REF.fullmatch(v)):
            return (f"{k} is in clear: the database's credentials stay in the Owner's configuration provider and "
                    "never pass through the product (its value is not shown)")
    for k in cfg:
        if any(w in str(k).lower() for w in ("password", "secret", "token", "credential")) and k not in PASSWORD_KEYS:
            v = cfg.get(k)
            if v is not None and not (isinstance(v, str) and PROVIDER_REF.fullmatch(v)):
                return f"{str(k)[:60]} holds a secret in clear (its value is not shown)"
    return None


def check_connector(cl: SV.Client) -> Dict[str, Any]:
    """The connector's configuration read and checked, and its status read; refused before any change is read.
    Returns only what was checked (no value of the configuration is kept)."""
    try:
        cfg = cl.get(CONFIG_PATH)
    except R.Unrecorded:
        raise Refused("no connector configuration was answered: nothing is read", 409) from None
    why = config_refusal(cfg)
    cfg = None
    if why:
        raise Refused(why, 409)
    st = cl.get(STATUS_PATH)
    state = ((st or {}).get("connector") or {}).get("state") if isinstance(st, dict) else None
    if state != "RUNNING":
        raise Refused("the connector is not running: nothing is read", 409)
    return {"connector": CONNECTOR, "checked": ["loopback host", "reference database", "read only",
                                                "no credential in clear"], "state": state}


# ── the checkpoints (as sources/sql.py keeps a polled cursor's) ───────────────────────────────────────────────────

def _cursors_path(mandate_id: str):
    return M.zone_path(mandate_id, CURSORS)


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


class CdcSource:
    """A change-capture source (contract/1): incremental only. Constructed by the mandate's representative under a
    current mandate that names the operation "stage"."""
    contract = C.CONTRACT_VERSION
    capabilities = {"snapshot": False, "incremental": True, "attachments": False, "schema": False,
                    "estimate": False, "revoke": True}
    limitations = LIMITATIONS

    def __init__(self, mandate_id: str, cl: SV.Client, *, by: Any):
        from agentic_core.migration.spec import person_refusal
        rec = M.current(mandate_id) if M.valid_id(mandate_id) else None
        if rec is None or not M.is_representative(by, rec):
            raise Refused("no such mandate", 404)
        why = person_refusal(by)
        if why:
            raise Refused(why, 403)
        chk = M.check(mandate_id, "stage")
        if not chk["allowed"]:
            raise Refused(f"the mandate does not allow this now: {chk['why']}", 409)
        if not isinstance(cl, SV.Client) or cl.svc.name != SERVICE:
            raise Refused("a change-capture source reads only the change-capture service's client")
        self.mandate_id, self.client, self.by, self.revoked = mandate_id, cl, by, False
        self._pending: Optional[tuple] = None
        self.checked = check_connector(cl)

    def describe(self) -> Dict[str, Any]:
        return {"kind": KIND, "contract": self.contract, "capabilities": dict(self.capabilities),
                "limitations": list(self.limitations), "connector": CONNECTOR}

    def _key(self, table: str) -> str:
        return f"{CONNECTOR}|{table}"

    def read_changes(self, table: str) -> List[Dict[str, Any]]:
        """The changes past the table's checkpoint, in offset order, as records {source_ref, object, values, bytes,
        disposition, op}. Offsets go only forward: a backwards or repeated offset PAUSES the source."""
        if self.revoked:
            raise Refused("this source is revoked", 409)
        if not isinstance(table, str) or not TABLE.match(table):
            raise Refused("not a table name")
        chk = M.check(self.mandate_id, "stage")                      # read NOW, at every call
        if not chk["allowed"]:
            raise Refused(f"the mandate does not allow this now: {chk['why']}", 409)
        st = _cursors_read(self.mandate_id).get(self._key(table)) or {}
        if st.get("paused"):
            raise Paused("this source is paused for a person: " + str(st["paused"].get("why"))[:200], 409)
        last = (st.get("checkpoint") or {}).get("offset")
        q = {"table": table, "after": -1 if last is None else int(last)}
        try:
            ans = self.client.get(CHANGES_PATH, q)
        except R.Unrecorded:
            raise Refused("no change was answered for this table and offset: nothing is read", 404) from None
        changes = ans.get("changes") if isinstance(ans, dict) else None
        if not isinstance(changes, list) or len(changes) > CHANGES_MOST:
            raise Refused(f"the service's answer is not a list of at most {CHANGES_MOST} changes", 502)
        why, prev, rows, deleted = None, last, [], 0
        for ch in changes:
            off = ch.get("offset") if isinstance(ch, dict) else None
            if not isinstance(off, int) or isinstance(off, bool) or ch.get("table") != table \
                    or ch.get("op") not in OPS_LANDED + (OP_DELETE,):
                raise Refused("a change is {offset, table, op, after}", 502)
            if prev is not None and off <= prev:
                why = "the change log's offset went backwards or repeated"
                break
            prev = off
            if ch["op"] == OP_DELETE:
                deleted += 1
                continue
            vals = ch.get("after")
            if not isinstance(vals, dict):
                raise Refused("a captured change carries its after-image", 502)
            rows.append({"source_ref": f"cdc:{CONNECTOR}:{table}:{off}", "object": f"cdc:{table}", "values": vals,
                         "bytes": len(json.dumps(vals, sort_keys=True, default=str)), "disposition": "read",
                         "op": ch["op"]})
        if why:
            with _cursors_lock(self.mandate_id):
                d = _cursors_read(self.mandate_id)
                d.setdefault(self._key(table), {})["paused"] = {"why": why, "at": _now(), "for": "a person"}
                _cursors_write(self.mandate_id, d)
            raise Paused(f"the source is paused: {why}; a person resumes it, and nothing is reset", 409)
        self._pending = (table, prev, deleted)
        return rows

    def checkpoint(self, table: Optional[str] = None) -> Dict[str, Any]:
        """The checkpoint moved to the last offset read_changes read (never backwards)."""
        pend = self._pending
        if not pend or (table is not None and pend[0] != table):
            raise Refused("nothing read to checkpoint")
        tbl, newest, _ = pend
        with _cursors_lock(self.mandate_id):
            d = _cursors_read(self.mandate_id)
            e = d.setdefault(self._key(tbl), {})
            if e.get("paused"):
                raise Paused("this source is paused for a person", 409)
            last = (e.get("checkpoint") or {}).get("offset")
            if newest is not None and last is not None and newest < last:
                raise Paused("a checkpoint never moves backwards", 409)
            if newest is not None:
                e["checkpoint"] = {"offset": newest, "at": _now()}
            _cursors_write(self.mandate_id, d)
        self._pending = None
        return {"table": tbl, "checkpoint_at": _now()}

    def health(self) -> Dict[str, Any]:
        return {"ok": not self.revoked, "said": "read only; a loopback separate service, or its recording"}

    def revoke(self) -> Dict[str, Any]:
        self.revoked = True
        return {"revoked": True}

    def close(self) -> Dict[str, Any]:
        return {"closed": True}


def land_changes(src: CdcSource, table: str) -> Dict[str, Any]:
    """The table's captured changes landed in staging as one JSON-lines upload: quarantine first, the screens, then
    raw by the rule "screens passed" (staging.land). The checkpoint moves only after the upload landed."""
    from agentic_core.migration import staging as ST
    rows = src.read_changes(table)
    deleted = src._pending[2] if src._pending else 0
    if not rows:
        src.checkpoint(table)
        return {"table": table, "landed": 0, "deletes_not_landed": deleted, "item": None}
    item, path = ST.new_upload(src.mandate_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(r["values"], ensure_ascii=False, sort_keys=True) + "\n" for r in rows)
    path.write_bytes(text.encode("utf-8"))
    view = ST.land(src.mandate_id, item, f"cdc-{table}.jsonl", by=src.by)
    src.checkpoint(table)
    return {"table": table, "landed": len(rows), "deletes_not_landed": deleted, "item": item, "zone": view["zone"],
            "verdict": view["verdict"]}


def resume(mandate_id: str, table: str, *, by: Any, reason: str) -> Dict[str, Any]:
    """A paused source resumed by a PERSON, the mandate's representative: the checkpoint is kept (never reset)."""
    from agentic_core.migration.spec import person_refusal

    def again() -> None:
        rec = M.current(mandate_id) if M.valid_id(mandate_id) else None
        if rec is None or not M.is_representative(by, rec):
            raise Refused("no such mandate", 404)
        why = person_refusal(by)
        if why:
            raise Refused(why, 403)
    again()
    key = f"{CONNECTOR}|{table}"
    with M.acting(mandate_id, Refused, again, by), _cursors_lock(mandate_id):       # G193 (FU-3580)
        d = _cursors_read(mandate_id)
        e = d.get(key)
        if not isinstance(e, dict) or not e.get("paused"):
            raise Refused("this source is not paused", 409)
        e.setdefault("resumed", []).append({"at": _now(), "why": str(reason or "")[:200], "paused": e.pop("paused")})
        _cursors_write(mandate_id, d)
    return {"resumed": True, "checkpoint": "kept"}
