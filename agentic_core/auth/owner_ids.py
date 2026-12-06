"""W2703 (found-row round F07, P4.1) - WHO OWNS WHAT IS AN ACCOUNT'S ID, NEVER ITS NAME.

THE ENTITIES (SC02 review 1, high). An entity's record (data/vsb_entities/<id>.json, written by api/vsb.py's _save_vsb
and the synthesis studio's) carried its owner as an account's NAME (owner_id, request_owner_id's stamp), while the
evidence store, W1900's keys and R02's seats key a person by the account's ID (user_id). A name can outlive its account:
an account later given a removed person's name (an administrator's give-back, or a name removed before W1711 began
keeping the names' history) could act as the owner of that person's entities. From W2703:

  - every entity record carries ENTITY_ACCOUNT (owner_account_id): the id of the account that owns it, or null when no
    account is known to have made it - such an entity is the administrator's only, as a record naming no owner always
    was. ENTITY_BASIS says how it was decided and ENTITY_BOUND_AT when. owner_id is kept as it was, as the owner's
    name for display; no owner check reads it.
  - bind() is applied by both entity writers before the write: a record already bound is written as it is; a record
    whose file is already bound keeps that binding while its owner name is the same; any other record is bound by
    account_for_name (below). A record is never bound while the users store or the names' history cannot be read whole:
    it is written unbound and bound at a later write or migration; meanwhile bound() reads it by the migration's rule
    and, while the stores cannot be read, as no one's (the administrator's only: fail closed).
  - may(user, entity) is the one owner check on an entity: with sign-in off, or no person on the call, True (as
    user_can_access); an administrator True; anyone else only when the record's owner_account_id is their account's
    id. A record not yet bound is read by the migration's own rule until it is bound (bound()). is_owner() is the same
    without the administrator (the routes that answer an entity's own owner only).
  - account_for_name(name, made_at): the account holding the name now, unless that account was made after the entity;
    else the removed account that held the name (the names' history, agentic_core/auth/names.py), unless the entity
    was made after that account was removed; else none. A name no account may hold (the sign-in-off label, the asker)
    names none. made_at is the record's created_at; a record that states none is read by its file's last write, a
    time it was certainly made by (made_at_of: review 2), so an account made after that is not its maker. A users
    store that is not on the data disk at all is read as not read whole (nothing is bound on it).
  - migrate(): THE ONE-TIME MIGRATION of the records made before W2703. Each record that carries no owner_account_id
    is examined once and bound by account_for_name, its made_at the record's own created_at; a record once examined
    carries the key (null or an id) and is never examined again. Nothing is deleted, no owner_id is changed, no other
    field is touched. It runs at the platform's start (app_mvp's startup, before a request is served) and by
    `python -m agentic_core.auth.owner_ids` (a dry run that writes nothing; `--confirm` writes; run it with the platform
    stopped). It reports counts only, never a name or an id. While the users store or the names' history cannot be read
    whole it writes nothing and says so. A record another writer changed after the migration read it is not written
    over (counted; bound by that writer or the next run).
  - given_back(old, new): an administrator's give-back of a removed name to the person returning (W1711's
    returning_person) moves the entities bound to the removed account's id to the returning person's new account, so
    "the person's earlier records come back with the name" stays true of entities.

THE RECORDS OF THE OTHER STORES THIS ROUND BINDS (FU-2209, FU-2210, FU-2211 and the realms of F04 review 2): maker_of
and may_record are the same rule for a record that names its maker's account id: a partnership application, a backbone
card, a document's versions under the commit route, a realm.

The record's account id is not a new store of a person's data: it is a field of the entity record (the retention
register's entity entry lists it, kept by decision 19 with the record), erased or kept with it.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
import time
from typing import Any, Optional, Tuple

ENTITY_ACCOUNT = "owner_account_id"
ENTITY_BASIS = "owner_account_basis"
ENTITY_BOUND_AT = "owner_account_bound_at"

HELD_BY = ("the account that held the owner's name when the entity was written (bound by its account id from W2703; "
           "the name is kept for display only)")
MADE_AFTER = ("no account is known to have made it: the account holding the owner's name now was made after the entity "
              "was, so it is not the entity's maker; the entity is the administrator's only")
REMOVED = ("the removed account that held the owner's name (the names' history): no one else is given the entity, and "
           "an administrator's give-back to the same person returning moves it to their new account")
NO_ACCOUNT = ("no account is known to have made it: no account holds or held the owner's name, so the entity is the "
              "administrator's only, as a record naming no owner always was")
NO_NAME = ("no account is known to have made it: its record names no owner, or a name no account may hold (the "
           "sign-in-off label), so the entity is the administrator's only")
GIVEN_BACK = ("given back by an administrator to the person who held the owner's name, returning under a new account "
              "(W1711's returning_person): moved from the removed account's id to theirs")
UNREAD = ("not bound: the users store or the names' history could not be read whole, so whose it is was not decided "
          "and nothing was written")
COMMAND = "python -m agentic_core.auth.owner_ids"

_ISO = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d")


class Unread(Exception):
    """The users store or the names' history could not be read whole: nothing is bound."""


def _stamp() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _iso(v: Any) -> Optional[str]:
    """A time read as 'YYYY-MM-DDTHH:MM:SS' (UTC), or None when it cannot be read as one."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)) and v > 0:
        try:
            return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(float(v)))
        except (OverflowError, OSError, ValueError):
            return None
    if isinstance(v, str) and _ISO.match(v.strip()):
        s = v.strip()
        #  review 2 - a time that states its offset is read in UTC (a record written with "+05:00" is not five hours
        #  out against an account's "Z"); one that states none is read as UTC, as every writer here stamps it
        try:
            from datetime import datetime, timezone
            d = datetime.fromisoformat(s[:-1] + "+00:00" if s.endswith(("Z", "z")) else s)
            if d.tzinfo is not None:
                return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
        except ValueError:
            pass
        return s[:19]
    return None


def _users() -> dict:
    """The users store read whole (Unread when it cannot be)."""
    from agentic_core.auth import core
    #  review 2 - a users store that is not on the data disk at all (moved, a mount not made) is not read as "no
    #  account holds any name": every entity would be bound to no account for good. Nothing is bound on it.
    if not pathlib.Path(core._USER_STORE).exists():
        raise Unread("no users store")
    try:
        users = core._load_users_strict()
    except Exception as exc:                        # noqa: BLE001 - the 503 of a store not read whole
        raise Unread(type(exc).__name__) from None
    if not isinstance(users, dict):
        raise Unread("not a mapping")
    return users


#  An account record with no user_id is held only by a hand-made store (W1198b's words: such an account is matched by
#  its missing id); it is keyed here by its name, marked so (NAME_KEYED), which no account with an id can ever equal.
NAME_KEYED = "name:"


def _uid(acct: Any, name: Any = None) -> Optional[str]:
    uid = acct.get("user_id") if isinstance(acct, dict) else None
    if isinstance(uid, str) and uid:
        return uid
    if isinstance(acct, dict) and "user_id" not in acct:
        name = acct.get("username") or name          # review 2 - the name the store keys it by, when it carries none
    else:
        name = None
    return f"{NAME_KEYED}{name}" if isinstance(name, str) and name else None


def key_of(acct: Any, name: Any = None) -> Optional[str]:
    """The id an account (a users-store record, or the names' history's removed entry) is known by here."""
    return _uid(acct, name)


# ── whose account a person on a call is ─────────────────────────────────────────────────────────────────────────────

def account_id_of(user: Any) -> Optional[str]:
    """The id of the account on this call: its record's user_id (what get_current_user answers carries); for an
    in-process caller's mapping that names an account and no id, the id the users store holds for that name now (the
    caller is that account at this moment). None for no account, or a store not read whole."""
    if not isinstance(user, dict):
        return None
    uid = user.get("user_id")
    if isinstance(uid, str) and uid:
        return uid
    name = user.get("username")
    if not isinstance(name, str) or not name:
        return None
    try:
        return _uid(_users().get(name), name)
    except Unread:
        return None


def account_by_id(uid: Any) -> Optional[dict]:
    """The account whose id this is, from the users store read whole; None for none (or a store not read whole)."""
    if not isinstance(uid, str) or not uid:
        return None
    try:
        users = _users()
    except Unread:
        return None
    return next((a for n, a in users.items() if _uid(a, n) == uid), None)


def _signed_in() -> bool:
    from agentic_core.auth.core import auth_enabled
    return auth_enabled()


def maker_of(user: Any) -> Optional[str]:
    """The maker a new record of a person-keyed store carries: the signed-in account's id; None with sign-in off (the
    one person's install) or with no person on the call (such a record is the administrator's only under sign-in)."""
    if not _signed_in() or not isinstance(user, dict):
        return None
    return account_id_of(user)


def may_record(user: Any, maker: Any) -> bool:
    """user_can_access's rule, read by the account id a record names as its maker: with sign-in off, or no person on
    the call, True; an administrator, True; anyone else only for a record whose maker is their account's id. A record
    naming no maker is the administrator's only."""
    if not _signed_in() or user is None:
        return True
    if not isinstance(user, dict):
        return False
    if user.get("role") == "admin":
        return True
    mine = account_id_of(user)
    return isinstance(maker, str) and bool(maker) and maker == mine


# ── the entities ────────────────────────────────────────────────────────────────────────────────────────────────────

def account_for_name(name: Any, made_at: Any = None) -> Tuple[Optional[str], str]:
    """(the account id an entity owned under this name is bound to, or None; why). Unread when the users store or the
    names' history cannot be read whole."""
    from agentic_core.auth import core
    from agentic_core.config import SINGLE_USER_LABEL
    if not isinstance(name, str) or not name.strip() or name in (SINGLE_USER_LABEL, core.SIGN_IN_OFF_ASKER):
        return None, NO_NAME
    acct = _users().get(name)
    uid = _uid(acct, name)
    made = _iso(made_at)
    if uid:
        since = _iso(acct.get("created_at"))
        if not (made and since and since > made):
            return uid, HELD_BY
        #  review 2 - the holder was made after the record: not its maker. The removed account in the names' history
        #  (below) may be; else no account is known to have made it.
    from agentic_core.auth import names
    try:
        gone = names.removed_record(name)
    except Exception as exc:                        # noqa: BLE001 - the history's 503: not read whole
        raise Unread(type(exc).__name__) from None
    gone_id = _uid(gone)
    if gone_id and gone_id != uid:
        at = _iso(gone.get("at")) if isinstance(gone, dict) else None
        if made and at and made > at:                # review 2 - made after that account was removed: not its maker
            return None, MADE_AFTER if uid else NO_ACCOUNT
        return gone_id, REMOVED
    return None, MADE_AFTER if uid else NO_ACCOUNT


#  review 2 - A RECORD THAT STATES NO TIME IT WAS MADE (written by hand, or before created_at was stamped) is not
#  thereby the present holder's: its file's last write is a time it was certainly made by, so an account made after
#  that is not its maker either (the name removed before W1711 kept the names' history, and given to someone new, is
#  the attack this closes). A record that states its time is read by that time alone.
_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,199}$")


def _file_of(rec: Any) -> Optional[pathlib.Path]:
    for k in ("vsb_id", "entity_id"):
        v = rec.get(k) if isinstance(rec, dict) else None
        if isinstance(v, str) and _SAFE_ID.match(v):
            try:
                return _store() / f"{v}.json"
            except Exception:                        # noqa: BLE001 - no store: no file to read the time from
                return None
    return None


def made_at_of(rec: Any, path: Any = None) -> Any:
    """When a record was made, as the migration's rule reads it: its created_at; for a record that states none (or
    one that cannot be read as a time), its file's last write (a time it was certainly made by); else None."""
    v = rec.get("created_at") if isinstance(rec, dict) else None
    if _iso(v):
        return v
    p = pathlib.Path(path) if path is not None else _file_of(rec)
    try:
        return p.stat().st_mtime if p is not None and p.is_file() else None
    except OSError:
        return None


def bound(entity: Any) -> Optional[str]:
    """The account id an entity record is bound to, or None (bound to no account). A record not yet bound (written
    before W2703 and not yet migrated, or by a hand outside the two writers) is read by the migration's own rule
    (account_for_name, its made_at the record's created_at), nothing written; while the users store or the names'
    history cannot be read whole it is no one's (the administrator's only)."""
    if not isinstance(entity, dict):
        return None
    if ENTITY_ACCOUNT in entity:
        v = entity.get(ENTITY_ACCOUNT)
        return v if isinstance(v, str) and v else None
    try:
        return account_for_name(entity.get("owner_id"), made_at_of(entity))[0]
    except Unread:
        return None


def bind(record: Any, existing: Any = None) -> Any:
    """The record with its owner's account id, as an entity writer writes it (see the module's words). `existing` is
    the record the file holds now: None when there is no file, {} when there is one that cannot be read."""
    if not isinstance(record, dict) or ENTITY_ACCOUNT in record:
        return record
    name = record.get("owner_id")
    if isinstance(existing, dict) and ENTITY_ACCOUNT in existing and existing.get("owner_id") == name:
        for k in (ENTITY_ACCOUNT, ENTITY_BASIS, ENTITY_BOUND_AT):
            if k in existing:
                record[k] = existing[k]
        return record
    made_at = None
    if existing is not None:                        # a record written before: when it was made decides, as migrate's
        made_at = record.get("created_at") or (existing.get("created_at") if isinstance(existing, dict) else None)
        if not _iso(made_at):                       # review 2 - none stated: the file's last write bounds it
            made_at = made_at_of(record)
    try:
        uid, why = account_for_name(name, made_at)
    except Unread:
        return record                               # unbound: the administrator's only until it can be bound
    record[ENTITY_ACCOUNT], record[ENTITY_BASIS], record[ENTITY_BOUND_AT] = uid, why, _stamp()
    return record


def existing_record(path: Any) -> Any:
    """What an entity writer finds at its file before it writes: None for no file, {} for one not read whole."""
    p = pathlib.Path(path)
    if not p.exists():
        return None
    try:
        held = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return held if isinstance(held, dict) else {}


def may(user: Any, entity: Any) -> bool:
    """THE OWNER CHECK ON AN ENTITY, by its account id (see the module's words)."""
    if not _signed_in() or user is None:
        return True
    if not isinstance(user, dict):
        return False
    if user.get("role") == "admin":
        return True
    b = bound(entity)
    return bool(b) and b == account_id_of(user)


def is_owner(user: Any, entity: Any) -> bool:
    """Whether this signed-in person is the entity's owner (an administrator only when they own it). With sign-in off,
    the one person owns every entity."""
    if not _signed_in():
        return True
    b = bound(entity)
    return bool(b) and b == account_id_of(user)


def name_is_owner(name: Any, entity: Any) -> bool:
    """Whether the account holding this name now owns the entity (by its id); with sign-in off, the names compared as
    they were before W2703 (the one person's install)."""
    if not _signed_in():
        return bool(entity.get("owner_id")) and str(entity.get("owner_id")) == str(name or "") \
            if isinstance(entity, dict) else False
    b = bound(entity)
    if not b or not isinstance(name, str) or not name:
        return False
    try:
        return _uid(_users().get(name), name) == b
    except Unread:
        return False


def _store() -> pathlib.Path:
    from agentic_core.api import vsb as _vsb            # the entity store's own folder (both doors write it)
    return pathlib.Path(_vsb._VSB_STORE)


def migrate(confirm: bool = False) -> dict:
    """THE ONE-TIME MIGRATION (see the module's words). Counts only."""
    from agentic_core.config import atomic_write_json
    said = {"examined": 0, "bound_to_an_account": 0, "administrators_only": 0, "already_bound": 0,
            "not_read": 0, "written": 0, "changed_while_read": 0, "dry_run": not confirm, "stopped": None}
    try:
        _users()
        from agentic_core.auth import names
        try:
            names.read()
        except Exception as exc:                     # noqa: BLE001 - the history's 503
            raise Unread(type(exc).__name__) from None
    except Unread:
        said["stopped"] = UNREAD
        return said
    for p in sorted(_store().glob("*.json")):
        try:
            raw = p.read_bytes()
            rec = json.loads(raw.decode("utf-8"))
        except (OSError, ValueError):
            said["not_read"] += 1                    # left as it is: unbound, the administrator's only
            continue
        if not isinstance(rec, dict):
            said["not_read"] += 1
            continue
        if ENTITY_ACCOUNT in rec:
            said["already_bound"] += 1
            continue
        said["examined"] += 1
        try:
            uid, why = account_for_name(rec.get("owner_id"), made_at_of(rec, p))
        except Unread:
            said["stopped"] = UNREAD
            return said
        said["bound_to_an_account" if uid else "administrators_only"] += 1
        if confirm:
            #  review 2 - a record another writer changed since it was read here is not written over (that writer
            #  binds it, or the next run does): the migration adds three keys to the record as read, nothing else
            try:
                same = p.read_bytes() == raw
            except OSError:
                same = False
            if not same:
                said["changed_while_read"] += 1
                continue
            rec[ENTITY_ACCOUNT], rec[ENTITY_BASIS], rec[ENTITY_BOUND_AT] = uid, why, _stamp()
            atomic_write_json(p, rec)
            said["written"] += 1
    return said


def carried(parent: Any) -> Tuple[bool, Optional[str]]:
    """(whether it was decided, the account id) a record made from another (a division of its parent) carries: the
    parent's binding, or the parent read by the migration's rule; (False, None) while the stores cannot be read whole
    (the child is then the administrator's only: never bound by the name's holder now, who need not be the parent's)."""
    if isinstance(parent, dict) and ENTITY_ACCOUNT in parent:
        v = parent.get(ENTITY_ACCOUNT)
        return True, (v if isinstance(v, str) and v else None)
    try:
        return True, account_for_name((parent or {}).get("owner_id"), made_at_of(parent))[0]
    except Unread:
        return False, None


def given_back(old_id: Any, new_id: Any) -> int:
    """Move the entities bound to a removed account's id to the returning person's new account (W1711's give-back).
    Returns how many were moved."""
    from agentic_core.config import atomic_write_json
    if not (isinstance(old_id, str) and old_id and isinstance(new_id, str) and new_id) or old_id == new_id:
        return 0
    moved = 0
    for p in sorted(_store().glob("*.json")):
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(rec, dict) and rec.get(ENTITY_ACCOUNT) == old_id:
            rec[ENTITY_ACCOUNT], rec[ENTITY_BASIS], rec[ENTITY_BOUND_AT] = new_id, GIVEN_BACK, _stamp()
            atomic_write_json(p, rec)
            moved += 1
    return moved


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if [a for a in args if a != "--confirm"]:
        print(f"usage: {COMMAND} [--confirm]   (without --confirm: a dry run that writes nothing)")
        return 2
    said = migrate(confirm="--confirm" in args)
    print(json.dumps(said, indent=1))
    return 1 if said["stopped"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
