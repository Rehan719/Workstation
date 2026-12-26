from __future__ import annotations

import json
import time
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, Request
from agentic_core.interop.agui.adapter import respond as agui_respond   # W3313 (G21): the one adapter call
from agentic_core.auth.core import get_current_user   # W3313 (G21): whose run log
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from agentic_core.ai.figures_rule import SAID_TO_THE_MODEL as _FIGURES   # G155 (FU-3443): no invented figure
from agentic_core.ai.gateway import gateway
from agentic_core.ai.forecast_rule import assumptions_asked, figures_dropped     # G165 (FU-3443)
from agentic_core.api._ai_provenance import (reply_evidence as _reply_evidence)   # W727

router = APIRouter(prefix="/entrepreneur", tags=["Entrepreneurial Hub"])


class PlanRequest(BaseModel):
    creation_id: str
    target_market: str
    funding_goal: float
    description: str = ""
    domain: str = "general"


@router.post("/generate-plan")
async def generate_business_plan(req: PlanRequest) -> Dict[str, Any]:
    """Generate an AI business plan: no projection is asked for (G155, FU-3443); the assumptions a person must fill in are."""
    #  W1975 (F05) - the reserved screen at this door, on the person's words, before anything is composed
    from agentic_core.legal import specialist as _sp1975
    _sp1975.refuse_at_door("this business plan", "entrepreneur", ("the creation", req.creation_id), ("the target market", req.target_market), ("the description", req.description), ("the domain", req.domain))
    prompt = (
        f"Draft the business plan below.\n"
        f"Product/Creation: {req.creation_id}\n"
        f"Target Market: {req.target_market}\n"
        f"Funding goal (the person's own figure): ${req.funding_goal:,.0f}\n"
        + (f"Description: {req.description}\n" if req.description else "")
        + f"Domain: {req.domain}\n\n"
        "Produce a detailed business plan response in this EXACT JSON structure (no other text, no markdown fences):\n"
        '{"market_analysis":"2-3 sentence market opportunity","assumptions_to_fill_in":[{"assumption":"what must be known, for example the price or the customers in a month","stated":"the figure stated above, or not stated"}],"strategic_steps":["step1","step2","step3","step4","step5"],"key_risks":["risk1","risk2","risk3"],"revenue_model":"how you will make money","go_to_market":"2-3 sentence GTM summary"}\n\n'
        f"{_FIGURES} Output ONLY the JSON."
    )

    # W506 (P2.2) - mounted at /api/v310; converted, not retired.
    #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): the plan request, of the domain it names
    from agentic_core.ai import data_class as _dc1754
    with _dc1754.by_rule([req.domain], prompt):
        _br = await gateway.query_meta(prompt, agent="business_planner", augment=False, user_text=(chr(10).join(x for x in (req.description, req.target_market) if isinstance(x, str) and x.strip()) or None))
    raw = _br.get("output", "")

    try:
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("```", 2)[1]
            if cleaned.startswith("json"):
                cleaned = cleaned[4:]
            cleaned = cleaned.rsplit("```", 1)[0]
        result = json.loads(cleaned.strip())
    except Exception:
        # W413 — the fallback used to invent a whole business plan: quarterly "financial_projections"
        # computed as the CALLER'S OWN funding_goal times 0.15 / 0.40 / 0.90 / 1.60 with growth
        # figures "+15%".."+160%", plus fixed strategic steps, risks and a revenue model. A consumer
        # asking for a plan received one that looked complete and was derived from nothing but the
        # number they had just supplied. Whatever the model actually produced is returned instead,
        # and when it produced nothing parseable that is what is reported.
        result = {
            "generated": False,
            "raw": raw[:2000] if raw else "",
            "detail": ("The model did not return a parseable business plan. No projections, steps "
                       "or risks are invented in its place."),
        }

    #  ledger v17 R3.2 / R5.3 - `status` was "plan_synthesized" on every answer, the one that says
    #  `generated: false` included. A reply that parsed to something other than an object is not a plan either.
    if not isinstance(result, dict):
        result = {"generated": False, "raw": raw[:2000] if raw else "",
                  "detail": ("The model's reply parsed, but not to a business plan object. No projections, "
                             "steps or risks are invented in its place.")}
    #  G155 (FU-3443), G165 (FU-3443) - a projection a model writes unasked is a figure it cannot know: it is not handed on as
    #  the plan's, however deep in the answer it stands
    if figures_dropped(result):
        result["projections_note"] = "The model wrote projections it was not asked for. They are not shown: nothing supports them."
    for k in {"assumptions", "assumptions_to_fill_in"} & set(result):           # under whichever of the two names it wrote them
        result[k] = assumptions_asked(
            result[k], req.creation_id, req.target_market, req.description, f"{req.funding_goal:.0f}")
    result.setdefault("generated", True)
    result["status"] = "plan_synthesized" if result["generated"] is True else "not_generated"
    result["served_by"] = _br.get("served_by")
    result["generated_at"] = time.time() if result["generated"] is True else None
    return result


@router.post("/generate-plan/stream")
async def generate_business_plan_stream(req: PlanRequest, request: Request = None,
                                        user: dict | None = Depends(get_current_user)) -> StreamingResponse:
    """Stream a full narrative business plan as SSE tokens."""
    #  W1975 (F05) - the reserved screen at this door, on the person's words, before anything is composed
    from agentic_core.legal import specialist as _sp1975
    _sp1975.refuse_at_door("this business plan", "entrepreneur", ("the creation", req.creation_id), ("the target market", req.target_market), ("the description", req.description), ("the domain", req.domain))
    prompt = (
        f"Draft the business strategy below.\n"
        f"Write a comprehensive business plan for:\n"
        f"- Product: {req.creation_id}\n"
        f"- Target Market: {req.target_market}\n"
        f"- Funding goal (the person's own figure): ${req.funding_goal:,.0f}\n"
        + (f"- Description: {req.description}\n" if req.description else "")
        + f"- Domain: {req.domain}\n\n"
        "Structure your plan with these sections:\n"
        "## Executive Summary\n"
        "## Market Analysis\n"
        "## Product/Service Description\n"
        "## Go-to-Market Strategy\n"
        "## Assumptions To Fill In (customers, prices and costs: each the person's stated figure or \"not stated\")\n"
        "## Risk Assessment\n"
        "## What Each Step Needs\n\n"
        "Be specific. " + _FIGURES
    )

    async def stream_tokens():
        try:
            fin: dict = {}
            # W451 — stream_meta: the done frame DISCLOSES who served it and whether the §4.2 profile shaped it
            # P2.2 (W511) — stated, not inherited: a business plan must not carry another request's
            # subject, which is exactly what the old default did here.
            #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): the plan request, of the domain it names
            from agentic_core.ai import data_class as _dc1754
            with _dc1754.by_rule([req.domain], prompt):
                #  W3313 (G21): the route now names the person on the call (whose run log), so their request is
                #  threaded to their own namespace, as every gateway call with a person in scope is (W575)
                async for ev in gateway.stream_meta(prompt, agent="business_planner", augment=False,   # W651 (FU-675)
                                                    owner_id=(user.get("username") if isinstance(user, dict) else None),
                                                    user_text=(chr(10).join(str(x) for x in (
                                                        req.creation_id, req.target_market, req.description) if x) or None)):
                    if "token" in ev:
                        safe = ev["token"].replace("\n", "\\n")
                        yield f'data: {{"token": {json.dumps(safe)}}}\n\n'
                    elif ev.get("done"):
                        fin = ev
            yield "data: " + json.dumps({**_reply_evidence(fin.get('served_by')), "done": True, "generated_at": time.time(),
                                         "served_by": fin.get("served_by"), "is_external": bool(fin.get("is_external")),
                                         "profile_applied": bool(fin.get("profile_applied")),
                                         "guardrail_passed": fin.get("guardrail_passed"),
                                         "model_tokens": fin.get("model_tokens"), "model_tokens_basis": fin.get("model_tokens_basis")}) + "\n\n"   # W776 (FU-1105)
        except Exception as exc:
            yield f'data: {{"error": {json.dumps(str(exc))}}}\n\n'

    return agui_respond(request, stream_tokens(), route="/api/v310/generate-plan/stream", user=user)


@router.get("/mentors")
async def list_mentors() -> Dict[str, Any]:
    """No mentors are registered, and none are invented.

    W408 - this returned six people who do not exist - "Dr. Aisha Sovereign", "Prof. Marcus Forge",
    "Fatima Capital" and three more - each with an expertise, a rating between 4.6 and 4.9, and an
    `available` flag. Presented as a bookable mentor directory, a user would believe these were real
    people, that the ratings came from real reviews, and that "available: true" meant they could be
    booked. Nothing rates them and nothing tracks availability.

    Inventing a person is a different order of fabrication from inventing a number: a user could act
    on it, and one of the invented profiles offered guidance on Islamic finance.
    """
    return {
        "mentors": [],
        "detail": ("No mentor register exists on this deployment, so no mentors are listed. Six "
                   "invented profiles with ratings were previously returned here."),
    }
