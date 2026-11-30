from fastapi import APIRouter
from typing import Dict, Any, List
from agentic_core.ai.gateway import gateway
from agentic_core.api._ai_provenance import (reply_evidence as _reply_evidence)   # W727

router = APIRouter(prefix="/civilization", tags=["Civilization Intelligence"])

@router.get("/recommendations")
async def get_civilization_recommendations(user_id: str):
    """No personalised recommendations are computed.

    W413 - this took a user_id, ignored it completely, and returned three fixed items with invented
    relevance scores (0.95, 0.88, 0.92) - one of them pointing at "AMD-146", an amendment that does
    not exist. Every user received the same three, and the scores implied a personalisation engine
    that was never consulted.
    """
    return {
        "user_id": user_id,
        "recommendations": [],
        "detail": ("No recommendation engine is wired to this deployment. Three fixed items with "
                   "invented relevance scores were previously returned for every user."),
    }
@router.post("/assistant/query")
async def assistant_query(query: str):
    # W506 (P2.2 + FU-276) - this was `gateway.query(query)`: NO agent and NO owner_id, on a router
    # mounted at /api itself. So every completion it served was attributed to the default agent and
    # landed in no account's namespace. An agent label is given here; the owner stays unset because this
    # legacy route takes no principal, and W496 made an unattributed completion land in a namespace
    # recall never reads - so it is unattributed on purpose and says so, rather than silently.
    #  W1744 (M18; FU-1906 part b) - AN ASK FOR A RESERVED DOCUMENT IS ANSWERED WITH WHERE HELP IS, before anything runs
    from agentic_core.legal import specialist as _sp1744
    _help1744 = _sp1744.reserved_help(("the query", query))
    if _help1744:
        return _sp1744.reserved_help_answer(_help1744, "response", confidence=None, actions=[])
    #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): the person's query
    from agentic_core.ai import data_class as _dc1754
    with _dc1754.by_rule(["general"], query):
        _ar = await gateway.query_meta(query, agent="v260_assistant", augment=False, user_text=query)
    ai_response = _ar.get("output", "")
    #  ledger v17 R5.2 - a fixed confidence figure and two fixed links were returned for every query. Nothing
    #  here scores an answer, and neither link is a page of this application.
    return {**_reply_evidence(_ar.get('served_by')), 
        "response": ai_response,
        "served_by": _ar.get("served_by"), "is_external": bool(_ar.get("is_external")),
        "confidence": None,
        "confidence_basis": "not measured: nothing on this route scores an answer",
        "actions": [],
        "actions_basis": "none: this route suggests no page",
    }
