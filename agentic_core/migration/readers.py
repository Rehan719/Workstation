"""G44a (FU-2815; P16.23) - A PERSON NAMES WHO READS WHAT WAS IMPORTED.

An imported private channel, meeting and access-listed knowledge item name imported people (Workstation ids, no
accounts), so no member reads them until a PERSON acts here (org/comms.py, org/meetings.py, org/knowledge.py say so).
Two acts, each the mandate's current representative's, a person's (assimilate._target's checks: the mandate allows an
import now, the blueprint's current digest is approved, the entity is the restricted customer business born under this
mandate; a model, a loop principal, the biobus, an MCP client or an issued key 403; anyone else the unknown mandate):

  map_person(mandate, ws_id, account_id)   one imported person is one appointed member: that member reads each imported
                                           record of the entity whose source membership named the imported person;
  name_readers(mandate, ws_id, accounts)   the readers of one imported record, exactly these members (an empty list:
                                           nobody again).

A READER IS A MEMBER NOW: the account is the entity's owner or holds an appointed seat (org/membership.members); anyone
else is refused, and who reads is decided again at every read, so a member who leaves reads nothing more. Nothing is
matched, suggested or widened here: an account is only ever the one the person typed, and a kind every member reads
already (an entity-wide channel, an open item) is refused rather than changed. EACH ACT IS RECORDED with who and when,
appended to the mandate's assimilation index (assimilated.json "readers": ids only, never a name or a value).

ERASURE. One data subject's erasure (assimilate.erase_hook) blanks the account a line mapped them to; an account's
erasure (erase_account_hook, a row of erase_person.HOOKS) takes the account out of every line and of every imported
knowledge item's readers (channels and meetings take it out in their own stores' rows). Nothing here reaches a model or
the network, sets a switch, appoints anyone or deletes an entity."""
from __future__ import annotations

from typing import Any, Dict, List

from agentic_core.migration import assimilate as AS, mandate as M

Refused = AS.Refused
READABLE = ("channel", "meeting", "knowledge")
READERS_MOST = 50
LOG_MOST = 20_000
ERASED = "(erased)"
NOT_MEMBER = ("refused: a reader is a member of this business now (its owner, or an account a person appointed to a "
              "seat); nothing was changed")
NO_RECORD = "no such imported record"


def _writer(object_type: str):
    from agentic_core.org import comms, knowledge, meetings
    return {"channel": comms, "meeting": meetings, "knowledge": knowledge}[object_type]


def _store(object_type: str, vid: str, change: Dict[str, Any]) -> int:
    """One store's own writer (name_imported_readers), its refusal said as this module's."""
    from agentic_core.config import StoreUnavailable
    try:
        return _writer(object_type).name_imported_readers(vid, **change)
    except StoreUnavailable:
        raise
    except Exception as e:                              # noqa: BLE001 - each store's own Refused(status, detail)
        if getattr(e, "status", None) is None:
            raise
        raise Refused(str(getattr(e, "detail", None) or e)[:300], int(e.status)) from None


def _member(vid: str, account_id: Any) -> str:
    from agentic_core.org import membership
    m = membership.members(vid)
    if not isinstance(account_id, str) or not account_id or account_id not in (set(m.holders) | {m.owner_account}):
        raise Refused(NOT_MEMBER, 409)
    return account_id


def _record(mandate_id: str, vid: str, ws_id: Any, types: tuple) -> Dict[str, Any]:
    r = AS._read(mandate_id)["records"].get(ws_id) if isinstance(ws_id, str) else None
    if not isinstance(r, dict) or r.get("object_type") not in types or r.get("vsb_id") != vid:
        raise Refused(NO_RECORD, 409)
    return r


def _log(mandate_id: str, line: Dict[str, Any]) -> Dict[str, Any]:
    def change(doc: Dict[str, Any]) -> None:
        rows = doc.setdefault("readers", [])
        if len(rows) >= LOG_MOST:
            raise Refused(f"a mandate keeps at most {LOG_MOST} reader acts", 409)
        rows.append(line)
    AS._note(mandate_id, change)
    return line


def _who(t: Dict[str, Any]) -> str:
    w = t["who"]
    return str(w.get("account_id") or w.get("user_id") or "") if isinstance(w, dict) else str(w or "")


def map_person(mandate_id: str, ws_id: Any, account_id: Any, *, by: Any, vsb_id: Any = None) -> Dict[str, Any]:
    """One imported person mapped to one appointed member by the representative (see the module's words)."""
    t = AS._target(mandate_id, by, vsb_id)
    vid = t["vsb_id"]
    _record(mandate_id, vid, ws_id, ("person",))
    acct = _member(vid, account_id)
    from agentic_core.org import imported_people
    if next((p for p in imported_people.imported_people(vid) if p.get("ws_id") == ws_id and not p.get("erased")),
            None) is None:
        raise Refused(NO_RECORD, 409)
    #  recorded first: a store that then cannot be written leaves the act on record, and the act again adds nothing twice
    with M.acting(mandate_id, Refused, lambda: (AS._target(mandate_id, by, vid), _member(vid, account_id)), by):   # G193 (FU-3580)
        line = _log(mandate_id, {"at": AS._now(), "by": _who(t), "act": "map_person", "vsb_id": vid, "ws_id": ws_id,
                                 "accounts": [acct]})
        opened = {k: _store(k, vid, {"person_ws": ws_id, "accounts": [acct]}) for k in READABLE}
    return {"act": line, "opened": opened}


def name_readers(mandate_id: str, ws_id: Any, accounts: Any, *, by: Any, vsb_id: Any = None) -> Dict[str, Any]:
    """One imported record's readers, exactly these members, by the representative (see the module's words)."""
    t = AS._target(mandate_id, by, vsb_id)
    vid = t["vsb_id"]
    r = _record(mandate_id, vid, ws_id, READABLE)
    if not isinstance(accounts, list) or len(accounts) > READERS_MOST:
        raise Refused(f"accounts is a list of at most {READERS_MOST} members' account ids")
    named = sorted({_member(vid, a) for a in accounts})
    line = {"at": AS._now(), "by": _who(t), "act": "name_readers", "vsb_id": vid, "ws_id": ws_id, "accounts": named}
    _log(mandate_id, line)                              # recorded first, as map_person
    return {"act": line, "opened": {r["object_type"]: _store(r["object_type"], vid, {"record_ws": ws_id,
                                                                                    "accounts": named})}}


def view(mandate_id: str, user: Any) -> Dict[str, Any]:
    """What waits for a person: the imported people and records by id and type, the members' account ids they may be
    mapped to, and the acts so far; to whoever crosswalk.reach lets in."""
    from agentic_core.migration import crosswalk as XW
    from agentic_core.org import membership
    try:
        XW.reach(mandate_id, user, "read", "migration_assimilation")
    except XW.Refused as e:
        raise Refused(str(e), e.status) from None
    doc = AS._read(mandate_id)
    rows = [{"ws_id": w, "object_type": r.get("object_type"), "vsb_id": r.get("vsb_id")}
            for w, r in sorted(doc["records"].items()) if r.get("object_type") in READABLE + ("person",)]
    members = {}
    for vid in sorted({r["vsb_id"] for r in rows if r["vsb_id"]}):
        m = membership.members(vid)
        members[vid] = sorted({a for a in set(m.holders) | {m.owner_account} if a})
    return {"records": rows, "members": members, "acts": list(doc.get("readers") or [])}


def blank_lines(doc: Dict[str, Any], *, ws_ids: Any = (), account_id: Any = None) -> int:
    """The act lines of an erased subject (their accounts) or of an erased account (wherever it stands). Pure."""
    n = 0
    for ln in doc.get("readers") or []:
        if not isinstance(ln, dict):
            continue
        if ln.get("ws_id") in ws_ids and ln.get("accounts") and set(ln["accounts"]) != {ERASED}:
            ln["accounts"] = [ERASED]
            n += 1
        if account_id and account_id in (ln.get("accounts") or []):
            ln["accounts"] = [ERASED if a == account_id else a for a in ln["accounts"]]
            n += 1
        if account_id and ln.get("by") == account_id:
            ln["by"] = ERASED
            n += 1
    return n


def erase_account_hook(name: str, acct: Any) -> int:
    """erase_person.HOOKS "migrations/readers": the erased account taken out of every mandate's reader acts and of
    every imported knowledge item's readers; the acts and the records are kept."""
    from agentic_core.config import atomic_write_json
    from agentic_core.org import knowledge
    aid = str((acct or {}).get("user_id") or "") if isinstance(acct, dict) else ""
    if not aid:
        return 0
    n = knowledge.forget_imported_reader(aid)
    root = M.root()
    for p in sorted(root.glob("*/assimilated.json")) if root.is_dir() else []:
        mid = p.parent.name
        if not M.valid_id(mid):
            continue
        with AS._lock(mid):
            doc = AS._read(mid)
            k = blank_lines(doc, account_id=aid)
            if k:
                atomic_write_json(p, doc)
            n += k
    return n


def lines(mandate_id: str) -> List[Dict[str, Any]]:
    return list(AS._read(mandate_id).get("readers") or [])
