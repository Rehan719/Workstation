"""COMMUNITY: BOARDS, EVENTS AND ASK A SCHOLAR BY PEOPLE (merged round G51: W1914, P6.7 clause 1; W1915, P6.7 clauses
2-3; row FU-2827). Not a route module: agentic_core/api/qep_community.py asks boards.py, events.py and
scholar_questions.py, and each asks this module for the one store, the scopes and the gate's common steps.

P6.7, as written: "(1) boards scoped to a circle, an institution or a platform topic, posts and replies, peer Q&A,
reactions and in-platform sharing, every post reportable to P6.2's named moderators; (2) events, online and in person,
the organiser named, an RSVP, an in-person address shown only to those who RSVP; (3) Ask a Scholar by people (H14): a
question queue to rostered scholars, answers published under the answering scholar's name through the gate, the
surface saying no scholar is verified until one is". ACCEPT: "no model answers on a board, and the only model on the
moderation path is P6.2's flag-only assist; a question asking for a ruling is routed to Ask a Scholar; nothing is
shared outside the platform; no child account can join a board, an event or peer Q&A (P6.19 clause 4); the terms of use
and privacy notice are linked from every posting surface; nothing claims a legal duty is met."

1. THE GATE, IN THIS ORDER, before anything is read: sign-in (423 when off), a CHILD'S ACCOUNT 403 (no child joins a
   board, an event or a question: child mode's floor refuses a child's token first, and every module here refuses a
   child's account again), a reviewer's account 403, then the part's own hold, asked in the part's own file: boards
   H64, events H65 (placeholders; the landing numbers them) and Ask a Scholar H14. Each answers 423 with what opens it.
2. ONE SCOPE A BOARD. A board is named by its scope and nothing else: "circle.<circle id>" (the circle's educator and
   its learners), "institution.<institution id>" (the institution's administrator and members) or "topic.<topic>" (one
   of TOPICS, every adult the hold opens for). Every read and every write asks may_read for the caller and the board;
   a board the caller is not in is answered as for a board that does not exist (404, the same words), so nothing
   crosses circles or institutions. An event belongs to a board and inherits its scope.
3. NO MODEL HERE. Nothing in this package imports a model or the gateway; the only model on the moderation path is the
   flag-only assist (religious_domain/moderation_assist.py, held H59), which a board's post writer asks about an adult's
   post, and which only flags into a named moderator's queue. A machine never answers, decides, approves or publishes.
4. TYPED WORDS (FU-2897, the Owner's standing ruling): people may type Arabic as their own words; each text carries
   its author's role and "not verified" (TYPED) and is never presented as Qur'an text. A verse is named only by its
   passage id ("surah:ayah"), shown by the page from the verified source (/api/v1/qep/ayah). A title is listed with no
   label, so a title keeps the circle's no-Arabic rule.
5. THE TERMS OF USE AND THE PRIVACY NOTICE are linked from every posting surface (legal()); while the Owner has not
   signed them off as published, the link says so, and nothing here claims a legal duty is met.

ONE STORE: STORE under the data root, read whole (an unreadable store is refused with 503, nothing written) and written
whole by replace under its lock (config.store_lock, config.atomic_write_json; W1517). Its retention entry is
docs/RETENTION_REGISTER.json; the erasure is erase_person.HOOKS' row (erase_hook).
"""
from __future__ import annotations

import re
import time
import unicodedata
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple

STORE = "qep_community.json"
PARTS = ("posts", "reactions", "shares", "events", "rsvps", "questions", "answers")
ERASED = "an erased account"
ERASED_WORDS = "taken out: its author's account was erased"
TOPICS = {
    "recitation": "Recitation",
    "memorisation": "Memorisation",
    "learning-arabic": "Learning Arabic",
    "study-circles": "Study circles",
    "general": "General",
}
SCOPES = ("circle", "institution", "topic")
_BOARD = re.compile(r"^(circle|institution|topic)\.([A-Za-z0-9-]{1,40})$")
_PASSAGE = re.compile(r"^(\d{1,3}):(\d{1,3})$")
_CONTROL = re.compile(r"[\x00-\x09\x0b-\x1f\x7f]")
_OUTSIDE = re.compile(r"(?i)(?:[a-z][a-z0-9+.-]*://|www\.|mailto:|@[a-z0-9-]+\.[a-z])")
PASSAGES_CAP = 5
TITLE_CAP = 120

NOT_VERIFIED = "not verified: the typist's own words, never Qur'an text"
SIGNED_OUT = ("Sign-in is off, so nothing is kept here: a post, an event or a question is kept only under a signed-in "
              "person's name. Nothing was read or written.")
CHILD_NEVER = ("This is a child's account: boards, events and questions are for adults only, and a child's account "
               "never joins one. Nothing was read or written.")
REVIEWER_NEVER = ("This is a reviewer's account: a reviewer reads only its own, so it joins no board, event or "
                  "question. Nothing was read or written.")
AI_NEVER = ("This is an AI tester's account: its words are made up by an AI, and no AI writes on a board, organises an "
            "event or asks or answers a question here. Nothing was written.")
NO_BOARD = "No board of that name is yours to read, so nothing was read or written."
OUTSIDE = ("Nothing here is shared outside the platform: a link, an address on the web or an email address is not "
           "taken. Share a post with a person on the platform by their account's name. Nothing was written.")
BAD_PASSAGE = ("A verse is named by its passage id, surah:ayah (for example 2:255), and shown from its verified source; "
               "at most 5 a text. Nothing was written.")
NO_ARABIC_TITLE = ("A title is listed with no typed-by label, so it holds no Arabic script: write a verse by its passage "
                   "id. Nothing was written.")
LEGAL_UNSIGNED = ("not yet published: the Owner signs the platform's Terms of Use and Privacy Notice off as the "
                  "publisher before public release; nothing here claims a legal duty is met")


class Refusal(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


# ── the gate's common steps (each part asks its own hold in its own file) ─────────────────────────────────────────
def signed_in() -> bool:
    from agentic_core.auth.core import auth_enabled
    from agentic_core import preview as _pv3400
    return auth_enabled() or _pv3400.person() is not None


def never(user) -> Optional[str]:
    """Why this account never joins a board, an event or a question, or None: a child's, a reviewer's."""
    from agentic_core.auth import core as _core
    if _core.is_child_account(user):
        return CHILD_NEVER
    if _core.is_reviewer(user):
        return REVIEWER_NEVER
    return None


def before_hold(user) -> dict:
    """Sign-in, then a child's or a reviewer's account refused (403), before the part asks its hold."""
    u = user if isinstance(user, dict) else None
    if not signed_in():
        raise Refusal(423, SIGNED_OUT)
    if isinstance(u, dict) and never(u):
        raise Refusal(403, never(u))
    if not (isinstance(u, dict) and u.get("username") and u.get("user_id")):
        raise Refusal(423, SIGNED_OUT)
    return u


def no_ai_writer(user) -> None:
    """An AI tester's account writes nothing here (its words are an AI's)."""
    from agentic_core.auth import testers as _testers
    if isinstance(user, dict) and _testers.is_synthetic(user):
        raise Refusal(403, AI_NEVER)


def legal() -> Dict[str, Any]:
    """The terms of use and the privacy notice, linked from every posting surface, with whether they are published."""
    from agentic_core.religious_domain import consent as _consent
    try:
        ok, _why = _consent.signed_off()
    except Exception:                       # noqa: BLE001 - a record not read whole: not published, said so
        ok = False
    said = "published and signed off by the Owner as the publisher" if ok else LEGAL_UNSIGNED
    return {"terms_of_use": {"title": "Terms of use", "href": "/api/v1/qep/community/legal#terms-of-use",
                             "published": bool(ok), "said": said},
            "privacy_notice": {"title": "Privacy notice", "href": "/api/v1/qep/community/legal#privacy-notice",
                               "published": bool(ok), "said": said},
            "claims_no_legal_duty_met": True}


# ── the store ─────────────────────────────────────────────────────────────────────────────────────────────────────
def today() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime())


def _path():
    from agentic_core.config import data_path
    return data_path(STORE)


def _empty() -> Dict[str, Any]:
    return {k: [] for k in PARTS}


def read() -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        d = read_json_strict(_path(), _empty, expect=dict)
    except StoreUnavailable:
        raise Refusal(503, "the community store could not be read whole; nothing was read or written") from None
    if set(d) != set(PARTS) or not all(isinstance(d[k], list) and all(isinstance(x, dict) for x in d[k])
                                       for k in PARTS):
        raise Refusal(503, "the community store could not be read whole; nothing was read or written")
    return d


def change(fn: Callable[[Dict[str, Any]], Any]) -> Any:
    from agentic_core.config import atomic_write_json, store_lock
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        d = read()
        out = fn(d)
        atomic_write_json(p, d)
    return out


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:16]}"


def same(entry: Dict[str, Any], user: dict, name_key: str, id_key: str) -> bool:
    return (isinstance(user, dict) and entry.get(name_key) == user.get("username") and bool(entry.get(id_key))
            and str(entry.get(id_key)) == str(user.get("user_id") or ""))


# ── words ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def words(text: Any, cap: int, what: str, required: bool = True, one_line: bool = False) -> Optional[str]:
    """A person's own words: NFKC, trimmed, at most cap characters, no control characters, nothing outside."""
    t = unicodedata.normalize("NFKC", str(text or "")).replace("\r\n", "\n").strip()
    if one_line:
        t = " ".join(t.split())
    if not t:
        if required:
            raise Refusal(422, f"{what} is needed, in your own words (1 to {cap} characters). Nothing was written.")
        return None
    if len(t) > cap or _CONTROL.search(t) or (one_line and "\n" in t):
        raise Refusal(422, f"{what} is at most {cap} characters" + (" on one line" if one_line else "")
                      + ". Nothing was written.")
    if _OUTSIDE.search(t):
        raise Refusal(422, OUTSIDE)
    return t


def title(text: Any) -> str:
    from agentic_core.religious_domain import circle as _ci
    t = words(text, TITLE_CAP, "A title", one_line=True)
    if _ci._ARABIC.search(t) or _ci._ARABIC.search(unicodedata.normalize("NFKC", t)):
        raise Refusal(422, NO_ARABIC_TITLE)
    return t


def passages(refs: Any) -> List[str]:
    """Passage ids only (surah:ayah, each a verse the source numbers); a verse is shown from its verified source."""
    from agentic_core.religious_domain.api import _AYAH_COUNTS
    if refs in (None, ""):
        return []
    if not isinstance(refs, list) or len(refs) > PASSAGES_CAP:
        raise Refusal(422, BAD_PASSAGE)
    out = []
    for r in refs:
        m = _PASSAGE.match(str(r or "").strip())
        if not m:
            raise Refusal(422, BAD_PASSAGE)
        s, a = int(m.group(1)), int(m.group(2))
        if not (1 <= s <= 114 and 1 <= a <= _AYAH_COUNTS[s]):
            raise Refusal(422, BAD_PASSAGE)
        if f"{s}:{a}" not in out:
            out.append(f"{s}:{a}")
    return out


def passages_shown(refs: List[str]) -> List[Dict[str, str]]:
    return [{"passage": r, "shown_from": "/api/v1/qep/ayah/" + r.replace(":", "/"),
             "label": "shown from its verified source by its passage id"} for r in refs or []]


def typed(role: str) -> str:
    """The label every typed text carries (FU-2897): who typed it, by role only, and that it is not verified."""
    return f"typed by {role}; {NOT_VERIFIED}"


# ── scopes ────────────────────────────────────────────────────────────────────────────────────────────────────────
def scope_of(board_id: Any) -> Optional[Tuple[str, str]]:
    m = _BOARD.match(str(board_id or ""))
    if not m or (m.group(1) == "topic" and m.group(2) not in TOPICS):
        return None
    return m.group(1), m.group(2)


def _circle_role(user: dict, cid: str) -> Optional[str]:
    from agentic_core.religious_domain import circle as _ci
    try:
        d = _ci._read()
    except _ci.Refusal as r:
        raise Refusal(r.status, r.detail) from None
    c = next((c for c in d["circles"] if c.get("id") == cid), None)
    if c is None:
        return None
    if c.get("educator") == user.get("username") and str(c.get("educator_id") or "") == str(user.get("user_id")) \
            and c.get("educator_id"):
        return "the circle's teacher"
    if any(same(x, user, "account", "account_id") for x in c.get("learners", []) if isinstance(x, dict)):
        return "a learner"
    return None


def _institution_role(user: dict, iid: str) -> Optional[str]:
    from agentic_core.religious_domain import institutions as _in
    try:
        d = _in._read()
    except _in.Refusal as r:
        raise Refusal(r.status, r.detail) from None
    inst = next((i for i in d["institutions"] if i.get("id") == iid), None)
    role = _in._role_in(inst, user) if inst else None
    return {"administrator": "the institution's administrator", "member": "a member"}.get(role or "")


def role_in(user: dict, board_id: Any) -> Optional[str]:
    """The caller's role on the board, or None when the caller may not read it (a board of another circle or
    institution, a topic not on the list, any malformed name). A child's account is never in any board."""
    if never(user):
        return None
    s = scope_of(board_id)
    if s is None:
        return None
    kind, ref = s
    if kind == "topic":
        return "a member"
    if kind == "circle":
        return _circle_role(user, ref)
    return _institution_role(user, ref)


def board_of(user: dict, board_id: Any) -> Tuple[str, str]:
    """(board id, the caller's role) for a board the caller may read; any other is the same 404."""
    r = role_in(user, board_id)
    if r is None:
        raise Refusal(404, NO_BOARD)
    return str(board_id), r


def boards_for(user: dict) -> List[Dict[str, Any]]:
    """Every board the caller may read: the platform's topics, their own circle(s) and their own institution(s)."""
    from agentic_core.religious_domain import circle as _ci, institutions as _in
    out = [{"board": f"topic.{k}", "scope": "topic", "name": v} for k, v in TOPICS.items()]
    try:
        cd, idd = _ci._read(), _in._read()
    except (_ci.Refusal, _in.Refusal) as r:
        raise Refusal(r.status, r.detail) from None
    for c in cd["circles"]:
        if c.get("id") and _circle_role(user, c["id"]):
            out.append({"board": f"circle.{c['id']}", "scope": "circle", "name": "Your circle"})
    for i in idd["institutions"]:
        if i.get("id") and _in._role_in(i, user):
            out.append({"board": f"institution.{i['id']}", "scope": "institution",
                        "name": str(i.get("name") or "Your institution")})
    return out


def account(name: Any) -> Optional[dict]:
    """An adult account of that name whose access stands (never a child's, a reviewer's or a suspended one)."""
    from agentic_core.auth import core as _core
    try:
        acct = _core._load_users_strict().get(str(name or ""))
    except Exception:                       # noqa: BLE001 - a users store not read whole: no account
        raise Refusal(503, "the users store could not be read whole; nothing was written") from None
    if not isinstance(acct, dict) or not acct.get("user_id") or _core.access_revoked(acct) \
            or _core.is_suspended(acct) or never(acct):
        return None
    return acct


# ── the erasure (agentic_core/auth/erase_person.py HOOKS) ─────────────────────────────────────────────────────────
def erase_hook(name, acct) -> int:
    return erase_person(str(name or ""), (acct or {}).get("user_id") if isinstance(acct, dict) else None)


def erase_person(name: str, uid: Optional[str] = None) -> int:
    """The person's name replaced by ERASED wherever it stands and their own words taken out (posts, replies,
    questions, a scholar's answers, whose texts the scholar review blanks too); an event they organised keeps its day
    and loses its address; nothing is deleted. Returns records changed."""
    if not name or not _path().exists():
        return 0
    keys: List[str] = []
    undecided: List[str] = []

    def mine(x: Dict[str, Any], nk: str, ik: str) -> bool:
        return x.get(nk) == name and (uid is None or not x.get(ik) or str(x.get(ik)) == str(uid))

    def run(d):
        n = 0
        for p in d["posts"]:
            if mine(p, "author", "author_id"):
                p.update({"author": ERASED, "author_id": None, "title": None, "text": ERASED_WORDS, "passages": []})
                n += 1
        for part, pairs in (("reactions", (("account", "account_id"),)),
                            ("shares", (("by", "by_id"), ("to", "to_id"))),
                            ("rsvps", (("account", "account_id"),))):
            for x in d[part]:
                hit = False
                for nk, ik in pairs:
                    if mine(x, nk, ik):
                        x.update({nk: ERASED, ik: None})
                        hit = True
                n += hit
        for e in d["events"]:
            if mine(e, "organiser", "organiser_id"):
                e.update({"organiser": ERASED, "organiser_id": None, "address": None, "title": ERASED_WORDS})
                if e.get("note"):
                    e["note"] = None                        # FU-3826 - their words of the event stood
                n += 1
        for q in d["questions"]:
            if mine(q, "asker", "asker_id"):
                q.update({"asker": ERASED, "asker_id": None, "text": ERASED_WORDS, "passages": [],
                          "may_publish": False})
                n += 1
        for a in d["answers"]:
            if mine(a, "scholar_account", "scholar_account_id"):
                a.update({"scholar_account": ERASED, "scholar_account_id": None, "text": ERASED_WORDS,
                          "passages": []})
                if a.get("scholar"):
                    a["scholar"] = ERASED                   # FU-3826 - the name shown beside the answer stood
                keys.append(a["key"])
                n += 1
        return n
    n = change(run)
    if keys:
        from agentic_core.api import scholar_review as _sr
        undecided.extend(keys)
        _sr.withdraw_undecided(undecided)
        _sr.erase_texts(keys)
    return n
