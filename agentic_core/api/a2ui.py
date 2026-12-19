"""Merged round G22 (W3318, W3319, W3320; P17.18 to P17.20) - A2UI SURFACES FOR THE PLATFORM'S OWN PAGES.

POST /api/v1/a2ui/surface  {page, intent, appearance?, direction?, entity?, generate?}
    The composition cascade (agentic_core/interop/a2ui/compose.py): an existing page's link, a reviewed template, a
    generated surface (only when `generate` is true and no template fits: the local model only, through the AI
    gateway, never on the children's, religion, care, law, education or trusted pages, never for a child's account),
    a composition, or the static fallback. Every surface is validated with the trusted-surface guard before it is
    answered; the page validates it again before it draws. The person's role and realm are read here, never the
    request's. Nothing is kept or written.
POST /api/v1/a2ui/action   {action}
    What a button does: the registry's page for an ordinary action, or a refusal (an action of a trusted kind, or one
    the registry does not map). NOTHING IS EXECUTED: the page where a person does the operation is opened, and its
    own controls do it.
Both answer the person signed in (with sign-in off, the install's person); neither reaches a model but the first's
generation, through the gateway."""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Body, Depends

from agentic_core.auth.core import get_current_user

router = APIRouter(prefix="/api/v1/a2ui", tags=["a2ui"])


@router.post("/surface")
async def a2ui_surface(body: Dict[str, Any] = Body(default_factory=dict),
                       user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """The cascade's answer for one page section (see the module)."""
    from agentic_core.holds import install_person
    from agentic_core.interop.a2ui import compose
    body = body if isinstance(body, dict) else {}
    return await compose.compose(body, install_person(user), generate=body.get("generate") is True)


@router.post("/action")
async def a2ui_action(body: Dict[str, Any] = Body(default_factory=dict),
                      user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """Where a button leads, or why it leads nowhere (see the module). Nothing is executed."""
    from agentic_core.interop.a2ui import trusted
    return trusted.resolve_action((body if isinstance(body, dict) else {}).get("action"))
