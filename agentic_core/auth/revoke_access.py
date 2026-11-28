"""Revoke an account's access in one step, on the machine that holds the users store (W1672, P4.1).

An invited account (a reviewer's) whose access is to end is revoked with this command, over SSH on the machine,
inside the platform's container, or with "Revoke access" on the Accounts page, which does the same:

    sudo docker exec -it workstation python -m agentic_core.auth.revoke_access NAME

It takes one name, shows the account's role, when it was made and how many API keys it holds, and asks for the name
again; a mismatch is refused, and so are no name, more than one and a name starting with '-' or blank (unless it
comes after --), before anything is read. An administrator's access is never revoked here, the admin account's or any
other. The store is read strictly BEFORE agentic_core.auth.core is imported and checked as remove_account checks it
(W1198): a store that is not there, cannot be read whole, holds no admin account or belongs to another user is refused
and left byte for byte. Under the store's own lock the store is read whole again, and if the name is held by the
account that was shown, core.revoke_access marks it revoked, ends every sign-in it held, marks every API key it held
revoked and takes off an unused set-password link (W1671's, on an invited account), and core._save_users writes the
store: from that write the account cannot sign in, and every token and key
it held is refused from its next request. The account is kept, with everything it made in the platform's other
stores, so its records stay its own and marked as a reviewer's; removing the account itself is remove_account's.
An account already revoked is said as revoked and nothing is written. Nothing else is written: no event, and no file
of the command's own.
"""
from __future__ import annotations

import pathlib
import sys

from agentic_core.auth.remove_account import ADMIN, _another, _busy, _keys, _refuse, _removable

BY = "the administrator's command on the machine (revoke_access)"


def _revocable(store, username: str):
    """The store read whole and the account in it, or None and why not: never an administrator; otherwise every
    refusal remove_account makes of a store or a name (W1198)."""
    if username == ADMIN:
        return None, None, "the admin account's access is never revoked: it is the account the Owner signs in with"
    users, acct, why = _removable(store, username)
    if why:
        return None, None, why
    if acct.get("role") == ADMIN:
        return None, None, f"{username!r} is an administrator, and an administrator's access is not revoked here"
    return users, acct, None


def revoke(username: str, shown=None):
    """Revoke one account's access under the store's own lock: read whole again, the account shown checked by its id,
    then core.revoke_access and core._save_users. Returns (the account, what was ended, None), or (None, None, why)
    with nothing written. Called first in a process, it reads the store strictly before it imports core."""
    from fastapi import HTTPException
    if "agentic_core.auth.core" not in sys.modules:
        from agentic_core.config import data_path
        why = _revocable(data_path("users.json"), username)[2]
        if why:
            return None, None, why
        try:
            from agentic_core.auth import core    # noqa: F401 - the import takes the store's lock
        except HTTPException as exc:
            return None, None, _busy(exc)
    from agentic_core.auth import core
    try:
        with core._users_mutation():
            users, acct, why = _revocable(core._USER_STORE, username)      # again, whole, under the store's lock
            if why:
                return None, None, why
            if shown is not None:
                why = _another(shown, acct)
                if why:
                    return None, None, why
            if core.access_revoked(acct):
                return acct, None, None
            ended = core.revoke_access(acct, BY)
            core._save_users(users)
    except HTTPException as exc:
        return None, None, _busy(exc)
    except OSError as exc:
        return None, None, f"the users store could not be written ({exc.__class__.__name__}: {exc}); it is as it was"
    return acct, ended, None


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    after_dashes = args[:1] == ["--"]
    named = args[1:] if after_dashes else args
    if len(named) != 1 or (not after_dashes and (not named[0].strip() or named[0].startswith("-"))):
        print("usage: python -m agentic_core.auth.revoke_access [--] USERNAME (one account, never an administrator; "
              "its name is asked for again before its access is revoked; a name that starts with '-' or is blank goes "
              "after --)", file=sys.stderr)
        return 2
    username = named[0]
    #  the store, read strictly, before core is imported: its import would make the first account from a tolerant
    #  read, and replace a store it could not read
    from agentic_core.config import data_path
    store = data_path("users.json")
    _users, acct, why = _revocable(store, username)
    if why:
        return _refuse(why)
    from fastapi import HTTPException
    try:
        from agentic_core.auth import core          # its import takes the store's lock to make the first account
    except HTTPException as exc:
        return _refuse(_busy(exc))
    if pathlib.Path(core._USER_STORE).resolve() != pathlib.Path(store).resolve():
        return _refuse("the platform's users store is not the one that was read")
    if core.access_revoked(acct):
        #  review 1 - a mark that is not the record revoke_access writes (a store edited by hand) is still a revocation,
        #  said without its time, never a traceback
        mark = acct.get(core.REVOKED)
        print(f"{username}'s access was already revoked ({mark.get('at', '-') if isinstance(mark, dict) else '-'}), "
              f"so nothing was changed.")
        return 0
    try:
        typed = input(f"{username}: role {acct.get('role', '-')}, made {acct.get('created_at', '-')}, {_keys(acct)}. "
                      "Type its name again to revoke its access: ")
    except (EOFError, KeyboardInterrupt):
        return _refuse("the name was not typed again")
    if typed != username:
        return _refuse("the name typed again is not the account's")
    done, ended, why = revoke(username, shown=acct)
    if why:
        return _refuse(why)
    if ended is None:
        print(f"{username}'s access was already revoked, so nothing was changed.")
        return 0
    print(f"Revoked the access of {username} (role {done.get('role', '-')}): it can no longer sign in, and every "
          f"sign-in token and API key it held is refused from its next request ({ended['sign_ins_ended']} sign-in(s) "
          f"ended, {ended['api_keys_revoked']} API key(s) revoked). The account and its records are kept. To remove "
          f"the account itself: python -m agentic_core.auth.remove_account {username}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
