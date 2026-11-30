import time
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from agentic_core.auth.core import get_current_user, is_review_record, request_owner_id, reviewer_mark, user_can_access
from agentic_core.config import StoreUnavailable, atomic_write_json, data_path, read_json_strict, store_lock

router = APIRouter(prefix="/contribute", tags=["User Empowerment"])

#  W1672 - FEEDBACK, KEPT UNDER THE ACCOUNT THAT LEFT IT. This route kept whatever body it was sent in this process's
#  memory, under no one, and nothing read it. A person's feedback is now a text and the page it was left on, kept on
#  the data disk under their account (owner_id, as every record a request makes is), a reviewer's marked as a
#  reviewer's (reviewer_mark). Each person reads their own; an administrator reads everyone's. The store is read
#  whole before it is written, so one that cannot be read is never replaced.
#  W413 - nothing scores feedback; the answer says only that it was kept.
FEEDBACK_STORE = data_path("feedback.json")
TEXT_MAX = 4000
PAGE_MAX = 300


class FeedbackRequest(BaseModel):
    text: str
    page: str = ""


def _feedback(strict: bool) -> list:
    try:
        return read_json_strict(FEEDBACK_STORE, [], list)
    except StoreUnavailable as exc:
        if strict:
            raise HTTPException(status_code=503, detail=(f"The feedback store could not be read whole ({exc.problem}), "
                                                         f"so nothing was kept and it is left as it is."))
        raise HTTPException(status_code=503, detail=f"The feedback store could not be read whole ({exc.problem}).")


@router.post("/feedback")
async def submit_feedback(req: FeedbackRequest, user: dict | None = Depends(get_current_user)):
    text = (req.text or "").strip()
    page = (req.page or "").strip()
    if not text:
        raise HTTPException(status_code=422, detail="The feedback has no text, so nothing was kept.")
    if len(text) > TEXT_MAX:
        raise HTTPException(status_code=422, detail=(f"The feedback is {len(text)} characters long, more than the "
                                                     f"{TEXT_MAX} kept, so nothing was kept: send it in parts."))
    if page and (not page.startswith("/") or len(page) > PAGE_MAX):
        raise HTTPException(status_code=422, detail=(f"The page must be this site's address of a page, starting "
                                                     f"with / and at most {PAGE_MAX} characters, so nothing was kept."))
    rec = reviewer_mark({"feedback_id": uuid.uuid4().hex[:12], "text": text, "page": page,
                         "owner_id": request_owner_id(user), "left_at": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                                                        time.gmtime())})
    try:
        with store_lock(FEEDBACK_STORE):
            kept = _feedback(strict=True)
            kept.append(rec)
            atomic_write_json(FEEDBACK_STORE, kept)
    except TimeoutError:
        raise HTTPException(status_code=503, detail=("The feedback store stayed locked by another writer, so nothing "
                                                     "was kept: send it again.")) from None
    return {"status": "kept", "feedback_id": rec["feedback_id"], "page": page, "owner_id": rec["owner_id"],
            "owner_role": rec.get("owner_role"), "left_at": rec["left_at"]}


@router.get("/feedback")
async def list_feedback(user: dict | None = Depends(get_current_user)):
    """W1672 - the caller's own feedback, newest first; an administrator's (or, with sign-in off, the one person's)
    reading is everyone's."""
    mine = [r for r in _feedback(strict=False) if isinstance(r, dict) and user_can_access(user, r.get("owner_id"))]
    #  W1950 - a review account's feedback is listed, marked, and left out of the total
    from agentic_core.auth import review_accounts as _ra1950
    try:
        held = _ra1950.logged_names()
    except (OSError, ValueError):                 # review 1 - refused (503), never a 500 nor a total read short
        raise HTTPException(status_code=503, detail="The review-accounts log could not be read whole, so the feedback "
                                                    "total cannot be given; nothing was changed.")
    review = sum(1 for r in mine if is_review_record(r, held))
    return {"feedback": list(reversed(mine)), "total": len(mine) - review,
            **({"review_records_not_counted": review} if review else {})}

VOTE_REFUSED = ("No enhancement proposal register exists on this deployment, so there is nothing to vote on and "
                "no vote is recorded.")


@router.post("/vote")
async def vote_enhancement(proposal_id: str):
    """W967 (P5.10 clause 4) - this answered "recorded" for any proposal id and kept nothing. Nothing records a
    vote, so it is refused with that sentence."""
    raise HTTPException(status_code=404, detail=f"{VOTE_REFUSED} (Asked: {proposal_id}.)")
