"""THE MODEL-WORK TALLY AND THE FAIR-USE CEILING (W1784, merged round M34; P5.2 and P3.32).

THE TALLY (FU-1975: "No per-entity monthly figure of model work exists, so no allowance can be computed"). The one
producer, operational_excellence.record_outcome, hands every model attempt it records to this module, beside the
work budget's spend and in the same nest rule (W847: only the outermost run of a nest spends, so an attempt is
counted once). add() writes, under the tally store's lock,

    owners[owner][entity][YYYY-MM, the UTC month of the attempt][model class]
        = {calls, external_calls, tokens, micro_usd, uncounted}

- an external attempt's cost is priced at the catalogue's model_prices (price_catalogue.price_run): the provider's
  per-token prices as verified at its page on a date, by class; the platform classes no model, so a run is priced at
  the dearest listed class, and a run reporting one tokens total at the output rate: each an upper bound against that
  reading, said in the cell's basis;
- the floor and a local model cost nothing: their attempts are counted as calls at zero (the floor's rows are the
  orchestrator's throttled floor rows, W458);
- an external attempt whose server reported no count (a timeout, an error, a cancelled stream, a server that sends no
  usage) is counted in `uncounted` and priced at a bound, never at 0 (review 2 of M34): the most output a call asks
  for (GATEWAY_MAX_TOKENS, as the gateway reads it) at the dearest verified output rate (uncounted_bound); its input is
  not known, so the cell's figure is still at least what it says, and says so. Unpriced, such calls never reached the
  ceiling: an entity whose calls all came back uncounted went out without limit;
- a Domain or QEP call adds nothing at all (free always, P5.16): it is known by its agent (free_call), read where the
  gateway makes the call (call_scope) or from a streamed attempt's own resource name;
- an attempt for no entity (no run around it named one, and no caller marked one: entity_work) is no entity's work and
  is counted in no entity's figure;
- the store is read strictly: one that cannot be read whole is NOT READ, never 0, and is kept byte for byte (nothing
  written over it); every reader says so.

THE CEILING (FU-1978: "No fair-use ceiling exists for an entity's external model work"). ceiling(agent) is the
gateway's one check, read only with the external switch on (model_resource.external_allowed, read, never set): for a
call made for an entity (entity_work) whose terms (price_catalogue.terms_of) carry an allowance (v2's), when the
entity's month's figure is at or over the limit, or the tally cannot be read, or the entity's terms cannot be read, it
answers why, and the gateway keeps the call on the platform (data_class.kept_here): the local model or the floor
serves, and the answer carries the sentence. A Domain or QEP call is never routed by it, nor a v1 entity (no
allowance), nor a call for no entity. It refuses nothing, bills nothing and charges nothing: a birth or a division
still completes, on the platform's own model.

Nothing here charges, bills or posts anything; nothing sets a switch. Figures are integers (micro-units of a US
dollar), priced by Decimal; no float.
"""
from __future__ import annotations

import contextlib
import contextvars
import logging
import os
import re
import time
from datetime import datetime, timezone
from typing import Any, Dict, Iterator, List, Optional

from agentic_core.config import StoreUnavailable, atomic_write_json, data_path, read_json_strict, store_lock

logger = logging.getLogger(__name__)

STORE = "model_usage_tally.json"
SCHEMA = "workstation.model_usage_tally/1"
NO_OWNER = "(no owner named)"
ERASED = "an erased account"
QEP_AGENT_WORDS = ("qep", "tajweed")          # the Quran Education Platform's agents (religious_domain, qep_*.py)
NOT_READ = "not read"
NOTHING_CHARGED = "nothing is charged: the tally measures the platform's own cost, and no usage is billed or refused"

_ENTITY: "contextvars.ContextVar[Optional[str]]" = contextvars.ContextVar("w1784_entity_work", default=None)
_FREE: "contextvars.ContextVar[Optional[str]]" = contextvars.ContextVar("w1784_free_call", default=None)


UNCOUNTED_MAX_TOKENS = 4096        # the gateway's own default for GATEWAY_MAX_TOKENS (gateway.py, orchestrator.py)


def uncounted_bound() -> int:
    """The tokens an external call whose server reported no count is priced at (review 2 of M34): the most output a call
    asks for, read as the gateway reads it (GATEWAY_MAX_TOKENS, default 4096); an unreadable or non-positive setting
    reads as the default. Priced as a tokens-only run, at the output rate of the dearest verified class."""
    try:
        n = int(os.getenv("GATEWAY_MAX_TOKENS", str(UNCOUNTED_MAX_TOKENS)))
    except ValueError:
        return UNCOUNTED_MAX_TOKENS
    return n if n > 0 else UNCOUNTED_MAX_TOKENS


class TallyUnread(Exception):
    """The tally store could not be read whole: its figure is not known (never read as 0)."""


def _path():
    return data_path(STORE)


def month_of(at: Any = None) -> str:
    """The UTC calendar month (YYYY-MM) of an instant: epoch seconds, an aware datetime, or now."""
    if at is None:
        at = time.time()
    if isinstance(at, datetime):
        if at.tzinfo is None:
            raise ValueError("a time with no offset names no instant")
        return at.astimezone(timezone.utc).strftime("%Y-%m")
    return datetime.fromtimestamp(float(at), timezone.utc).strftime("%Y-%m")


def free_call(agent: Any) -> Optional[str]:
    """Why a call is free and counted against no allowance (a Domain's or the Quran Education Platform's), else None.
    A Domain call is known by its agent's first word, a Domain of the taxonomy (care_planner, law_analyst ...); a QEP
    call by qep_ or tajweed_."""
    from agentic_core.taxonomy import DOMAINS
    a = str(agent or "").strip().lower()
    first = a.split("_", 1)[0]
    if first in DOMAINS:
        return f"a {first} Domain call: every Domain is free always and counts against no allowance"
    if first in QEP_AGENT_WORDS:
        return "a Quran Education Platform call: QEP is free always and counts against no allowance"
    return None


@contextlib.contextmanager
def entity_work(vsb_id: Any) -> Iterator[None]:
    """Mark the calls made inside as an entity's own work: the tally books an attempt no run names an entity for to
    this one, and the ceiling reads this entity's allowance. None or "" marks nothing."""
    v = str(vsb_id if vsb_id is not None else "").strip()
    if not v or v == "workstation":
        yield
        return
    tok = _ENTITY.set(v[:120])
    try:
        yield
    finally:
        _ENTITY.reset(tok)


@contextlib.contextmanager
def call_scope(agent: Any) -> Iterator[None]:
    """The gateway's call, as the tally sees it: a free call (free_call) is marked, so its attempts add nothing."""
    why = free_call(agent)
    if not why:
        yield
        return
    tok = _FREE.set(why)
    try:
        yield
    finally:
        _FREE.reset(tok)


def piece(kind: str, resource: str, served_by: Any, is_external: bool, tokens: Optional[int]) -> List[Dict[str, Any]]:
    """What one recorded run adds to the tally: a model attempt is one piece (empty for anything else, for a free call,
    and for a caller's claim, which record_outcome never hands here)."""
    if kind != "model_attempt":
        return []
    res = str(resource or "")
    if _FREE.get() or (res.startswith("stream:") and free_call(res.split(":", 1)[1])):
        return []
    return [{"served_by": str(served_by or "native"), "is_external": bool(is_external),
             "tokens": tokens if isinstance(tokens, int) and not isinstance(tokens, bool) and tokens >= 0 else None,
             "entity": _ENTITY.get(), "at": time.time()}]


def _read() -> Dict[str, Any]:
    """The tally, strictly: a store that cannot be read whole, or whose shape is not the tally's, raises TallyUnread."""
    try:
        doc = read_json_strict(_path(), {"schema": SCHEMA, "owners": {}}, expect=dict)
    except StoreUnavailable as e:
        raise TallyUnread(str(e)) from None
    owners = doc.get("owners")
    if doc.get("schema") != SCHEMA or not isinstance(owners, dict):
        raise TallyUnread("the tally's store is not the tally's shape")
    for o in owners.values():
        if not isinstance(o, dict) or not all(
                isinstance(ms, dict) and all(isinstance(cs, dict) and all(
                    isinstance(c, dict) and all(type(c.get(k)) is int and c[k] >= 0
                                                for k in ("calls", "external_calls", "tokens", "micro_usd", "uncounted"))
                    for c in cs.values()) for cs in ms.values()) for ms in o.values()):
            raise TallyUnread("a figure in the tally's store is not a whole count")
    return doc


def add(owner_id: Any, vsb_id: Any, pieces: List[Dict[str, Any]]) -> str:
    """Add what a run's attempts cost to the entity's month and class, under the store's lock; never raises. Returns
    what was done, in words (the producer keeps it nowhere; the guard reads it)."""
    try:
        work = [p for p in (pieces or []) if isinstance(p, dict)]
        if not work:
            return "nothing to add"
        from agentic_core.economy import price_catalogue as _pc
        try:
            prices = _pc.model_prices()
        except _pc.CatalogueRefused:
            prices = None
        with store_lock(_path()):
            try:
                doc = _read()
            except TallyUnread as e:
                logger.error("model work was NOT tallied: the tally could not be read whole (%s); it is kept as found",
                             e)
                return "not added: the tally could not be read whole, and it is kept as found"
            from agentic_core.made_files import named_has_ended
            if named_has_ended(owner_id):                # FU-3826 - erased while the run went on: counted as erase() counts
                owner_id = ERASED
                vsb_id = vsb_id if not vsb_id or re.fullmatch(r"vsb-[\w-]+", str(vsb_id)) else "[erased]"
            added = 0
            for p in work:
                vid = str(vsb_id or p.get("entity") or "").strip()
                if not vid or vid == "workstation":
                    continue
                owner = str(owner_id or "").strip() or NO_OWNER
                cell_cls, cost, counted = ("floor" if p["served_by"] == "native" else "local"), 0, True
                if p["is_external"]:
                    if prices is None:
                        cell_cls, counted = "unpriced", False
                    elif p["tokens"] is None:
                        #  review 2 of M34 (decision 3): no count is priced at a bound, never 0
                        r = _pc.price_run(None, uncounted_bound(), prices)
                        cell_cls, cost, counted = r["model_class"], r["micro_usd"], False
                    else:
                        r = _pc.price_run(None, p["tokens"], prices)
                        cell_cls, cost = r["model_class"], r["micro_usd"]
                cells = doc["owners"].setdefault(owner, {}).setdefault(vid[:120], {}).setdefault(
                    month_of(p.get("at")), {})
                c = cells.setdefault(cell_cls, {"calls": 0, "external_calls": 0, "tokens": 0, "micro_usd": 0,
                                                "uncounted": 0})
                c["calls"] += 1
                c["external_calls"] += 1 if p["is_external"] else 0
                c["tokens"] += p["tokens"] if (counted and p["tokens"] is not None) else 0
                c["micro_usd"] += cost
                c["uncounted"] += 0 if counted else 1
                added += 1
            if not added:
                return "nothing added: no attempt was made for an entity"
            atomic_write_json(_path(), doc)
            return f"added {added} attempt(s)"
    except Exception as e:                               # noqa: BLE001 - accounting never breaks the work
        logger.error("model work was NOT tallied (%s)", type(e).__name__)
        return f"not added ({type(e).__name__})"


def entity_month(vsb_id: str, month: str) -> Dict[str, Any]:
    """The entity's figure for a UTC month, summed over the owners whose runs named it and over the classes: micro-units
    counted, calls, external calls and uncounted external calls. Raises TallyUnread when the store cannot be read."""
    doc = _read()
    tot = {"micro_usd": 0, "calls": 0, "external_calls": 0, "uncounted": 0, "by_class": {}}
    for o in doc["owners"].values():
        for cls, c in ((o.get(str(vsb_id)) or {}).get(month) or {}).items():
            for k in ("micro_usd", "calls", "external_calls", "uncounted"):
                tot[k] += c[k]
            b = tot["by_class"].setdefault(cls, {"micro_usd": 0, "calls": 0})
            b["micro_usd"] += c["micro_usd"]
            b["calls"] += c["calls"]
    return tot


USED = ("this entity's included AI work for {month} (UTC) is used; its own work runs on the platform's own model "
        "until the month ends; nothing is charged")
UNREAD = ("this entity's tally of AI work for {month} (UTC) could not be read, so its included AI work is not known "
          "to have room; its own work runs on the platform's own model; nothing is charged")
#  review 1 of M34: the limit rests on two figures nobody ruled (the share, UNRULED, and the exchange rate, ASSUMED), and
#  the share, the offer it is a share of and the rate together give the operating price, which only an administrator is
#  shown (decision 2): an account is told the limit and that it is unruled, an administrator also the figures under it
LIMIT_IS = ("a design figure of the pricing wave, not ruled by the Owner: a share of a price that is itself a hypothesis "
            "under test, at an ASSUMED exchange rate")
TERMS_UNREAD = ("this entity's price terms could not be read, so whether its included AI work is used is not known; "
                "its own work runs on the platform's own model; nothing is charged")


def ceiling(agent: Any = None, at: Any = None) -> Optional[Dict[str, Any]]:
    """THE CEILING'S ONE CHECK, for the gateway: None when nothing is kept (the switch off, a free call, no entity, a
    version with no allowance, a month with room); else {why, month, vsb_id, ...}, and the gateway keeps the call on
    the platform with `why` as its reason. It never refuses: a kept call is served by the local model or the floor."""
    from agentic_core.ai.native import model_resource as _mr
    if not _mr.external_allowed():                      # the Owner's switch, read here and never set
        return None
    if free_call(agent):
        return None
    vid = _ENTITY.get()
    if not vid:
        return None
    month = month_of(at)
    from agentic_core.economy import price_catalogue as _pc
    try:
        t = _pc.terms_of(vid, at if isinstance(at, (str, datetime)) else None)
        lim = _pc.allowance(_pc.version(t["version"]))
    except (_pc.CatalogueRefused, KeyError) as e:
        return {"vsb_id": vid, "month": month, "kept": True, "why": TERMS_UNREAD, "terms": NOT_READ,
                "reason": str(e)[:200]}
    if lim is None:
        return None
    try:
        used = entity_month(vid, month)
    except TallyUnread as e:
        return {"vsb_id": vid, "month": month, "kept": True, "why": UNREAD.format(month=month), "tally": NOT_READ,
                "reason": str(e)[:200], "version": t["version"]}
    if used["micro_usd"] >= lim["limit_micro_usd"]:
        return {"vsb_id": vid, "month": month, "kept": True, "why": USED.format(month=month), "version": t["version"],
                "used_micro_usd": used["micro_usd"], "limit_micro_usd": lim["limit_micro_usd"]}
    #  G127 (G129 merged; FU-3230) - FAIR USE IN UNITS beside the limit: past the entity's included outside-model calls
    #  or tokens (units.ALLOWANCE, unruled) its own work falls back to the native floor, said; never billed, never refused
    from agentic_core.economy import units as _units
    kept = _units.units_ceiling(vid, month)
    if kept:
        return {**kept, "version": t["version"]}
    return None


def usage_of(vsb_id: str, month: Optional[str] = None, admin: bool = False) -> Dict[str, Any]:
    """The month's tally for an entity against its allowance, for its owner (GET /api/v1/pricing/usage/{vsb_id}): the
    figure and how it was counted, or NOT READ with why; the limit when the entity's terms carry one, else none, always
    said to be unruled (LIMIT_IS); the share, the offer and the exchange rate under it for an administrator only (with
    the limit they give the operating price, decision 2)."""
    from agentic_core.economy import price_catalogue as _pc
    m = month or month_of()
    out: Dict[str, Any] = {"vsb_id": vsb_id, "month": m, "unit": "micro-units of a US dollar (1,000,000 = 1 US dollar)",
                           "usage_says": NOTHING_CHARGED}
    try:
        t = _pc.terms_of(vsb_id)
        lim = _pc.allowance(_pc.version(t["version"]))
        out["terms"] = {"version": t["version"], "source": t["source"], "says": t["says"]}
        out["allowance"] = ({"limit_micro_usd": lim["limit_micro_usd"], "limit_is": LIMIT_IS,
                             "past_the_limit": lim["past_the_limit"], "never_counted": lim["never_counted"],
                             **({"share_in_words": lim["share_in_words"], "share_is": lim["share_is"],
                                 "of_offer": lim["of_offer"], "usd_per_gbp": lim["usd_per_gbp"],
                                 "usd_per_gbp_is": lim["usd_per_gbp_is"]} if admin else {})} if lim else None)
        out["allowance_says"] = ("these terms include AI work up to a limit each UTC month (" + LIMIT_IS + "); past it "
                                 "the entity's own work runs on the platform's own model" if lim else
                                 "these terms carry no allowance: the month's figure is measured and nothing is routed "
                                 "by it")
    except (_pc.CatalogueRefused, KeyError) as e:
        out["terms"], out["allowance"] = NOT_READ, None
        out["allowance_says"] = f"the entity's terms could not be read ({str(e)[:160]})"
    try:
        u = entity_month(vsb_id, m)
        out["tally"] = u
        out["tally_says"] = (f"at least this: {u['uncounted']} external call(s) whose server reported no count are each "
                             f"priced at a bound (the most output a call asks for, at the dearest verified output "
                             f"rate), their input not known" if u["uncounted"] else
                             "every external call priced at the dearest per-token rate of the provider's verified "
                             "prices (an upper bound)")
    except TallyUnread as e:
        out["tally"] = NOT_READ
        out["tally_says"] = f"the tally could not be read ({str(e)[:160]}); it is not read as 0"
    #  G127 (G129 merged; FU-3230) - the month's fair use in units, and what happens past it: the native floor, said
    from agentic_core.economy import units as _units
    out["fair_use"] = _units.fair_use(vsb_id, m)
    al = out.get("allowance")
    out["said"] = (f"this month's AI work could not be read for {m} (UTC); it is not read as 0" if out["tally"] == NOT_READ
                   else f"{out['tally']['micro_usd']} of {al['limit_micro_usd']} micro-units of a US dollar of included "
                        f"AI work used in {m} (UTC); the limit is unruled, " + LIMIT_IS if al else
                   f"{out['tally']['micro_usd']} micro-units of a US dollar of AI work measured in {m} (UTC); these "
                   f"terms carry no allowance")
    return out


def erase(name: str) -> Dict[str, Any]:
    """retention.erase: an account's name is replaced in the tally by "an erased account" (its figures merged there):
    an entity's month's figure is its allowance's measure, so the figures are kept and the name is not. A store that
    cannot be read raises StoreUnavailable (the erasure then stops and says so)."""
    with store_lock(_path()):
        try:
            doc = _read()
        except TallyUnread as e:
            raise StoreUnavailable(_path(), str(e)) from None
        mine = doc["owners"].pop(str(name), None)
        if mine is None:
            return {"erased": 0}
        dest = doc["owners"].setdefault(ERASED, {})
        n = 0
        for vid, months in mine.items():
            vid = vid if re.fullmatch(r"vsb-[\w-]+", vid) else "[erased]"     # FU-3826 - a scope the person typed
            for m, cells in months.items():
                for cls, c in cells.items():
                    d = dest.setdefault(vid, {}).setdefault(m, {}).setdefault(
                        cls, {"calls": 0, "external_calls": 0, "tokens": 0, "micro_usd": 0, "uncounted": 0})
                    for k in d:
                        d[k] += c[k]
                    n += 1
        atomic_write_json(_path(), doc)
        return {"erased": n}


def export(name: str) -> Dict[str, Any]:
    """An account's own rows of the tally (by the name its runs were booked under)."""
    try:
        doc = _read()
    except TallyUnread as e:
        return {"tally": NOT_READ, "why": str(e)[:200]}
    return {"tally": doc["owners"].get(str(name)) or {}}
