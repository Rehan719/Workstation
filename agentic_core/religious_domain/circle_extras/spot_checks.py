"""A TEACHER'S OPTIONAL SPOT-CHECK (FU-2936, built by round G81; P6.16 clause 4). W1953 made a teacher's review of a
recitation scoring result optional, a later spot-check, never a gate before the learner sees it. This is that review.

THE LEARNER CHOOSES. Scoring keeps nothing (recitation_scoring: the take and its findings are let go when the answer is
made). With the answer the learner is handed the findings again, sealed by this machine to their own account
(for_the_teacher below). Only if they press "keep", having ticked the consent sentence shown, do those findings come
back and get kept: the verse, the day, and each finding by rule, word number, time, confidence. Never the recording,
never a mark. The seal shows the findings kept are the ones this machine gave this account, unaltered.

WHO SEES IT. The learner, and the educator of the circle the learner is in, while the learner's opt-in stands
(withdrawn: the educator sees nothing of it) and while recitation scoring is open to each of them. The learner removes
it whenever they like; the leave, their own delete and the erasure take it too (store.py).

WHAT THE TEACHER WRITES. Whether they agree, differ or could not tell, in their own words, shown to the learner under
the teacher's name and the day. It changes no finding, clears nothing, is asked for nothing else, and nothing anywhere
waits for it: a result nobody looked at stands exactly as one somebody did. No model writes or suggests it, a tester's
account may not, and no Arabic is taken (circle._no_arabic).
Not a route module (circle_extras/__init__.py holds the routes)."""
from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any, Dict, List, Optional

from agentic_core.religious_domain import circle as _ci
from agentic_core.religious_domain.recitation_scoring import label as _label

PART = "spot_checks"
MOST_KEPT = 10
MOST_SEALED = 12 * 1024                     # bytes of one sealed result (the route's body is at most 16 KB)
FIELDS = ("rule", "word", "from_ms", "to_ms", "confidence", "calibrated")
AGREES = {"agrees": "agrees with these findings", "differs": "does not agree with these findings",
          "unsure": "could not tell from these findings"}
CONSENT = ("Keep these findings so that my circle's teacher may look at them. What is kept is the verse, the day and "
           "each finding (rule, word number, time, confidence), never my recording. Only my teacher and I see it, and "
           "I can remove it whenever I like.")
NOT_A_GATE = ("A teacher's spot-check is optional. Nothing waits for it, it changes no finding, and a result no teacher "
              "has looked at stands as it is: " + _label.LABEL + ".")
NOT_LOOKED = "No teacher has looked at this one. None has to."
KEPT_NOT_ASSESSED = ("Not assessed: no rule is measured against qualified teachers' marks today, so nothing is said of this "
                     "recitation, for or against.")
KEPT_ASSESSED = ("Only findings for the rules measured against qualified teachers' marks are shown; any other rule was not "
                 "assessed, which is neither right nor wrong.")
NEEDS_CONSENT = "Nothing was kept: your findings are kept for your teacher only when you say so yourself."
NOT_OURS = ("Nothing was kept: these are not findings this platform gave your account, or they were changed on the "
            "way. Score the take again and keep that answer.")
FULL = f"Nothing was kept: at most {MOST_KEPT} results are kept for your teacher. Remove one first."
REVIEW_SAID = ("Nothing was kept: a spot-check says agrees, differs or unsure, with 1 to "
               f"{_ci.NOTE_CAP} characters of your own words.")


def _seal(body: Dict[str, Any], account_id: str) -> str:
    from agentic_core.auth import core as _core
    text = json.dumps([str(account_id), {k: body.get(k) for k in ("verse", "made_on", "scope_version", "findings")}],
                      sort_keys=True, ensure_ascii=True, separators=(",", ":"))
    return hmac.new(b"g81-spot-check:" + _core._JWT_SECRET.encode("utf-8"), text.encode("utf-8"),
                    hashlib.sha256).hexdigest()


def for_the_teacher(result: Dict[str, Any], user: Any) -> Optional[Dict[str, Any]]:
    """What the learner may choose to send back to be kept: this result's findings, sealed to their account. None with
    no signed-in account, when they are too long to keep whole (never cut short), or (G167 review 2) when no rule was assessed:
    an empty list kept for a teacher would read as nothing found."""
    if result.get("assessed_here") == []:
        return None
    if not isinstance(user, dict) or not user.get("user_id") or user.get("sign_in_off"):
        return None
    body = {"verse": result["verse"], "made_on": _ci._today(), "scope_version": result.get("scope_version"),
            "findings": [{k: f.get(k) for k in FIELDS} for f in result.get("findings") or []]}
    if len(json.dumps(body)) > MOST_SEALED:
        return None
    return {**body, "seal": _seal(body, user["user_id"]), "consent_said": CONSENT}


def keep(user: dict, result: Any, consent: Any) -> Dict[str, Any]:
    if consent is not True:
        raise _ci.Refusal(422, NEEDS_CONSENT)
    if not isinstance(result, dict) or not isinstance(result.get("seal"), str) \
            or not hmac.compare_digest(result["seal"].encode("utf-8"), _seal(result, user["user_id"]).encode("utf-8")):
        raise _ci.Refusal(422, NOT_OURS)
    _ci._opted_in(user, "the findings you keep for your teacher")

    def run(d):
        c = _ci._circle_of_learner(d, user)
        if c is None:
            raise _ci.Refusal(404, _ci.NO_CIRCLE)
        mine = [x for x in d[PART] if _ci._same(x, user, "learner", "learner_id")]
        same = next((x for x in mine if x.get("seal") == result["seal"]), None)
        if same is not None:                                   # the same answer kept twice is the one kept
            return _shown(same, to_learner=True)
        if len(mine) >= MOST_KEPT:
            raise _ci.Refusal(409, FULL)
        x = {"id": _ci._new_id("sc"), "circle": c["id"], "learner": user["username"], "learner_id": user["user_id"],
             "verse": result["verse"], "made_on": result["made_on"], "scope_version": result["scope_version"],
             "findings": result["findings"], "seal": result["seal"], "consented_on": _ci._today(), "looked": None}
        d[PART].append(x)
        return _shown(x, to_learner=True)
    return _ci._change(run)


def remove(user: dict, xid: str) -> Dict[str, Any]:
    def run(d):
        x = next((x for x in d[PART] if x.get("id") == str(xid) and _ci._same(x, user, "learner", "learner_id")), None)
        if x is None:
            raise _ci.Refusal(404, _ci.NOT_FOUND)
        d[PART].remove(x)
        return {"removed": x["id"]}
    return _ci._change(run)


def _theirs_to_see(d: Dict[str, Any], user: dict) -> List[Dict[str, Any]]:
    """The kept results of the educator's own open circles, whose learner is still in the circle, whose opt-in stands,
    and whom this teacher may reach (FU-2908)."""
    out = []
    circles = {c["id"]: c for c in _ci.circles_of_educator(d, user)}
    for x in d[PART]:
        c = circles.get(x.get("circle"))
        if c is None or not any(_ci._same(l, {"username": x.get("learner"), "user_id": x.get("learner_id")})
                                for l in c.get("learners") or []):
            continue
        if _ci._not_withdrawn(str(x.get("learner"))) and _ci.reaches(user, x.get("learner"), x.get("learner_id")):
            out.append(x)
    return out


def spot_check(user: dict, xid: str, says: Any, words: Any) -> Dict[str, Any]:
    """The teacher's own look at one kept result; written again, it replaces what they wrote before."""
    why = _ci._a_tester(user)
    if why:
        raise _ci.Refusal(403, why)
    text = words.strip() if isinstance(words, str) else ""
    if not isinstance(says, str) or says not in AGREES or not text or len(text) > _ci.NOTE_CAP:
        raise _ci.Refusal(422, REVIEW_SAID)
    _ci._no_arabic(text)

    def run(d):
        x = next((x for x in _theirs_to_see(d, user) if x.get("id") == str(xid)), None)
        if x is None:
            raise _ci.Refusal(404, _ci.NOT_FOUND)
        x["looked"] = {"by": user["username"], "by_id": user["user_id"], "on": _ci._today(), "says": says, "words": text}
        return _shown(x, to_learner=False)
    return _ci._change(run)


def _shown(x: Dict[str, Any], to_learner: bool) -> Dict[str, Any]:
    from agentic_core.religious_domain.recitation_scoring import scope as _scope
    from agentic_core.religious_domain.recitation_scoring import calibration as _cal
    looked = x.get("looked")
    #  G167 review 2 - asked again on every reading: a finding kept while its rule was (or was not yet) calibrated is shown only
    #  while the rule is, and the sentence says what is not shown was not assessed
    now = [r for r in _scope.RULES if _cal.is_calibrated(r)]
    return {"id": x["id"], "verse": x["verse"], "made_on": x["made_on"], "kept_on": x["consented_on"],
            **({} if to_learner else {"learner": x["learner"]}),
            "findings": [{**f, "label": (_scope.RULES.get(f.get("rule")) or {}).get("label", "a rule of an earlier scope")}
                         for f in x["findings"] if f.get("rule") in now and f.get("calibrated") is True],
            "assessed_said": KEPT_ASSESSED if now else KEPT_NOT_ASSESSED,
            "spot_check": None if looked is None else {"teacher": looked["by"], "on": looked["on"],
                                                       "says": AGREES[looked["says"]], "words": looked["words"]},
            "said": NOT_LOOKED if looked is None else f"Looked at by {looked['by']} on {looked['on']}."}


def view(user: dict, cid: Optional[str] = None) -> Dict[str, Any]:
    """The learner's own kept results, or the results kept for the educator in their own circles (one named, or all)."""
    from agentic_core.religious_domain.recitation_scoring import calibration as _cal, scope as _scope
    d = _ci._read()
    if _ci.circles_of_educator(d, user):
        if cid is not None and _ci._circle_of_educator(d, user, cid) is None:
            raise _ci.Refusal(404, _ci.NOT_FOUND)
        got = [_shown(x, False) for x in _theirs_to_see(d, user) if cid is None or x.get("circle") == str(cid)]
        role = "educator"
    else:
        got = [_shown(x, True) for x in d[PART] if _ci._same(x, user, "learner", "learner_id")]
        if not got and _ci._circle_of_learner(d, user) is None:
            raise _ci.Refusal(404, _ci.NO_CIRCLE)
        role = "learner"
    return {"as": role, "kept_results": got, "says": AGREES, "basis": NOT_A_GATE,
            "ai_label": _label.block([r for r in _scope.RULES if _cal.is_calibrated(r)])}
