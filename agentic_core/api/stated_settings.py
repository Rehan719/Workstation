"""SETTINGS FROM WHAT AN ADULT STATES (G47; W1903, P6.2 clause 4), held as H57, ON for the Owner's review accounts only.

P6.2 clause 4: "settings that adapt to what a person states: themes, density, pacing, layout and navigation by a stated
adult age band, role, skill and learning preference". ACCEPT: "no setting reads an inferred state (X6)".

THE PROFILE IS STATED, NEVER INFERRED. The four fields are chosen by the adult from fixed lists (OPTIONS); the
settings are worked out from those four alone by adapt(), a pure function of its keyword arguments: it reads no
store, no activity, no clock, no device, no voice, no history and no other person, and nothing here keeps anything.
The person reads the suggested settings with the field each came from, and applies them in Settings on their own
click (pages/Settings.tsx, components/StatedSettings.tsx), where they are kept as their own preferences in this browser
(lib/userPrefs.ts); they can change any of them by hand after. A child's account never reaches this (child mode:
core.child_may_call), and the age bands are adult bands only.

    GET  /api/v1/settings/stated/options   the four fixed lists and what each setting means
    POST /api/v1/settings/stated/adapt     the four stated fields -> the five settings, each with its basis
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from agentic_core.auth.core import get_current_user

HOLD = "H57"
#  G143 (P6.2 clause 4) - LAYOUT IS WORKED OUT AGAIN, AND THE SHELL READS IT. G62 (FU-2878) took it out because no page
#  read it, by its row's second branch; the clause itself still names layout, and with it gone the stated role changed
#  nothing. "simple" starts the shell with the dock folded to its rail (lib/layoutMemory.ts startLayout,
#  components/layout/Shell.tsx): presentation only, nothing removed, and the person opens the dock by hand as before.
LEARNER = "learner"
OPTIONS = {
    "age_band": ("18-24", "25-39", "40-59", "60 and over"),
    "role": ("learner", "teacher", "guardian", "administrator"),
    "skill": ("new to this", "some experience", "confident"),
    "preference": ("step by step", "an overview first", "reading", "listening"),
}
SETTINGS = {
    "theme": ("light", "high contrast"),
    "density": ("standard", "large"),
    "pacing": ("unhurried", "standard"),
    "layout": ("simple", "standard"),
    "navigation": ("guided", "open"),
}
STATED_ONLY = ("Worked out only from the four things you stated here: nothing you did, no device, no voice and no "
               "history is read, and nothing is kept. You can change each setting by hand after.")
HELD = "Settings from what you state are held from the public (H57): they open only for the Owner's review accounts."

router = APIRouter(prefix="/api/v1/settings/stated", tags=["settings"])


class Stated(BaseModel):
    model_config = {"extra": "forbid"}
    age_band: str
    role: str
    skill: str
    preference: str


def adapt(*, age_band: str, role: str, skill: str, preference: str) -> dict:
    """The five settings from the four stated fields, and the field each came from. A pure function: the same four
    answers always give the same settings, and nothing else is read."""
    for k, v in (("age_band", age_band), ("role", role), ("skill", skill), ("preference", preference)):
        if v not in OPTIONS[k]:
            raise ValueError(f"{k} is one of: {', '.join(OPTIONS[k])}")
    later = age_band == "60 and over"
    new = skill == "new to this"
    out = {
        "theme": ("high contrast" if later else "light",
                  f"your age band ({age_band})" + (": text at 7:1 or more" if later else "")),
        "density": ("large" if later or new else "standard",
                    f"your age band ({age_band}) and skill ({skill})"),
        "pacing": ("unhurried" if new or preference == "step by step" else "standard",
                   f"your skill ({skill}) and how you like to learn ({preference})"),
        "layout": ("simple" if new or role == LEARNER and preference == "step by step" else "standard",
                   f"your skill ({skill}), role ({role}) and how you like to learn ({preference})"),
        "navigation": ("guided" if new or preference in ("step by step", "listening") else "open",
                       f"your skill ({skill}) and how you like to learn ({preference})"),
    }
    return {k: {"value": v, "from": why} for k, (v, why) in out.items()}


def _open(user) -> None:
    from agentic_core import holds
    if not holds.is_open("H57", user):
        raise HTTPException(status_code=403, detail=HELD)


@router.get("/options")
async def stated_options(user: dict | None = Depends(get_current_user)):
    _open(user)
    return {"options": {k: list(v) for k, v in OPTIONS.items()}, "settings": {k: list(v) for k, v in SETTINGS.items()},
            "said": STATED_ONLY}


@router.post("/adapt")
async def stated_adapt(req: Stated, user: dict | None = Depends(get_current_user)):
    _open(user)
    try:
        settings = adapt(age_band=req.age_band, role=req.role, skill=req.skill, preference=req.preference)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return {"settings": settings, "stated": req.model_dump(), "kept": False, "said": STATED_ONLY}
