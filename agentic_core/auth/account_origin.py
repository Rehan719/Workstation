"""G146 (FU-3134; P18.14, the un-held core under the gate) - WHERE AN ACCOUNT CAME FROM, READ AT ITS EVERY REQUEST.

G123 put the routes that make an account under the core's gate (agentic_core/holds.py core_refusal). An account written
into the users store by hand is made by no route, so nothing asked the gate about it. There is no one place that serves
"the core's tools", but there is one place every signed-in request passes: core.get_current_user, by a token, an issued
key or a stream socket alike. The refusal stands there:

  - each route that makes an account records it on the account (stamp, FIELD): which route, when, whether the core's gate
    was asked for it (a reviewer's and a made-up tester's are made without asking), and a seal over the account's name,
    id and those words, keyed by this platform's own sign-in secret, so that a record copied from another account or
    typed by hand is read as none;
  - an account that is neither the Owner's (the first administrator, the configured owner's name, or one the Owner's
    dated record names: core.is_owners_own_name), a review account (the Owner's command's, by its log, or a reviewer's, by
    its seal or the names' history: never by a role typed on the account), a loop principal, a service identity, a
    made-up tester (sealed by its invitation, or in a marked tester sandbox, where the lab writes its synthetic people
    itself), nor sealed as made through the gate is UNRECORDED;
  - while the core's gate refuses, an unrecorded account is marked at its sign-in (UNRECORDED, on the account) and
    refused every route but its own details, its sign-out and its second factor (403, REFUSED): the core's tools and,
    since it is refused at the door, everything else with them. Once the gate is clear nothing is refused here.

It can only refuse; it opens, releases and deletes nothing, and the account is kept. An account made before this record
existed carries none and is refused the same way until the Owner names it (REFUSED says the command) or the gate is
clear. The seal is not a defence against someone who holds the machine: they can read the secret too (FU-2453's threat).
"""
from __future__ import annotations

import hashlib
import hmac
import time
from typing import Any, Dict

FIELD = "made_through"
UNRECORDED = "origin_unrecorded"
ROUTES = ("register", "invitation", "sign-up", "role change")
FIRST_ADMIN = "admin"                    # core._create_default_admin's one name: the Owner's own first account
_KEYS = {"route", "at", "gate_asked", "seal"}
#  the command by which the Owner names their own account, said here once: child_accounts loads its seams by name, and a
#  module that does may not spell the command's own module out (test_w1728_, test_w2808_)
NAME_THE_OWNERS_ACCOUNT = ("python -m agentic_core.owner_records owner-own-accounts release --account NAME=ACCOUNT_ID --attest "
                           "each_account_is_the_owners_own=yes:YYYY-MM-DD")
#  what an unrecorded account may still call: its own details and its sign-out (core.SECOND_FACTOR_CALLS); its factor
REFUSED = ("This account was not made by the platform's own register, invitation or sign-up (it carries no record of "
           "one), so while the release gate keeps the platform's core to the Owner it may use none of the platform's "
           "tools. Nothing was changed, and the account is kept. If it is the Owner's own, the Owner names it on the "
           "machine: " + NAME_THE_OWNERS_ACCOUNT + " (the account id is on /api/v1/auth/me, which still answers). "
           "If it is a reviewer's, an administrator gives it the reviewer role again in the console's account list.")


def _seal(acct: Dict[str, Any], rec: Dict[str, Any]) -> str:
    from agentic_core.auth import core
    said = "\x1f".join(("account-origin", str(acct.get("user_id") or ""), str(acct.get("username") or ""),
                        str(rec.get("route")), str(rec.get("at")), "asked" if rec.get("gate_asked") is True else "not"))
    return hmac.new(str(core._JWT_SECRET).encode("utf-8"), said.encode("utf-8"), hashlib.sha256).hexdigest()


def stamp(acct: Dict[str, Any], route: str, *, gate_asked: bool) -> Dict[str, Any]:
    """Record on the account the route that made it (called by that route, under the store's lock). Returns the account."""
    if route not in ROUTES:
        raise ValueError(f"the route is one of {', '.join(ROUTES)}")
    rec: Dict[str, Any] = {"route": route, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                           "gate_asked": gate_asked is True}
    rec["seal"] = _seal(acct, rec)
    acct[FIELD] = rec
    acct.pop(UNRECORDED, None)
    return acct


def record_of(acct: Any) -> "Dict[str, Any] | None":
    """The account's own record of the route that made it, or None: absent, not whole, or not sealed for this account."""
    rec = acct.get(FIELD) if isinstance(acct, dict) else None
    if not isinstance(rec, dict) or set(rec) != _KEYS or rec.get("route") not in ROUTES \
            or not isinstance(rec.get("seal"), str) or not isinstance(rec.get("gate_asked"), bool):
        return None
    return rec if hmac.compare_digest(rec["seal"].encode("utf-8"), _seal(acct, rec).encode("utf-8")) else None


def _made_as_reviewer(acct: Dict[str, Any]) -> bool:
    """G146 review 1 - whether a record beside the users store says this account, by its id, was made a reviewer's or a
    review account: the names' history (W1711: register, the invitation, the console's role change) or the Owner's
    command's own log. The role or the kind typed on an account says it for no one. A record not read says it for no one."""
    uid = acct.get("user_id")
    if not isinstance(uid, str) or not uid:
        return False
    from agentic_core.auth import core, names, review_accounts
    try:
        if core.is_reviewer(acct):
            held = ((names.read() or {}).get("reviewers") or {}).get(names.key(acct.get("username")))
            if isinstance(held, dict) and held.get("user_id") == uid:
                return True
        return bool(core._review_kind_of(acct)) and uid in review_accounts.logged_names()
    except Exception:                       # noqa: BLE001 - fail closed: the refusal says what to do
        return False


def unrecorded(acct: Any) -> bool:
    """Whether this account is none of the ones the gate knows (see the module's words). Anything unknown is True."""
    from agentic_core.auth import core, entity_service, loop_principals, testers
    if not isinstance(acct, dict):
        return True
    rec = record_of(acct)
    if rec is not None and (rec["gate_asked"] or (testers.is_synthetic(acct) and core.is_reviewer(acct))):
        return False
    if testers.is_synthetic(acct) and testers.in_tester_sandbox(core._USER_STORE):      # lab/runner.py _arm_people
        return False
    if entity_service.looks_like(acct):                      # refused at the door itself: no token or key is answered
        return False
    if loop_principals.is_loop_principal(acct) and not acct.get("hashed_password"):   # the command gives it none
        return False
    if (core.is_reviewer(acct) and rec is not None) or _made_as_reviewer(acct):
        return False
    name = acct.get("username")
    if name == FIRST_ADMIN and acct.get("role") == "admin":
        return False
    return not core.is_owners_own_name(name, user_id=str(acct.get("user_id") or ""))


def refusal(acct: Any) -> str:
    """Why this account may not use the platform's tools now, or "": never while the core's gate is clear."""
    from agentic_core.auth import core
    if not unrecorded(acct):
        return ""
    return REFUSED if core.core_gate_refusal(review=False) else ""


def note_at_sign_in(acct: Dict[str, Any]) -> None:
    """Mark an unrecorded account at its first sign-in while the gate refuses (the caller holds the lock and writes)."""
    if UNRECORDED not in acct and refusal(acct):
        acct[UNRECORDED] = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
