"""W1711 (FU-1891, FU-1991, P4.1) - THE NAMES' HISTORY, kept beside the users store and never inside it.

A person's records in the platform's other stores are owned by their account's name (request_owner_id stamps it), and
remove_account takes the account out of users.json without an erasure. Two things were lost with it: that the name was
a person's, so an account given it later was shown that person's records (FU-1891), and that the name was a
reviewer's, so a reviewer's records outside the entity and feedback stores could no longer be told apart (FU-1991;
is_reviewer reads the users store, which the removal takes away). This store keeps both, by the name's own key (its
blanks collapsed and its case folded, the key _reserved_name_refusal compares by):

  removed    key -> {"user_id": the account id it held, "at": when it was removed}
  reviewers  key -> {"user_id": the account id, "since": when the reviewer account was made, or first seen}

It is a file of its own (names_history.json beside users.json): login, refresh, list_users, the API-key lookup,
set_password and remove_account read users.json, and each would have to skip a record kept inside it. It is read
whole (read_json_strict) and written whole (atomic_write_json) under its own store_lock; one that exists and cannot be
read whole refuses every route that reads it (503, nothing created) and is never read as empty or written over. The
first time it is made it takes in every reviewer the users store already holds (read whole), so a reviewer made before
it is told apart too. A removed name is refused to anyone else (core._reserved_name_refusal) until an administrator
gives it back to the same person (the register route's returning_person), which takes it off the list in the same
write; the person's earlier records come back with the name.
"""
from __future__ import annotations

import pathlib
import re
import time

from fastapi import HTTPException

HISTORY_UNREAD = ("The names' history (beside the users store) could not be read whole, so nothing was created: it "
                  "is kept as it is, for an administrator to restore on the machine.")
REMOVED_REFUSED = ("That name was an account's that was removed, and the person's records are still kept under it, "
                   "so it is given to no one else: only an administrator can give it back, to the person who held it. "
                   "Nothing was created.")
GIVEN_BACK = ("The name is given back to the person who held it: their earlier records, kept under the name, are "
              "theirs again with it.")


def key(name) -> str:
    return " ".join(str(name or "").split()).casefold()


def one_file(name) -> str:
    """The name as a disk that does not tell capitals apart reads it (Windows; macOS, which also composes accents)."""
    import unicodedata
    return key(unicodedata.normalize("NFC", key(name)).upper())


TWIN_REFUSED = ("An account already holds this name written another way (in capitals, blanks or accents). Some records are kept in a file "
                "named after the account, and on Windows the two would share one, so one person would be shown the other's: choose another "
                "name. Nothing was created.")
TWIN_HELD = ("Another account's name differs from this one only in capitals, blanks or accents. On a Windows or macOS machine the two "
             "share the files kept under a name, their practice records among them, so each may be shown the other's. Both are kept. "
             "One of them can be removed on the machine (python -m agentic_core.auth.remove_account NAME) and that person made an account "
             "under another name; on Windows or macOS that also removes the files the two share, so let both people download their own "
             "file first.")


def twin(users, name) -> "str | None":
    """The name of another account that is NAME to such a disk, or None. Every route that makes an account asks it."""
    want = one_file(name)
    return next((str(k) for k in users if str(k) != str(name) and one_file(k) == want), None)


#  The review of G186 on Windows - A NAME THAT IS ITSELF A KEY MADE FROM ANOTHER'S. A name that is no safe file name (an email
#  address) keeps its practice under "u-" and 24 digits of its hash (religious_domain/api.py learner_key_for), and an account given
#  a removed name keeps its own under that name and ".acct-" and 16 digits (owner_ids.acct_key). Both may be typed as a name, and the
#  first is worked out from the address alone: whoever held it read and wrote that person's Quran practice, on any system.
_A_KEY = re.compile(r"u-[0-9a-f]{24}|.*\.acct-[0-9a-f]{16}", re.DOTALL)
A_KEY_REFUSED = ("That name has the form of the keys the platform keeps other people's records under, so an account under it could be "
                 "shown another person's: choose another name. Nothing was created.")


def is_a_key(name) -> bool:
    return bool(_A_KEY.fullmatch(key(name)))


def path() -> pathlib.Path:
    from agentic_core.auth import core
    return pathlib.Path(core._USER_STORE).with_name("names_history.json")


def _stamp() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def read():
    """The history read whole; None when it does not exist yet; 503 when it exists and cannot be read whole."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        held = read_json_strict(path(), None, expect=dict)
    except StoreUnavailable:
        raise HTTPException(status_code=503, detail=HISTORY_UNREAD) from None
    if held is None:
        return None
    for part in ("removed", "reviewers"):
        if not isinstance(held.get(part, {}), dict):
            raise HTTPException(status_code=503, detail=HISTORY_UNREAD)
        held.setdefault(part, {})
    return held


def _first(users=None) -> dict:
    """The history as it is first made: every reviewer the users store holds now (read whole) taken in."""
    from agentic_core.auth import core
    if users is None:
        users = core._load_users_strict()
    made = {"removed": {}, "reviewers": {}, "made_at": _stamp(),
            "made_basis": "every reviewer the users store held when this history was first made was taken in"}
    for name, acct in users.items():
        if isinstance(acct, dict) and acct.get("role") == core.REVIEWER_ROLE:
            made["reviewers"][key(name)] = {"user_id": acct.get("user_id"), "since": acct.get("created_at") or _stamp()}
    return made


def change(mutate, users=None) -> dict:
    """Read whole under the history's own lock, change, and write whole. `users`, the users store as the caller read it
    whole, is what a history made now takes its reviewers from."""
    from agentic_core.config import atomic_write_json, store_lock
    p = path()
    with store_lock(p):
        held = read()
        if held is None:
            held = _first(users)
        mutate(held)
        p.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(p, held)
    return held


def ensure(users=None) -> None:
    """Make the history now, when it does not exist yet (taking in the users store's reviewers)."""
    if path().exists():
        read()
        return
    change(lambda h: None, users)


def removed_record(name):
    """The removed list's entry for this name, or None (503 when the history cannot be read whole)."""
    held = read()
    return (held or {}).get("removed", {}).get(key(name))


def returned_record(name):
    """The give-back kept for this name (W1711 fix): {"user_id" the account it was given back to, "from" the removed
    account's id, "removed_at" when that account was removed, "at"}, or None (503 when the history cannot be read
    whole)."""
    held = read()
    rec = (held or {}).get("returned", {})
    return rec.get(key(name)) if isinstance(rec, dict) else None


def record_removed(name, user_id) -> None:
    def put(h):
        h["removed"][key(name)] = {"user_id": user_id, "at": _stamp()}
    change(put)


def give_back(name) -> bool:
    """Take the name off the removed list; True when it was on it."""
    was = []

    def take(h):
        was.append(h["removed"].pop(key(name), None) is not None)
    change(take)
    return bool(was and was[0])


def record_reviewer(name, user_id, users=None) -> None:
    def put(h):
        h["reviewers"].setdefault(key(name), {"user_id": user_id, "since": _stamp()})
    change(put, users)


def is_reviewer_name(name) -> bool:
    """Whether the history holds this name as a reviewer's (False when the history does not exist yet)."""
    held = read()
    return bool(held) and key(name) in held.get("reviewers", {})


def after_register(name, user_id, role, returning: bool, users=None) -> bool:
    """One write after an administrator's register: the name given back when the account is for the person returning
    (taken off the removed list), and the name kept as a reviewer's when the account is one. True when given back."""
    from agentic_core.auth import core
    given = []
    if not returning and role != core.REVIEWER_ROLE:
        return False

    def put(h):
        gone = h["removed"].pop(key(name), None) if returning else None
        given.append(gone is not None)
        if gone is not None:
            #  W1711 fix - the give-back is kept: the records kept UNDER THE NAME (the workspace file, the forecast per
            #  composer, the wallet's ledger, the hub's files) carry no account id, so they are read by the time rule,
            #  and the returning account, made after them, is not their maker by its own created_at. The account they
            #  were given back to, and up to when the removed account made them, is what lets the rule answer them.
            h.setdefault("returned", {})[key(name)] = {
                "user_id": user_id, "from": gone.get("user_id") if isinstance(gone, dict) else None,
                "removed_at": gone.get("at") if isinstance(gone, dict) else None, "at": _stamp()}
        if role == core.REVIEWER_ROLE:
            h["reviewers"].setdefault(key(name), {"user_id": user_id, "since": _stamp()})
    change(put, users)
    return bool(given and given[0])
