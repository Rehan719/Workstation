"""THE DOOR FOR A DATA COMPLAINT (G176, FU-3489): anyone may complain about how their data is used.

Public, on purpose (docs/PUBLIC_ROUTES.json): a person written about in someone else's account has no account of their own.
    GET  /api/v1/support/data-complaints/about      what the page says before anything is typed
    POST /api/v1/support/data-complaints            make one: the reference, and the key once
    POST /api/v1/support/data-complaints/read       what happened to it, by the reference and the key (in the body, so no
                                                    address or access log holds the key)
An administrator's only, a person at their own session (_administrator); with sign-in off nobody's, as a safeguarding
concern's words are:
    GET  /api/v1/support/data-complaints            the list
    POST /api/v1/support/data-complaints/{complaint_reference}/look, /answer, /remove

The public routes keep nothing of who is calling. They are bounded by the sign-in's own counter of tries
(agentic_core/auth/core.py), by address (an IPv6 one by its /64, overload.caller_of) or, for a caller whose sign-in this
platform made, by account; by one count over every address and another over every account, so strangers who fill theirs do
not shut out a person who is signed in; and by the body's size, read here before it is parsed. They take JSON sent as JSON
only, which another website cannot make a visitor's browser send. A refusal never repeats what was typed. No model is called, no message is sent, and no text is served as a
page: every answer is JSON, never stored by a cache.
"""
from __future__ import annotations

import json
import threading
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, StrictInt, StrictStr

from agentic_core import overload
from agentic_core.auth import core
from agentic_core.support import data_complaints as dc

router = APIRouter(prefix="/api/v1/support/data-complaints", tags=["data-complaints"])

BODY_MOST = 64 * 1024                 # WORDS_MOST and CONTACT_MOST at the most bytes JSON spends on a character
MADE_PER_ADDRESS = 5                  # within core.ATTEMPT_WINDOW_S, as an address's new accounts are
MADE_BY_EVERYONE = 60                 # the same window, over every address; and as many again over every account
READS_PER_ADDRESS = 20                # as an address's failed sign-ins are; right and wrong alike, before the store is read
_NO_STORE = {"Cache-Control": "no-store", "Pragma": "no-cache"}
#  the regulator's page the register of sources holds (docs/SOURCES.json)
REGULATOR_ROW = "ico-duaa-2025"

WHO_READS = ("An administrator of this platform reads it, even if it is about an administrator. Nobody is sent a message "
             "when it arrives, and no AI reads it.")
WHO_READS_OFF = ("Sign-in is off on this copy of the platform, so the administrators' list of complaints cannot be opened, "
                 "and nobody can answer you here until sign-in is turned on. What you send is kept until then, in a file "
                 "on the machine this copy runs on. Nobody is sent a message when one arrives, and no AI reads it.")
SIGN_IN_OFF = ("Sign-in is off on this platform, so nobody's session is an administrator's: no complaint is shown, answered "
               "or removed until sign-in is on.")
WHAT_HAPPENS = (
    "You are shown a reference and a key. They are shown once. Keep both.",
    "Your complaint waits in the administrator's list until an administrator looks into it.",
    "They record an outcome and an answer. Each step is kept with its date and who took it.",
    "You read the outcome on this page, with your reference and key. This platform does not write to you.",
)
NO_DATE = ("We cannot tell you a day by which you will have an answer: nobody has set one.")
KEPT = ("Kept: what you write, a way to reach you if you give one, the time, and each step taken. Not kept with it: "
        "your account, if you are signed in, or your network address. How long a complaint is kept has not been "
        "decided. You can ask for what you wrote to be removed: make another complaint, give the reference and say what "
        "it was about, so that an administrator can see it was yours.")
CONTACT_SAID = ("You do not have to give this. If you do, administrators can see it and could use it to reach you "
                "themselves.")
#  review 2: it says only what the register's row holds. No row says what the regulator takes, or that a person may or must
#  go there (FU-3591), so none of that is said
REGULATOR_SAID = ("There is a regulator, the Information Commissioner's Office. We do not ask you to come to us first, or "
                  "to wait for our answer, before you ask it. What it takes, and when, is for it to say: we have not "
                  "read its page about complaints. The link is to another page of its own, about a change in the law, "
                  "which we have read. It is not a complaint form.")
WORDS_SAID = ("Leave out anything about you or others that we do not need. You can write for someone else: say that you "
              "are. Whoever has the key can read the answer.")
#  a lost key: nobody can tell from a reference who is asking, so no key is made again and no answer is moved across
LOST_KEY = ("If you have lost the key, nobody can give you another or open the complaint for you: we keep only a "
            "fingerprint of the key, and a reference alone does not show who is asking. An administrator still reads "
            "the complaint. To get an answer you can read, make a new complaint, say again what happened, and give the "
            "old reference if you have it. You will get a new reference and a new key.")
#  what an administrator is told above the list, after the line to call 999 (care.RISK_URGENT)
ADMIN_FIRST = ("Read each one for danger before anything else. If it says a person is being harmed or is at risk, act on "
               "that first: an answer here reaches nobody until they come back to read it.")
ADMIN_WHOSE = ("A reference does not prove who is asking. If someone says they lost a key, answer their new complaint from "
               "what it says, and do not repeat what the old one said or how it was answered. If someone asks for a "
               "complaint to be removed, check that they know what it was about. A removal cannot be undone.")
KEEP_THESE = ("Keep the reference and the key together. The key is shown only now, and we cannot show it again or make "
              "another: we keep only a fingerprint of it.")
NOT_JSON = "This page could not read what was sent. Nothing was kept."
TOO_LONG = "That is more than this page takes. Nothing was kept."


class LookRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    turn: StrictInt
    note: StrictStr = ""


class AnswerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    turn: StrictInt
    outcome: StrictStr
    answer: StrictStr


class RemoveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm_reference: StrictStr
    why: StrictStr = ""


def _refused(exc: dc.Refused) -> HTTPException:
    return HTTPException(status_code=exc.status, detail=exc.why, headers=dict(_NO_STORE))


def _said(content: Dict[str, Any]) -> JSONResponse:
    return JSONResponse(content=content, headers=_NO_STORE)


async def _administrator(admin: dict = Depends(core.require_admin)) -> dict:
    """The platform's administrator, a person at their own session: never with sign-in off, an issued key or a machine."""
    from agentic_core.auth import child_accounts
    if not core.auth_enabled():
        raise HTTPException(status_code=409, detail=SIGN_IN_OFF, headers=dict(_NO_STORE))
    if not child_accounts._a_person(admin):
        raise HTTPException(status_code=403, detail="Admin access required.", headers=dict(_NO_STORE))
    return admin


async def _body(request: Request) -> Dict[str, Any]:
    """The body, read no further than BODY_MOST: nothing of it is repeated in a refusal. Only JSON sent as JSON: a form or
    plain text is what another website can make a visitor's browser send here without asking."""
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        raise HTTPException(status_code=415, detail=NOT_JSON)
    raw = b""
    async for part in request.stream():
        raw += part
        if len(raw) > BODY_MOST:
            raise HTTPException(status_code=413, detail=TOO_LONG)
    try:
        body = json.loads(raw)
    except (ValueError, RecursionError):
        body = None
    if not isinstance(body, dict):
        raise HTTPException(status_code=422, detail=NOT_JSON)
    return body


def _first() -> Dict[str, Any]:
    """What comes before a complaint: the lines this platform already holds for a person in danger, someone seriously
    ill, a crisis, and a child. Always first, whatever is typed, so no reading of the words decides who sees them."""
    from agentic_core.api import care
    from agentic_core.auth import child_accounts
    from agentic_core.legal import urgent
    routes = urgent.shown() + urgent.shown(domain="care")
    wanted = ("danger_from_a_person", "seriously_ill_or_injured", "mental_health_crisis")
    by_id = {r["id"]: r for r in routes}
    return {"said": care.RISK_URGENT + " Nobody watches this page all the time.",
            "routes": [by_id[i] for i in wanted],
            "a_child": "If you are worried about a child: in England, " + care.childrens_route() + ".",
            "a_child_elsewhere": care.ni_at_risk("child at risk"),
            "if_you_are_a_child": "Are you a child? " + " ".join(child_accounts.URGENT),
            "from_a_child": child_accounts.FROM_A_CHILD}


def _regulator() -> Dict[str, Any]:
    from agentic_core.legal import time_limits
    row = (time_limits._register() or {}).get(REGULATOR_ROW)
    if not row or not row.get("page"):
        return {"said": REGULATOR_SAID, "page": None, "name": None, "read_on": None}
    return {"said": REGULATOR_SAID, "page": row["page"], "name": (row.get("names") or [REGULATOR_ROW])[0],
            "read_on": row.get("read_on")}


@router.get("/about")
def about_data_complaints():
    """What the page says before anything is typed. It names nobody and says nothing of any complaint."""
    return {"first": _first(), "who_reads": WHO_READS if core.auth_enabled() else WHO_READS_OFF,
            "what_happens": list(WHAT_HAPPENS), "no_date": NO_DATE, "kept": KEPT, "contact_said": CONTACT_SAID,
            "words_said": WORDS_SAID, "lost_key": LOST_KEY,
            "regulator": _regulator(), "words_least": dc.WORDS_LEAST, "words_most": dc.WORDS_MOST,
            "contact_most": dc.CONTACT_MOST}


@router.post("")
async def make_data_complaint(request: Request):
    """Keep one complaint from anyone, and answer its reference and, once, its key."""
    made = await keep_one(request)
    return _said({**made, "first": _first(), "keep_these": KEEP_THESE, "what_happens": list(WHAT_HAPPENS[1:]),
                  "no_date": NO_DATE, "regulator": _regulator()})


async def keep_one(request: Request, from_a_child: bool = False) -> Dict[str, str]:
    """One complaint read, counted and kept, for this door and for child mode's (api/child_mode.py, G194): the same bounds."""
    body = await _body(request)
    #  review 2 of G194: a child's takes no way to be reached. An erasure takes out each complaint whose way to be reached is
    #  the erased account's, and a child who wrote a grown-up's name there would lose a complaint about that grown-up with them
    if set(body) - ({"words"} if from_a_child else {"words", "contact"}):
        raise HTTPException(status_code=422, detail=NOT_JSON)
    who = overload.caller_of(request.scope)        # "account:..." for a sign-in this platform made, else "address:..."
    lane = who.split(":", 1)[0]
    addr, everyone = "datacomplaint:made:" + who, "datacomplaint:everyone:" + lane
    wait = core._attempt_wait(addr, MADE_PER_ADDRESS) or core._attempt_wait(everyone, MADE_BY_EVERYONE)
    if wait:
        _turned_away("count")
        raise core._too_many("complaints just now", wait)
    try:
        text, reach = dc.typed(body.get("words"), body.get("contact"))      # a slip in what was typed is not counted
    except dc.Refused as exc:
        raise _refused(exc) from None
    #  counted before the store is waited for, so tries sent together do not all pass the limit
    core._attempt_count(addr)
    core._attempt_count(everyone)
    try:
        return await run_in_threadpool(dc.make, text, reach, lane == "account", from_a_child)
    except dc.Refused as exc:
        if exc.status == 503 and exc.why == dc.FULL:
            _turned_away("full")
        raise _refused(exc) from None


@router.post("/read")
async def read_data_complaint(request: Request):
    """What happened to a complaint, for whoever holds its reference and its key. Wrong and missing answer the same."""
    return _said({**await read_one(request), "regulator": _regulator(), "no_date": NO_DATE})


async def read_one(request: Request) -> Dict[str, Any]:
    body = await _body(request)
    addr = "datacomplaint:read:" + overload.caller_of(request.scope)
    wait = core._attempt_wait(addr, READS_PER_ADDRESS)
    if wait:
        raise core._too_many("readings of a complaint from this address", wait)
    core._attempt_count(addr)
    try:
        found = await run_in_threadpool(dc.read_by_key, body.get("reference"), body.get("key"))
    except dc.Refused as exc:
        raise _refused(exc) from None
    if found is None:
        raise HTTPException(status_code=404, detail=dc.NO_SUCH, headers=dict(_NO_STORE))
    return found


#  G194 (FU-3592) - AN ADMINISTRATOR IS SHOWN WHEN THE PAGE TURNS PEOPLE AWAY: how many times since this server started, and
#  when last, by which bound. A number and a time, in memory; never who, from where or what was typed.
_AWAY: Dict[str, Dict[str, Any]] = {}
_AWAY_LOCK = threading.Lock()


def _turned_away(why: str) -> None:
    with _AWAY_LOCK:
        was = _AWAY.get(why) or {"times": 0}
        _AWAY[why] = {"times": was["times"] + 1, "last": dc._now()}


def turned_away_said() -> List[str]:
    with _AWAY_LOCK:
        now = {k: dict(v) for k, v in _AWAY.items()}
    words = {"full": ("because too many complaints are waiting. Answer or remove some: each one makes room",),
             "count": ("because too many were sent in 15 minutes, by one sender or by everyone together. One person may have "
                       "tried again and again, or somebody may be filling the count to shut others out",)}
    return [f"This page turned people away {v['times']} time{'' if v['times'] == 1 else 's'} since this server started, last on "
            f"{v['last'][:10]} at {v['last'][11:16]} UTC, {words[k][0]}." for k, v in sorted(now.items())]


def _lead(admin: Any) -> bool:
    from agentic_core.auth import child_accounts
    return child_accounts.may_read_queue(admin)


def _who(admin: Any) -> tuple:
    a = admin if isinstance(admin, dict) else {}
    return str(a.get("username") or dc.SOMEONE), (str(a["user_id"]) if a.get("user_id") else None)


@router.get("")
def list_data_complaints(show: str = "waiting", offset: int = 0, _admin: dict = Depends(_administrator)):
    """The administrator's list: what waits, oldest first, or what is finished, newest first."""
    if show not in ("waiting", "finished"):
        raise HTTPException(status_code=422, detail="Show what is waiting, or what is finished.")
    try:
        from agentic_core.api import care
        return _said({**dc.listed(show, offset, lead=_lead(_admin)), "turned_away": turned_away_said(), "outcomes": dc.OUTCOMES,
                      "first": [f"{care.RISK_URGENT} {ADMIN_FIRST}",
                                "If it is about a child: in England, " + care.childrens_route() + ".", ADMIN_WHOSE]})
    except dc.Refused as exc:
        raise _refused(exc) from None


@router.post("/{complaint_reference}/look")
def look_into_data_complaint(complaint_reference: str, req: LookRequest, admin: dict = Depends(_administrator)):
    """An administrator says they are looking into it; their note is the administrators' only."""
    try:
        return _said(dc.look(complaint_reference, req.turn, req.note, *_who(admin), lead=_lead(admin)))
    except dc.Refused as exc:
        raise _refused(exc) from None


@router.post("/{complaint_reference}/answer")
def answer_data_complaint(complaint_reference: str, req: AnswerRequest, admin: dict = Depends(_administrator)):
    """The outcome and the answer the person reads with their reference and key."""
    try:
        return _said(dc.answer(complaint_reference, req.turn, req.outcome, req.answer, *_who(admin), lead=_lead(admin)))
    except dc.Refused as exc:
        raise _refused(exc) from None


@router.post("/{complaint_reference}/remove")
def remove_data_complaint(complaint_reference: str, req: RemoveRequest, admin: dict = Depends(_administrator)):
    """Take out what a complaint said, for good. The reference is typed again; the dated steps stay."""
    try:
        return _said(dc.remove(complaint_reference, req.confirm_reference, *_who(admin), why=req.why,
                               lead=_lead(admin)))
    except dc.Refused as exc:
        raise _refused(exc) from None
