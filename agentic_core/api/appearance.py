"""W2402 (P11.5; merged round D02) - THE APPEARANCE HOLD: whether the light theme and the appearance switch open for the
account signed in.

GET /api/v1/appearance/hold answers {hold, open, said, basis}, decided by agentic_core/holds.py is_open for the caller
exactly as GET /api/v1/qep/device-features decides H27: open only for one of the Owner's review accounts, never for a
child's account (in every shape the platform marks one), and with sign-in off for no one. The frontend reads it in
src/lib/appearanceHold.ts; an answer not read, or one that does not say open, is held, and the page then offers no
switch and draws the default, light (the Owner's default, 2026-12-12; a stored dark is kept). The dark lift, the 12px legibility floor and reduced motion are defect fixes for every account and are not held.
The answer keeps nothing and writes nothing (holds.is_open counts a review account's use, as for every hold).

HOLD_WHAT is the register row's `what` (docs/HOLDS_REGISTER.json); HOLD is its id, the register's next free id when
the round was applied (written here by the round's apply).
"""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends

from agentic_core.auth.core import get_current_user

router = APIRouter(prefix="/api/v1/appearance", tags=["appearance"])

HOLD = "H41"
HOLD_WHAT = "the light theme, the appearance switch, focus mode and saved layouts (Phase 11)"
HELD = ("The light theme and the appearance switch are built and held from the public until the Owner releases them; "
        "they are on for the Owner's review accounts only, and never for a child's account. The default, light, is drawn.")
BASIS = ("the holds register's row for the light theme, decided for the account signed in by the server; the choice "
         "itself is kept in this browser and in the person's own preferences, and this answer keeps nothing")


@router.get("/hold")
async def appearance_hold(user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """Whether the light theme and the switch open for the account signed in (see the module)."""
    from agentic_core import holds as _holds
    from agentic_core.auth import core as _core
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    child = who is not None and (isinstance(who.get("child"), dict) or _core.is_child_account(who))
    opened = who is not None and not child and _holds.is_open("H41", who)
    return {"hold": HOLD, "open": bool(opened), "said": _holds.delivered_line(HOLD) if opened else HELD, "basis": BASIS}
