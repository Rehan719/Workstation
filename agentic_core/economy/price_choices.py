"""AN OWNER'S RECORDED CHOICE OF PRICE TERMS - an append-only store, read by price_catalogue.terms_of.

W1783 (merged round M30, P5.2; the row on billable months, free months and an entity's choice of terms). The Owner's
decision 5 of 2026-11-27: an existing entity keeps the terms it was made under unless its owner chooses another
version. A choice is recorded here (data/pricing_choices.json: {"choices": [...]}) under the store's lock, appended,
never edited or removed by any route: each record names the entity, the version and its digest, who chose, when, the
request id it was made under, and the first instant of the next UTC month, from which it is in force (and from which
its free months count). A request id already recorded for the entity adds nothing (the same answer again); the same
request id naming another version is refused.

Only a version in force can be chosen: operative, its effective date reached, and not closed to new entities. A
proposed or held version (the success plan) is refused "cannot be chosen until it is in force". W1786 (merged round
M38) put v2 in force (decision 4): an existing entity's owner may now choose it, in force from the next UTC month; v1,
closed to new entities from that day, cannot be chosen by an entity not under it. An entity under v1 now may choose v1
again before its choice of v2 comes into force (review 1 of M38: decision 5 keeps it on v1 unless its owner chooses C,
and the latest choice for a month is the one in force); once v2 is in force for it, v1 is closed to it.

W1786 also keeps an entity's first terms across its leaving the roster (pricing_terms_kept.json, KEPT_STORE): the roster
row is deleted on deregister, and a later register would otherwise stamp the version open that day, moving an entity
made under v1 to v2, which decision 5 forbids. deregister keeps the record's born_under (or that it had none) here
first, once; register reads it back. The store names an entity and a version, never a person; it is never edited by a
route, and its export is the entity's GET /api/v1/pricing/choice. The route (api/pricing.py, POST /api/v1/pricing/choice) answers the entity's owner only and is
held from the public (docs/HOLDS_REGISTER.json, the price-terms row).

The person's erasure (agentic_core/retention.py) replaces their name in the records they made with "an erased
account" and keeps the choice: a choice is an entity's terms, and a past record is never repriced. Nothing here charges
anything: a choice says under which terms an entity's prices would be read; nothing is charged.
"""
from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

STORE = "pricing_choices.json"
ERASED = "an erased account"
#  review 1 of M30: the shape every recorded choice has (record() writes it); a row not in it is not read as no choice
#  or as a choice in force: the store is not read whole, and terms_of then refuses to price on a guess (TermsUnknown)
_INSTANT = re.compile(r"\A[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\Z")
_ROW_TEXT = ("choice_id", "vsb_id", "version", "digest", "request_id", "by", "at", "effective_from")


class ChoiceRefused(Exception):
    """A choice that is not recorded, with why (status: the HTTP status a route answers)."""

    def __init__(self, status: int, why: str):
        self.status, self.why = status, why
        super().__init__(why)


def _path():
    from agentic_core.config import data_path
    return data_path(STORE)


def _read() -> Dict[str, Any]:
    """The store, whole, or StoreUnavailable (never read as "no choice"); a store not yet written is empty."""
    from agentic_core.config import read_json_strict
    p = _path()
    if not p.exists():
        return {"choices": []}
    from agentic_core.config import StoreUnavailable
    d = read_json_strict(p, dict, expect=dict)
    rows = d.get("choices") if isinstance(d, dict) else None
    if not isinstance(rows, list):
        #  review 1 of M30: StoreUnavailable takes the path and the problem (one argument raised a TypeError: a 500)
        raise StoreUnavailable(p, "it holds no list of choices")
    for i, r in enumerate(rows):
        if not (isinstance(r, dict) and all(isinstance(r.get(k), str) for k in _ROW_TEXT)
                and r["vsb_id"] and r["version"] and r["request_id"] and _INSTANT.match(r["at"])
                and r["effective_from"] == next_month(r["at"])):
            raise StoreUnavailable(p, f"choice {i} is not a recorded choice in its shape")
    return d


def next_month(at: str) -> str:
    """The first instant of the UTC calendar month after the one `at` (YYYY-MM-DDTHH:MM:SSZ) falls in."""
    y, m = int(at[0:4]), int(at[5:7])
    y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return f"{y:04d}-{m:02d}-01T00:00:00Z"


def of_entity(vsb_id: str) -> List[Dict[str, Any]]:
    """Every recorded choice of one entity, oldest first."""
    return [dict(r) for r in _read()["choices"] if isinstance(r, dict) and r.get("vsb_id") == vsb_id]


def in_force(vsb_id: str, at: str) -> Optional[Dict[str, Any]]:
    """The latest recorded choice whose month has begun at `at`, or None. Review 1 of M38: two choices recorded in the
    same second are told apart by the order they were recorded in (the store is append-only), the later winning."""
    rows = [(i, r) for i, r in enumerate(of_entity(vsb_id)) if str(r.get("effective_from") or "9999") <= at]
    return max(rows, key=lambda x: (str(x[1].get("effective_from")), str(x[1].get("at")), x[0]))[1] if rows else None


def choosable(version: Dict[str, Any], day: str) -> Optional[str]:
    """Why a version cannot be chosen on `day`, or None when it can (in force: operative, effective, not closed)."""
    vid = version.get("id")
    if version.get("status") != "operative":
        return (f"the version {vid} is {version.get('status')}, so it cannot be chosen until it is in force; nothing "
                f"was recorded")
    if not version.get("effective_from") or day < version["effective_from"]:
        return f"the version {vid} is not in force until {version.get('effective_from')}; nothing was recorded"
    closed = version.get("closed_to_new_entities_from")
    if closed and day >= closed:
        return f"the version {vid} is closed to new choices from {closed}; nothing was recorded"
    return None


def _under_now(vsb_id: str, vid: str, when: str, path: Any = None) -> bool:
    """Review 1 of M38: whether the entity's terms at `when` are the version `vid` (a refused read is not)."""
    from agentic_core.economy import price_catalogue as _pc
    try:
        return _pc.terms_of(vsb_id, when, path)["version"] == vid
    except _pc.CatalogueRefused:
        return False


def record(vsb_id: str, vid: str, request_id: str, by: str, at: Optional[str] = None,
           path: Any = None) -> Dict[str, Any]:
    """Record one choice, or raise ChoiceRefused. Returns {"record", "added"} (added False for a repeated request)."""
    from agentic_core.config import StoreUnavailable, atomic_write_json, store_lock
    from agentic_core.economy import price_catalogue as _pc
    when = at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rid = str(request_id or "").strip()
    if not rid or len(rid) > 80:
        raise ChoiceRefused(422, "a choice names its request id (1 to 80 characters); nothing was recorded")
    try:
        v = _pc.version(vid, path)
    except _pc.CatalogueRefused as e:
        raise ChoiceRefused(503, e.said() + ". Nothing was recorded.")
    except KeyError:
        raise ChoiceRefused(422, f"the price catalogue holds no version {str(vid)[:80]!r}; nothing was recorded")
    why = choosable(v, when[:10])
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        try:
            d = _read()
        except StoreUnavailable as e:
            raise ChoiceRefused(503, f"{e}. Nothing was recorded.")
        same = [r for r in d["choices"] if isinstance(r, dict) and r.get("vsb_id") == vsb_id
                and r.get("request_id") == rid]
        if same:
            if same[0].get("version") != vid:
                raise ChoiceRefused(409, (f"the request id {rid!r} already recorded a choice of {same[0].get('version')} "
                                          f"for this entity; nothing was recorded"))
            return {"record": dict(same[0]), "added": False}
        if why and v.get("closed_to_new_entities_from") and v.get("status") == "operative" and _under_now(
                vsb_id, vid, when, path):
            #  review 1 of M38: a version closed to new entities stays in force for every entity under it (decision 5),
            #  so an entity under it now may choose it again before a choice it made of another version comes into
            #  force: the later choice for that month is the one in force, and the entity keeps its terms
            why = None
        if why:
            raise ChoiceRefused(409, why)
        #  review 2 of M30: a choice of the terms the entity is already under from that month changes nothing but
        #  would start its free months again (they count from a choice's month): refused, nothing recorded
        try:
            cur = _pc.terms_of(vsb_id, next_month(when), path)
        except _pc.CatalogueRefused as e:
            raise ChoiceRefused(503, e.said() + ". Nothing was recorded.")
        if cur["version"] == vid:
            raise ChoiceRefused(409, (f"this entity's terms are {vid} from {next_month(when)} already ({cur['says']}), "
                                      f"so choosing it changes nothing; nothing was recorded"))
        rec = {"choice_id": f"chc-{uuid.uuid4().hex[:16]}", "vsb_id": vsb_id, "version": vid,
               "digest": v["digest"], "request_id": rid, "by": str(by or ""), "at": when,
               "effective_from": next_month(when),
               "basis": ("the owner's choice of terms, in force from the first instant of the next UTC month, its free "
                         "months counted from that month; recorded, never edited; nothing is charged")}
        d["choices"].append(rec)
        atomic_write_json(p, d)
    return {"record": dict(rec), "added": True}


# ── W1786: an entity's first terms, kept across its leaving the roster ─────────────────────────────────────────────
KEPT_STORE = "pricing_terms_kept.json"


def _kept_path():
    from agentic_core.config import data_path
    return data_path(KEPT_STORE)


def _kept_read() -> Dict[str, Any]:
    """The kept-terms store, whole, or StoreUnavailable (never read as "nothing kept"); one not yet written is empty."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    p = _kept_path()
    d = read_json_strict(p, {"kept": {}}, expect=dict)
    kept = d.get("kept") if isinstance(d, dict) else None
    if not isinstance(kept, dict) or not all(
            isinstance(k, str) and isinstance(v, dict) and isinstance(v.get("had_born_under"), bool)
            and (isinstance(v.get("born_under"), dict) or (not v["had_born_under"] and v.get("born_under") is None))
            and isinstance(v.get("kept_at"), str) and _INSTANT.match(v["kept_at"]) for k, v in kept.items()):
        raise StoreUnavailable(p, "it is not a record of kept terms in its shape")
    return d


def kept_terms(vsb_id: str) -> Optional[Dict[str, Any]]:
    """The first terms kept for an entity that left the roster, or None; StoreUnavailable when it cannot be read whole."""
    rec = _kept_read()["kept"].get(str(vsb_id))
    return dict(rec) if rec else None


def keep_first_terms(vsb_id: str, record: Dict[str, Any]) -> Dict[str, Any]:
    """Called by living_vsbs.deregister before the roster row goes: the row's born_under (or that it had none) is kept,
    the first time only (a second leaving keeps the first terms). Raises StoreUnavailable, so the row is not removed
    while its terms cannot be kept."""
    from agentic_core.config import atomic_write_json, store_lock
    p = _kept_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        d = _kept_read()
        have = d["kept"].get(str(vsb_id))
        if have:
            return dict(have)
        had = isinstance(record, dict) and "born_under" in record
        rec = {"born_under": record.get("born_under") if had else None, "had_born_under": had,
               "kept_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "basis": ("the terms this entity was made under, kept when it left the roster (W1786): a later "
                         "registration of the same entity is made under them, never under the version open that day "
                         "(decision 5: an existing entity keeps its terms unless its owner chooses)")}
        if had and not isinstance(rec["born_under"], dict):
            #  a record whose born_under is not a stamp is not read as one (terms_of refuses it): kept as unread
            rec.update(born_under={"version": None, "digest": None, "at": None, "kept_terms_unread": True,
                                   "basis": "its record carried a born_under that was not a stamp"})
        d["kept"][str(vsb_id)] = rec
        atomic_write_json(p, d)
    return dict(rec)


def erase_kept(name: str) -> int:
    """retention.erase for the kept-terms store: it names an entity and a version, never a person, so nothing of a
    person is there to erase (0); read whole first, so a store that cannot be read is said, not passed over."""
    _kept_read()
    return 0


def erase_person(name: str) -> int:
    """retention.erase: the person's name in the choices they made becomes ERASED; each choice is kept."""
    from agentic_core.config import atomic_write_json, store_lock
    p = _path()
    if not name or not p.exists():
        return 0
    with store_lock(p):
        d = _read()
        n = 0
        for r in d["choices"]:
            if isinstance(r, dict) and r.get("by") == name:
                r["by"] = ERASED
                n += 1
        if n:
            atomic_write_json(p, d)
    return n

