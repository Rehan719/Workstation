"""Treaty drafts (Treaty Studio's routes, mounted for every signed-in account).

F04 (W1974; found-row round, 2026-12-05) - A DRAFT IS ITS MAKER'S. A draft (its terms: the person's words) was kept in
the module-level DRAFTS list with no owner, and POST /{treaty_id}/sign signed any draft for whoever named its id, where
an id that names no draft is 404. Now each route takes the signed-in person (W324's rule): a draft made stamps its maker
(owner_id, request_owner_id); GET /active lists the drafts the caller may reach (user_can_access) and no other; a sign of
a draft the caller may not reach answers exactly as an id that names no draft (404, the same sentence), never 403, and
signs nothing. Nothing in the app's pages calls these routes (no reader in apps/workstation-superapp/src names
"treaties"), so they are kept, scoped, rather than retired. Drafts live in this process's memory only (emptied by a
restart; retention.PROCESS_MEMORY says so), and the erasure removes a person's drafts (retention.ERASERS).
"""
from fastapi import APIRouter, Depends, HTTPException
from typing import Dict, Any, List
import uuid

from agentic_core.auth.core import get_current_user, request_owner_id, user_can_access   # F04 (W1974)

router = APIRouter(prefix="/treaties", tags=["Civilizational Governance"])

DRAFTS = []
KEPT = "in this process's memory only: drafts and their signatures are lost when it restarts"


def _user(user):
    return user if isinstance(user, dict) else None


def _no_draft(treaty_id) -> HTTPException:
    """F04 (W1974) - the one answer for an id that names no draft AND for another person's draft."""
    return HTTPException(status_code=404, detail=(
        f"No draft treaty {treaty_id} is held by this process, so nothing was signed. No treaty register exists on "
        "this deployment."))


def _reachable(user) -> list:
    """F04 (W1974) - the drafts the caller may reach: their own under sign-in (an administrator every one; a draft
    with no owner, made before this round, the administrator's only); every draft with sign-in off (one person)."""
    from agentic_core.auth import owner_ids as _oi2707      # W2707 - a draft's maker is its account id
    return [d for d in DRAFTS if _oi2707.may_reach(_user(user), d)]


def erase_person(name: str) -> int:
    """F04 (W1974) - the erasure: every draft the person made, removed from this process's memory. Returns the count."""
    gone = [d for d in DRAFTS if d.get("owner_id") == name]
    DRAFTS[:] = [d for d in DRAFTS if d.get("owner_id") != name]
    return len(gone)


@router.post("/draft")
async def draft_treaty(node_a: str, node_b: str, terms: str, user: dict | None = Depends(get_current_user)):
    draft = {
        "id": f"tr-{uuid.uuid4().hex[:6]}",
        "owner_id": request_owner_id(_user(user), "default"),        # F04 (W1974) - the draft is its maker's
        **__import__("agentic_core.auth.owner_ids", fromlist=["binding"]).binding(
            request_owner_id(_user(user), "default"), _user(user)),  # W2707 - bound to its maker's account id
        "nodes": [node_a, node_b],
        "terms": terms,
        "status": "drafting",
        "signatures": []
    }
    DRAFTS.append(draft)
    return {**draft, "kept": KEPT}

@router.get("/active")
async def list_active_treaties(user: dict | None = Depends(get_current_user)):
    """No treaty register exists: what is listed is the caller's own drafts this process holds.

    W413 - two invented treaties were returned here, one between nodes "Alpha" and "Beta" with
    status "enforced". An enforced treaty asserts a binding agreement between parties. No treaty
    store is read and neither node exists.
    F04 (W1974) - the drafts the caller may reach (their own), never another person's, nor a count of them.
    """
    mine = _reachable(user)
    return {
        "treaties": [],
        "drafts": [dict(d) for d in mine],
        "total_drafts": len(mine),
        "kept": KEPT,
        "detail": ("No treaty register exists on this deployment. Two invented treaties, one marked "
                   "enforced, were previously returned here. The drafts listed are your own, held in this "
                   "process's memory."),
    }
@router.post("/{treaty_id}/sign")
async def sign_treaty(treaty_id: str, node_id: str, user: dict | None = Depends(get_current_user)):
    """W967 (P5.10 clause 4) - this answered "signed" for any id and read or wrote nothing. A treaty is signed only
    where a draft this process holds exists to sign: the node is added to its signatures, which are returned. Any
    other id is refused, and nothing is signed.
    F04 (W1974) - only a draft the caller may reach: another person's draft is answered as an id that names none."""
    for d in _reachable(user):
        if d.get("id") == treaty_id:
            if node_id not in d["signatures"]:
                d["signatures"].append(node_id)
            return {"status": "signed", "treaty": treaty_id, "node": node_id, "signatures": list(d["signatures"]),
                    "kept": KEPT}
    raise _no_draft(treaty_id)
