from fastapi import APIRouter, Depends
from pydantic import BaseModel
from agentic_core.ai.gateway import gateway
from agentic_core.auth.core import get_current_user
from agentic_core.api._ai_provenance import (reply_evidence as _reply_evidence)   # W727

router = APIRouter(prefix="/ai", tags=["AI Query"])


class QueryRequest(BaseModel):
    message: str
    agent: str = "solutions-platform"


@router.post("/query")
async def ai_query(req: QueryRequest, user: dict | None = Depends(get_current_user)):
    # §17.5 invariant 1 (W343) — the caller's identity reaches the memory layer: without it,
    # authenticated chat landed in the shared platform namespace (scoping without teeth).
    owner = user.get("username") if isinstance(user, dict) else None
    #  W1744 (M18; FU-1906 part b) - AN ASK FOR A RESERVED DOCUMENT IS ANSWERED WITH WHERE HELP IS, before anything runs
    from agentic_core.legal import specialist as _sp1744
    _help1744 = _sp1744.reserved_help(("the message", req.message))
    if _help1744:
        return _sp1744.reserved_help_answer(_help1744, "response", governance_checkpoint=None)
    # W506 (P2.2) - query_meta, so the reply says which OWNED resource served it. `owner_id` was already
    # threaded here (FU-276 attribution); `augment=False` is stated because a repo-wide guard requires the
    # recall decision at every call site rather than inherited from the default.
    #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): the person's message
    from agentic_core.ai import data_class as _dc1754
    with _dc1754.by_rule(["general"], req.message):
        _r = await gateway.query_meta(req.message, agent=req.agent, owner_id=owner, augment=False,
                                      user_text=req.message)
    return {**_reply_evidence(_r.get('served_by')), "response": _r.get("output", ""),
            "served_by": _r.get("served_by"),
            "is_external": bool(_r.get("is_external")),
            "governance_checkpoint": _r.get("governance_checkpoint")}
