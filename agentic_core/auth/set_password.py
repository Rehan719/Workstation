"""Set an account's sign-in password on the machine that holds the users store (W1191, P4.5).

The release machine's first account, admin, is made with a random password no one is told (core.py,
_create_default_admin). The Owner sets its password once, over SSH on the machine, inside the platform's
container:

    sudo docker exec -it workstation python -m agentic_core.auth.set_password admin

The password is read twice without being shown (getpass), and refused when the two differ or it is shorter than
MIN_LENGTH characters; a password given on the command line is refused too, before anything is read. Only its hash
is stored, in the users store on the data disk, under the store's own lock, and the account is marked as set by the
Owner, so the login no longer takes ADMIN_PASSWORD for it. The password is never printed, logged, written to a file
of its own or put in an environment variable. An account the store does not hold is refused (accounts are made by
the platform, not here), and so is a store that is not there or cannot be read whole: the store is read strictly
BEFORE agentic_core.auth.core is imported, because importing it makes the first account from a tolerant read, and
would replace a store it could not read with one holding only the admin. Nothing is ever written over a store that
was not read whole, or over one another user owns: written by the command's user, it would become one the
platform could no longer read (W1198).

Setting the password ends every sign-in the account held, in the same write (W1503, FU-1897): every token issued
before it, access and refresh, is refused from its next request, so whoever was signed in signs in again.

An account an invitation made (W1671, agentic_core/auth/invite.py) has its set-password link retired in the same write
too, so the link can never set the password again.
"""
from __future__ import annotations

import getpass
import os
import pathlib
import sys
import time

MIN_LENGTH = 12
SET_BY_OWNER = "owner-set"


class _Said(str):
    """A reason that already says nothing was changed, with what to do after it: _refuse prints it as it is."""


def _owner(store):
    """The uid that owns the store, or None when it cannot be looked at (stat needs no read permission)."""
    try:
        return pathlib.Path(store).stat().st_uid
    except OSError:
        return None


def _refuse(why: str) -> int:
    said = why if isinstance(why, _Said) else f"{why}, so nothing was changed"
    print(f"refused: {said}", file=sys.stderr)
    return 1


def _account(store, username: str):
    """The store read whole and the account in it, or None and why not: a store that cannot be read is never
    taken as empty, and one that is not there is never taken as new."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        users = read_json_strict(store, None, dict)
    except StoreUnavailable as exc:
        if os.name == "posix" and isinstance(exc.__cause__, PermissionError):     # W1198: not a lock on Linux
            owner = _owner(store)
            if owner is None:                       # the store could not even be looked at: the plain words
                return None, None, _Said("the command's user may not read the users store (permission denied), so "
                                         "nothing was changed: run it as the platform's user, as docker exec does by "
                                         "default")
            return None, None, _Said(f"the users store could not be read whole: it belongs to uid {owner} and the "
                                     f"command runs as uid {os.geteuid()}, which may not read it (permission denied), "
                                     "so nothing was changed: run it as the platform's user, as docker exec does by "
                                     "default; if it ran so, the store is not the platform's own: restore the data "
                                     "disk (step 9)")
        return None, None, f"the users store could not be read whole ({exc.problem})"
    if users is None:
        return None, None, "there is no users store on the data disk: the platform makes it at its first boot"
    owner = _owner(store) if os.name == "posix" else None
    if owner is not None and owner != os.geteuid():                                # W1198: another user's store
        return None, None, _Said(f"the users store belongs to uid {owner}, not to the command's uid {os.geteuid()}, so "
                                 "nothing was changed: run it as the platform's user, as docker exec does by default; "
                                 "if it ran so, the store is not the platform's own: restore the data disk (step 9)")
    if username in users and not isinstance(users[username], dict):
        return None, None, f"the users store's entry for {username!r} is not an account"
    if not isinstance(users.get(username), dict):
        return None, None, f"the users store holds no account named {username!r}"
    return users, users[username], None


def _retire_link(acct: dict) -> None:
    """W1671 - an invited account's set-password link is retired when its password is set here, and the account is no
    longer one waiting for its password."""
    from agentic_core.auth import invite
    acct.pop(invite.LINK_FIELD, None)
    if acct.get("status") == invite.INVITED:
        acct["status"] = invite.ACTIVE


CHILD_NO_PASSWORD = ("a child's account is never given a password: it signs in only through its guardian's device "
                     "session or a one-time code its guardian issues (G47), so nothing was changed")


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1 or not args[0].strip() or args[0].startswith("-"):
        print("usage: python -m agentic_core.auth.set_password USERNAME (the password is asked for, twice, and "
              "never taken from the command line)", file=sys.stderr)
        return 2
    username = args[0]
    #  the store, read strictly, before core is imported: its import would make the first account from a tolerant
    #  read, and replace a store it could not read
    from agentic_core.config import data_path
    store = data_path("users.json")
    _users, _acct, why = _account(store, username)
    if why:
        return _refuse(why)
    from fastapi import HTTPException
    from agentic_core.auth import core
    if pathlib.Path(core._USER_STORE).resolve() != pathlib.Path(store).resolve():
        return _refuse("the platform's users store is not the one that was read")
    if not core._AUTH_DEPS_OK:
        return _refuse(f"the password hasher is not installed ({core._AUTH_DEPS_ERR})")
    #  W1706 - an account under a name no account may hold (the sign-in-off asker, W864's label) is given no password
    #  here, so it never signs in from this command; it is kept, and said, before anything is asked
    held = core.reserved_name_held(username)
    if held:
        return _refuse(_Said(f"{held}. The account is kept and its password is not set, so nothing was changed: to "
                             f"remove it, python -m agentic_core.auth.remove_account {username}, on the machine"))
    #  W2005 (N03 review 2) - a loop principal is a service identity that no person signs in to: never a password
    from agentic_core.auth.loop_principals import LOOP_NO_PASSWORD, is_loop_principal
    if is_loop_principal(_acct):
        return _refuse(LOOP_NO_PASSWORD)
    #  G111 (P18.5) - nor an entity's service identity or the ivva identity: no password, no sign-in
    from agentic_core.auth import entity_service as _es111
    if _es111.looks_like(_acct):
        return _refuse(_es111.NO_PASSWORD)
    #  G47 (FU-2838, P6.19 clause 1) - a child is never given a password: it signs in only through its guardian
    if core.is_child_account(_acct):
        return _refuse(CHILD_NO_PASSWORD)
    first = getpass.getpass(f"New password for {username}: ")
    if len(first) < MIN_LENGTH:
        return _refuse(f"the password is shorter than {MIN_LENGTH} characters")
    second = getpass.getpass("The same password again: ")
    if second != first:
        return _refuse("the two passwords differ")
    hashed = core._pwd_ctx.hash(first)
    try:
        with core._users_mutation():
            users, acct, why = _account(core._USER_STORE, username)    # again, whole, under the store's lock
            if why:
                return _refuse(why)
            if is_loop_principal(acct):                 # W2005 (N03 review 2) - again, under the lock
                return _refuse(LOOP_NO_PASSWORD)
            if _es111.looks_like(acct):                 # G111 - again, under the lock
                return _refuse(_es111.NO_PASSWORD)
            if core.is_child_account(acct):             # G47 - again, under the lock
                return _refuse(CHILD_NO_PASSWORD)
            acct["hashed_password"] = hashed
            acct["password_source"] = SET_BY_OWNER
            acct["password_set_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            core.end_every_sign_in(acct)                # W1503 (FU-1897) - every token issued before is refused
            _retire_link(acct)                          # W1671 - an invitation's link no longer works
            core._save_users(users)
    except HTTPException as exc:
        return _refuse(f"the users store is busy ({exc.detail})")
    print(f"The password for {username} is set. Only its hash is stored, in the users store on the data disk. "
          f"Every sign-in the account held is ended: whoever was signed in signs in again.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
