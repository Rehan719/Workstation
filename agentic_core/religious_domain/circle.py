"""THE TEACHING CIRCLE (W1777 and W1778, merged round M33; P5.17 clause 4, the restart's later item f).

OWNER RULING 2026-11-22 (the row's why): the Owner names the educator; the first stage is capped at one educator and one
circle until it has been reviewed; a recording shared with a teacher is kept 30 days from sharing, deletable by the
learner at any time and deleted automatically when the period ends, and is never Quran Foundation audio re-hosted.
This module holds the circle's one store, its rules and the Owner's command; the routes are on the Quran platform's
own router (religious_domain/api.py), which asks this module for everything it answers. Not a route module.

1. THE EDUCATOR is named only by the Owner's command on the machine that holds the data:

       sudo docker exec -it workstation python -m agentic_core.religious_domain.circle name-educator ACCOUNT \\
           --confirm ACCOUNT

   No route, page, tester, reviewer or AI account names one: name_educator is called by main() alone. The account
   must be one the users store holds, an adult's (never a child's account) and not a reviewer's (a reviewer reads only
   its own). While the first stage is capped (EDUCATOR_CAP, CIRCLE_CAP) a second educator is refused; only a later
   ruling lifts the cap, and nothing here lifts it.
2. THE CIRCLE. The educator makes one circle (a second is refused by the cap) and adds adult learners by account, each
   learner's religious-data opt-in standing first (consent.stands, W1729); a learner can leave, and what was kept of
   them in the circle goes with them.
3. ASSIGNMENTS AND COMPLETION AS A FACT. The educator assigns a passage by its passage id, with an optional
   instruction in the educator's own words (never composed: nothing here calls a model, and the verse is always shown
   from its named source, so an instruction carries no Arabic script). A learner's completion is kept as three dated
   facts only: assigned, opened, marked done (a day each). Never a score, a duration, a similarity or a ranking: the
   store has no field for one. A done assignment offers practise again: the passage's existing practice door.
4. THE SHARE RECORD (W1778). A learner shares, with their circle's educator only, an assignment's facts, a note written
   for the educator, or a recording; each share says what, when, with whom and until when, and "Stop sharing" removes
   it from the educator's view at once.
5. THE PRIVATE PINNED NOTE (W1778). A learner pins a note to a passage; only the learner reads it (the educator,
   another learner, any other account and an administrator's page are answered as for no note); it is in the
   learner's export and the administrator's erasure removes it (agentic_core/retention.py).
6. THE SHARED RECORDING (W1778). Kept outside the web root (RECORDINGS under the data root), read only by the learner
   and their circle's educator, refused on read once its period has ended and deleted by the heartbeat's sweep
   (expire_recordings), deletable by the learner at any time. Only a recording made in a browser (WebM, Ogg or MP4
   audio, read from its bytes) is taken: an MP3 or an ID3-tagged file, the publisher's format, is refused, so no
   publisher audio is re-hosted. Nothing listens to, scores or transcribes a recording. The public opener is
   QEP_SHARED_RECORDINGS_ENABLED (off; never set in the tree), turned on by the Owner after the solicitor's review.

HOLD H28 (docs/HOLDS_REGISTER.json; the Owner's ruling of 2026-11-28 ~20:45 UK): everything here is built, held from
the public and ON for the Owner's review accounts. Every route answers 423 with HELD before any read or write unless
sign-in is on and either the Owner's dated release of H28 is in its row or the account signed in is one of the Owner's
review accounts (holds.is_open). A shared recording opens for a review account through the same hold, and for anyone
else only once the release AND the switch say so. With sign-in off nothing is kept here. A child's account is never
admitted (child mode's floor refuses it first; the gate refuses it again), so no child's data is ever in a circle.

ONE STORE: STORE under the data root, read whole (an unreadable store is refused with 503, nothing written) and written
whole by replace under its lock; the recordings' bytes beside it in RECORDINGS. Their retention entries are in
docs/RETENTION_REGISTER.json; every period there is the Owner's. The heartbeat's sweep deletes only a shared
recording whose period has ended, and its share record: never a note, an assignment, a circle or an entity.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import os
import re
import sys
import time
import unicodedata
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple

STORE = "qep_circle.json"
RECORDINGS = "qep_circle_recordings"   # a folder beside the store (named literally where it is opened)
HOLD_ID = "H28"
RECORDINGS_SWITCH = "QEP_SHARED_RECORDINGS_ENABLED"
COMMAND = "python -m agentic_core.religious_domain.circle"
EDUCATOR_CAP = 1                     # OWNER RULING 2026-11-22: one educator and one circle until the first stage is
CIRCLE_CAP = 1                       # reviewed; only a later ruling lifts either
SHARE_DAYS = 30                      # OWNER RULING 2026-11-22: a shared recording is kept 30 days from sharing
INSTRUCTION_CAP = 500
NOTE_CAP = 2000
RECORDING_CAP = 5 * 1024 * 1024
RECORDINGS_PER_LEARNER = 5
PARTS = ("educators", "circles", "assignments", "shares", "notes",
         #  M44 (W1828, W1829): the later parts, each with its own rules in religious_domain/circle_extras
         "word_notes", "attestations", "challenges", "events", "tallies",
         #  G49 (W1909, P6.5 clauses 1 and 3): lessons and quizzes assigned, announcements, written feedback on a
         #  share, and the effort board's opt-ins (circle_extras/coursework.py and board.py)
         "lesson_assignments", "announcements", "feedback", "board",
         #  G81 (FU-2936): results a learner chose to keep for their teacher (circle_extras/spot_checks.py)
         "spot_checks",
         #  G81 (FU-2926): which learners' own deletes this file has already had (a random word each, no person and no
         #  time of day), and when the file began; read by replay_self_delete only
         "self_deletes")
#  a store written before M44 (or G49, or G81) holds none of the later parts: each is read as empty, and written on the next
#  change
LATER_PARTS = ("word_notes", "attestations", "challenges", "events", "tallies",
               "lesson_assignments", "announcements", "feedback", "board", "spot_checks", "self_deletes")
#  G49 (W1909, P6.5 clause 2): more than one circle per educator, held (hold H11) until the first stage's review
#  (decision 18). While H11 is held for an account (everyone but the Owner's review accounts) CIRCLE_CAP stands; where
#  H11 opens for the educator signed in, they make up to MORE_CIRCLES_CAP circles of their own. Nothing here lifts
#  EDUCATOR_CAP: a second educator stays held (teachers.second_educator, G46).
MORE_CIRCLES_HOLD = "H11"
MORE_CIRCLES_CAP = 5
SHARE_KINDS = ("facts", "note", "recording")
AUDIO_KINDS = ("audio/webm", "audio/ogg", "audio/mp4")
#  Arabic script, built from its code points (never typed): the verse is shown from its named source, never as typed
_ARABIC = re.compile("[" + "".join(f"{chr(a)}-{chr(b)}" for a, b in (
    (0x600, 0x6FF), (0x750, 0x77F), (0x870, 0x8FF), (0xFB50, 0xFDFF), (0xFE70, 0xFEFF), (0x10EC0, 0x10EFF),
    (0x10E60, 0x10E7F), (0x1EE00, 0x1EEFF))) + "]")     # M44 review 2: the Rumi numerals and mathematical symbols

HELD = ("Held: the teaching circle (an educator the Owner names, one circle, assignments kept as dated facts, shares, "
        "private pinned notes and shared recordings) is built and held from the public until the Owner's dated "
        "release. It is open only to the Owner's review accounts (hold H28), and this account is not one of them. "
        "Nothing was read or written.")
SIGNED_OUT = ("Sign-in is off, so nothing is kept here: a circle, an assignment, a share or a note is kept only for a "
              "signed-in person. Nothing was read or written.")
CHILD_NEVER = ("This is a child's account: the teaching circle is for adults only, and a child's account is never "
               "added to one. Nothing was read or written.")
AI_TESTER_NEVER = ("This is an AI tester's account: its words are made up by an AI for a test, and an educator's "
                   "words are a person's own, never composed, so it is never named the circle's educator. Nothing "
                   "was written.")
TESTER_NEVER = ("This is a tester's account (one in a tester role): a tester's account never decides on or gives out "
                "religious content, so it is never named the circle's educator and never assigns. Nothing was written.")
LEARNER_HELD = ("That account cannot be added while the circle is held: it opens only for the Owner's review accounts "
                "until the Owner's dated release (hold H28), and an account it does not open for could neither see "
                "the circle nor leave it. Nothing was changed.")
REVIEWER_NEVER = ("This is a reviewer's account: a reviewer reads only its own, so it is never named an educator or "
                  "added to a circle. Nothing was read or written.")
NO_CIRCLE = "You are in no circle on this platform, so there is nothing to show."
NOT_FOUND = "No circle record of that id is yours, so nothing was read or changed."
NOT_THE_EDUCATOR = ("Only the circle's educator, named by the Owner's own command, does this; this account is not the "
                    "educator. Nothing was changed.")
CAPPED_EDUCATOR = ("Capped at one educator until the first stage is reviewed (OWNER RULING 2026-11-22): an educator is "
                   "already named, so no second one is. Only a later ruling of the Owner's lifts the cap.")
CAPPED_CIRCLE = ("Capped at one circle until the first stage is reviewed (OWNER RULING 2026-11-22): the circle already "
                 "exists, so no second one is made. Only a later ruling of the Owner's lifts the cap.")
#  G49 (W1909, P6.5 clause 2) - more circles, held (H11)
CAPPED_MORE = (f"More circles are built and held (hold H11): shown for review, an educator makes at most "
               f"{MORE_CIRCLES_CAP} circles of their own, and you have made that many. Nothing was made.")
#  G49 (FU-2141) - the Owner's command ends a naming
NOT_STANDING = "No educator of that name whose naming stands is recorded, so nothing was ended."
CIRCLE_CLOSED = ("Your circle was closed because its educator's naming ended. Your own records of it are kept for you "
                 "(in your export), and what you shared with the educator is no longer shared.")
NO_SUCH_ACCOUNT = "No adult account of that name can be added to the circle; nothing was changed."
NOT_OPTED_IN = ("This learner has not opted in to keeping their religious data (W1729), so they are not added: what a "
                "person memorises and practises is kept only after their own opt-in. Nothing was changed.")
ALREADY_IN = "That account is already in the circle; nothing was changed."
NO_ARABIC = ("Write the passage id rather than the verse's words: a verse is always shown from its named source, so "
             "text typed here carries no Arabic script. Nothing was kept.")
RECORDINGS_HELD = ("Recordings cannot be shared yet: a recording of your voice kept on this platform's server is "
                   "personal data, so sharing one waits until the solicitor has read the privacy notice's section for "
                   "it and the Owner turns sharing on. Nothing was sent or kept. A recording you make with hear "
                   "yourself stays in your browser tab.")
RECORDINGS_SAID = (f"A recording you share is kept for {SHARE_DAYS} days from the day you share it, read only by you "
                   "and your circle's educator, deleted when that period ends, and yours to delete at any time. "
                   "Nothing listens to it, scores it or turns it into text.")
PUBLISHER_REFUSED = ("This is not a recording made in your browser: an MP3 or an ID3-tagged file is the publisher's "
                     "format, and a publisher's recitation is never re-hosted here. Nothing was kept.")
NOT_A_RECORDING = ("Only a recording made in your browser is taken (WebM, Ogg or MP4 audio, read from its bytes); this "
                   "is not one. Nothing was kept.")
EXPIRED = (f"This recording's sharing period ({SHARE_DAYS} days from sharing) has ended, so it is no longer read and is "
           "deleted by the platform's sweep.")
FACTS_BASIS = ("three dated facts only: assigned, opened, marked done (a day each). Never a score, a duration, a "
               "similarity or a ranking: nothing here measures a recitation")


class Refusal(Exception):
    """A rule's refusal: the route answers with its status and sentence; nothing was written."""

    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


# ── the gate ──────────────────────────────────────────────────────────────────────────────────────────────────────
def _signed_in() -> bool:
    from agentic_core.auth.core import auth_enabled
    return auth_enabled() or _preview()


def _preview() -> bool:
    """W3400 (P6.21) - the Owner's local preview looks as a made-up person (this process only): the circle's screens
    are shown as a signed-in adult sees them, in the preview's own store. Preview off: False."""
    from agentic_core import preview as _pv3400
    return _pv3400.person() is not None


def _released() -> bool:
    """The Owner's dated release of H28 to the public, in its row of the holds register (none is, in this tree)."""
    from agentic_core import holds
    try:
        return holds.released(HOLD_ID)
    except Exception:                       # noqa: BLE001 - a register not read whole releases nothing
        return False


def _review_open(user: dict) -> bool:
    from agentic_core import holds
    return holds.is_open("H28", user)


def _switch_on() -> bool:
    return os.getenv(RECORDINGS_SWITCH, "false").lower() == "true"


def _adult(user) -> Optional[str]:
    """Why this account is never in a circle, or None (a child's account; a reviewer's)."""
    from agentic_core.auth import core as _core
    if _core.is_child_account(user):
        return CHILD_NEVER
    if _core.is_reviewer(user):
        return REVIEWER_NEVER
    return None


def _a_tester(acct) -> Optional[str]:
    """Review 2 (M33): why a tester's account never names an educator's words, or None. A tester role of any value
    (as W1673's scholar decisions read it) or the synthetic mark: an AI tester's words are composed, and a tester's
    account never decides on or gives out religious content."""
    from agentic_core.auth import testers as _testers
    if not isinstance(acct, dict):
        return None
    if _testers.is_synthetic(acct):
        return AI_TESTER_NEVER
    if acct.get(_testers.TESTER_ROLE_FIELD) is not None or _testers.tester_role_of(acct):
        return TESTER_NEVER
    return None


def opens(user) -> bool:
    """Whether the circle opens for this caller: sign-in on, a signed-in adult, and the Owner's dated release of H28 or
    one of the Owner's review accounts."""
    u = user if isinstance(user, dict) else None
    return bool(_signed_in() and u and u.get("username") and u.get("user_id") and _adult(u) is None
                and (_released() or _review_open(u)))


def _recordings_held() -> str:
    """RECORDINGS_HELD, or in the Owner's local preview its own sentence (W3400: the recording stays in the tab)."""
    if _preview():
        from agentic_core import preview as _pv3400
        return _pv3400.RECORDING_STAYS
    return RECORDINGS_HELD


def recordings_open(user) -> bool:
    """Whether a recording may be shared by this caller: the circle open, and either a review account (hold H28) or
    the Owner's release with the switch on."""
    u = user if isinstance(user, dict) else None
    if not opens(u):
        return False
    if _preview():                          # W3400 - in preview a recording stays in the browser tab: never uploaded
        return False
    return _review_open(u) or (_released() and _switch_on())


def caller(user) -> dict:
    """The signed-in person once the gate has opened; a Refusal before anything is read or written otherwise."""
    u = user if isinstance(user, dict) else None
    if not _signed_in():
        raise Refusal(423, SIGNED_OUT)
    if isinstance(u, dict) and _adult(u):
        raise Refusal(403, _adult(u))
    if not opens(u):
        raise Refusal(423, HELD)
    return u


# ── the store ─────────────────────────────────────────────────────────────────────────────────────────────────────
def _today() -> str:
    """Today's day (UTC): the store keeps days only, never a time of day."""
    return time.strftime("%Y-%m-%d", time.gmtime())


def _path():
    from agentic_core.config import data_path
    return data_path(STORE)


def _recordings_dir():
    from agentic_core.config import data_path
    return data_path("qep_circle_recordings")


def _empty() -> Dict[str, Any]:
    return {k: [] for k in PARTS}


def _whole(d: Any) -> Dict[str, Any]:
    if not isinstance(d, dict) or set(d) != set(PARTS) or not all(isinstance(d[k], list) for k in PARTS) or not all(
            isinstance(x, dict) for k in PARTS for x in d[k]):
        raise Refusal(503, "the circle's store could not be read whole; nothing was read or written")
    return d


def _read() -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        d = read_json_strict(_path(), _empty, expect=dict)
    except StoreUnavailable as exc:
        raise Refusal(503, f"the circle's store could not be read whole ({exc.problem.split(':', 1)[0]}); nothing "
                           "was read or written") from None
    if isinstance(d, dict) and set(d) <= set(PARTS) and set(PARTS) - set(d) <= set(LATER_PARTS):   # M44
        d = {**d, **{k: [] for k in LATER_PARTS if k not in d}}
    return _whole(d)


def _change(fn: Callable[[Dict[str, Any]], Any]) -> Any:
    """Read the store whole under its lock, apply fn, and write it whole by replace (only if fn returns normally)."""
    from agentic_core.config import atomic_write_json, store_lock
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        began = not p.exists()
        d = _read()
        out = fn(d)
        if began:                                 # G81 (FU-2926) - a delete made before the file began took nothing in it
            d["self_deletes"].append({"file_began_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
        atomic_write_json(p, d)
    return out


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:16]}"


def _same(entry: Dict[str, Any], user: dict, name_key: str = "account", id_key: str = "account_id") -> bool:
    return (entry.get(name_key) == user.get("username") and bool(entry.get(id_key))
            and str(entry.get(id_key)) == str(user.get("user_id") or ""))


def _educator(d: Dict[str, Any], user: dict) -> Optional[Dict[str, Any]]:
    """The caller's naming as an educator, while it stands (G49, FU-2141: an ended naming is no educator's)."""
    return next((e for e in d["educators"] if _same(e, user) and not e.get("ended_on")), None)


def _open(c: Dict[str, Any]) -> bool:
    """G49 (FU-2141) - a circle not closed by the end of its educator's naming."""
    return not c.get("closed_on")


def circles_of_educator(d: Dict[str, Any], user: dict) -> List[Dict[str, Any]]:
    """G49 (W1909, P6.5 clause 2) - the educator's own open circles, in the order made (one, unless H11 opens)."""
    if not _educator(d, user):
        return []
    return [c for c in d["circles"] if _open(c) and c.get("educator") == user.get("username")
            and str(c.get("educator_id")) == str(user.get("user_id"))]


def _circle_of_educator(d: Dict[str, Any], user: dict, cid: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """The educator's own circle: the one whose id is CID, or (none named) their first. Another educator's circle and
    an id that names nothing are None alike (G49: each circle's facts are its own)."""
    mine = circles_of_educator(d, user)
    if cid is None:
        return mine[0] if mine else None
    return next((c for c in mine if c.get("id") == str(cid)), None)


def _circle_viewed(d: Dict[str, Any], user: dict, cid: Optional[str] = None, learner: Optional[str] = None,
                   assignment: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """G51 (FU-2906) - the circle an educator's extras act on: the one being viewed (CID, their own only: another's id
    and an id that names nothing are None alike); none named, the educator's own circle that holds the learner or the
    assignment named; else their first. Never a circle the educator does not lead."""
    if cid is not None:
        return _circle_of_educator(d, user, cid)
    mine = circles_of_educator(d, user)
    for c in mine:
        if learner is not None and any(x.get("account") == learner for x in c.get("learners", [])):
            return c
        if assignment is not None and any(a.get("id") == assignment and a.get("circle") == c.get("id")
                                          for a in d.get("assignments", [])):
            return c
    return mine[0] if mine else None


def _circle_of_learner(d: Dict[str, Any], user: dict) -> Optional[Dict[str, Any]]:
    return next((c for c in d["circles"] if _open(c) and any(_same(x, user) for x in c.get("learners", []))), None)


def more_circles(user) -> bool:
    """G49 - whether hold H11 opens for this educator (the Owner's review accounts only, until the first stage's
    review); a register not read whole opens nothing."""
    from agentic_core import holds
    try:
        return isinstance(user, dict) and bool(holds.is_open("H11", user))        # MORE_CIRCLES_HOLD
    except Exception:                       # noqa: BLE001 - fail closed
        return False


def _may_make(d: Dict[str, Any], user: dict) -> Optional[str]:
    """Why the educator may not make another circle now, or None (the cap of one; more circles held by H11)."""
    if more_circles(user):
        return CAPPED_MORE if len(circles_of_educator(d, user)) >= MORE_CIRCLES_CAP else None
    return CAPPED_CIRCLE if len([c for c in d["circles"] if _open(c)]) >= CIRCLE_CAP else None


def _no_arabic(text: Optional[str]) -> None:
    """Review 2 (M33): read as typed AND after NFKC folding, as the platform's other screens read a field: Arabic
    letters written as the mathematical alphabetic symbols (U+1EE00 on) fold to the Arabic letters and were kept
    (driven)."""
    if text and (_ARABIC.search(text) or _ARABIC.search(unicodedata.normalize("NFKC", text))):
        raise Refusal(422, NO_ARABIC)


def _opted_in(user: dict, what: str) -> None:
    from agentic_core.religious_domain import consent as _consent
    key = _consent.key_of(user)
    ok, why = _consent.stands(key, user) if key else (False, "you are not signed in")
    if not ok:
        raise Refusal(409, _consent.refusal(what, why))


def _until(day: str) -> str:
    return (_dt.date.fromisoformat(day) + _dt.timedelta(days=SHARE_DAYS)).isoformat()


def _expired(share: Dict[str, Any], today: Optional[str] = None) -> bool:
    until = share.get("until")
    return share.get("what") == "recording" and (not isinstance(until, str) or (today or _today()) > until)


def _recording_file(rid: str):
    if not re.fullmatch(r"s-[0-9a-f]{16}", rid or ""):
        raise Refusal(404, NOT_FOUND)
    return _recordings_dir() / f"{rid}.bin"


def _drop_bytes(share: Dict[str, Any]) -> None:
    if share.get("what") == "recording":
        try:
            _recording_file(str(share.get("id"))).unlink()
        except FileNotFoundError:
            pass


def _later_parts(what: str, d: Dict[str, Any], *args) -> Any:
    """M44 (W1828, W1829): the later parts' own rules (religious_domain/circle_extras/store.py), asked by the leave,
    the erasure, the learner's export and the learner's own delete, inside their whole read and write, so each
    reaches the notes pinned to a word, the attestations, the challenges and the judged events; and the mark of a
    portion done, which counts it into its circle's weekly tally."""
    from agentic_core.religious_domain.circle_extras import store as _later
    return getattr(_later, what)(d, *args)


# ── 1. the Owner's command: the only writer of an educator ─────────────────────────────────────────────────────────
def name_educator(account: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Name ACCOUNT the one educator, dated today. Returns (the record, None) or (None, why) with nothing written.
    Called by main() alone: no route reaches it."""
    from agentic_core.auth import core as _core
    users = _core._load_users_strict()
    acct = users.get(str(account or ""))
    if not isinstance(acct, dict) or not acct.get("user_id") or _core.access_revoked(acct):
        return None, "the users store holds no account of that name whose access stands"
    why = _adult(acct) or _a_tester(acct)
    if why:
        return None, why

    def run(d):
        #  G49 (FU-2141) - the cap counts only an educator whose naming stands
        if len([e for e in d["educators"] if not e.get("ended_on")]) >= EDUCATOR_CAP:
            raise Refusal(409, CAPPED_EDUCATOR)
        rec = {"account": acct["username"], "account_id": acct["user_id"], "named_on": _today(), "named_by": COMMAND}
        d["educators"].append(rec)
        return rec
    try:
        return _change(run), None
    except Refusal as r:
        return None, r.detail


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog=COMMAND, description="The Owner's command: name the teaching circle's educator.")
    sub = ap.add_subparsers(dest="what", required=True)
    n = sub.add_parser("name-educator", help="name ACCOUNT the one educator (capped at one)")
    n.add_argument("account")
    n.add_argument("--confirm", required=True, help="the account's name typed again")
    #  G49 (FU-2141) - the end of a naming, dated, with the educator's circles closed
    x = sub.add_parser("end-educator", help="end ACCOUNT's naming as an educator, dated today; their circles close")
    x.add_argument("account")
    x.add_argument("--confirm", required=True, help="the account's name typed again")
    sub.add_parser("show", help="who is named, and when")
    a = ap.parse_args(argv)
    if a.what == "show":
        try:
            d = _read()
        except Refusal as r:
            print(r.detail)
            return 1
        print("\n".join(f"{e['account']} named on {e['named_on']}" + (f", ended on {e['ended_on']}"
                                                                      if e.get("ended_on") else "")
                        for e in d["educators"]) or "no educator is named")
        return 0
    if a.confirm != a.account:
        print("the name typed again does not match, so nothing was written")
        return 1
    if a.what == "end-educator":
        try:
            e, closed = end_educator(a.account)
        except Refusal as r:
            print(f"not ended: {r.detail}")
            return 1
        print(f"{e['account']}'s naming as an educator ended on {e['ended_on']}; {len(closed)} circle(s) closed, their "
              f"learners told, their own records kept for them")
        return 0
    rec, why = name_educator(a.account)
    if rec is None:
        print(f"not named: {why}")
        return 1
    print(f"{rec['account']} is the circle's educator from {rec['named_on']} (capped at one educator and one circle)")
    return 0


def end_educator(account: str) -> Tuple[Dict[str, Any], List[str]]:
    """G49 (FU-2141) - the Owner's command ends ACCOUNT's standing naming, dated today: each of their open circles is
    closed (closed_on), its learners moved to former_learners and told (CIRCLE_CLOSED, on their view), their own
    records of it kept for them (assignments and lesson assignments stay in their export), and every share to it
    ended (a recording's bytes deleted with its share). The naming record is kept, with its end. Called by main() alone:
    no route reaches it. Returns (the naming, the circles closed); a Refusal when no naming of that name stands."""
    def run(d):
        e = next((e for e in d["educators"] if e.get("account") == str(account or "") and not e.get("ended_on")), None)
        if e is None:
            raise Refusal(404, NOT_STANDING)
        e["ended_on"], e["ended_by"] = _today(), COMMAND
        closed = []
        for c in d["circles"]:
            if not _open(c) or c.get("educator") != e["account"] or str(c.get("educator_id")) != str(e["account_id"]):
                continue
            c["closed_on"] = _today()
            c["former_learners"] = [{**x, "told": CIRCLE_CLOSED} for x in c.get("learners") or []]
            c["learners"] = []
            for s in [s for s in d["shares"] if s.get("circle") == c["id"]]:
                _drop_bytes(s)
            d["shares"] = [s for s in d["shares"] if s.get("circle") != c["id"]]
            _later_parts("close_circle", d, c["id"])
            closed.append(c["id"])
        return e, closed
    return _change(run)


# ── 2. the circle ─────────────────────────────────────────────────────────────────────────────────────────────────
def make_circle(user: dict) -> Dict[str, Any]:
    def run(d):
        if not _educator(d, user):
            raise Refusal(403, NOT_THE_EDUCATOR)
        why = _may_make(d, user)                    # G49 - one circle; more held (H11)
        if why:
            raise Refusal(409, why)
        c = {"id": _new_id("c"), "educator": user["username"], "educator_id": user["user_id"], "made_on": _today(),
             "learners": []}
        d["circles"].append(c)
        return c
    return _change(run)


def _the_educators_circle(user: dict, cid: Optional[str] = None) -> Dict[str, Any]:
    """Review 2 (M33): the caller's own circle as its educator, or a Refusal, read before anything about another
    account is looked at: adding asked the users store and the opt-in record of the account named first, so any
    signed-in review account learnt from 404, 409 or 403 whether an account existed and whether it had opted in to
    keeping its religious data (driven)."""
    d = _read()
    if _circle_of_educator(d, user, cid) is None:
        #  G49 - a circle named that is not the educator's own is answered as none
        raise Refusal(404 if cid is not None and _educator(d, user) else 403,
                      NOT_FOUND if cid is not None and _educator(d, user) else NOT_THE_EDUCATOR)
    return user


def _a_learner_now(user: dict, account: str) -> dict:
    """The account named, as a learner the circle may hold now: an adult's account whose access stands, not the
    educator's, one the held circle opens for (review 2: an account it does not open for was added, assigned to and
    could neither see the circle nor leave it, driven), and whose opt-in stands."""
    from agentic_core.auth import core as _core
    target = _core._load_users_strict().get(str(account or ""))
    if not isinstance(target, dict) or not target.get("user_id") or _core.access_revoked(target) or _adult(target) \
            or target.get("username") == user.get("username"):
        raise Refusal(404, NO_SUCH_ACCOUNT)
    if not opens(target):
        raise Refusal(409, LEARNER_HELD)
    _opted_in_target(target)
    return target


def add_learner(user: dict, account: str, cid: Optional[str] = None) -> Dict[str, Any]:
    _the_educators_circle(user, cid)
    target = _a_learner_now(user, account)

    def run(d):
        c = _circle_of_educator(d, user, cid)       # G49 - the circle named (H11), else the educator's first
        if c is None:
            raise Refusal(403, NOT_THE_EDUCATOR)
        if _circle_of_learner(d, target):
            raise Refusal(409, ALREADY_IN)
        x = {"account": target["username"], "account_id": target["user_id"], "added_on": _today()}
        c["learners"].append(x)
        return x
    return _change(run)


def _not_withdrawn(name: str) -> bool:
    """Review 1 (M33): whether a learner's latest opt-in entry is an opt-in (not a withdrawal), read without counting
    a hold's use. A learner who withdrew their W1729 opt-in is no longer shown to their educator with any fact, share
    or recording (driven: the educator went on reading all three after the withdrawal); a record not read whole
    shows nothing."""
    from agentic_core.religious_domain import consent as _consent
    key = _consent.key_of({"username": name})
    try:
        es = _consent.entries(key) if key else []
    except Exception:                       # noqa: BLE001 - a record not read whole shows nothing
        return False
    return bool(es) and es[-1].get("action") == "opt_in"


def _opted_in_target(target: dict) -> None:
    from agentic_core.religious_domain import consent as _consent
    key = _consent.key_of(target)
    ok, _why = _consent.stands(key, target) if key else (False, "")
    if not ok:
        raise Refusal(409, NOT_OPTED_IN)


def _remove_learner_records(d: Dict[str, Any], circle_id: str, who: Dict[str, Any]) -> int:
    """The leaver's assignments and shares in one circle taken out. W3102 (FU-2314) - WHO is the leaver as an account
    (username and user_id: the signed-in caller, or the circle's learner entry the erasure reads, see _leaver): a record
    is theirs by its learner name AND the learner_id it carries (_same), never the bare name, so an account given a name
    removed before the names' history was kept, or a name reused later, never takes the earlier person's records with
    it. A record carrying no learner_id (none is written without one) is kept: nothing is deleted on a name alone."""
    n = 0
    for part in ("assignments", "shares"):
        keep = []
        for x in d[part]:
            if x.get("circle") == circle_id and _same(x, who, "learner", "learner_id"):
                if part == "shares":
                    _drop_bytes(x)
                n += 1
            else:
                keep.append(x)
        d[part] = keep
    return n + _later_parts("remove_learner", d, circle_id, who)         # M44


def _leaver(entry: Dict[str, Any]) -> Dict[str, Any]:
    """W3102 - a circle's learner entry as the account it names (its name and its account id)."""
    return {"username": entry.get("account"), "user_id": entry.get("account_id")}


def leave(user: dict) -> Dict[str, Any]:
    def run(d):
        c = _circle_of_learner(d, user)
        if c is None:
            raise Refusal(404, NO_CIRCLE)
        c["learners"] = [x for x in c["learners"] if not _same(x, user)]
        return {"left": c["id"], "removed": _remove_learner_records(d, c["id"], user)}
    return _change(run)


# ── 3. assignments, and completion kept as facts ──────────────────────────────────────────────────────────────────
def assign(user: dict, learner: str, passage: str, instruction: Optional[str]) -> Dict[str, Any]:
    why = _a_tester(user)
    if why:
        raise Refusal(403, why)
    text = (instruction or "").strip() or None
    if text and len(text) > INSTRUCTION_CAP:
        raise Refusal(422, f"an instruction is at most {INSTRUCTION_CAP} characters")
    _no_arabic(text)
    #  review 2 (M33): a learner who withdrew their opt-in was still assigned to (200), a record of them kept after
    #  "nothing more is kept from now" and hidden from the educator's own view (driven). The learner is found in the
    #  caller's own circle first (anyone else is answered as before), then held open for and opted in now.
    d0 = _read()
    if not circles_of_educator(d0, user):
        raise Refusal(403, NOT_THE_EDUCATOR)
    if learner_circle(d0, user, learner) is None:   # G49 - in one of the educator's own circles (H11: more than one)
        raise Refusal(404, NOT_FOUND)
    target = _a_learner_now(user, learner)

    def run(d):
        c = learner_circle(d, user, learner)
        if c is None:
            raise Refusal(403 if not circles_of_educator(d, user) else 404,
                          NOT_THE_EDUCATOR if not circles_of_educator(d, user) else NOT_FOUND)
        x = next((x for x in c["learners"] if x.get("account") == learner
                  and str(x.get("account_id")) == str(target["user_id"])), None)
        if x is None:
            raise Refusal(404, NOT_FOUND)
        a = {"id": _new_id("a"), "circle": c["id"], "learner": x["account"], "learner_id": x["account_id"],
             "passage": passage, "instruction": text, "assigned_on": _today(), "opened_on": None, "done_on": None}
        d["assignments"].append(a)
        return a
    return _change(run)


def learner_circle(d: Dict[str, Any], user: dict, learner: str) -> Optional[Dict[str, Any]]:
    """G49 - the educator's own open circle that holds LEARNER (by account name), or None. FU-2908: a learner the
    educator may not reach (a child's account with no standing vetted link) is None, as not found."""
    c = next((c for c in circles_of_educator(d, user)
              if any(x.get("account") == learner for x in c.get("learners") or [])), None)
    return c if c is not None and reaches(user, learner) else None


def reaches(user: dict, learner: Any, learner_id: Any = None, users: Optional[Dict[str, Any]] = None) -> bool:
    """FU-2908 (G53's landing) - the vetting record is the gate: may this teacher reach this learner's account? An
    adult's account as before; a child's only on a standing vetted link (auth/teacher_vetting.reach_problem), read now."""
    from agentic_core.auth import teacher_vetting as _tv
    return _tv.reach_problem(user, learner, learner_id, users) is None


def reached_names(user: dict, entries: List[Dict[str, Any]]) -> set:
    """FU-2908 - the names of a circle's learners this teacher may reach now (whose opt-in stands), the accounts read
    once."""
    from agentic_core.auth import core as _core
    try:
        users = _core._load_users_strict()
    except Exception:
        users = None
    return {x["account"] for x in entries if _not_withdrawn(x["account"])
            and (users is not None and reaches(user, x["account"], x.get("account_id"), users))}


def _own_assignment(d: Dict[str, Any], user: dict, aid: str) -> Dict[str, Any]:
    c = _circle_of_learner(d, user)
    a = next((a for a in d["assignments"] if a.get("id") == str(aid)), None)
    if c is None or a is None or a.get("circle") != c["id"] or not _same(a, user, "learner", "learner_id"):
        raise Refusal(404, NOT_FOUND)
    return a


def mark(user: dict, aid: str, fact: str) -> Dict[str, Any]:
    """A learner's fact on their own assignment: opened (the first day only) or done."""
    def run(d):
        a = _own_assignment(d, user, aid)            # another's assignment is answered as none, before anything else
        _opted_in(user, "a fact about your assignment")
        if fact == "opened" and a.get("opened_on") is None:
            a["opened_on"] = _today()
        elif fact == "done" and a.get("done_on") is None:
            a["done_on"] = _today()
            _later_parts("tally_done", d, a)        # M44 (W1829), review 1: the weekly tally
        return a
    return _change(run)


def _ref(passage: str) -> Optional[str]:
    m = re.search(r"/(\d{1,3}):(\d{1,3})$", str(passage or ""))
    return f"{int(m.group(1))}:{int(m.group(2))}" if m else None


def _facts(a: Dict[str, Any]) -> Dict[str, Any]:
    return {k: a.get(k) for k in ("id", "learner", "passage", "instruction", "assigned_on", "opened_on", "done_on")}


def _for_learner(a: Dict[str, Any]) -> Dict[str, Any]:
    out = _facts(a)
    out.pop("learner")
    ref = _ref(a.get("passage"))
    if a.get("done_on") and ref:
        s, n = ref.split(":")
        out["practise_again"] = {"ref": ref, "door": f"/api/v1/qep/hifz/practice/{s}/{n}"}
    return out


# ── 4. the share record ───────────────────────────────────────────────────────────────────────────────────────────
def _share_shown(s: Dict[str, Any], to_learner: bool) -> Dict[str, Any]:
    out = {"id": s["id"], "what": s["what"], "shared_on": s["shared_on"], "until": s.get("until"),
           "until_said": (s.get("until") or "until you stop sharing") if to_learner else (s.get("until") or
                                                                                        "until the learner stops sharing")}
    if s["what"] == "facts":
        out["assignment"] = s.get("assignment")
    elif s["what"] == "note":
        out["note"] = s.get("note")
    else:
        out["recording"] = {"read": f"/api/v1/qep/circle/recordings/{s['id']}", "kind": s.get("kind"),
                            "bytes": s.get("bytes")}
    out["with" if to_learner else "from"] = s.get("with") if to_learner else s.get("learner")
    return out


def share(user: dict, what: str, assignment: Optional[str] = None, note: Optional[str] = None) -> Dict[str, Any]:
    if what not in ("facts", "note"):
        raise Refusal(422, "a share is of an assignment's facts or a note; a recording is shared by its own route")
    text = (note or "").strip() or None
    if what == "note" and (not text or len(text) > NOTE_CAP):
        raise Refusal(422, f"a note for the educator is 1 to {NOTE_CAP} characters")
    _no_arabic(text)

    def run(d):
        c = _circle_of_learner(d, user)
        if c is None:
            raise Refusal(404, NO_CIRCLE)
        if what == "facts":
            _own_assignment(d, user, str(assignment or ""))
        _opted_in(user, "what you share with your educator")
        s = {"id": _new_id("s"), "circle": c["id"], "learner": user["username"], "learner_id": user["user_id"],
             "with": c["educator"], "with_id": c["educator_id"], "what": what,
             "assignment": assignment if what == "facts" else None, "note": text if what == "note" else None,
             "shared_on": _today(), "until": None}
        d["shares"].append(s)
        return _share_shown(s, True)
    return _change(run)


def stop_sharing(user: dict, sid: str) -> Dict[str, Any]:
    """Stop sharing: the share leaves the educator's view at once, and a recording's bytes are deleted."""
    def run(d):
        s = next((s for s in d["shares"] if s.get("id") == str(sid) and _same(s, user, "learner", "learner_id")), None)
        if s is None:
            raise Refusal(404, NOT_FOUND)
        d["shares"] = [x for x in d["shares"] if x is not s]
        _drop_bytes(s)
        return {"stopped": s["id"], "what": s["what"]}
    return _change(run)


# ── 6. the shared recording ───────────────────────────────────────────────────────────────────────────────────────
#  Review 1 (M33): the publisher's format anywhere in the bytes, not only at their start. A container's first four
#  bytes alone let an MP3 through behind them (an ID3-tagged MP3 after "OggS" or the WebM magic, an MP3 track in a
#  WebM's A_MPEG/L3 or an MP4's .mp3 sample entry, or an MP4 stream whose object type is MPEG audio: driven, all were
#  kept). An ID3 tag, an MP3 encoder's tag, a Matroska MP3 codec id, an MP4 .mp3 entry or an esds naming MPEG-1/2 audio
#  anywhere is the publisher's format; and the container must name a codec a browser records with.
_PUBLISHER_MARKS = re.compile(
    rb"ID3[\x02-\x04]\x00|A_MPEG/L|LAME3\.|Xing\x00\x00\x00|Info\x00\x00\x00[\x01-\x0f]"
    rb"|esds\x00\x00\x00\x00\x03[\x80-\xff]{0,3}[\x00-\x7f]..[\x00-\x1f]\x04[\x80-\xff]{0,3}[\x00-\x7f][\x69\x6b]",
    re.DOTALL)


def _browser_codec(raw: bytes, kind: str) -> bool:
    """Whether the container names a codec a browser records with (Opus or Vorbis; AAC or Opus in MP4)."""
    if kind == "audio/ogg":
        at = 27 + (raw[26] if len(raw) > 26 else 0)
        return raw[at:at + 8] == b"OpusHead" or raw[at:at + 7] == b"\x01vorbis"
    if kind == "audio/webm":
        return b"webm" in raw[:64] and (b"A_OPUS" in raw[:8192] or b"A_VORBIS" in raw[:8192])
    return b"mp4a" in raw or b"Opus" in raw


def recording_kind(raw: bytes, content_type: str) -> str:
    """The recording's kind, read from its bytes; a Refusal for the publisher's format or anything else."""
    raw = bytes(raw)
    head = raw[:12]
    if (head[:3] == b"ID3" or (len(head) > 1 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0)
            or _PUBLISHER_MARKS.search(raw) or (head[4:8] == b"ftyp" and b".mp3" in raw)):
        raise Refusal(415, PUBLISHER_REFUSED)
    said = str(content_type or "").split(";", 1)[0].strip().lower()
    by_bytes = ("audio/webm" if head[:4] == b"\x1a\x45\xdf\xa3" else "audio/ogg" if head[:4] == b"OggS"
                else "audio/mp4" if head[4:8] == b"ftyp" else None)
    if by_bytes is None or said not in AUDIO_KINDS or said != by_bytes or not _browser_codec(raw, by_bytes):
        raise Refusal(415, NOT_A_RECORDING)
    return by_bytes


def share_recording(user: dict, raw: bytes, content_type: str) -> Dict[str, Any]:
    if not recordings_open(user):
        raise Refusal(409, _recordings_held())
    if not raw or len(raw) > RECORDING_CAP:
        raise Refusal(413, f"a recording is 1 byte to {RECORDING_CAP // (1024 * 1024)} MB; nothing was kept")
    kind = recording_kind(raw, content_type)
    folder = _recordings_dir()

    def run(d):
        c = _circle_of_learner(d, user)
        if c is None:
            raise Refusal(404, NO_CIRCLE)
        _opted_in(user, "a recording you share with your educator")
        mine = [s for s in d["shares"] if s.get("what") == "recording"       # W3102 - by the learner_id too
                and _same(s, user, "learner", "learner_id") and not _expired(s)]
        if len(mine) >= RECORDINGS_PER_LEARNER:
            raise Refusal(409, f"at most {RECORDINGS_PER_LEARNER} recordings are shared at once; stop sharing one "
                               "first. Nothing was kept.")
        day = _today()
        s = {"id": _new_id("s"), "circle": c["id"], "learner": user["username"], "learner_id": user["user_id"],
             "with": c["educator"], "with_id": c["educator_id"], "what": "recording", "assignment": None,
             "note": None, "kind": kind, "bytes": len(raw), "shared_on": day, "until": _until(day)}
        folder.mkdir(parents=True, exist_ok=True)
        f = _recording_file(s["id"])
        tmp = f.with_suffix(".part")
        tmp.write_bytes(raw)
        os.replace(tmp, f)
        d["shares"].append(s)
        return _share_shown(s, True)
    return _change(run)


def read_recording(user: dict, sid: str) -> Tuple[bytes, str]:
    """The recording's bytes, for its learner or their circle's educator only, while its period stands."""
    d = _read()
    s = next((s for s in d["shares"] if s.get("id") == str(sid) and s.get("what") == "recording"), None)
    if s is None or not (_same(s, user, "learner", "learner_id") or _same(s, user, "with", "with_id")):
        raise Refusal(404, NOT_FOUND)
    if _same(s, user, "with", "with_id") and not any(
            c.get("id") == s.get("circle") and any(x.get("account") == s.get("learner") for x in c["learners"])
            for c in d["circles"]):
        raise Refusal(404, NOT_FOUND)
    if _same(s, user, "with", "with_id") and not _not_withdrawn(str(s.get("learner"))):
        raise Refusal(404, NOT_FOUND)
    if _expired(s):
        raise Refusal(410, EXPIRED)
    f = _recording_file(s["id"])
    if not f.is_file():
        raise Refusal(404, NOT_FOUND)
    return f.read_bytes(), str(s.get("kind"))


def expire_recordings(today: Optional[str] = None) -> int:
    """THE HEARTBEAT'S SWEEP: every shared recording whose period has ended, its bytes and its share record, deleted.
    Nothing else is touched: no note, assignment, circle or entity. Returns how many were deleted."""
    if not _path().exists():
        return 0
    day = today or _today()

    def run(d):
        gone = [s for s in d["shares"] if _expired(s, day)]
        for s in gone:
            _drop_bytes(s)
        d["shares"] = [s for s in d["shares"] if s not in gone]
        _drop_unnamed(d)
        return len(gone)
    return _change(run)


def _drop_unnamed(d: Dict[str, Any]) -> None:
    """Review 2 (M33): a recording's bytes that no share names are deleted on the sweep, under the store's lock (so
    never a recording being shared). The bytes are written before the store is, so a store write that failed (a full
    disk) left a voice recording with no share, no period and no eraser to reach it, kept for ever."""
    folder = _recordings_dir()
    if not folder.is_dir():
        return
    named = {str(s.get("id")) for s in d["shares"] if s.get("what") == "recording"}
    for f in folder.iterdir():
        if f.is_file() and f.suffix in (".bin", ".part") and f.stem not in named:
            f.unlink()


# ── 5. the private pinned note ────────────────────────────────────────────────────────────────────────────────────
def pin_note(user: dict, passage: str, text: str) -> Dict[str, Any]:
    t = (text or "").strip()
    if not t or len(t) > NOTE_CAP:
        raise Refusal(422, f"a note is 1 to {NOTE_CAP} characters")
    _no_arabic(t)
    _opted_in(user, "a note pinned to a passage")

    def run(d):
        n = {"id": _new_id("n"), "learner": user["username"], "learner_id": user["user_id"], "passage": passage,
             "note": t, "pinned_on": _today()}
        d["notes"].append(n)
        return _note_shown(n)
    return _change(run)


def _note_shown(n: Dict[str, Any]) -> Dict[str, Any]:
    return {k: n.get(k) for k in ("id", "passage", "note", "pinned_on")}


def notes_of(user: dict) -> List[Dict[str, Any]]:
    return [_note_shown(n) for n in _read()["notes"] if _same(n, user, "learner", "learner_id")]


def note_of(user: dict, nid: str) -> Dict[str, Any]:
    n = next((n for n in _read()["notes"] if n.get("id") == str(nid) and _same(n, user, "learner", "learner_id")),
             None)
    if n is None:
        raise Refusal(404, NOT_FOUND)
    return _note_shown(n)


def delete_note(user: dict, nid: str, confirm=None) -> Dict[str, Any]:
    from agentic_core.api._irreversible import NOTE_WORDS, typed_back     # G58 (FU-2703)

    def run(d):
        n = next((n for n in d["notes"] if n.get("id") == str(nid) and _same(n, user, "learner", "learner_id")),
                 None)
        if n is None:
            raise Refusal(404, NOT_FOUND)
        typed_back(confirm, NOTE_WORDS, f"'{NOTE_WORDS}'")
        d["notes"] = [x for x in d["notes"] if x is not n]
        return {"deleted": n["id"]}
    return _change(run)


# ── the views ─────────────────────────────────────────────────────────────────────────────────────────────────────
def _more_said(d: Dict[str, Any], user: dict) -> Dict[str, Any]:
    """G49 (W1909, P6.5 clause 2) - the educator's own circles (ids, days made, how many learners) and whether another
    may be made: more circles are held (H11), shown for review only."""
    mine = circles_of_educator(d, user)
    return {"circles": [{"id": c["id"], "made_on": c["made_on"], "learners": len(c.get("learners") or [])}
                        for c in mine],
            "more_circles": ("shown for review: more circles are built and held (hold H11), at most "
                             f"{MORE_CIRCLES_CAP} of your own" if more_circles(user) else
                             "one circle until the first stage is reviewed; more circles are held (hold H11)")}


def view(user: dict, cid: Optional[str] = None) -> Dict[str, Any]:
    """What this account sees: an educator their own circle's learners, facts and what was shared with them (G49: the
    circle named by CID, else their first; another's id answered as none); a learner their own assignments and shares;
    anyone else nothing (a Refusal 404, as for no circle)."""
    d = _read()
    rec_said = RECORDINGS_SAID if recordings_open(user) else _recordings_held()
    if _educator(d, user):
        c = _circle_of_educator(d, user, cid)
        if c is None and cid is not None:
            raise Refusal(404, NOT_FOUND)
        if c is None:
            return {"as": "educator", "circle": None, "may_make_circle": _may_make(d, user) is None,
                    **_more_said(d, user),
                    "basis": "you are the circle's educator, named by the Owner's own command; no circle is made yet"}
        names = reached_names(user, c["learners"])          # FU-2908: the vetting record is the gate
        facts = [_facts(a) for a in d["assignments"] if a.get("circle") == c["id"] and a.get("learner") in names]
        shared = [_share_shown(s, False) for s in d["shares"] if s.get("circle") == c["id"]
                  and _same(s, user, "with", "with_id") and s.get("learner") in names and not _expired(s)]
        return {"as": "educator",
                "circle": {"id": c["id"], "made_on": c["made_on"],
                           "learners": [{"account": x["account"], "added_on": x["added_on"]} for x in c["learners"]
                                        if reaches(user, x["account"], x.get("account_id"))]},
                "facts": facts, "facts_basis": FACTS_BASIS, "shared_with_you": shared,
                "may_make_circle": _may_make(d, user) is None, **_more_said(d, user),             # G49 (H11)
                "basis": ("your own circle only: its learners, the facts of what you assigned them, and what each "
                          "chose to share with you; nothing of any other account or circle, and nothing of a learner "
                          "who withdrew their opt-in")}
    c = _circle_of_learner(d, user)
    if c is None:
        #  G49 (FU-2141) - a circle closed by the end of its educator's naming: its former learner is told, and sees
        #  their own records of it, kept for them
        gone = next((c for c in d["circles"] if not _open(c)
                     and any(_same(x, user) for x in c.get("former_learners") or [])), None)
        if gone is None:
            raise Refusal(404, NO_CIRCLE)
        return {"as": "learner", "circle": None, "closed": {"on": gone["closed_on"], "said": CIRCLE_CLOSED},
                "assignments": [_for_learner(a) for a in d["assignments"] if a.get("circle") == gone["id"]
                                and _same(a, user, "learner", "learner_id")], "facts_basis": FACTS_BASIS,
                "shares": [], "recording_said": rec_said, "recording_open": False, "basis": CIRCLE_CLOSED}
    if cid is not None:                             # G49 - a circle's id is its educator's to name (H11), never a
        raise Refusal(404, NOT_FOUND)               # learner's: answered as an id that names no circle
    mine = [_for_learner(a) for a in d["assignments"] if a.get("circle") == c["id"]
            and _same(a, user, "learner", "learner_id")]
    shares = [_share_shown(s, True) for s in d["shares"] if _same(s, user, "learner", "learner_id")]
    return {"as": "learner", "circle": {"id": c["id"], "educator": c["educator"]}, "assignments": mine,
            "facts_basis": FACTS_BASIS, "shares": shares, "recording_said": rec_said,
            "recording_open": recordings_open(user),          # G49 (FU-2140) - the page offers a take's share here
            "basis": ("your own assignments and what you chose to share with your circle's educator; your pinned notes "
                      "are yours alone and are not shown here")}


def export_of(user) -> Dict[str, Any]:
    """The learner's own circle records for their export (read whatever the gate says now: they are the learner's)."""
    if not isinstance(user, dict) or not user.get("username"):
        return {"notes": [], "assignments": [], "shares": []}
    try:
        d = _read() if _path().exists() else _empty()
    except Refusal as r:
        return {"unread": r.detail}
    return {"notes": [_note_shown(n) for n in d["notes"] if _same(n, user, "learner", "learner_id")],
            "assignments": [_for_learner(a) for a in d["assignments"] if _same(a, user, "learner", "learner_id")],
            "shares": [_share_shown(s, True) for s in d["shares"] if _same(s, user, "learner", "learner_id")],
            **_later_parts("export", d, user)}                                        # M44 (W1828, W1829)


def delete_own(user, token: str = "") -> List[str]:
    """Review 2 (M33): DELETE /learner/{uid}, the learner's own delete, took nothing from here, and said "there was no
    record for this learner to remove" while their pinned notes, shares and recordings' bytes were kept (driven), though
    their export carries them. It now takes the learner's own notes, assignments and shares (a recording's bytes
    with its share), whatever the gate says now, as export_of reads them. Their place in a circle stays until they
    leave it. Returns what was removed, said as the route says it. G81 (FU-2926): TOKEN is the delete's random word in
    the erasure journal, kept in the file (self_deletes) so a replay knows this file has already had the delete."""
    if not isinstance(user, dict) or not user.get("username") or not _path().exists():
        return []

    def run(d):
        said = []
        for part, name in (("notes", "pinned note"), ("assignments", "circle assignment"),
                           ("shares", "circle share")):
            mine = [x for x in d[part] if _same(x, user, "learner", "learner_id")]
            for x in mine:
                if part == "shares":
                    _drop_bytes(x)
            d[part] = [x for x in d[part] if not any(x is m for m in mine)]
            if mine:
                said.append(f"{name}s ({len(mine)})" + (", a recording's bytes with its share"
                                                        if part == "shares" else ""))
        if token:
            d["self_deletes"].append({"delete": token})
        return said + _later_parts("delete_own", d, user)                          # M44 (W1828, W1829)
    return _change(run)


def replay_self_delete(user: dict, at: str, token: str) -> int:
    """G81 (FU-2926) - the learner's own delete run again on a file a restore brought back. The file says itself
    whether it has had this delete (its word in self_deletes) or began after it: then nothing is touched, and what the
    learner kept since stays. Otherwise the file is as it was before the delete, so all it holds of the learner goes.
    Returns how many kinds of record were taken out. A file that cannot be read whole raises (the replay stops)."""
    if not _path().exists():
        return 0
    marks = _read()["self_deletes"]
    if any(m.get("delete") == token or str(m.get("file_began_at") or "") > at for m in marks):
        return 0
    return len(delete_own(user, token))


# ── the erasure (agentic_core/retention.py) ───────────────────────────────────────────────────────────────────────
def erase_person(name: str) -> int:
    """A person's notes, assignments, shares and recordings taken out, and the person taken out of every circle; a
    named educator's record and their circle with everything in it. Under the store's lock, from a strict read.
    Returns how many records were taken out. Never touches an entity."""
    if not _path().exists():
        return 0

    def run(d):
        n = 0
        for c in [c for c in d["circles"] if c.get("educator") == name]:
            for part in ("assignments", "shares"):
                for x in [x for x in d[part] if x.get("circle") == c["id"]]:
                    if part == "shares":
                        _drop_bytes(x)
                    n += 1
                d[part] = [x for x in d[part] if x.get("circle") != c["id"]]
            d["circles"].remove(c)
            n += 1
        before = len(d["educators"])
        d["educators"] = [e for e in d["educators"] if e.get("account") != name]
        n += before - len(d["educators"])
        for c in d["circles"]:
            if c.get("former_learners"):            # G49 (FU-2141) - a closed circle's former learners
                before_f = len(c["former_learners"])
                c["former_learners"] = [x for x in c["former_learners"] if x.get("account") != name]
                n += before_f - len(c["former_learners"])
            if any(x.get("account") == name for x in c["learners"]):
                gone = [x for x in c["learners"] if x.get("account") == name]
                c["learners"] = [x for x in c["learners"] if x.get("account") != name]
                n += 1 + sum(_remove_learner_records(d, c["id"], _leaver(x)) for x in gone)     # W3102
        for part in ("assignments", "shares"):
            for x in [x for x in d[part] if x.get("learner") == name]:
                if part == "shares":
                    _drop_bytes(x)
                n += 1
            d[part] = [x for x in d[part] if x.get("learner") != name]
        before = len(d["notes"])
        d["notes"] = [x for x in d["notes"] if x.get("learner") != name]
        return n + before - len(d["notes"]) + _later_parts("erase", d, name)        # M44
    try:
        return _change(run)
    except Refusal as r:
        from agentic_core.retention import Refused
        raise Refused(r.detail.split(";", 1)[0]) from None


if __name__ == "__main__":
    sys.exit(main())
