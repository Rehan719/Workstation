"""MEMBERS OF AN ENTITY (W2202, merged round R02; P9.3 clause 3): the one membership every organisational record is
scoped by.

members(vsb_id) is read at every call, never kept: the entity's owner (its record's owner_id, an account's name) and
the account id of every person's fill in state "appointed" in a seat the entity's rosters hold now
(agentic_core/api/people.py). Authority therefore ends at the read: a fill suspended, ended or left, or a seat its
roster no longer holds, makes no member from the next call on, with nothing to sweep. A fill kept before W2202 has no
state and is read as appointed.

THE ADMINISTRATOR IS A MEMBER ONLY THROUGH A SEAT. This departs on purpose from agentic_core/auth/core.py's
user_can_access, where an administrator reaches every record: an organisation's own records (its view, and every P9
store scoped by members()) answer an administrator who holds no seat in it as for an entity that does not exist.

WITH SIGN-IN OFF there is one person, the Owner, and members() answers that single user (is_member is True for any
entity that exists); P9 stores keep no person's record then, by their own rule.

THE OWNER'S QUESTION HQ2 is not answered, so a fill carries no start, review-by or end date: the dates that would end
a membership at the read once HQ2 is answered yes are not kept, and the daily sweep that would write a "term ended" fact
(the job kind seat_expiry, P7.7) waits for N04's durable jobs (W2006).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, FrozenSet, Optional

APPOINTED = "appointed"


@dataclass(frozen=True)
class Members:
    """Who the entity's members are at the moment of the read."""
    vsb_id: str
    owner_id: Optional[str]            # the owner's account name, as the entity's record holds it (display only)
    holders: FrozenSet[str]            # the account ids of appointed fills in seats the rosters hold now
    single_user: bool                  # sign-in off: the one person is every entity's member
    owner_account: Optional[str] = None   # W2703 - the owner's account id, the record's owner_account_id


def _signed_in() -> bool:
    from agentic_core.auth.core import auth_enabled
    return auth_enabled()


def entity_record(vsb_id: str) -> Optional[Dict[str, Any]]:
    """The entity's own record, or None when the id names none (an unreadable record names none, as W1075 reads it)."""
    from agentic_core.api.vsb import _load_vsb
    if not isinstance(vsb_id, str) or not vsb_id:
        return None
    try:
        vsb = _load_vsb(vsb_id[:120])
    except (OSError, ValueError):
        return None
    return vsb if isinstance(vsb, dict) else None


def members(vsb_id: str) -> Members:
    """The entity's members now. The seats store is read whole (agentic_core.config.read_json_strict): a store that
    cannot be read raises StoreUnavailable, never read as no members."""
    from agentic_core.api import people
    from agentic_core.config import read_json_strict
    vsb = entity_record(vsb_id)
    if vsb is None:
        return Members(str(vsb_id), None, frozenset(), not _signed_in())
    held = read_json_strict(people._seats_path(), dict, expect=dict).get(vsb_id) or {}
    seats = {s["seat_id"] for s in people.roster_seats(vsb)}
    holders = frozenset(str(f["account_id"]) for sid, f in held.items()
                        if sid in seats and people.state_of(f) == APPOINTED and f.get("account_id"))
    owner = vsb.get("owner_id") if isinstance(vsb.get("owner_id"), str) and vsb.get("owner_id") else None
    from agentic_core.auth import owner_ids as _oi2703     # W2703 - the owner is the account the entity is bound to
    return Members(str(vsb_id), owner, holders, not _signed_in(), _oi2703.bound(vsb))


def is_member(user: Any, vsb_id: str) -> bool:
    """Is this caller one of the entity's members now? An administrator is one only through a seat; with sign-in off
    the single user is the member of every entity that exists."""
    if entity_record(vsb_id) is None:
        return False
    m = members(vsb_id)
    if m.single_user:
        return True
    if not isinstance(user, dict):
        return False
    from agentic_core.auth import owner_ids as _oi2703     # W2703 - the owner by account id, never by name
    me = _oi2703.account_id_of(user)
    return bool((m.owner_account and me == m.owner_account)
                or (user.get("user_id") and str(user.get("user_id")) in m.holders))
