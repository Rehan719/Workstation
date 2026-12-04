"""THE NEXT LESSON (W1906; vision item P6.3 clause 5; element V15): a suggestion from the learner's STATED goal and the
lessons they finished, saying why.

THE RULE, and nothing else: the goal is one of GOALS, chosen by the learner in Settings and sent with the request (it
lives with the learner's own preferences, W1776's; nothing here keeps it); each goal names the track it starts from and
the tracks after it, in decision 13's order. The suggestion is the first lesson, in course order, of the first open
track on that path that the learner has not finished (a completion fact of theirs on that lesson, on a version of that
track: completion.py, review 1). It
says why: the stated goal, and the lesson they finished before it in that track, or that it is the track's first.

NEVER: an inferred goal or profile (no goal sent: the answer says no goal is stated and offers the track order), a model
(no gateway, provider or orchestrator is imported or called here), another person's record, a mark or a placing. A
record of the learner's that is not a completion (a request, a schedule) changes nothing here.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from agentic_core.religious_domain.authored_lessons import completion as _cp
from agentic_core.religious_domain.authored_lessons import player as _pl
from agentic_core.religious_domain.authored_lessons import tracks as _tr

#  the fixed list Settings offers: the goal's id, what the learner reads, and the tracks it walks in decision 13's order
GOALS = {
    "read-the-quran": ("Read the Qur'an from its letters", ("reading-foundations",)),
    "recite-with-tajwid": ("Recite with Tajwid", ("reading-foundations", "tajwid")),
    "understand-the-words": ("Understand the words (Quranic Arabic)", ("reading-foundations", "quranic-arabic")),
    "understand-the-meaning": ("Understand the meaning (Tafsir)", ("reading-foundations", "quranic-arabic", "tafsir")),
}
NO_GOAL = ("No goal is stated, so no lesson is suggested: choose one in Settings (a fixed list; nothing is inferred). "
           "The tracks, in the learner-facing order:")
BASIS = ("a rule over the goal you chose in Settings and the lessons you said you finished, nothing else: no inferred "
         "profile, no model, and no one else's record")


def goals() -> List[Dict[str, Any]]:
    return [{"id": k, "label": v[0], "tracks": [_tr.name_of(t) for t in v[1]]} for k, v in GOALS.items()]


def suggest(key: str, goal: Optional[str]) -> Dict[str, Any]:
    """The next lesson for this learner and this stated goal, with why; or why none is suggested."""
    order = [{"id": t, "name": n} for t, n in _tr.TRACKS]
    if goal is None or goal == "":
        return {"goal": None, "lesson": None, "why": NO_GOAL, "order": order, "basis": BASIS}
    if goal not in GOALS:
        raise ValueError("goal")
    label, walk = GOALS[goal]
    mine = _cp.facts(key)
    shut = []
    for t in walk:
        if not _tr.is_open(t):
            shut.append(_tr.state(t)["said"])
            continue
        done = {f.get("lesson") for f in mine if _cp.on_track(f, t)}       # review 1 - finished on this track only
        course = _pl.course(t)
        last = None
        for les in course:
            if les["id"] in done:
                last = les
                continue
            if last is not None:
                why = (f"Next in the {_tr.name_of(t)} track after the lesson you finished on \"{_objective(last)}\", "
                       f"for your stated goal: {label}.")
            else:
                why = (f"The first lesson in the {_tr.name_of(t)} track you have not finished, for your stated goal: "
                       f"{label}.")
            return {"goal": goal, "goal_label": label, "lesson": {"id": les["id"], "version": les["version"],
                                                                   "track": t, "objective": _objective(les)},
                    "why": why, "order": order, "basis": BASIS}
    why = (f"No lesson is suggested for your stated goal ({label}): "
           + ("; ".join(shut) + "; " if shut else "")
           + "every lesson open on its tracks is one you finished, or none is open yet.")
    return {"goal": goal, "goal_label": label, "lesson": None, "why": why, "order": order, "basis": BASIS}


def _objective(les: Dict[str, Any]) -> str:
    return str(next((p.get("text") for p in les.get("parts", []) if p.get("part") == "objective"), "") or "")
