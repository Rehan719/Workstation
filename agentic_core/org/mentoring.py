"""MENTORING INSIDE AN ENTITY: BOTH PARTIES OPT IN, EXPERTISE DECLARED NOT VERIFIED, THE MENTEE OWNS THE PLAN AND
CHOOSES WHAT THE MENTOR SEES, FEEDBACK IN WORDS ONLY, AND THE CHILDREN'S SAFEGUARDS KEPT (W2210, merged round G28 (R06);
P9.10 clause 2; the Owner's rulings MQ18 of 4 Dec and E3 of 11 Dec, confirmed 12 Dec: the Owner is the named
safeguarding lead).

Served by agentic_core/api/org.py (/api/v1/org/{vsb_id}/mentoring...) behind the organisation's channels' gate
(agentic_core/api/comms.py _gate: sign-in off 423, A CHILD'S ACCOUNT 403, a caller who is not a member of the entity now
answered exactly as for an id that names nothing, the hold H44).

    offer   a member offers to mentor, with expertise in their own words, shown "declared, not verified"; one open offer
            per person; withdrawn by its maker, kept.
    pair    a member asks an offer's maker (the mentee's opt-in); the mentor accepts (the mentor's opt-in): only then is
            the pair active. Either party ends it by their own act; nothing is deleted.
    items   the mentee's plan and notes, the mentee's own: written by the mentee only, each shown to the mentor only
            while the mentee shares it, and removed by the mentee (the item kept, its words taken out, "removed by the
            mentee").
    feedback  the mentor's words only, while the pair is active: no score, rating, grade, rank or points (a field of
            the kind is refused by the route's model, and a bare number or "n/10" by FEEDBACK_WORDS_ONLY).
WHO READS A PAIR: its mentee (everything) and its mentor (the items the mentee shares, and the feedback); nobody else,
the entity's owner and an administrator included - answered as for an id that names nothing. Progress belongs to the
person (MQ18).

THE CHILDREN'S SAFEGUARDS (the platform's rules, as agentic_core/live/rooms.py and child mode keep them):
  * a child is never alone with one adult in an unrecorded space: a child's account never reaches this module (the gate
    answers 403), and a pair, an offer or a request naming a child's account is refused here as well (SAFEGUARD);
  * mentoring opens NO room of its own: a pair that meets live meets in an organisation meeting, on the live core whose
    safeguard refuses a child any room while no recording is approved, behind the live sessions' hold (H15);
  * a child's "tell someone" path reaches the safeguarding lead, the Owner (agentic_core/auth/child_accounts.py
    SAFEGUARDING_LEAD and tell); every answer here names the lead (safeguarding());
  * THE AI IS NEVER THE ADULT, THE MENTOR OR THE DECIDER: an AI caller (meetings.is_ai) offers, asks, accepts, ends,
    writes and gives feedback nothing (AI_NEVER).

THE STORE: org/{vsb_id}/mentoring.json (_path), read whole and written whole under its lock (store_lock). Its retention
entry is docs/RETENTION_REGISTER.json's; the erasure is the hook table's row "org_g28" (agentic_core/auth/erase_person.py
HOOKS; agentic_core/org/__init__.py erase_hook_g28): the person's account id taken out of every offer and pair and the
words they wrote blanked; nothing is deleted. No body here is logged (ids and an event's kind only).
"""
from __future__ import annotations

import logging
import pathlib
import re
import time
import uuid
from typing import Any, Dict, List, Optional

_log = logging.getLogger("agentic_core.org.mentoring")

DECLARED = "declared, not verified"
EXPERTISE_CAP = 400
ITEM_CAP = 4000
FEEDBACK_CAP = 4000
ITEMS_CAP = 200
ITEM_KINDS = ("plan", "note")
STATES = ("asked", "active", "ended")
ERASED = "an erased account"
REMOVED = "removed by the mentee"
SAFEGUARD = ("Mentoring never pairs a child: a child is never alone with one adult in an unrecorded space, and no "
             "recording is approved. Nothing was written.")
AI_NEVER = ("An AI is never a mentor, a mentee, the adult in a pairing or the one who decides: only a person offers, "
            "asks, accepts, ends, writes or gives feedback here. Nothing was written.")
FEEDBACK_WORDS_ONLY = ("Feedback is in words only: no score, rating, grade, rank or points. Nothing was written.")
SAFEGUARDING_SAID = ("If anything in mentoring worries you, tell the safeguarding lead ({lead}). A child's \"tell "
                     "someone\" message is kept for the safeguarding lead, who can read it.")
#  G162's review: while no lead is known nobody can read a concern, and an adult is told so as a child is
SAFEGUARDING_NOBODY = ("{danger} No safeguarding lead is known here yet, so nobody here can read a concern. A child's \"tell "
                       "someone\" message is kept, but nobody here can read it yet.")
MEETS = ("Mentoring opens no room of its own: a pair that meets live meets in an organisation meeting, whose live room "
         "keeps the children's safeguard and is held (H15).")
_ID = re.compile(r"^(mo|mp|mi)-[0-9a-f]{12}$")
#  a bare mark: "8", "8.5", "8/10", "80%", "4 stars", "A+", "B-" (the whole feedback, nothing else said)
_MARK = re.compile(r"^\s*(?:\d+(?:\.\d+)?\s*(?:/\s*\d+|%|\s*stars?|\s*points?)?|[A-F][+-]?)\s*[.!]?\s*$", re.I)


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
    return pathlib.Path(data_path("org", vsb_id, "mentoring.json"))


def _new() -> Dict[str, Any]:
    return {"offers": [], "pairs": []}


def _read(vsb_id: str) -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        doc = read_json_strict(_path(vsb_id), _new, expect=dict)
    except StoreUnavailable as e:
        raise Refused(503, f"{e}. Nothing was written.") from None
    if not isinstance(doc.get("offers"), list) or not isinstance(doc.get("pairs"), list):
        raise Refused(503, "mentoring.json could not be read whole. Nothing was written.")
    return doc


def _write(vsb_id: str, doc: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    try:
        _path(vsb_id).parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(_path(vsb_id), doc)
    except Exception as e:                              # noqa: BLE001 - said, never silent
        raise Refused(503, f"mentoring.json could not be written ({type(e).__name__}); nothing was changed.") from None


def _lock(vsb_id: str):
    from agentic_core.config import store_lock
    return store_lock(_path(vsb_id))


def safeguarding() -> Dict[str, Any]:
    """The safeguarding lead, read from its one source (agentic_core/auth/child_accounts.py SAFEGUARDING_LEAD)."""
    from agentic_core.auth import child_accounts as ca
    if not ca.can_be_read():
        from agentic_core.api.care import RISK_URGENT
        return {"lead": "not known yet", "said": SAFEGUARDING_NOBODY.format(danger=RISK_URGENT)}
    lead = ca.SAFEGUARDING_LEAD
    return {"lead": lead, "said": SAFEGUARDING_SAID.format(lead=lead)}


def safeguard_refused() -> str:
    """G28 review 1 - the refusal of a pairing with a child names the safeguarding lead too, read from its one source
    at the refusal (every answer of mentoring names the lead, a refusal included)."""
    return f"{SAFEGUARD} {safeguarding()['said']}"


# ── who is who ──────────────────────────────────────────────────────────────────────────────────────────────────────
def _account(account_id: Optional[str]) -> Optional[Dict[str, Any]]:
    """The stored account of an id (to read whether it is a child's or an AI's), or None."""
    from agentic_core.auth import core
    try:
        users = core._load_users_strict()            # read whole: an unreadable store is refused, never read as empty
    except Exception as e:                              # noqa: BLE001 - said, never silent
        raise Refused(503, f"the accounts could not be read whole ({type(e).__name__}). Nothing was written.") from None
    return next((u for u in (users or {}).values() if isinstance(u, dict) and str(u.get("user_id")) == account_id),
                None)


def _person_check(user: Any, other: Optional[str] = None) -> None:
    """The caller is a person, not an AI, and neither they nor the other party is a child; else refused, said."""
    from agentic_core.auth import core
    from agentic_core.org.meetings import is_ai
    if is_ai(user):
        raise Refused(403, AI_NEVER)
    if core.is_child_account(user):
        raise Refused(403, safeguard_refused())
    if other is not None:
        acct = _account(other)
        if acct is None:
            raise NotYours()
        if core.is_child_account(acct):
            raise Refused(403, safeguard_refused())
        if is_ai(acct):
            raise Refused(403, AI_NEVER)


def _offer_shown(o: Dict[str, Any], here, me: str) -> Dict[str, Any]:
    return {"offer_id": o["offer_id"], "mentor_label": here.label(o.get("by")), "expertise": o.get("expertise"),
            "expertise_is": DECLARED, "state": o.get("state"), "yours": o.get("by") == me,
            #  G28 review 1 - an offer's answer (made, withdrawn, listed) names the safeguarding lead as every answer does
            "safeguarding": safeguarding()}


def pair_shown(p: Dict[str, Any], here, me: str) -> Dict[str, Any]:
    """A pair as one of its two parties sees it: the mentee everything; the mentor the shared items and feedback."""
    mentee = p.get("mentee") == me
    items = [{"item_id": i["item_id"], "kind": i.get("kind"), "text": None if i.get("removed") else i.get("text"),
              "removed": REMOVED if i.get("removed") else None, "shared": bool(i.get("shared")), "at": i.get("at")}
             for i in p.get("items") or [] if isinstance(i, dict) and (mentee or (i.get("shared")
                                                                                   and not i.get("removed")))]
    return {"pair_id": p["pair_id"], "you_are": "mentee" if mentee else "mentor", "state": p.get("state"),
            "mentor_label": here.label(p.get("mentor")), "mentee_label": here.label(p.get("mentee")),
            "expertise": p.get("expertise"), "expertise_is": DECLARED,
            "opted_in": {"mentee": bool(p.get("mentee_at")), "mentor": bool(p.get("mentor_at"))},
            "ended": p.get("ended_by_role"), "items": items,
            "feedback": [{"words": f.get("words"), "at": f.get("at")} for f in p.get("feedback") or []
                         if isinstance(f, dict)],
            "what_the_mentor_sees": "only the items the mentee shares, and the mentor's own feedback",
            "meets": MEETS, "safeguarding": safeguarding()}


def _find_pair(doc: Dict[str, Any], pair_id: str, me: str) -> Dict[str, Any]:
    if not isinstance(pair_id, str) or not _ID.match(pair_id) or not pair_id.startswith("mp-"):
        raise NotYours()
    p = next((x for x in doc["pairs"] if isinstance(x, dict) and x.get("pair_id") == pair_id), None)
    if p is None or me not in (p.get("mentor"), p.get("mentee")):
        raise NotYours()
    return p


# ── reads ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def overview(vsb_id: str, me: str, here) -> Dict[str, Any]:
    """The entity's open offers (each mentor's declared expertise), and the caller's own pairs."""
    if me not in here.ids:
        raise NotYours()
    doc = _read(vsb_id)
    return {"offers": [_offer_shown(o, here, me) for o in doc["offers"] if isinstance(o, dict)
                       and o.get("state") == "open" and (o.get("by") in here.ids)],
            "pairs": [pair_shown(p, here, me) for p in doc["pairs"] if isinstance(p, dict)
                      and me in (p.get("mentor"), p.get("mentee"))],
            "expertise_is": DECLARED, "meets": MEETS, "safeguarding": safeguarding(),
            "who_reads": ("A pair is read by its mentor and its mentee only: the mentee chooses what the mentor sees; "
                          "nobody else, the entity's owner included, reads it.")}


def read_pair(vsb_id: str, pair_id: str, me: str, here) -> Dict[str, Any]:
    if me not in here.ids:
        raise NotYours()
    return pair_shown(_find_pair(_read(vsb_id), pair_id, me), here, me)


# ── the acts ────────────────────────────────────────────────────────────────────────────────────────────────────────
def offer(vsb_id: str, me: str, here, user: Any, expertise: str) -> Dict[str, Any]:
    if me not in here.ids:
        raise NotYours()
    _person_check(user)
    expertise = " ".join(str(expertise or "").split())
    if not expertise or len(expertise) > EXPERTISE_CAP:
        raise Refused(422, f"expertise is 1 to {EXPERTISE_CAP} characters, in your own words; nothing was written")
    with _lock(vsb_id):
        doc = _read(vsb_id)
        if any(isinstance(o, dict) and o.get("by") == me and o.get("state") == "open" for o in doc["offers"]):
            raise Refused(409, "You already offer to mentor here; withdraw that offer first. Nothing was written.")
        o = {"offer_id": f"mo-{uuid.uuid4().hex[:12]}", "by": me, "expertise": expertise, "state": "open",
             "at": _now()}
        doc["offers"].append(o)
        _write(vsb_id, doc)
    _log.info("org mentoring: offer made %s/%s", vsb_id, o["offer_id"])
    return _offer_shown(o, here, me)


def withdraw_offer(vsb_id: str, offer_id: str, me: str, here) -> Dict[str, Any]:
    if me not in here.ids or not isinstance(offer_id, str) or not _ID.match(offer_id):
        raise NotYours()
    with _lock(vsb_id):
        doc = _read(vsb_id)
        o = next((x for x in doc["offers"] if isinstance(x, dict) and x.get("offer_id") == offer_id
                  and x.get("by") == me), None)
        if o is None:
            raise NotYours()
        if o.get("state") == "open":
            o.update({"state": "withdrawn", "withdrawn_at": _now()})
            _write(vsb_id, doc)
    return _offer_shown(o, here, me)


def ask(vsb_id: str, offer_id: str, me: str, here, user: Any) -> Dict[str, Any]:
    """The mentee's opt-in: a request to an open offer's maker. The pair is active only once the mentor accepts."""
    if me not in here.ids or not isinstance(offer_id, str) or not _ID.match(offer_id):
        raise NotYours()
    with _lock(vsb_id):
        doc = _read(vsb_id)
        o = next((x for x in doc["offers"] if isinstance(x, dict) and x.get("offer_id") == offer_id
                  and x.get("state") == "open" and x.get("by") in here.ids), None)
        if o is None:
            raise NotYours()
        if o["by"] == me:
            raise Refused(409, "Nobody mentors themselves. Nothing was written.")
        _person_check(user, o["by"])
        if any(isinstance(p, dict) and p.get("mentor") == o["by"] and p.get("mentee") == me
               and p.get("state") in ("asked", "active") for p in doc["pairs"]):
            raise Refused(409, "You already asked this mentor; that pairing is open. Nothing was written.")
        p = {"pair_id": f"mp-{uuid.uuid4().hex[:12]}", "offer_id": offer_id, "mentor": o["by"], "mentee": me,
             "expertise": o.get("expertise"), "state": "asked", "mentee_at": _now(), "mentor_at": None,
             "items": [], "feedback": [], "ended_by_role": None}
        doc["pairs"].append(p)
        _write(vsb_id, doc)
    _log.info("org mentoring: asked %s/%s", vsb_id, p["pair_id"])
    return pair_shown(p, here, me)


def _act(vsb_id: str, pair_id: str, me: str, here, user: Any, fn, takes_new: bool = True) -> Dict[str, Any]:
    """One act on a pair, by one of its parties. An act that takes something new (accept, write, share, feedback)
    needs the other party a member now and a person who is not a child; an act that only takes something away (end,
    unshare, remove) is the caller's own at any time - review 2 of G28: a mentee whose mentor left the entity still
    ends the pairing and takes back or removes their own plan and notes."""
    if me not in here.ids:
        raise NotYours()
    with _lock(vsb_id):
        doc = _read(vsb_id)
        p = _find_pair(doc, pair_id, me)
        other = p["mentee"] if p.get("mentor") == me else p["mentor"]
        if takes_new and other not in here.ids and p.get("state") != "ended":
            raise Refused(409, "The other party is no longer a member of this entity, so this pairing takes nothing "
                               "new. Nothing was written.")
        _person_check(user, other if takes_new and p.get("state") != "ended" else None)
        out = fn(p)
        _write(vsb_id, doc)
    return out if out is not None else pair_shown(p, here, me)


def accept(vsb_id: str, pair_id: str, me: str, here, user: Any) -> Dict[str, Any]:
    def go(p):
        if p.get("mentor") != me:
            raise Refused(409, "Only the mentor accepts a request. Nothing was written.")
        if p.get("state") != "asked":
            raise Refused(409, f"This pairing is {p.get('state')}; nothing was written.")
        p.update({"state": "active", "mentor_at": _now()})
    return _act(vsb_id, pair_id, me, here, user, go)


def end(vsb_id: str, pair_id: str, me: str, here, user: Any) -> Dict[str, Any]:
    def go(p):
        if p.get("state") == "ended":
            raise Refused(409, "This pairing has ended already; nothing was written.")
        p.update({"state": "ended", "ended_at": _now(),
                  "ended_by_role": "ended by the mentee" if p.get("mentee") == me else "ended by the mentor"})
    return _act(vsb_id, pair_id, me, here, user, go, takes_new=False)


def write_item(vsb_id: str, pair_id: str, me: str, here, user: Any, kind: str, text: str,
               shared: bool) -> Dict[str, Any]:
    def go(p):
        if p.get("mentee") != me:
            raise Refused(409, "The plan and notes are the mentee's: only the mentee writes them. Nothing was written.")
        if p.get("state") != "active":
            raise Refused(409, "Both parties must have opted in (the mentor accepts) before a plan is kept; nothing "
                               "was written.")
        if kind not in ITEM_KINDS:
            raise Refused(422, f"kind is one of {', '.join(ITEM_KINDS)}; nothing was written")
        body = str(text or "")
        if not body.strip() or len(body) > ITEM_CAP:
            raise Refused(422, f"an item is 1 to {ITEM_CAP} characters; nothing was written")
        if len(p.get("items") or []) >= ITEMS_CAP:
            raise Refused(409, f"a pairing keeps at most {ITEMS_CAP} items; nothing was written")
        p.setdefault("items", []).append({"item_id": f"mi-{uuid.uuid4().hex[:12]}", "kind": kind, "text": body,
                                          "shared": bool(shared), "removed": False, "at": _now()})
    return _act(vsb_id, pair_id, me, here, user, go)


def _item(p: Dict[str, Any], item_id: str) -> Dict[str, Any]:
    i = next((x for x in p.get("items") or [] if isinstance(x, dict) and x.get("item_id") == item_id), None)
    if i is None:
        raise NotYours()
    return i


def share_item(vsb_id: str, pair_id: str, item_id: str, me: str, here, user: Any, shared: bool) -> Dict[str, Any]:
    """The mentee chooses what the mentor sees: an item shared, or taken back (the mentor stops seeing it at once)."""
    def go(p):
        if p.get("mentee") != me:
            raise NotYours()
        i = _item(p, item_id)
        if i.get("removed"):
            raise Refused(409, "That item was removed; nothing was written.")
        i["shared"] = bool(shared)
    return _act(vsb_id, pair_id, me, here, user, go, takes_new=bool(shared))


def remove_item(vsb_id: str, pair_id: str, item_id: str, me: str, here, user: Any) -> Dict[str, Any]:
    """The mentee removes an item: its words taken out, the item kept as "removed by the mentee" (nothing deleted)."""
    def go(p):
        if p.get("mentee") != me:
            raise NotYours()
        i = _item(p, item_id)
        i.update({"text": None, "removed": True, "shared": False, "removed_at": _now()})
    return _act(vsb_id, pair_id, me, here, user, go, takes_new=False)


def feedback(vsb_id: str, pair_id: str, me: str, here, user: Any, words: str) -> Dict[str, Any]:
    def go(p):
        if p.get("mentor") != me:
            raise Refused(409, "Feedback is the mentor's: only the mentor gives it. Nothing was written.")
        if p.get("state") != "active":
            raise Refused(409, f"This pairing is {p.get('state')}; feedback is given while it is active. Nothing was "
                               "written.")
        body = str(words or "")
        if not body.strip() or len(body) > FEEDBACK_CAP:
            raise Refused(422, f"feedback is 1 to {FEEDBACK_CAP} characters of words; nothing was written")
        if _MARK.match(body):
            raise Refused(422, FEEDBACK_WORDS_ONLY)
        p.setdefault("feedback", []).append({"by": me, "words": body, "at": _now()})
    return _act(vsb_id, pair_id, me, here, user, go)


# ── the erasure ─────────────────────────────────────────────────────────────────────────────────────────────────────
def erase(account_id: str) -> int:
    """The person's account id taken out of every offer and pair, and the words they wrote (expertise, items,
    feedback) blanked; the records kept. How many places changed."""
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
            for o in doc["offers"]:
                if isinstance(o, dict) and o.get("by") == account_id:
                    o.update({"by": ERASED, "expertise": "[erased]", "state": "withdrawn"})
                    k += 1
            for p in doc["pairs"]:
                if not isinstance(p, dict):
                    continue
                if p.get("mentee") == account_id:
                    p["mentee"] = ERASED
                    for i in p.get("items") or []:
                        if isinstance(i, dict):
                            i.update({"text": None, "removed": True, "shared": False})
                    k += 1
                if p.get("mentor") == account_id:
                    p["mentor"] = ERASED
                    p["expertise"] = "[erased]"
                    k += 1
                for f in p.get("feedback") or []:
                    if isinstance(f, dict) and f.get("by") == account_id:
                        f.update({"by": ERASED, "words": "[erased]"})
                        k += 1
                if k and p.get("state") != "ended" and ERASED in (p.get("mentor"), p.get("mentee")):
                    p.update({"state": "ended", "ended_by_role": "ended: a party's account was erased"})
            if k:
                _write(vid, doc)
            n += k
    return n
