"""WHAT HAS BEEN ASKED FOR (W1805, P5.9 clause 5; OWNER RULING 2026-10-12; merged round G30, absorbing M42).

A FUNDING RECORD for an entity moves through the states of STATES, one step at a time along NEXT: need identified,
eligibility screened, source verified, application prepared, Owner review, submitted, acknowledged, due diligence,
decision, then accepted or declined; and from accepted, received, accounted for and reporting.

- EACH SOURCE carries its address (where it was read) and the date it was read; a record without them is refused.
- "SUBMITTED" AND EVERY LATER STATE IS THE OWNER RECORDING WHAT THEY DID, with the date they did it (done_on, not
  after today): the platform submits, applies for, sends or accepts nothing (OWNER_ACTS).
- "RECEIVED" IS REFUSED WHILE MONEY IS VIRTUAL, with RECEIVED_REFUSED: nothing counts as received until a ledger entry
  exists, and no ledger here holds real currency. REAL_MONEY_ENABLED is never read here as permission, so the
  refusal holds whatever any setting says, and accounted for and reporting, which follow received, are not reached.
- A RECORD SAYS WHETHER IT BEARS INTEREST (yes, no or not declared, as the Owner declares it), and its
  PERMISSIBILITY IS "NOT ASSESSED" until the Owner records a certificate (who issued it, its reference and its date,
  as stated, never verified by the platform).
- An amount asked for, when given, is {minor, currency}: exact, declared, labelled forecast, and never summed,
  converted or posted.

A move is a second record on the record's history; nothing already recorded is changed or removed. The store
(data_path("economy_funding", "<vsb_id>.json")) is read strictly, written whole under its store lock and bounded
(RECORDS_MOST records an entity). The account id of who recorded a move is a row of the one erasure journal's table."""
from __future__ import annotations

import datetime
import time
import uuid
from typing import Any, Dict, List, Optional

from agentic_core.config import StoreUnavailable, atomic_write_json, data_path, read_json_strict, store_lock
from agentic_core.economy import obligations as _ob

STATES = ("need_identified", "eligibility_screened", "source_verified", "application_prepared", "owner_review",
          "submitted", "acknowledged", "due_diligence", "decision", "accepted", "declined", "received",
          "accounted_for", "reporting")
NEXT = {"need_identified": ("eligibility_screened",), "eligibility_screened": ("source_verified",),
        "source_verified": ("application_prepared",), "application_prepared": ("owner_review",),
        "owner_review": ("submitted",), "submitted": ("acknowledged",), "acknowledged": ("due_diligence",),
        "due_diligence": ("decision",), "decision": ("accepted", "declined"), "accepted": ("received",),
        "declined": (), "received": ("accounted_for",), "accounted_for": ("reporting",), "reporting": ()}
OWNER_ACTS = STATES[STATES.index("submitted"):]
INTEREST = ("yes", "no", "not declared")
RECEIVED_REFUSED = ("\"received\" cannot be entered while money is virtual: nothing counts as received until a "
                    "ledger entry exists, and no ledger here holds real currency.")
NOT_ASSESSED = "NOT ASSESSED until the Owner records a certificate"
CERTIFIED = "a certificate recorded by the Owner, as stated; not verified by the platform"
OWNER_ACT_SAID = ("the Owner recording what they did, with its date: the platform submits, applies for, sends and "
                  "accepts nothing")
SAID = ("Funding records are the Owner's own notes of what was asked for and what they did; nothing here applies, "
        "submits, sends, receives or pays anything, and nothing here is advice.")
RECORDS_MOST = 200
FIELDS = ("need", "source", "bears_interest", "amount", "note")
SOURCE_FIELDS = ("name", "address", "read_on")


class FundingRefused(ValueError):
    def __init__(self, why: str, field: Optional[str] = None, status: int = 422):
        super().__init__(why)
        self.field = field
        self.status = status


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _today() -> str:
    return datetime.datetime.now(datetime.timezone.utc).date().isoformat()


def _path(vsb_id: str):
    try:
        _ob._path(vsb_id)                           # the same entity-id check as the calendar's
    except _ob.ObligationRefused as e:
        raise FundingRefused(str(e), None, 404) from None
    return data_path("economy_funding", f"{vsb_id}.json")


def _new() -> Dict[str, Any]:
    return {"api": "funding/1", "records": {}}


def _read(vsb_id: str) -> Dict[str, Any]:
    doc = read_json_strict(_path(vsb_id), _new, expect=dict)
    if not isinstance(doc.get("records"), dict):
        raise StoreUnavailable(str(_path(vsb_id)), "not a funding store's shape (records, an object)")
    return doc


def _wrap(fn, *a, **k):
    try:
        return fn(*a, **k)
    except _ob.ObligationRefused as e:
        raise FundingRefused(str(e), e.field, e.status) from None


def _source(v: Any) -> Dict[str, Any]:
    if not isinstance(v, dict) or set(v) - set(SOURCE_FIELDS):
        raise FundingRefused("A source is {name, address, read_on}: who offers the funding, the address where it was "
                             "read and the date it was read.", "source")
    src = {"name": _wrap(_ob.text, v.get("name"), "source name"),
           "address": _wrap(_ob.text, v.get("address"), "source address"),
           "read_on": _wrap(_ob.iso_date, v.get("read_on"), "source read_on")}
    if src["read_on"] > _today():
        raise FundingRefused("The source's read_on date is after today: a source is read before it is cited.", "source")
    return src


def create(vsb_id: str, given: Any, who: str) -> Dict[str, Any]:
    """A new record at need_identified, as the Owner declares it."""
    if not isinstance(given, dict):
        raise FundingRefused("A funding record is an object of need, source and bears_interest.")
    extra = sorted(set(given) - set(FIELDS))
    if extra:
        raise FundingRefused(f"'{str(extra[0])[:40]}' is not a field of a funding record ({', '.join(FIELDS)}).",
                             str(extra[0])[:40])
    interest = given.get("bears_interest", "not declared")
    if interest not in INTEREST:
        raise FundingRefused(f"Whether it bears interest is one of {', '.join(INTEREST)}.", "bears_interest")
    rec = {"funding_id": "fund-" + uuid.uuid4().hex[:12], "vsb_id": vsb_id,
           "need": _wrap(_ob.text, given.get("need"), "need"), "source": _source(given.get("source")),
           "bears_interest": interest, "bears_interest_said": "as the Owner declares it, not verified",
           "amount": _wrap(_ob.amount, given.get("amount")), "amount_label": "forecast" if given.get("amount") else None,
           "amount_shown": _ob.shown(_wrap(_ob.amount, given.get("amount"))),
           "note": _wrap(_ob.text, given.get("note"), "note", need=False) or None,
           "state": STATES[0], "permissibility": NOT_ASSESSED, "certificate": None,
           "history": [{"state": STATES[0], "at": _now(), "by": str(who or "")[:120], "said": "recorded by the Owner"}],
           "created_at": _now()}
    with store_lock(_path(vsb_id)):
        doc = _read(vsb_id)
        if len(doc["records"]) >= RECORDS_MOST:
            raise FundingRefused(f"This entity holds {RECORDS_MOST} funding records, the most it keeps.", None, 409)
        doc["records"][rec["funding_id"]] = rec
        atomic_write_json(_path(vsb_id), doc)
    return rec


def move(vsb_id: str, funding_id: Any, to: Any, who: str, done_on: Any = None, note: Any = None) -> Dict[str, Any]:
    """One step along NEXT. An Owner's act (submitted and later) carries the date the Owner did it. Received refused."""
    if to == "received":
        #  never read as permission: no setting, REAL_MONEY_ENABLED among them, opens this
        raise FundingRefused(RECEIVED_REFUSED, "state", 409)
    if to not in STATES:
        raise FundingRefused(f"'{str(to)[:40]}' is not a state of a funding record ({', '.join(STATES)}).", "state")
    step = {"state": to, "at": _now(), "by": str(who or "")[:120],
            "note": _wrap(_ob.text, note, "note", need=False) or None}
    if to in OWNER_ACTS:
        if done_on is None:
            raise FundingRefused(f"'{to}' is the Owner recording what they did: give the date they did it (done_on).",
                                 "done_on")
        step["done_on"] = _wrap(_ob.iso_date, done_on, "done_on")
        if step["done_on"] > _today():
            raise FundingRefused("The done_on date is after today: an act is recorded once it is done.", "done_on")
        step["said"] = OWNER_ACT_SAID
    else:
        step["said"] = "recorded by the Owner"
    with store_lock(_path(vsb_id)):
        doc = _read(vsb_id)
        rec = doc["records"].get(funding_id) if isinstance(funding_id, str) else None
        if not isinstance(rec, dict):
            raise FundingRefused(f"No funding record '{str(funding_id)[:40]}' is held for this entity.", None, 404)
        if to not in NEXT.get(rec["state"], ()):
            allowed = ", ".join(NEXT.get(rec["state"], ())) or "none (it is where it ends)"
            raise FundingRefused(f"A record at '{rec['state']}' moves next to {allowed}, not to '{to}'.", "state", 409)
        rec["history"].append(step)
        rec["state"] = to
        atomic_write_json(_path(vsb_id), doc)
    return rec


def certify(vsb_id: str, funding_id: Any, given: Any, who: str) -> Dict[str, Any]:
    """The Owner records a permissibility certificate (issued by whom, its reference, its date, as stated)."""
    if not isinstance(given, dict) or set(given) - {"issued_by", "reference", "dated"}:
        raise FundingRefused("A certificate is {issued_by, reference, dated}, as stated on it.", "certificate")
    cert = {"issued_by": _wrap(_ob.text, given.get("issued_by"), "issued_by"),
            "reference": _wrap(_ob.text, given.get("reference"), "reference"),
            "dated": _wrap(_ob.iso_date, given.get("dated"), "dated"), "recorded_by": str(who or "")[:120],
            "recorded_at": _now(), "said": CERTIFIED}
    with store_lock(_path(vsb_id)):
        doc = _read(vsb_id)
        rec = doc["records"].get(funding_id) if isinstance(funding_id, str) else None
        if not isinstance(rec, dict):
            raise FundingRefused(f"No funding record '{str(funding_id)[:40]}' is held for this entity.", None, 404)
        if rec.get("certificate"):
            raise FundingRefused("A certificate is recorded already; it stays as it was recorded.", "certificate", 409)
        rec["certificate"] = cert
        rec["permissibility"] = CERTIFIED
        rec["history"].append({"state": rec["state"], "at": cert["recorded_at"], "by": cert["recorded_by"],
                               "said": "a certificate recorded by the Owner"})
        atomic_write_json(_path(vsb_id), doc)
    return rec


def listing(vsb_id: str) -> Dict[str, Any]:
    recs = sorted(_read(vsb_id)["records"].values(), key=lambda r: str(r.get("created_at")))
    return {"vsb_id": vsb_id, "records": recs, "states": list(STATES), "next": {k: list(v) for k, v in NEXT.items()},
            "owner_acts": list(OWNER_ACTS), "received_said": RECEIVED_REFUSED, "said": SAID, "summed": False}


def erase_hook(name: str, acct: Any) -> int:
    """The one erasure journal's row (G30): the erased account's id taken out of every move and certificate as
    "an erased account"; every record is kept with its entity, and no entity is touched."""
    uid = (acct or {}).get("user_id") if isinstance(acct, dict) else None
    keys = {k for k in (uid, name) if isinstance(k, str) and k}
    if not keys:
        return 0
    n = 0
    base = data_path("economy_funding")
    for p in sorted(base.glob("*.json")) if base.is_dir() else []:
        with store_lock(p):
            doc = read_json_strict(p, _new, expect=dict)
            hit = 0
            for rec in (doc.get("records") or {}).values():
                for h in rec.get("history") or []:
                    if h.get("by") in keys:
                        h["by"] = _ob.ERASED
                        hit += 1
                c = rec.get("certificate") or {}
                if c.get("recorded_by") in keys:
                    c["recorded_by"] = _ob.ERASED
                    hit += 1
            if hit:
                atomic_write_json(p, doc)
                n += hit
    return n


def records_of(vsb_id: str) -> List[Dict[str, Any]]:
    return list(_read(vsb_id)["records"].values())
