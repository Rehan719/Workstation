"""THE RELIGIOUS-DATA OPT-IN, AND THE ORDER OF CONSENT AND PRIVACY FIRST (W1729, merged round M14; P5.17, FU-1930).

What a person memorises and practises is religious data. The Owner ruled on 2026-11-22: accept the Quran Foundation's
duties; build consent and privacy first; the Owner signs off the Privacy Policy and Terms as publisher; then apply for
production; until then listening stays in pre-production only. This module is not a route module: the routes are on
the Quran platform's own router (religious_domain/api.py), which asks this module three things.

1. THE WORDING. The words a person opts in to are drafted plainly in docs/business/QEP_RELIGIOUS_DATA_OPT_IN_DRAFT.md,
   between its two markers, held unpublished for the Owner and the solicitor. Its fingerprint (sha256 of those words)
   is what an opt-in names. The wording is APPROVED only by a dated record of the Owner's, written by the Owner's own
   command on the machine (agentic_core/owner_records.py, kind qep-optin-wording), naming that fingerprint and
   attesting each condition; nothing here writes one, and no route, page, tester, reviewer or AI account can.
2. THE OPT-IN RECORD. Per signed-in account (keyed as the learner record is: the account's username or a store-safe
   key derived from it - never a name, address or anything else about the person): each opt-in and each withdrawal, a
   dated entry, appended and never edited, holding only the action, the time, the wording's fingerprint and its state.
   The latest entry decides. With sign-in off nothing is kept here: a record is tied to no person then.
3. THE LISTENING ORDER. signed_off() says whether a dated record of the Owner's sign-off of the Privacy Policy and the
   Terms of Use exists (owner_records kind qep-privacy-terms-signoff); the reading module asks it before it uses the
   publisher's production service.

HOLD H08 (docs/HOLDS_REGISTER.json; the Owner's ruling of 2026-11-28 ~20:45 UK: every built feature is ON for the
Owner's review accounts, nothing public). review_opens(user) is the one place this round asks the holds register. For
a review account the Owner's command made (and for no other account, and never with sign-in off) it lets that
account opt in to the draft wording before the Owner approves it, marked as such, and, after its own opt-in, use the
production listening service if the server is set for it. For everyone else both wait for the Owner's records.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import pathlib
import time
from typing import Any, Dict, List, Optional, Tuple

REPO = pathlib.Path(__file__).resolve().parents[2]
WORDING_DOC = "docs/business/QEP_RELIGIOUS_DATA_OPT_IN_DRAFT.md"
BEGIN = "<!-- the wording begins -->"
END = "<!-- the wording ends -->"
HOLD = "H08"

APPROVAL_STORE = "owner_qep_wording_records.json"
APPROVAL_KIND = "qep-optin-wording"
APPROVAL_ATTESTATIONS: Dict[str, str] = {
    "wording_read_whole": "the Owner has read the wording whole",
    "solicitor_advice_taken": "the solicitor's advice on the wording has been taken",
}
SIGNOFF_STORE = "owner_qep_privacy_signoff_records.json"
SIGNOFF_KIND = "qep-privacy-terms-signoff"
SIGNOFF_SUBJECT = "privacy-policy-and-terms-of-use"
SIGNOFF_ATTESTATIONS: Dict[str, str] = {
    "privacy_policy_published": "the platform's own Privacy Policy is published",
    "terms_of_use_published": "the platform's own Terms of Use are published",
    "signed_off_as_publisher": "the Owner signs both off as the publisher",
}
CONSENT_DIR = "qep_consent"
ENTRY_FIELDS = frozenset({"action", "at", "wording_hash", "wording_state", "review_access",
                          "with_guardian_consent"})

APPROVED = "approved"
DRAFT = "draft"
NEEDS_SIGN_IN = ("With sign-in off nothing is kept about a person here: a record is keyed by the id the caller sends "
                 "and is tied to no person, so there is no one to opt in and nothing to withdraw.")
NOT_APPROVED = ("No opt-in can be given yet: the wording is a draft the Owner has not approved (the Owner approves it, "
                "after the solicitor's advice, by a dated record written on the machine). Until then nothing about "
                "your practice is kept; reading, the hidden verse, similar verses and written recall work and keep "
                "nothing.")


def wording() -> str:
    """The words a person opts in to, read from the draft document between its markers (never typed elsewhere)."""
    text = (REPO / WORDING_DOC).read_text(encoding="utf-8").replace("\r\n", "\n")
    if text.count(BEGIN) != 1 or text.count(END) != 1:
        raise ValueError(f"{WORDING_DOC} does not hold the wording between its two markers once")
    return text.split(BEGIN, 1)[1].split(END, 1)[0].strip()


def wording_hash() -> str:
    return "sha256:" + hashlib.sha256(wording().encode("utf-8")).hexdigest()


def _path(name: str):
    from agentic_core.config import data_path
    return data_path(name)


def _records(store: str) -> List[Dict[str, Any]]:
    from agentic_core.config import read_json_strict
    p = _path(store)
    return [r for r in (read_json_strict(p, list, expect=list) if p.exists() else []) if isinstance(r, dict)]


def _day(value: Any) -> Optional[str]:
    s = str(value or "")
    try:
        return s if len(s) == 10 and _dt.date.fromisoformat(s).isoformat() == s else None
    except ValueError:
        return None


def _owner_record_holds(records: List[Dict[str, Any]], kind: str, key: str, value: str,
                        spec: Dict[str, str]) -> Tuple[bool, str]:
    """The latest record of `kind` naming `value` under `key` decides: a release, by the Owner's command, attesting
    each condition and nothing else with yes and a day no later than the record, and dated no later than now."""
    mine = [r for r in records if r.get("kind") == kind and r.get(key) == value]
    if not mine:
        return False, "no dated record of the Owner's names it (only the Owner's command on the machine writes one)"
    last = mine[-1]
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    at = str(last.get("at") or "")
    if last.get("action") != "release":
        return False, f"the Owner's latest record of it ({at[:10]}) withdraws it"
    if not at or at > now or "owner_records" not in str(last.get("by") or ""):
        return False, "the Owner's latest record of it is not one the Owner's command wrote"
    att = last.get("attestations") if isinstance(last.get("attestations"), dict) else {}
    if set(att) != set(spec):
        return False, "the Owner's latest record of it does not attest each condition and nothing else"
    for k, said in spec.items():
        a = att.get(k) if isinstance(att.get(k), dict) else {}
        on = _day(a.get("on"))
        if a.get("answer") != "yes" or not on or on > at[:10]:
            return False, f"the Owner's latest record of it does not attest, dated, that {said}"
    return True, f"the Owner's dated record of {at[:10]}"


def wording_state() -> Dict[str, Any]:
    """Whether the wording as it stands now is approved, and why. A store that cannot be read approves nothing."""
    h = wording_hash()
    try:
        ok, why = _owner_record_holds(_records(APPROVAL_STORE), APPROVAL_KIND, "wording_hash", h,
                                      APPROVAL_ATTESTATIONS)
    except Exception as e:                    # noqa: BLE001 - said, and nothing is approved from a store not read
        ok, why = False, f"the Owner's records of the wording cannot be read whole ({type(e).__name__})"
    return {"state": APPROVED if ok else DRAFT, "wording_hash": h,
            "basis": (f"approved: {why}" if ok else f"a draft, not approved: {why}")}


def wording_approved() -> bool:
    return wording_state()["state"] == APPROVED


def signed_off() -> Tuple[bool, str]:
    """Whether the Owner's dated sign-off of the platform's Privacy Policy and Terms of Use stands, and why."""
    try:
        return _owner_record_holds(_records(SIGNOFF_STORE), SIGNOFF_KIND, "subject", SIGNOFF_SUBJECT,
                                   SIGNOFF_ATTESTATIONS)
    except Exception as e:                    # noqa: BLE001
        return False, f"the Owner's sign-off records cannot be read whole ({type(e).__name__})"


def review_opens(user) -> bool:
    """HOLD H08: whether this signed-in account is one of the Owner's review accounts the hold opens for."""
    if not isinstance(user, dict):
        return False
    from agentic_core import holds as _holds
    return _holds.is_open("H08", user)


def key_of(user) -> Optional[str]:
    """The account's store key, as the learner record keys it (religious_domain/api.py _learner_key). W3102 - with
    sign-in on, the same key own_learner_key gives (the name's key, or the account's own when the name's is an earlier
    account's); None (no opt-in stands) while the users store cannot be read whole."""
    import re
    if not isinstance(user, dict) or not user.get("username"):
        return None
    from agentic_core.auth.core import auth_enabled
    if auth_enabled():
        from fastapi import HTTPException
        from agentic_core.religious_domain.api import own_learner_key
        try:
            return own_learner_key(user)
        except HTTPException:
            return None
    own = str(user["username"])
    if re.fullmatch(r"[A-Za-z0-9_-]{1,64}", own):
        return own
    return "u-" + hashlib.sha256(own.encode("utf-8")).hexdigest()[:24]


def _store(key: str):
    import re
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", key or ""):
        raise ValueError("not a store key")
    return _path(CONSENT_DIR) / f"{key}.json"


ACTIONS = ("opt_in", "withdraw")


def _whole(d: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Review 2 (2026-11-29): the record read WHOLE or refused. Every entry is an object of ENTRY_FIELDS naming one of
    ACTIONS and its time; anything else (an entry that is not an object, an unknown action, a list that is not one) is
    a record not read whole, never passed over: passing over a withdrawal that is not an object made the opt-in before
    it the latest entry, so the record read as opted in (driven)."""
    es = d.get("entries", [])
    if set(d) - {"key", "entries"} or not isinstance(es, list):
        raise ValueError("the opt-in record is not in its own shape")
    for e in es:
        if (not isinstance(e, dict) or set(e) - ENTRY_FIELDS or e.get("action") not in ACTIONS
                or not isinstance(e.get("at"), str)):
            raise ValueError("an entry of the opt-in record is not one this module writes")
    return es


def entries(key: str) -> List[Dict[str, Any]]:
    """This account's dated opt-ins and withdrawals, in the order written (read strictly: a record not read whole
    raises, and stands() then says nothing stands)."""
    from agentic_core.config import read_json_strict
    p = _store(key)
    return _whole(read_json_strict(p, dict, expect=dict) if p.exists() else {})


def stands(key: str, user) -> Tuple[bool, str]:
    """Whether this account's opt-in stands now: its latest entry is an opt-in to the wording as it is now, and that
    wording is approved, or the opt-in was a review account's under H08 and the hold still opens for it."""
    try:
        es = entries(key)
    except Exception as e:                    # noqa: BLE001
        return False, f"your opt-in record cannot be read whole ({type(e).__name__}), so nothing is kept"
    if not es:
        return False, "you have not opted in"
    last = es[-1]
    if last.get("action") != "opt_in":
        return False, f"you withdrew your opt-in on {str(last.get('at'))[:10]}"
    h = wording_hash()
    if last.get("wording_hash") != h:
        return False, "the wording changed after you opted in, so you opt in again to the wording as it is now"
    if wording_approved():
        return True, f"you opted in on {str(last.get('at'))[:10]} to the approved wording"
    if last.get("review_access") is True and review_opens(user):
        return True, (f"you opted in on {str(last.get('at'))[:10]} to the draft wording as one of the Owner's review "
                      f"accounts (hold {HOLD}: not released to the public)")
    return False, "the wording you opted in to is not approved now"


def refusal(what: str, why: str) -> str:
    """The one sentence a keeping route answers with (409) while no opt-in stands."""
    return (f"Nothing was kept: this would keep {what} under your account, and what you memorise and practise is "
            f"religious data, kept only after you opt in ({why}). Read the wording at GET /api/v1/qep/consent and "
            f"opt in by sending its fingerprint to POST /api/v1/qep/consent/opt-in; reading, the hidden verse, "
            f"similar verses and written recall work meanwhile and keep nothing.")


def append(key: str, entry: Dict[str, Any]) -> Dict[str, Any]:
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    if set(entry) - ENTRY_FIELDS or entry.get("action") not in ACTIONS:
        raise ValueError("an opt-in entry holds only its action, time, the wording's fingerprint and state")
    p = _store(key)
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        d = read_json_strict(p, dict, expect=dict) if p.exists() else {}
        d = {"key": key, "entries": _whole(d) + [entry]}           # review 2: never rewritten over a record not read
        atomic_write_json(p, d)
    return entry
