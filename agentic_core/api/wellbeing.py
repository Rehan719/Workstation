"""W1802 (merged round M18; P5.8 clause 3) - A PERSON'S OWN RECORD OF THEIR WEEK.

The ruling (OWNER 2026-10-11, P5.8 clause 3): what a person chooses to write about their own week and workload,
readable by that person and by nobody else unless the person shares that entry; never a score, never a figure about a
named person, never read by a model to judge anyone (ruling A.9.5); built only once sign-in is on. 2026-11-22: built
with no health field (health-related entries wait for an impact assessment the Owner and the solicitor review).
2026-11-27, decision 15: the record waits for the impact assessment's research (FU-1883) and the solicitor; read, as
recommended, as built and held: it is not opened to the public until the Owner's dated release.

HELD (hold H07 of docs/HOLDS_REGISTER.json; agentic_core/holds.py): every route answers 423 with HELD, before any read
or write and before the store is created, unless sign-in is on AND either the Owner's dated release of H07 is in its
row (released_on) or the signed-in account is one of the Owner's review accounts (holds.is_open). With sign-in off
nothing is kept: every route answers 423 with SIGNED_OUT.

WHO READS: an entry is read by its writer, and by the one account it is shared with (replacing the share un-shares the
first); anyone else, an administrator included, is answered as for an entry that does not exist (404). Nothing here
calls a model, computes a figure about a person, or ranks anything. The field set is closed (week, text; a share names
one account): any other key, a mood, a score or a rating among them, is refused with 422.

ONE STORE: wellbeing/entries.json under the data root, read whole (an unreadable store is refused with 503, nothing
written) and written whole under its lock. Its retention entry is docs/RETENTION_REGISTER.json's; the erasure
(agentic_core/retention.py) takes a person's entries and every share to them.
"""
from __future__ import annotations

import re
import time
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from agentic_core.auth.core import get_current_user

router = APIRouter(prefix="/api/v1/wellbeing", tags=["wellbeing"])

HOLD_ID = "H07"
TEXT_CAP = 2000
HELD = ("Held: a person's record of their week is built and held from the public until the Owner's dated release, "
        "after the solicitor has read the impact assessment (decision 15 of 27 Nov 2026: the record waits for the "
        "impact assessment's research and the solicitor). It is open only to the Owner's review accounts (hold H07), "
        "and this account is not one of them. Nothing was read or written.")
SIGNED_OUT = ("Sign-in is off, so nothing is kept here: a record of a person's week is kept only for a signed-in "
              "person. Nothing was read or written.")
NOT_FOUND = "No entry of that id is yours or shared with you, so nothing was read or changed."
#  review 1 of M18 - a child never uses the record: child mode's floor (auth/core._refuse_outside_child_mode, W1958)
#  refuses a child account here first (403); the gate says so again, whatever the release or the review kind says, and
#  no entry is shared with a child's account
CHILD_NEVER = ("This is a child's account: a record of a person's week is never kept for a child, whatever the release "
               "says. Nothing was read or written.")
CHILD_SHARE = "An entry is never shared with a child's account; nothing was changed."
#  review 2 of M18 - THE SHARE'S TARGET, CHECKED WHEN IT IS MADE AND AGAIN AT EVERY READ. A share names an account the
#  users store holds, and keeps that account's id: it opens only to that account (the same name and id), read at the
#  read, never to a name typed before anyone held it. A reviewer's account (W1672: a reviewer reads only its own) is
#  given no share of a person's week, and an account made a reviewer after a share reads none; a child's account reads
#  none (the gate), and a revoked account none (the sign-in layer).
NO_ACCOUNT = "No account of that name can be given a share; nothing was changed."
REVIEWER_SHARE = ("An entry is never shared with a reviewer's account (a reviewer reads only its own); nothing was "
                  "changed.")
FORM_SAYS = (f"Write what you choose about your own week and workload, up to {TEXT_CAP} characters. Please do not write "
             "about your health here: health-related entries wait for an impact assessment the Owner and the solicitor "
             "review, and nothing here reads what you write to look for health words. Only you read an entry, and the "
             "one account you share it with. Nothing here scores, rates or ranks anything, and no model reads it.")
_WEEK = re.compile(r"^\d{4}-W(0[1-9]|[1-4]\d|5[0-3])$")


class EntryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")      # a mood, a score or any other key is refused (422)
    week: str = Field(..., min_length=8, max_length=8, description="an ISO week the person picks, e.g. 2026-W48")
    text: str = Field(..., min_length=1, max_length=TEXT_CAP)


class ShareIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    account_id: str = Field(..., min_length=1, max_length=120)


def _signed_in() -> bool:
    from agentic_core.auth.core import auth_enabled
    return auth_enabled()


def _released() -> bool:
    """The Owner's dated release of H07 to the public, in its row of the holds register (none is, in this tree)."""
    from agentic_core import holds
    try:
        return holds.released(HOLD_ID)
    except Exception:                       # noqa: BLE001 - a register not read whole releases nothing
        return False


def _review_open(user: dict) -> bool:
    from agentic_core import holds
    return holds.is_open("H07", user)


def wellbeing_open(user) -> bool:
    """Whether the record opens for this caller: sign-in on, a signed-in person, and the Owner's dated release or one
    of the Owner's review accounts."""
    u = user if isinstance(user, dict) else None
    from agentic_core.auth import core as _core
    return bool(_signed_in() and u and u.get("username") and not _core.is_child_account(u)
                and (_released() or _review_open(u)))


def _caller(user) -> str:
    """The signed-in person's name once the gate has opened; 423 before anything is read or written otherwise."""
    u = user if isinstance(user, dict) else None
    if not _signed_in():
        raise HTTPException(status_code=423, detail=SIGNED_OUT)
    from agentic_core.auth import core as _core
    if _core.is_child_account(u):
        raise HTTPException(status_code=403, detail=CHILD_NEVER)
    if not wellbeing_open(u):
        raise HTTPException(status_code=423, detail=HELD)
    return str(u["username"])


def _store_path():
    from agentic_core.config import data_path
    return data_path("wellbeing", "entries.json")


def _lock():
    """The store's lock, once the gate has opened (its folder made then, never before)."""
    from agentic_core.config import store_lock
    p = _store_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    return store_lock(p)


def _read() -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        d = read_json_strict(_store_path(), lambda: {"entries": []}, expect=dict)
    except StoreUnavailable as exc:
        raise HTTPException(status_code=503, detail=(f"the week records could not be read whole ({exc.problem}); "
                                                     "nothing was read or written")) from None
    if not isinstance(d.get("entries"), list):
        raise HTTPException(status_code=503, detail="the week records could not be read whole; nothing was written")
    return d


def _write(d: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    p = _store_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(p, d)


#  W3102 (FU-2314) - WHOSE ENTRY IT IS, BY THE ACCOUNT ID. An entry was its writer's by the bare owner name, so an
#  account given a name removed before the names' history was kept (W1711), or a name reused later, read, shared and
#  deleted the earlier person's week notes. An entry now carries its writer's account id (owner_ids.binding at the
#  write), and is the caller's only by that id (owner_ids.is_mine: the writer alone; an administrator reads none, as
#  before). An entry written before W3102 (no id) is read by the migration's rule over its owner name and the written_at
#  it states, never the request's time: it is the account's that held the name when it was written, and no one's when
#  no account is known to have written it. Review 1: an entry that states no time is no one's (owner_ids.STATED_ONLY),
#  never read by the store file's last write, which any writer moves, the later holder of the name included. Nothing
#  is rewritten by a read and nothing is deleted.
def _mine(e: Dict[str, Any], user: Any) -> bool:
    from agentic_core.auth import owner_ids as _oi
    return isinstance(e, dict) and _oi.is_mine(user, e, "owner", _oi.STATED_ONLY)


def _shown(e: Dict[str, Any], user: Any) -> Dict[str, Any]:
    """An entry as its reader sees it: the writer sees whom it is shared with; the account it is shared with does not
    see the writer's other entries or any other share."""
    out = {"id": e["id"], "week": e["week"], "text": e["text"], "written_at": e["written_at"]}
    if _mine(e, user):
        out["shared_with"] = e.get("shared_with")
    else:
        out["shared_by"] = e.get("owner")
    return out


def _share_opens(e: Dict[str, Any], user: dict) -> bool:
    """Review 2 of M18 - whether a share opens to this reader now: the account it was made to (its name and the id
    kept at the share), read again at this read; for a reviewer's account, only a reviewer's entry."""
    me = str(user.get("username") or "")
    if not me or e.get("shared_with") != me or e.get("owner") == me:
        return False
    if not e.get("shared_with_id") or str(user.get("user_id") or "") != str(e.get("shared_with_id")):
        return False
    from agentic_core.auth import core as _core
    if _core.is_reviewer(user) and not _core.is_reviewer(_core._get_user(str(e.get("owner") or ""))):
        return False
    return True


def _own(d: Dict[str, Any], entry_id: str, user: Any) -> Dict[str, Any]:
    e = next((x for x in d["entries"] if isinstance(x, dict) and x.get("id") == str(entry_id)), None)
    if e is None or not _mine(e, user):
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return e


@router.get("/form")
async def wellbeing_form(user: dict | None = Depends(get_current_user)):
    """What the form says, once the record is open for this caller (423 otherwise)."""
    _caller(user if isinstance(user, dict) else None)
    return {"form_says": FORM_SAYS, "fields": ["week", "text"], "text_cap": TEXT_CAP}


@router.post("/entries")
async def wellbeing_write(body: EntryIn, user: dict | None = Depends(get_current_user)):
    """One entry the person writes about their own week; kept for them alone until they share it."""
    me = _caller(user if isinstance(user, dict) else None)
    from agentic_core.auth import owner_ids as _oi
    if not _WEEK.match(body.week):
        raise HTTPException(status_code=422, detail="week must be an ISO week such as 2026-W48; nothing was written")
    with _lock():
        d = _read()
        e = {"id": uuid.uuid4().hex[:12], "owner": me, "week": body.week, "text": body.text, "shared_with": None,
             "written_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
             **_oi.binding(me, user)}                   # W3102 - its writer's account id
        d["entries"].append(e)
        _write(d)
    return {"entry": _shown(e, user), "said": "Kept for you alone; share it with one account if you choose."}


@router.get("/entries")
async def wellbeing_mine(user: dict | None = Depends(get_current_user)):
    """The person's own entries, newest first."""
    _caller(user if isinstance(user, dict) else None)
    mine = [_shown(e, user) for e in _read()["entries"] if _mine(e, user)]
    return {"entries": list(reversed(mine)), "count": len(mine), "form_says": FORM_SAYS}


@router.get("/shared-with-me")
async def wellbeing_shared_with_me(user: dict | None = Depends(get_current_user)):
    """The entries another person shared with this account, each alone."""
    _caller(user if isinstance(user, dict) else None)
    got = [_shown(e, user) for e in _read()["entries"] if isinstance(e, dict) and _share_opens(e, user)]
    return {"entries": list(reversed(got)), "count": len(got)}


@router.get("/entries/{entry_id}")
async def wellbeing_one(entry_id: str, user: dict | None = Depends(get_current_user)):
    """One entry, to its writer or the one account it is shared with; anyone else 404, as for no entry."""
    _caller(user if isinstance(user, dict) else None)
    e = next((x for x in _read()["entries"] if isinstance(x, dict) and x.get("id") == str(entry_id)), None)
    if e is None or not (_mine(e, user) or _share_opens(e, user)):
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return {"entry": _shown(e, user)}


@router.delete("/entries/{entry_id}")
async def wellbeing_delete(entry_id: str, user: dict | None = Depends(get_current_user),
                           confirm: Optional[str] = None):
    """One of the person's own entries, and its share, taken out. G58 (FU-2703): it cannot be undone, so it waits for
    ENTRY_WORDS typed back, asked only once the entry is known to be the caller's (another's is 404 first)."""
    from agentic_core.api._irreversible import ENTRY_WORDS, typed_back
    _caller(user if isinstance(user, dict) else None)
    with _lock():
        d = _read()
        e = _own(d, entry_id, user)
        typed_back(confirm, ENTRY_WORDS, f"'{ENTRY_WORDS}'")
        d["entries"] = [x for x in d["entries"] if x is not e]
        _write(d)
    from agentic_core.auth import one_delete                       # G193 (FU-3552)
    return {"deleted": e["id"], "said": "The entry and its share were deleted.",
            "journal": one_delete.journal("week_entry", e["id"], user)}


@router.post("/entries/{entry_id}/share")
async def wellbeing_share(entry_id: str, body: ShareIn, user: dict | None = Depends(get_current_user)):
    """Share one of the person's own entries with one account; a new share replaces (un-shares) the first."""
    me = _caller(user if isinstance(user, dict) else None)
    to = body.account_id.strip()
    if not to or to == me:
        raise HTTPException(status_code=422, detail="name one other account to share with; nothing was changed")
    from agentic_core.auth import core as _core
    target = _core._get_user_strict(to)                         # the store read whole: 503 when it cannot be
    if not isinstance(target, dict) or not target.get("user_id"):
        raise HTTPException(status_code=422, detail=NO_ACCOUNT)
    if _core.is_child_account(target):
        raise HTTPException(status_code=422, detail=CHILD_SHARE)
    if _core.is_reviewer(target) and not _core.is_reviewer(user):
        raise HTTPException(status_code=422, detail=REVIEWER_SHARE)
    with _lock():
        d = _read()
        e = _own(d, entry_id, user)
        before, before_id = e.get("shared_with"), str(e.get("shared_with_id") or "")
        e["shared_with"] = to
        e["shared_with_id"] = str(target["user_id"])
        e["shared_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        _write(d)
    if before and before_id != str(target["user_id"]):             # G193 (FU-3552) - the first share ended with this one
        from agentic_core.auth import one_delete
        one_delete.journal("week_share", f"{e['id']}:{before_id}", user)
    return {"entry": _shown(e, user), "unshared": before if before and before != to else None,
            "said": "This entry alone is shared with that account; your other entries are not."}


@router.delete("/entries/{entry_id}/share")
async def wellbeing_unshare(entry_id: str, user: dict | None = Depends(get_current_user)):
    """The share of one of the person's own entries taken away."""
    _caller(user if isinstance(user, dict) else None)
    with _lock():
        d = _read()
        e = _own(d, entry_id, user)
        had, to = e.get("shared_with"), str(e.get("shared_with_id") or "")
        end_share(e)
        _write(d)
    out = {"entry": _shown(e, user), "said": "This entry is no longer shared."}
    if had:
        from agentic_core.auth import one_delete                   # G193 (FU-3552)
        out["journal"] = one_delete.journal("week_share", f"{e['id']}:{to}", user)
    return out


def end_share(e: Dict[str, Any]) -> None:
    e["shared_with"] = None
    e.pop("shared_with_id", None)
    e.pop("shared_at", None)


def erase_person(name: str) -> int:
    """For the erasure (agentic_core/retention.py): the person's entries taken out, and every share to them taken
    away, under the store's lock, from a strict read. Returns the entries taken out plus the shares taken away."""
    from agentic_core.config import StoreUnavailable, atomic_write_json, read_json_strict, store_lock
    p = _store_path()
    if not p.exists():
        return 0
    with store_lock(p):
        try:
            d = read_json_strict(p, lambda: {"entries": []}, expect=dict)
        except StoreUnavailable as exc:
            from agentic_core.retention import Refused
            raise Refused(f"it could not be read whole ({exc.problem.split(':', 1)[0]})") from None
        rows = d.get("entries") if isinstance(d.get("entries"), list) else []
        kept: List[Dict[str, Any]] = [e for e in rows if not (isinstance(e, dict) and e.get("owner") == name)]
        n = len(rows) - len(kept)
        for e in kept:
            if isinstance(e, dict) and e.get("shared_with") == name:
                end_share(e)
                n += 1
        if n:
            atomic_write_json(p, {**d, "entries": kept})
        return n
