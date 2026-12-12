"""THE ONE-TIME UPLOAD TICKET (W3129, BM-01; P16.1 clause 6; critique S2).

A body above the default cap (body_cap.BODY_CAP_DEFAULT, 1 MB) reaches POST /api/v1/migrations/{id}/files only with a
live ticket: issued to the mandate's representative, bound to their account id and to that mandate, valid at most
TICKET_MINUTES (15) and used once. The body cap (agentic_core/body_cap.py, the outermost layer) PEEKS: admits() says
whether the header names a live, unused ticket for that path, and only then lets the body pass the default cap, up to
MIGRATION_UPLOAD_CAP; anyone else is refused at 1 MB before a byte is parsed. The route then CONSUMES the ticket
(consume(): the signed-in account must be the ticket's, the mandate the path's; marked used under the store's lock), so
a second use, an expired ticket or another account's ticket is refused.

The store keeps the ticket's sha256, never the ticket; with the mandate id, the account id and three instants. Nothing
is deleted: a used or expired ticket stays marked."""
from __future__ import annotations

import datetime
import hashlib
import re
import secrets
from typing import Any, Dict, Optional

TICKET_MINUTES = 15
MIGRATION_UPLOAD_CAP = 250 * 1024 * 1024          # the named constant the cap's ticketed row admits (bytes)
HEADER = "x-upload-ticket"
TICKET = re.compile(r"^[A-Za-z0-9_-]{43}\Z")
PATH = re.compile(r"^/api/v1/migrations/([0-9a-f-]{36})/files/?\Z")


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)


def _stamp(t: datetime.datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(s: Any) -> Optional[datetime.datetime]:
    try:
        return datetime.datetime.strptime(str(s), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        return None


def _path():
    from agentic_core.migration import mandate
    return mandate.root() / "upload_tickets.json"


def _h(ticket: str) -> str:
    return hashlib.sha256(ticket.encode("ascii")).hexdigest()


def issue(mandate_id: str, account_id: Optional[str]) -> Dict[str, Any]:
    """A new ticket for this mandate and account (the route checks the caller is the representative first)."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    t = secrets.token_urlsafe(32)
    now = _now()
    rec = {"mandate_id": mandate_id, "account_id": account_id, "issued_at": _stamp(now),
           "expires_at": _stamp(now + datetime.timedelta(minutes=TICKET_MINUTES)), "used_at": None}
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        doc = read_json_strict(p, dict, expect=dict)
        doc[_h(t)] = rec
        atomic_write_json(p, doc)
    return {"ticket": t, "expires_at": rec["expires_at"], "header": HEADER, "most_bytes": MIGRATION_UPLOAD_CAP}


def _live(rec: Any, mandate_id: str) -> bool:
    if not isinstance(rec, dict) or rec.get("mandate_id") != mandate_id or rec.get("used_at"):
        return False
    exp, iss = _parse(rec.get("expires_at")), _parse(rec.get("issued_at"))
    if exp is None or iss is None or exp - iss > datetime.timedelta(minutes=TICKET_MINUTES):
        return False
    return _now() < exp


def admits(ticket: Any, path: str) -> bool:
    """The body cap's peek: whether this header names a live, unused ticket for the mandate this path names. It marks
    nothing. Anything unreadable admits nothing."""
    m = PATH.match(path or "")
    if not m or not isinstance(ticket, str) or not TICKET.match(ticket):
        return False
    try:
        from agentic_core.config import read_json_strict
        doc = read_json_strict(_path(), dict, expect=dict)
    except Exception:                                   # noqa: BLE001 - a store not read whole admits nothing
        return False
    return _live(doc.get(_h(ticket)), m.group(1))


def consume(ticket: Any, mandate_id: str, account_id: Optional[str]) -> Optional[str]:
    """Use the ticket once: None when used now, else why not (a fixed sentence)."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    if not isinstance(ticket, str) or not TICKET.match(ticket):
        return "no live upload ticket was given"
    p = _path()
    with store_lock(p):
        doc = read_json_strict(p, dict, expect=dict)
        rec = doc.get(_h(ticket))
        if not _live(rec, mandate_id):
            return "the upload ticket is not live: used already, expired, or not this mandate's"
        if rec.get("account_id") != account_id:
            return "the upload ticket was issued to another account"
        rec["used_at"] = _stamp(_now())
        atomic_write_json(p, doc)
    return None
