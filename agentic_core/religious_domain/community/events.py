"""EVENTS (merged round G51: W1915, P6.7 clause 2). Not a route module: agentic_core/api/qep_community.py asks it.

P6.7 CLAUSE 2, as written: "events, online and in person, the organiser named, an RSVP, an in-person address shown only
to those who RSVP".

1. THE GATE (community.before_hold, then hold H65 here): sign-in, a child's account 403 (no child RSVPs to an event),
   a reviewer's 403, then holds.is_open("H65", u) or the Owner's dated release of H65; 423 HELD otherwise.
2. AN EVENT BELONGS TO A BOARD and has its scope: it is organised, listed, read and answered only by people who may read
   that board (community.role_in); any other is answered as for an event that does not exist (404, the same words).
3. THE ORGANISER IS NAMED: the account that organises it, by name and role, shown on every event; only the organiser
   cancels it (kept, never deleted).
4. ONLINE OR IN PERSON. An online event meets on the platform (no outside link is taken anywhere: community.words). An
   in-person event's ADDRESS is shown only to its organiser and to a person whose RSVP stands as going: never in a
   list (listing and a board's events), never in an export or a search (nothing here gives one), never to a model
   (nothing in this package imports one) and never in the moderators' case (a report names the event's id only).
5. AN RSVP is the caller's own, going or not going, changed by the caller; a cancelled event takes no RSVP; an AI
   tester's account RSVPs to nothing (G51 review 2).
6. IN PERSON ONLY ON A CIRCLE'S OR AN INSTITUTION'S BOARD (FU-2934, the Owner's standing ruling): a platform topic
   board takes online events only.
"""
from __future__ import annotations

import re
from typing import Any, Dict

from agentic_core.religious_domain import community as _c
from agentic_core.religious_domain.community import Refusal

HOLD_ID = "H65"
KIND = "community_event"
MODES = ("online", "in_person")
ADDRESS_CAP = 300
NOTE_CAP = 1000
MINUTES = (15, 600)
_WHEN = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}Z$")
HELD = ("Held: events (online and in person, the organiser named, an RSVP, an address shown only to those who RSVP) "
        "are built and held from the public until the Owner's dated release, with the privacy notice saying what an "
        "event keeps. They are open only to the Owner's review accounts (hold H65), and this account is not one of "
        "them. Nothing was read or written.")
NOT_FOUND = "No event of that id is on a board you are in, so nothing was read or changed."
ADDRESS_HELD = "shown only to the organiser and to people whose RSVP says they are going"
NO_ADDRESS = "An in-person event has an address (1 to 300 characters); an online event has none. Nothing was written."
BAD_WHEN = "An event starts at a day and time written YYYY-MM-DDTHH:MMZ, for 15 to 600 minutes. Nothing was written."
CANCELLED = "This event was cancelled by its organiser, so it takes no RSVP. Nothing was changed."
NOT_ORGANISER = "Only the event's named organiser cancels it. Nothing was changed."
ONLINE_SAID = "online, on the platform: no outside link is given"
#  FU-2934 (the Owner's standing ruling to go with the recommendation, recorded by G51 review 2, 2026-12-19): an in-person
#  event is organised only on a circle's or an institution's board, whose people are known to it; a platform topic board,
#  open to every adult, takes online events only, so no stranger learns where people meet by RSVPing
IN_PERSON_ON_TOPIC = ("An in-person event is organised only on a circle's or an institution's board, whose people are "
                      "known to it; a platform topic board, open to every adult, takes online events only. Nothing was "
                      "written.")
SCOPE = ("an event of one board's circle, institution or topic, its organiser named; an in-person address is shown only "
         "to the organiser and to people whose RSVP says they are going, never in a list")


def _released() -> bool:
    from agentic_core import holds
    try:
        return holds.released(HOLD_ID)
    except Exception:                       # noqa: BLE001 - a register not read whole releases nothing
        return False


def caller(user) -> dict:
    from agentic_core import holds
    u = _c.before_hold(user)
    if not (_released() or holds.is_open("H65", u)):
        raise Refusal(423, HELD)
    return u


def organiser_of(ref: Any) -> Any:
    """The moderation case's subject: the event's organiser by name (moderation.KINDS[KIND]['subject'])."""
    try:
        d = _c.read()
    except Refusal:
        return None
    e = next((e for e in d["events"] if e.get("id") == str(ref)), None)
    return e.get("organiser") if e and e.get("organiser") != _c.ERASED else None


def _going(d: Dict[str, Any], e: Dict[str, Any], user: dict) -> bool:
    r = next((r for r in d["rsvps"] if r.get("event") == e["id"] and _c.same(r, user, "account", "account_id")), None)
    return bool(r and r.get("going"))


def _sees_address(d: Dict[str, Any], e: Dict[str, Any], user: dict) -> bool:
    """G51 review 1: an AI tester's account never sees an address (it reached one by an RSVP: "never to a model")."""
    try:
        _c.no_ai_writer(user)               # the one reader of the AI tester's mark (community/__init__.py)
    except Refusal:
        return False
    return e.get("mode") == "in_person" and not e.get("cancelled_on") and (
        _c.same(e, user, "organiser", "organiser_id") or _going(d, e, user))


def _listed(e: Dict[str, Any], d: Dict[str, Any], user: dict) -> Dict[str, Any]:
    """An event as a list shows it: NEVER its address."""
    from agentic_core.religious_domain import moderation as _mo
    down = _mo.is_taken_down(KIND, e["id"])
    return {"id": e["id"], "board": e["board"], "title": None if down else e.get("title"),
            "starts_at": e.get("starts_at"), "minutes": e.get("minutes"), "mode": e.get("mode"),
            "organiser": e.get("organiser"), "organiser_role": e.get("organiser_role"),
            "cancelled_on": e.get("cancelled_on"), "taken_down": down,
            "going": sum(1 for r in d["rsvps"] if r.get("event") == e["id"] and r.get("going")),
            "you_going": _going(d, e, user),
            "place": ONLINE_SAID if e.get("mode") == "online" else ADDRESS_HELD,
            "report": {"kind": KIND, "ref": e["id"], "to": "/api/v1/qep/moderation/reports"}}


def _find(d: Dict[str, Any], user: dict, eid: Any) -> Dict[str, Any]:
    e = next((e for e in d["events"] if e.get("id") == str(eid)), None)
    if e is None or _c.role_in(user, e.get("board")) is None:
        raise Refusal(404, NOT_FOUND)
    return e


def listing(user: dict) -> Dict[str, Any]:
    """The events of every board the caller may read, newest first, never an address."""
    boards = {b["board"] for b in _c.boards_for(user)}
    d = _c.read()
    es = [e for e in d["events"] if e.get("board") in boards]
    es = sorted(es, key=lambda e: (str(e.get("starts_at")), e["id"]), reverse=True)[:100]
    return {"events": [_listed(e, d, user) for e in es], "legal": _c.legal(), "address": ADDRESS_HELD,
            "basis": SCOPE}


def read(user: dict, eid: str) -> Dict[str, Any]:
    d = _c.read()
    e = _find(d, user, eid)
    out = _listed(e, d, user)
    out["note"] = e.get("note")
    out["note_label"] = _c.typed(e.get("organiser_role") or "the organiser") if e.get("note") else None
    if _sees_address(d, e, user) and not out["taken_down"]:
        out["address"] = e.get("address")
        out["place"] = ("in person, at the address shown (you organise this event or your RSVP says you are going); "
                        "the address is " + _c.typed(e.get("organiser_role") or "the organiser"))
    return out


def organise(user: dict, board_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    _c.no_ai_writer(user)
    board, role = _c.board_of(user, board_id)
    t = _c.title(body.get("title"))
    when = str(body.get("starts_at") or "")
    try:
        minutes = int(body.get("minutes"))
    except (TypeError, ValueError):
        minutes = 0
    if not _WHEN.match(when) or not MINUTES[0] <= minutes <= MINUTES[1]:
        raise Refusal(422, BAD_WHEN)
    mode = body.get("mode")
    if mode not in MODES:
        raise Refusal(422, "An event is one of: " + ", ".join(MODES) + ". Nothing was written.")
    if mode == "in_person" and board.startswith("topic."):
        raise Refusal(422, IN_PERSON_ON_TOPIC)
    addr = _c.words(body.get("address"), ADDRESS_CAP, "An address", required=False, one_line=True)
    if (mode == "in_person") != bool(addr):
        raise Refusal(422, NO_ADDRESS)
    note = _c.words(body.get("note"), NOTE_CAP, "A note", required=False)
    rec = {"id": _c.new_id("ce"), "board": board, "title": t, "starts_at": when, "minutes": minutes, "mode": mode,
           "address": addr, "note": note, "organiser": user["username"], "organiser_id": str(user["user_id"]),
           "organiser_role": role, "on": _c.today(), "cancelled_on": None}
    _c.change(lambda d: d["events"].append(rec))
    return read(user, rec["id"])


def rsvp(user: dict, eid: str, going: bool) -> Dict[str, Any]:
    #  G51 reviews 1 and 2: probed, an AI tester's review account RSVPed going and was given an in-person address; an AI
    #  tester's account writes nothing here, so an address never reaches an account an AI drives
    _c.no_ai_writer(user)

    def run(d):
        e = _find(d, user, eid)
        if e.get("cancelled_on"):
            raise Refusal(409, CANCELLED)
        r = next((r for r in d["rsvps"] if r.get("event") == e["id"] and _c.same(r, user, "account", "account_id")),
                 None)
        if r is None:
            d["rsvps"].append({"event": e["id"], "account": user["username"], "account_id": str(user["user_id"]),
                               "going": bool(going), "on": _c.today()})
        else:
            r.update({"going": bool(going), "on": _c.today()})
    _c.change(run)
    return read(user, eid)


def cancel(user: dict, eid: str) -> Dict[str, Any]:
    def run(d):
        e = _find(d, user, eid)
        if not _c.same(e, user, "organiser", "organiser_id"):
            raise Refusal(403, NOT_ORGANISER)
        e["cancelled_on"] = e.get("cancelled_on") or _c.today()
    _c.change(run)
    return read(user, eid)

