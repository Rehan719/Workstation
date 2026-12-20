import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

class GamifiedLearning:
    """
    ARTICLE 243: Gamification Ethics Mandate — the CONCEPT of spiritually-constrained rewards.

    W439 status: award_nur_points requires a dual_metric_middleware that does not exist in this
    deployment (calling it without one raises), and no persistence exists here. The live
    gamification surface is the persisted award store in religious_domain/api.py; this class is
    retained for the ethics-constraint design it documents, not as a working engine.
    """
    def __init__(self, dual_metric_middleware: Any):
        self.middleware = dual_metric_middleware

    def award_nur_points(self, user_id: str, points: int, activity: str, current_context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Awards Nur Points (XP) while enforcing ethical constraints via spiritual KPIs.
        """
        # ARTICLE 243: Check if gamification engagement is healthy
        eval_result = self.middleware.evaluate_operation(user_id, "GAMIFICATION_REWARD", current_context)

        if eval_result["decision"] == "CONSTRAIN":
            logger.warning(f"Gamification: Points constrained for {user_id} due to spiritual priority (Article 243).")
            return {
                "status": "CONSTRAINED",
                "message": eval_result["reasoning"]["spiritual"],
                "points_awarded": 0
            }

        return {
            "status": "SUCCESS",
            "user_id": user_id,
            "points_awarded": points,
            "activity": activity,
            "timestamp": datetime.now().isoformat()
        }

    def get_badges(self, user_id: str) -> List[str]:
        """W439 — this returned THREE HARDCODED badges ("FAST_MEMORIZER", "CONSISTENT_DHIKR",
        "RAMADAN_WARRIOR") for ANY user id: fabricated achievements nobody earned. Real earned
        achievements live in the persisted award store (religious_domain/api.py); this class has
        no store, so it honestly returns none."""
        return []


# ── G49 (W1907, P6.3 clause 8; FU-2823): BADGES FOR RECORDED FACTS ONLY ─────────────────────────────────────────────
#  A badge names one fact the learner's own record already holds, and nothing else: a lesson's activity they said they
#  finished (completion.facts), a lesson's quiz they finished (quiz facts: that they finished it, never how many
#  answers matched), a record of completion of a course (completion.records, never a credential). Badges are worked
#  out on each read from those facts and never kept apart from them, so a fact deleted or erased takes its badge with
#  it. A badge is never for recitation (no recitation fact is read: nothing here opens the memorisation record, a
#  recording or a score) and never compared: the one route that reads them (GET /api/v1/qep/badges) answers the
#  signed-in learner's own only, has no field for anyone else, no count of anyone else's and no order of people; no
#  board, leaderboard or circle reads them. Held under BADGE_HOLD (docs/HOLDS_REGISTER.json; numbered at the
#  landing renumbers): on for the Owner's review accounts only, never for a child's account.
BADGE_HOLD = "H61"
BADGE_HOLD_WHAT = "badges for recorded facts: a learner's own badges for lessons, quizzes and courses they finished"
BADGES_SAID = ("Each badge names a fact you recorded yourself: a lesson's activity you finished, a quiz you finished, a "
               "course's record of completion. None is for your recitation, none is a credential, and no one else "
               "sees your badges or is compared with you.")
BADGES_HELD = ("Held: badges are built and held from the public until the Owner releases them; they are on for the "
               "Owner's review accounts only, and never for a child's account. Nothing was read.")
BADGE_KINDS = {"lesson": "Finished a lesson's activity", "quiz": "Finished a lesson's quiz",
               "course": "A record of completion of a course (not a credential)"}


def badges_from(facts: List[Dict[str, Any]], quiz_facts: List[Dict[str, Any]],
                records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The badges one learner's own recorded facts name: one per lesson finished, per lesson's quiz finished and per
    record of completion, each with the day of its first fact. Reads nothing else."""
    out: List[Dict[str, Any]] = []
    seen = set()
    for kind, rows, field, when in (("lesson", facts, "lesson", "finished_at"),
                                    ("quiz", quiz_facts, "lesson", "finished_at"),
                                    ("course", records, "course", "recorded_at")):
        for f in sorted((r for r in rows or [] if isinstance(r, dict)), key=lambda r: str(r.get(when) or "")):
            ref = f.get(field)
            if not isinstance(ref, str) or (kind, ref) in seen:
                continue
            seen.add((kind, ref))
            out.append({"badge": BADGE_KINDS[kind], "kind": kind, "of": ref, "on": str(f.get(when) or "")[:10],
                        "fact": "recorded by you"})
    return out


def badges_of(key: str) -> List[Dict[str, Any]]:
    """The signed-in learner's own badges (KEY is their learner key, resolved by the route), from their completions
    file alone."""
    from agentic_core.religious_domain.authored_lessons import completion as _cp
    from agentic_core.religious_domain.authored_lessons import quiz as _qz
    return badges_from(_cp.facts(key), _qz.quiz_facts(key), _cp.records(key))
