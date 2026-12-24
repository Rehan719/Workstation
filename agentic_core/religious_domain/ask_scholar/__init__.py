"""AI ASK-A-SCHOLAR, LABELLED AI-GENERATED, EVERY SENTENCE CHECKED AGAINST ITS CITED SOURCE (P6.17; W1954 clauses 1-3
and W1955 clauses 4-6, built as merged round G54; the Owner's rulings of 28 Nov 2026 about 21:40 and 21:50 UK).

1. THE CORPUS (corpus.py): only sources with a register row and a licence for this use - the scholar-approved
   explanations (W1905: a text a rostered scholar approved in its exact words, with the scholar's name and date), the
   named English rendering (row pickthall-translation, read only from this machine's cache: nothing is fetched here)
   and the verified Arabic dataset by reference only (row tanzil-text-licence, verbatim: the renderer inserts its
   bytes, never the model's). A tafsir only with its licence row: none is admitted (quran-foundation-tafsir-terms was
   read on 2026-12-23, G92, and states no licence for any commentary; only the Owner admits one), and a row
   without a stated licence for this use (QUL's data, EveryAyah's audio) is never a source.
2. THE DRAFT (draft.py): the platform's own model (nothing is sent outside; by_rule keeps a religious call in) is given
   the retrieved spans and drafts; every sentence must carry a citation to a span and be supported by it, checked
   automatically and deterministically (support_check.py, adopting evidence/support.py, seam 27); one uncited or
   unsupported sentence blocks the whole answer. Any Arabic script the model writes is put through P6.18's gate
   (W1956: blocked and logged) and blocks the answer: no Qur'an Arabic is ever composed; a passage is named only by
   reference.
3. A PERSON'S OWN CASE (own_case.py): a question asking for a ruling on the asker's own case (marriage, divorce,
   inheritance, worship in their circumstances, health) is refused before any model is asked, pointing to a local
   scholar.
4. THE LABEL: every answer carries the one label (recitation_scoring/label.LABEL, drawn by AiLabel.tsx) with its
   sources shown; a scholar's review is optional, a later spot-check, never a gate; an answer a scholar later reviews
   shows the scholar's name and date, and every edit is kept (answers.py).
5. CALIBRATION (calibration.py): generated from a labelled set in the data folder, never typed: the support check's
   agreement with people's labels per answer type, and the own-case routing measured; an answer type below its
   threshold is not shown (and with no set, none is shown: the feature fails closed).
6. CHILDREN (child_form in draft.py): the child's form fills child mode's seam behind the guardian's switch, in a
   child's words, only on age-appropriate learning topics, a personal question refused with "ask your teacher or your
   parent or guardian", nothing kept; not ready until an answer type is calibrated.

HELD (H22): built, held from the public, open only to the Owner's review accounts (the standing convention: 423 with
HELD to every other account); a child's account never here (403, CHILD_ELSEWHERE: a child asks only through child mode,
H24). Nothing here approves, releases or edits a scholar's decision.
"""
from __future__ import annotations

from typing import Any

HOLD = "H22"
HOLD_WHAT = "AI Ask-a-Scholar drafts and answers"
HELD = ("Held: AI Ask-a-Scholar is built and held from the public until a scholar is rostered, the source corpus is "
        "approved, the solicitor has read it and the Owner releases it. It is open only to the Owner's review "
        "accounts, and this account is not one of them. Nothing was read, asked of a model or kept.")
CHILD_ELSEWHERE = ("This is a child's account: a child asks a question only on their own screen, where their parent or "
                   "guardian can switch it off. Nothing was read, asked of a model or kept.")


def _child(u: Any) -> bool:
    from agentic_core.auth import core as _core
    return isinstance(u, dict) and (isinstance(u.get("child"), dict) or bool(_core.is_child_account(u)))


def opens(user: Any) -> bool:
    """Whether the adult surface opens for this account: as the study companion's (H23), for H22. Fails closed."""
    from agentic_core import holds as _holds
    from agentic_core.auth import core as _core
    u = user if isinstance(user, dict) else None
    off = u is None and not _core.auth_enabled()
    from agentic_core import preview as _pv
    off = off or (_pv.is_preview_person(u) and not _core.auth_enabled() and not _child(u))
    if not off and (u is None or not _core.auth_enabled() or not u.get("username") or not u.get("user_id") or _child(u)):
        return False
    try:
        return bool(_holds.released(HOLD) or _holds.is_open("H22", u))
    except Exception:                       # noqa: BLE001 - a register not read whole, or no row: nothing opens
        return False


def _fill_the_childs_seam() -> None:
    from agentic_core.auth import child_accounts as _ca
    from agentic_core.religious_domain.ask_scholar import draft as _draft
    _ca.SEAMS["ask_a_scholar"] = _draft.child_answer
    _ca.SEAM_STATUS["ask_a_scholar"] = _draft.child_status


_fill_the_childs_seam()

from agentic_core.religious_domain.ask_scholar.api import router  # noqa: E402,F401  (the package's routes)
