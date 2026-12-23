"""AN ENTITY'S CUSTOMER RECORDS (merged round G56: W1926, P6.15 clause 1; FU-2835).

1. ONE FILE AN ENTITY (path(): data_path("customers", "<vsb_id>.json")), holding that entity's customers, its request
   queue and the ratings its customers gave. Every read and write names the entity, and a customer or a request is
   looked up only in that entity's own file, so A SECOND ENTITY READS NONE OF THE FIRST'S CUSTOMERS: another entity's
   customer id, asked under this entity, is answered as an id that names no customer (404), whoever asks; the routes
   (api.py) admit only the entity's owner or an administrator (_require_vsb_access). No other module opens this store
   (test_w1926_'s census).
2. MADE-UP PARTIES ONLY. A record is refused unless it says made_up: true (P6.15: "for made-up parties only until
   sign-in is on"; this round keeps it made-up only whatever sign-in says, FU-2922). A record holds a made-up name and an
   optional note; no address, email, telephone or account.
3. Read whole, written whole by replace under the store's lock (W1517), bounded (CUSTOMERS_MOST, REQUESTS_MOST). The
   account id of who recorded a record, a move or a rating is a row of the one erasure journal's table (erase_hook):
   taken out as "an erased account"; the records are the entity's, kept with it (decision 19).
4. FU-2922 (merged round G71; P6.15) - ONE CUSTOMER'S ERASURE, asked by name typed back (W1797): erase_customer() blanks
   the customer's made-up name and note, the words of every request opened for them and of each move's note, and the
   words of any rating they gave, leaving ERASED_CUSTOMER where the name stood and a tombstone (who asked, by account id,
   and when). The record keeps its place and its id (nothing is deleted; a rating's score and date stay, so the counts
   of scores given do not change after the fact). Another entity's customer id is not found before anything is asked;
   a record erased already is refused (409). The customer's own rating route waits on the Owner's ruling on real
   customers after sign-in (FU-2922's other part).
"""
from __future__ import annotations

import re
import time
import uuid
from typing import Any, Dict, Optional

from agentic_core.config import StoreUnavailable, atomic_write_json, data_path, read_json_strict, store_lock

CUSTOMERS_MOST = 500
REQUESTS_MOST = 2000
TEXT_MOST = 500
NAME_MOST = 120
FIELDS = ("name", "note", "made_up")
ERASED = "an erased account"
MADE_UP_ONLY = ("Customer records are for made-up parties only in this round: a record says made_up: true. Nothing was "
                "kept.")
ERASED_CUSTOMER = "[erased]"
ERASE_WORDS_WHAT = "the customer's name"
SAID = ("This entity's own customers, made-up parties only: a second entity reads none of them, and a rating is only "
        "what a customer gave.")
_VSB = re.compile(r"[A-Za-z0-9_-]{1,64}")
_ID = re.compile(r"(?:cu|rq)-[0-9a-f]{12}")


class CustomerRefused(ValueError):
    def __init__(self, why: str, status: int = 422, field: Optional[str] = None):
        super().__init__(why)
        self.status = status
        self.field = field


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def path(vsb_id: str):
    if not isinstance(vsb_id, str) or not _VSB.fullmatch(vsb_id):
        raise CustomerRefused("No such entity.", 404)
    return data_path("customers", f"{vsb_id}.json")


def _new(vsb_id: str):
    return lambda: {"api": "customers/1", "vsb_id": vsb_id, "customers": {}, "requests": {}}


def read(vsb_id: str) -> Dict[str, Any]:
    p = path(vsb_id)
    doc = read_json_strict(p, _new(vsb_id), expect=dict)
    if not isinstance(doc.get("customers"), dict) or not isinstance(doc.get("requests"), dict):
        raise StoreUnavailable(str(p), "not a customer store's shape (customers and requests, objects)")
    if doc.get("vsb_id") != vsb_id:
        #  a file whose own entity id is another's is never read as this entity's
        raise StoreUnavailable(str(p), "it names another entity")
    return doc


def write(vsb_id: str, doc: Dict[str, Any]) -> None:
    """The caller holds store_lock(path(vsb_id))."""
    atomic_write_json(path(vsb_id), doc)


def text(v: Any, field: str, most: int = TEXT_MOST, need: bool = True) -> Optional[str]:
    if v is None or (isinstance(v, str) and not v.strip()):
        if need:
            raise CustomerRefused(f"'{field}' is said in words.", field=field)
        return None
    if not isinstance(v, str) or len(v) > most:
        raise CustomerRefused(f"'{field}' is text of at most {most} characters.", field=field)
    return v.strip()


def customer_of(doc: Dict[str, Any], customer_id: Any) -> Dict[str, Any]:
    c = doc["customers"].get(customer_id) if isinstance(customer_id, str) and _ID.fullmatch(customer_id) else None
    if not isinstance(c, dict):
        raise CustomerRefused("No such customer of this entity.", 404)
    return c


def add(vsb_id: str, given: Any, who: str) -> Dict[str, Any]:
    if not isinstance(given, dict):
        raise CustomerRefused("A customer record is {name, note, made_up}.")
    extra = sorted(set(given) - set(FIELDS))
    if extra:
        raise CustomerRefused(f"'{str(extra[0])[:40]}' is not a field of a customer record ({', '.join(FIELDS)}).",
                              field=str(extra[0])[:40])
    if given.get("made_up") is not True:
        raise CustomerRefused(MADE_UP_ONLY, field="made_up")
    rec = {"customer_id": "cu-" + uuid.uuid4().hex[:12], "vsb_id": vsb_id, "made_up": True,
           "name": text(given.get("name"), "name", NAME_MOST), "note": text(given.get("note"), "note", need=False),
           "recorded_by": str(who or "")[:120], "recorded_at": now()}
    with store_lock(path(vsb_id)):
        doc = read(vsb_id)
        if len(doc["customers"]) >= CUSTOMERS_MOST:
            raise CustomerRefused(f"This entity holds {CUSTOMERS_MOST} customer records, the most it keeps.", 409)
        doc["customers"][rec["customer_id"]] = rec
        write(vsb_id, doc)
    return rec


def erase_customer(vsb_id: str, customer_id: Any, confirm: Any, who: str) -> Dict[str, Any]:
    """FU-2922 - one customer's record erased (see 4.): {customer, requests, ratings} counts of what was blanked.
    Refused (404) for an id naming none of THIS entity's customers, before anything is asked; refused (409, nothing
    changed) unless the customer's name comes back exactly (W1797)."""
    from agentic_core.api import _irreversible
    from agentic_core.customers import ratings as _ratings
    with store_lock(path(vsb_id)):
        doc = read(vsb_id)
        c = customer_of(doc, customer_id)
        if c.get("erased"):
            raise CustomerRefused("This customer's record is erased already. Nothing was changed.", 409)
        _irreversible.typed_back(confirm, c.get("name") or "", ERASE_WORDS_WHAT)
        at = now()
        c.update({"name": ERASED_CUSTOMER, "note": None, "erased": True,
                  "tombstone": {"by": str(who or "")[:120], "at": at, "said": "erased at the entity's word (FU-2922)"}})
        n_req = n_rate = 0
        for r in doc["requests"].values():
            if not isinstance(r, dict) or r.get("customer_id") != c["customer_id"]:
                continue
            r["what"] = ERASED_CUSTOMER
            for step in r.get("history") or []:
                if isinstance(step, dict) and step.get("note"):
                    step["note"] = None
            r["erased"] = True
            n_req += 1
            n_rate += _ratings.blank_words(r)
        write(vsb_id, doc)
    return {"customer": c, "requests": n_req, "ratings": n_rate}


def listing(vsb_id: str) -> Dict[str, Any]:
    from agentic_core.customers import ratings, requests
    doc = read(vsb_id)
    custs = sorted(doc["customers"].values(), key=lambda c: str(c.get("recorded_at")))
    return {"vsb_id": vsb_id, "customers": custs, "queue": requests.queue_of(doc),
            "ratings": ratings.summary_of(doc), "said": SAID}


def erase_hook(name: str, acct: Any) -> int:
    """The one erasure journal's row (G56): the erased account's id taken out of every customer record, request, move
    and rating it recorded, as "an erased account". The records are the entity's, kept with it (decision 19)."""
    uid = (acct or {}).get("user_id") if isinstance(acct, dict) else None
    keys = {k for k in (uid, name) if isinstance(k, str) and k}
    base = data_path("customers")
    if not keys or not base.is_dir():
        return 0
    n = 0
    for p in sorted(base.glob("*.json")):
        with store_lock(p):
            doc = read_json_strict(p, dict, expect=dict)
            hit = 0
            for rec in list((doc.get("customers") or {}).values()) + list((doc.get("requests") or {}).values()):
                if not isinstance(rec, dict):
                    continue
                for holder in [rec, *(rec.get("history") or []), rec.get("rating") or {},
                               rec.get("tombstone") or {}]:                    # FU-2922: who asked an erasure
                    if isinstance(holder, dict) and holder.get("recorded_by") in keys:
                        holder["recorded_by"] = ERASED
                        hit += 1
                    if isinstance(holder, dict) and holder.get("by") in keys:
                        holder["by"] = ERASED
                        hit += 1
            if hit:
                atomic_write_json(p, doc)
                n += hit
    return n
