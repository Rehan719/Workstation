"""BOARDS (merged round G51: W1914, P6.7 clause 1; FU-2889 and FU-2894's report control). Not a route module:
agentic_core/api/qep_community.py asks it.

P6.7 CLAUSE 1, as written: "boards scoped to a circle, an institution or a platform topic, posts and replies, peer Q&A,
reactions and in-platform sharing, every post reportable to P6.2's named moderators".

1. THE GATE (community.before_hold, then hold H64 here): sign-in, a child's account 403, a reviewer's 403, then
   holds.is_open("H64", u) or the Owner's dated release of H64; 423 HELD otherwise. Nothing is read before it.
2. ONE SCOPE A BOARD: every read and write asks community.role_in for the caller and the post's own board; a post of a
   board the caller is not in is answered as for a post that does not exist (404, the same words).
3. POSTS AND REPLIES are a person's own words, labelled with their role on the board and "not verified" (FU-2897); a
   verse only by passage id. A post is a "post" or a "question" (peer Q&A: replies answer it, and the person who asked
   marks the reply that helped them, said as a peer's answer and never a scholar's ruling).
4. A RULING IS ASKED OF A SCHOLAR: a post or reply that asks for a ruling (RULING's words) is not posted; the answer
   names Ask a Scholar's route, where a rostered scholar answers under their own name. No model answers on a board.
   G70 (FU-2933's read side): besides the fixed list, the phrases a rostered scholar approved at the versioned key
   RULING_LIST_KEY (the review gate's record, its body one phrase a line, its text's hash bound to the decision) are
   read by _ruling. Until such a list is approved, or while it cannot be read, the fixed list alone applies; an
   approved list only adds phrases and never takes one of the fixed list away.
5. REACTIONS are one of REACTIONS, one of each kind a person per post, given or taken back.
6. SHARING IS IN-PLATFORM ONLY: a post is shared with a person on the platform by their account's name, and only with
   someone who may read its board (anyone else is answered as for no such person); no link, web address or email is
   taken anywhere (community.words).
7. EVERY POST CAN BE REPORTED: KIND is registered in moderation.KINDS (takedown true, the post's author its subject),
   and the report goes to G48's named moderators through POST /api/v1/qep/moderation/reports. The reader asks
   moderation.is_taken_down for every post shown: a post taken down is shown as taken down, its words held back, and
   kept. After an adult's post or reply is written its words are given to the flag-only assist (moderation_assist,
   held H59), which only flags it into a named moderator's queue; a child never posts, and nothing here hides, removes
   or decides.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from agentic_core.religious_domain import community as _c
from agentic_core.religious_domain.community import Refusal

HOLD_ID = "H64"
KIND = "board_post"
POST_KINDS = ("post", "question")
REACTIONS = ("thanks", "agree", "helpful")
TEXT_CAP = 2000
LIST_CAP = 100
RULING = re.compile(r"(?i)\b(?:fatwa|fatwas|fatawa|fatwā|ruling|rulings|halal|haram|halāl|harām|permissible|"
                    r"impermissible|makruh|makrooh|wajib|is it (?:allowed|permitted|forbidden|a sin|sinful))\b")
#  G70 (FU-2933's read side): the scholar-approved list of ruling phrases, at its versioned key in the review gate
RULING_LIST_VERSION = 1
RULING_LIST_KEY = f"board-ruling-phrases:v{RULING_LIST_VERSION}"
RULING_PHRASES_MOST = 500
HELD = ("Held: boards (posts, replies, peer questions, reactions and sharing on the platform) are built and held from "
        "the public until the Owner's dated release, with the moderators of hold H58 on the roster and the privacy "
        "notice saying what a post keeps. They are open only to the Owner's review accounts (hold H64), and this "
        "account is not one of them. Nothing was read or written.")
NOT_FOUND = "No post of that id is on a board you are in, so nothing was read or changed."
ASK_A_SCHOLAR = ("This asks for a ruling, and a ruling is asked of a scholar, not of a board: ask it at Ask a Scholar "
                 "(POST /api/v1/qep/community/scholar/questions), where a rostered scholar answers under their own "
                 "name. Nothing was posted.")
TAKEN_DOWN = "taken down by a named moderator; kept, and its words are not shown"
NO_REACTION = "A reaction is one of: " + ", ".join(REACTIONS) + ". Nothing was changed."
NOT_THE_ASKER = "Only the person who asked a question marks the reply that helped them. Nothing was changed."
NOT_A_REPLY = "No reply of that id answers this question. Nothing was changed."
NO_SUCH_PERSON = ("No person of that name may read this post's board, so it was not shared: a post is shared only with "
                  "someone on the platform in the same circle, institution or topic. Nothing was written.")
HELPFUL_SAID = "marked helpful by the person who asked: a peer's answer, not a scholar's ruling"
SCOPE = ("a board of one circle, one institution or one platform topic; posts are people's own words, labelled and not "
         "verified; every post can be reported to a named moderator; no model answers here; nothing is shared outside "
         "the platform")


# ── 1. the gate (hold H64) ────────────────────────────────────────────────────────────────────────────────────────
def _released() -> bool:
    from agentic_core import holds
    try:
        return holds.released(HOLD_ID)
    except Exception:                       # noqa: BLE001 - a register not read whole releases nothing
        return False


def caller(user) -> dict:
    from agentic_core import holds
    u = _c.before_hold(user)
    if not (_released() or holds.is_open("H64", u)):
        raise Refusal(423, HELD)
    return u


# ── the moderation hook ───────────────────────────────────────────────────────────────────────────────────────────
def author_of(ref: Any) -> Optional[str]:
    """The moderation case's subject: the post's author by name (moderation.KINDS[KIND]['subject'])."""
    try:
        d = _c.read()
    except Refusal:
        return None
    p = next((p for p in d["posts"] if p.get("id") == str(ref)), None)
    return p.get("author") if p and p.get("author") != _c.ERASED else None


def _down(pid: str) -> bool:
    from agentic_core.religious_domain import moderation as _mo
    return _mo.is_taken_down(KIND, pid)


def approved_phrases() -> List[str]:
    """The phrases a rostered scholar approved at RULING_LIST_KEY, or [] (the fixed list alone applies). Read through
    the review gate's published_body, so a list whose text changed after its approval is not read."""
    try:
        from agentic_core.api import scholar_review as _sr
        rec = _sr._load(_sr._review_path()).get(RULING_LIST_KEY)
        if not isinstance(rec, dict) or not isinstance(rec.get("body"), str):
            return []
        body, state, _why = _sr.published_body(RULING_LIST_KEY, rec["body"])
    except Exception:                       # noqa: BLE001 - a gate not read whole adds nothing; the fixed list stands
        return []
    if state != _sr.APPROVED or not isinstance(body, str):
        return []
    out = [ln.strip().lower() for ln in body.splitlines() if 2 <= len(ln.strip()) <= 80]
    return out[:RULING_PHRASES_MOST]


def _ruling(*texts: Optional[str]) -> None:
    if any(t and RULING.search(t) for t in texts):
        raise Refusal(409, ASK_A_SCHOLAR)
    phrases = approved_phrases() if any(texts) else []
    for t in texts:
        low = (t or "").lower()
        if low and any(re.search(r"(?<!\w)" + re.escape(ph) + r"(?!\w)", low) for ph in phrases):
            raise Refusal(409, ASK_A_SCHOLAR)


def _shown(p: Dict[str, Any], d: Dict[str, Any], user: dict) -> Dict[str, Any]:
    down = _down(p["id"])
    uid = str(user.get("user_id"))
    rs = [r for r in d["reactions"] if r.get("post") == p["id"]]
    out = {"id": p["id"], "board": p["board"], "kind": p.get("kind"), "parent": p.get("parent"),
           "title": None if down else p.get("title"), "text": TAKEN_DOWN if down else p.get("text"),
           "passages": [] if down else _c.passages_shown(p.get("passages") or []),
           "author": p.get("author"), "author_role": p.get("author_role"),
           "yours": _c.same(p, user, "author", "author_id"),
           "label": _c.typed(p.get("author_role") or "a person"), "on": p.get("on"), "taken_down": down,
           "reactions": {k: sum(1 for r in rs if r.get("reaction") == k) for k in REACTIONS},
           "mine": sorted({r["reaction"] for r in rs if str(r.get("account_id")) == uid}),
           "report": {"kind": KIND, "ref": p["id"], "to": "/api/v1/qep/moderation/reports"},
           "helpful": p.get("helpful"), "helpful_said": HELPFUL_SAID if p.get("helpful") else None}
    return out


def _find(d: Dict[str, Any], user: dict, pid: Any) -> Dict[str, Any]:
    p = next((p for p in d["posts"] if p.get("id") == str(pid)), None)
    if p is None or _c.role_in(user, p.get("board")) is None:
        raise Refusal(404, NOT_FOUND)
    return p


# ── reading ───────────────────────────────────────────────────────────────────────────────────────────────────────
def listing(user: dict) -> Dict[str, Any]:
    return {"boards": _c.boards_for(user), "legal": _c.legal(), "reactions": list(REACTIONS),
            "post_kinds": list(POST_KINDS), "basis": SCOPE}


def posts(user: dict, board_id: str) -> Dict[str, Any]:
    board, role = _c.board_of(user, board_id)
    d = _c.read()
    tops = [p for p in d["posts"] if p.get("board") == board and not p.get("parent")]
    tops = sorted(tops, key=lambda p: (str(p.get("on")), p["id"]), reverse=True)[:LIST_CAP]
    out = []
    for p in tops:
        replies = [_shown(r, d, user) for r in d["posts"] if r.get("parent") == p["id"]]
        out.append({**_shown(p, d, user), "replies": replies})
    return {"board": board, "you": role, "posts": out, "legal": _c.legal(), "basis": SCOPE}


# ── writing ───────────────────────────────────────────────────────────────────────────────────────────────────────
def post(user: dict, board_id: str, kind: str, title: Any, text: Any, refs: Any) -> Dict[str, Any]:
    _c.no_ai_writer(user)
    board, role = _c.board_of(user, board_id)
    if kind not in POST_KINDS:
        raise Refusal(422, "A post is one of: " + ", ".join(POST_KINDS) + ". Nothing was posted.")
    t = _c.title(title)
    w = _c.words(text, TEXT_CAP, "A post")
    ps = _c.passages(refs)
    _ruling(t, w)
    rec = {"id": _c.new_id("bp"), "board": board, "parent": None, "kind": kind, "title": t, "text": w,
           "passages": ps, "author": user["username"], "author_id": str(user["user_id"]), "author_role": role,
           "on": _c.today(), "helpful": None}
    _c.change(lambda d: d["posts"].append(rec))
    return rec


def reply(user: dict, post_id: str, text: Any, refs: Any) -> Dict[str, Any]:
    _c.no_ai_writer(user)
    w = _c.words(text, TEXT_CAP, "A reply")
    ps = _c.passages(refs)
    _ruling(w)

    def run(d):
        p = _find(d, user, post_id)
        if p.get("parent"):
            raise Refusal(422, "A reply answers a post, not another reply. Nothing was posted.")
        if _down(p["id"]):
            raise Refusal(409, "This post was taken down by a named moderator, so it takes no reply. Nothing was "
                               "posted.")
        role = _c.role_in(user, p["board"])
        rec = {"id": _c.new_id("bp"), "board": p["board"], "parent": p["id"], "kind": "reply", "title": None,
               "text": w, "passages": ps, "author": user["username"], "author_id": str(user["user_id"]),
               "author_role": role, "on": _c.today(), "helpful": None}
        d["posts"].append(rec)
        return rec
    return _c.change(run)


def shown(user: dict, rec: Dict[str, Any]) -> Dict[str, Any]:
    return _shown(rec, _c.read(), user)


async def to_the_assist(rec: Dict[str, Any], user: dict) -> Dict[str, Any]:
    """FU-2889: an adult's post or reply, once written, is given to the flag-only assist (local model only, held H59),
    which only flags it into a named moderator's queue. A child never posts here; the assist refuses one anyway."""
    from agentic_core.religious_domain import moderation_assist as _ma
    text = " ".join(x for x in (rec.get("title"), rec.get("text")) if x)
    try:
        out = await _ma.consider(KIND, rec["id"], text, user)
    except Exception:                       # noqa: BLE001 - the post stands; the assist only ever flags
        return {"flagged": False, "said": "the flag-only assist did not run; a person may still report this post"}
    return {"flagged": bool(out.get("flagged")), "said": out.get("said")}


def react(user: dict, post_id: str, reaction: str) -> Dict[str, Any]:
    _c.no_ai_writer(user)                   # G51 review 2: an AI tester's account writes nothing here, a reaction too
    if reaction not in REACTIONS:
        raise Refusal(422, NO_REACTION)

    def run(d):
        p = _find(d, user, post_id)
        mine = next((r for r in d["reactions"] if r.get("post") == p["id"] and r.get("reaction") == reaction
                     and _c.same(r, user, "account", "account_id")), None)
        if mine is None:
            d["reactions"].append({"post": p["id"], "reaction": reaction, "account": user["username"],
                                   "account_id": str(user["user_id"]), "on": _c.today()})
            return True
        d["reactions"].remove(mine)
        return False
    given = _c.change(run)
    return {"post": str(post_id), "reaction": reaction, "given": given}


def helpful(user: dict, post_id: str, reply_id: str) -> Dict[str, Any]:
    _c.no_ai_writer(user)                   # G51 review 2: nor marks a reply helpful

    def run(d):
        p = _find(d, user, post_id)
        if p.get("kind") != "question" or not _c.same(p, user, "author", "author_id"):
            raise Refusal(403, NOT_THE_ASKER)
        r = next((r for r in d["posts"] if r.get("id") == str(reply_id) and r.get("parent") == p["id"]), None)
        if r is None:
            raise Refusal(404, NOT_A_REPLY)
        p["helpful"] = r["id"]
        return p
    p = _c.change(run)
    return {"post": p["id"], "helpful": p["helpful"], "said": HELPFUL_SAID}


def share(user: dict, post_id: str, to: Any) -> Dict[str, Any]:
    _c.no_ai_writer(user)                   # G51 review 2: nor shares a post
    name = str(to or "").strip()
    if not name or _c._OUTSIDE.search(name) or len(name) > 120:
        raise Refusal(422, _c.OUTSIDE)
    acct = _c.account(name)

    def run(d):
        p = _find(d, user, post_id)
        if acct is None or _c.role_in(acct, p["board"]) is None or acct.get("username") == user.get("username"):
            raise Refusal(404, NO_SUCH_PERSON)
        rec = {"id": _c.new_id("bs"), "post": p["id"], "board": p["board"], "by": user["username"],
               "by_id": str(user["user_id"]), "to": acct["username"], "to_id": str(acct["user_id"]),
               "on": _c.today()}
        d["shares"].append(rec)
        return rec
    rec = _c.change(run)
    return {"shared": {k: rec[k] for k in ("id", "post", "to", "on")},
            "said": "shared with a person on the platform who may read this board; nothing left the platform"}


def shares_mine(user: dict) -> Dict[str, Any]:
    """Posts shared with the caller, each only while the caller may still read its board."""
    d = _c.read()
    out = []
    for s in d["shares"]:
        if not _c.same(s, user, "to", "to_id"):
            continue
        p = next((p for p in d["posts"] if p.get("id") == s.get("post")), None)
        if p is None or _c.role_in(user, p.get("board")) is None:
            continue
        out.append({"id": s["id"], "by": s.get("by"), "on": s.get("on"), "post": _shown(p, d, user)})
    return {"shares": out, "basis": SCOPE}
