"""The loop's four role principals, made on the machine that holds the users store (W2005, P7.6).

No component approves its own change. The evolution loop acts through four service identities, one per role: the
PROPOSER (files a commission and its change record), the BUILDER (works a commission once it is authorised), the
VERIFIER (reads a verify run against the commission's criteria) and the REVIEWER (reads what was built). Each is a
service identity: never an administrator (its role is LOOP_ROLE, which no administrator check accepts) and never a
person (it has no password and signs in with none). What each may do is decided where it acts:
  - Change Control (api/change_control.py): a record a loop principal submitted, or one whose body says it is
    model_written, is decided only by a person; a loop principal never requests a review, an override, a Board
    ratification or an implementation (403, LOOP_REFUSAL, the same body for every role);
  - the commission store (api/commissions.py): each transition names the role that may make it, and the verifier is
    never the principal that delivered (checked by account id, never by name).

Made by the Owner's command on the machine, as review accounts are (W1950, P6.20); no route makes one, and none
lists them as the loop's or names their roles. As every account, each shows in an administrator's account list
(GET /api/v1/auth/users, role loop_principal) and an administrator's revoke (W1672) stops one: both read or narrow,
neither makes nor widens (N03 review 2: said as it is). Run inside the platform's container:

    sudo docker exec -it workstation python -m agentic_core.auth.loop_principals make
    sudo docker exec -it workstation python -m agentic_core.auth.loop_principals list
    sudo docker exec -it workstation python -m agentic_core.auth.loop_principals revoke-all

make writes the four accounts in one write, under the store's lock, after the store is read whole (refused as
review_accounts refuses it: not there, not read whole, holding no admin account) and the word make is typed again;
a name any account already holds refuses the whole make. Each account carries its role, its maker, when it was made
and an account id; no password, no key (the runner's credential is N04's, issued on the machine). revoke-all marks
each live one revoked in one write (core.revoke_access: every sign-in and key it held is refused from its next
request); the accounts are kept, so what each did stays attributed to it, and a make after it is refused (the names are
held). python -m agentic_core.auth.set_password refuses a loop principal: none is ever given a password (N03 review 2).
Nothing here is a person's data.
"""
from __future__ import annotations

import contextvars
import sys
import uuid

COMMAND = "loop_principals"                          # the account's made_by: only this command writes it
ACCOUNT_KIND = "loop_principal"
LOOP_ROLE = "loop_principal"                         # the account's role: not admin, not a person's role
ROLES = ("proposer", "builder", "verifier", "reviewer")
NAMES = {r: f"loop-{r}" for r in ROLES}
REVOKE_ALL_WORDS = "revoke-all"
MAKE_WORDS = "make"
LOOP_RULE = "a loop principal never decides, ratifies or implements a change"
LOOP_REFUSAL = ("Refused by the rule that " + LOOP_RULE + " (W2005, separation of duties): a change the loop "
                "touches is decided by a person. Nothing was changed.")
USAGE = "usage: python -m agentic_core.auth.loop_principals make | list | revoke-all"
#  N03 review 2 - said by python -m agentic_core.auth.set_password, which gives a loop principal no password
LOOP_NO_PASSWORD = ("the account is one of the loop's principals, a service identity that never has a password "
                    "and that no person signs in to (W2005)")


def is_loop_principal(user) -> bool:
    """Whether a signed-in account is one of the loop's principals: read from the stored account (its kind, role,
    maker, loop role and account id), never from its name."""
    return (isinstance(user, dict) and user.get("account_kind") == ACCOUNT_KIND and user.get("role") == LOOP_ROLE
            and user.get("made_by") == COMMAND and user.get("loop_role") in ROLES
            and isinstance(user.get("user_id"), str) and bool(user.get("user_id")))


def loop_role(user):
    """The loop role of a loop principal, or None for every other account."""
    return user.get("loop_role") if is_loop_principal(user) else None


def principal_id(user):
    """The account id of a signed-in account (None when there is none): the key every separation-of-duties check
    compares."""
    return str(user.get("user_id")) if isinstance(user, dict) and user.get("user_id") else None


def stamp(user):
    """What a change record keeps of the loop principal that submitted it, or None for anyone else."""
    if not is_loop_principal(user):
        return None
    return {"loop_role": user["loop_role"], "principal_id": user["user_id"], "username": user.get("username")}


#  W2006 (N04; N03 review 1's recommendation) - THE ACTING LOOP PRINCIPAL, FOR THE WHOLE REQUEST. Noted where the
#  account is resolved (agentic_core/auth/core.py get_current_user: None for every other account), so every filing made
#  in-process during a loop principal's request (the method's, support's, /transformation/orchestrate's, ...) carries
#  its stamp, not only POST /cca/submit's. A request runs in its own task, whose context starts from none.
_ACTING = contextvars.ContextVar("acting_loop_principal", default=None)


def note_acting(user) -> None:
    _ACTING.set(stamp(user))


def acting():
    """The stamp of the loop principal this request is acting as, or None."""
    return _ACTING.get()


def listing(users: dict) -> list:
    rows = []
    from agentic_core.auth import core
    for name, acct in sorted(users.items()):
        if is_loop_principal(acct):
            rows.append(f"{name}: the loop's {acct['loop_role']}, made {acct.get('made_at')}"
                        + (", ACCESS REVOKED" if core.access_revoked(acct) else ""))
    return rows


def make():
    """The four accounts made in one write under the store's lock. (made names, None) or (None, why)."""
    from agentic_core.auth import core
    from agentic_core.auth.review_accounts import _stamp, _whole
    with core._users_mutation():
        users, why = _whole(core._USER_STORE)
        if why:
            return None, why
        held = [(n, a) for n in NAMES.values() for k, a in users.items() if str(k).casefold() == n.casefold()]
        if held:
            #  N03 review 2 - said as it is: a revoked principal is kept (what it did stays attributed to it), so its
            #  name is never made again by this command
            n, a = held[0]
            if is_loop_principal(a):
                return None, (f"the loop's {a['loop_role']} principal already holds the name {n!r}"
                              + (", its access revoked: a revoked principal is kept so that what it did stays "
                                 "attributed to it, and this command does not make a second set"
                                 if core.access_revoked(a) else ", and it is live: the four are made once"))
            return None, f"an account that is not a loop principal already holds the name {n!r}"
        at = _stamp()
        for r in ROLES:
            users[NAMES[r]] = {"username": NAMES[r], "user_id": uuid.uuid4().hex, "role": LOOP_ROLE,
                               "account_kind": ACCOUNT_KIND, "loop_role": r, "made_by": COMMAND, "made_at": at,
                               "service_identity": True}
        core._save_users(users)
    return [NAMES[r] for r in ROLES], None


def revoke_all():
    from agentic_core.auth import core
    from agentic_core.auth.review_accounts import _whole
    with core._users_mutation():
        users, why = _whole(core._USER_STORE)
        if why:
            return None, why
        done = []
        for name, acct in users.items():
            if is_loop_principal(acct) and not core.access_revoked(acct):
                core.revoke_access(acct, f"the Owner's command on the machine ({COMMAND})")
                done.append(name)
        if done:
            core._save_users(users)
    return done, None


def main(argv=None) -> int:
    from agentic_core.auth.review_accounts import _ask, _refuse, _store, _whole
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1 or args[0] not in (MAKE_WORDS, "list", REVOKE_ALL_WORDS):
        print(USAGE, file=sys.stderr)
        return 2
    cmd = args[0]
    users, why = _whole(_store())          # read strictly before core is imported (its import can write the store)
    if why:
        return _refuse(why)
    if cmd == "list":
        rows = listing(users)
        print("\n".join(rows) if rows else "No loop principal is held.")
        return 0
    word = REVOKE_ALL_WORDS if cmd == REVOKE_ALL_WORDS else MAKE_WORDS
    why = _ask(f"Type {word} to {'revoke every loop principal' if cmd == REVOKE_ALL_WORDS else 'make the four loop principals (' + ', '.join(NAMES.values()) + ')'}: ", word)
    if why:
        return _refuse(why)
    done, why = (revoke_all() if cmd == REVOKE_ALL_WORDS else make())
    if why:
        return _refuse(why)
    if cmd == REVOKE_ALL_WORDS:
        print(f"Revoked {len(done)} loop principal(s) in one write; the accounts are kept.")
    else:
        print(f"Made {', '.join(done)}: service identities, not administrators, with no password. "
              f"{LOOP_RULE[0].upper() + LOOP_RULE[1:]}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
