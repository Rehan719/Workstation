"""W2702 (the Owner's rulings of 5 Dec 2026) - THE LISTS BEFORE PUBLIC RELEASE, read by the administrator.

GET /api/v1/release-lists answers the two lists agentic_core/holds.py reads before any hold is released to the public:
docs/SCHOLAR_REVIEW_LIST.json (one item per religious feature delivered for review: what it is, where it shows, what a
scholar must review, its status) and docs/BEFORE_PUBLIC_RELEASE.json (every other hold's public condition, its status),
with how many items are still open and whether the lists refuse public release of any hold (they do while any item is
open, a hold has no item, or a list cannot be read whole; B1, the Owner's ruling of 11 Dec 2026: hold by hold, as
holds.hold_release_refusals answers and holds.released() asks). The router is mounted for the administrator only;
the answer keeps nothing and writes nothing. Signing an item off is not done here: a scholar's sign-off and the Owner's dated release are recorded
where they are decided, as before, and no AI signs anything off.

W2808 (V06, P13.8) - one read-only field more, "manifest": holds.manifest_state(), what the Owner's newest release
manifest names (none once it is withdrawn: an older one is not revived), the outside documents it relies on (kind,
digest, issued, expiry, current; never the issuer as stated) and the holds a document that is not current suspends.
The manifest is an additional refusal only, and it is written only by the Owner's command on the machine
(agentic_core/owner_records.py), never here.
"""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends

from agentic_core.auth.core import get_current_user

router = APIRouter(prefix="/api/v1/release-lists", tags=["release-lists"])


@router.get("")
async def release_lists(user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """Both lists, their open items and whether public release is refused, and the Owner's release manifest as read
    (see the module)."""
    from agentic_core import holds as _holds
    return {**_holds.release_gate(), "manifest": _holds.manifest_state()}
