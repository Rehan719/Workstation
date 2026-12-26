"""A BARRIER REPORTED, OR ANOTHER FORMAT ASKED FOR, BY ANYONE (G185, FU-9602; P5.20).

    POST /api/v1/support/accessibility-reports                        anyone, with or without an account
    GET  /api/v1/support/accessibility-reports                        an administrator: every report, newest first
    POST /api/v1/support/accessibility-reports/{report_id}/answered   an administrator, once a person has answered it

A person who cannot use a page may be unable to sign in, so this one write asks for no account. It is no open door:
  - a report is short text and nothing else: no file, no link opened, no field but the four below (extra ones refused);
  - at most PER_ADDRESS from one address in WINDOW_S (counted in this process's memory, never written; an IPv6 home
    counts once: overload._home; behind a proxy nobody named, everyone shares one count, as FU-3472 records);
  - at most PER_DAY kept in any 24 hours from everyone together, and MOST_OPEN not yet answered: past either, 429 or 503,
    nothing kept, and the sentence says so. The two together bound the store: an answered one is only text;
  - it is shown only to an administrator, as text. No model reads it, nothing is sent anywhere and no one is e-mailed.
WHO: the report holds no account and no address, whoever sends it: only the words, and a way to reply when the person
gives one. The way to reply is removed when the report is marked answered. It is kept for the Owner; how long the words
are kept is the Owner's to decide (docs/RETENTION_REGISTER.json).
The answer is a receipt: its number, the day and time, and what happens next. It promises no time and no outcome.
"""
from __future__ import annotations

import re
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, StrictStr

from agentic_core.auth.core import require_admin
from agentic_core.config import StoreUnavailable, atomic_write_json, data_path, read_json_strict, store_lock
from agentic_core.overload import _home

router = APIRouter(prefix="/api/v1/support", tags=["accessibility"])

STORE = data_path("accessibility_reports.json")
BARRIER, FORMAT = "barrier", "format"
WORDS_MOST, PAGE_MOST, REPLY_MOST = 2000, 200, 200
PER_ADDRESS, WINDOW_S = 3, 60 * 60
PER_DAY = 40
MOST_OPEN = 500
WAITING = "waiting for the Owner"
ANSWERED = "answered"
KEPT_SAID = ("Kept for the Owner of this platform, who reads it here. Nothing was sent anywhere. We cannot say how long an "
             "answer will take. Keep the number: it is the only name your report has.")
NO_REPLY_SAID = "You gave no way to reply, so nobody can write back to you."
REPLY_SAID = "A reply goes to what you gave us. It is removed from the report once a person has answered it."

_lock = threading.Lock()
_from: Dict[str, List[float]] = {}          # an address's own times, in memory only: emptied as they pass WINDOW_S
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")


class Report(BaseModel):
    model_config = ConfigDict(extra="forbid")
    about: StrictStr                        # BARRIER or FORMAT
    words: StrictStr
    page: StrictStr = ""
    reply_to: StrictStr = ""


def _clean(text: str) -> str:
    return _CONTROL.sub("", text.replace("\r\n", "\n")).strip()


def _wait(address: str) -> int:
    """Seconds until this address may leave another, or 0."""
    now = time.monotonic()
    for a in [a for a, t in _from.items() if not any(now - x < WINDOW_S for x in t)]:
        del _from[a]
    mine = [x for x in _from.get(address, []) if now - x < WINDOW_S]
    return 0 if len(mine) < PER_ADDRESS else max(1, int(WINDOW_S - (now - mine[-PER_ADDRESS])) + 1)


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
    address = _home(getattr(request.client, "host", None) or "unknown")
    now = datetime.now(timezone.utc)

    def keep(kept: List[Dict[str, Any]]) -> Dict[str, Any]:
        if sum(1 for r in kept if _today(r, now)) >= PER_DAY:
            raise HTTPException(status_code=429, headers={"Retry-After": "86400"}, detail=(
                f"This page keeps at most {PER_DAY} reports a day from everyone together, and today's are full. Nothing "
                f"was kept: please come back tomorrow."))
        if sum(1 for r in kept if not (isinstance(r, dict) and r.get("state") == ANSWERED)) >= MOST_OPEN:
            raise HTTPException(status_code=503, detail="So many reports are waiting to be read that no more can be kept. "
                                                        "Nothing was kept. We are sorry.")
        row = {"id": "AR-" + uuid.uuid4().hex[:12].upper(), "about": body.about, "words": words, "page": page,
               "reply_to": reply_to, "left_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "state": WAITING}
        kept.append(row)
        return row
    with _lock:
        wait = _wait(address)
        if wait:
            raise HTTPException(status_code=429, headers={"Retry-After": str(wait)}, detail=(
                f"This page keeps at most {PER_ADDRESS} reports an hour from one place. Nothing was kept: try again in about "
                f"{max(1, round(wait / 60))} minutes."))
        row = _change(keep)
        _from.setdefault(address, []).append(time.monotonic())
    return {"receipt": row["id"], "kept_at": row["left_at"], "said": KEPT_SAID,
            "reply_said": REPLY_SAID if reply_to else NO_REPLY_SAID}


def kept_reports() -> List[Dict[str, Any]]:
    """Every report as kept (the waiting list reads it too). Raises StoreUnavailable when it cannot be read whole."""
    return [r for r in read_json_strict(STORE, [], list) if isinstance(r, dict)]


@router.get("/accessibility-reports")
def list_reports(user: dict | None = Depends(require_admin)) -> Dict[str, Any]:
    try:
        rows = kept_reports()
    except StoreUnavailable:
        raise HTTPException(status_code=503, detail="The accessibility reports could not be read, so none is shown. This "
                                                    "does not mean there are none.") from None
    return {"reports": sorted(rows, key=lambda r: str(r.get("left_at")), reverse=True),
            "waiting": sum(1 for r in rows if r.get("state") != ANSWERED), "words_said": "Anyone may have written these."}


@router.post("/accessibility-reports/{report_id}/answered")
def mark_answered(report_id: str, user: dict | None = Depends(require_admin)) -> Dict[str, Any]:
    """An administrator says a person has answered it, or that no reply was asked for. It sends nothing."""
    def mark(kept: List[Dict[str, Any]]) -> Dict[str, Any]:
        row = next((r for r in kept if isinstance(r, dict) and r.get("id") == report_id), None)
        if row is None:
            raise HTTPException(status_code=404, detail="No report has that number.")
        if row.get("state") != ANSWERED:
            row.update(state=ANSWERED, answered_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), reply_to="")
        return dict(row)
    return _change(mark)
