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
GET  /api/v1/a2ui/arrivals                   (G168, FU-3060) the tasks outside parties sent that are this person's, each a
    platform fact and a fixed sentence, never the sender's words; nothing is read while A2A_LISTEN is off, and it says so.
GET  /api/v1/a2ui/arrivals/{task_id}         (G97, FU-2789) the view an A2A peer sent with a task, for the person that task
    waits for: checked now by the same validator and guard, as inert HTML for a frame whose sandbox attribute is empty,
    or its refusals (interop/a2ui/remote.py). Refused whole while A2A_LISTEN is off or the A2UI schema is not vendored.
POST /api/v1/a2ui/arrivals/{task_id}/action  {action}   (G97, FU-2911) the one action that acts: the first press files a
    person's approval, the next runs it through interop/admit.py's order (interop/a2ui/act.py).
The first two answer the person signed in (with sign-in off, the install's person); neither reaches a model but the first's
generation, through the gateway."""
from __future__ import annotations

import os
from typing import Any, Dict

from fastapi import APIRouter, Body, Depends, HTTPException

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


@router.get("/arrivals")
async def a2ui_arrivals(user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """The person's own list of tasks from outside parties (see the module)."""
    from agentic_core.interop.a2ui import act, remote
    if os.environ.get(remote.A2A_SWITCH) != "true":
        return {"on": False, "tasks": [], "total": 0, "said": "No outside party can send work here: receiving it is switched off."}
    got = act.waiting_for(user)
    return {"on": True, **got, "said": "Work outside parties sent. Each was checked by this platform and runs only if you "
                                       "approve it." if got["total"] else "No outside party has sent you any work."}


@router.get("/arrivals/{task_id}")
async def a2ui_arrival(task_id: str, user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """The view an A2A peer sent with a task, checked now, for the person the task waits for (see the module)."""
    from agentic_core.interop.a2ui import act, remote
    try:
        task, _principal = act.task_for(task_id, user)
    except act.Refused as r:
        raise HTTPException(status_code=r.status, detail=str(r)) from None
    return {"task_id": task["id"], "arrival": remote.from_a2a(task["message"])}


@router.post("/arrivals/{task_id}/action")
async def a2ui_arrival_action(task_id: str, body: Dict[str, Any] = Body(default_factory=dict),
                              user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """Press the acting button of a view an A2A peer sent (see the module and interop/a2ui/act.py)."""
    from agentic_core.interop.a2ui import act
    try:
        return await act.press(task_id, (body if isinstance(body, dict) else {}).get("action"), user)
    except act.Refused as r:
        raise HTTPException(status_code=r.status, detail=str(r)) from None
