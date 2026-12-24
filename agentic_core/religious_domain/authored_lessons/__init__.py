"""HUMAN-AUTHORED QURAN LESSONS AND THEIR EXPLANATIONS (W1905; vision item P6.3 clauses 1 and 6; elements V13(a), V17).

A lesson a named author writes reaches a learner only through a scholar's decision that binds its exact version, and an
explanation of one of its passages only in the exact text a scholar approved. Mounted by one line of
religious_domain/api.py under /api/v1/qep (the routes are in api.py of this package).

WHO DOES WHAT
- AN AUTHOR is an account the Owner names by command on the machine (python -m
  agentic_core.religious_domain.authored_lessons.store name-author ACCOUNT --confirm ACCOUNT): a person's own plain
  account, never a tester's, an AI tester's, a reviewer's, a review account, a child's or the administrator's. The
  command records who named them (the Owner's command) and when. An author writes drafts (their own record), edits them
  and puts them to the scholars; an edit to a version already put to the scholars is a new version, in review.
- A SCHOLAR on the roster (agentic_core/api/scholar_review.py), rostered for the lesson's track, decides each version
  from their own plain account at POST /api/v1/scholar-review/decide, with the fingerprint of the text they read
  (seen_hash); with sign-in off the Owner enters the named scholar's decision, attested. No tester, AI tester, review
  account, reviewer, child or administrator decides, and no route here decides anything.
- A LEARNER reads a lesson's latest version a scholar approved, while its text is still that text, with the scholar's
  name and date; asks for an explanation of a passage (queued as a request record, after the opt-in); and sees an
  explanation only in a scholar's approved exact text.

HELD. The learner's side (the published lessons and the explanation requests) is built and held from the public under
the hold whose id is HOLD (docs/HOLDS_REGISTER.json, found by HOLD_WHAT; the next free id, written here by
w1905_apply.py, never typed by hand): it opens with sign-in on for one of the Owner's review accounts, or for everyone
on the Owner's dated release of HOLD, never for a child's account (adults only, the Owner's question Q-B1) and, with
sign-in off, for no one. Drafts are shown to a review account in a reviewer view only, banded "draft, not approved by a
scholar" and the review band (hold H09, the learner-facing lessons and explanations while no scholar is rostered). The
author's own page is not a public surface: it opens for a named author only.

RELIGIOUS CONTENT. A lesson names its passages by surah, ayah and word numbers, never by their Arabic: any Arabic
script in a lesson or explanation field is refused (read after removing invisible and direction characters and after
NFKC folding, every Arabic block of composed_text.VOICE_ARABIC_RANGES). Nothing here calls a model: no explanation is
drafted by one in this round.
"""
from __future__ import annotations

from typing import Any

#  the hold's id: the next free id of docs/HOLDS_REGISTER.json, written here by w1905_apply.py and its row added by
#  w1905_part2_apply.py, each found by the row's what, never typed by hand
HOLD = "H35"
HOLD_WHAT = ("human-authored Quran lessons and their explanations: a lesson's version a scholar approved, shown to a "
             "learner, and a learner's request for an explanation of a passage, answered only by a scholar's approved "
             "text")
HELD = ("Held: lessons written by a named author, and explanations of their passages, are built and held from the "
        "public until the Owner releases them. They are open only to the Owner's review accounts, and this account is "
        "not one of them. Nothing was read or written.")
CHILD_NEVER = ("This is a child's account: lessons and explanations are for adult learners only in this phase. "
               "Nothing was read or written.")


def _child(u: Any) -> bool:
    from agentic_core.auth import core as _core
    return isinstance(u, dict) and (isinstance(u.get("child"), dict) or bool(_core.is_child_account(u)))


def opens(user: Any) -> bool:
    """Whether the learner's side opens for this account: sign-in on, a signed-in adult, and the Owner's dated release of
    HOLD or one of the Owner's review accounts. Fails closed on any register problem."""
    from agentic_core import holds as _holds
    from agentic_core.auth import core as _core
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    u = _person2702(user)
    if u is None or not (_core.auth_enabled() or u.get(_holds.SIGN_IN_OFF)) or not u.get("username") \
            or not u.get("user_id") or _child(u):
        return False
    try:
        return bool(_holds.released(HOLD) or _holds.is_open("H35", u))
    except Exception:                       # noqa: BLE001 - a register not read whole, or no row: nothing opens
        return False


def review_view(user: Any) -> bool:
    """Hold H09: whether this account sees drafts, in a reviewer view, banded (one of the Owner's review accounts)."""
    from agentic_core import holds as _holds
    if not opens(user):
        return False
    try:
        return bool(_holds.is_open("H09", user))
    except Exception:                       # noqa: BLE001 - a register not read whole: no draft is shown
        return False


def export_parts(key: str, user: Any) -> dict:
    """The learner's export (GET /api/v1/qep/learner/{uid}/export): their explanation requests, and the lessons this
    account wrote as a named author, whole; each None when none is kept."""
    from agentic_core.religious_domain.authored_lessons import explanations as _ex
    from agentic_core.religious_domain.authored_lessons import store as _st
    from agentic_core.religious_domain.authored_lessons import completion as _cp
    #  W1906 - and their lesson completions and records of completion (qep_lesson_completions)
    return {"explanation_requests": _ex.export_of(key), "authored_lessons": _st.export_of(user) or None,
            "lesson_completions": _cp.export_of(key)}


def delete_parts(key: str) -> list:
    """The learner's own delete (DELETE /api/v1/qep/learner/{uid}): their explanation requests. A lesson they wrote as
    an author is not a learner's record: the account erasure takes it (retention.ERASERS)."""
    from agentic_core.religious_domain.authored_lessons import explanations as _ex
    from agentic_core.religious_domain.authored_lessons import completion as _cp
    return _ex.delete_own(key) + _cp.delete_own(key)          # W1906 - and their completions


def replay_self_delete(key: str, at: str) -> int:
    """G81 (FU-2926) - the learner's own delete run again after a restore, on their requests and their completions: a
    file whose first entry was kept at or before AT is one from before the delete, and goes whole; a file begun since
    stays whole. A file that cannot be read raises (the replay stops)."""
    from agentic_core.religious_domain.authored_lessons import explanations as _ex
    from agentic_core.religious_domain.authored_lessons import completion as _cp
    n = 0
    for mod, times in ((_ex, lambda d: [r.get("asked_at") for r in d.get("requests") or [] if isinstance(r, dict)]),
                       (_cp, lambda d: [f.get("finished_at") for f in d.get("facts") or [] if isinstance(f, dict)])):
        if not mod.path_for(key).exists():
            continue
        kept = [str(t or "") for t in times(mod._load(key))]
        if not kept or min(kept) <= at:
            n += len(mod.delete_own(key))
    return n


from agentic_core.religious_domain.authored_lessons.api import router  # noqa: E402,F401  (the package's routes)
