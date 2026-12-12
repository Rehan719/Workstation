"""CHALLENGES INSIDE AN ENTITY: STATED CRITERIA, ARTEFACTS BY ID, JUDGED BY NAMED PEOPLE IN THEIR OWN WORDS, TEAM
MILESTONES AS COUNTS AT OR ABOVE THE MINIMUM GROUP, AND NOBODY RANKED (W2210, merged round G28 (R06); P9.10 clause 3).

Served by agentic_core/api/org.py (/api/v1/org/{vsb_id}/challenges...) behind the organisation's channels' gate
(agentic_core/api/comms.py _gate: sign-in off 423, a child's account 403, a caller who is not a member of the entity
now answered exactly as for an id that names nothing, the hold H44). Every member of the entity reads its challenges.

    challenge  {challenge_id, title, criteria (stated, in words), judges (the account ids of people in the seats the
               maker named: never an AI seat, never the maker alone), created_by, state open|closed}
    links      artefacts linked by id (a knowledge record, a channel): shown to a reader only where their own
               permission opens the target, else "a link you cannot open".
    judgements a named judge's own words on the challenge; no score, rating, grade, rank or points (the route's model
               refuses such a field; a bare mark is refused here, mentoring.FEEDBACK_WORDS_ONLY's rule).
    milestones a member says their team reached a milestone (their own act, once each); shown only as a count per team
               and milestone, and only where it is at or above MIN_GROUP people ("fewer than 5" otherwise): no person
               is named, nobody and no team is ranked, and no total orders them.

THE STORE: org/{vsb_id}/challenges.json (_path), read whole and written whole under its lock. Its retention entry is
docs/RETENTION_REGISTER.json's; the erasure is the hook table's row "org_g28": the person's account id taken out and
the words they wrote blanked; nothing is deleted.
"""
from __future__ import annotations

import logging
import pathlib
import re
import time
import uuid
from typing import Any, Dict, List

_log = logging.getLogger("agentic_core.org.challenges")

MIN_GROUP = 5
TITLE_CAP = 120
CRITERION_CAP = 400
CRITERIA_CAP = 10
JUDGES_CAP = 10
WORDS_CAP = 4000
LINKS_CAP = 20
TEAM_CAP = 60
LINK_KINDS = ("knowledge", "channel")
ERASED = "an erased account"
FEWER = f"fewer than {MIN_GROUP}"
NO_RANKING = ("Nobody is ranked: judges write in their own words, and team milestones are counts shown only at or "
              f"above {MIN_GROUP} people, with no total that orders anyone.")
NOT_A_JUDGE = "Only a judge this challenge names writes a judgement. Nothing was written."
LINK_CLOSED = "a link you cannot open"
_ID = re.compile(r"^cg-[0-9a-f]{12}$")
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._-]{0,59}$")


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


class NotYours(Refused):
    def __init__(self):
        super().__init__(404, "")


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _path(vsb_id: str) -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path("org", vsb_id, "challenges.json"))


def _new() -> Dict[str, Any]:
    return {"challenges": []}


def _read(vsb_id: str) -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        doc = read_json_strict(_path(vsb_id), _new, expect=dict)
    except StoreUnavailable as e:
        raise Refused(503, f"{e}. Nothing was written.") from None
    if not isinstance(doc.get("challenges"), list):
        raise Refused(503, "challenges.json could not be read whole. Nothing was written.")
    return doc


def _write(vsb_id: str, doc: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    try:
        _path(vsb_id).parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(_path(vsb_id), doc)
    except Exception as e:                              # noqa: BLE001 - said, never silent
        raise Refused(503, f"challenges.json could not be written ({type(e).__name__}); nothing was changed.") from None


def _lock(vsb_id: str):
    from agentic_core.config import store_lock
    return store_lock(_path(vsb_id))


def _person(user: Any) -> None:
    from agentic_core.org.meetings import is_ai
    from agentic_core.org.mentoring import AI_NEVER
    if is_ai(user):
        raise Refused(403, AI_NEVER.replace("a mentor, a mentee, the adult in a pairing", "a judge"))


def _judge_check(account_id: str) -> None:
    """G28 review 1 - a judge is an adult person: a seat held by a child's account or by an AI is refused as a judge
    (mentoring's SAFEGUARD and AI_NEVER rules: a child never reaches a challenge, and no AI decides one)."""
    from agentic_core.auth import core
    from agentic_core.org.meetings import is_ai
    from agentic_core.org.mentoring import AI_NEVER, _account, safeguarding
    try:
        acct = _account(account_id)
    except Exception as e:                              # noqa: BLE001 - said, never read as "not a child"
        raise Refused(503, str(getattr(e, "detail", "") or "the accounts could not be read whole. Nothing was "
                                                             "written.")) from None
    if acct is None:
        return
    if core.is_child_account(acct):
        raise Refused(403, "A challenge never names a child's account as a judge: a child never reaches a challenge. "
                           f"Nothing was written. {safeguarding()['said']}")
    if is_ai(acct):
        raise Refused(403, AI_NEVER.replace("a mentor, a mentee, the adult in a pairing", "a judge"))


def _link_shown(link: Dict[str, Any], vsb_id: str, me: str, here) -> Dict[str, Any]:
    kind, target = link.get("kind"), str(link.get("id") or "")
    try:
        if kind == "knowledge":
            from agentic_core.org import knowledge
            r = knowledge.find(vsb_id, target, me, here)
            return {"kind": kind, "id": target, "opens": True, "title": r.get("title")}
        if kind == "channel":
            from agentic_core.org import comms
            c = comms.find_channel(vsb_id, target, me, here)
            return {"kind": kind, "id": target, "opens": True, "title": c.get("title") or c.get("kind")}
    except Exception:                                   # noqa: BLE001 - any refusal reads as a link that does not open
        pass
    return {"kind": kind, "id": None, "opens": False, "title": LINK_CLOSED}


def milestone_counts(c: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Each team's milestones as counts of people, said only at or above MIN_GROUP; sorted by name, never by count."""
    seen: Dict[tuple, int] = {}
    for m in c.get("milestones") or []:
        if isinstance(m, dict):
            k = (str(m.get("team")), str(m.get("milestone")))
            seen[k] = seen.get(k, 0) + 1
    return [{"team": t, "milestone": ms, "people": n if n >= MIN_GROUP else FEWER}
            for (t, ms), n in sorted(seen.items())]


def shown(c: Dict[str, Any], vsb_id: str, me: str, here) -> Dict[str, Any]:
    return {"challenge_id": c["challenge_id"], "title": c.get("title"), "criteria": list(c.get("criteria") or []),
            "judges": sorted(here.label(a) for a in c.get("judges") or []), "you_judge": me in (c.get("judges") or []),
            "made_by": here.label(c.get("created_by")), "state": c.get("state"),
            "links": [_link_shown(x, vsb_id, me, here) for x in c.get("links") or [] if isinstance(x, dict)],
            "judgements": [{"judge": here.label(j.get("by")), "words": j.get("words"), "at": j.get("at")}
                           for j in c.get("judgements") or [] if isinstance(j, dict)],
            "milestones": milestone_counts(c), "min_group": MIN_GROUP, "ranking": NO_RANKING}


def _find(doc: Dict[str, Any], challenge_id: str) -> Dict[str, Any]:
    if not isinstance(challenge_id, str) or not _ID.match(challenge_id):
        raise NotYours()
    c = next((x for x in doc["challenges"] if isinstance(x, dict) and x.get("challenge_id") == challenge_id), None)
    if c is None:
        raise NotYours()
    return c


def all_of(vsb_id: str, me: str, here) -> List[Dict[str, Any]]:
    if me not in here.ids:
        raise NotYours()
    return [shown(c, vsb_id, me, here) for c in _read(vsb_id)["challenges"] if isinstance(c, dict)]


def read(vsb_id: str, challenge_id: str, me: str, here) -> Dict[str, Any]:
    if me not in here.ids:
        raise NotYours()
    return shown(_find(_read(vsb_id), challenge_id), vsb_id, me, here)


def create(vsb_id: str, me: str, here, user: Any, title: str, criteria: List[str],
           judge_seats: List[str]) -> Dict[str, Any]:
    if me not in here.ids:
        raise NotYours()
    _person(user)
    title = " ".join(str(title or "").split())
    if not title or len(title) > TITLE_CAP:
        raise Refused(422, f"a title is 1 to {TITLE_CAP} characters; nothing was written")
    crit = [" ".join(str(x or "").split()) for x in criteria or []]
    if not crit or len(crit) > CRITERIA_CAP or any(not x or len(x) > CRITERION_CAP for x in crit):
        raise Refused(422, f"a challenge states 1 to {CRITERIA_CAP} criteria in words, each 1 to {CRITERION_CAP} "
                           "characters; nothing was written")
    judges: List[str] = []
    for seat in judge_seats or []:
        aid = here.account_for_seat(str(seat))
        if not aid:
            raise Refused(422, f"'{seat}' names no person in this entity now (a seat held by an appointed person, or "
                               "\"owner\"): a judge is a person, never an AI; nothing was written")
        _judge_check(aid)
        if aid not in judges:
            judges.append(aid)
    if not judges or len(judges) > JUDGES_CAP:
        raise Refused(422, f"a challenge names 1 to {JUDGES_CAP} judges by seat; nothing was written")
    c = {"challenge_id": f"cg-{uuid.uuid4().hex[:12]}", "title": title, "criteria": crit, "judges": judges,
         "created_by": me, "created_at": _now(), "state": "open", "links": [], "judgements": [], "milestones": []}
    with _lock(vsb_id):
        doc = _read(vsb_id)
        doc["challenges"].append(c)
        _write(vsb_id, doc)
    _log.info("org challenges: made %s/%s", vsb_id, c["challenge_id"])
    return shown(c, vsb_id, me, here)


def _act(vsb_id: str, challenge_id: str, me: str, here, user: Any, fn) -> Dict[str, Any]:
    if me not in here.ids:
        raise NotYours()
    _person(user)
    with _lock(vsb_id):
        doc = _read(vsb_id)
        c = _find(doc, challenge_id)
        fn(c)
        _write(vsb_id, doc)
    return shown(c, vsb_id, me, here)


def link(vsb_id: str, challenge_id: str, me: str, here, user: Any, kind: str, target: str) -> Dict[str, Any]:
    def go(c):
        if kind not in LINK_KINDS or not isinstance(target, str) or not (0 < len(target) <= 120):
            raise Refused(422, f"a link is {{kind, id}} with kind one of {', '.join(LINK_KINDS)}; nothing was written")
        if _link_shown({"kind": kind, "id": target}, vsb_id, me, here)["opens"] is not True:
            raise Refused(422, "That id names nothing you may open here; an artefact is linked by its maker's own "
                               "access. Nothing was written.")
        if len(c.get("links") or []) >= LINKS_CAP:
            raise Refused(409, f"a challenge links at most {LINKS_CAP} artefacts; nothing was written")
        c.setdefault("links", []).append({"kind": kind, "id": target, "by": me, "at": _now()})
    return _act(vsb_id, challenge_id, me, here, user, go)


def judge(vsb_id: str, challenge_id: str, me: str, here, user: Any, words: str) -> Dict[str, Any]:
    from agentic_core.org.mentoring import _MARK, FEEDBACK_WORDS_ONLY

    def go(c):
        if me not in (c.get("judges") or []):
            raise Refused(409, NOT_A_JUDGE)
        body = str(words or "")
        if not body.strip() or len(body) > WORDS_CAP:
            raise Refused(422, f"a judgement is 1 to {WORDS_CAP} characters of words; nothing was written")
        if _MARK.match(body):
            raise Refused(422, FEEDBACK_WORDS_ONLY.replace("Feedback", "A judgement"))
        c.setdefault("judgements", []).append({"by": me, "words": body, "at": _now()})
    return _act(vsb_id, challenge_id, me, here, user, go)


def milestone(vsb_id: str, challenge_id: str, me: str, here, user: Any, team: str, name: str) -> Dict[str, Any]:
    def go(c):
        t, ms = " ".join(str(team or "").split()), " ".join(str(name or "").split())
        if not _NAME.match(t) or not _NAME.match(ms):
            raise Refused(422, "a team and a milestone are each 1 to 60 letters, digits, spaces or . _ -; nothing was "
                               "written")
        if any(isinstance(m, dict) and m.get("by") == me and m.get("team") == t and m.get("milestone") == ms
               for m in c.get("milestones") or []):
            raise Refused(409, "You already said your team reached this milestone; nothing was written.")
        if len({m.get("team") for m in c.get("milestones") or [] if isinstance(m, dict)} | {t}) > TEAM_CAP:
            raise Refused(409, f"a challenge holds at most {TEAM_CAP} teams; nothing was written")
        c.setdefault("milestones", []).append({"by": me, "team": t, "milestone": ms, "at": _now()})
    return _act(vsb_id, challenge_id, me, here, user, go)


def erase(account_id: str) -> int:
    from agentic_core.config import StoreUnavailable
    from agentic_core.org import comms
    if not account_id:
        return 0
    n = 0
    for ent in comms._entities_here():
        vid = ent.name
        if not _path(vid).exists():
            continue
        with _lock(vid):
            try:
                doc = _read(vid)
            except Refused as e:
                raise StoreUnavailable(_path(vid), e.detail) from None
            k = 0
            for c in doc["challenges"]:
                if not isinstance(c, dict):
                    continue
                if c.get("created_by") == account_id:
                    c["created_by"] = None
                    k += 1
                if account_id in (c.get("judges") or []):
                    c["judges"] = [a for a in c["judges"] if a != account_id]
                    k += 1
                for row in (c.get("judgements") or []):
                    if isinstance(row, dict) and row.get("by") == account_id:
                        row.update({"by": ERASED, "words": "[erased]"})
                        k += 1
                for row in (c.get("links") or []) + (c.get("milestones") or []):
                    if isinstance(row, dict) and row.get("by") == account_id:
                        row["by"] = ERASED
                        k += 1
            if k:
                _write(vid, doc)
            n += k
    return n
