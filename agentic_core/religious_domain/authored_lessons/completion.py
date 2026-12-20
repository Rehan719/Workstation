"""COMPLETIONS AND THE RECORD OF COMPLETION (W1906; vision item P6.3 clause 7; element V16; A.12.2).

A COMPLETION IS A FACT, NOT A MARK: the learner said they finished a lesson's activity, on the version they were played
(a version a scholar on the roster approved, on an open track: player.played). Nothing is scored, timed, ranked or
compared; one fact per lesson version, kept with the version's fingerprint and when.

A COURSE is a track's course (course_id is the track's id, one course per track in this round): the lessons a learner is
played on that track (player.course). It is complete for a learner when every one of them has a fact of theirs on a
version whose approval stands now (the version played, or an earlier one still approved) and that was taught on this
course's track: a course with no lesson is never complete. Review 1 (2026-12-04) - probed: a lesson approved on Tajwid,
finished there, then edited onto Tafsir and approved again made a record of completion of the Tafsir course naming the
Tajwid version (and the track page and the next lesson counted it finished on Tafsir). A fact counts for a course only
on a version of that course's track.

THE RECORD OF COMPLETION is made only by agentic_core/reactor/religion/qep_flagship.py certifications() (W594, W403),
which reads the learner's progress from this store alone (course_progress) and keeps the record here (keep_record):
refused without the recorded completions, and once made it carries is_credential false, the sentence that it is a record
of completion and not a credential (A.12.2: QEP issues nothing in its own name), and the approved versions completed.
Review 1 - asked again on the same completions, the record already kept is answered (one record per course and set of
versions completed), so asking twice keeps nothing more.

THE STORE: qep_lesson_completions/<learner key>.json (_dir), the learner's own: their facts and their records of
completion, keyed by the learner key derived from the account's name (religious_domain/api.py _learner_key). Kept only
after the learner's opt-in (W1729, checked by the route). A review account's file and each of its facts and records
carry the review mark (W1950) and are left out of every total. In the learner's export; removed by the learner's own
delete and by the account erasure (agentic_core.retention.erase).

G49 (W1907, P6.3 clause 4): the same file keeps the learner's quiz facts (quiz_facts: the lesson, the quiz's version, the
day, how many questions and how many of their answers matched the approved key), written by quiz.keep_fact after the
opt-in; exported, deleted and erased with the file. A quiz fact never counts towards a course or a record of
completion, and nothing in it is about recitation.
"""
from __future__ import annotations

import json
import time
from typing import Any, Dict, List, Optional

from agentic_core.religious_domain.authored_lessons import player as _pl
from agentic_core.religious_domain.authored_lessons import store as _st
from agentic_core.religious_domain.authored_lessons import tracks as _tr

COMPLETIONS_DIR = "qep_lesson_completions"
MOST_FACTS = 2000
MOST_RECORDS = 50
COURSE_RE = __import__("re").compile(r"[a-z0-9][a-z0-9-]{0,63}")
KEY_RE = __import__("re").compile(r"[A-Za-z0-9_-]{1,64}")
FINISHED = "You finished this lesson's activity: kept as a fact on the version you were played. Nothing is scored."
SOURCE = "the learner's completion facts (qep_lesson_completions), each on a version a scholar on the roster approved"


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _dir():
    from agentic_core.config import data_path
    d = data_path("qep_lesson_completions")              # COMPLETIONS_DIR (a literal: the retention walk reads it)
    d.mkdir(parents=True, exist_ok=True)
    return d


def key_for(name: str) -> str:
    from agentic_core.religious_domain.authored_lessons import explanations as _ex
    return _ex.key_for(name)


def path_for(key: str):
    if not KEY_RE.fullmatch(str(key or "")):
        raise _st.Refusal(404, "No record of yours is kept under this key.")
    return _dir() / f"{key}.json"


def _load(key: str) -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    return read_json_strict(path_for(key), {}, expect=dict) or {}


def facts(key: str) -> List[Dict[str, Any]]:
    return [f for f in _load(key).get("facts") or [] if isinstance(f, dict)]


def records(key: str) -> List[Dict[str, Any]]:
    return [r for r in _load(key).get("records") or [] if isinstance(r, dict)]


def finish(key: str, user: Dict[str, Any], rec: Dict[str, Any]) -> Dict[str, Any]:
    """Keep the fact that this learner finished the activity of the version they are played (the route has checked the
    hold and the opt-in). Refused (404, as for no lesson) when no approved version on an open track is played; the same
    version finished again is the fact already kept."""
    from agentic_core.auth import core as _core
    from agentic_core.config import atomic_write_json, store_lock
    now = _pl.played(rec)
    if now is None:
        raise _st.Refusal(404, _pl.NOT_PLAYED)
    v = next(x for x in rec["versions"] if x.get("version") == now["version"])
    p = path_for(key)
    with store_lock(p):
        d = _load(key)
        kept = [f for f in d.get("facts") or [] if isinstance(f, dict)]
        same = next((f for f in kept if f.get("lesson") == rec["id"] and f.get("version") == v["version"]), None)
        if same:
            return same
        if len(kept) >= MOST_FACTS:
            raise _st.Refusal(409, f"At most {MOST_FACTS} completions are kept. Nothing was kept.")
        doc = _core.review_mark({**d, "owner_id": user["username"], "facts": kept})
        f = {"lesson": rec["id"], "version": v["version"], "track": v.get("track"), "text_hash": v.get("text_hash"),
             "finished_at": _now()}
        if doc.get(_core.REVIEW_MARK):
            f[_core.REVIEW_MARK] = doc[_core.REVIEW_MARK]
        doc["facts"] = kept + [f]
        atomic_write_json(p, doc)
    return f


def on_track(fact: Dict[str, Any], track_id: str) -> bool:
    """Review 1 - whether a completion fact was made on a version of this track (a lesson moved between tracks counts
    on the track its finished version was taught on only)."""
    return isinstance(fact, dict) and fact.get("track") == track_id


def _standing(rec: Dict[str, Any], n: Any) -> bool:
    """Whether version n of the lesson is approved now on the footing a learner is shown (W1905's approval)."""
    v = next((x for x in rec.get("versions", []) if x.get("version") == n and x.get("state") == _st.IN_REVIEW), None)
    if v is None:
        return False
    return _st.approval(_st.lesson_key(rec["id"], n), _st.review_text(rec, v), v.get("track"), rec.get("author"))[0]


def _version_track(rec: Dict[str, Any], n: Any) -> Any:
    return next((x.get("track") for x in rec.get("versions", []) if x.get("version") == n), None)


def course_progress(key: str, course_id: str) -> Optional[Dict[str, Any]]:
    """The learner's progress on a course, read from this store alone: {"completed": True, the last fact's time, the
    approved versions completed} once every lesson of the course has a fact of theirs on a version whose approval
    stands; None otherwise (an unknown course, a track not open, a course with no lesson, a lesson not finished)."""
    if not COURSE_RE.fullmatch(str(course_id or "")) or course_id not in _tr.TRACK_IDS or not _tr.is_open(course_id):
        return None
    lessons = _pl.course(course_id)
    if not lessons:
        return None
    try:
        mine = facts(key)
    except _st.Refusal:                     # a key no learner's file can have: nothing is recorded under it
        return None
    done = []
    for les in lessons:
        rec = _st.load(les["id"])
        got = sorted((f for f in mine if f.get("lesson") == les["id"] and on_track(f, course_id) and rec
                      and _version_track(rec, f.get("version")) == course_id and _standing(rec, f.get("version"))),
                     key=lambda f: int(f.get("version") or 0))
        if not got:
            return None
        f = got[-1]
        done.append({"lesson": les["id"], "version": f["version"], "objective": next(
            (x.get("objective") for x in rec["versions"] if x.get("version") == f["version"]), None),
            "finished_at": f.get("finished_at")})
    return {"completed": True, "completed_at": max(str(x["finished_at"]) for x in done), "course": course_id,
            "track_name": _tr.name_of(course_id), "versions": done}


def keep_record(key: str, entry: Dict[str, Any]) -> Dict[str, Any]:
    """Keep a record of completion certifications() made, in the learner's own file (a review account's marked)."""
    from agentic_core.auth import core as _core
    from agentic_core.config import atomic_write_json, store_lock
    p = path_for(key)
    with store_lock(p):
        d = _load(key)
        kept = [r for r in d.get("records") or [] if isinstance(r, dict)]
        same = next((r for r in kept if r.get("course") == entry.get("course") and (r.get("evidence") or {}).get(
            "versions") == (entry.get("evidence") or {}).get("versions")), None)
        if same is not None:                # review 1 - the record already kept for these completions
            return same
        if len(kept) >= MOST_RECORDS:
            raise _st.Refusal(409, f"At most {MOST_RECORDS} records of completion are kept. Nothing was kept.")
        r = dict(entry)
        if d.get(_core.REVIEW_MARK):
            r[_core.REVIEW_MARK] = d[_core.REVIEW_MARK]
        d["records"] = kept + [r]
        atomic_write_json(p, d)
    return r


def summary(key: str, track_id: str) -> Dict[str, Any]:
    """For a track page: which of the course's lessons this learner finished (facts only, never a mark)."""
    mine = {f.get("lesson") for f in facts(key) if on_track(f, track_id)}          # review 1 - on this track only
    lessons = _pl.course(track_id) if _tr.is_open(track_id) else []
    finished = [x["id"] for x in lessons if x["id"] in mine]
    return {"lessons": len(lessons), "finished": finished,
            "complete": bool(lessons) and course_progress(key, track_id) is not None}


def export_of(key: str) -> Optional[Dict[str, Any]]:
    """The learner's completion facts and records of completion, as kept (in their export); None when none is kept."""
    try:
        d = _load(key)
    except _st.Refusal:
        return None
    except Exception:                       # noqa: BLE001 - a file not read whole is said, never a 500 of the export
        return {"unreadable": True, "said": "your completions are kept but could not be read whole"}
    #  G49 (W1907) - and the facts of the quizzes they finished (quiz.keep_fact), kept in the same file
    return {"facts": d.get("facts") or [], "records": d.get("records") or [],
            "quiz_facts": d.get("quiz_facts") or []} if d else None


def delete_own(key: str) -> List[str]:
    """The learner's own delete: their completions file, removed."""
    from agentic_core.config import store_lock
    try:
        p = path_for(key)
    except _st.Refusal:
        return []
    with store_lock(p):
        if p.exists():
            p.unlink()
            return ["lesson completions and records of completion"]
    return []


def erase_person(name: str) -> int:
    """agentic_core.retention.erase's eraser: the person's completions file (by their learner key) and any file whose
    owner_id is their name. Returns how many files were removed; says nothing of the name."""
    from agentic_core.config import store_lock
    d = _dir()                          # the store's one writer names its place (the retention walk reads _dir)
    n = 0
    p = d / f"{key_for(name)}.json"
    with store_lock(p):
        if p.exists():
            p.unlink()
            n += 1
    for q in sorted(d.glob("*.json")):
        try:
            owner = json.loads(q.read_text(encoding="utf-8")).get("owner_id")
        except (OSError, ValueError, AttributeError):
            continue
        if owner == name:
            with store_lock(q):
                if q.exists():
                    q.unlink()
                    n += 1
    return n
