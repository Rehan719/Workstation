"""FU-2967 (round G81; P6.20) - THE REVIEW CHECKLIST, FOR THE OWNER'S REVIEW ACCOUNTS ONLY.

The checklist of docs/PREVIEW_CHECKLIST.json was served by the Owner's local preview alone (preview/checklist.py behind
preview/web.py), so a reviewer signed in to the platform had no list of what to try. These two routes answer the same rows
and the same feature pages to a review account: one the Owner's command made (core.review_account_kind, read from the
users store at each call), an adult's, whose access has not ended or run out. Everyone else - another account, the
administrator, a child's review account, no account, sign-in off - is answered as for an address that is not there
(404), before the checklist or the holds register is read.

READ ONLY. A row says whether its hold opens for a review account, read from the register without asking holds.is_open,
so reading the list is never counted as a use of a hold. Nothing here approves, releases or changes anything. The made-up
data the file names belongs to the preview's own store, so it is not repeated: OWN_DATA says what to use instead.
"""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException

from agentic_core.auth.core import get_current_user
from agentic_core.preview import checklist as _cl

router = APIRouter(prefix="/api/v1/review-checklist", tags=["review-checklist"])

NOT_HERE = "Not Found"
OWN_DATA = ("Use only what you make up yourself, never a real person's details. The local preview's made-up people and "
            "circle are not on this platform.")
SAID = ("Every hold of the register, where to see it and what to try, for review accounts only. Reading this approves "
        "nothing and releases nothing.")


def _reviewer(user: Any) -> dict:
    from agentic_core import holds
    from agentic_core.auth import core
    kind = core.review_account_kind(user)
    acct = holds._signed_in_account(user) if kind else None      # not revoked or suspended; a child's is None
    if acct is None or core.is_child_account(acct) or acct.get("review_mode") != "adult" \
            or core.reviewer_access_refusal(acct):
        raise HTTPException(status_code=404, detail=NOT_HERE)
    return acct


def _read() -> Dict[str, Any]:
    try:
        return _cl.rows()
    except Exception:                               # noqa: BLE001 - said, never a partial list
        raise HTTPException(status_code=503, detail=_cl.NOT_READ) from None


def _row(r: Dict[str, Any]) -> Dict[str, Any]:
    return {"id": r["id"], "what": r["what"], "opens_for_you": r["shown_in_preview"], "why_not": r["why_not"],
            "page": r["page"], "try": r["try"], "public_waits_for": r["public_waits_for"], "released": r["released"]}


@router.get("")
async def review_checklist(user: dict | None = Depends(get_current_user)):
    """The index: every hold with where to see it, and the five features' checklist pages."""
    _reviewer(user)
    r = _read()
    return {"rows": [_row(x) for x in r["rows"]], "features": [{"id": f["id"], "title": f["title"]} for f in r["features"]],
            "said": SAID, "own_data": OWN_DATA}


@router.get("/{item}")
async def review_checklist_feature(item: str, user: dict | None = Depends(get_current_user)):
    """One feature's checklist page: its holds and its steps."""
    _reviewer(user)
    r = _read()
    f = next((x for x in r["features"] if x["id"] == item), None)
    if f is None:
        raise HTTPException(status_code=404, detail=NOT_HERE)
    by = {x["id"]: x for x in r["rows"]}
    return {"id": f["id"], "title": f["title"], "holds": [_row(by[h]) for h in f["holds"] if h in by],
            "steps": [{k: s.get(k) for k in ("page", "try", "expect")} for s in f["steps"]], "said": SAID,
            "own_data": OWN_DATA}
