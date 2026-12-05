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
checked only for being on the roster (FU-963: nothing here verifies who signed).

F03 (W1972; the row W1767 found) - WHAT A RECORD CONCERNS. A GMP record may name one of its maker's own entities of this
platform as what it concerns (concerns_entity), as agreements and assets do (W1751): read for the maker by the route
(agreements.concerns_entity: another person's entity and an id that names none are refused with one sentence), kept on
the record, and read by the entity's Cockpit (GET /api/v1/vsb/{id}/domains lists the caller's own GMP records naming
that entity: concerning()). It is a note of which enterprise the record is about; it releases nothing and binds no one.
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


def add_signatory(signatory_id: str, name: str, role: str, added_by: str) -> Dict[str, Any]:
    if not all(str(x or "").strip() for x in (signatory_id, name, role, added_by)):
        return {"ok": False, "reason": "incomplete", "detail": "a QA signatory needs an id, a name, a role and who added them"}
    r = _load("roster")
    r[signatory_id] = {"name": name, "role": role, "added_by": added_by,
                       "added_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    _save("roster", r)
    return {"ok": True, "reason": "added", "detail": f"{signatory_id} is on the QA roster"}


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
                     **({"concerns_entity": concerns_entity} if concerns_entity else {})}       # F03 (W1972)
        atomic_write_json(_p("records"), recs)
    return {"ok": True, "record": recs[key], "reason": "submitted", "detail": "awaiting QA sign-off"}


def sign(record_id: str, signatory_id: str, approve: bool, note: str = "",
         requested_by: Optional[str] = None, owner_id: Optional[str] = None, admin: bool = False) -> Dict[str, Any]:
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
        rec.update(state=SIGNED if approve else REJECTED, signatory_id=signatory_id, signed_body_hash=rec["body_hash"],
               signed_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), note=note or None,
               #  ledger v17 (FU-963) - kept ON THE RECORD: the signatory id is a field of the request, checked
               #  for being on the roster. Nothing binds it to the account that sent the request, so the record
               #  does not establish who signed. `sign_requested_by` is that account, None when there was none.
               signer_identity_verified=False, sign_requested_by=requested_by)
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
