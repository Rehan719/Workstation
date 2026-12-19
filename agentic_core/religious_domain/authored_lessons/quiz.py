"""A LESSON'S QUIZ (G49: W1907, P6.3 clause 4; FU-2823): a check of written knowledge only, saying nothing about
recitation, put through the versioned lesson gate.

WHO WRITES IT. The lesson's own named author (store.author_of, the Owner's command names an author), from the author's
page: POST /api/v1/qep/quiz-authoring/{qep_lesson_id}. A quiz is the lesson's: one quiz per lesson, every text of it a
version, put to the scholars at once under its own versioned key quiz:<id>:v<n> (AUTHORED_PREFIXES in
agentic_core/api/scholar_review.py), decided only at the scholar review's decide route by a scholar rostered for the
lesson's track, with the fingerprint of the text shown, never by its author. A new text is a new version, withheld until
it is approved; every decision on every version is kept by the review store. No model writes, marks or decides a quiz.

WHAT A QUESTION IS. Written words in English and two to MOST_CHOICES written choices, one of which the author names as
the key; optionally one of the lesson's own verses by number (surah:ayah), whose Arabic the page draws from the verified
source text by that number (GET /api/v1/qep/ayah/{surah}/{ayah}), never typed. A quiz holds no Arabic script in any
field (store.holds_arabic: as typed, with invisible and direction characters removed, and NFKC-folded), so no
AI-composed or typed Qur'an Arabic is ever in a question. A question about reciting, reading aloud, pronouncing, a
voice or a recording is refused (RECITATION_RE): a quiz never tests or scores recitation, and has no audio part.

WHAT A LEARNER IS SHOWN (held under the lessons' hold, the package's HOLD; never a child's account): the latest version a
scholar approved in its exact text, only while the lesson itself is shown to learners (store.shown), without the key;
with it, NOT_RECITATION. Their answers are checked against the approved key and the result is said question by question
("matches the key" or not) with the count, and NOT_RECITATION again. The fact that they finished the quiz (the lesson,
the version, the day, how many questions and how many matched) is kept only after their own opt-in (W1729), in their
own completions file (completion.py: exported with it, removed by their delete and by the account erasure). Nothing is
ranked or compared, and nothing here is a credential.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from agentic_core.religious_domain.authored_lessons import store as _st

QUIZ_PREFIX = "quiz:"
QUIZ_SURFACE = "qep-lesson-quiz"
MOST_QUESTIONS = 10
MOST_CHOICES = 5
MOST_PROMPT = 300
MOST_CHOICE = 150
QUESTION_FIELDS = ("prompt", "choices", "answer", "passage")
NOT_RECITATION = ("A check of written knowledge only: it says nothing about your recitation, which no quiz here tests "
                  "or scores.")
#  the words of a question about the voice: reciting, reading or saying aloud, pronouncing, a recording or a microphone
RECITATION_RE = re.compile(r"\b(recit\w*|aloud|out\s+loud|pronounc\w*|record(?:ing|ed|s)?|voice\w*|microphone\w*|"
                           r"listen\w*|say\s+(?:it|the|this)\b|read\s+(?:it|the|this)\s+to)", re.I)
NO_RECITATION = ("A quiz checks written knowledge only: a question or a choice about reciting, reading or saying "
                 "aloud, pronouncing, a voice or a recording is not taken, because no quiz tests or scores recitation. "
                 "Nothing was kept.")
NO_QUIZ = "This lesson has no quiz a scholar approved, so none is shown."
LESSON_NOT_SHOWN = "This lesson is not shown to learners, so its quiz is not shown either."
NOT_THE_VERSION = ("Your answers are for a version of this quiz that is not the one shown now. Read the quiz again. "
                   "Nothing was kept.")
KEPT = "Kept as a fact in your own record: that you finished this quiz, on the version you were shown."


def quiz_key(lid: str, n: int) -> str:
    return f"{QUIZ_PREFIX}{lid}:v{n}"


def _letter(i: int) -> str:
    return "abcde"[i]


def quiz_text(rec: Dict[str, Any], v: Dict[str, Any]) -> str:
    """The version as the scholar reads and approves it, whole: every question, every choice and the key."""
    lines = [f"Quiz of lesson {rec['id']}, version {v['version']}", f"Track: {v['track']}", "",
             "A check of written knowledge only; it says nothing about recitation.", ""]
    for i, q in enumerate(v["questions"], 1):
        lines.append(f"{i}. {q['prompt']}" + (f" (verse {q['passage']}, shown from its named edition)"
                                                if q.get("passage") else ""))
        for j, c in enumerate(q["choices"]):
            lines.append(f"   {_letter(j)}) {c}")
        lines.append(f"   Key: {_letter(int(q['answer']))}")
    return "\n".join(lines)


def _recitation(text: str) -> bool:
    return bool(RECITATION_RE.search(text or ""))


def read_questions(doc: Any, verses: set) -> Tuple[Optional[List[Dict[str, Any]]], List[str]]:
    """The quiz's questions from what the author sent, or the problems (never saying back what was sent)."""
    if not isinstance(doc, dict) or set(doc) != {"questions"}:
        return None, ["a quiz is sent as its questions only"]
    qs = doc.get("questions")
    if not isinstance(qs, list) or not 1 <= len(qs) <= MOST_QUESTIONS:
        return None, [f"questions is a list of 1 to {MOST_QUESTIONS} questions"]
    out, problems, words = [], [], []
    for i, q in enumerate(qs, 1):
        if not isinstance(q, dict) or set(q) - set(QUESTION_FIELDS) or not {"prompt", "choices", "answer"} <= set(q):
            problems.append(f"question {i} is an object of its prompt, choices and answer (and a verse, if any) only")
            continue
        prompt = _st._words(q.get("prompt"), MOST_PROMPT)
        ch = q.get("choices")
        ok_choices = isinstance(ch, list) and 2 <= len(ch) <= MOST_CHOICES
        choices = [_st._words(c, MOST_CHOICE) for c in ch] if ok_choices else []
        ans = q.get("answer")
        if prompt is None:
            problems.append(f"question {i}'s prompt is words, at most {MOST_PROMPT} characters")
        if not ok_choices or any(c is None for c in choices) or len(set(choices)) != len(choices):
            problems.append(f"question {i} has 2 to {MOST_CHOICES} different choices, each words of at most "
                            f"{MOST_CHOICE} characters")
        if not (isinstance(ans, int) and not isinstance(ans, bool) and 0 <= ans < len(choices or [])):
            problems.append(f"question {i}'s answer is the number of one of its choices, counted from 0")
        ref = None
        if q.get("passage") not in (None, ""):
            ref = _st.passage(q.get("passage"))
            if ref is None or ":" not in ref or _st.verse_of(ref) not in verses or ref != _st.verse_of(ref):
                problems.append(f"question {i}'s verse is one of the lesson's verses, surah:ayah in plain digits")
                ref = None
        words.extend([str(x) for x in [q.get("prompt")] + (ch if isinstance(ch, list) else []) if isinstance(x, str)])
        out.append({"prompt": prompt, "choices": choices, "answer": ans, **({"passage": ref} if ref else {})})
    if any(_st.holds_arabic(w) for w in words) or any(_st.holds_arabic(x) for q in qs if isinstance(q, dict)
                                                       for x in q.values() if isinstance(x, str)):
        problems.insert(0, _st.NO_ARABIC)
    elif any(_recitation(w) for w in words):
        problems.insert(0, NO_RECITATION)
    return (None, problems) if problems else (out, [])


def write(user: Dict[str, Any], lid: str, doc: Any) -> Tuple[Dict[str, Any], str]:
    """The lesson's quiz, a new version put to the scholars at once; the same text again keeps nothing more."""
    from agentic_core.config import store_lock
    _st._own(user, lid)
    with store_lock(_st._path(lid)):
        rec = _st._own(user, lid)
        last = rec["versions"][-1]
        qs, problems = read_questions(doc, {_st.verse_of(p) for p in last.get("passages") or []})
        if problems:
            raise _st.Refusal(422, "Nothing was kept: " + "; ".join(problems))
        if last.get("track") not in _st._ls().open_track_ids():
            raise _st.Refusal(409, f"Nothing was put to the scholars: the lesson's track is not open "
                                   f"({_st._ls().tracks_said()}).")
        qz = rec.get("quiz") or {"versions": []}
        if qz["versions"] and qz["versions"][-1].get("questions") == qs \
                and qz["versions"][-1].get("track") == last["track"]:
            return rec, "nothing changed: the text is the quiz's latest version already"
        if len(qz["versions"]) >= _st.MOST_VERSIONS:
            raise _st.Refusal(409, f"A quiz keeps at most {_st.MOST_VERSIONS} versions. Nothing was kept.")
        v = {"version": int(qz["versions"][-1]["version"]) + 1 if qz["versions"] else 1, "track": last["track"],
             "questions": qs, "state": _st.DRAFT, "written_at": _st._now()}
        text = quiz_text(rec, v)
        v["text_hash"] = _st._fp(text)
        why = _st._put(rec, v, text, quiz_key(lid, v["version"]), QUIZ_SURFACE)
        if why:
            raise _st.Refusal(409, f"Nothing was kept: {why}")
        qz["versions"].append(v)
        rec["quiz"] = qz
        _st._save(rec)
    return rec, f"quiz version {v['version']} written and put to the scholars"


def shown(rec: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], str]:
    """(the quiz version a learner is shown, or None; the sentence with it, or why none is). Only while the lesson
    itself is shown; the latest version a scholar approved in its exact text."""
    if _st.shown(rec)[0] is None:
        return None, LESSON_NOT_SHOWN
    vs = [v for v in (rec.get("quiz") or {}).get("versions", []) if v.get("state") == _st.IN_REVIEW]
    why = NO_QUIZ
    for i in range(len(vs) - 1, -1, -1):
        v = vs[i]
        ok, said = _st.approval(quiz_key(rec["id"], v["version"]), quiz_text(rec, v), v.get("track"), rec.get("author"))
        if ok:
            return v, said
        if i == len(vs) - 1:
            why = said
    return None, why


def _question_shown(i: int, q: Dict[str, Any]) -> Dict[str, Any]:
    out = {"n": i, "prompt": q["prompt"], "choices": list(q["choices"])}
    if q.get("passage"):
        s, a = q["passage"].split(":")
        out.update(passage=q["passage"], source=f"/api/v1/qep/ayah/{s}/{a}",
                   rendering=f"/api/v1/qep/translation/{s}/{a}")
    return out


def learner_view(rec: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The approved quiz as a learner is shown it: never the key."""
    v, said = shown(rec)
    if v is None:
        return None
    return {"lesson": rec["id"], "version": v["version"], "track": v["track"],
            "questions": [_question_shown(i, q) for i, q in enumerate(v["questions"], 1)], "approved": said,
            "said": NOT_RECITATION}


def draft_view(rec: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """HOLD H09 - a review account's reviewer view: the latest version put to the scholars and not the one shown,
    marked a draft, without the key; None when there is none."""
    vs = [v for v in (rec.get("quiz") or {}).get("versions", []) if v.get("state") == _st.IN_REVIEW]
    if not vs:
        return None
    now = shown(rec)[0]
    if now is not None and now["version"] == vs[-1]["version"]:
        return None
    v = vs[-1]
    return {"lesson": rec["id"], "version": v["version"], "track": v["track"],
            "questions": [_question_shown(i, q) for i, q in enumerate(v["questions"], 1)], "marked": _st.DRAFT_MARK,
            "said": NOT_RECITATION}


def check(rec: Dict[str, Any], doc: Any) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """The learner's answers checked against the approved key: (the answer said, the fact to keep). Refused (404) when
    no quiz is shown, (409) when the answers are for another version, (422) when they are not one choice each."""
    v, _said = shown(rec)
    if v is None:
        raise _st.Refusal(404, NO_QUIZ)
    if not isinstance(doc, dict) or set(doc) != {"version", "answers"}:
        raise _st.Refusal(422, "Nothing was kept: answers are sent as the quiz's version and one choice per question")
    if doc.get("version") != v["version"]:
        raise _st.Refusal(409, NOT_THE_VERSION)
    ans = doc.get("answers")
    qs = v["questions"]
    if not isinstance(ans, list) or len(ans) != len(qs) or not all(
            isinstance(a, int) and not isinstance(a, bool) and 0 <= a < len(q["choices"]) for a, q in zip(ans, qs)):
        raise _st.Refusal(422, "Nothing was kept: one choice per question, each the number of a choice counted from 0")
    each = [{"n": i, "matches_key": a == int(q["answer"])} for i, (a, q) in enumerate(zip(ans, qs), 1)]
    matched = sum(1 for e in each if e["matches_key"])
    said = {"lesson": rec["id"], "version": v["version"], "each": each, "matched": matched, "questions": len(qs),
            "said": f"{matched} of {len(qs)} of your answers match the key a scholar approved. {NOT_RECITATION}"}
    fact = {"lesson": rec["id"], "version": v["version"], "track": v["track"], "text_hash": v.get("text_hash"),
            "questions": len(qs), "matched": matched, "finished_at": _st._now()}
    return said, fact


def keep_fact(key: str, user: Dict[str, Any], fact: Dict[str, Any]) -> Dict[str, Any]:
    """The fact that this learner finished this version of the quiz, in their own completions file (the route has
    checked the hold and the opt-in); the same version finished again keeps the latest answer only."""
    from agentic_core.auth import core as _core
    from agentic_core.config import atomic_write_json, store_lock
    from agentic_core.religious_domain.authored_lessons import completion as _cp
    p = _cp.path_for(key)
    with store_lock(p):
        d = _cp._load(key)
        kept = [f for f in d.get("quiz_facts") or [] if isinstance(f, dict)
                and not (f.get("lesson") == fact["lesson"] and f.get("version") == fact["version"])]
        if len(kept) >= _cp.MOST_FACTS:
            raise _st.Refusal(409, f"At most {_cp.MOST_FACTS} quiz facts are kept. Nothing was kept.")
        doc = _core.review_mark({**d, "owner_id": user["username"]})
        f = dict(fact)
        if doc.get(_core.REVIEW_MARK):
            f[_core.REVIEW_MARK] = doc[_core.REVIEW_MARK]
        doc["quiz_facts"] = kept + [f]
        atomic_write_json(p, doc)
    return f


def quiz_facts(key: str) -> List[Dict[str, Any]]:
    from agentic_core.religious_domain.authored_lessons import completion as _cp
    return [f for f in _cp._load(key).get("quiz_facts") or [] if isinstance(f, dict)]
