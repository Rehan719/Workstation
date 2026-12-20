"""IMMERSIVE LEARNING, PART 1 (W1918; P6.9 clauses 1, 3 and 4 with clause 2): the articulation views of each letter and
the learner's private memory palace, drawn by the shared scene module (apps/workstation-superapp/src/components/
immersive/Scene.tsx: a WebGL view where the browser has one, and always a flat view and a text equivalent the keyboard
walks). Mounted by religious_domain/api.py under /api/v1/qep/immersive: this router, then articulation.py's,
palace.py's and (W1919, P6.9 clause 2, merged round G53) settings.py's under the same prefix (the app's one mount
point: no module but the app's mounts include a router).

HOLD H16 (docs/HOLDS_REGISTER.json, "immersive learning"): built and held from the public until the Owner records an
educational benefit; ON for the Owner's review accounts only (agentic_core/holds.py is_open, asked in articulation.py
and palace.py), never for a child's account (W1958's child mode does not add the feature) and, with sign-in off, for
no one. A held route refuses (423) in the hold's one sentence and reads nothing; a child's account is refused (403).

TEACH, NEVER ASSESS. Nothing here listens, records, scores, marks, corrects or compares: no route reads or returns a
recording, a score or a result, no route asks for a microphone, a camera or a motion sensor, and nothing says anything
about how well a learner says a letter or knows a verse.

RELIGIOUS CONTENT. No Arabic is typed in this package: a letter's glyph is built from its code point by the page, and a
verse is named by its surah and ayah numbers and shown only in the verified dataset's bytes at that id (W1956's pinned
dataset, agentic_core/ai/quran_arabic_gate.dataset). A letter's teaching text and figure reach a learner only in the
exact form a scholar on the roster approved (scholar_review's gate); a review account sees each draft marked "draft,
not approved by a scholar" (hold H09's form). No tester, AI or review account approves or releases anything.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from agentic_core.auth.core import get_current_user
from agentic_core.religious_domain import roles as _roles
from agentic_core.religious_domain.immersive import articulation, palace

HOLD = articulation.HOLD
TEACH_SETTINGS = ("The historical settings and the virtual mosque are drawn through the same scene module, each "
                  "narrative shown only as a scholar approved it, each paragraph with its source.")
HOLD_WHAT = articulation.HOLD_WHAT
_ASKS = [Depends(get_current_user)]
router = APIRouter(prefix="/immersive", tags=["qep"], route_class=_roles.RoledRoute)


@router.get("", dependencies=_ASKS)
async def immersive_hold(user: dict | None = Depends(get_current_user)):
    """The hold's answer for the account signed in: whether the scenes open, and what opens them to the public."""
    from agentic_core import holds as _holds
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    opened = articulation.opened(who)
    return {"hold": HOLD, "open": bool(opened), "said": _holds.delivered_line(HOLD) if opened else articulation.HELD_SAID,
            "scenes": ["articulation", "memory_palace"] if opened else [],
            "teaches_only": articulation.TEACH_ONLY, "palace_said": palace.NOT_A_CERTIFICATION,
            "settings_open": bool(opened),      # W1919 (merged round G53) - the historical settings and the mosque
            "settings_said": TEACH_SETTINGS,
            "opens_when": articulation.OPENS_WHEN,
            "basis": f"the holds register's row {HOLD}, decided for the account signed in by the server"}
