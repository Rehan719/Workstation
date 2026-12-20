"""TEACHING BEYOND THE FIRST SLICE (G49: W1909, P6.5 clause 1; FU-2825): a teacher assigns lessons and quizzes beside
portions, posts announcements to a circle, and writes feedback on work a learner shared. Not a route module: the routes
are in circle_extras/__init__.py, inside the teaching circle's hold (H28, circle.caller): held from the public, ON for
the Owner's review accounts, never for a child's account.

WHAT IS KEPT (in the circle's one store, read and written whole under its lock by circle._change):
- lesson_assignments: a lesson (by its id) or that lesson's quiz, assigned by the educator to a learner of one of
  their own circles, with an optional instruction in the educator's own words; kept as dated facts only (assigned,
  marked done), never a score: the store has no field for one. A lesson is assigned only while a learner is shown it
  (a version a scholar on the roster approved: authored_lessons.store.learner_view), and its quiz only while its quiz is
  shown (quiz.learner_view); the learner opens it on the lessons' own pages, where the lessons' hold decides again.
- announcements: the educator's own words to one of their own circles, read by that circle's learners only.
- feedback: written feedback by the educator on one share a learner made with them (a note, an assignment's facts or a
  recording), read by that learner and that educator only. Written words only, never a grade: the body takes the text
  alone (a grade or score field is refused, unnamed, as every unknown field), no page offers a mark, and nothing here
  listens to, scores or transcribes a recording. No model writes, grades or decides anything here.
Every text is the educator's own words, never composed, and carries no Arabic script (circle._no_arabic: a verse is
named by its number and shown from its named source). A second circle's learners and facts are never shown in another
circle's view, and another educator's circle is answered as none.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from agentic_core.religious_domain import circle as _ci

TEXT_CAP = 2000
MOST_ANNOUNCEMENTS = 200
NOT_SHOWN = ("That lesson (or its quiz) is not shown to learners: only a version a scholar on the roster approved is "
             "assigned. Nothing was kept.")
NO_SUCH_SHARE = "No share of that id was made with you, so no feedback was kept."
FEEDBACK_BASIS = ("written feedback in your educator's own words on what you chose to share: never a grade, a score or "
                  "a mark of your recitation, and never written or decided by a computer")
COURSEWORK_BASIS = ("your own circle's lessons and quizzes assigned (dated facts only), its announcements and the written "
                    "feedback on what was shared; nothing of any other circle")


def _text(t: Any, what: str) -> str:
    s = (t if isinstance(t, str) else "").strip()
    if not s or len(s) > TEXT_CAP:
        raise _ci.Refusal(422, f"{what} is 1 to {TEXT_CAP} characters of your own words. Nothing was kept.")
    _ci._no_arabic(s)
    return s


def _tester(user: dict) -> None:
    why = _ci._a_tester(user)
    if why:
        raise _ci.Refusal(403, why)


def _lesson_shown(lid: Any, quiz: bool) -> str:
    from agentic_core.religious_domain.authored_lessons import quiz as _qz
    from agentic_core.religious_domain.authored_lessons import store as _st
    if not isinstance(lid, str) or not _st.ID_RE.fullmatch(lid):
        raise _ci.Refusal(422, "the lesson is named by its id (L- and twelve characters). Nothing was kept.")
    try:
        rec = _st.load(lid)
    except Exception:                       # noqa: BLE001 - a lesson not read whole is assigned to no one
        raise _ci.Refusal(503, "the lesson could not be read whole; nothing was kept") from None
    if rec is None or _st.learner_view(rec) is None or (quiz and _qz.learner_view(rec) is None):
        raise _ci.Refusal(409, NOT_SHOWN)
    return lid


def assign_lesson(user: dict, learner: Any, lesson: Any, quiz: Any, instruction: Any) -> Dict[str, Any]:
    """The educator assigns a shown lesson (or its shown quiz) to a learner of one of their own circles."""
    _tester(user)
    if not isinstance(quiz, bool):
        raise _ci.Refusal(422, "quiz is true (the lesson's quiz) or false (the lesson). Nothing was kept.")
    text = None if instruction in (None, "") else _text(instruction, "an instruction")
    if text and len(text) > _ci.INSTRUCTION_CAP:
        raise _ci.Refusal(422, f"an instruction is at most {_ci.INSTRUCTION_CAP} characters")
    d0 = _ci._read()
    if not _ci.circles_of_educator(d0, user):
        raise _ci.Refusal(403, _ci.NOT_THE_EDUCATOR)
    if not isinstance(learner, str) or _ci.learner_circle(d0, user, learner) is None:
        raise _ci.Refusal(404, _ci.NOT_FOUND)
    target = _ci._a_learner_now(user, learner)
    lid = _lesson_shown(lesson, quiz)

    def run(d):
        c = _ci.learner_circle(d, user, learner)
        x = next((x for x in (c or {}).get("learners") or [] if x.get("account") == learner
                  and str(x.get("account_id")) == str(target["user_id"])), None)
        if c is None or x is None:
            raise _ci.Refusal(404, _ci.NOT_FOUND)
        a = {"id": _ci._new_id("la"), "circle": c["id"], "learner": x["account"], "learner_id": x["account_id"],
             "educator": user["username"], "educator_id": user["user_id"], "lesson": lid, "quiz": quiz,
             "instruction": text, "assigned_on": _ci._today(), "done_on": None}
        d["lesson_assignments"].append(a)
        return a
    return _ci._change(run)


def _own_lesson_assignment(d: Dict[str, Any], user: dict, aid: str) -> Dict[str, Any]:
    c = _ci._circle_of_learner(d, user)
    a = next((a for a in d["lesson_assignments"] if a.get("id") == str(aid)), None)
    if c is None or a is None or a.get("circle") != c["id"] or not _ci._same(a, user, "learner", "learner_id"):
        raise _ci.Refusal(404, _ci.NOT_FOUND)
    return a


def mark_done(user: dict, aid: str) -> Dict[str, Any]:
    """The learner marks their own lesson assignment done (a dated fact, once)."""
    def run(d):
        a = _own_lesson_assignment(d, user, aid)
        _ci._opted_in(user, "a fact about your assignment")
        if a.get("done_on") is None:
            a["done_on"] = _ci._today()
        return a
    return _ci._change(run)


def announce(user: dict, text: Any, cid: Optional[str] = None) -> Dict[str, Any]:
    """The educator's announcement to one of their own circles (the one named, else their first)."""
    _tester(user)
    body = _text(text, "an announcement")

    def run(d):
        if not _ci.circles_of_educator(d, user):
            raise _ci.Refusal(403, _ci.NOT_THE_EDUCATOR)
        c = _ci._circle_of_educator(d, user, cid)
        if c is None:
            raise _ci.Refusal(404, _ci.NOT_FOUND)
        if len([x for x in d["announcements"] if x.get("circle") == c["id"]]) >= MOST_ANNOUNCEMENTS:
            raise _ci.Refusal(409, f"A circle keeps at most {MOST_ANNOUNCEMENTS} announcements. Nothing was kept.")
        x = {"id": _ci._new_id("an"), "circle": c["id"], "educator": user["username"], "educator_id": user["user_id"],
             "text": body, "posted_on": _ci._today()}
        d["announcements"].append(x)
        return x
    return _ci._change(run)


def write_feedback(user: dict, sid: str, text: Any) -> Dict[str, Any]:
    """The educator's written feedback on one share made with them by a learner of their circle whose opt-in stands."""
    _tester(user)
    body = _text(text, "feedback")

    def run(d):
        if not _ci.circles_of_educator(d, user):
            raise _ci.Refusal(403, _ci.NOT_THE_EDUCATOR)
        s = next((s for s in d["shares"] if s.get("id") == str(sid) and _ci._same(s, user, "with", "with_id")
                  and not _ci._expired(s)), None)
        c = next((c for c in _ci.circles_of_educator(d, user) if s is not None and c["id"] == s.get("circle")), None)
        if s is None or c is None or not _ci._not_withdrawn(str(s.get("learner"))) \
                or not _ci.reaches(user, s.get("learner"), s.get("learner_id")):      # FU-2908: as not found
            raise _ci.Refusal(404, NO_SUCH_SHARE)
        f = {"id": _ci._new_id("fb"), "circle": c["id"], "share": s["id"], "learner": s["learner"],
             "learner_id": s["learner_id"], "educator": user["username"], "educator_id": user["user_id"],
             "text": body, "written_on": _ci._today()}
        d["feedback"].append(f)
        return f
    return _ci._change(run)


def _la_shown(a: Dict[str, Any], to_learner: bool) -> Dict[str, Any]:
    out = {k: a.get(k) for k in ("id", "lesson", "quiz", "instruction", "assigned_on", "done_on")}
    if to_learner:
        out["open"] = (f"/api/v1/qep/lesson-quizzes/{a.get('lesson')}" if a.get("quiz")
                       else f"/api/v1/qep/player/{a.get('lesson')}")
    else:
        out["learner"] = a.get("learner")
    return out


def _fb_shown(f: Dict[str, Any]) -> Dict[str, Any]:
    return {k: f.get(k) for k in ("id", "share", "text", "written_on")}


def view(user: dict, cid: Optional[str] = None) -> Dict[str, Any]:
    """The caller's own: an educator one of their circles (named, else the first); a learner their own circle."""
    d = _ci._read()
    if _ci.circles_of_educator(d, user):
        c = _ci._circle_of_educator(d, user, cid)
        if c is None:
            raise _ci.Refusal(404, _ci.NOT_FOUND)
        names = _ci.reached_names(user, c["learners"])       # FU-2908: the vetting record is the gate
        live = {s.get("id") for s in d["shares"] if s.get("circle") == c["id"] and not _ci._expired(s)}
        return {"as": "educator", "circle": c["id"],
                "lesson_assignments": [_la_shown(a, False) for a in d["lesson_assignments"]
                                       if a.get("circle") == c["id"] and a.get("learner") in names],
                "announcements": [{k: x.get(k) for k in ("id", "text", "posted_on")} for x in d["announcements"]
                                  if x.get("circle") == c["id"]],
                "feedback": [{**_fb_shown(f), "learner": f.get("learner")} for f in d["feedback"]
                             if f.get("circle") == c["id"] and _ci._same(f, user, "educator", "educator_id")
                             and f.get("learner") in names and f.get("share") in live],
                "feedback_basis": FEEDBACK_BASIS, "basis": COURSEWORK_BASIS}
    if cid is not None:
        raise _ci.Refusal(404, _ci.NOT_FOUND)
    c = _ci._circle_of_learner(d, user)
    if c is None:
        raise _ci.Refusal(404, _ci.NO_CIRCLE)
    return {"as": "learner", "circle": c["id"],
            "lesson_assignments": [_la_shown(a, True) for a in d["lesson_assignments"] if a.get("circle") == c["id"]
                                   and _ci._same(a, user, "learner", "learner_id")],
            "announcements": [{k: x.get(k) for k in ("id", "text", "posted_on")} for x in d["announcements"]
                              if x.get("circle") == c["id"]],
            "feedback": [_fb_shown(f) for f in d["feedback"] if _ci._same(f, user, "learner", "learner_id")],
            "feedback_basis": FEEDBACK_BASIS, "basis": COURSEWORK_BASIS}


def export_parts(d: Dict[str, Any], user: dict) -> Dict[str, List[Dict[str, Any]]]:
    """The learner's own here, for their export: their lesson assignments and the feedback written to them."""
    return {"lesson_assignments": [_la_shown(a, True) for a in d["lesson_assignments"]
                                   if _ci._same(a, user, "learner", "learner_id")],
            "feedback": [_fb_shown(f) for f in d["feedback"] if _ci._same(f, user, "learner", "learner_id")]}
