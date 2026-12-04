"""Erase one made-up person from every store the retention register names (W1717, FU-1863, P4.2).

An administrator's command, run over SSH on the machine, inside the platform's container:

    sudo docker exec -it workstation python -m agentic_core.auth.erase_person NAME

NEVER ON A REAL PERSON YET: the Owner's ruling of 2026-11-22 builds this as a drill on made-up accounts, a pre-flight
of the invited stage; erasing a real person waits for the Owner's instruction, after the solicitor's engagement
(FU-1817) answers. It takes one name, shows the account's role and when it was made, and asks for the name again; a
mismatch is refused, and so are no name, more than one, and a name starting with '-' or blank (unless it comes after
--), before anything is read. It refuses an administrator's account, a name no account holds that the names' history
does not hold as removed (a name removed by remove_account can be erased: its records stayed under it), a users store
that is not there, cannot be read whole, holds no admin account or belongs to another user: the store is read strictly
BEFORE agentic_core.auth.core is imported, as remove_account does.

Then agentic_core.retention.erase ends the account's access first (M12 review 2: every sign-in and key, so no live
session writes the person's records back meanwhile), runs each store's method from the register, by its exact key,
each store read whole first (one that cannot be read stops the erasure there, and the report says which stores were
done), and keeps what
the rules keep, each with its reason: no entity record is touched (decision 19 of 2026-11-27), no ledger posting and no
UEG entry. The account goes last, through remove_account, so the name is refused to anyone else (W1711). The report
gives counts and reasons and no part of the person's name or texts, and says that a prompt sent to an external
provider is beyond the platform's reach.
"""
from __future__ import annotations

import sys

from agentic_core.auth import remove_account as _ra


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    after_dashes = args[:1] == ["--"]
    named = args[1:] if after_dashes else args
    if len(named) != 1 or (not after_dashes and (not named[0].strip() or named[0].startswith("-"))):
        print("usage: python -m agentic_core.auth.erase_person [--] USERNAME (one made-up account, never an "
              "administrator's; never a real person before the Owner's instruction, after the solicitor answers; its "
              "name is asked for again before anything is erased)", file=sys.stderr)
        return 2
    username = named[0]
    from agentic_core.config import data_path
    store = data_path("users.json")
    _users, acct, why = _ra._removable(store, username)       # the store read strictly, before core is imported
    removed_before = False
    if why and _users is None and "holds no account named" in str(why):
        from agentic_core.auth import names
        try:
            held = names.removed_record(username)
        except Exception:                                      # the history could not be read whole
            return _ra._refuse("the names' history beside the users store could not be read whole")
        if not isinstance(held, dict):
            return _ra._refuse("no account holds that name, and the names' history does not hold it as removed")
        acct, removed_before, why = {"role": "-", "created_at": "-"}, True, None
    if why:                                                    # the refusal names no one: "that name"
        return _ra._refuse(why if isinstance(why, _ra._Said) else str(why).replace(repr(username), "that name"))
    if acct.get("role") == "admin":
        return _ra._refuse("an administrator's account is never erased")
    try:
        typed = input(f"{username}: role {acct.get('role', '-')}, made {acct.get('created_at', '-')}"
                      f"{' (removed before; its records stayed under the name)' if removed_before else ''}. Its "
                      "access ends first; then every store the retention register gives an erasure is erased of "
                      "this person, what the rules keep is listed, and so are the stores the register names that "
                      "this erasure does not reach (M12 review 2). Type its name again to erase it: ")
    except (EOFError, KeyboardInterrupt):
        return _ra._refuse("the name was not typed again")
    if typed != username:
        return _ra._refuse("the name typed again is not the account's")
    from agentic_core import retention
    report = retention.erase(username)
    print(retention.report_text(report))
    return 1 if report.get("stopped") else 0


if __name__ == "__main__":
    sys.exit(main())
