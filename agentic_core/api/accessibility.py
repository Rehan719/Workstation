"""A BARRIER REPORTED, OR ANOTHER FORMAT ASKED FOR, BY ANYONE (G185, FU-3514; P5.20).

    POST /api/v1/support/accessibility-reports                        anyone, with or without an account
    GET  /api/v1/support/accessibility-reports                        an administrator: every report, newest first
    POST /api/v1/support/accessibility-reports/{report_id}/answered   an administrator, once a person has answered it

A person who cannot use a page may be unable to sign in, so this one write asks for no account. It is no open door:
  - a report is short text and nothing else: no file, no link opened, no field but the four below (extra ones refused);
  - ONE SENDER at most PER_ADDRESS in WINDOW_S and SENDER_A_DAY in 24 hours (review 1), so nobody uses up the room of
    everyone: it takes six networks in one day to fill the open room. A sender is the account of a sign-in, or the network
    of the connection (for the day an IPv6 one is its first 48 bits, which one customer may hold whole). It is counted in
    this process's memory as a digest under a key made at each start and never kept, so neither the address nor the
    account can be read from the count, and nothing of it is written. A restart starts the count again; behind a proxy
    nobody named, everyone not signed in is one sender, as FU-3472 records (the release machine names its own);
  - at most PER_DAY kept in any 24 hours from everyone together, the last FOR_SIGNED_IN of them only for people signed in,
    and MOST_OPEN not yet answered: past either, 429 or 503, nothing kept, and the sentence says so and where another way
    is. The two together bound the store: an answered one is only text;
  - it is shown only to an administrator, as text. No model reads it, nothing is sent anywhere and no one is e-mailed.
WHO: the report holds no account and no address, whoever sends it: only the words, and a way to reply when the person
gives one. So an account's erasure and the copy a person downloads cannot find it, and the page says so. The way to reply
is removed when the report is marked answered. Its words, which may be about anybody, are removed by an administrator who
types its number back (review 1): the number, its kind and its times stay. How long the words are otherwise kept is the
Owner's to decide (docs/RETENTION_REGISTER.json).
The answer is a receipt: its number, the day and time, and what happens next. It promises no time and no outcome.
"""
from __future__ import annotations

import hashlib
import hmac
import ipaddress
import re
import secrets
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, StrictStr

from agentic_core.auth.core import require_admin
from agentic_core.config import StoreUnavailable, atomic_write_json, data_path, read_json_strict, store_lock
from agentic_core.overload import caller_of

router = APIRouter(prefix="/api/v1/support", tags=["accessibility"])

STORE = data_path("accessibility_reports.json")
BARRIER, FORMAT = "barrier", "format"
WORDS_MOST, PAGE_MOST, REPLY_MOST = 2000, 200, 200
PER_ADDRESS, WINDOW_S = 3, 60 * 60
SENDER_A_DAY, DAY_S = 5, 24 * 60 * 60
PER_DAY = 40
FOR_SIGNED_IN = 10                          # of PER_DAY: open to people signed in when the rest are used
MOST_OPEN = 500
WAITING = "waiting for the Owner"
ANSWERED = "answered"
KEPT_SAID = ("Kept for the Owner of this platform, who reads it here. Nothing was sent anywhere. We cannot say how long an "
             "answer will take. Keep the number: it is the only name your report has.")
NO_REPLY_SAID = "You gave no way to reply, so nobody can write back to you."
REPLY_SAID = "A reply goes to what you gave us. It is removed from the report once a person has answered it."

_lock = threading.Lock()
_from: Dict[str, List[float]] = {}          # a sender's own times by its digest, in memory only: emptied as they pass DAY_S
_KEY = secrets.token_bytes(32)              # made at each start, never written: no address is read back from a digest
OTHER_WAY = "What you wrote is still in the form, and the page says another way to tell us."
#  review 2 - and half a character (a lone surrogate, which JSON can carry): it cannot be written in an answer, so one such
#  report made the whole list of reports fail for the administrator
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069\ud800-\udfff]")


class Report(BaseModel):
    model_config = ConfigDict(extra="forbid")
    about: StrictStr                        # BARRIER or FORMAT
    words: StrictStr
    page: StrictStr = ""
    reply_to: StrictStr = ""


class Answered(BaseModel):
    model_config = ConfigDict(extra="forbid")
    remove_words: Optional[StrictStr] = None    # the report's own number, typed back: its words go, and cannot come back


def _clean(text: str) -> str:
    #  review 1 - half a character (a lone surrogate) can be kept and cannot be written out again: one report holding one
    #  made the whole list unreadable to the Owner
    return _CONTROL.sub("", text.encode("utf-8", "replace").decode("utf-8").replace("\r\n", "\n")).strip()


def _senders(request: Request) -> Tuple[str, str, bool]:
    """Who sends this, as two digests (for the hour and for the day), and whether they are signed in."""
    caller = caller_of(request.scope)
    kind, _, who = caller.partition(":")
    day = who
    if kind == "address":
        try:
            net = ipaddress.ip_network(who, strict=False)
            day = str(net.supernet(new_prefix=48)) if net.version == 6 and net.prefixlen > 48 else who
        except ValueError:
            pass                                # a connection with no address: one sender by the name it has
    digest = [hmac.new(_KEY, f"{span}:{kind}:{name}".encode("utf-8", "replace"), hashlib.sha256).hexdigest()[:32]
              for span, name in (("hour", who), ("day", day))]
    return digest[0], digest[1], kind == "account"


def _wait(hour: str, day: str) -> int:
    """Seconds until this sender may leave another, or 0."""
    now = time.monotonic()
    for a in [a for a, t in _from.items() if not any(now - x < DAY_S for x in t)]:
        del _from[a]
    waits = [0]
    for who, span, most in ((hour, WINDOW_S, PER_ADDRESS), (day, DAY_S, SENDER_A_DAY)):
        mine = [x for x in _from.get(who, []) if now - x < span]
        if len(mine) >= most:
            waits.append(max(1, int(span - (now - mine[-most])) + 1))
    return max(waits)


def _in_about(seconds: int) -> str:
    n, unit = (max(1, round(seconds / 60)), "minute") if seconds < 5400 else (max(1, round(seconds / 3600)), "hour")
    return f"about {n} {unit}{'' if n == 1 else 's'}"


def _change(change: Callable[[List[Dict[str, Any]]], Any]) -> Any:
    try:
        with store_lock(STORE):
            kept = read_json_strict(STORE, [], list)
            said = change(kept)
            atomic_write_json(STORE, kept)
            return said
    except StoreUnavailable:
        raise HTTPException(status_code=503, detail="Your report could not be kept: the place it is kept in cannot be "
                                                    "read. Nothing was kept.") from None
    except TimeoutError:
        raise HTTPException(status_code=503, detail="Your report could not be kept just now. Nothing was kept: send it "
                                                    "again.") from None


def _today(row: Any, now: datetime) -> bool:
    """Kept in the last 24 hours. A row whose time cannot be read counts: the limit closes, never opens."""
    try:
        left = datetime.strptime(row["left_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except (KeyError, TypeError, ValueError):
        return True
    return now - left < timedelta(hours=24)


@router.post("/accessibility-reports", status_code=201)
def leave_a_report(body: Report, request: Request) -> Dict[str, Any]:
    row = keep_one(body, request)
    return {"receipt": row["id"], "kept_at": row["left_at"], "said": KEPT_SAID,
            "reply_said": REPLY_SAID if row["reply_to"] else NO_REPLY_SAID}


def keep_one(body: Report, request: Request, from_a_child: bool = False) -> Dict[str, Any]:
    """One report read, counted and kept, for this door and for child mode's (api/child_mode.py, G194): the same bounds."""
    words, page, reply_to = _clean(body.words), _clean(body.page), _clean(body.reply_to)
    if body.about not in (BARRIER, FORMAT):
        raise HTTPException(status_code=422, detail="Say whether it is a barrier or a request for another format. Nothing "
                                                    "was kept.")
    if len(words) < 3:
        raise HTTPException(status_code=422, detail="Tell us in a few words what happened or what you need. Nothing was "
                                                    "kept.")
    for text, most, name in ((words, WORDS_MOST, "What you wrote"), (page, PAGE_MOST, "The page"),
                             (reply_to, REPLY_MOST, "The way to reply")):
        if len(text) > most:
            raise HTTPException(status_code=422, detail=f"{name} is longer than the {most} characters kept here. Nothing "
                                                        f"was kept: make it shorter, or send it in parts.")
    hour, day, signed_in = _senders(request)
    now = datetime.now(timezone.utc)

    def keep(kept: List[Dict[str, Any]]) -> Dict[str, Any]:
        if sum(1 for r in kept if _today(r, now)) >= PER_DAY - (0 if signed_in else FOR_SIGNED_IN):
            raise HTTPException(status_code=429, headers={"Retry-After": "86400"}, detail=(
                f"This page keeps at most {PER_DAY} reports a day from everyone together, the last {FOR_SIGNED_IN} of them "
                f"from people signed in, and today's are full. Nothing was kept. {OTHER_WAY}"))
        if sum(1 for r in kept if not (isinstance(r, dict) and r.get("state") == ANSWERED)) >= MOST_OPEN:
            raise HTTPException(status_code=503, detail="So many reports are waiting to be read that no more can be kept. "
                                                        "Nothing was kept. We are sorry. " + OTHER_WAY)
        row = {"id": "AR-" + uuid.uuid4().hex[:12].upper(), "about": body.about, "words": words, "page": page,
               "reply_to": reply_to, "left_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "state": WAITING,
               **({"from_a_child": True} if from_a_child else {})}
        kept.append(row)
        return row
    with _lock:
        wait = _wait(hour, day)
        if wait:
            raise HTTPException(status_code=429, headers={"Retry-After": str(wait)}, detail=(
                f"This page keeps at most {PER_ADDRESS} reports an hour and {SENDER_A_DAY} a day from one place. Nothing was "
                f"kept: try again in {_in_about(wait)}. {OTHER_WAY}"))
        row = _change(keep)
        for who in {hour, day}:
            _from.setdefault(who, []).append(time.monotonic())
    return row


#  G194 (FU-3561) - what a child wrote follows a child's rules: the safeguarding lead alone reads and answers it
FOR_THE_LEAD = ("A child wrote this, so only the safeguarding lead reads and answers it. While no lead is known, nobody can: "
                "the Safeguarding page says how to name one.")


def _lead(user: Any) -> bool:
    from agentic_core.auth import child_accounts
    return child_accounts.may_read_queue(user)


def _seen(row: Dict[str, Any], lead: bool) -> Dict[str, Any]:
    return {**row, "words": "", "page": "", "for_the_lead": FOR_THE_LEAD} if row.get("from_a_child") and not lead else row


def kept_reports() -> List[Dict[str, Any]]:
    """Every report as kept (the waiting list reads it too). Raises StoreUnavailable when it cannot be read whole."""
    #  the join of G185: whatever a kept row holds, it can be written in an answer, so one row never hides the others
    return [{k: v.encode("utf-8", "replace").decode("utf-8") if isinstance(v, str) else v for k, v in r.items()}
            for r in read_json_strict(STORE, [], list) if isinstance(r, dict)]


@router.get("/accessibility-reports")
def list_reports(user: dict | None = Depends(require_admin)) -> Dict[str, Any]:
    try:
        rows = kept_reports()
    except StoreUnavailable:
        raise HTTPException(status_code=503, detail="The accessibility reports could not be read, so none is shown. This "
                                                    "does not mean there are none.") from None
    lead = _lead(user)
    return {"reports": sorted([_seen(r, lead) for r in rows], key=lambda r: str(r.get("left_at")), reverse=True),
            "waiting": sum(1 for r in rows if r.get("state") != ANSWERED), "words_said": "Anyone may have written these."}


@router.post("/accessibility-reports/{report_id}/answered")
def mark_answered(report_id: str, body: Optional[Answered] = None, user: dict | None = Depends(require_admin)) -> Dict[str, Any]:
    """An administrator says a person has answered it, or that no reply was asked for. It sends nothing. With the report's
    number typed back in remove_words, what the person wrote is removed as well, for good."""
    typed = body.remove_words if body else None
    if typed is not None and typed != report_id:
        raise HTTPException(status_code=422, detail="To remove its words, type the report's own number back. Nothing was "
                                                    "changed.")

    def mark(kept: List[Dict[str, Any]]) -> Dict[str, Any]:
        row = next((r for r in kept if isinstance(r, dict) and r.get("id") == report_id), None)
        if row is None:
            raise HTTPException(status_code=404, detail="No report has that number.")
        if row.get("from_a_child") and not _lead(user):
            raise HTTPException(status_code=403, detail=FOR_THE_LEAD + " Nothing was changed.")
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if row.get("state") != ANSWERED:
            row.update(state=ANSWERED, answered_at=now, reply_to="")
        if typed is not None and not row.get("words_removed_at"):
            row.update(words="", page="", words_removed_at=now)
        return dict(row)
    return _change(mark)
