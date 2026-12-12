"""W3400 (G01; P6.21) - THE OWNER'S LOCAL PREVIEW OF EVERYTHING (the Owner's words of 11 Dec 2026: "I want to see the
product without holds for all approvals and reviews so I can see what users can see"; the 11 Dec decisions A1-A3).

WHAT IT IS. One process on the Owner's own laptop, started by the Owner at their own terminal
(`python -m agentic_core.preview on`, which asks them to type a word: agentic_core/preview/__main__.py). In that
process, and only while it runs, every BUILT held feature is shown, the rows `holds.stays_held` keeps back included
(the children's tools, the guardian link, child mode, the teaching circle and its recording screens), each page under a
PREVIEW banner that names the holds and what the public is waiting for. H10 (an outside identity) and H25 (real money)
never open, as everywhere.

WHAT IT IS NOT. Preview releases nothing. `holds.released()`, `holds.release_gate()`, the holds register, the scholar
review list and the list before public release are read, never written, and are byte-identical before, during and
after a preview; preview is a separate read path (`holds.preview_view()` beside `released()`, and one branch at the top
of `holds.is_open` that answers for this process only). It never counts as a review account's use, never approves,
signs off or releases anything (approve, sign-off and release writes are refused at the door: preview/web.py), and no
AI decides anything in it.

WHO CAN TURN IT ON. Nothing but `guard.activate`, called by the launcher after every refusal in guard.refusals() has
been read and found absent and the Owner has typed the word at an interactive terminal. There is NO setting that turns
it on, no environment variable, no file and no HTTP route: a machine that sets a variable or a page that sends a
request finds preview off. The state is this module's own, in this process's memory; it ends with the process (or
`guard.deactivate`), and then every answer is exactly today's.

THE VIEW. The Owner picks who they look as: the Owner (the administrator), an adult learner, a made-up child with the
Owner as guardian (child mode), or the public (every hold closed, as a user will see it). The launcher's --as sets the
first view; the banner's switcher sets a cookie that preview/web.py reads per request (and only while preview is on).
No account is made for any of them: each is a made-up person held here (PEOPLE), never written to the users store.

Every name below is made up. This module imports nothing of the platform at import time, so the launcher can set the
preview store's folders before any store reads its own.
"""
from __future__ import annotations

import contextvars
import time
from typing import Any, Dict, Optional

MARK = "preview"                                   # every preview person, record and log line carries it
VIEWS = ("owner", "adult", "child", "public")
DEFAULT_VIEW = "owner"
VIEW_SAID = {
    "owner": "the Owner, as the administrator",
    "adult": "an adult learner (made up)",
    "child": "a made-up child, with the Owner as guardian (child mode)",
    "public": "the public: every hold closed, as a user will see it today",
}
BAND = "PREVIEW: the Owner's own laptop only. Nothing here is released to the public."
SAID = ("The Owner's local preview: every built feature is shown, held ones included, to the Owner on this laptop "
        "only. Nothing is released, approved or signed off; the holds register and both lists before public release "
        "are read and never written; no outside call is made; everything written goes to the preview's own store of "
        "made-up people.")
RECORDING_STAYS = ("In preview a recording stays in this browser tab: it is never uploaded, kept or sent anywhere.")
REFUSED_WRITE = "Preview approves, signs off and releases nothing: this action is refused in preview."
REFUSED_SIGNUP = "Preview has no sign-up, registration or invitation: the only person is the Owner at this laptop."

#  THE MADE-UP PEOPLE: no account is made for any of them (no users store row); each is marked MARK. The child is
#  under 13, made up, with the Owner's preview person as its guardian and the guardian's consent recorded as the
#  preview seed's. No real name, age or school is ever taken: the child's fields are these constants only.
OWNER_ID = "preview-owner"
ADULT_ID = "preview-adult"
CHILD_ID = "preview-child"
CHILD_NAME = "Made-up child (preview)"
CHILD_AGE_BAND = "8-10"
CONSENT_AT = "2026-12-11T00:00:00Z"
PEOPLE: Dict[str, Dict[str, Any]] = {
    "owner": {"username": OWNER_ID, "user_id": OWNER_ID, "role": "admin", MARK: "owner"},
    "adult": {"username": ADULT_ID, "user_id": ADULT_ID, "role": "user", MARK: "adult"},
    "child": {"username": CHILD_ID, "user_id": CHILD_ID, "role": "user", MARK: "child", "review_mode": "child",
              "child": {"display_name": CHILD_NAME, "age_band": CHILD_AGE_BAND, "under_13": True, "synthetic": True,
                        "guardian": OWNER_ID, "guardian_id": OWNER_ID,
                        "consent": {"at": CONSENT_AT, "by": OWNER_ID,
                                    "how": "the Owner's preview seed attests a made-up guardian"}}},
}

_STATE: Dict[str, Any] = {"on": False, "since": None, "view": None}
_VIEW: contextvars.ContextVar = contextvars.ContextVar("w3400_preview_view", default=None)


def active() -> bool:
    """Whether this process is the Owner's preview (set only by guard.activate)."""
    return _STATE["on"] is True


def state() -> Dict[str, Any]:
    """A copy of the state, for the status answer and the tests."""
    return dict(_STATE)


def view() -> Optional[str]:
    """The view this request is looked as, or None when preview is off (the request's cookie, else the launcher's)."""
    if not active():
        return None
    v = _VIEW.get()
    return v if v in VIEWS else _STATE["view"]


def set_request_view(v: Optional[str]):
    """preview/web.py - the request's view (a cookie read while preview is on); a word not in VIEWS is ignored."""
    return _VIEW.set(v if v in VIEWS else None)


def reset_request_view(token) -> None:
    _VIEW.reset(token)


def person() -> Optional[Dict[str, Any]]:
    """The made-up person this request looks as (a copy), or None: preview off, or the public view."""
    v = view()
    if v is None or v == "public":
        return None
    p = PEOPLE[v]
    return {**p, "child": dict(p["child"])} if "child" in p else dict(p)


def is_preview_person(user: Any) -> bool:
    """Whether `user` is one of PEOPLE, while preview is on (a dict that only says MARK is not, preview off)."""
    if not active() or not isinstance(user, dict):
        return False
    kind = user.get(MARK)
    return kind in PEOPLE and user.get("user_id") == PEOPLE[kind]["user_id"]


def opens_holds() -> Optional[bool]:
    """holds.is_open's preview branch: None when preview is off (the gate answers as today), False for the public view
    (every hold closed), True otherwise (a built row opens; H10 and H25 never: holds.NEVER_OPENS is asked first)."""
    v = view()
    if v is None:
        return None
    return v != "public"


def made_up_child(acct: Any) -> bool:
    """Whether a child record is the preview's made-up child exactly (its name, band and guardian are the constants):
    a children's screen in preview shows no other child."""
    if not isinstance(acct, dict) or not isinstance(acct.get("child"), dict):
        return False
    c, mine = acct["child"], PEOPLE["child"]["child"]
    return (acct.get("user_id") == CHILD_ID and c.get("display_name") == mine["display_name"]
            and c.get("age_band") == mine["age_band"] and c.get("guardian_id") == OWNER_ID
            and c.get("synthetic") is True)


def _set(on: bool, view_: Optional[str]) -> None:
    """guard.activate / guard.deactivate only."""
    _STATE.update(on=on, since=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) if on else None,
                  view=view_ if on else None)
