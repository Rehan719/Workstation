"""A RECORD THAT IS NO ONE'S, RETURNED TO ITS PERSON (merged round G58; FU-2424, the Owner's decision C2 of 11 Dec
2026: "an administrator may return one record to one account only with a recorded reason and that person's own
confirmation from their account; it is never done by machine").

W3102 review 1 made a record that states no time, in a store many people write, no one's (owner_ids.STATED_ONLY): a
later holder of a reused name cannot take it, and neither could its real owner. This is the one path back, in two acts
by two people, each recorded:

1. AN ADMINISTRATOR OFFERS ONE RECORD TO ONE ACCOUNT (POST /api/v1/admin/record-returns): the store (one of RETURNABLE),
   the record's id, the account's name, and a typed reason (REASON_MIN to REASON_MAX characters). Refused (nothing
   written) unless the caller is an administrator acting as a person (owner_ids.person_refusal: never a loop principal,
   a model or an issued key), the record is there and is NO ONE'S now (owned_by over STATED_ONLY answers no account),
   and the account is a person's (not an administrator's, a child's, a reviewer's or a revoked or suspended one). The
   offer is appended to OFFERS and a line to the admin actions history (qep_admin.record: who, on whom, the act).
2. THE PERSON CONFIRMS IT FROM THEIR OWN ACCOUNT (POST /api/v1/auth/record-returns/{id}/confirm, with the fixed words
   CONFIRM_WORDS typed back), or declines it. Only the account the offer names, signed in as a person (never a key), may;
   only then is the record bound to that account (the three keys of owner_ids: its id, the basis RETURNED and when),
   under the store's own lock, and only while it is still no one's. The confirmation is recorded on the offer and in the
   admin actions history. Nothing else is changed: the record's words, its time and its name stay as they are.

NEVER BY MACHINE: nothing here runs on a schedule, and no other module binds a record by this path. A WEEK ENTRY (the
wellbeing record) is bound only by its writer's own word, which step 2 is. What a person is shown before confirming is
the store's label, the record's id and its stated time and what SUMMARY names (never its text), so no one reads another
person's words by being offered them.
"""
from __future__ import annotations

import time
import uuid
from typing import Any, Callable, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from agentic_core.auth import core

OFFERS = "record_returns.json"
REASON_MIN, REASON_MAX = 10, 500
CONFIRM_WORDS = "this record is mine"
RETURNED = ("returned by an administrator with a recorded reason and confirmed by the person from their own account "
            "(the Owner's decision C2, G58)")
OFFERED, CONFIRMED, DECLINED = "offered", "confirmed", "declined"
NOT_FOUND = "No record of that store has that id, so nothing was offered."
NOT_NO_ONES = "That record is someone's already, so it is not offered to anyone; nothing was written."
NOT_A_PERSON = "That account is not a person's own account (an administrator's, a child's, a reviewer's, a revoked or "\
               "suspended one, or no account), so nothing was offered."
NO_OFFER = "No offer of yours has that id."
TYPE_BACK = f"Not done: type \"{CONFIRM_WORDS}\" to confirm that this record is yours. Nothing was changed."


def _wellbeing() -> Dict[str, Any]:
    from agentic_core.api import wellbeing as w
    return {"label": "a week entry (My Week)", "path": w._store_path, "rows": lambda d: d.get("entries"),
            "empty": lambda: {"entries": []}, "id": "id", "owner": "owner", "summary": ("week", "written_at")}


def _care_holds() -> Dict[str, Any]:
    from agentic_core.care import hold as h
    return {"label": "a held care score", "path": h._holds_path, "rows": lambda d: d, "empty": list,
            "id": "hold_id", "owner": "owner", "summary": ("tool", "made_at", "state")}


#  the stores a record may be returned from (each read whole and written whole under its own lock)
RETURNABLE: Dict[str, Callable[[], Dict[str, Any]]] = {
    "wellbeing_entries": _wellbeing,
    "care_holds": _care_holds,
}


def _offers_path():
    from agentic_core.config import data_path
    return data_path(OFFERS)


def _read_offers() -> List[Dict[str, Any]]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        rows = read_json_strict(_offers_path(), list, expect=list)
    except StoreUnavailable as exc:
        raise HTTPException(status_code=503, detail=f"the offers could not be read whole ({exc.problem}); nothing "
                                                    "was changed") from None
    return [r for r in rows if isinstance(r, dict)]


def _write_offers(rows: List[Dict[str, Any]]) -> None:
    from agentic_core.config import atomic_write_json
    p = _offers_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(p, rows)


def _store(key: str) -> Dict[str, Any]:
    if key not in RETURNABLE:
        raise HTTPException(status_code=422, detail="the store is one of: " + ", ".join(sorted(RETURNABLE)))
    return RETURNABLE[key]()


def _read_store(st: Dict[str, Any]):
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        doc = read_json_strict(st["path"](), st["empty"], expect=type(st["empty"]()))
    except StoreUnavailable as exc:
        raise HTTPException(status_code=503, detail=f"the store could not be read whole ({exc.problem}); nothing was "
                                                    "changed") from None
    rows = st["rows"](doc)
    if not isinstance(rows, list):
        raise HTTPException(status_code=503, detail="the store could not be read whole; nothing was changed")
    return doc, rows


def _find(rows: list, st: Dict[str, Any], record_id: str) -> Optional[dict]:
    return next((r for r in rows if isinstance(r, dict) and str(r.get(st["id"])) == str(record_id)), None)


def no_ones(rec: Any, st: Dict[str, Any]) -> bool:
    """Whether a record is no one's now: bound to no account, or not bound and no account by the rule over its stated
    time alone (STATED_ONLY)."""
    from agentic_core.auth import owner_ids as oi
    return isinstance(rec, dict) and oi.owned_by(rec, st["owner"], oi.STATED_ONLY) is None


def _a_person(acct: Any) -> bool:
    """A person's own account: not the administrator's, a reviewer's, a review account's, a child's, a loop
    principal's or a machine's (owner_ids.person_refusal), and not revoked or suspended."""
    from agentic_core.auth import owner_ids as oi
    return (isinstance(acct, dict) and isinstance(acct.get("user_id"), str) and acct.get("role") != "admin"
            and not core.is_reviewer(acct) and core._review_kind_of(acct) is None and not core.is_child_account(acct)
            and not core.access_revoked(acct) and not core.is_suspended(acct) and oi.person_refusal(acct) is None)


def _person_act(user: Any) -> str:
    from agentic_core.auth import owner_ids as oi
    if not core.auth_enabled():
        raise HTTPException(status_code=409, detail="With sign-in off there is one person and no record to return.")
    why = oi.person_refusal(user)
    if why:
        raise HTTPException(status_code=403, detail=why)
    return str(user.get("user_id"))


def offer(admin: dict, store: str, record_id: str, account: str, reason: str) -> Dict[str, Any]:
    """Step 1 (see the module's words): the administrator's offer, recorded; nothing is bound."""
    from agentic_core.api import qep_admin
    from agentic_core.config import store_lock
    by = _person_act(admin)
    st = _store(store)
    reason = " ".join(str(reason or "").split())
    if not REASON_MIN <= len(reason) <= REASON_MAX:
        raise HTTPException(status_code=422, detail=f"a reason of {REASON_MIN} to {REASON_MAX} characters is typed; "
                                                    "nothing was offered")
    _doc, rows = _read_store(st)
    rec = _find(rows, st, record_id)
    if rec is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    if not no_ones(rec, st):
        raise HTTPException(status_code=409, detail=NOT_NO_ONES)
    acct = core._get_user_strict(str(account))
    if not _a_person(acct):
        raise HTTPException(status_code=422, detail=NOT_A_PERSON)
    o = {"id": "rr-" + uuid.uuid4().hex[:12], "store": store, "record_id": str(record_id),
         "account_id": acct["user_id"], "reason": reason, "offered_by": by,
         "offered_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "state": OFFERED,
         "answered_at": None}
    with store_lock(_offers_path()):
        rows_ = _read_offers()
        if any(r.get("store") == store and r.get("record_id") == str(record_id) and r.get("state") == OFFERED
               for r in rows_):
            raise HTTPException(status_code=409, detail="That record is offered already; nothing was written.")
        rows_.append(o)
        _write_offers(rows_)
    qep_admin.record(str(admin.get("username")), str(acct.get("username")), "record_return_offered",
                     None, {"offer": o["id"], "store": store, "record_id": str(record_id), "reason": reason})
    return o


def _shown(o: Dict[str, Any]) -> Dict[str, Any]:
    st = RETURNABLE[o["store"]]()
    out = {"id": o["id"], "store": o["store"], "what": st["label"], "record_id": o["record_id"], "reason": o["reason"],
           "offered_at": o["offered_at"], "state": o["state"]}
    try:
        _doc, rows = _read_store(st)
        rec = _find(rows, st, o["record_id"])
        out["record"] = {k: rec.get(k) for k in st["summary"]} if isinstance(rec, dict) else None
    except HTTPException:
        out["record"] = None
    return out


def mine(user: dict) -> Dict[str, Any]:
    uid = _person_act(user)
    return {"offers": [_shown(o) for o in _read_offers() if o.get("account_id") == uid and o.get("state") == OFFERED],
            "confirm_words": CONFIRM_WORDS}


def answer(user: dict, offer_id: str, accept: bool, confirm: Optional[str]) -> Dict[str, Any]:
    """Step 2 (see the module's words): the person's own confirmation binds the record; a decline binds nothing."""
    from agentic_core.api import qep_admin
    from agentic_core.auth import owner_ids as oi
    from agentic_core.config import atomic_write_json, store_lock
    uid = _person_act(user)
    with store_lock(_offers_path()):
        rows_ = _read_offers()
        o = next((r for r in rows_ if r.get("id") == str(offer_id) and r.get("account_id") == uid
                  and r.get("state") == OFFERED), None)
        if o is None:
            raise HTTPException(status_code=404, detail=NO_OFFER)
        if accept:
            if confirm != CONFIRM_WORDS:
                raise HTTPException(status_code=409, detail=TYPE_BACK)
            st = RETURNABLE[o["store"]]()
            p = st["path"]()
            with store_lock(p):
                doc, rows = _read_store(st)
                rec = _find(rows, st, o["record_id"])
                if rec is None or not no_ones(rec, st):
                    raise HTTPException(status_code=409, detail=NOT_NO_ONES)
                rec.update({oi.ENTITY_ACCOUNT: uid, oi.ENTITY_BASIS: RETURNED,
                            oi.ENTITY_BOUND_AT: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
                atomic_write_json(p, doc)
        o["state"] = CONFIRMED if accept else DECLINED
        o["answered_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        _write_offers(rows_)
    me = str(user.get("username"))
    qep_admin.record(me, me, "record_return_" + o["state"], None, {"offer": o["id"], "store": o["store"],
                                                                   "record_id": o["record_id"]})
    return {"id": o["id"], "state": o["state"],
            "said": ("The record is now bound to your account." if accept else
                     "You declined it: the record stays no one's.")}


#  G58 review 1 - the administrator's typed reason for an offer to a person says why the record is THEIRS, so it is
#  about them: an offer to the erased account keeps no word of it (the id alone was taken out, and the reason stayed)
ERASED_REASON = "taken out with the account it was offered to"


def erase_hook(name, acct) -> int:
    """The erasure's row: offers to or by the erased account have its id taken out ("an erased account"), and an offer
    to it has its typed reason taken out too (ERASED_REASON)."""
    uid = (acct or {}).get("user_id") if isinstance(acct, dict) else None
    if not uid or not _offers_path().exists():
        return 0
    from agentic_core.config import store_lock
    n = 0
    to_them = set()
    with store_lock(_offers_path()):
        rows_ = _read_offers()
        for r in rows_:
            if r.get("account_id") == uid:
                to_them.add(r.get("id"))
                r["reason"] = ERASED_REASON                 # G58 review 1 - the words about the person go too
            for f in ("account_id", "offered_by"):
                if r.get(f) == uid:
                    r[f] = "an erased account"
                    n += 1
        if n:
            _write_offers(rows_)
    _reason_out_of_the_history(to_them)
    return n


def _reason_out_of_the_history(offer_ids) -> None:
    """G58 review 1 - the admin actions history's line of each offer to the erased account keeps the act, its time and
    the offer's id, never the typed reason (that history's own erasure row replaces only the names)."""
    import json
    import os
    from agentic_core.api import qep_admin
    from agentic_core.config import store_lock
    p = qep_admin.actions_path()
    if not offer_ids or not p.exists():
        return
    with store_lock(p):
        out, changed = [], False
        for raw in p.read_text(encoding="utf-8").splitlines():
            try:
                rec = json.loads(raw)
            except ValueError:
                out.append(raw)
                continue
            after = rec.get("after") if isinstance(rec, dict) else None
            if (isinstance(after, dict) and after.get("offer") in offer_ids and "reason" in after
                    and after["reason"] != ERASED_REASON):
                rec["after"] = {**after, "reason": ERASED_REASON}
                raw, changed = json.dumps(rec, ensure_ascii=False, sort_keys=True), True
            out.append(raw)
        if changed:
            tmp = p.with_suffix(p.suffix + ".tmp")
            tmp.write_text("".join(x + "\n" for x in out), encoding="utf-8")
            os.replace(tmp, p)


# ── the routes ──────────────────────────────────────────────────────────────────────────────────────────────────────
router = APIRouter(tags=["auth"])


class OfferIn(BaseModel):
    model_config = {"extra": "forbid"}
    store: str = Field(max_length=40)
    record_id: str = Field(max_length=80)
    account: str = Field(max_length=254)
    reason: str = Field(max_length=REASON_MAX + 100)


class AnswerIn(BaseModel):
    model_config = {"extra": "forbid"}
    confirm: Optional[str] = Field(None, max_length=80)


@router.post("/api/v1/admin/record-returns")
async def record_return_offer(body: OfferIn, admin: dict = Depends(core.require_admin)):
    """FU-2424 - an administrator offers one record that is no one's to one account, with a typed reason."""
    return offer(admin, body.store, body.record_id, body.account, body.reason)


@router.get("/api/v1/auth/record-returns")
async def record_returns_mine(user: dict | None = Depends(core.get_current_user)):
    """FU-2424 - the offers made to the signed-in person, waiting for their answer."""
    return mine(user)


@router.post("/api/v1/auth/record-returns/{offer_id}/confirm")
async def record_return_confirm(offer_id: str, body: AnswerIn, user: dict | None = Depends(core.get_current_user)):
    """FU-2424 - the person confirms the record is theirs (the fixed words typed back): it is bound to their account."""
    return answer(user, offer_id, True, body.confirm)


@router.post("/api/v1/auth/record-returns/{offer_id}/decline")
async def record_return_decline(offer_id: str, user: dict | None = Depends(core.get_current_user)):
    """FU-2424 - the person declines: nothing is bound."""
    return answer(user, offer_id, False, None)
