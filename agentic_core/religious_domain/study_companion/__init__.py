"""THE STUDY COMPANION OVER THE QUR'AN'S TEXT (W1957; vision item P6.18 clause 3; the Owner's ruling of 28 Nov 2026,
the safe form: the AI selects, quotes and explains; the Arabic shown is always the verified source; the AI never writes
new Qur'anic text).

A learner gives a theme or question in English, or names a passage by its numbers. For a theme, the platform's own
model (the native fabric: nothing is sent outside the platform, data_class.by_rule keeps a religious call in) SELECTS
passages, and only the references it writes are kept from its answer: every other word it wrote is dropped and never
shown. For each passage the companion answers:
- THE QUOTE, BY ID: the passage's reference in W1956's form ({{quran:SURAH:AYAH:FIRST-LAST}}), which the page draws
  through W1956's renderer (GET /api/v1/quran/quotes, components/qep/QuotedText.tsx) with the licensed dataset's own
  bytes, or the renderer's sentence for why it is withheld (the file writes the Basmala at that
  verse 1's head, or no dataset is pinned). The model's own output
  passed W1956's gate on its way (the gateway), so any Arabic it wrote was blocked and logged for the Owner;
- THE NAMED ENGLISH RENDERING, QUOTED: the 1930 rendering of the meanings (row pickthall-translation), fetched by the
  page from GET /api/v1/qep/translation/{surah}/{ayah} for each request; never a translation of the companion's own
  (X10 stands): no field of the answer carries a model's rendering of the meanings;
- THE EXPLANATION, ONLY FROM APPROVED TEXTS: each explanation of the verse a scholar on the roster approved in its
  exact words (W1905, authored_lessons/explanations.answers), with the scholar's name and date, or NO_EXPLANATION when
  none is approved yet. A text in review, a draft and anything a model wrote are never shown as an explanation.
A RULING QUESTION is never answered: it is read before any model is asked (the Horizon membrane's religious-ruling
gate, and RULING_WORDS, since every question here is about the faith) and routed to Ask a Scholar (vision item P6.17,
hold H22), saying whether that is open; no model is asked and no passage is selected.

NO TEXT IS KEPT: the question is not stored (the gateway's call keeps no text and enters no recall pool; its log keeps
only a row that the call was made, and W1956's gate logs any Arabic the model wrote that is not the source; review 2).
Arabic script in a question is refused, read after escapes are read (the gate's own reading), never said
back.

HELD (hold HOLD of docs/HOLDS_REGISTER.json, found by HOLD_WHAT): built, held from the public, ON for the Owner's review
accounts only, with sign-in on, never for a child's account (adults only in this phase) and, with sign-in off, for no
one: every other account is answered 423 with HELD (review 1: the standing convention for a hold), a child's 403 with
CHILD_NEVER. A review account sees, asks and reads only: it approves, releases
or edits nothing, and it never acts as a scholar.
"""
from __future__ import annotations

from typing import Any

#  the hold's id and its register row's what, as docs/HOLDS_REGISTER.json holds them (the row P6.17's planning made)
HOLD = "H23"
HOLD_WHAT = "the AI study companion over the Qur'an's text"
HELD = ("Held: the study companion over the Qur'an's text is built and held from the public until the Owner releases "
        "it. It is open only to the Owner's review accounts, and this account is not one of them. Nothing was read, "
        "asked of a model or kept.")
CHILD_NEVER = ("This is a child's account: the study companion is for adult learners only in this phase. Nothing was "
               "read, asked of a model or kept.")


def _child(u: Any) -> bool:
    from agentic_core.auth import core as _core
    return isinstance(u, dict) and (isinstance(u.get("child"), dict) or bool(_core.is_child_account(u)))


def opens(user: Any) -> bool:
    """Whether the companion opens for this account: sign-in on, a signed-in adult, and the Owner's dated release of
    HOLD or one of the Owner's review accounts. Fails closed on any register problem."""
    from agentic_core import holds as _holds
    from agentic_core.auth import core as _core
    u = user if isinstance(user, dict) else None
    #  W2702 - sign-in off (no account; nothing of a request is kept): holds.is_open decides, never on production
    off = u is None and not _core.auth_enabled()
    from agentic_core import preview as _pv3400       # W3400 - the preview's made-up person is sign-in off too
    off = off or (_pv3400.is_preview_person(u) and not _core.auth_enabled() and not _child(u))
    if not off and (u is None or not _core.auth_enabled() or not u.get("username") or not u.get("user_id") or _child(u)):
        return False
    try:
        return bool(_holds.released(HOLD) or _holds.is_open("H23", u))
    except Exception:                       # noqa: BLE001 - a register not read whole, or no row: nothing opens
        return False


from agentic_core.religious_domain.study_companion.api import router  # noqa: E402,F401  (the package's routes)
