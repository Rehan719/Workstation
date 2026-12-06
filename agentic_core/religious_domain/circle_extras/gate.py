"""THE HOLD OF THE CIRCLE'S EXTRAS (merged round M44: W1828, W1829; P5.17 clauses 4 and 5). Not a route module.

Everything in religious_domain/circle_extras is built, held from the public and ON for the Owner's review accounts
only (the Owner's ruling of 2026-11-28 ~20:45 UK), under the hold whose id is HOLD: the next free id of
docs/HOLDS_REGISTER.json, written here by w1828_apply.py and its row added by w1828_part2_apply.py, each found by the
row's what, never typed by hand. A route opens only with sign-in on, for a signed-in adult, when the Owner's dated
release of HOLD is in its row or the account is one of the Owner's review accounts (holds.is_open). The circle's
own parts (the note pinned to a word, the attestation, the shared total, the judged event) ask the teaching circle's
gate first (hold H28, circle.caller), so each is held twice. A child's account is never admitted: child mode's floor
refuses it before any route here (W1958), and this gate refuses it again. A register not read whole opens nothing.
No tester, AI or review account approves, attests or releases anything here: the hold opens a view, never a
decision.
"""
from __future__ import annotations

from typing import Any

from agentic_core.religious_domain import circle as _ci

#  the hold's id: written here by w1828_apply.py (the register's next free id, found by the row's what)
HOLD = "H32"
HOLD_WHAT = ("the Quran platform's circle extras: the educator's note pinned to a word, the educator's attestation held "
             "for a scholar's review of its wording, the personal challenge, the circle's shared total and the judged "
             "event held for a real marking scheme")
HELD = ("Held: the educator's note pinned to a word, the educator's attestation, the personal challenge, the circle's "
        f"shared total and the judged event are built and held from the public until the Owner's dated release. They "
        f"are open only to the Owner's review accounts (hold {HOLD}), and this account is not one of them. Nothing was "
        "read or written.")
CHILD_NEVER = ("This is a child's account: the personal challenge, the circle's total and the judged event are for "
               "adults only, and no child takes part or is placed. Nothing was read or written.")
SIGNED_OUT = ("Sign-in is off, so nothing is kept here: a personal challenge is kept only for a signed-in person. "
              "Nothing was read or written.")
TARGET_HELD = ("That account cannot take part while these are held: they open only for the Owner's review accounts "
               "until the Owner's dated release, and an account they do not open for could not see what was kept of "
               "it. Nothing was changed.")


def _child(u: Any) -> bool:
    from agentic_core.auth import core as _core
    return isinstance(u, dict) and (isinstance(u.get("child"), dict) or bool(_core.is_child_account(u)))


def opens(user: Any) -> bool:
    """Whether the extras open for this account: sign-in on, a signed-in adult, and the Owner's dated release of HOLD
    or one of the Owner's review accounts. Fails closed on any register problem."""
    from agentic_core import holds as _holds
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    u = _person2702(user)
    if u is None or not (_ci._signed_in() or u.get("sign_in_off")) or not u.get("username") or not u.get("user_id") \
            or _child(u):
        return False
    try:
        return bool(_holds.released(HOLD) or _holds.is_open("H32", u))
    except Exception:                       # noqa: BLE001 - a register not read whole, or no row: nothing opens
        return False


def circle_caller(user: Any) -> dict:
    """The signed-in person for a circle part: the teaching circle's gate first (H28), then this hold."""
    u = _ci.caller(user if isinstance(user, dict) else None)
    if not opens(u):
        raise _ci.Refusal(423, HELD)
    return u


def own_caller(user: Any) -> dict:
    """The signed-in person for the personal challenge (no circle needed): sign-in on, an adult, this hold open."""
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    u = _person2702(user)
    if not _ci._signed_in() and not (u or {}).get("sign_in_off"):
        raise _ci.Refusal(423, SIGNED_OUT)
    if _child(u):
        raise _ci.Refusal(403, CHILD_NEVER)
    if not opens(u):
        raise _ci.Refusal(423, HELD)
    return u


def target_opens(target: Any) -> bool:
    """Whether an account named by the educator (a learner, a judge) is one both holds open for now."""
    return bool(_ci.opens(target) and opens(target))
