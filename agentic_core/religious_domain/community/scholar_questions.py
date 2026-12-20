"""ASK A SCHOLAR BY PEOPLE (merged round G51: W1915, P6.7 clause 3; hold H14). Not a route module:
agentic_core/api/qep_community.py asks it, and agentic_core/api/scholar_review.py asks decision_problem for its one
queue kind (ASK_PREFIX).

P6.7 CLAUSE 3, as written: "Ask a Scholar by people (H14): a question queue to rostered scholars, answers published
under the answering scholar's name through the gate, the surface saying no scholar is verified until one is".

1. THE GATE (community.before_hold, then hold H14 here): sign-in, a child's account 403 (no child asks or reads here),
   a reviewer's 403, then holds.is_open("H14", u) or the Owner's dated release of H14; 423 HELD otherwise.
2. A QUESTION is a signed-in adult's own words (an AI tester's account asks nothing), a verse only by passage id, kept
   with whether its asker lets it be shown beside its answer (may_publish; never their name).
3. THE QUEUE is read only by a scholar on the roster (scholar_review.on_roster: the roster entry's account, by name
   and id) from their own plain account: never the administrator's, a child's, a tester's or one of the Owner's
   review accounts (screening.never_decides). A scholar sees each question's words and passages, never who asked.
4. AN ANSWER IS WRITTEN BY THE SCHOLAR, never by a model: nothing in this package imports one, an AI tester's account is
   refused, and the text is the scholar's as typed (labelled "typed by the scholar; not verified", FU-2897: Arabic
   they type is their own words and never Qur'an text; a verse only by passage id). Each answer is a VERSION, put to
   the scholar review's versioned gate under scholar-answer:<question id>:v<n> (surface SURFACE, served_by "person").
5. PUBLISHED UNDER THE SCHOLAR'S NAME THROUGH THE GATE: an answer is shown only once its own scholar has released that
   exact version at POST /api/v1/scholar-review/decide from their own account with the fingerprint of the text
   (scholar_review.stands_on_seen_text, the decision's scholar the answer's scholar: decision_problem refuses any
   other); an edit is a new version, withheld until it is released. Before that, one of the Owner's review accounts
   sees it marked REVIEW_DRAFT; everyone else that it awaits the scholar's release.
6. NO SCHOLAR IS VERIFIED until one is: every answer of this surface says so (NO_SCHOLAR_VERIFIED); a scholar's
   credential is recorded as stated.
HELD (hold H14) until the Owner's dated release: H14's row in docs/HOLDS_REGISTER.json.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from agentic_core.religious_domain import community as _c
from agentic_core.religious_domain.community import Refusal

HOLD_ID = "H14"
ASK_PREFIX = "scholar-answer:"
SURFACE = "ask-a-scholar"
QUESTION_CAP = 1000
ANSWER_CAP = 4000
REVIEW_DRAFT = "draft, not approved by a scholar"
#  G51 review 1 (FU-2897): a draft's text is typed by the scholar too, so it carries the typed-by label with the draft's
DRAFT_SAID = f"{REVIEW_DRAFT}; typed by the scholar; not verified: the typist's own words, never Qur'an text"
AWAITING = "awaiting the scholar's release through the gate; not shown until then"
NO_SCHOLAR_VERIFIED = ("No scholar on this platform is verified yet: a scholar's name and credential are recorded as "
                       "they state them, and the platform has not verified them.")
ROSTER_EMPTY = "No scholar is on the roster yet, so a question waits until the Owner rosters one."
HELD = ("Held: Ask a Scholar (a question queue to rostered scholars, answers published under the scholar's name through "
        "the gate) is built and held from the public until a scholar is on the roster and the Owner's dated release "
        "(hold H14). Nothing was read or written.")
NOT_A_SCHOLAR = ("Only a scholar on the roster, from their own account, reads the queue and answers: never the "
                 "administrator's account, a child's, a tester's, an AI's or one of the Owner's review accounts. "
                 "Nothing was read or written.")
NOT_FOUND = "No question of that id is yours to read or answer, so nothing was read or changed."
NOT_QUEUED = ("The scholar review's queue for Ask a Scholar is full, so this answer was not put to the gate and was not "
              "kept; nothing was dropped to make room. Try again once the queue has room.")
NOT_THIS_SCHOLAR = ("An answer is released only by the scholar who wrote it, under their own name, on the version they "
                    "were shown. Nothing was recorded.")
NO_SUCH_ANSWER = "No answer of Ask a Scholar is kept under that key. Nothing was recorded."
SCOPE = ("questions answered by people: a rostered scholar writes each answer, and it is shown under their name only "
         "once they release that exact version through the scholar review's gate; no model asks, answers or rewrites")


# ── 1. the gate (hold H14) ────────────────────────────────────────────────────────────────────────────────────────
def _released() -> bool:
    from agentic_core import holds
    try:
        return holds.released(HOLD_ID)
    except Exception:                       # noqa: BLE001 - a register not read whole releases nothing
        return False


def caller(user) -> dict:
    from agentic_core import holds
    u = _c.before_hold(user)
    if not (_released() or holds.is_open("H14", u)):
        raise Refusal(423, HELD)
    return u


def _sr():
    from agentic_core.api import scholar_review
    return scholar_review


def scholar_of(user: dict) -> Optional[str]:
    """The caller's roster id when they are a scholar on the roster answering from their own plain account; else None."""
    from agentic_core.auth import core as _core
    from agentic_core.religious_domain import circle as _ci, screening as _sc
    if not isinstance(user, dict) or user.get("role") == "admin" or _core.is_child_account(user) \
            or _ci._a_tester(user) or _sc.never_decides(user):
        return None
    return str(user["username"]) if _sr().on_roster(user) else None


def _a_scholar(user: dict) -> str:
    sid = scholar_of(user)
    if sid is None:
        raise Refusal(403, NOT_A_SCHOLAR)
    return sid


def _review_account(user: dict) -> bool:
    from agentic_core.auth import core as _core
    try:
        return _core.review_account_kind(user) == "owner-review"
    except Exception:                       # noqa: BLE001 - a kind not read is no review account
        return False


def _published(a: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The decision that releases this answer's exact text, when its own scholar released it; else None."""
    sr = _sr()
    if not a.get("text") or a.get("text") == _c.ERASED_WORDS or not sr.stands_on_seen_text(a["key"], a["text"]):
        return None
    dec = sr.decision_of(a["key"])
    if not dec or str(dec.get("reviewer_id")) != str(a.get("scholar")):
        return None
    return dec


def _answer_shown(a: Dict[str, Any], dec: Optional[Dict[str, Any]], draft: bool) -> Dict[str, Any]:
    sr = _sr()
    entry = sr.roster().get(str(a.get("scholar"))) or {}
    base = {"id": a["id"], "version": a.get("v"), "scholar": a.get("scholar"),
            "scholar_name": entry.get("name") or a.get("scholar"), "verified": False,
            "verified_said": NO_SCHOLAR_VERIFIED, "on": a.get("on")}
    if dec:
        return {**base, "state": "published", "text": a["text"], "label": _c.typed("the scholar"),
                "passages": _c.passages_shown(a.get("passages") or []),
                "said": f"Answered by {base['scholar_name']} and released by them through the gate on "
                        f"{str(dec.get('reviewed_at') or '')[:10]}."}
    if draft:
        return {**base, "state": "draft", "text": a.get("text"), "label": DRAFT_SAID,
                "passages": _c.passages_shown(a.get("passages") or []), "said": DRAFT_SAID}
    return {**base, "state": "awaiting", "text": None, "label": None, "passages": [], "said": AWAITING}


def _answers_of(d: Dict[str, Any], qid: str) -> List[Dict[str, Any]]:
    return sorted((a for a in d["answers"] if a.get("question") == qid), key=lambda a: int(a.get("v") or 0))


def _question_answer(d: Dict[str, Any], q: Dict[str, Any], draft: bool) -> Optional[Dict[str, Any]]:
    """The latest released version, or (for a review account) the latest draft, or that one awaits release."""
    ans = _answers_of(d, q["id"])
    for a in reversed(ans):
        dec = _published(a)
        if dec:
            return _answer_shown(a, dec, False)
    return _answer_shown(ans[-1], None, draft) if ans else None


def _surface() -> Dict[str, Any]:
    sr = _sr()
    return {"verified_said": NO_SCHOLAR_VERIFIED, "roster_said": ROSTER_EMPTY if sr.roster_is_empty() else None,
            "legal": _c.legal(), "basis": SCOPE}


# ── 2. asking ─────────────────────────────────────────────────────────────────────────────────────────────────────
def ask(user: dict, text: Any, refs: Any, may_publish: bool) -> Dict[str, Any]:
    _c.no_ai_writer(user)
    w = _c.words(text, QUESTION_CAP, "A question")
    ps = _c.passages(refs)
    rec = {"id": _c.new_id("sq"), "text": w, "passages": ps, "asker": user["username"],
           "asker_id": str(user["user_id"]), "may_publish": bool(may_publish), "on": _c.today()}
    _c.change(lambda d: d["questions"].append(rec))
    return {"question": {k: rec[k] for k in ("id", "text", "may_publish", "on")}, **_surface()}


def mine(user: dict) -> Dict[str, Any]:
    d = _c.read()
    draft = _review_account(user)
    out = [{"id": q["id"], "text": q.get("text"), "label": _c.typed("you"),
            "passages": _c.passages_shown(q.get("passages") or []), "may_publish": q.get("may_publish"),
            "on": q.get("on"), "answer": _question_answer(d, q, draft)}
           for q in d["questions"] if _c.same(q, user, "asker", "asker_id")]
    return {"questions": out, **_surface()}


def published(user: dict) -> Dict[str, Any]:
    """Answers released through the gate whose asker let the question be shown; the asker is never named."""
    d = _c.read()
    out = []
    for q in d["questions"]:
        if not q.get("may_publish"):
            continue
        a = _question_answer(d, q, False)
        if a and a["state"] == "published":
            out.append({"question": q["id"], "text": q.get("text"), "label": _c.typed("a learner"),
                        "passages": _c.passages_shown(q.get("passages") or []), "answer": a})
    return {"answers": out, **_surface()}


# ── 3. the queue and 4. answering (a rostered scholar only) ───────────────────────────────────────────────────────
def queue(user: dict) -> Dict[str, Any]:
    sid = _a_scholar(user)
    d = _c.read()
    out = []
    for q in d["questions"]:
        if q.get("text") == _c.ERASED_WORDS:
            continue
        ans = _answers_of(d, q["id"])
        out.append({"id": q["id"], "text": q.get("text"), "label": _c.typed("a learner"),
                    "passages": _c.passages_shown(q.get("passages") or []), "on": q.get("on"),
                    "versions": [{"version": a.get("v"), "scholar": a.get("scholar"), "key": a["key"],
                                  "released": bool(_published(a)),
                                  "body_hash": _sr().body_hash(a.get("text") or "")} for a in ans]})
    return {"scholar": sid, "questions": out, **_surface()}


def answer(user: dict, qid: str, text: Any, refs: Any) -> Dict[str, Any]:
    _c.no_ai_writer(user)
    sid = _a_scholar(user)
    w = _c.words(text, ANSWER_CAP, "An answer")
    ps = _c.passages(refs)
    sr = _sr()

    def run(d):
        q = next((q for q in d["questions"] if q.get("id") == str(qid) and q.get("text") != _c.ERASED_WORDS), None)
        if q is None:
            raise Refusal(404, NOT_FOUND)
        v = len(_answers_of(d, q["id"])) + 1
        key = f"{ASK_PREFIX}{q['id']}:v{v}"
        got = sr.submit(key, SURFACE, w, reference=q["id"], served_by="person")
        if got.get("state") == sr.NOT_QUEUED:
            raise Refusal(409, NOT_QUEUED)
        rec = {"id": _c.new_id("sa"), "question": q["id"], "v": v, "key": key, "text": w, "passages": ps,
               "scholar": sid, "scholar_account": user["username"], "scholar_account_id": str(user["user_id"]),
               "on": _c.today()}
        d["answers"].append(rec)
        return rec
    rec = _c.change(run)
    return {"answer": {"id": rec["id"], "question": rec["question"], "version": rec["v"], "key": rec["key"],
                       "body_hash": sr.body_hash(rec["text"]), "state": "awaiting your release"},
            "release": ("Release this exact version under your name at POST /api/v1/scholar-review/decide with "
                        "content_key, your scholar id, approve true and seen_hash (the body_hash above)."),
            **_surface()}


# ── the scholar review's one queue kind (agentic_core/api/scholar_review.py _decide_any) ──────────────────────────
def decision_problem(content_key: str, scholar_id: str) -> Tuple[Optional[str], Dict[str, Any]]:
    """Why a decision on this Ask a Scholar key is refused, or None: the key must name a kept answer, and the deciding
    scholar must be the one who wrote it (an answer is released only by its own scholar, under their name)."""
    try:
        d = _c.read()
    except Refusal:
        return NO_SUCH_ANSWER, {}
    a = next((a for a in d["answers"] if a.get("key") == str(content_key)), None)
    if a is None or a.get("text") == _c.ERASED_WORDS:
        return NO_SUCH_ANSWER, {}
    if str(a.get("scholar")) != str(scholar_id):
        return NOT_THIS_SCHOLAR, {}
    return None, {}
