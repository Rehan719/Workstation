"""Recover an account by a single-use link, over SSH on the machine (W1711, FU-1931, P4.1).

The Owner's ruling of 2026-11-27 (W1501, decision 13): account recovery is an administrator's command over SSH only,
as an account's removal is; no recovery by email. A person who has lost their password is given a link the Owner
passes on themselves:

    sudo docker exec -it workstation python -m agentic_core.auth.recover_account NAME

It is a command of its own, not a flag on set_password: set_password has the administrator choose the password and
pass it on, and recovery has the person set one no one else sees, from W1671's link and page. It takes one name, shows
the account (its role, when it was made, how many API keys it holds) and asks for the name again; a mismatch is
refused. It refuses a name no account holds, the admin account (python -m agentic_core.auth.set_password admin is its
way, as before), an invited account (invite it again: its link is the invitation's), an account whose access was
revoked (W1672's mark), a users store that cannot be read whole and one another user owns: the store is read strictly
BEFORE agentic_core.auth.core is imported, as remove_account reads it. Under the users store's lock, read whole again,
it ends every sign-in the account holds (core.end_every_sign_in) and puts a single-use link on the record with
agentic_core/auth/invite.py's machinery: a token of TOKEN_BYTES bytes in the link's fragment, only its SHA-256 stored
with the account's id and its expiry LINK_TTL_HOURS ahead, compared in constant time. The link's path is printed once,
on the terminal, and nowhere else: never logged, never written to a file but as its hash. The platform sends no email.
POST /api/v1/auth/set-password takes the link for this active account as it takes an invitation's: the password set,
the link retired and every sign-in ended in one write. The account's API keys are not touched (said when it is done).
"""
from __future__ import annotations

import secrets
import sys
import time

RECOVERY = "recovery"          # the link's purpose on an active account's record (invite.py reads it)


def _refuse(why: str) -> int:
    print(f"refused: {why}, so nothing was changed", file=sys.stderr)
    return 1


def _recoverable(store, username: str):
    """The store read whole and the account, or None and why not (remove_account's reading, and recovery's own)."""
    if username == "admin":
        return None, None, ("the admin account is not recovered by a link: set its password with python -m "
                            "agentic_core.auth.set_password admin, on the machine")
    from agentic_core.auth.remove_account import _removable
    users, acct, why = _removable(store, username)
    if why:
        return None, None, str(why).removesuffix(", so nothing was changed")
    if acct.get("status") == "invited" or acct.get("hashed_password") is None:
        return None, None, ("the account is still invited (it has no password yet): invite it again from the "
                            "Accounts page, which gives it a new link")
    if acct.get("access_revoked"):
        return None, None, "the account's access was revoked (W1672): a revoked account is not recovered"
    return users, acct, None


def recover(username: str, shown=None):
    """Under the users store's lock: every sign-in ended and a single-use link put on the record. Returns (the link's
    path, the account, None) or (None, None, why), nothing written then. The token is in the returned path alone."""
    from fastapi import HTTPException
    from agentic_core.auth import core, invite
    token = secrets.token_urlsafe(invite.TOKEN_BYTES)
    now = time.time()
    exp = now + invite.LINK_TTL_S
    try:
        with core._users_mutation():
            users, acct, why = _recoverable(core._USER_STORE, username)
            if why:
                return None, None, why
            if shown is not None and acct.get("user_id") != shown.get("user_id"):
                return None, None, "a different account now holds the name: run the command again"
            core.end_every_sign_in(acct, how=core.ENDED_BY_RECOVERY)   # W1957b review 1 - says why
            acct[invite.LINK_FIELD] = {"token_sha256": invite._digest(token), "account_id": acct["user_id"],
                                       "exp": exp, "issued_at": invite._now_stamp(now),
                                       "expires_at": invite._now_stamp(exp), "purpose": RECOVERY}
            core._save_users(users)
    except HTTPException as exc:
        return None, None, f"the users store stayed locked by another writer ({exc.detail})"
    except OSError as exc:
        return None, None, f"the users store could not be written ({exc.__class__.__name__}); it is as it was"
    return invite.LINK_PATH + token, acct, None


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    after_dashes = args[:1] == ["--"]
    named = args[1:] if after_dashes else args
    if len(named) != 1 or (not after_dashes and (not named[0].strip() or named[0].startswith("-"))):
        print("usage: python -m agentic_core.auth.recover_account [--] USERNAME (one active account, never admin; its "
              "name is asked for again before anything is changed)", file=sys.stderr)
        return 2
    username = named[0]
    #  the store, read strictly, before core is imported (remove_account's reason)
    from agentic_core.config import data_path
    core = sys.modules.get("agentic_core.auth.core")
    _users, acct, why = _recoverable(core._USER_STORE if core else data_path("users.json"), username)
    if why:
        return _refuse(why)
    from agentic_core.auth.remove_account import _keys
    try:
        typed = input(f"{username}: role {acct.get('role', '-')}, made {acct.get('created_at', '-')}, {_keys(acct)}. "
                      "Type its name again to give it a recovery link: ")
    except (EOFError, KeyboardInterrupt):
        return _refuse("the name was not typed again")
    if typed != username:
        return _refuse("the name typed again is not the account's")
    link, acct, why = recover(username, shown=acct)
    if why:
        return _refuse(why)
    from agentic_core.auth.invite import LINK_TTL_HOURS
    print(f"Every sign-in {username} held is ended. Its recovery link, shown once and nowhere else (the address of this "
          f"platform's page goes before it):\n{link}\nThe platform sent no email: pass it on yourself. It works once, "
          f"for {LINK_TTL_HOURS} hours, and sets the password the person chooses there; only its SHA-256 is kept. The "
          f"account's API keys are not touched ({_keys(acct)}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
