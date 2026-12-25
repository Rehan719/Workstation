"""GMP record QA sign-off — the human gate P3.23 names for the GMP/science specialist.

A GMP record (a batch record, a deviation, a CAPA) is not released until a QA signatory ON THE ROSTER signs it.
Modelled on api/scholar_review.py, the one domain gate already built, so the refusals keep the same three
distinctions: no QA signatory has been engaged at all; the signer is not on the roster; the record was never
submitted. A record whose text changed after signature is withheld again, because the signature no longer
covers what would be released. Signatures are recorded identities, never a trust score, and nothing here is a
regulatory determination.

W1713 (FU-1969, P4.1) - A RECORD IS ITS MAKER'S. With sign-in on, a record is kept under (its maker, its record id):
a second person who submits the same id makes a record of their own, and the first person's record, its state and its
body_hash are untouched; a read or a sign-off resolves within the caller's own records, and an administrator's within
anyone's, naming the owner (`owner`). A record from before this round, or made with sign-in off, carries no owner
and is kept under its bare id: with sign-in on it is an administrator's. submit and sign each read, change and write
the records under one hold of the store's lock, so two writers never lose each other's record. What is NOT per person:
the QA roster (the administrator's, one for the platform) and the signatory id, which is still a field of the request
checked only for being on the roster (FU-963: nothing here verifies who signed; W2301 below binds it).

F03 (W1972; the row W1767 found) - WHAT A RECORD CONCERNS. A GMP record may name one of its maker's own entities of this
platform as what it concerns (concerns_entity), as agreements and assets do (W1751): read for the maker by the route
(agreements.concerns_entity: another person's entity and an id that names none are refused with one sentence), kept on
the record, and read by the entity's Cockpit (GET /api/v1/vsb/{id}/domains lists the caller's own GMP records naming
that entity: concerning()). It is a note of which enterprise the record is about; it releases nothing and binds no one.

W2301 (SC01, P10.2) - A SIGNATORY ID IS BOUND TO ONE ACCOUNT, AND ONLY THAT ACCOUNT SIGNS AS IT. The administrator binds
each roster entry to one signed-in account (`account`); re-adding an id binds it afresh and keeps the entry it replaces
in its `history`, said "unbound on <date> by <admin>" (never overwritten). sign() refuses, as a fourth reason after the
three above, kept in their words and order (signatory_not_bound_to_caller): a call with no account behind it (sign-in
off: signing needs sign-in, so the signer can be bound to an account), and a caller who is not the account the id is
bound to - an administrator included. A record signed this way keeps `signed_by_account` and reads its identity as
"bound": the account that signed is the one bound to the id; who the person behind the account is, this platform does
not check. A record signed before W2301 keeps what it was written with (False, and FU-963's words). Nothing in this
module is a regulatory determination, and no model path may call sign() (test_w2301's census).
Review 1 of SC01: the binding holds the account's id (`account_id`, the user_id its tokens carry, W1198b) beside its
name, so an account later given the same name (after the bound one was removed) does not sign as the id; and a record
signed or rejected again keeps each earlier sign-off in `prior_signoffs`, so no sign-off's words - a pre-W2301 one's
False and FU-963's words included - are lost by a later one.
Review 2 of SC01: an AI tester's or a reviewer's account is never bound (the roster route refuses it) and never signs
(caller_never_signs, the fourth reason with NOT_A_SIGNER_SAID): no AI approves anything, whatever the roster holds.
"""
from __future__ import annotations

import hashlib
import time
from typing import Any, Dict, Optional, Tuple

from agentic_core.config import atomic_write_json, data_path, read_json_strict, store_lock

SIGNED, REJECTED, PENDING = "signed", "rejected", "pending_qa"


def _p(name: str):
    return data_path(f"science/gmp_{name}.json")


def _load(name: str) -> Dict[str, Any]:
    return read_json_strict(_p(name), missing={}, expect=dict)


def _save(name: str, d: Dict[str, Any]) -> None:
    with store_lock(_p(name)):
        atomic_write_json(_p(name), d)


#  W1713 (FU-1969) - where a record is kept: its bare id when it has no owner (sign-in off, or written before W1713),
#  else its owner and its id, joined by a character no id carries
_SEP = "\x1f"


def record_key(record_id: str, owner_id: Optional[str]) -> str:
    return f"{owner_id}{_SEP}{record_id}" if owner_id else str(record_id)


def find(recs: Dict[str, Any], record_id: str, owner_id: Optional[str], admin: bool = False) -> Optional[str]:
    """The key of the record RECORD_ID the caller may reach, or None. OWNER_ID None is sign-in off: the bare id.
    A person reaches their own; an administrator their own, else the unowned one of that id (named by `owner`
    otherwise)."""
    k = record_key(record_id, owner_id)
    if k in recs:
        return k
    if admin and owner_id and str(record_id) in recs:
        return str(record_id)
    return None


def _hash(body: str) -> str:
    return hashlib.sha256(str(body or "").encode("utf-8")).hexdigest()


#  W2301 (P10.2) - what is said of an id bound to no account (added with sign-in off), and of a sign-off asked with no
#  account behind it
UNBOUND_SAID = "it is bound to no account, so it cannot sign until an administrator binds it to one with sign-in on"
SIGN_IN_NEEDED_SAID = "signing a GMP record needs sign-in, so the signer can be bound to an account"
NOT_BOUND = "signatory_not_bound_to_caller"
#  review 2 of SC01 - an AI tester's or a reviewer's account is never a QA signatory: no AI approves anything, and a
#  reviewer's account is given no act that releases a record (W1672)
NOT_A_SIGNER_SAID = ("an AI tester's or a reviewer's account never signs a GMP record, so a QA signatory id is never "
                     "bound to one")


def add_signatory(signatory_id: str, name: str, role: str, added_by: str,
                  account: Optional[str] = None, account_id: Optional[str] = None) -> Dict[str, Any]:
    """W2301 (P10.2) - ACCOUNT is the account the id is bound to (None: bound to none, as with sign-in off). An id
    already on the roster is bound afresh: the entry it replaces is kept in `history`, said "unbound on <date> by
    <admin>". The whole read-modify-write is one hold of the roster's lock, so two binds never lose each other.
    ACCOUNT_ID (review 1) is that account's user_id: with it, only the account holding that id signs as the signatory."""
    if not all(str(x or "").strip() for x in (signatory_id, name, role, added_by)):
        return {"ok": False, "reason": "incomplete", "detail": "a QA signatory needs an id, a name, a role and who added them"}
    account = str(account).strip() if account is not None and str(account).strip() else None
    account_id = str(account_id) if account and account_id is not None and str(account_id) else None
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with store_lock(_p("roster")):
        r = _load("roster")
        prev = r.get(signatory_id)
        history = list(prev.get("history") or []) if isinstance(prev, dict) else []
        if isinstance(prev, dict):
            history.append({**{k: v for k, v in prev.items() if k != "history"},
                            "account": prev.get("account"), "unbound_on": now[:10], "unbound_by": added_by,
                            "said": f"unbound on {now[:10]} by {added_by}"})
        r[signatory_id] = {"name": name, "role": role, "added_by": added_by, "added_at": now, "account": account,
                           **({"account_id": account_id} if account_id else {}),
                           **({"history": history} if history else {})}
        atomic_write_json(_p("roster"), r)
    return {"ok": True, "reason": "added", "account": account,
            "detail": (f"{signatory_id} is on the QA roster, bound to the account {account!r}: only that account can "
                       f"sign as it" if account else f"{signatory_id} is on the QA roster; {UNBOUND_SAID}")}


def _binding3102(owner_id: str) -> Dict[str, Any]:
    """W3102 (FU-2314) - a new record's maker by account id (auth/owner_ids.binding: the account holding the maker's
    name as it submits); the waiting list reads it (api/waiting._gmp)."""
    from agentic_core.auth import owner_ids as _oi
    return _oi.binding(owner_id)


def submit(record_id: str, kind: str, body: str, owner_id: Optional[str] = None,
           concerns_entity: Optional[str] = None) -> Dict[str, Any]:
    """W1713 (FU-1969) - OWNER_ID is the maker (None with sign-in off): the record is kept under it, and the whole
    read-modify-write is one hold of the store's lock. F03 (W1972): CONCERNS_ENTITY, already read for the maker by the
    route, is kept on the record (none named: no field)."""
    if not str(record_id or "").strip() or not str(body or "").strip():
        return {"ok": False, "record": None, "reason": "incomplete", "detail": "a GMP record has an id and a body"}
    if _SEP in str(record_id):
        return {"ok": False, "record": None, "reason": "incomplete", "detail": "a GMP record id carries no control character"}
    key = record_key(record_id, owner_id)
    with store_lock(_p("records")):
        recs = _load("records")
        recs[key] = {"record_id": record_id, "kind": str(kind or "batch_record"), "body": body,
                     "body_hash": _hash(body), "state": PENDING,
                     "submitted_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                     **({"owner_id": owner_id} if owner_id else {}),
                     **(_binding3102(owner_id) if owner_id else {}),        # W3102 - its maker's account id
                     **({"concerns_entity": concerns_entity} if concerns_entity else {})}       # F03 (W1972)
        atomic_write_json(_p("records"), recs)
    return {"ok": True, "record": recs[key], "reason": "submitted", "detail": "awaiting QA sign-off"}


def sign(record_id: str, signatory_id: str, approve: bool, note: str = "",
         requested_by: Optional[str] = None, owner_id: Optional[str] = None, admin: bool = False,
         requested_by_id: Optional[str] = None, caller_never_signs: bool = False) -> Dict[str, Any]:
    """REQUESTED_BY is the signed-in account that asks (None: sign-in off, or no account). W2301: only the account the
    signatory id is bound to signs as it; an administrator is not exempt, and with no account nothing is signed.
    REQUESTED_BY_ID (review 1) is that account's user_id: an entry bound with an account_id signs only for it.
    CALLER_NEVER_SIGNS (review 2): the caller's account is an AI tester's or a reviewer's, refused as the fourth reason
    whatever the roster binds."""
    roster = _load("roster")
    if not roster:
        return {"ok": False, "record": None, "reason": "no_qa_engaged",
                "detail": ("No QA signatory is on the roster, so no GMP record can be released and every one stays "
                           "withheld. This is the designed state until the Owner engages QA - not a lookup failure.")}
    if signatory_id not in roster:
        return {"ok": False, "record": None, "reason": "signatory_not_on_roster",
                "detail": f"{signatory_id!r} is not on the QA roster; release is by recorded identity only"}
    #  W1713 (FU-1969) - within the caller's own records, read, changed and written under one hold of the lock
    with store_lock(_p("records")):
        recs = _load("records")
        key = find(recs, record_id, owner_id, admin)
        rec = recs.get(key) if key is not None else None
        if not rec:
            return {"ok": False, "record": None, "reason": "not_submitted",
                    "detail": f"No GMP record {record_id!r} was submitted"}
        #  W2301 (P10.2) - THE FOURTH REASON: the caller must be the account the id is bound to. The roster is read again
        #  under its own lock, held to the write, so a rebind between the first read and here is seen
        caller = str(requested_by).strip() if requested_by is not None and str(requested_by).strip() else None
        if caller is None:
            return {"ok": False, "record": None, "reason": NOT_BOUND, "detail": SIGN_IN_NEEDED_SAID}
        if caller_never_signs:
            return {"ok": False, "record": None, "reason": NOT_BOUND, "detail": NOT_A_SIGNER_SAID}
        with store_lock(_p("roster")):
            entry = _load("roster").get(signatory_id)
            bound = entry.get("account") if isinstance(entry, dict) else None
            from agentic_core.auth import owner_ids as _oi
            if not bound or entry.get(_oi.RETURNED_NO_AUTHORITY):     # review 1 of G82: a returned place signs nothing
                return {"ok": False, "record": None, "reason": NOT_BOUND,
                        "detail": f"the signatory id {signatory_id} is on the roster, but {UNBOUND_SAID}"}
            if bound != caller or (entry.get("account_id") is not None
                                   and str(requested_by_id or "") != str(entry.get("account_id"))):
                #  review 1 of SC01 - the name and the account's id: an account given the bound name after the bound
                #  one was removed is another account
                return {"ok": False, "record": None, "reason": NOT_BOUND,
                        "detail": (f"the signatory id {signatory_id} is bound to another account; only that account "
                                   f"can sign as it")}
            #  review 1 of SC01 - a sign-off over an earlier one keeps the earlier one, in its own words (a pre-W2301
            #  record's False and requester included): nothing a signer wrote is overwritten
            if rec.get("signatory_id"):
                rec["prior_signoffs"] = list(rec.get("prior_signoffs") or []) + [
                    {k: rec.get(k) for k in ("state", "signatory_id", "signed_at", "signed_body_hash", "note",
                                             "signer_identity_verified", "sign_requested_by", "signed_by_account")
                     if k in rec}]
            rec.update(state=SIGNED if approve else REJECTED, signatory_id=signatory_id,
                       signed_body_hash=rec["body_hash"],
                       signed_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), note=note or None,
                       #  ledger v17 (FU-963), then W2301: kept ON THE RECORD. The signatory id is bound to the account
                       #  that signed ("bound", a word, never True: who the person behind the account is, nothing here
                       #  checks). A record signed before W2301 keeps False and its own words.
                       signer_identity_verified="bound", sign_requested_by=caller, signed_by_account=caller)
            atomic_write_json(_p("records"), recs)
    return {"ok": True, "record": rec, "reason": "signed" if approve else "rejected", "detail": f"recorded by {signatory_id}"}


def concerning(entity_id: str, owner_id: Optional[str]) -> list:
    """F03 (W1972) - the caller's own records that name ENTITY_ID as what they concern, as an entity's Cockpit lists
    them: id, kind, state and when submitted; never the body (a body is shown only where QA released it, by released()).
    OWNER_ID None is sign-in off: the records kept without an owner (the one person's). An administrator lists their own,
    as for agreements and assets."""
    out = []
    for rec in _load("records").values():
        if not isinstance(rec, dict) or rec.get("concerns_entity") != entity_id:
            continue
        if (rec.get("owner_id") or None) != (owner_id or None):
            continue
        out.append({"record_id": rec.get("record_id"), "kind": rec.get("kind"), "state": rec.get("state"),
                    "submitted_at": rec.get("submitted_at"), "concerns_entity": entity_id})
    return sorted(out, key=lambda r: (str(r.get("submitted_at") or ""), str(r.get("record_id") or "")))


def lookup(record_id: str, owner_id: Optional[str] = None, admin: bool = False) -> Optional[Dict[str, Any]]:
    """W1713 (FU-1969) - the record RECORD_ID within the caller's reach (find's rule), or None."""
    recs = _load("records")
    key = find(recs, record_id, owner_id, admin)
    return recs.get(key) if key is not None else None


def released(record_id: str, owner_id: Optional[str] = None, admin: bool = False) -> Tuple[Optional[str], str, str]:
    """(body or None, state, why). A surface shows the record's body ONLY when this returns one.
    W1713 (FU-1969): resolved within the caller's own records (lookup)."""
    if not _load("roster"):
        return (None, "withheld", "No QA signatory is engaged, so no GMP record is released.")
    rec = lookup(record_id, owner_id, admin)
    if not rec:
        return (None, "withheld", "This record was never submitted for QA sign-off.")
    if rec.get("state") == SIGNED:
        if rec.get("signed_body_hash") != rec.get("body_hash"):
            return (None, "withheld", "Signed, but the text changed after signature, so the signature no longer covers it.")
        return (rec["body"], SIGNED, f"Signed off by {rec.get('signatory_id')} on {str(rec.get('signed_at'))[:10]}.")
    if rec.get("state") == REJECTED:
        return (None, "withheld", "QA rejected this record, so it is not released.")
    return (None, "withheld", "Awaiting QA sign-off; not released until signed.")


#  G83 (FU-2820, P10.25 clause 1) - THE GMP PANEL'S READ (HS-7, the holds register's H69, numbered at G83's landing).
#  Who reads it: the administrator, and an account bound to a QA signatory id on the roster (its name and, where the
#  binding holds one, its account id); an AI tester's or a reviewer's account never, whatever the roster says. Anyone
#  else reads nothing (the route answers them as a path that does not exist). What it holds: the roster (each id, its
#  name, its role, the account it is bound to or that it is bound to none, and how many earlier bindings its history
#  keeps) and the records within the reader's reach (the administrator's: every record; a signatory's: their own, as
#  sign() resolves them), each with its id, kind, state, maker, dates and who signed it; NEVER a record's body (a body is
#  shown only where QA released it, by released()). Nothing here is a regulatory determination, a certification or an
#  approval: the words are the record's state as kept.
PANEL_SAID = ("The roster and the records as they are kept, with who signed each. A record's text is shown only once a "
              "signatory on the roster has signed it, through its own read. Nothing here is a regulatory determination: "
              "a signature records that the account bound to a signatory id signed, not who the person is.")


def bound_ids(user_id: Optional[str]) -> list:
    """The roster ids bound to this account, read by its account id (the binding's account_id, review 1 of SC01),
    never by its name: an entry bound before the binding kept an id (or bound to none) makes no one a panel reader,
    and still signs only as sign() decides."""
    if user_id is None or not str(user_id):
        return []
    return sorted(sid for sid, e in _load("roster").items()
                  if isinstance(e, dict) and e.get("account_id") is not None and str(e["account_id"]) == str(user_id))


def panel(owner_id: Optional[str], admin: bool, bound: list) -> Dict[str, Any]:
    """The panel's answer for a reader (the route has decided who reads): ADMIN every record, else the reader's own
    (OWNER_ID's); BOUND the ids the reader signs as."""
    roster = []
    for sid, e in sorted(_load("roster").items()):
        if not isinstance(e, dict):
            continue
        roster.append({"signatory_id": sid, "name": e.get("name"), "role": e.get("role"),
                       "account": e.get("account"), "bound": bool(e.get("account")),
                       "added_at": e.get("added_at"), "earlier_bindings": len(e.get("history") or [])})
    records = []
    for rec in _load("records").values():
        if not isinstance(rec, dict):
            continue
        if not admin and (rec.get("owner_id") or None) != (owner_id or None):
            continue
        changed = rec.get("state") == SIGNED and rec.get("signed_body_hash") != rec.get("body_hash")
        records.append({"record_id": rec.get("record_id"), "kind": rec.get("kind"), "state": rec.get("state"),
                        "owner": rec.get("owner_id"), "submitted_at": rec.get("submitted_at"),
                        "signatory_id": rec.get("signatory_id"), "signed_at": rec.get("signed_at"),
                        "signed_by_account": rec.get("signed_by_account"),
                        "text_changed_after_signing": changed,
                        "concerns_entity": rec.get("concerns_entity")})
    records.sort(key=lambda r: (str(r.get("submitted_at") or ""), str(r.get("owner") or ""), str(r.get("record_id"))))
    return {"roster": roster, "records": records, "reader": {"administrator": bool(admin), "signs_as": list(bound)},
            "engaged": bool(roster), "said": PANEL_SAID}
