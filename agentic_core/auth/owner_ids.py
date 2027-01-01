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

THE OTHER STORES A PERSON OWNS (W2707; FU's title "Projects, deliverables, plans, listings and the other stores checked
by user_can_access ..."): projects, the marketplace's listings (creator_id), deliverables, Genesis journeys, digital
twins, forge runs, feedback, uploads, node twins, the resource fabric's designs, runs, specifications and cascades,
agreements, parties and assets (owner), held care scores (owner), treaty drafts, the synthesis history, avatar sessions,
quality defects and support tickets (user_id) are owned by the same rule: owned_by / may_reach / is_mine read any
record's binding (the same three keys) or, for a record not yet bound, the migration's rule over its owner field and
the first time it states (MADE_KEYS; else its file's last write). Their writers stamp the binding (binding, stamp,
bind_model); migrate() walks STORES after the entities (migrate_stores, its counts under "other_stores"); the
give-back moves their records too (given_back_stores); the erasure finds a person's records there by the account id
(person_id, records_of; retention._theirs). Business plans were already read through their entity (W2703).

The record's account id is not a new store of a person's data: it is a field of the record (the retention register's
entries name it, kept or erased with the record).
"""
from __future__ import annotations

import contextvars
import json
import pathlib
import re
import sys
import threading
import time
from typing import Any, List, Optional, Tuple

ENTITY_ACCOUNT = "owner_account_id"
ENTITY_BASIS = "owner_account_basis"
ENTITY_BOUND_AT = "owner_account_bound_at"
#  review 1 of G82 (FU-2925) - a roster entry (a place: clinical reviewer, scholar, QA signatory) returned as a record
#  (auth/record_returns.py) is bound to the account for its erasure and export, and carries this mark: it opens no
#  place. The authority is granted afresh only by whoever grants it (engage, add_scholar, the QA roster's add), whose
#  fresh entry carries no mark.
RETURNED_NO_AUTHORITY = "returned_without_authority"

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


#  review 2 of W2707 - ONE READ PER WALK: the migration, the erasure's count and the give-back read the users store and
#  the names' history once for the whole walk (in this thread only, _walk), not once a record, so a store of a hundred
#  thousand records is decided over one snapshot of who held which name, in seconds
_RUN = threading.local()


def _walk(fn, *args):
    """Run a walk over the stores with the users store and the names' history read once (this thread only). A users
    store not read whole leaves the walk to say so itself (it writes nothing)."""
    if getattr(_RUN, "users", None) is not None:
        return fn(*args)
    try:
        users = _users()
    except Unread:
        return fn(*args)
    _RUN.users, _RUN.gone, _RUN.back = users, {}, {}
    try:
        return fn(*args)
    finally:
        _RUN.users = _RUN.gone = _RUN.back = None


def _removed(name):
    from agentic_core.auth import names
    gone = getattr(_RUN, "gone", None)
    if gone is None:
        return names.removed_record(name)
    if name not in gone:
        gone[name] = names.removed_record(name)
    return gone[name]


def _returned(name):
    from agentic_core.auth import names
    back = getattr(_RUN, "back", None)
    if back is None:
        return names.returned_record(name)
    if name not in back:
        back[name] = names.returned_record(name)
    return back[name]


def _users() -> dict:
    """The users store read whole (Unread when it cannot be)."""
    held = getattr(_RUN, "users", None)
    if held is not None:
        return held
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


def _anothers(own: Any) -> None:
    """OWNER RULING 2026-12-27 (ai/persons_mark.py) - an administrator is let into a record: unless it is their own (OWN,
    asked only while a tick is on this request), somebody else's words come in with it, and the asker's tick ends."""
    from agentic_core.ai import persons_mark
    if persons_mark.carried() and not own():
        persons_mark.others_words()


def may_record(user: Any, maker: Any) -> bool:
    """user_can_access's rule, read by the account id a record names as its maker: with sign-in off, or no person on
    the call, True; an administrator, True; anyone else only for a record whose maker is their account's id. A record
    naming no maker is the administrator's only."""
    if not _signed_in() or user is None:
        return True
    if not isinstance(user, dict):
        return False
    if admin_reach(user, None, "record"):            # W3104 - the one helper (no entity is named here)
        _anothers(lambda: bool(maker) and maker == account_id_of(user))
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
        #  W1711 fix - unless the name was given back to this very account, the person returning: what the removed
        #  account made under the name before it was removed is theirs again (a store keyed by the name carries no
        #  account id for the give-back to move, so the rule reads the give-back itself)
        try:
            back = _returned(name)
        except Exception as exc:                    # noqa: BLE001 - the history's 503: not read whole
            raise Unread(type(exc).__name__) from None
        if isinstance(back, dict) and back.get("user_id") == uid:
            until = _iso(back.get("removed_at"))
            if not (made and until and made > until):
                return uid, GIVEN_BACK
    try:
        gone = _removed(name)                       # review 2 of W2707 - once a walk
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
    if admin_reach(user, entity, "entity"):          # W3104 - a customer entity is refused a non-owner administrator
        _anothers(lambda: is_owner(user, entity))
        return True
    b = bound(entity)
    return bool(b) and b == account_id_of(user)


def is_owner(user: Any, entity: Any) -> bool:
    """Whether this signed-in person is the entity's owner (an administrator only when they own it). With sign-in off,
    the one person owns every entity. G111: a service identity never owns one."""
    from agentic_core.auth import entity_service as _es111
    if _es111.looks_like(user):
        return False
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
    """THE ONE-TIME MIGRATION (see the module's words). Counts only. Review 2 of W2707: one read of the users store
    and the names' history for the whole walk (_walk)."""
    return _walk(_migrate, confirm)


def _migrate(confirm: bool = False) -> dict:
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
    #  W2707 - the other stores a person owns, by the same rule (their counts beside the entities')
    try:
        said["other_stores"] = migrate_stores(confirm)
    except Unread:
        said["stopped"] = UNREAD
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
    from agentic_core.config import atomic_write_json, read_text_steady
    if not (isinstance(old_id, str) and old_id and isinstance(new_id, str) and new_id) or old_id == new_id:
        return 0
    moved = 0
    for p in sorted(_store().glob("*.json")):
        try:
            rec = json.loads(read_text_steady(p))
        except (OSError, ValueError):
            continue
        if isinstance(rec, dict) and rec.get(ENTITY_ACCOUNT) == old_id:
            rec[ENTITY_ACCOUNT], rec[ENTITY_BASIS], rec[ENTITY_BOUND_AT] = new_id, GIVEN_BACK, _stamp()
            atomic_write_json(p, rec)
            moved += 1
    return moved + given_back_stores(old_id, new_id)          # W2707 - and the other stores' records


# ── W2707: THE OTHER STORES A PERSON OWNS, BY THEIR ACCOUNT'S ID ─────────────────────────────────────────────────────
#  Projects, listings, deliverables, journeys, twins, forge runs, feedback, uploads, node twins, the resource fabric's
#  designs, runs, specifications and cascades, agreements, parties and assets, held care scores, treaty drafts, the
#  synthesis history, avatar sessions and quality defects were owned by a NAME (owner_id, or creator_id, owner,
#  user_id) and checked by user_can_access(user, name) or a name compared - the same reuse risk W2703 closed for
#  entities. From W2707 each such record is read by the same rule: owned_by / may_reach below are bound() / may() for
#  any record and any owner field. A record carries the same three keys an entity does (owner_account_id, its basis,
#  when) - stamped by its writer (binding / bind_model), or by the one-time migration (migrate, which now walks STORES
#  too, by the same rule and the same care) - and until then is read by the migration's rule at check time, its
#  made_at the first time the record states (MADE_KEYS), else its file's last write. The name stays for display; no
#  record is deleted and no owner field changed.
MADE_BY = ("the signed-in account that made it (bound by its account id from W2707; the owner's name is kept for "
           "display only)")
MADE_KEYS = ("created_at", "created", "made_at", "registered_at", "requested_at", "left_at", "started_at", "kept_at",
             "spawned_at", "saved_at", "raised_at", "filed_at", "posted_at", "recorded_at", "entered_at",
             "opened_at",                     # W2707 review 1 - a quality defect states only this (vbs/qms.py)
             "at", "ts", "timestamp",
             #  W3102 - the times a week entry, a change, a GMP record and an allocation state (last, so no record
             #  that states an earlier key is read differently)
             "written_at", "submitted_at", "allocated_at")
KEYS = (ENTITY_ACCOUNT, ENTITY_BASIS, ENTITY_BOUND_AT)

#  THE STORES THE MIGRATION AND THE GIVE-BACK WALK (each read from disk on every use, so a record bound on disk is the
#  record the routes read): (the register's store, "dir" one record per file | "list" one JSON list, where it lives -
#  a module's attribute or a data_path name - and the owner field). A store held in a process's memory (treaty drafts,
#  the synthesis history, avatar sessions, the uploads registry, quality defects) is bound by its writer and otherwise
#  read by the rule at check time.
STORES = (
    ("projects", "dir", ("agentic_core.projects.api", "_STORE"), "owner_id"),
    ("marketplace", "dir", ("agentic_core.api.marketplace", "_LISTINGS_DIR"), "creator_id"),
    ("genesis_journeys", "dir", ("agentic_core.api.genesis", "_journey_store"), "owner_id"),
    ("digital_twins", "dir", ("agentic_core.api.digital_twin", "_TWIN_STORE"), "owner_id"),
    ("deliverables.json", "list", ("agentic_core.api.deliverables", "_STORE"), "owner_id"),
    ("forge_runs.json", "list", ("agentic_core.api.forge", "_STORE"), "owner_id"),
    ("feedback.json", "list", ("agentic_core.api.v200.contribute", "FEEDBACK_STORE"), "owner_id"),
    ("federation_twins.json", "list", "federation_twins.json", "owner_id"),
    ("resource_compositions.json", "list", ("agentic_core.api.resource_fabric", "_STORE"), "owner_id"),
    ("composition_runs.json", "list", "composition_runs.json", "owner_id"),
    ("assembly_specifications.json", "list", "assembly_specifications.json", "owner_id"),
    ("swarm_cascades.json", "list", ("agentic_core.api.resource_fabric", "_SWARM_STORE"), "owner_id"),
    ("agreements.json", "list", "agreements.json", "owner"),
    ("agreement_parties.json", "list", "agreement_parties.json", "owner"),
    ("assets.json", "list", "assets.json", "owner"),
    ("care/holds.json", "list", "care/holds.json", "owner"),
    #  G186 step 4 (FU-3824) - after the projects and the journeys, whose owner an earlier version's take (made_files.adopt)
    ("made_files", "dir", "made_files", "owner_id"),
    ("proposals", "dir", ("agentic_core.projects.api", "_PROPOSALS_DIR"), "owner_id"),
    ("journey_artefacts", "dir", "journey_artefacts", "owner_id"),
)


def _get(rec: Any, k: str) -> Any:
    return rec.get(k) if isinstance(rec, dict) else getattr(rec, k, None)


def is_bound(rec: Any) -> bool:
    """Whether a record has been bound (an id, or decided to be no account's): a mapping carries the key; a model (a
    project, a listing) carries its basis."""
    if isinstance(rec, dict):
        return ENTITY_ACCOUNT in rec
    return bool(getattr(rec, ENTITY_BASIS, None))


def _stated(rec: Any, k: str) -> Any:
    """Review 2 of W2707 - a time the record itself states: a mapping's key; a model's field only when its file gave it
    (a project's created_at defaults to the moment it is READ and a listing's to 0, neither of them when it was made:
    a project file written with no created_at was read as made now, so the name's present holder was its maker)."""
    if isinstance(rec, dict):
        return rec.get(k)
    given = getattr(rec, "model_fields_set", None)
    if given is not None and k not in given:
        return None
    return getattr(rec, k, None)


#  review 2 of W2707 - the file a model record (a project, a listing) is kept in, by its module: its last write bounds
#  when it was made when the record states no time, as for every other store's record
_MODEL_FILES = {"agentic_core.projects.api": "_path", "agentic_core.api.marketplace": "_listing_path"}


def _model_file(rec: Any) -> Optional[pathlib.Path]:
    mod = type(rec).__module__
    rid = getattr(rec, "id", None)
    if isinstance(rec, dict) or mod not in _MODEL_FILES or not isinstance(rid, str) or not _SAFE_ID.match(rid):
        return None
    try:
        import importlib
        return pathlib.Path(getattr(importlib.import_module(mod), _MODEL_FILES[mod])(rid))
    except Exception:                                # noqa: BLE001 - no file to read the time from
        return None


#  W3102 review 1 - A STORE MANY PEOPLE WRITE (one file holding every person's records: the week entries, the holds,
#  the rosters, the GMP records, the fund, a change another person decides). Its file's last write is moved by ANY
#  writer, the later holder of a name included: their own entry written to the same file put the file's time after
#  their account was made, and an earlier person's record that states no time became theirs by the rule. A caller
#  passes STATED_ONLY in place of such a file: a record not yet bound is read by the time it states alone, and one that
#  states none is no one's (every writer of these stores has always stamped its time, so only a hand-made record
#  states none; it is kept, never rewritten. W3102 review 2: no path exists today for a person (an administrator, with a
#  recorded reason) to bind such a record to its real owner; FU-2424 registers that for the Owner, and until then such a
#  record is the administrator's to read only where the store gives an administrator reach (never the week entries).
class _StatedOnly:
    def __repr__(self) -> str:
        return "owner_ids.STATED_ONLY"


STATED_ONLY = _StatedOnly()


def made_at_any(rec: Any, path: Any = None) -> Any:
    """When a record was made, as the migration's rule reads it: the first time it states (MADE_KEYS); else its file's
    last write (a time it was certainly made by; a project's or a listing's own file when no path is given); else
    None. With path STATED_ONLY (a store many people write, see above): the time it states, else None."""
    for k in MADE_KEYS:
        v = _stated(rec, k)                          # review 2 of W2707 - a model's default is not a stated time
        if _iso(v):
            return v
    if path is STATED_ONLY:
        return None
    try:
        p = pathlib.Path(path) if path is not None else _model_file(rec)
        return p.stat().st_mtime if p is not None and p.is_file() else None
    except OSError:
        return None


def owned_by(rec: Any, field: str = "owner_id", path: Any = None) -> Optional[str]:
    """The account id a record of any store is owned by, or None (no account's: the administrator's only). A bound
    record by its binding; one not yet bound by the migration's rule (account_for_name over its owner field and when it
    was made), nothing written; while the stores cannot be read whole, no one's (fail closed)."""
    if rec is None:
        return None
    if is_bound(rec):
        v = _get(rec, ENTITY_ACCOUNT)
        return v if isinstance(v, str) and v else None
    made = made_at_any(rec, path)
    if made is None and path is STATED_ONLY:         # W3102 review 1 - no time stated in a shared store: no one's
        return None
    try:
        return account_for_name(_get(rec, field), made)[0]
    except Unread:
        return None


def may_reach(user: Any, rec: Any, field: str = "owner_id", path: Any = None) -> bool:
    """THE OWNER CHECK ON A RECORD OF ANY STORE (user_can_access's rule, read by the account id): with sign-in off, or
    no person on the call, True; an administrator True; anyone else only a record owned by their account's id. No
    record (None), or a record naming no owner, is the administrator's only."""
    if not _signed_in() or user is None:
        return True
    if not isinstance(user, dict):
        return False
    if admin_reach(user, rec, "record"):             # W3104 - a customer entity's record is refused a non-owner admin
        if rec is not None:                          # no record holds nobody's words
            _anothers(lambda: _caller_owns(user, rec, field, path))
        return True
    return _caller_owns(user, rec, field, path)


def _caller_owns(user: dict, rec: Any, field: str, path: Any) -> bool:
    """Whether the signed-in person on the call owns the record, by the account id. A person whose mapping carries no
    user_id and whose name no account in the users store holds is no account at all (an in-process caller's own
    mapping, never a real sign-in: a token always names its account's id): such a person owns only a record bound to
    no account that names them, as before W2707. While the users store cannot be read whole: no one (fail closed)."""
    uid = user.get("user_id")
    if not (isinstance(uid, str) and uid):
        name = user.get("username")
        try:
            held = _users().get(name) if isinstance(name, str) and name else None
        except Unread:
            return False
        if held is None:
            owner = _get(rec, field)
            return (rec is not None and not (is_bound(rec) and _get(rec, ENTITY_ACCOUNT)) and bool(owner)
                    and isinstance(name, str) and str(owner) == name)
        uid = _uid(held, name)
    b = owned_by(rec, field, path)
    return bool(b) and b == uid


def is_mine(user: Any, rec: Any, field: str = "owner_id", path: Any = None) -> bool:
    """Whether a record is this signed-in person's own (an administrator's reach is not ownership): with sign-in on, by
    the account id it is owned by; with it off, the names compared as before (the one person's install)."""
    if not isinstance(user, dict) or rec is None:
        return False
    if not _signed_in():
        name = _get(rec, field)
        return bool(name) and str(name) == str(user.get("username") or "")
    return _caller_owns(user, rec, field, path)


def may_name(user: Any, name: Any, made_at: Any = None) -> bool:
    """The same check for a record known here only by the name it carries and, where it states one, the time it was
    made (a hub record's principal, a ticket's asker, a wallet's holder, a run's attributed account)."""
    return may_reach(user, {"owner_id": name, "created_at": made_at})


#  W3102 - A NAME KEPT BESIDE THE ACCOUNT ID IT WAS GIVEN FOR: a roster keyed by name (the clinical reviewers, the
#  scholars, the QA signatories), a hold's named reviewer. The entry is the caller's only by the NAME AND THE ID: an
#  entry that carries the id (stamped at engage, or at the write) by that id, and only while the name is still that
#  account's; an entry written before W3102 (no id) by the migration's rule over the name and the time it states
#  (made_at, else its file's last write; with STATED_ONLY, the time it states alone), never the time of the request.
#  A name alone decides nothing; with sign-in off, the names compared as before (the one person's install). While the
#  stores cannot be read whole: no one (fail closed).
def entry_is_mine(user: Any, name: Any, entry: Any = None, id_key: str = "account_id", made_at: Any = None,
                  path: Any = None) -> bool:
    """Whether a name kept with (or, before W3102, without) the account id it was given for is this caller's: see the
    words above. ENTRY is the mapping that may carry ID_KEY (a roster entry, a hold); MADE_AT the time it states."""
    if not isinstance(name, str) or not name:
        return False
    if isinstance(entry, dict) and entry.get(RETURNED_NO_AUTHORITY):
        return False                                    # review 1 of G82: a returned place opens nothing (see above)
    view = {"owner_id": name, "made_at": made_at}
    if isinstance(entry, dict) and id_key in entry:
        v = entry.get(id_key)
        view[ENTITY_ACCOUNT] = str(v) if isinstance(v, (str, int)) and str(v) else None
        if not is_mine(user, view, "owner_id", path):
            return False
        return not _signed_in() or name_is_owner(name, view)
    return is_mine(user, view, "owner_id", path)


#  review 2 of W2707 - THE STORES KEYED BY THE NAME ITSELF (the workspace file, the forecast kept per composer, the
#  wallet's ledger, the agent hub's registration files): what is kept under a name is the account's that held the name
#  when it was made, by the migration's rule, never simply the name's holder now. An account given a name removed before
#  the names' history was kept (W1711) read, wrote over and spent what the earlier person kept under it. Their own key
#  in such a store is the name itself while nothing is kept under it, or what is kept is theirs; else the name with a
#  digest of their account's id beside it (ACCT_KEY), so the earlier person's is neither answered to them nor written
#  over, and is kept (never deleted, never moved).
ACCT_KEY = ".acct-"


def acct_key(uid: Any) -> str:
    """The part of a key a store keyed by name adds for an account whose name's key is an earlier account's: a digest of
    its id (no id is written into a key)."""
    import hashlib
    return ACCT_KEY + hashlib.sha256(str(uid).encode("utf-8")).hexdigest()[:16]


def name_keyed_suffix(name: Any, uid: Any, kept: Any, made_at: Any = None) -> str:
    """The suffix of account `uid`'s own key under `name` in a store keyed by name: "" (the name itself) when nothing is
    kept under the name (kept falsy) or what is kept was made by this account by the migration's rule over the name and
    made_at (bound records by their binding); else acct_key(uid). With no account id (sign-in off, an in-process
    caller): "", as before. Unread propagates: the caller refuses (503), never guesses."""
    if not (isinstance(uid, str) and uid) or not kept:
        return ""
    if isinstance(kept, dict) and ENTITY_ACCOUNT in kept:
        return "" if kept.get(ENTITY_ACCOUNT) == uid else acct_key(uid)
    return "" if account_for_name(name, made_at)[0] == uid else acct_key(uid)


def binding(name: Any, user: Any = None) -> dict:
    """The three keys a NEW record owned under `name` carries, as its writer stamps it: with sign-in on and the
    signed-in account its owner, that account's id; else the migration's rule over the name (the account holding it
    now); {} while the stores cannot be read whole (the record is then read by the rule until it is bound)."""
    if _signed_in() and isinstance(user, dict) and user.get("username") == name:
        uid = account_id_of(user)
        if uid:
            return {ENTITY_ACCOUNT: uid, ENTITY_BASIS: MADE_BY, ENTITY_BOUND_AT: _stamp()}
    try:
        uid, why = account_for_name(name, None)
    except Unread:
        return {}
    return {ENTITY_ACCOUNT: uid, ENTITY_BASIS: why, ENTITY_BOUND_AT: _stamp()}


def stamp(record: Any, field: str = "owner_id", user: Any = None) -> Any:
    """A new mapping record with its binding (see binding); a record already bound is returned as it is."""
    if isinstance(record, dict) and ENTITY_ACCOUNT not in record:
        record.update(binding(record.get(field), user))
    return record


def bind_model(obj: Any, field: str = "owner_id", user: Any = None) -> Any:
    """The same for a model record (a project, a listing): its three fields set unless it is bound already."""
    if obj is not None and not is_bound(obj):
        for k, v in binding(getattr(obj, field, None), user).items():
            setattr(obj, k, v)
    return obj


def carried_keys(rec: Any) -> dict:
    """The binding a record made from another carries (a run of a design): that record's three keys, when it is bound
    ({} when it is not: the new record is then read by the rule over its own owner name and time)."""
    return {k: rec.get(k) for k in KEYS} if isinstance(rec, dict) and ENTITY_ACCOUNT in rec else {}


def keys_of(obj: Any) -> dict:
    """The binding a model record carries, as its writer adds it to the file it writes ({} while it is unbound)."""
    return {k: getattr(obj, k, None) for k in KEYS} if is_bound(obj) else {}


class Gone(RuntimeError):
    """The record was erased or deleted after it was read, so what was read of it is not written back."""


def as_it_stands(path: Any, record: dict, field: str = "owner_id", kept: bool = False) -> dict:
    """RECORD with the owner its file gives now (FU-3826): a run that read it before a give-back does not write the old account
    back. Called with the lock given_back_stores takes on the store's folder; a file that cannot be read is not written over.
    KEPT: the record was read from its file. One that has none since, or whose maker an erasure has taken out since, is refused
    (Gone), whoever is writing it: a buyer or an administrator does not bring an erased person's record back."""
    p = pathlib.Path(path)
    now = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    if kept and (now is None or isinstance(now, dict) and now.get(field) == "an erased account" != record.get(field)):
        raise Gone("the record was erased or deleted after it was read, so nothing was written back")
    if isinstance(now, dict) and ENTITY_ACCOUNT in now:
        record.update({k: now.get(k) for k in (field, *KEYS)})
    return record


def _store_path(where: Any) -> Optional[pathlib.Path]:
    try:
        if isinstance(where, tuple):
            import importlib
            v = getattr(importlib.import_module(where[0]), where[1])
            return pathlib.Path(v() if callable(v) else v)
        from agentic_core.config import data_path
        return pathlib.Path(data_path()) / where          # under the data root, as its writer's data_path names it
    except Exception:                                # noqa: BLE001 - a store that cannot be found is not walked
        return None


#  the stores whose record naming no owner is the configured single-user owner's (W753; the journeys, W1736)
UNNAMED_IS_THE_SINGLE_USER_OWNERS = ("genesis_journeys",)


def _bind_rec(rec: dict, field: str, path: Any, key: str = "") -> Tuple[Optional[str], str]:
    name = rec.get(field)
    if not name and key in UNNAMED_IS_THE_SINGLE_USER_OWNERS:
        from agentic_core.config import single_user_owner
        name = single_user_owner()["owner_id"]
    return account_for_name(name, made_at_any(rec, path))


def migrate_stores(confirm: bool = False) -> dict:
    """THE ONE-TIME MIGRATION over STORES (W2707), by the entities' rule and with their care: each record that carries
    no owner_account_id is examined once and bound; nothing deleted, no owner field or other field changed; a file
    another writer changed since it was read is not written (counted; the next run binds it); a list is written whole
    under its store's lock; nothing at all while the users store or the names' history cannot be read whole. Counts
    only, per store. Review 2 of W2707: one read of the users store and the names' history for the whole walk."""
    return _walk(_migrate_stores, confirm)


def _migrate_stores(confirm: bool = False) -> dict:
    from agentic_core.config import atomic_write_json, store_lock
    out = {}
    for key, kind, where, field in STORES:
        if key == "made_files" and confirm:
            from agentic_core import made_files
            try:
                made_files.adopt()
            except (made_files.Unread, OSError) as exc:        # said; the next start, erasure or bundle tries again
                __import__("logging").getLogger(__name__).warning("the documents of an earlier version: %s", type(exc).__name__)
        said = {"examined": 0, "bound_to_an_account": 0, "administrators_only": 0, "written": 0, "not_read": 0,
                "changed_while_read": 0}
        out[key] = said
        p0 = _store_path(where)
        if p0 is None or not p0.exists():
            continue
        if kind == "dir":
            for p in sorted(p0.glob("*.json")):
                try:
                    raw = p.read_bytes()
                    rec = json.loads(raw.decode("utf-8"))
                except (OSError, ValueError):
                    said["not_read"] += 1
                    continue
                if not isinstance(rec, dict):
                    said["not_read"] += 1
                    continue
                if ENTITY_ACCOUNT in rec:
                    continue
                said["examined"] += 1
                uid, why = _bind_rec(rec, field, p, key)
                said["bound_to_an_account" if uid else "administrators_only"] += 1
                if confirm:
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
            continue
        with store_lock(p0):
            try:
                raw = p0.read_bytes()
                rows = json.loads(raw.decode("utf-8"))
            except (OSError, ValueError):
                said["not_read"] += 1
                continue
            if not isinstance(rows, list):
                said["not_read"] += 1
                continue
            n = 0
            for rec in rows:
                if not isinstance(rec, dict) or ENTITY_ACCOUNT in rec:
                    continue
                said["examined"] += 1
                uid, why = _bind_rec(rec, field, p0, key)
                said["bound_to_an_account" if uid else "administrators_only"] += 1
                rec[ENTITY_ACCOUNT], rec[ENTITY_BASIS], rec[ENTITY_BOUND_AT] = uid, why, _stamp()
                n += 1
            if confirm and n:
                try:
                    same = p0.read_bytes() == raw
                except OSError:
                    same = False
                if not same:
                    said["changed_while_read"] += n
                    continue
                atomic_write_json(p0, rows)
                said["written"] += n
    return out


def given_back_stores(old_id: Any, new_id: Any) -> int:
    """The give-back over STORES: every record bound to the removed account's id moves to the returning person's new
    account. Returns how many were moved."""
    from agentic_core.config import atomic_write_json, read_text_steady, store_lock
    if not (isinstance(old_id, str) and old_id and isinstance(new_id, str) and new_id) or old_id == new_id:
        return 0
    moved = 0
    for key, kind, where, field in STORES:
        p0 = _store_path(where)
        if key == "made_files":                       # G186 step 4 - after any adoption that read the project before it moved
            from agentic_core import made_files
            with made_files.lock():
                pass
        if p0 is None or not p0.exists():
            continue
        if kind == "dir":
            with store_lock(p0):                     # FU-3826 - no writer's old copy lands between the read and the write
                for p in sorted(p0.glob("*.json")):
                    try:
                        rec = json.loads(read_text_steady(p))
                    except (OSError, ValueError):
                        continue
                    if isinstance(rec, dict) and rec.get(ENTITY_ACCOUNT) == old_id:
                        rec[ENTITY_ACCOUNT], rec[ENTITY_BASIS], rec[ENTITY_BOUND_AT] = new_id, GIVEN_BACK, _stamp()
                        atomic_write_json(p, rec)
                        moved += 1
            continue
        with store_lock(p0):
            try:
                rows = json.loads(read_text_steady(p0))
            except (OSError, ValueError):
                continue
            if not isinstance(rows, list):
                continue
            n = 0
            for rec in rows:
                if isinstance(rec, dict) and rec.get(ENTITY_ACCOUNT) == old_id:
                    rec[ENTITY_ACCOUNT], rec[ENTITY_BASIS], rec[ENTITY_BOUND_AT] = new_id, GIVEN_BACK, _stamp()
                    n += 1
            if n:
                atomic_write_json(p0, rows)
                moved += n
    return moved + _given_back_names_kept_with_ids(old_id, new_id)


#  W3102 review 1 - THE IDS W3102 KEEPS BESIDE A NAME COME BACK WITH THE NAME. W3102 stamped the account id on a week
#  entry, a GMP record, an allocation and its request, a change, a hold's named reviewer and the entries of the
#  clinical and scholars' rosters, and reads them by that id alone; the give-back (W1711) gives the returning person a
#  NEW account id, and moved none of them, so the very person the name was given back to lost their own week notes,
#  their requests and changes, their place on a roster and the holds named for them, which they had read by the name
#  before W3102. Each of these keys equal to the removed account's id moves to the new one (a binding's basis and time
#  with it), under each store's own lock; nothing else in the file is changed, nothing is deleted.
def _w3102_kept_ids() -> list:
    """[(path or folder, "file" | "dir", the keys holding an account id)] of the stores W3102 stamps (see above)."""
    import importlib

    def at(mod, attr, *args):
        try:
            v = getattr(importlib.import_module(mod), attr)
            return pathlib.Path(v(*args) if callable(v) else v)
        except Exception:                            # noqa: BLE001 - a store that cannot be found is not walked
            return None
    return [(at("agentic_core.api.wellbeing", "_store_path"), "file", (ENTITY_ACCOUNT,)),
            (at("agentic_core.care.hold", "_holds_path"), "file", ("reviewer_account_id",)),   # its owner: STORES
            (at("agentic_core.care.hold", "_roster_path"), "file", ("account_id",)),
            (at("agentic_core.api.scholar_review", "_roster_path"), "file", ("account_id",)),
            (at("agentic_core.science.gmp_signoff", "_p", "records"), "file", (ENTITY_ACCOUNT,)),
            (at("agentic_core.api.capital_fund", "_FUND_STORE"), "file", (ENTITY_ACCOUNT,)),
            (at("agentic_core.api.change_control", "_CCA_STORE"), "dir", (ENTITY_ACCOUNT,))]


def _move_ids(doc: Any, keys: tuple, old_id: str, new_id: str) -> int:
    n = 0
    if isinstance(doc, dict):
        for k in keys:
            if doc.get(k) == old_id:
                doc[k] = new_id
                if k == ENTITY_ACCOUNT:
                    doc[ENTITY_BASIS], doc[ENTITY_BOUND_AT] = GIVEN_BACK, _stamp()
                n += 1
        for v in doc.values():
            n += _move_ids(v, keys, old_id, new_id)
    elif isinstance(doc, list):
        for v in doc:
            n += _move_ids(v, keys, old_id, new_id)
    return n


def _given_back_names_kept_with_ids(old_id: str, new_id: str) -> int:
    from agentic_core.config import atomic_write_json, read_text_steady, store_lock
    moved = 0
    for where, kind, keys in _w3102_kept_ids():
        if where is None or not where.exists():
            continue
        for p in (sorted(where.glob("*.json")) if kind == "dir" else [where]):
            with store_lock(p):
                try:
                    doc = json.loads(read_text_steady(p))
                except (OSError, ValueError):
                    continue                         # not read whole: never written over
                n = _move_ids(doc, keys, old_id, new_id)
                if n:
                    atomic_write_json(p, doc)
                    moved += n
    return moved


def person_id(name: Any, acct: Any = None) -> Optional[str]:
    """The id the erasure finds a person's records by: their account's (or the removed entry's) id; for a call that
    hands no account, the id the users store holds for the name now, else the names' history's removed entry; None
    when neither is read."""
    uid = acct.get("user_id") if isinstance(acct, dict) else None
    if isinstance(uid, str) and uid:
        return uid
    try:
        held = _users().get(name)
    except Unread:
        return None
    if isinstance(held, dict):
        return _uid(held, name)
    try:
        from agentic_core.auth import names
        return _uid(names.removed_record(name))
    except Exception:                                # noqa: BLE001 - the history not read: no id
        return None


def records_of(uid: Any) -> dict:
    """W2707 - how many records of each store in STORES a person's account id owns (the erasure's report: by the id,
    never the name). Counts only. Review 2 of W2707: one read of the users store and the names' history."""
    return _walk(_records_of, uid)


def _records_of(uid: Any) -> dict:
    out = {}
    if not isinstance(uid, str) or not uid:
        return out
    for key, kind, where, field in STORES:
        p0 = _store_path(where)
        if p0 is None or not p0.exists():
            continue
        n = 0
        files = sorted(p0.glob("*.json")) if kind == "dir" else [p0]
        for p in files:
            try:
                doc = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            for rec in ([doc] if kind == "dir" else doc if isinstance(doc, list) else []):
                if isinstance(rec, dict) and owned_by(rec, field, p) == uid:
                    n += 1
        if n:
            out[key] = n
    return out


# ═══ W3104 (merged round G08, BM-03; P16.4, P16.33) - A PLATFORM ADMINISTRATOR DOES NOT REACH A CUSTOMER ENTITY'S
#  RECORDS, AND THE ONE HELPER EVERY ADMINISTRATOR TEST ON AN ENTITY'S RECORD CALLS ═════════════════════════════════════
#  admin_reach(user, entity, kind, op) is the administrator's branch of may, may_reach, may_record and
#  core.user_can_access, and of every site docs/ADMIN_CENSUS.json classes entity_record (scripts/admin_census.py walks
#  the tree: a new administrator test that names no class fails its check). It answers the ADMINISTRATOR'S branch only:
#  False for anyone who is not an administrator, so each caller keeps its own owner check after it.
#    * a record that resolves to no customer entity: what the role test answered (True for an administrator), so every
#      answer on a record that is not a customer's is byte-identical to before;
#    * a CUSTOMER ENTITY's record (customer_entity_of: an entity a migration mandate was made for, or one born
#      customer_business: true): True only for the entity's owner by account id, a member holding a seat in it (R02),
#      or the grantee of a CURRENT grant of P16.33 (auth/access_grants.py reach(): read at this call, never cached;
#      a break-glass grant reaches a read only; every access appended to the access log, ids only). Else False, so the
#      route answers exactly as for another person's record (its own 404).
#  With sign-in off nothing changes: the callers answer True before reaching here (there is one person, and no real
#  customer record can exist, P16.2).
CUSTOMER_FIELDS = ("vsb_id", "entity_id", "concerns_entity", "customer_entity", "entity")
#  THE STORES A MIGRATION WRITES INTO (BM-11) AND W2707'S STORES, EACH WITH THE FIELD THAT NAMES ITS ENTITY. The org
#  stores (R02 seats, R03 channels and messages, R04 meetings) are kept per entity (their path's vsb_id) and already
#  answer an administrator only through a seat (agentic_core/org/membership.py); they are listed so the resolver and the
#  guard cover them too. The fields a record does not carry yet (projects, people) are the fields BM-11 writes.
CUSTOMER_STORES = {
    "vsb_entities": "vsb_id",
    "people seats (R02)": "vsb_id",
    "org channels (R03)": "vsb_id",
    "org messages (R03)": "vsb_id",
    "org meetings (R04)": "vsb_id",
    "knowledge (R05)": "vsb_id",
    "people": "vsb_id",
    "migration mandates": "vsb_id",
    "projects": "vsb_id",
    "marketplace": "vsb_id",
    "genesis_journeys": "vsb_id",
    "digital_twins": "vsb_id",
    "deliverables.json": "vsb_id",
    "forge_runs.json": "vsb_id",
    "feedback.json": "vsb_id",
    "federation_twins.json": "vsb_id",
    "resource_compositions.json": "vsb_id",
    "composition_runs.json": "vsb_id",
    "assembly_specifications.json": "vsb_id",
    "swarm_cascades.json": "vsb_id",
    "agreements.json": "concerns_entity",
    "agreement_parties.json": "concerns_entity",
    "assets.json": "concerns_entity",
    "care/holds.json": "vsb_id",
    "made_files": "vsb_id",
    "proposals": "vsb_id",
    "journey_artefacts": "established_vsb",
}
_VSB = re.compile(r"^vsb-[0-9a-f]{10}\Z")
READ_METHODS = ("GET", "HEAD", "OPTIONS")
_REQUEST = contextvars.ContextVar("w3104_request", default=None)


def _request_var():
    return _REQUEST


def note_request(method: Any, via_key: bool = False) -> None:
    """Noted where the account is resolved (core.get_current_user): this request's method and whether an issued key
    (not a person's signed-in session) authenticated it. A request runs in its own task, whose context starts empty."""
    _request_var().set({"method": str(method or "").upper(), "via_key": bool(via_key), "logged": set()})


def request_op() -> str:
    """"read" for a GET, HEAD or OPTIONS request; "write" for any other, and for a call with no request (fail closed:
    a break-glass grant then reaches nothing)."""
    r = _request_var().get()
    return "read" if isinstance(r, dict) and r.get("method") in READ_METHODS else "write"


def request_via_key() -> bool:
    r = _request_var().get()
    return bool(isinstance(r, dict) and r.get("via_key"))


def request_logged() -> set:
    """The (grant, entity, kind) this request has logged already, so one access is one log line."""
    r = _request_var().get()
    return r["logged"] if isinstance(r, dict) else set()


MACHINE_NAMES = ("biobus", "cca", "cca_ai", "cca_ai_model_marker", "system", "single-user-mode", "ops.approvals",
                 "mcp", "mcp_client", "loop", "model", "ai")
NOT_PERSON_KINDS = ("loop_principal", "service", "mcp_client", "agent",
                    "entity_service", "ivva_service")          # G111 - an entity's and the ivva service identities
PERSON_ONLY = ("refused: this is a person's act, made by a signed-in person at their own session (never a model, a "
               "loop principal, the biobus, an MCP client or an issued key)")


def person_refusal(user: Any) -> Optional[str]:
    """None when the caller is a person who may make a person's act (a mandate, a consent, a break-glass, a review);
    else the fixed sentence. With sign-in off there is one person, the Owner (None)."""
    from agentic_core.auth import entity_service as _es111
    if _es111.refusal(user):                             # G111 - never a service identity, nor a job run as one
        return PERSON_ONLY
    if not _signed_in():
        return None
    from agentic_core.auth import loop_principals
    if not isinstance(user, dict) or not account_id_of(user):
        return PERSON_ONLY
    name = str(user.get("username") or "")
    if (loop_principals.is_loop_principal(user) or user.get("role") == loop_principals.LOOP_ROLE
            or loop_principals.acting() is not None or name.lower() in MACHINE_NAMES
            or user.get("account_kind") in NOT_PERSON_KINDS or request_via_key()):
        return PERSON_ONLY
    return None


def is_customer_entity(vsb_id: Any) -> bool:
    """Whether this entity is a customer business: a migration mandate was made for it (data/migrations/
    customer_entities.json, appended, never removed) or its record says customer_business: true. Read at every call.
    A list that cannot be read whole is read as naming every entity (fail closed: an administrator is refused)."""
    if not isinstance(vsb_id, str) or not _VSB.match(vsb_id):
        return False
    from agentic_core.config import StoreUnavailable, read_json_strict
    from agentic_core.migration.mandate import customer_entities_path
    p = customer_entities_path()
    try:
        rows = read_json_strict(p, list, expect=list) if p.exists() else []
    except (StoreUnavailable, OSError):
        return True
    if any(isinstance(r, dict) and r.get("vsb_id") == vsb_id for r in rows):
        return True
    from agentic_core.org.membership import entity_record
    rec = entity_record(vsb_id)
    return isinstance(rec, dict) and rec.get("customer_business") is True


def customer_entity_of(rec: Any, store: Optional[str] = None) -> Optional[str]:
    """The customer entity a record belongs to, or None: an entity id given as such, or the record's entity field
    (CUSTOMER_STORES names each store's; with no store named, every field the table names is read)."""
    if isinstance(rec, str):
        return rec if is_customer_entity(rec) else None
    if rec is None:
        return None
    fields = (CUSTOMER_STORES[store],) if store in CUSTOMER_STORES else CUSTOMER_FIELDS
    for f in fields:
        v = _get(rec, f)
        if isinstance(v, dict):                          # a mandate's target, {"kind", "vsb_id"}
            v = v.get("vsb_id")
        if isinstance(v, str) and is_customer_entity(v):
            return v
    #  review 2 of G08 (FU-2644) - and an entity id held anywhere else in the record (an invoice's issuer_vsb or
    #  payer_vsb, a ledger row's from_vsb, an allocation's project_id, an event's data): the first customer entity named
    for v in named_entity_ids(rec):
        if is_customer_entity(v):
            return v
    return None


def admin_reach(user: Any, entity: Any = None, kind: str = "record", op: Optional[str] = None,
                log_denied: bool = True) -> bool:
    """THE ONE HELPER (see above). Never caches: every answer is read at the call. log_denied=False is a listing's
    (listed below): a row a listing leaves out is not an attempt on that record, so no denied line is written."""
    if not (isinstance(user, dict) and user.get("role") == "admin"):
        return False
    if not _signed_in():
        return True
    vid = customer_entity_of(entity)
    if vid is None:
        return True
    #  review 1 of G08 - a record naming more than one customer entity (an agreement concerning one business and kept by
    #  another, say) is reached only when the administrator reaches EVERY one it names: a grant on one business never
    #  opens another's record
    return all(_admin_reaches_one(user, v, kind, op, log_denied) for v in customer_entities_of(entity, vid))


def customer_entities_of(rec: Any, first: Optional[str] = None) -> List[str]:
    """Every customer entity a record names (each field CUSTOMER_FIELDS names, then every entity id held anywhere in
    it: review 2 of G08), the first found first."""
    out = [first] if first else []
    if isinstance(rec, dict):
        for f in CUSTOMER_FIELDS:
            v = _get(rec, f)
            if isinstance(v, dict):
                v = v.get("vsb_id")
            if isinstance(v, str) and v not in out and is_customer_entity(v):
                out.append(v)
    if not isinstance(rec, str):
        for v in named_entity_ids(rec):
            if v not in out and is_customer_entity(v):
                out.append(v)
    return out


#  ═══ REVIEW 2 OF G08 (FU-2644; the Owner's ruling: an administrator's access to a customer business's records needs
#  a grant) - EVERY LISTING, SEARCH, EXPORT, COUNT AND AGGREGATE. A listing that answers an administrator "every row"
#  (user_can_access(user, None), may_record(user, None) and their spellings, or an administrator-only route) passes its
#  rows through listed() / listed_rows() BEFORE it lists, counts or sums them. A row naming a customer entity (by a
#  field CUSTOMER_FIELDS names, or an entity id held anywhere in it) is kept only for a caller who reaches EVERY customer
#  entity it names: its owner by account id, a member through a seat, or an administrator holding a CURRENT grant (read
#  at the call; the access logged, one line per request, grant and entity; a row left out writes no denied line). Any
#  other row is answered as before, so the Owner's platform-level records, platform health and aggregates that hold no
#  customer row are unchanged. The rows left out are never counted, named or said to exist. With sign-in off nothing
#  changes (there is one person and no real customer record, P16.2). scripts/admin_census.py classes every "everyone"
#  call and every administrator-only route; a listing classed listing_filtered must call listed or listed_rows.
_VSB_IN = re.compile(r"(?<![0-9A-Za-z_-])vsb-[0-9a-f]{10}(?![0-9A-Za-z_])")
_SCAN_DEPTH = 8
_SCAN_NODES = 20000


def named_entity_ids(rec: Any) -> List[str]:
    """Every entity id ("vsb-" and ten hex digits) a record holds anywhere: a value, a key, or inside a string (an event's
    label, a path, a memo). Read from a mapping, a list or a model (its model_dump); bounded, and a record too large to
    read whole is read as far as the bound (the ids found so far)."""
    out: List[str] = []
    seen = [0]

    def walk(x: Any, depth: int) -> None:
        if seen[0] > _SCAN_NODES or depth > _SCAN_DEPTH:
            return
        seen[0] += 1
        if isinstance(x, str):
            if "vsb-" in x:
                for m in _VSB_IN.findall(x):
                    if m not in out:
                        out.append(m)
            return
        if isinstance(x, dict):
            for k, v in x.items():
                walk(k, depth + 1)
                walk(v, depth + 1)
            return
        if isinstance(x, (list, tuple, set, frozenset)):
            for v in x:
                walk(v, depth + 1)
            return
        dump = getattr(x, "model_dump", None) or getattr(x, "dict", None)
        if callable(dump) and not isinstance(x, type):
            try:
                walk(dump(), depth + 1)
            except Exception:                            # noqa: BLE001 - a model not dumped: its fields below
                pass
            return
        if x is not None and not isinstance(x, (int, float, bool, bytes)):
            for f in CUSTOMER_FIELDS:
                walk(getattr(x, f, None), depth + 1)
    walk(rec, 0)
    return out



def customers_exist() -> bool:
    """Whether any customer business is recorded: the mandate list holds a row, or cannot be read whole (fail closed),
    or an entity record says customer_business: true. A listing may read as before while this is False."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    from agentic_core.migration.mandate import customer_entities_path
    p = customer_entities_path()
    try:
        if p.exists() and read_json_strict(p, list, expect=list):
            return True
    except (StoreUnavailable, OSError):
        return True
    try:
        from agentic_core.api.vsb import _VSB_STORE
        for f in (_VSB_STORE.glob("*.json") if _VSB_STORE.exists() else []):
            try:
                if '"customer_business": true' in f.read_text(encoding="utf-8").replace('"customer_business":true',
                                                                                         '"customer_business": true'):
                    return True
            except OSError:
                return True
    except Exception:                                    # noqa: BLE001 - not known: read as existing
        return True
    return False


def _reaches_customer(user: Any, vid: str) -> bool:
    """Whether this caller reaches this customer entity's records: an administrator through admin_reach (owner, seat or
    a current grant, logged; nothing logged when refused), anyone else as its owner by account id or a member."""
    if admin_reach(user, vid, "record", log_denied=False):
        return True
    if not isinstance(user, dict):
        return False
    from agentic_core.org.membership import entity_record, is_member
    ent = entity_record(vid)
    if ent is None:
        return False
    if is_owner(user, ent):
        return True
    try:
        return bool(is_member(user, vid))
    except Exception:                                    # noqa: BLE001 - a membership not read is no membership
        return False


def listed(user: Any, row: Any, _memo: Optional[dict] = None) -> bool:
    """Whether a listing, count or aggregate holds this row for this caller (see above). True for every row that names
    no customer entity; with sign-in off, True."""
    if not _signed_in():
        return True
    memo = {} if _memo is None else _memo
    for vid in ([row] if isinstance(row, str) and _VSB.match(row) else named_entity_ids(row)):
        if vid not in memo:
            memo[vid] = (not is_customer_entity(vid)) or _reaches_customer(user, vid)
        if not memo[vid]:
            return False
    return True


def listed_rows(user: Any, rows: Any) -> list:
    """The rows a listing holds for this caller, in their order (listed, each entity decided once per call)."""
    if rows is None:
        return []
    if not _signed_in():
        return list(rows)
    memo: dict = {}
    return [r for r in rows if listed(user, r, memo)]


def _admin_reaches_one(user: Any, vid: str, kind: str, op: Optional[str], log_denied: bool = True) -> bool:
    from agentic_core.org.membership import entity_record, is_member
    ent = entity_record(vid)
    if ent is not None and is_owner(user, ent):
        return True
    try:
        if ent is not None and is_member(user, vid):
            return True
    except Exception:                                    # noqa: BLE001 - a membership not read is no membership
        pass
    from agentic_core.auth import access_grants
    return access_grants.reach(user, vid, kind, op or request_op(), log_denied=log_denied)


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
