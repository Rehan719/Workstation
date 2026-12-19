"""ONE SET OF ROUTES FOR A ROOM'S SCREEN SHARE AND WHITEBOARD, MOUNTED BY EACH DOMAIN BEHIND ITS OWN GATE (merged round
G52: W1917, P6.8 clause 2; FU-2718: an organisation's meeting reuses them, no second implementation).

mount(router, base, resolve) adds, under the router's prefix and `base` (a path whose own ids the domain's gate reads):

  GET  {base}/screen          who is sharing (an opaque peer id), and whether it is the caller
  POST {base}/screen/start    the caller starts sharing (one at a time)
  POST {base}/screen/stop     the caller stops their own share
  GET  {base}/board           the whiteboard's current page (?since=N: the items after N)
  POST {base}/board           the caller draws one item
  POST {base}/board/page      a new page (only where the domain lets the caller lead)

resolve(request, user) is the DOMAIN'S GATE: it reads the path's ids, asks its own gate and hold (an organisation's
channels' gate, the meeting's readers and H15; a teaching session's circle, its people and H15), raises the domain's
own refusal (an HTTPException) for anyone it does not let in, and returns a Room: the live core's key, the caller's
account id, whether the caller may lead (a new page), the domain's text check and the caller's role (a typed text's
label: "typed by <role>; not verified"). Nothing here reads a store.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Optional, Tuple

from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from agentic_core.auth.core import get_current_user
from agentic_core.live import rooms, screen, whiteboard

LEAD_ONLY = "Only the person leading this room starts a new page. Nothing was changed."


@dataclass
class Room:
    key: Tuple[str, str]
    account: str
    leads: bool = False
    text_check: Optional[Callable[[str], Optional[str]]] = None
    role: Optional[str] = None              # the caller's role, as a typed text's label names it (FU-2897)


class ItemIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    item: dict = Field(...)


def _do(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except rooms.Refused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)


def mount(router: Any, base: str, resolve: Callable[[Request, Any], Room]) -> None:
    """Add the six routes above to router under base, each asking resolve (the domain's gate) first."""

    def screen_state(request: Request, user: dict | None = Depends(get_current_user)):
        """W1917 - who is sharing a screen in this room (an opaque peer id); the media goes browser to browser."""
        r = resolve(request, user)
        return _do(screen.state, r.key, r.account)

    def screen_start(request: Request, user: dict | None = Depends(get_current_user)):
        """W1917 - the caller starts sharing their screen with this room's people (one share at a time)."""
        r = resolve(request, user)
        return _do(screen.start, r.key, r.account)

    def screen_stop(request: Request, user: dict | None = Depends(get_current_user)):
        """W1917 - the caller stops their own screen share."""
        r = resolve(request, user)
        return _do(screen.stop, r.key, r.account)

    def board_read(request: Request, since: int = 0, user: dict | None = Depends(get_current_user)):
        """W1917 - the whiteboard's current page, read by this room's people only."""
        r = resolve(request, user)
        return _do(whiteboard.read, r.key, r.account, max(0, int(since)))

    def board_draw(request: Request, body: ItemIn, user: dict | None = Depends(get_current_user)):
        """W1917 - the caller draws one stroke or one line of text on the whiteboard."""
        r = resolve(request, user)
        return _do(whiteboard.draw, r.key, r.account, body.item, r.text_check, r.role)

    def board_page(request: Request, user: dict | None = Depends(get_current_user)):
        """W1917 - a new page, by the person leading the room."""
        r = resolve(request, user)
        if not r.leads:
            _do(whiteboard.read, r.key, r.account)          # not in the room: the room's own answer first
            raise HTTPException(status_code=403, detail=LEAD_ONLY)
        return _do(whiteboard.new_page, r.key, r.account)

    router.add_api_route(f"{base}/screen", screen_state, methods=["GET"])
    router.add_api_route(f"{base}/screen/start", screen_start, methods=["POST"])
    router.add_api_route(f"{base}/screen/stop", screen_stop, methods=["POST"])
    router.add_api_route(f"{base}/board", board_read, methods=["GET"])
    router.add_api_route(f"{base}/board", board_draw, methods=["POST"])
    router.add_api_route(f"{base}/board/page", board_page, methods=["POST"])
