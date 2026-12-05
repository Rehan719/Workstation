"""THE FOUR TRACKS (W1906; vision item P6.3 clause 2; element V13(b)): reading foundations, Tajwid, Quranic Arabic and
Tafsir, in the learner-facing order of decision 13 (the Owner's ruling of 2026-11-22: reading foundations, then Tajwid,
then understanding), a fixed list that nothing writes.

A TRACK'S STATE IS COMPUTED ON EVERY READ, NEVER STORED. A track is open only while BOTH hold:
(a) every text it teaches from is a row of the register of sources (docs/SOURCES.json) held with status current whose
    permits name this use: an entry of the row's "permits" that begins with the track's use sentence (USE, below, e.g.
    "teach the lessons of the Tajwid track"). The texts a track teaches from are the rows its entry in the lesson schema
    names (docs/QEP_LESSON_SCHEMA.json "tracks", W1773: "register_row", and any further rows in "texts"); the Owner
    chooses them (decision 14). No entry, or a row that is not current or whose permits do not name the use, and the
    track says "no licensed text recorded for this track". Review 1 (2026-12-04) - probed: a row read once and never
    again (no read_on, or read more than the register's review_days ago) opened its track for good. Each text's row must
    also be recently checked by the register's one staleness rule (scripts/sources_check.py row_standing: read_on within
    review_days); otherwise the track says "a licence row of this track's texts was not re-read within the register's
    review period";
(b) a scholar on the roster (agentic_core/api/scholar_review.py) is rostered for the track in a current spell (decision
    15; W1773's rule). Otherwise the track says "no scholar rostered for this track". Review 1 (2026-12-04) - probed:
    any name on the roster opened a track, the Owner's review account, a tester's, an AI tester's, a W1671 reviewer's,
    the administrator's, a child's and a name with no account among them, none of which may ever decide. With sign-in
    on, an entry counts only when its name is an account that could enter a decision on a lesson
    (lessons.not_a_scholars_account and screening.never_decides) and whose access is not revoked (review 2); with
    sign-in off the Owner enters the named scholar's decision, attested, and every rostered entry counts (sign-in off is
    the single-Owner machine: every route here is held for everyone there, so no learner reads a track's state).
A track that is not open says "not open" with every missing piece named. A lesson of a track that is not open is never
played to a learner (player.py), and a course on it is never complete (completion.py).

HELD. The four tracks, the lesson player, the next-lesson suggestion and the record of completion are built and held
from the public under the hold whose id is HOLD (docs/HOLDS_REGISTER.json, found by HOLD_WHAT; the next free id, written
here by w1906_apply.py, never typed by hand): it opens with sign-in on for one of the Owner's review accounts, or for
everyone on the Owner's dated release of HOLD, never for a child's account (adults only, the Owner's question Q-B1) and,
with sign-in off, for no one. Nothing here calls a model, and nothing here holds or shows Arabic.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

#  decision 13's order (the learner-facing order): the ids are this platform's, the names the ruling's
TRACKS = (("reading-foundations", "Reading foundations"), ("tajwid", "Tajwid"), ("quranic-arabic", "Quranic Arabic"),
          ("tafsir", "Tafsir"))
TRACK_IDS = tuple(t for t, _n in TRACKS)
OPEN, NOT_OPEN = "open", "not open"
NO_TEXT = "no licensed text recorded for this track"
NO_SCHOLAR = "no scholar rostered for this track"
NOT_RECHECKED = ("a licence row of this track's texts was not re-read within the register's review period "
                 "(docs/SOURCES.json review_days)")
ORDER_SAID = ("the learner-facing order, the Owner's ruling of 2026-11-22 (decision 13): reading foundations, then "
              "Tajwid, then Quranic Arabic and Tafsir (understanding)")
STATE_BASIS = ("a track is open only while every text it teaches from is a row of the register of sources held current "
               "whose permits name teaching this track's lessons, and a scholar on the roster is rostered for it in a "
               "current spell; computed on every read, never stored")

#  the hold's id: the next free id of docs/HOLDS_REGISTER.json, written here by w1906_apply.py and its row added by
#  w1906_part2_apply.py, each found by the row's what, never typed by hand
HOLD = "H37"
HOLD_WHAT = ("the Quran platform's four tracks, the lesson player, the next-lesson suggestion and the record of "
             "completion")
OPENS_WHEN = ("the Owner's dated release of this hold, once each track's texts are rows of the register of sources "
              "whose permits name teaching it and a scholar is rostered for it")
HELD = ("Held: the four tracks, the lesson player, the next-lesson suggestion and the record of completion are built and "
        "held from the public. What opens them: " + OPENS_WHEN + ". They are open only to the Owner's review accounts "
        "until then, and this account is not one of them. Nothing was read or written.")
CHILD_NEVER = ("This is a child's account: the tracks, the lesson player and the record of completion are for adult "
               "learners only in this phase. Nothing was read or written.")


def name_of(track_id: Any) -> Optional[str]:
    return dict(TRACKS).get(str(track_id or ""))


def use_of(track_id: str) -> str:
    """The use a text's register row must permit for this track: the start of an entry of its "permits"."""
    return f"teach the lessons of the {name_of(track_id)} track"


def _child(u: Any) -> bool:
    from agentic_core.religious_domain import authored_lessons as _al
    return _al._child(u)


def opens(user: Any) -> bool:
    """Whether the four tracks, the player, the suggestion and the record of completion open for this account: sign-in
    on, a signed-in adult, and the Owner's dated release of HOLD or one of the Owner's review accounts. Fails closed on
    any register problem."""
    from agentic_core import holds as _holds
    from agentic_core.auth import core as _core
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    u = _person2702(user)
    if u is None or not (_core.auth_enabled() or u.get(_holds.SIGN_IN_OFF)) or not u.get("username") \
            or not u.get("user_id") or _child(u):
        return False
    try:
        return bool(_holds.released(HOLD) or _holds.is_open("H37", u))
    except Exception:                       # noqa: BLE001 - a register not read whole, or no row: nothing opens
        return False


def review_view(user: Any) -> bool:
    """Hold H09: whether this account sees drafts, banded, in a reviewer view (one of the Owner's review accounts)."""
    from agentic_core import holds as _holds
    if not opens(user):
        return False
    try:
        return bool(_holds.is_open("H09", user))
    except Exception:                       # noqa: BLE001 - a register not read whole: no draft is shown
        return False


def texts_of(track_id: str, sch: Optional[Dict[str, Any]] = None) -> List[str]:
    """The register rows of the texts a track teaches from: its entries in the lesson schema (W1773), in order."""
    from agentic_core.religious_domain import lessons as _ls
    out: List[str] = []
    for t in _ls.tracks(sch):
        if str(t.get("id")) != track_id:
            continue
        extra = t.get("texts")
        rows = [t.get("register_row")] + (extra if isinstance(extra, list) else [])
        out +=[str(r) for r in rows if isinstance(r, str) and r]
    return list(dict.fromkeys(out))


def _folded(s: Any) -> str:
    return " ".join(str(s or "").split()).casefold()


def permits_use(row: Any, track_id: str) -> bool:
    """Whether a register row is held current and one of its permits begins with this track's use."""
    if not isinstance(row, dict) or row.get("status") != "current":
        return False
    permits = row.get("permits")
    use = _folded(use_of(track_id))
    return isinstance(permits, list) and any(isinstance(p, str) and _folded(p).startswith(use) for p in permits)


def recently_checked(row: Any) -> bool:
    """Review 1 - whether a row was read within the register's review period (the one staleness rule,
    scripts/sources_check.py row_standing: a current row read more than review_days ago is not recently checked; a row
    with no date read, or one dated after today, is not)."""
    import datetime as _dt
    import json as _json
    from agentic_core.religious_domain import passages as _ps
    try:
        review = int(_json.loads(_ps.REGISTER.read_text(encoding="utf-8")).get("review_days") or 90)
        age = (_dt.date.today() - _dt.date.fromisoformat(str((row or {}).get("read_on")))).days
    except (OSError, ValueError, TypeError, AttributeError):
        return False
    return 0 <= age <= review


def _could_decide(name: Any, users: Optional[Dict[str, Any]]) -> bool:
    """Review 1 - whether a roster entry's name is an account that could enter a decision on a lesson: with sign-in on,
    a person's own plain account (lessons.not_a_scholars_account, which refuses every account carrying a mark of
    another kind: a tester's or AI tester's, W1673, among them) and never one of the Owner's review accounts (W1809,
    screening.never_decides); with sign-in off, every rostered entry (the Owner enters the decision)."""
    from agentic_core.auth import core as _core
    if not _core.auth_enabled():
        return True
    from agentic_core.religious_domain import lessons as _ls
    from agentic_core.religious_domain import screening as _screening
    acct = (users or {}).get(str(name)) if isinstance(name, str) else None
    #  review 2 (2026-12-04) - probed: a scholar whose access the administrator revoked (W1672: every sign-in and key of
    #  the account refused) still opened the track, though that account can never enter a decision again. A revoked
    #  account counts for nothing; the Owner rosters another scholar
    if not isinstance(acct, dict) or _core.access_revoked(acct):
        return False
    try:
        return _ls.not_a_scholars_account(acct) is None and _screening.never_decides(acct) is None
    except Exception:                       # noqa: BLE001 - an account whose kind cannot be read counts for nothing
        return False


def rostered(track_id: str) -> int:
    """How many scholars on the roster are rostered for the track in a current spell and could decide (never who)."""
    from agentic_core.api import scholar_review as _sr
    from agentic_core.auth import core as _core
    from agentic_core.religious_domain import lessons as _ls
    try:
        users = _core._load_users_strict() if _core.auth_enabled() else None
    except Exception:                       # noqa: BLE001 - a users store not read whole: no entry counts
        return 0
    return sum(1 for name, e in _sr.roster().items()
               if isinstance(e, dict) and track_id in (e.get("tracks") or []) and _ls._spell_of(e, track_id)
               and _could_decide(name, users))


def state(track_id: str) -> Dict[str, Any]:
    """One track's state, computed now: open, or not open with every missing piece named."""
    from agentic_core.religious_domain import passages as _ps
    rows = _ps.register_rows() or {}
    texts = texts_of(track_id)
    said_texts = [{"row": r, "status": (rows.get(r) or {}).get("status") or "not in the register",
                   "permits_this_use": permits_use(rows.get(r), track_id),
                   "recently_checked": recently_checked(rows.get(r))} for r in texts]
    missing = []
    if not texts or not all(t["permits_this_use"] for t in said_texts):
        missing.append(NO_TEXT)
    elif not all(t["recently_checked"] for t in said_texts):          # review 1 - a stale licence row opens nothing
        missing.append(NOT_RECHECKED)
    if not rostered(track_id):
        missing.append(NO_SCHOLAR)
    opened = not missing
    return {"id": track_id, "name": name_of(track_id), "order": TRACK_IDS.index(track_id) + 1,
            "state": OPEN if opened else NOT_OPEN, "open": opened, "missing": missing, "texts": said_texts,
            "use": use_of(track_id),
            "said": (f"{name_of(track_id)}: open" if opened else
                     f"{name_of(track_id)}: not open - " + "; ".join(missing))}


def every() -> List[Dict[str, Any]]:
    """The four tracks in decision 13's order, each with its state now."""
    return [state(t) for t in TRACK_IDS]


def is_open(track_id: Any) -> bool:
    return str(track_id or "") in TRACK_IDS and state(str(track_id))["open"]


def open_ids() -> List[str]:
    return [t["id"] for t in every() if t["open"]]
