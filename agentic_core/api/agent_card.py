"""W3306 (AP-07, P17.7; merged round G26) - the A2A Agent Card, INTERNALLY: GET /api/v1/interop/a2a/card.

An administrator's route only (require_admin: the Owner, and the reviewers' census through it): it answers this
platform's Agent Card as agentic_core/interop/a2a/card.py builds it (the fabric's registrations the coverage matrix
allows outward, none until AP-34; the peer signature as its security scheme; paths only, no host). It is a read: it
writes nothing, publishes nothing and sends nothing. Publishing the card at /.well-known/agent-card.json, or in any
registry, is P17.43, the Owner's go, and is not built."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from agentic_core.auth.core import require_admin

router = APIRouter(prefix="/api/v1/interop", tags=["interop"])


@router.get("/a2a/card")
async def a2a_card(_admin: dict = Depends(require_admin)) -> dict:
    """This platform's A2A Agent Card, internal only (P17.43 publishes; not built)."""
    from agentic_core.interop.a2a import card
    return {"card": card.build(), "published": False,
            "said": "internal only: publishing it at /.well-known/agent-card.json is the Owner's go (P17.43)"}
