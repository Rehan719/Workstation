"""WHAT IS OWED, AND WHEN (W1805, P5.9 clause 4; OWNER RULING 2026-10-12; merged round G30, absorbing M42).

A calendar for each entity that holds ONLY what the Owner enters - what is owed, to whom, the date it is due, the
source that says so and the date that source was read - plus each approved bill of the entity's that is not settled,
read from the invoices store when the calendar is read (W1804). Nothing on it is computed by a model or a table: an
entry is a person's words as typed, never a figure derived here, and a field this allow-list does not name (a rate, a
computed amount, a model's suggestion) is refused naming the field. Every answer carries the fixed sentence SAID:
Workstation computes no tax and files nothing.

AN AMOUNT, WHEN THE OWNER GIVES ONE, IS EXACT AND IS NEVER SUMMED: an integer of the currency's minor units (pence for
GBP) with its currency code, as declared; a float, a fraction of a minor unit or a figure the text does not read exactly
is refused. A declared figure is labelled "declared" when its date has come and "forecast" when it is about the future;
nothing here adds two figures, converts a currency or posts anything (the BOUNDARY: no real currency is posted, summed
or converted). An approved bill's figure is the invoice's virtual WST, labelled "virtual", and never added to a
declared one.

APPEND-ONLY: an entry is never edited or removed; one entered wrongly is WITHDRAWN by a second record that names it,
its reason and who asked, and the first stays as it was. No entity is ever deleted.

THE STORE (data_path("economy_obligations", "<vsb_id>.json")) is read strictly (an unreadable store is never read as
an empty one: StoreUnavailable), written whole by the tree's atomic writer under its store lock, and bounded
(ENTRIES_MOST entries an entity). The account id of who entered or withdrew an entry is a row of the one erasure
journal's table (erase_hook)."""
from __future__ import annotations

import datetime
import re
import time
import uuid
from typing import Any, Dict, List, Optional

from agentic_core.config import StoreUnavailable, atomic_write_json, data_path, read_json_strict, store_lock

SAID = ("Workstation computes no tax and files nothing: this calendar holds only what the Owner entered, with its "
        "source and the date that source was read, and the approved bills not yet settled; it is not advice.")
FIELDS = ("what", "to_whom", "due_on", "source", "source_read_on")
OPTIONAL = ("amount", "note")
TEXT_MOST = 300
ENTRIES_MOST = 500
CURRENCY = re.compile(r"^[A-Z]{3}$")
MINOR_MOST = 10 ** 15                     # a bound, so every figure stays exact wherever it is shown
_ID = re.compile(r"^[A-Za-z0-9_.-]{1,96}$")
ERASED = "an erased account"
LABELS = {"declared": "declared: entered by the Owner, not verified",
          "forecast": "forecast: declared by the Owner, about the future, not verified",
          "virtual": "virtual: simulated WST read from the ledgers and invoices now, not money"}


class ObligationRefused(ValueError):
    """An entry refused, with the field it names and the status its route answers; nothing was written."""

    def __init__(self, why: str, field: Optional[str] = None, status: int = 422):
        super().__init__(why)
        self.field = field
        self.status = status


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _today() -> str:
    return datetime.datetime.now(datetime.timezone.utc).date().isoformat()


def _path(vsb_id: str):
    if not _ID.fullmatch(str(vsb_id or "")) or str(vsb_id) in (".", ".."):
        raise ObligationRefused(f"'{str(vsb_id)[:40]}' is not an entity id a calendar can be kept under.", None, 404)
    return data_path("economy_obligations", f"{vsb_id}.json")


def _new() -> Dict[str, Any]:
    return {"api": "obligations/1", "entries": [], "withdrawals": []}


def _read(vsb_id: str) -> Dict[str, Any]:
    doc = read_json_strict(_path(vsb_id), _new, expect=dict)
    if not isinstance(doc.get("entries"), list) or not isinstance(doc.get("withdrawals"), list):
        raise StoreUnavailable(str(_path(vsb_id)), "not a calendar's shape (entries and withdrawals, each a list)")
    return doc


def iso_date(v: Any, field: str) -> str:
    """A date as year-month-day, exactly; anything else refused naming the field."""
    try:
        if isinstance(v, str) and len(v) == 10 and datetime.date.fromisoformat(v).isoformat() == v:
            return v
    except ValueError:
        pass
    raise ObligationRefused(f"The {field} must be a date written year-month-day, such as 2027-01-31.", field)


def text(v: Any, field: str, *, need: bool = True) -> str:
    if v is None:
        v = ""
    if not isinstance(v, str):
        raise ObligationRefused(f"The {field} must be text, as you would write it.", field)
    v = v.strip()
    if need and not v:
        raise ObligationRefused(f"The {field} is needed: an entry holds what, to whom, the date, the source and the "
                                f"date that source was read.", field)
    if len(v) > TEXT_MOST:
        raise ObligationRefused(f"The {field} is longer than {TEXT_MOST} characters.", field)
    return v


def amount(v: Any, field: str = "amount") -> Optional[Dict[str, Any]]:
    """{minor, currency} as declared: an integer of minor units (never a float, never a fraction) and a currency code.
    Nothing is converted, rounded or summed."""
    if v is None:
        return None
    if not isinstance(v, dict) or set(v) - {"minor", "currency"} or "minor" not in v or "currency" not in v:
        raise ObligationRefused(f"The {field} is {{minor, currency}}: a whole number of the currency's smallest unit "
                                f"(pence for GBP) and its three-letter code.", field)
    m, cur = v["minor"], v["currency"]
    if isinstance(m, bool) or isinstance(m, float):
        raise ObligationRefused(f"The {field}'s minor units must be a whole number written exactly; a float is "
                                f"refused, since it cannot hold money exactly.", field)
    if isinstance(m, str) and re.fullmatch(r"-?\d{1,16}", m.strip()):
        m = int(m.strip())
    if type(m) is not int:
        raise ObligationRefused(f"The {field}'s minor units must be a whole number written exactly.", field)
    if abs(m) >= MINOR_MOST:
        raise ObligationRefused(f"The {field} is larger than this calendar holds.", field)
    if not isinstance(cur, str) or not CURRENCY.fullmatch(cur):
        raise ObligationRefused(f"The {field}'s currency is a three-letter code, such as GBP.", field)
    return {"minor": m, "currency": cur}


EXPONENT_OTHER = {"JPY": 0, "KRW": 0, "KWD": 3, "BHD": 3, "OMR": 3, "JOD": 3, "TND": 3}


def shown(a: Optional[Dict[str, Any]]) -> Optional[str]:
    """An amount as text, exactly, from its integer minor units (two places unless the currency has another number):
    "GBP 1,234.56". Integer arithmetic only; nothing is rounded or converted."""
    if not a:
        return None
    exp = EXPONENT_OTHER.get(a["currency"], 2)
    m = int(a["minor"])
    whole, part = divmod(abs(m), 10 ** exp) if exp else (abs(m), 0)
    frac = f".{part:0{exp}d}" if exp else ""
    return f"{a['currency']} {'-' if m < 0 else ''}{whole:,}{frac}"


def label_of(due_on: str, today: Optional[str] = None) -> str:
    """A declared figure about the future is a forecast; one whose date has come is declared."""
    return "forecast" if str(due_on) > (today or _today()) else "declared"


def enter(vsb_id: str, given: Any, who: str) -> Dict[str, Any]:
    """One entry as the Owner typed it; every field checked, nothing computed. The entry, with its id."""
    if not isinstance(given, dict):
        raise ObligationRefused("An entry is an object of what, to_whom, due_on, source and source_read_on.")
    extra = sorted(set(given) - set(FIELDS) - set(OPTIONAL))
    if extra:
        raise ObligationRefused(f"'{str(extra[0])[:40]}' is not a field of an entry: the calendar holds only what the "
                                f"Owner enters ({', '.join(FIELDS + OPTIONAL)}), never a computed figure.",
                                str(extra[0])[:40])
    entry = {"entry_id": "obl-" + uuid.uuid4().hex[:12],
             "what": text(given.get("what"), "what"), "to_whom": text(given.get("to_whom"), "to_whom"),
             "due_on": iso_date(given.get("due_on"), "due_on"), "source": text(given.get("source"), "source"),
             "source_read_on": iso_date(given.get("source_read_on"), "source_read_on"),
             "amount": amount(given.get("amount")), "note": text(given.get("note"), "note", need=False) or None,
             "entered_by": str(who or "")[:120], "entered_at": _now(), "computed": False,
             "basis": "entered by the Owner as typed, not verified; nothing here was computed by a model or a table"}
    if entry["source_read_on"] > _today():
        raise ObligationRefused("The source_read_on date is after today: a source is read before it is cited.",
                                "source_read_on")
    with store_lock(_path(vsb_id)):
        doc = _read(vsb_id)
        if len(doc["entries"]) >= ENTRIES_MOST:
            raise ObligationRefused(f"This entity's calendar holds {ENTRIES_MOST} entries, the most it keeps: nothing "
                                    f"was written.", None, 409)
        doc["entries"].append(entry)
        atomic_write_json(_path(vsb_id), doc)
    return entry


def withdraw(vsb_id: str, entry_id: Any, why: Any, who: str) -> Dict[str, Any]:
    """A second record naming an entry, its reason and who asked; the entry stays as it was. Withdrawn once only."""
    reason = text(why, "reason")
    with store_lock(_path(vsb_id)):
        doc = _read(vsb_id)
        if not any(e.get("entry_id") == entry_id for e in doc["entries"]):
            raise ObligationRefused(f"No entry '{str(entry_id)[:40]}' is on this entity's calendar.", None, 404)
        if any(w.get("entry_id") == entry_id for w in doc["withdrawals"]):
            raise ObligationRefused("That entry was withdrawn already; it stays on the record as it was.", None, 409)
        w = {"withdrawal_id": "obw-" + uuid.uuid4().hex[:12], "entry_id": entry_id, "reason": reason,
             "asked_by": str(who or "")[:120], "at": _now()}
        doc["withdrawals"].append(w)
        atomic_write_json(_path(vsb_id), doc)
    return w


def _bills(vsb_id: str) -> Dict[str, Any]:
    """Each approved bill of the entity's (it is the payer) that is not settled, read now from the invoices store."""
    from agentic_core.economy import invoices as _inv
    try:
        rows = _inv.listing({vsb_id})
    except StoreUnavailable as e:
        return {"read": False, "why": f"{e}; the bills are not read, and none is shown as none", "bills": []}
    out = []
    for r in rows:
        #  review 2 of merged round G30 - "unsettled" is what the invoice READS (W1804: settled only when its transfer's
        #  debit is in the payer's ledger, never because a request said so), not its stored state: one marked settled
        #  with no such posting reads "not settled" and stays the payer's bill; one whose posting is found is gone
        if r.get("payer_vsb") != vsb_id or r.get("state") not in ("approved", "settlement_held", "settled"):
            continue
        if r.get("reads") == "settled":
            continue
        out.append({"kind": "bill", "invoice_id": r.get("invoice_id"), "number": r.get("number"),
                    "what": f"invoice {r.get('number')}", "to_whom": r.get("issuer_vsb"), "due_on": None,
                    "due_said": "no due date is recorded on the invoice", "reads": r.get("reads"),
                    "amount_wst": r.get("total_wst"), "label": "virtual", "currency": _inv.CURRENCY,
                    "source": "the invoices store, read now (W1804)"})
    return {"read": True, "bills": out}


def calendar(vsb_id: str, today: Optional[str] = None) -> Dict[str, Any]:
    """The entity's calendar as it reads now: the Owner's entries (withdrawn ones said so, never dropped), in date
    order, each figure labelled; the approved unsettled bills; and SAID. Read only: nothing is written."""
    day = today or _today()
    doc = _read(vsb_id)
    gone = {w["entry_id"]: w for w in doc["withdrawals"] if isinstance(w, dict)}
    entries = []
    for e in sorted(doc["entries"], key=lambda x: (str(x.get("due_on")), str(x.get("entered_at")))):
        lab = label_of(e.get("due_on"), day)
        row = dict(e, kind="entry", label=lab, label_said=LABELS[lab], amount_shown=shown(e.get("amount")))
        if e.get("entry_id") in gone:
            row["withdrawn"] = gone[e["entry_id"]]
        entries.append(row)
    bills = _bills(vsb_id)
    return {"vsb_id": vsb_id, "entries": entries, "bills": bills["bills"], "bills_read": bills["read"],
            **({"bills_not_read": bills["why"]} if not bills["read"] else {}),
            "today": day, "labels": LABELS, "said": SAID, "summed": False,
            "summed_said": "no figure here is added to another, converted or posted; each is shown as entered or read"}


def erase_hook(name: str, acct: Any) -> int:
    """The one erasure journal's row (G30): the erased account's id taken out of every entity's calendar, as
    "an erased account"; every entry and withdrawal is kept with its entity, and no entity is touched."""
    uid = (acct or {}).get("user_id") if isinstance(acct, dict) else None
    keys = {k for k in (uid, name) if isinstance(k, str) and k}
    if not keys:
        return 0
    n = 0
    base = data_path("economy_obligations")
    for p in sorted(base.glob("*.json")) if base.is_dir() else []:
        with store_lock(p):
            doc = read_json_strict(p, _new, expect=dict)
            hit = 0
            for e in doc.get("entries") or []:
                if e.get("entered_by") in keys:
                    e["entered_by"] = ERASED
                    hit += 1
            for w in doc.get("withdrawals") or []:
                if w.get("asked_by") in keys:
                    w["asked_by"] = ERASED
                    hit += 1
            if hit:
                atomic_write_json(p, doc)
                n += hit
    return n


def entries_of(vsb_id: str) -> List[Dict[str, Any]]:
    return list(_read(vsb_id)["entries"])
