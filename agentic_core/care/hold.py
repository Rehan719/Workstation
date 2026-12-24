"""W1718 (merged round M12; FU-1887, P4.2) - A CLINICAL SCORE FOR SOMEONE'S CARE IS HELD FOR A NAMED REVIEWER.

OWNER RULING 2026-11-27 (W1501, decision 14): a clinical score used in someone's direct care is held for a named
person until it is reviewed. The Care risk tool (POST /api/v1/care/risk-assess) asks what the score is for, and never
assumes it: someone's care ("direct_care"), or training with made-up observations ("training"); not answered is read
as someone's care, the safe side.

- SOMEONE'S CARE: the score is computed and HELD. The answer carries no score, band, points or summary: it says
  care.RISK_URGENT first (999 first; the risk door's fixed line, reused: review 1), then HELD_SAID and whether anyone is on the
  roster. Nothing is composed from a held score (no interpretation, no actions, no model call).
- THE HOLD KEEPS A PERSON: a roster of clinical reviewers an administrator engages (require_admin): each entry names
  the reviewer's account, their role as stated, who added them and when (modelled on the GMP roster and the scholar
  gate, with their three refusals: no reviewer engaged, the reviewer not on the roster, the hold not found). With
  sign-in on and a reviewer engaged, the requester names a reviewer from the roster and the hold is kept for them; the
  reviewer, signed in as the roster's account, releases or declines it with a note; the requester then reads it,
  released with who reviewed it and when, or declined with the note. The reviewer is the signed-in account, which is
  stronger than the GMP gate's signatory field (an unverified field of the request: FU-963).
- With sign-in off, or no reviewer engaged, or no reviewer named, nothing typed is kept on the server (W952, W1171):
  the answer says the score is held and was not kept, and how a reviewer is engaged.
- TRAINING: the score is shown as before, labelled first TRAINING_LABEL, with the RCP acknowledgement (W1098);
  nothing is kept.

A hold is its requester's own, its named reviewer's to review and an administrator's to read; anyone else is answered
as for no hold (HOLD_NOT_FOUND). The store (care/holds.json) is read strictly and written whole under its lock; the
retention register lists it (erased by its owner's name: erase_owner), and the person's erasure (W1717) reaches it.
Nothing here makes the platform a clinician or a medical device, or claims compliance with anything.
"""
from __future__ import annotations

import time
import uuid

from agentic_core.config import atomic_write_json, data_path, read_json_strict, store_lock

PURPOSES = ("direct_care", "training")
HELD, RELEASED, DECLINED = "held", "released", "declined"

HELD_SAID = ("This score is for someone's care, so it is held: a score for someone's care is shown only after a named "
             "qualified person on this platform's roster of clinical reviewers has reviewed it.")
NO_ONE_ON_ROSTER = "No one is on the roster of clinical reviewers today."
NOT_KEPT = ("Nothing you typed was kept on the server, so nothing waits for review: an administrator engages a clinical "
            "reviewer (POST /api/v1/care/reviewers), and with sign-in on a held score is then kept for the reviewer "
            "you name.")
KEPT_FOR = "The observations are kept for the reviewer you named, and nothing of the score is shown until they review it."
TRAINING_LABEL = "For training with made-up observations, not for anyone's care."
ASKED = ("What is this score for? Someone's care (it is held for a named reviewer), or training with made-up "
         "observations (it is shown, labelled, and nothing is kept). Not answered is read as someone's care.")
NO_REVIEWER_ENGAGED = "No clinical reviewer has been engaged: an administrator adds one to the roster first."
NOT_ON_ROSTER = "That account is not on the roster of clinical reviewers, so it cannot review a held score."
HOLD_NOT_FOUND = "No such held score."
ONLY_THE_REVIEWER = "Only the reviewer this score was held for can release or decline it."
#  review 1 - who is never a clinical reviewer: an outside reviewer's account (W1672), a review account (W1950), an AI
#  tester's (testers), a read-only account and a child's; and no one reviews their own held score
NOT_A_CLINICAL_REVIEWER = ("That account cannot be a clinical reviewer: an outside reviewer's, a review account, an AI "
                           "tester's, a read-only or a child's account never reviews a held score.")
NOT_YOUR_OWN = "A held score is reviewed by someone else: you cannot name yourself as its reviewer."


def not_a_clinical_reviewer(acct) -> str | None:
    """review 1 - NOT_A_CLINICAL_REVIEWER when the stored account is one that never reviews a held score, else None.
    Read from the users store (never from the request), at engagement and again at each release or decline."""
    from agentic_core.auth import core as _core
    from agentic_core.auth import testers as _t
    if not isinstance(acct, dict):
        return NOT_A_CLINICAL_REVIEWER
    #  base-fix (2026-11-29, test_w1672): the same two roles, each compared on its own, as every role check is
    if (_core.is_reviewer(acct) or acct.get("role") == _core.READ_ONLY_ROLE or _t.tester_role_of(acct)
            or acct.get(_t.TESTER_ROLE_FIELD) is not None or _t.is_synthetic(acct)
            or acct.get("account_kind") in _core.REVIEW_ACCOUNT_KINDS or acct.get("review_made_by")
            or _core.is_child_account(acct) or _core.access_revoked(acct)):
        return NOT_A_CLINICAL_REVIEWER
    return None


def _roster_path():
    return data_path("care", "reviewers.json")


def _holds_path():
    return data_path("care", "holds.json")


def roster() -> dict:
    """{account: {role, added_by, added_at, account_id}}, read whole (an unreadable roster is never taken as empty).
    W3102: account_id is the engaged account's id, kept at engage; an entry engaged before W3102 carries none."""
    return read_json_strict(_roster_path(), {}, dict)


def roster_said(r: dict | None = None) -> str:
    r = roster() if r is None else r
    if not r:
        return NO_ONE_ON_ROSTER
    return f"{len(r)} clinical reviewer{'s are' if len(r) != 1 else ' is'} on the roster: {', '.join(sorted(r))}."


#  W3102 (FU-2314) - THE REVIEWER BY THE ACCOUNT ID. A hold was visible to, shown to and released by whoever held the
#  named reviewer's NAME, and the roster was keyed by the name alone: an account given a name removed before the names'
#  history was kept (W1711), or a name reused later, read the observations held for the earlier person and released
#  them. Now the roster entry carries the engaged account's id (account_id, at engage) and the hold its named
#  reviewer's (REVIEWER_ID, at keep); visible, review and shown read them through owner_ids.entry_is_mine (the name AND
#  the id). An entry or a hold written before W3102 (no id) is read by the migration's rule over the name and the time
#  it states (added_at, made_at), never the request's time. "No one reviews their own score" reads the hold's owner by
#  its account id (owner_ids.is_mine). Nothing is rewritten by a read; nothing is deleted.
REVIEWER_ID = "reviewer_account_id"


def _account_id_for(name: str):
    """The account id the name is held by now (the account being engaged or named, at that moment), or None."""
    from agentic_core.auth import owner_ids as _oi
    try:
        return _oi.account_for_name(name, None)[0]
    except _oi.Unread:
        return None


def engage(account: str, role: str, added_by: str) -> dict:
    p = _roster_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    uid = _account_id_for(account)
    with store_lock(p):
        r = read_json_strict(p, {}, dict)
        r[account] = {"role": role, "added_by": added_by, "added_at": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                                                     time.gmtime()),
                      **({"account_id": uid} if uid else {})}
        atomic_write_json(p, r)
    return {k: v for k, v in r[account].items() if k != "account_id"}      # the answer's shape as before


def on_roster(user, r: dict | None = None) -> bool:
    """W3102 - whether the signed-in caller is on the roster: the entry under their name, by its account id (an entry
    engaged before W3102 by the migration's rule over its added_at)."""
    from agentic_core.auth import owner_ids as _oi
    if not isinstance(user, dict):
        return False
    r = roster() if r is None else r
    who = user.get("username")
    entry = r.get(who) if isinstance(who, str) else None
    if not isinstance(entry, dict):
        return False
    return _oi.entry_is_mine(user, who, entry, "account_id", entry.get("added_at"), _oi.STATED_ONLY)


def is_named_reviewer(rec: dict, user) -> bool:
    """W3102 - whether the caller is the reviewer this hold was kept for, by the account id kept on it at keep (a hold
    kept before W3102 by the migration's rule over its reviewer's name and its made_at)."""
    from agentic_core.auth import owner_ids as _oi
    if not isinstance(rec, dict) or not isinstance(user, dict):
        return False
    return _oi.entry_is_mine(user, rec.get("reviewer"), rec, REVIEWER_ID, rec.get("made_at"), _oi.STATED_ONLY)


def _is_owner(rec: dict, user) -> bool:
    from agentic_core.auth import owner_ids as _oi
    return isinstance(rec, dict) and _oi.is_mine(user, rec, "owner", _oi.STATED_ONLY)


def _read_holds() -> list:
    return read_json_strict(_holds_path(), [], list)


def keep(owner: str, reviewer: str, tool: str, observations: dict, clinical_context: str, score) -> dict:
    p = _holds_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"hold_id": "hold-" + uuid.uuid4().hex[:12], "owner": owner, "reviewer": reviewer, "tool": tool,
           "observations": observations, "clinical_context": clinical_context, "score": score, "state": HELD,
           "note": None, "reviewed_by": None, "reviewed_at": None,
           "made_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    rec.update(__import__("agentic_core.auth.owner_ids", fromlist=["binding"]).binding(owner))   # W2707 - its id
    try:                                                     # W3102 - the named reviewer's id: the roster entry's
        entry = roster().get(reviewer)
    except Exception:                                        # noqa: BLE001 - not read whole: the name's holder now
        entry = None
    from agentic_core.auth import owner_ids as _oi
    if isinstance(entry, dict) and entry.get(_oi.RETURNED_NO_AUTHORITY):
        rec[REVIEWER_ID] = None                              # review 1 of G82: a returned place reviews nothing
    else:
        rec[REVIEWER_ID] = (str(entry["account_id"]) if isinstance(entry, dict) and entry.get("account_id")
                            else _account_id_for(reviewer))
    with store_lock(p):
        rows = read_json_strict(p, [], list)
        rows.append(rec)
        atomic_write_json(p, rows)
    return rec


def visible(rec: dict, user: dict | None) -> bool:
    """A hold is its requester's, its named reviewer's and an administrator's: anyone else gets HOLD_NOT_FOUND."""
    if not isinstance(user, dict) or not isinstance(rec, dict):
        return False
    from agentic_core.auth import owner_ids as _oi2707      # W2707 - its requester by their account id
    #  W3102 review 2 - the requester as _is_owner reads them (STATED_ONLY): with no path the rule read a hold that
    #  states no time as the name's holder NOW, so a later holder of a reused name saw the earlier person's hand-made hold
    #  review 2 of G08 (FU-2644) - an administrator's: a hold naming a customer business only under a current grant
    #  (admin_reach; a hold a listing leaves out writes no denied line)
    return (_oi2707.admin_reach(user, rec, "record", log_denied=False) or is_named_reviewer(rec, user)
            or _is_owner(rec, user))


def find(hold_id: str, user: dict | None):
    return next((r for r in _read_holds() if isinstance(r, dict) and r.get("hold_id") == hold_id
                 and visible(r, user)), None)


def mine(user: dict | None) -> list:
    return [r for r in _read_holds() if visible(r, user)]


def review(hold_id: str, user: dict, decision: str, note: str):
    """(the record, None) or (None, (status, sentence)). Only the named reviewer, signed in as the roster's account
    and still on it, releases or declines; the record is changed under the store's lock from a strict read."""
    p = _holds_path()
    with store_lock(p):
        rows = read_json_strict(p, [], list)
        rec = next((r for r in rows if isinstance(r, dict) and r.get("hold_id") == hold_id and visible(r, user)), None)
        if rec is None:
            return None, (404, HOLD_NOT_FOUND)
        if not is_named_reviewer(rec, user):                 # W3102 - by the account id
            return None, (403, ONLY_THE_REVIEWER)
        if not on_roster(user):
            return None, (403, NOT_ON_ROSTER)
        if _is_owner(rec, user):
            return None, (403, NOT_YOUR_OWN)
        from agentic_core.auth.core import auth_enabled, _get_user_strict
        if not auth_enabled() or not_a_clinical_reviewer(_get_user_strict(user.get("username"))):
            return None, (403, NOT_A_CLINICAL_REVIEWER)
        if rec.get("state") != HELD:
            return None, (409, f"This held score was already {rec.get('state')}.")
        rec.update({"state": RELEASED if decision == "release" else DECLINED, "note": note,
                    "reviewed_by": user.get("username"),
                    "reviewed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
        atomic_write_json(p, rows)
    return rec, None


def _may_review_now(account, user=None) -> bool:
    """M12 review 2 - the named reviewer is shown what they review only while they could release it: still on the
    roster and still an account that reviews (read from the users store, as review() reads it). An account made an AI
    tester's, a read-only or a review account after it was named, or one taken off the roster, is shown nothing."""
    from agentic_core.auth.core import _get_user_strict, auth_enabled
    try:
        return bool(auth_enabled() and on_roster(user)          # W3102 - the roster entry by the account id
                    and not not_a_clinical_reviewer(_get_user_strict(account)))
    except Exception:                                  # a store not read whole shows nothing (never taken as yes)
        return False


def shown(rec: dict, user: dict | None = None) -> dict:
    """What a hold's reader is shown: a released hold's score with who reviewed it and when; a declined hold's note
    and no score; a held hold nothing of its score. Review 1: the named reviewer, signed in, is shown what they review
    while it is held (the observations, the context and the score): no one else is."""
    out = {"hold_id": rec.get("hold_id"), "tool": rec.get("tool"), "state": rec.get("state"),
           "reviewer": rec.get("reviewer"), "made_at": rec.get("made_at")}
    if (rec.get("state") == HELD and is_named_reviewer(rec, user) and not _is_owner(rec, user)
            and _may_review_now(user.get("username"), user)):
        out["for_review"] = {"observations": rec.get("observations"), "clinical_context": rec.get("clinical_context"),
                             "score": rec.get("score")}
    if rec.get("state") == RELEASED:
        out.update({"score": rec.get("score"), "reviewed_by": rec.get("reviewed_by"),
                    "reviewed_at": rec.get("reviewed_at"), "note": rec.get("note")})
    elif rec.get("state") == DECLINED:
        out.update({"note": rec.get("note"), "reviewed_by": rec.get("reviewed_by"),
                    "reviewed_at": rec.get("reviewed_at")})
    return out


def erase_owner(owner: str, uid: str | None = None) -> int:
    """W1717 - a person's own holds taken out by the exact owner name (the erasure's method for this store). W2707 -
    given the person's account id, a hold is theirs when it is owned by that id (auth/owner_ids.py), whatever name
    it shows."""
    from agentic_core.retention import _filter_list
    from agentic_core.auth import owner_ids as _oi2707
    if uid:
        return _filter_list(_holds_path(), lambda r: not (isinstance(r, dict) and _oi2707.owned_by(
            r, "owner", _holds_path()) == uid))
    return _filter_list(_holds_path(), lambda r: not (isinstance(r, dict) and r.get("owner") == owner))
