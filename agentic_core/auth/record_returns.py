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

G82 (FU-2925) - EVERY STORE WHOSE UNTIMED RECORDS ARE NO ONE'S IS A ROW (owner_ids.STATED_ONLY's readers): beside the
week entries and the held care scores, the three rosters (clinical, scholars', QA), the GMP records, the capital fund's
requests and its allocations, a change's submitter and the kept questions. Each is read whole, and written under its own
lock, as before. A record kept BESIDE A NAME (a roster entry, a GMP record, a request, a change, a kept question) is
offered only to the account that holds that name now (NOT_THE_NAMED): binding it to another account would open nothing
to them, since those stores read the name and the id. A roster entry is a place, not a paper: its return opens the place
the entry already names to nobody (review 1 of G82): it is that account's record, and the authority is granted
afresh by whoever grants it.
"""
from __future__ import annotations

import time
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple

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
NOT_THE_NAMED = ("That record is kept beside a name, so it is offered only to the account that holds that name now; "
                 "nothing was written.")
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


#  ── G82 (FU-2925): the other stores ──────────────────────────────────────────────────────────────────────────────
#  A row says "each": the (id, the mapping that is bound, the view the ownership rule reads) of every record it holds;
#  "named": the record is kept beside that name; "bind": how the account's id is stamped (else owner_ids' three keys).
Found = Tuple[str, Dict[str, Any], Dict[str, Any]]


def _entry_view(name: Any, entry: Dict[str, Any], made_at: Any) -> Dict[str, Any]:
    """A roster entry as owner_ids.entry_is_mine reads it: its name, the time it states, and its account id if it has one."""
    from agentic_core.auth import owner_ids as oi
    view = {"owner_id": name, "made_at": made_at}
    if "account_id" in entry:
        view[oi.ENTITY_ACCOUNT] = str(entry["account_id"]) if entry["account_id"] else None
    return view


def _bind_entry(rec: Dict[str, Any], uid: str) -> None:
    #  review 1 of G82 - the entry is the person's record (their erasure and export find it by the id), never a grant:
    #  a returned place opens nothing until whoever grants it grants it afresh (owner_ids.RETURNED_NO_AUTHORITY)
    from agentic_core.auth import owner_ids as oi
    rec["account_id"] = uid
    rec[oi.RETURNED_NO_AUTHORITY] = True


def _roster_row(label: str, path: Callable[[], Any], name_of: Callable[[str, dict], Any]) -> Dict[str, Any]:
    return {"label": label, "path": path, "empty": dict, "owner": "owner_id", "named": True, "bind": _bind_entry,
            "summary": ("role", "added_at"),
            "each": lambda d: [(k, e, _entry_view(name_of(k, e), e, e.get("added_at"))) for k, e in d.items()
                               if isinstance(e, dict)]}


def _clinical_roster() -> Dict[str, Any]:
    from agentic_core.care import hold as h
    return _roster_row("a place on the roster of clinical reviewers", h._roster_path, lambda k, e: k)


def _scholar_roster() -> Dict[str, Any]:
    from agentic_core.api import scholar_review as s
    return _roster_row("a place on the scholars' roster", s._roster_path, lambda k, e: k)


def _qa_roster() -> Dict[str, Any]:
    from agentic_core.science import gmp_signoff as g
    return _roster_row("a QA signatory's place on the GMP roster", lambda: g._p("roster"), lambda k, e: e.get("account"))


def _gmp_records() -> Dict[str, Any]:
    from agentic_core.science import gmp_signoff as g
    return {"label": "a GMP record", "path": lambda: g._p("records"), "empty": dict, "owner": "owner_id", "named": True,
            "summary": ("kind", "state", "submitted_at"),
            "each": lambda d: [(str(r.get("record_id") or k), r, r) for k, r in d.items()
                               if isinstance(r, dict) and r.get("owner_id")]}


def _fund_allocations() -> Dict[str, Any]:
    from agentic_core.api import capital_fund as f
    return {"label": "a capital fund allocation you asked for", "path": lambda: f._FUND_STORE, "empty": dict,
            "owner": "requested_by", "named": True, "summary": ("allocated_at", "record_state"),
            "each": lambda d: [(str(r.get("allocation_id")), r, r) for r in d.get("allocations") or []
                               if isinstance(r, dict) and r.get("requested_by_verified") is True]}


def _change_path(record_id: str):
    from agentic_core.api import change_control as c
    if not c._valid_cca_id(record_id):
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return c._cca_path(record_id)


def _changes() -> Dict[str, Any]:
    #  a change whose submitter's name no sign-in checked (submitted_by_verified not true) names no person: not here
    return {"label": "a change you submitted", "path_for": _change_path, "empty": dict, "owner": "submitted_by",
            "named": True, "summary": ("change_type", "status", "submitted_at"),
            "each": lambda d: [(str(d.get("cca_id")), d, d)] if d.get("submitted_by_verified") is True else []}


def _fund_requests() -> Dict[str, Any]:
    def each(d: dict) -> List[Found]:
        from agentic_core.economy import governance as gov
        asked = d.get("fund_request")
        if (d.get("vsb_id") != gov.FUND_ENTITY_ID or not isinstance(asked, dict)
                or asked.get("requested_by_verified") is not True):
            return []
        #  the time the fund's own list reads (capital_fund._request_view): the first request's, else the change's
        view = {**asked, "requested_at": asked.get("first_requested_at") or d.get("submitted_at")}
        return [(str(d.get("cca_id")), asked, view)]
    return {"label": "a request to the capital fund", "path_for": _change_path, "empty": dict, "owner": "requested_by",
            "named": True, "summary": ("domain", "first_requested_at"), "each": each}


def _kept_questions() -> Dict[str, Any]:
    from agentic_core.api import kept as k
    return {"label": "a kept question", "owner": "owner_id", "named": True, "summary": ("agent", "when"),
            "take": k.returnable, "put": k.returned_to}


#  the stores a record may be returned from (each read whole and written whole under its own lock)
RETURNABLE: Dict[str, Callable[[], Dict[str, Any]]] = {
    "wellbeing_entries": _wellbeing,
    "care_holds": _care_holds,
    "clinical_roster": _clinical_roster,
    "scholar_roster": _scholar_roster,
    "qa_roster": _qa_roster,
    "gmp_records": _gmp_records,
    "fund_requests": _fund_requests,
    "fund_allocations": _fund_allocations,
    "changes": _changes,
    "kept_questions": _kept_questions,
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


def _path(st: Dict[str, Any], record_id: str):
    return st["path_for"](str(record_id)) if "path_for" in st else st["path"]()


def _read_store(st: Dict[str, Any], record_id: str = ""):
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        doc = read_json_strict(_path(st, record_id), st["empty"], expect=type(st["empty"]()))
    except StoreUnavailable as exc:
        raise HTTPException(status_code=503, detail=f"the store could not be read whole ({exc.problem}); nothing was "
                                                    "changed") from None
    if "each" in st:
        return doc, st["each"](doc)
    rows = st["rows"](doc)
    if not isinstance(rows, list):
        raise HTTPException(status_code=503, detail="the store could not be read whole; nothing was changed")
    return doc, rows


def _find(rows: list, st: Dict[str, Any], record_id: str, name: Any = None) -> Optional[Tuple[dict, dict]]:
    """(the mapping that is bound, the view the rule reads) of the record of that id, or None. Two people's GMP records may
    carry one id: the one kept beside NAME is taken first."""
    if "each" not in st:
        rows = [(str(r.get(st["id"])), r, r) for r in rows if isinstance(r, dict)]
    got = [(r, v) for rid, r, v in rows if rid == str(record_id)]
    return next((x for x in got if name is not None and x[1].get(st["owner"]) == name), got[0] if got else None)


def _take(st: Dict[str, Any], record_id: str, name: Any = None) -> Optional[Tuple[dict, dict]]:
    if "take" in st:
        rec = st["take"](str(record_id))
        return (rec, rec) if rec is not None else None
    return _find(_read_store(st, record_id)[1], st, record_id, name)


def no_ones(rec: Any, st: Dict[str, Any]) -> bool:
    """Whether a record is no one's now: bound to no account, or not bound and no account by the rule over its stated
    time alone (STATED_ONLY)."""
    from agentic_core.auth import owner_ids as oi
    if not isinstance(rec, dict) or oi.owned_by(rec, st["owner"], oi.STATED_ONLY) is not None:
        return False
    #  G82 - "no account" is also what the rule answers while the accounts cannot be read whole: that is not no one's
    if not oi.is_bound(rec) and oi.made_at_any(rec, oi.STATED_ONLY) is not None:
        try:
            oi.account_for_name(rec.get(st["owner"]), oi.made_at_any(rec, oi.STATED_ONLY))
        except oi.Unread:
            raise HTTPException(status_code=503, detail="whose record it is could not be read whole; nothing was "
                                                        "changed") from None
    return True


def _named_so(view: dict, st: Dict[str, Any], username: Any) -> bool:
    return not st.get("named") or (bool(username) and view.get(st["owner"]) == username)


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
    got = _take(st, record_id, str(account))
    if got is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    if not no_ones(got[1], st):
        raise HTTPException(status_code=409, detail=NOT_NO_ONES)
    acct = core._get_user_strict(str(account))
    if not _a_person(acct):
        raise HTTPException(status_code=422, detail=NOT_A_PERSON)
    if not _named_so(got[1], st, acct.get("username")):          # G82 (FU-2925)
        raise HTTPException(status_code=422, detail=NOT_THE_NAMED)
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


def _shown(o: Dict[str, Any], name: Any = None) -> Dict[str, Any]:
    st = RETURNABLE[o["store"]]()
    out = {"id": o["id"], "store": o["store"], "what": st["label"], "record_id": o["record_id"], "reason": o["reason"],
           "offered_at": o["offered_at"], "state": o["state"]}
    try:
        got = _take(st, o["record_id"], name)
        out["record"] = {k: got[0].get(k) for k in st["summary"]} if got is not None else None
    except HTTPException:
        out["record"] = None
    return out


def mine(user: dict) -> Dict[str, Any]:
    uid = _person_act(user)
    return {"offers": [_shown(o, user.get("username")) for o in _read_offers() if o.get("account_id") == uid and o.get("state") == OFFERED],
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
            name = user.get("username")

            def theirs_now(got) -> dict:
                if got is None or not no_ones(got[1], st):
                    raise HTTPException(status_code=409, detail=NOT_NO_ONES)
                if not _named_so(got[1], st, name):      # G82 - the name is asked again: a name can change hands
                    raise HTTPException(status_code=409, detail=NOT_THE_NAMED)
                return got[0]
            if "put" in st:
                st["put"](theirs_now(_take(st, o["record_id"], name)), uid)
            else:
                p = _path(st, o["record_id"])
                with store_lock(p):
                    doc, rows = _read_store(st, o["record_id"])
                    rec = theirs_now(_find(rows, st, o["record_id"], name))
                    if "bind" in st:
                        st["bind"](rec, uid)
                    else:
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
