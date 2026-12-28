"""
Capital Fund & Marketplace API.

Manages the virtual capital allocation system for the VSB ecosystem:
- Capital Fund: allocate, track, and report on virtual capital
- Marketplace: list, discover, and transact VSB products/services

  GET  /api/v1/fund/status          — fund health and allocation overview
  POST /api/v1/fund/allocate        — REQUEST an allocation to a registered entity or a project: held at
                                       Change Control, applied only after an explicit approval (FU-794)
  GET  /api/v1/fund/portfolio       — portfolio view of all allocations
  POST /api/v1/fund/report          — AI-generated fund performance report
  (the parallel marketplace routes this file once carried are RETIRED — W444; the real,
   §11-screened marketplace lives in agentic_core/api/marketplace.py)
  POST /api/v1/marketplace/value    — AI valuation for a product/service
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from agentic_core.config import atomic_write_json, data_path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from agentic_core.auth.core import auth_enabled, get_current_user, user_can_access
from agentic_core.auth import owner_ids as _oi3102                     # W3102 - the asker by account id

from agentic_core.ai.figures_rule import SAID_TO_THE_MODEL as _FIGURES   # G155 (FU-3443): no invented figure
from agentic_core.ai.gateway import gateway
from agentic_core.organism.biobus import biobus
from agentic_core.api._ai_provenance import (reply_evidence as _reply_evidence)   # W727

router = APIRouter(prefix="/api/v1", tags=["capital-fund"])

#  W1698 (FU-1994 part 2) - WHAT THE FUND'S STATUS NAMES. With sign-in on, the entities named by id on GET
#  /fund/status - which set the most aside for the fund, and whose ledger could not be read - are the caller's own
#  (W1075's entity_for_caller), and every one to an administrator; with sign-in off every one, as before. What every
#  signed-in account reads alike there, and why:
PLATFORM_WIDE = {
    "GET /api/v1/fund/status: total_capital, seed_capital_wst, contributed_wst, allocated, available, utilisation_pct,"
    " allocation_count, fund_health, organism": (
        "the shared Capital Fund's own figures, the pool every registered entity draws on and every person's page "
        "shows: its capital, seed and contributions, what is allocated and available, its health and the organism's "
        "posture; none names an entity or a person"),
    "GET /api/v1/fund/status: set_aside_wst, received_wst, set_aside_by_simulations_wst, set_aside_by_registered_wst,"
    " registration_not_known_wst, registered_not_received_wst, ledgers_counted": (
        "the reconciliation's totals over every ledger, as the fund's own figures are: what cycles set aside for the "
        "fund, what it received and how much of it simulations and registered entities set aside; sums and a count, "
        "naming no entity or person"),
    #  W1701 - the portfolio's own figures, beside the allocations, requests and reversals it lists a person (theirs)
    "GET /api/v1/fund/portfolio: total_capital, allocated, available, currency, store_incomplete,"
    " allocations_are_incomplete": (
        "the shared Capital Fund's own figures, as GET /fund/status gives them (its capital, what is allocated and "
        "available, its currency), and whether its store could be read whole; none names an entity, a project or a "
        "person"),
}

_FUND_STORE = data_path("capital_fund.json")


#  W814 (FU-877) - THE SECOND WITNESS. A missing store was read as first creation, so a deleted fund came back as a
#  new one of ten million and the next write made that permanent. This record says only THAT the fund was created
#  and when - never a balance - so a missing store can be told apart from one that never existed. It sits beside
#  the store (found from it, so a store moved for isolation takes its record with it).
def _created_record_path() -> Path:
    return _FUND_STORE.with_name(_FUND_STORE.stem + "_created.json")


def _created_record() -> dict | None:
    """The record that the fund was created, or None when there is none. A record that exists and cannot be read
    is still a witness: the fund was created, and only its date is unknown."""
    p = _created_record_path()
    if not p.exists():
        return None
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {"created_at": None}
    except Exception:
        return {"created_at": None, "record_unreadable": True}


def _record_created(created_at: str | None) -> None:
    """Write the record if it is not there. Best-effort and never raises: it runs after a save or a whole read
    has already succeeded, and the fund's own answer must not fail on its witness."""
    try:
        p = _created_record_path()
        if p.exists():
            return
        atomic_write_json(p, {
            "created_at": created_at or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "basis": ("the Capital Fund's store existed by this time. This record holds no balance: it "
                      "only lets a missing store be told apart from one that never existed (W814, FU-877)")})
    except Exception:
        pass


def _missing_store_problem(record: dict) -> str:
    _when = (f" on {record['created_at']}" if record.get("created_at") else
             " (its record exists and could not be read, so when is not known)" if record.get("record_unreadable")
             else "")
    _q = sorted(_FUND_STORE.parent.glob(_FUND_STORE.stem + ".corrupt-*"))
    _qtxt = f"; a quarantined copy is at {_q[-1].name}" if _q else ""
    return (f"the capital fund was created{_when} (recorded in {_created_record_path().name}) and its store is "
            f"not there: it was deleted or moved{_qtxt}. No balance is shown and none is reseeded - restore the "
            f"store, or remove {_created_record_path().name} to seed a new fund deliberately")


def _load_fund(strict: bool = False) -> dict:
    # W444 (comment corrected by the refuter round: load_json_tolerant recovers a truncated
    # tail but does NOT quarantine) — on unrecoverable corruption the corrupt file is now
    # RENAMED ASIDE (.corrupt-<id>) before the fresh pool takes over, so the shared WST
    # endowment can never be silently reset with the evidence destroyed.
    # §12 (W496, FU-119b) - a store that EXISTS and cannot be read is not a store that was never
    # set. Renaming the corrupt file aside preserved the evidence but the caller still received a
    # FRESH 10,000,000 WST pool, so a shared endowment could be reset to its seed and reported
    # HEALTHY with a utilisation of 0% - a silent reset presented as a healthy fund. A reader that
    # only reports (fund_status) may see the seeded pool as long as it says the store was quarantined;
    # a WRITER asks strictly and refuses, because writing back over a quarantined store is how the
    # reset becomes permanent.
    # W577 (FU-298) — the quarantine leg above was right and had a hole beside it: a store that
    # yields a RECOVERABLE PREFIX returns a dict, so it took this early return and was neither
    # quarantined nor disclosed. On this store the prefix is a set of money figures - total_capital,
    # allocated, available - and a dropped tail is dropped ALLOCATIONS, which makes the fund read as
    # having more available than it has. A writer refuses; a reader is told, on the dict it reads.
    from agentic_core.config import read_json_reported
    #  W814 (FU-877) - a missing store that the record says was created is refused to readers and writers alike
    if not _FUND_STORE.exists():
        _rec814 = _created_record()
        if _rec814 is not None:
            from agentic_core.config import StoreUnavailable
            raise StoreUnavailable(_FUND_STORE, _missing_store_problem(_rec814))
    d, _why = read_json_reported(_FUND_STORE, None) if _FUND_STORE.exists() else (None, None)
    if isinstance(d, dict):
        if not _why:
            _record_created(d.get("created_at"))     # W814 - a store made before the record gets one
        if _why:
            if strict:
                from agentic_core.config import StoreUnavailable
                raise StoreUnavailable(_FUND_STORE, (
                    f"{_why}; nothing was allocated or contributed, because writing back a partial "
                    f"fund is how a dropped allocation becomes permanent"))
            d = dict(d)
            d["store_incomplete"] = _why
            d["balances_are_incomplete"] = True
            d["balances_basis"] = (
                "the fund store could not be read whole, so allocations recorded after the readable "
                "part are MISSING - `allocated` may be understated and `available` OVERSTATED")
        return d
    _quarantined = None
    if _FUND_STORE.exists():
        try:
            _quarantined = _FUND_STORE.with_suffix(f".corrupt-{uuid.uuid4().hex[:8]}")
            _FUND_STORE.rename(_quarantined)
        except OSError:
            _quarantined = _FUND_STORE
        if strict:
            from agentic_core.config import StoreUnavailable
            raise StoreUnavailable(_FUND_STORE, (
                f"quarantined at {getattr(_quarantined, 'name', _quarantined)}; no balance was reset "
                f"to the seed - restore the store or have the Owner re-seed it deliberately"))
    return {
        "total_capital": 10_000_000,  # the Owner-set VIRTUAL endowment (no cycle or deposit funded it)
        "currency": "WST",            # Workstation Token
        "allocated": 0,
        "available": 10_000_000,
        "allocations": [],
        # W496 (FU-119a) - the seed is recorded AS a seed, so every reader can separate the Owner's
        # virtual endowment from what cycles actually contributed instead of presenting the sum as
        # "the real capital fund"
        "seed_capital_wst": 10_000_000,
        "seed_basis": ("an Owner-set virtual endowment recorded when the store was first created - no "
                       "cycle contribution, owner deposit or ledger entry funded it"),
        "seeded_store_quarantined": (str(getattr(_quarantined, "name", "")) or None),
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def _save_fund(fund: dict) -> None:
    _FUND_STORE.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(_FUND_STORE, fund)
    _record_created(fund.get("created_at"))          # W814 (FU-877) - the fund now exists, and that is recorded


#  merged round G56 (W1921, P6.11 clause 4; the Owner's rulings of 2026-11-29) - THE CENSUS OF WHAT NEVER JOINS THE
#  SHARED FUND: QEP keeps its own books as a trust (agentic_core/economy/qep_trust.py), so the fund takes no contribution
#  from QEP's trust or from an entity of QEP's form, and allocates nothing to the trust (recipient_known answers it as no
#  recipient). test_w1921_ holds both doors.
NEVER_JOINS_THE_FUND = {
    "qep-trust": "QEP's trust keeps its own books, never the shared Capital Fund (the Owner's rulings of 2026-11-29)",
    "entity_type:qep_waqf_trust": ("an entity of QEP's form gives QEP's money, which is never paid into the shared "
                                   "Capital Fund (the Owner's rulings of 2026-11-29)"),
}


def never_joins(vsb_id: str) -> "str | None":
    """Why this id never pays into, or draws from, the shared fund (G56), or None."""
    rid = str(vsb_id or "")
    if rid.strip().lower() in NEVER_JOINS_THE_FUND:
        return NEVER_JOINS_THE_FUND[rid.strip().lower()]
    try:
        from agentic_core.api.vsb import _load_vsb
        rec = _load_vsb(rid) if _SAFE_PROJECT_ID.fullmatch(rid) else None
    except Exception:                                    # noqa: BLE001 - an unread record is not QEP's form
        rec = None
    etype = (rec or {}).get("entity_type") or ((rec or {}).get("economy") or {}).get("entity_type")
    return NEVER_JOINS_THE_FUND.get(f"entity_type:{etype}") if etype else None


def contribute_from_cycle(vsb_id: str, amount_wst: float) -> dict:
    """§12 (W294) — an entity's waterfall `capital_fund` stage COMPOUNDS into the Sovereign Capital
    Fund (the 'energy storage' stage genuinely stores): the shared pool grows by the contribution,
    attributed + UEG-logged. Previously the stage only wrote a ledger row — three disconnected WST
    pools with no compounding endowment. Virtual WST only."""
    # W444 — the fund is shared WST accounting: the read-modify-write runs under the store
    # lock (heartbeat contributions raced /fund/allocate as last-writer-wins).
    from agentic_core.config import store_lock
    amt = round(float(amount_wst), 2)
    #  W658 (Owner ruling 2026-10-10) - the SHARED fund takes no contribution from a simulation. An unregistered
    #  scope's cycle used to compound its simulated share into the fund every registered entity draws on.
    from agentic_core.economy.living_vsbs import is_registered as _is_registered
    if not _is_registered(vsb_id):
        return {"vsb_id": vsb_id, "amount_wst": amt, "contributed": False,
                "reason": (f"'{vsb_id}' is not a registered living entity: its cycle is a simulation, and a "
                           f"simulation's share is not paid into the shared capital fund")}
    _qep = never_joins(vsb_id)
    if _qep:
        return {"vsb_id": vsb_id, "amount_wst": amt, "contributed": False, "reason": _qep}
    with store_lock(_FUND_STORE):
        # W496 (FU-119b) - a writer refuses rather than writing back over a quarantined store
        fund = _load_fund(strict=True)
        fund["total_capital"] = round(float(fund.get("total_capital", 0)) + amt, 2)
        fund["available"] = round(float(fund.get("available", 0)) + amt, 2)
        entry = {"vsb_id": vsb_id, "amount_wst": amt,
                 "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        fund["cycle_contributions"] = (fund.get("cycle_contributions") or [])[-199:] + [entry]
        fund["cycle_contributions_total_wst"] = round(
            float(fund.get("cycle_contributions_total_wst", 0)) + amt, 2)
        _save_fund(fund)
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({"type": "economy.capital_fund.contribution",
                         "vsb_id": vsb_id, "amount_wst": amt})
    except Exception:
        pass
    return entry



def set_aside_reconciliation(user: dict | None = None) -> dict:
    """W876 (FU-1006) - WHERE THE SHARES CYCLES SET ASIDE FOR THE FUND WENT, read from the stores and never guessed.

    Every ledger's capital_fund pot is what its cycles set aside for the fund; the fund keeps the running total it
    received (cycle contributions, retirements included). Read from the code, a share set aside and not received has
    three possible causes: the scope was not a registered entity, so its cycle was a simulation whose share is never
    paid in (the Owner's ruling of 2026-10-10, said on each such cycle since W658); the cycle ran before W294, when the
    stage only wrote a ledger row; or the write failed, which was silent until W814 and is said on the cycle since.
    The first is counted here by entity, as the roster reads now. The other two cannot be told apart from the stores,
    so what remains is said as not received, with both causes named.

    W1698 (FU-1994 part 2) - the totals are the whole fund's (PLATFORM_WIDE). The entities named by id - the largest
    set-asides and the ledgers that could not be read - are, to a person, their own entities only (W1075's
    entity_for_caller), and every one to an administrator, with sign-in off, or to a call from code that names no
    account."""
    from agentic_core.economy import ledger as _led876
    from agentic_core.economy.living_vsbs import is_registered as _reg876
    rows, unreadable = [], []
    for f in sorted(_led876._STORE.glob("*_ledger.json")):
        vsb = f.name[: -len("_ledger.json")]
        try:
            pot = round(float((((json.loads(f.read_text(encoding="utf-8")) or {}).get("balances") or {})
                               .get("capital_fund", 0.0)) or 0.0), 2)
        except Exception:                                # noqa: BLE001 - counted and named, never skipped silently
            unreadable.append(vsb)
            continue
        if pot <= 0:
            continue
        try:
            reg = bool(_reg876(vsb))
        except Exception:                                # the roster could not be read: not known, never "no"
            reg = None
        rows.append({"vsb_id": vsb, "set_aside_wst": pot, "registered": reg})
    #  review 2 of G08 (FU-2644) - a customer business's ledger is in no total, count or name here unless the caller
    #  reaches it (its owner, a member, or an administrator under a current grant: owner_ids.listed)
    from agentic_core.auth import owner_ids as _oi2644
    rows = _oi2644.listed_rows(user, rows)
    unreadable = _oi2644.listed_rows(user, unreadable)
    try:
        received = round(float((_load_fund() or {}).get("cycle_contributions_total_wst", 0) or 0), 2)
    except Exception as _e876:                           # noqa: BLE001 - said
        return {"known": False, "basis": f"the fund could not be read ({type(_e876).__name__}), so nothing is reconciled"}
    set_aside = round(sum(r["set_aside_wst"] for r in rows), 2)
    sims = round(sum(r["set_aside_wst"] for r in rows if r["registered"] is False), 2)
    unknown = round(sum(r["set_aside_wst"] for r in rows if r["registered"] is None), 2)
    registered = round(set_aside - sims - unknown, 2)
    not_received = round(max(registered - received, 0.0), 2)
    basis = (f"Cycles set aside {set_aside:,.2f} WST for the fund across {len(rows)} ledger(s), and the fund recorded "
             f"{received:,.2f} WST received. {sims:,.2f} WST was set aside by scopes that are not registered entities: "
             f"simulations, whose share is never paid in (ruled 2026-10-10). {registered:,.2f} WST was set aside by "
             f"registered entities, as the roster reads now, and {not_received:,.2f} WST of it is not recorded as "
             f"received: set aside before W294, when nothing was paid in, or a write that failed silently before W814. "
             f"The stores cannot tell those two apart.")
    if unknown:
        basis += f" For {unknown:,.2f} WST the roster could not be read, so whether its scope is registered is not known."
    #  W1698 - which entities are named: every one to an administrator, with sign-in off or to a call from code that
    #  names no account (user_can_access on a record naming no one); to a person, their own entities only
    everyone = user_can_access(user, None)
    if everyone:
        named, unread_named = rows, unreadable
    else:
        from agentic_core.api.vsb import entity_for_caller
        named = [r for r in rows if entity_for_caller(r["vsb_id"], user) is not None]
        unread_named = [v for v in unreadable if entity_for_caller(v, user) is not None]
    if unreadable and everyone:
        basis += f" {len(unreadable)} ledger(s) could not be read and are not counted: {', '.join(unreadable[:10])}."
    elif unreadable:
        basis += (f" {len(unreadable)} ledger(s) could not be read and are not counted"
                  + (f"; yours among them: {', '.join(unread_named[:10])}." if unread_named else "."))
    out = {"known": True, "set_aside_wst": set_aside, "received_wst": received,
           "set_aside_by_simulations_wst": sims, "set_aside_by_registered_wst": registered,
           "registration_not_known_wst": unknown, "registered_not_received_wst": not_received,
           "ledgers_counted": len(rows), "ledgers_unreadable": unread_named,
           "largest": sorted(named, key=lambda r: -r["set_aside_wst"])[:10], "basis": basis}
    if auth_enabled():
        out["named_basis"] = (
            "every ledger's entity: an administrator reads them all" if everyone else
            "your own entities only: the totals are every ledger's, and another person's entity is not named")
    return out



# ── Capital Fund ──────────────────────────────────────────────────────────────

def _organism_posture(advance_atp: bool = True) -> dict:
    """Read the living organism's current energy/economic posture (§8) — best-effort, read-only, so the
    Capital Fund reflects (and is governed by) the living system's state, not a detached ledger.
    W1737 (FU-1870) - GET /fund/status passes advance_atp=False: a read advances no simulator; the allocation
    (a POST that acts) keeps advancing it."""
    try:
        ctx = biobus.organism_context(advance_atp=advance_atp)
        # W492 (refutation) - composite_health is a BLEND with a simulated ATP term and, while no circuits
        # are tracked, a defaulted self-healing term. biobus already reports the measured-only figure and
        # per-term basis; dropping them here meant the fund page printed the blend as a measurement.
        _terms = ctx.get("composite_health_terms") or {}
        _unmeasured = {k: (t or {}).get("basis") for k, t in _terms.items()
                       if isinstance(t, dict) and t.get("measured") is False}
        _unmeasured_weight = sum(float((_terms.get(k) or {}).get("weight") or 0) for k in _unmeasured)
        return {"mode": ctx.get("mode"), "composite_health": ctx.get("composite_health"),
                "composite_health_measured_only": ctx.get("composite_health_measured_only"),
                "composite_health_unmeasured_weight": round(_unmeasured_weight, 3),
                # W494 (refutation) - the else-arm asserted "every term in this figure is measured"
                # whenever _terms was EMPTY, which is exactly the organism's error fallback: terms None,
                # composite_health 0.9, nothing measured at all. The fund reported a fallback constant
                # as fully measured. Absence of unmeasured terms is not evidence that terms were measured.
                "composite_health_measured_weight": ctx.get("composite_health_measured_weight"),
                "composite_health_basis": (
                    ctx.get("composite_health_basis")
                    or (f"NOT MEASURED - the organism context errored, so "
                        f"{ctx.get('composite_health')} is a fallback constant and no term was measured"
                        if not _terms else
                        f"a blend; {round(_unmeasured_weight * 100)}% of it is not measured "
                        f"({', '.join(sorted(_unmeasured))})" if _unmeasured else
                        "every term in this figure is measured")),
                "atp_ratio": (ctx.get("metabolic") or {}).get("atp_ratio"),
                #  W901 (FU-1112, S18.1) - the figure derived from the work budget, and whether a threshold reads it
                "energy_ratio": (ctx.get("metabolic") or {}).get("energy_ratio"),
                "energy_acts": bool((ctx.get("metabolic") or {}).get("energy_acts")),
                "energy_basis": (ctx.get("metabolic") or {}).get("energy_basis"),
                #  W1765 (OWNER RULING 2026-11-22) - whose figure it is, as the work budget says it
                "energy_scope": (ctx.get("metabolic") or {}).get("energy_scope"),
                "energy_scope_said": (ctx.get("metabolic") or {}).get("energy_scope_said")}
    except Exception:
        return {}


def _load_fund_or_503() -> dict:
    """W814 (FU-877) - a reader's load: a fund that cannot be known answers 503 in the store's own words, never a
    seeded pool presented as this fund."""
    from agentic_core.config import StoreUnavailable
    try:
        return _load_fund()
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}")


@router.get("/fund/status")
async def fund_status(user: dict | None = Depends(get_current_user)):
    """Return Capital Fund health and overview, including the living organism's §8 posture. W1698 - the figures are the
    whole fund's (PLATFORM_WIDE); with sign-in on the reconciliation names the caller's own entities only. A call from
    code (the fabric's reading) passes no account and reads every one."""
    fund = _load_fund_or_503()
    #  review 2 of G08 (FU-2644) - a customer business's allocation is counted only for a caller who reaches it; the
    #  fund's own figures (total, allocated, available) are the platform's and stay whole
    from agentic_core.auth import owner_ids as _oi2644
    allocation_count = len(_oi2644.listed_rows(user if isinstance(user, dict) else None, fund.get("allocations", [])))
    utilisation = round(fund["allocated"] / fund["total_capital"] * 100, 1) if fund["total_capital"] else 0
    # §12 (W496, FU-119a) - the page captioned this "the real capital fund", and 10,000,000 of it is a
    # constant the loader seeds when no store exists. The seed and the contributions are reported
    # apart, so nothing has to be taken on the caption's word. A store written before W496 carries no
    # seed marker: the seed is then UNRECORDED rather than assumed to be zero or to be the whole pool.
    _seed = fund.get("seed_capital_wst")
    _contrib = round(float(fund.get("cycle_contributions_total_wst", 0) or 0), 2)
    _total = float(fund.get("total_capital") or 0)
    if _seed is None:
        _basis = (f"NOT RECORDED - this store predates the seed marker, so how much of the "
                  f"{_total:,.0f} WST pool was seeded rather than contributed is not known from it. "
                  f"{_contrib:,.2f} WST is recorded as cycle contributions.")
    else:
        _basis = (f"{float(_seed):,.0f} of {_total:,.0f} WST is an Owner-set VIRTUAL endowment that no "
                  f"cycle, deposit or ledger entry funded; {_contrib:,.2f} WST came from recorded cycle "
                  f"contributions. Virtual WST throughout - no real-money rail is enabled.")
    return {
        "total_capital": fund["total_capital"],
        "currency": fund["currency"],
        "allocated": fund["allocated"],
        "available": fund["available"],
        "utilisation_pct": utilisation,
        "allocation_count": allocation_count,
        "seed_capital_wst": _seed,
        "contributed_wst": _contrib,
        "capital_basis": _basis,
        #  W876 (FU-1006) - what cycles set aside for the fund, what it received, and where the rest went
        "set_aside_reconciliation": set_aside_reconciliation(user if isinstance(user, dict) else None),   # W1698
        "fund_health": "HEALTHY" if utilisation < 80 else "CONSTRAINED" if utilisation < 95 else "DEPLETED",
        # the health is a ratio of allocations to the POOL, and the pool is mostly the seed - so on a
        # freshly seeded store it cannot come out anything but HEALTHY
        "fund_health_basis": (
            f"allocations are {utilisation}% of the pool"
            + ("" if not _seed or _total <= 0 else
               f", and {round(float(_seed) / _total * 100)}% of that pool is the unfunded seed, so this "
               f"reading is mostly a ratio against a constant")),
        "store_quarantined": fund.get("seeded_store_quarantined"),
        # W577 (FU-298) — the loader learned this and the route built its own dict, so the fact died
        # one layer below the page. The consequence here is the W496 defect by another route: an
        # unreadable tail is dropped ALLOCATIONS, so `allocated` is understated, `utilisation_pct`
        # with it, and `fund_health` is computed FROM that ratio — which means a fund that may be
        # depleted reports HEALTHY. That inference is named rather than left for a reader to make.
        "store_incomplete": fund.get("store_incomplete"),
        "balances_are_incomplete": bool(fund.get("balances_are_incomplete")),
        "balances_basis": fund.get("balances_basis"),
        "fund_health_is_incomplete": bool(fund.get("balances_are_incomplete")),
        "fund_health_incomplete_basis": (
            "the fund store could not be read whole, so allocations recorded after the readable part "
            "are missing: `allocated` and `utilisation_pct` are both UNDERSTATED and this health "
            "reading is therefore OPTIMISTIC - it may say HEALTHY of a fund that is constrained"
            if fund.get("balances_are_incomplete") else None),
        "organism": _organism_posture(advance_atp=False),        # W1737 (FU-1870) - a read advances nothing
    }


#  FU-794 (Owner ruling 2026-10-11, plan item P2.39) - AN ALLOCATION IS GOVERNED.
#
#  Until this ruling the route below allocated any amount to any id: no gate, no Change Control hold, and the
#  id was not looked up. It now goes through the path every other material economic action already takes -
#  the economy's own gate (economy.governance._materiality_gate), which files a Change Control hold, keeps
#  one live record per action, and hands back an approval ONCE, by compare-and-set, when the action is run
#  again after the Owner's explicit decision. Nothing here decides anything and there is no second mechanism:
#    - a request files (or finds) the hold and answers "held"; the fund is not touched;
#    - only an explicit decision at Change Control approves it (the hold is CRITICAL: a review, a model's
#      marker and the organism-health rule can each only record a recommendation);
#    - the allocation is applied when the same allocation is requested again and the gate spends that
#      approval; the applied row names the change. Approving moves nothing by itself;
#    - a rejection applies nothing, and the same request is answered "rejected" until the action changes.
#  A request's state is never stored here: it is computed from the Change Control record every time it is read.
_SAFE_PROJECT_ID = __import__("re").compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}")

STATE_LABELS = {
    "held": "held - awaiting decision",
    "approved_not_applied": "approved - not applied yet: request the same allocation again to apply it",
    "applied": "approved and applied",
    "approval_spent": "approved - the approval was spent and no allocation is stored for it",
    "rejected": "rejected - nothing was allocated",
    "withdrawn": "withdrawn - nothing was allocated",
}
LEGACY_LABEL = "recorded before allocations were governed"


def recipient_known(recipient_id: str) -> dict:
    """WHO THE FUND MAY ALLOCATE TO: an id that EXISTS - a registered living entity, or a project in the
    project store. What is refused is only what cannot exist. Three answers, and the third is never given as
    either of the other two: known True (with its kind), known False, known None (a store could not be read).
    A lookup only: it refuses nothing, the route does."""
    rid = str(recipient_id or "")
    if never_joins(rid):                                 # G56 - the fund allocates nothing to QEP
        return {"known": False, "kind": None, "registered": False, "why_unknown": None, "never_joins": never_joins(rid)}
    registered, why = None, None
    try:
        from agentic_core.economy import living_vsbs as _lv
        registered = bool(_lv.is_registered(rid))
    except Exception as _err:                            # noqa: BLE001 - not known is said, never guessed
        why = type(_err).__name__
    project = False
    #  the project store is a directory of <id>.json files, so only an id that is ONE safe path segment is
    #  ever looked up in it; anything else cannot be a project id and never reaches the file system
    if registered is not True and _SAFE_PROJECT_ID.fullmatch(rid):
        try:
            from agentic_core.projects import api as _pj
            project = bool(_pj._path(rid).is_file())
        except Exception as _err:                        # noqa: BLE001
            project, why = None, (why or type(_err).__name__)
    if registered is True:
        known, kind = True, "entity"
    elif project is True:
        known, kind = True, "project"
    elif registered is None or project is None:
        known, kind = None, None
    else:
        known, kind = False, None
    return {"known": known, "kind": kind, "registered": registered, "why_unknown": why}


def _decision_of(c: dict) -> dict:
    """Who decided a change, read from its own audit trail - never from a request and never assumed."""
    ev = next((e for e in reversed((c or {}).get("audit_trail") or [])
               if isinstance(e, dict) and e.get("event") in ("approved", "rejected")), None)
    if ev is None:
        return {"decision": None, "decided_by": None, "decided_by_verified": None, "decided_at": None,
                "decision_source": None}
    return {"decision": ev.get("event"),
            "decided_by": ev.get("by"),
            "decided_by_verified": ev.get("by_verified"),
            "decided_at": ev.get("ts"),
            "decision_source": (c or {}).get("decision_source")}


def _request_view(c: dict, allocation: dict | None) -> dict:
    """One allocation request, as its Change Control record says it stands NOW. `allocation` is the stored
    allocation that names this change, when there is one."""
    from agentic_core.economy import governance as _gov
    st = c.get("status")
    if st in ("submitted", "under_review"):
        state, label = "held", STATE_LABELS["held"]
    elif st == "approved" and _gov._owner_decided(c):
        state, label = "approved_not_applied", STATE_LABELS["approved_not_applied"]
    elif st == "approved":
        #  an approval that is not an explicit decision releases nothing (the gate's own rule), so it is not
        #  reported as one
        state, label = "held", (STATE_LABELS["held"] + " (an approval that was not an explicit decision "
                                                        "releases nothing)")
    elif st == "implemented" and allocation:
        state, label = "applied", STATE_LABELS["applied"]
    elif st == "implemented":
        state, label = "approval_spent", STATE_LABELS["approval_spent"]
    elif st == "rejected":
        state, label = "rejected", STATE_LABELS["rejected"]
    else:
        state, label = "withdrawn", STATE_LABELS["withdrawn"]
    asked = c.get("fund_request") if isinstance(c.get("fund_request"), dict) else {}
    return {
        "cca_id": c.get("cca_id"), "state": state, "state_label": label, "change_status": st,
        "project_id": c.get("counterparty"), "project_name": asked.get("project_name"),
        "purpose": asked.get("purpose"), "domain": asked.get("domain"), "realm": asked.get("realm"),
        "amount": c.get("est_distributable_wst"),
        "requested_by": asked.get("requested_by"), "requested_by_verified": asked.get("requested_by_verified"),
        **_oi3102.carried_keys(asked),                   # W3102 - the asker's account id, as the request kept it
        "requested_at": asked.get("first_requested_at") or c.get("submitted_at"),
        "fund_available_at_request": asked.get("fund_available_at_request"),
        **_decision_of(c),
        "allocation_id": (allocation or {}).get("allocation_id"),
        "applied_amount": (allocation or {}).get("amount"),
    }


def _reversal_requests() -> tuple[list | None, str]:
    """W861 (FU-1005) - every reversal request, read from the Change Control records the fund's gate filed for it:
    its state, the allocation, the amount, the reason, who asked and when. None, with the reason, when the records
    could not be read: an unreadable list is never answered as an empty one."""
    try:
        from agentic_core.api import change_control as _cca
        from agentic_core.economy import governance as _gov
        rows = []
        for x in _cca._list_changes():
            if not str(x.get("title") or "").startswith(_gov.FUND_REVERSAL_HOLD_TITLE_PREFIX):
                continue
            c = _cca._load_change(x["cca_id"]) or {}
            if (c.get("vsb_id") != _gov.FUND_ENTITY_ID or not str(c.get("submitted_by") or "").startswith(
                    "economy:" + _gov.FUND_REVERSAL_SOURCE_PREFIX)):
                continue
            rq = c.get("reversal_request") if isinstance(c.get("reversal_request"), dict) else {}
            rows.append({"cca_id": c.get("cca_id"), "status": c.get("status"), "allocation_id": c.get("counterparty"),
                         "amount": c.get("est_distributable_wst"), "reason": rq.get("reason"),
                         "requested_by": rq.get("requested_by"), "requested_at": rq.get("requested_at")})
        return rows, ("every reversal request the fund's gate filed, as its Change Control record stands now; a "
                      "request moves nothing until it is approved and the same reversal is requested again")
    except Exception as _err:                            # noqa: BLE001 - said, never an empty list
        return None, f"the reversal requests could not be read ({type(_err).__name__})"


def _fund_requests(fund: dict) -> tuple[list | None, str]:
    """Every allocation request, newest first, read from the Change Control records the gate filed for the
    fund. (requests, basis) - requests is None, with the reason, when the records could not be read: an
    unreadable list is never answered as an empty one."""
    try:
        from agentic_core.api import change_control as _cca
        from agentic_core.economy import governance as _gov
        applied = {a.get("cca_id"): a for a in (fund.get("allocations") or [])
                   if isinstance(a, dict) and a.get("cca_id")}
        rows = []
        for x in _cca._list_changes():
            if (x.get("change_type") != "economy_material"
                    or not str(x.get("title") or "").startswith(_gov.FUND_HOLD_TITLE_PREFIX)):
                continue
            c = _cca._load_change(x["cca_id"])
            if (not c or c.get("vsb_id") != _gov.FUND_ENTITY_ID
                    or not str(c.get("submitted_by") or "").startswith("economy:" + _gov.FUND_SOURCE_PREFIX)):
                continue
            rows.append(_request_view(c, applied.get(c["cca_id"])))
        return rows, ("every Change Control record the fund's gate filed; each state is computed from that "
                      "record when this is read")
    except Exception as _err:                            # noqa: BLE001 - said, never an empty list
        return None, f"the allocation requests could not be read ({type(_err).__name__})"


def _allocation_row(a: dict) -> dict:
    """A stored allocation with what kind of record it is, COMPUTED when read. The stored row is not rewritten:
    one written before allocations were governed carries no change id, and says so here."""
    governed = bool(isinstance(a, dict) and a.get("cca_id"))
    return {**a, "record_state": "applied" if governed else "ungoverned_legacy",
            "record_state_label": STATE_LABELS["applied"] if governed else LEGACY_LABEL}


class AllocateRequest(BaseModel):
    project_id: str
    project_name: str
    amount: float
    purpose: str
    domain: str = "general"
    realm: str = "enterprise"


@router.post("/fund/allocate")
async def allocate_capital(req: AllocateRequest, user: dict | None = Depends(get_current_user)):
    """Request an allocation of virtual capital to a registered entity or a project (FU-794).

    The request moves nothing. It is held at Change Control until an explicit decision approves it, and it is
    applied - once - when the same allocation is requested again and the economy's gate spends that approval.

    W496 (FU-119b): the STRICT store read is the first thing this route does, before the amount, the recipient
    or the gate is looked at - a fund that cannot be read whole answers 503 and nothing else is said about the
    request. W444: every read-modify-write of the fund runs under the store lock."""
    from agentic_core.config import StoreUnavailable, store_lock as _sl
    with _sl(_FUND_STORE):
        try:
            fund = _load_fund(strict=True)
        except StoreUnavailable as e:
            # W496 (FU-119b) - the fund could not be read whole, so nothing was allocated and no
            # balance was reset to the seed. A 500 would have read as a bug; this says what happened.
            raise HTTPException(status_code=503, detail=f"{e}")
    #  the lock is released before the gate runs: the gate takes its own per-action lock and writes to the
    #  constitutional ledger, and the fund's lock must not be held across either
    return _allocate_governed(req, fund, user if isinstance(user, dict) else None)


def _energy_caution(posture: dict, amount: float, available: float) -> "str | None":
    """§8 survival instinct (advisory, virtual WST): restraint is flagged when the organism is energy-depleted and the
    tranche is a large fraction of the capital available BEFORE this draw. It decides nothing. W901 (FU-1112, S18.1):
    the energy is the work budget's remaining share while the budget is switched on, and the simulated ATP while it
    is off, and the caution names which."""
    acts = bool(posture.get("energy_acts")) and posture.get("energy_ratio") is not None
    energy = posture.get("energy_ratio") if acts else posture.get("atp_ratio")
    frac = amount / available if available else 1.0
    if isinstance(energy, (int, float)) and energy < 0.3 and frac > 0.25:
        what = "work budget left" if acts else "simulated ATP"
        return (f"§8 survival instinct: the organism is energy-depleted ({what} {energy:.0%}"
                + (f", {posture['energy_scope']}" if acts and posture.get("energy_scope") else "")  # W1765
                + f"); this tranche is {frac:.0%} of available capital. Consider a smaller tranche or deferring "
                  "until recovery.")
    return None


def _allocate_governed(req: "AllocateRequest", fund: dict, user: dict | None):
    import math
    from agentic_core.api import change_control as _cca
    from agentic_core.auth.core import auth_enabled, request_owner_id
    from agentic_core.config import StoreUnavailable, store_lock as _sl
    from agentic_core.economy import governance as _gov

    amount = round(float(req.amount), 2) if math.isfinite(float(req.amount)) else float("nan")
    if not math.isfinite(amount) or amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be positive.")
    if amount > fund["available"]:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient capital. Available: {fund['available']} WST, requested: {amount} WST."
        )

    #  THE RECIPIENT EXISTS, OR NOTHING IS FILED. Checked after the strict read and before the gate, so an id
    #  nothing knows never becomes a Change Control record somebody has to decide.
    pid = str(req.project_id)
    _shown = pid[:80]
    who = recipient_known(pid)
    #  W1701 - with sign-in on, a recipient that is another person's entity or project is answered as an id that names
    #  none, before anything is filed (W1075's rule for a record filed against an entity by a caller-named id); an
    #  administrator, sign-in off and a call from code that names no account, as before
    #  review 2 of G08 (FU-2644) - and an administrator's "any recipient" holds a customer business only under a grant
    from agentic_core.auth import owner_ids as _oi2644
    if who["known"] is True and not (user_can_access(user, None) and _oi2644.listed(user, pid)) \
            and not _recipient_is_yours(pid, user, {}):
        who = {**who, "known": False, "kind": None}
    if who["known"] is None:
        raise HTTPException(status_code=503, detail=(
            f"Whether '{_shown}' is a registered entity or a project could not be read ({who['why_unknown']}), "
            f"so the allocation was not requested: nothing was filed with Change Control and the fund is "
            f"unchanged."))
    if who["known"] is False:
        raise HTTPException(status_code=404, detail=(
            f"'{_shown}' is neither a registered entity nor a project, so there is nothing for the fund to "
            f"allocate to. Nothing was filed with Change Control and the fund is unchanged."))

    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    requester = request_owner_id(user, "single-user-mode")
    requester_verified = bool(auth_enabled() and user)
    _bound3102 = _requester_binding(requester, user, requester_verified)     # W3102 - the asker's account id

    # §8 survival instinct — the organism's posture is ADVISORY only (virtual WST): restraint is flagged when
    # the organism is energy-depleted and the tranche is a large fraction of remaining capital. It decides
    # nothing; the decision is Change Control's.
    posture = _organism_posture()
    caution = _energy_caution(posture, amount, fund["available"])     # W901 (FU-1112) - of capital BEFORE this draw

    #  THE GOVERNED PATH - the economy's own gate, with the fund as the actor and the recipient as the
    #  counterparty. It returns (held, consumed): held -> nothing may run; consumed -> an approval was spent
    #  for THIS allocation and bounds it. The fund's class has no threshold (economy.governance).
    held, consumed = _gov._materiality_gate(_gov.FUND_ENTITY_ID, amount,
                                            source=_gov.FUND_SOURCE_PREFIX + pid, counterparty=pid)

    if held is not None:
        cca_id = held.get("cca_id")
        rejected = held.get("status") == "rejected_by_change_control"
        record, request_recorded = None, None
        if cca_id and not rejected:
            #  what was asked, written onto the hold the gate filed - while it is still undecided only, so a
            #  record under review keeps exactly what its decider was shown
            asked = {"project_id": pid, "project_name": req.project_name, "purpose": req.purpose,
                     "domain": req.domain, "realm": req.realm, "amount": amount,
                     "requested_by": requester, "requested_by_verified": requester_verified, **_bound3102,
                     "requested_at": now, "recipient_kind": who["kind"],
                     "fund_available_at_request": fund["available"],
                     "currency": fund.get("currency")}

            def _note(fresh: dict) -> None:
                if fresh.get("status") != "submitted":
                    return
                _before = fresh.get("fund_request") if isinstance(fresh.get("fund_request"), dict) else {}
                fresh["fund_request"] = {**asked, "first_requested_at": _before.get("first_requested_at") or now}
            try:
                record = _cca._update_change(cca_id, _note)
                request_recorded = "recorded"
            except Exception as _note_err:               # noqa: BLE001 - said, never silent
                request_recorded = f"NOT recorded ({type(_note_err).__name__})"
        if record is None and cca_id:
            record = _cca._load_change(cca_id)
        view = _request_view(record, None) if record else None
        _state = "rejected" if rejected else "held"
        if rejected:
            _basis = (f"REJECTED, NOT ALLOCATED: Change Control record {cca_id} rejected exactly this allocation "
                      f"({amount} {fund.get('currency')} to '{_shown}'). Nothing was allocated and the fund's "
                      f"available figure is unchanged at {fund['available']}. It is asked again, as a fresh hold, "
                      f"when the allocation changes.")
        elif cca_id:
            _basis = (f"HELD, NOT ALLOCATED: this request is Change Control record {cca_id}. Nothing moves until "
                      f"an explicit decision approves it and the allocation is then requested again; the fund's "
                      f"available figure is unchanged at {fund['available']} {fund.get('currency')}.")
        else:
            _basis = ("HELD, NOT ALLOCATED: the governed path could not file or read a hold for this request, "
                      "and an allocation is never applied without one. The fund is unchanged.")
        return {
            "allocation_id": None,
            "applied": False,
            "amount": amount,
            "currency": fund["currency"],
            "remaining_available": fund["available"],
            "status": "rejected" if rejected else "held",
            "status_label": STATE_LABELS[_state],
            "cca_id": cca_id,
            "change": view,
            "organism": posture,
            "homeostasis_caution": caution,
            "governance": {"gate": "not applied", "change_control": _state, "cca_id": cca_id,
                           "recipient_registered": who["registered"], "recipient_kind": who["kind"],
                           "credited_to": None, "request_recorded": request_recorded,
                           "note": held.get("note"), "basis": _basis},
        }

    #  NOTHING IS APPLIED WITHOUT AN APPROVAL THE GATE SPENT FOR IT. The gate has no "proceed" answer for the
    #  fund; if it ever gave one, this refuses rather than allocating on it.
    if not consumed or not consumed.get("cca_id"):
        raise HTTPException(status_code=503, detail=(
            "The governed path returned neither a hold nor an approval for this allocation, so nothing was "
            "allocated: an allocation is applied only against an approved Change Control record."))
    cca_id, consume_id = consumed["cca_id"], consumed.get("consume_id")

    def _give_back(reason: str) -> str:
        """The approval was spent and the allocation did not happen: hand it back, and SAY what happened."""
        _r = _gov._restore_consumed_approval(consumed, vsb_id=_gov.FUND_ENTITY_ID, reason=reason)
        return (f"the approval {cca_id} was given back and can be applied again" if _r == "restored" else
                f"the approval {cca_id} was NOT given back ({_r}) and stays spent; a new request files a new hold")

    with _sl(_FUND_STORE):
        try:
            fresh = _load_fund(strict=True)
        except StoreUnavailable as e:
            raise HTTPException(status_code=503, detail=(
                f"{e}. Nothing was allocated; " + _give_back("the fund store could not be read whole") + "."))
        if amount > fresh["available"]:
            raise HTTPException(status_code=400, detail=(
                f"Insufficient capital. Available: {fresh['available']} WST, requested: {amount} WST. "
                f"Nothing was allocated; " + _give_back("the fund no longer holds the amount") + "."))
        approved = _cca._load_change(cca_id) or {}
        decided = _decision_of(approved)
        _by = decided.get("decided_by")
        _governance = {
            "gate": "not applied", "change_control": "approved", "cca_id": cca_id,
            "decided_by": _by, "decided_by_verified": decided.get("decided_by_verified"),
            "decided_at": decided.get("decided_at"), "decision_source": decided.get("decision_source"),
            "approved_amount": approved.get("est_distributable_wst"),
            "recipient_registered": who["registered"], "recipient_kind": who["kind"], "credited_to": None,
            "basis": (f"A GOVERNED RECORD: Change Control record {cca_id} was approved by "
                      + (f"'{_by}'" if _by else "a decider its record does not name")
                      + (" (an authenticated principal)" if decided.get("decided_by_verified") else
                         " (a name the platform did not check - authentication is off)")
                      + f" as an explicit decision, and this allocation spent that approval. It names "
                      + ("a registered entity" if who["kind"] == "entity" else f"the project '{_shown}'")
                      + ". No constitutional gate was applied. This route credited no entity's ledger: it "
                        "reduced the fund's available figure and did nothing else. Virtual WST."),
        }
        allocation_id = f"alloc-{uuid.uuid4().hex[:8]}"
        allocation = {
            "allocation_id": allocation_id,
            "project_id": req.project_id,
            "project_name": req.project_name,
            "amount": amount,
            "purpose": req.purpose,
            "domain": req.domain,
            "realm": req.realm,
            "status": "active",
            "cca_id": cca_id,
            "consume_id": consume_id,
            "requested_by": requester,
            "requested_by_verified": requester_verified,
            **_bound3102,
            "homeostasis_caution": caution,
            "governance": dict(_governance),
            "allocated_at": now,
        }
        fresh["allocated"] = round(float(fresh["allocated"]) + amount, 2)
        fresh["available"] = round(float(fresh["available"]) - amount, 2)
        fresh["allocations"].append(allocation)
        try:
            _save_fund(fresh)
        except Exception as _save_err:                   # noqa: BLE001 - the approval is not spent on nothing
            raise HTTPException(status_code=503, detail=(
                f"The fund store could not be written ({type(_save_err).__name__}). Nothing was allocated; "
                + _give_back("the fund store could not be written") + "."))

    #  the allocation is stored: the spent approval records that its action ran (never given back after this)
    _gov._mark_action_ran(consumed, _gov.FUND_ENTITY_ID, "capital fund allocation stored")

    #  W672 (ledger v16 R6.5) - the audit event, written after the save, so an event never describes an
    #  allocation that was not stored; whether it was recorded is said in the response. FU-794: it names the
    #  change that authorised it. (The request, the decision and the spend are already on the ledger from the
    #  gate and from Change Control - economy.materiality_hold_filed, cca.change_approved / cca.change_rejected,
    #  economy.materiality_approved_consumed - so none of them is written a second time here.)
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({"type": "economy.capital_fund.allocation", "allocation_id": allocation_id,
                         "project_id": req.project_id, "amount_wst": amount,
                         "recipient_registered": who["registered"], "gate": "not applied",
                         "change_control": "approved", "cca_id": cca_id, "consume_id": consume_id,
                         "decided_by": _by})
        _audit_event = "recorded"
    except Exception as _ueg_err:                        # noqa: BLE001 - said, never silent
        _audit_event = f"NOT recorded ({type(_ueg_err).__name__})"

    biobus.fire_signal(
        "motor", "fund.allocate",
        f"Capital allocated: {amount} WST → {req.project_name} [{req.domain}] (Change Control {cca_id})",
        0.8,
    )

    return {
        "allocation_id": allocation_id,
        "applied": True,
        "amount": amount,
        "currency": fresh["currency"],
        "remaining_available": fresh["available"],
        "status": "allocated",
        "status_label": STATE_LABELS["applied"],
        "cca_id": cca_id,
        "organism": posture,
        "homeostasis_caution": caution,
        "governance": {**_governance, "audit_event": _audit_event},
    }


#  W861 (FU-1005; OWNER RULING 2026-10-12) - AN ALLOCATION IS REVERSED BY A RECORDED REVERSAL. A reversal is a governed
#  action of its own class: requested with a reason, held at Change Control for a person's explicit decision whatever
#  its amount, applied once when it is requested again after approval. Applying it marks the allocation reversed - with
#  its reason, who asked, when and the change that released it - and returns its amount to the fund's available capital.
#  The allocation row is kept; nothing is deleted. Virtual WST only.
class ReverseAllocationRequest(BaseModel):
    reason: str = Field(min_length=12, max_length=2000)


@router.post("/fund/allocations/{allocation_id}/reverse")
async def reverse_allocation(allocation_id: str, req: ReverseAllocationRequest,
                             user: dict | None = Depends(get_current_user)):
    """Request the reversal of an ACTIVE allocation. Held at Change Control until a person approves it; applied -
    once - when the same reversal is requested again and the economy's gate spends that approval."""
    from agentic_core.api import change_control as _cca
    from agentic_core.auth.core import auth_enabled, request_owner_id
    from agentic_core.config import StoreUnavailable, store_lock as _sl
    from agentic_core.economy import governance as _gov
    _u = user if isinstance(user, dict) else None
    _shown = str(allocation_id)[:80]
    with _sl(_FUND_STORE):
        try:
            fund = _load_fund(strict=True)
        except StoreUnavailable as e:
            raise HTTPException(status_code=503, detail=f"{e}. Nothing was reversed.")
    target = next((a for a in fund.get("allocations", []) if a.get("allocation_id") == allocation_id), None)
    #  W1701 - with sign-in on, another person's allocation is answered as one that is not recorded, and nothing is
    #  filed; an administrator, sign-in off and a call from code that names no account, as before
    from agentic_core.auth import owner_ids as _oi2644
    if target is not None and not (user_can_access(_u, None) and _oi2644.listed(_u, target)) \
            and not _yours(target, _u, {}):                  # review 2 of G08 (FU-2644) - a customer's: a grant
        target = None
    if target is None:
        raise HTTPException(status_code=404, detail=f"No allocation '{_shown}' is recorded in the fund.")
    if target.get("status") != "active":
        raise HTTPException(status_code=409, detail=(
            f"Allocation '{_shown}' is {target.get('status')!r}, not active, so there is nothing to reverse."))
    amount = round(float(target.get("amount") or 0.0), 2)
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    requester = request_owner_id(_u, "single-user-mode")
    requester_verified = bool(auth_enabled() and _u)
    _bound3102 = _requester_binding(requester, _u, requester_verified)       # W3102 - the asker's account id
    held, consumed = _gov._materiality_gate(_gov.FUND_ENTITY_ID, amount,
                                            source=_gov.FUND_REVERSAL_SOURCE_PREFIX + allocation_id,
                                            counterparty=allocation_id)
    if held is not None:
        cca_id = held.get("cca_id")
        rejected = held.get("status") == "rejected_by_change_control"
        request_recorded = None
        if cca_id and not rejected:
            asked = {"allocation_id": allocation_id, "amount": amount, "reason": req.reason,
                     "project_id": target.get("project_id"), "project_name": target.get("project_name"),
                     "requested_by": requester, "requested_by_verified": requester_verified, "requested_at": now,
                     **_bound3102}

            def _note(fresh: dict) -> None:
                if fresh.get("status") == "submitted":
                    fresh["reversal_request"] = asked
            try:
                _cca._update_change(cca_id, _note)
                request_recorded = "recorded"
            except Exception as _note_err:               # noqa: BLE001 - said, never silent
                request_recorded = f"NOT recorded ({type(_note_err).__name__})"
        _basis = (
            (f"REJECTED, NOT REVERSED: Change Control record {cca_id} rejected this reversal. The allocation stays "
             f"active and the fund is unchanged.") if rejected else
            (f"HELD, NOT REVERSED: this request is Change Control record {cca_id}. Nothing moves until an explicit "
             f"decision approves it and the reversal is then requested again; the allocation stays active and the "
             f"fund's available figure is unchanged at {fund['available']} {fund.get('currency')}.") if cca_id else
            ("HELD, NOT REVERSED: the governed path could not file or read a hold for this reversal, and a reversal "
             "is never applied without one. The fund is unchanged."))
        return {"allocation_id": allocation_id, "applied": False, "status": "rejected" if rejected else "held",
                "amount": amount, "cca_id": cca_id, "available": fund["available"],
                "request_recorded": request_recorded, "basis": _basis, "real_money_moved": False}
    if not consumed or not consumed.get("cca_id"):
        raise HTTPException(status_code=503, detail=(
            "The governed path returned neither a hold nor an approval for this reversal, so nothing was reversed: "
            "a reversal is applied only against an approved Change Control record."))
    cca_id, consume_id = consumed["cca_id"], consumed.get("consume_id")

    def _give_back(reason: str) -> str:
        _r = _gov._restore_consumed_approval(consumed, vsb_id=_gov.FUND_ENTITY_ID, reason=reason)
        return (f"the approval {cca_id} was given back and can be applied again" if _r == "restored" else
                f"the approval {cca_id} was NOT given back ({_r}) and stays spent; a new request files a new hold")

    with _sl(_FUND_STORE):
        try:
            fresh = _load_fund(strict=True)
        except StoreUnavailable as e:
            raise HTTPException(status_code=503, detail=(
                f"{e}. Nothing was reversed; " + _give_back("the fund store could not be read whole") + "."))
        row = next((a for a in fresh.get("allocations", []) if a.get("allocation_id") == allocation_id), None)
        if row is None or row.get("status") != "active":
            raise HTTPException(status_code=409, detail=(
                f"Allocation '{_shown}' is no longer active, so nothing was reversed; "
                + _give_back("the allocation is no longer active") + "."))
        row["status"] = "reversed"
        row["reversal"] = {"reason": req.reason, "amount": amount, "reversed_at": now, "requested_by": requester,
                           "requested_by_verified": requester_verified, "cca_id": cca_id, "consume_id": consume_id}
        fresh["allocated"] = round(float(fresh["allocated"]) - amount, 2)
        fresh["available"] = round(float(fresh["available"]) + amount, 2)
        try:
            _save_fund(fresh)
        except Exception as _save_err:                   # noqa: BLE001 - the approval is not spent on nothing
            raise HTTPException(status_code=503, detail=(
                f"The fund store could not be written ({type(_save_err).__name__}). Nothing was reversed; "
                + _give_back("the fund store could not be written") + "."))
    _gov._mark_action_ran(consumed, _gov.FUND_ENTITY_ID, "capital fund reversal stored")
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({"type": "economy.capital_fund.reversal", "allocation_id": allocation_id,
                         "amount_wst": amount, "cca_id": cca_id, "consume_id": consume_id,
                         "requested_by": requester, "requested_by_verified": requester_verified})
        _audit = "recorded"
    except Exception as _ueg_err:                        # noqa: BLE001 - said, never silent
        _audit = f"NOT recorded ({type(_ueg_err).__name__})"
    return {"allocation_id": allocation_id, "applied": True, "status": "reversed", "amount": amount,
            "cca_id": cca_id, "available": fresh["available"], "allocated": fresh["allocated"],
            "audit_event": _audit, "real_money_moved": False,
            "basis": (f"REVERSED (VIRTUAL): Change Control record {cca_id} approved this reversal and was spent on "
                      f"it. {amount} {fresh.get('currency')} returned to the fund's available capital; the "
                      f"allocation is kept, marked reversed, with its reason. No real money moved.")}


#  W1701 (the Owner's ruling of 2026-11-28, decision 3, with W1698's high row) - WHOSE AN ALLOCATION IS. With sign-in on,
#  GET /fund/portfolio lists a person the allocations and allocation requests that are theirs, and the reversal requests
#  of those allocations, and POST /fund/report names only theirs among the largest allocations in its prompt. An
#  allocation or a request is a person's when they asked for it (requested_by, which the server stamps with the
#  signed-in account, requested_by_verified) or when the recipient it names is their own entity (W1075's
#  entity_for_caller) or their own project (the project store's scoped read). by_domain and by_realm sum theirs: a
#  domain is the requester's own word. An administrator reads every one, and so does a call from code that names no
#  account (the fabric's in-process reading, which takes the fund's totals only); the fund's own figures stay the whole
#  fund's (PLATFORM_WIDE). With sign-in off every one, as before.
LISTED_ALL = "every allocation, allocation request and reversal request: an administrator reads the whole fund"
LISTED_YOURS = ("the allocations and allocation requests that are yours (to your own entities and projects, or asked "
                "for by you) and the reversal requests of those allocations; by_domain and by_realm sum yours, and the "
                "fund's own figures (its capital, what is allocated and what is available) are the whole fund's")


def _recipient_is_yours(rid, user, seen: dict) -> bool:
    """W1701 - does this recipient id name an entity (W1075's entity_for_caller) or a project (the project store's own
    scoped read, which answers another person's project as one that does not exist) this caller may read? Read once per
    id; an id that names neither, or that could not be read, is not the caller's."""
    rid = str(rid or "")
    if rid not in seen:
        from agentic_core.api.vsb import entity_for_caller
        yours = entity_for_caller(rid, user) is not None
        if not yours and _SAFE_PROJECT_ID.fullmatch(rid):
            try:
                from agentic_core.projects import api as _pj
                _pj._load_scoped(rid, user)
                yours = True
            except Exception:                           # noqa: BLE001 - not found, another's or unreadable: not theirs
                yours = False
        seen[rid] = yours
    return seen[rid]


def _requester_binding(requester, user, verified: bool) -> dict:
    """W3102 (FU-2314) - the account id of the signed-in asker, stamped beside requested_by (owner_ids.binding); none
    with sign-in off (the record as before)."""
    return _oi3102.binding(requester, user) if verified else {}


def _yours(row, user, seen: dict) -> bool:
    """W1701 - an allocation or an allocation request is the caller's when they asked for it (requested_by, stamped by
    the server with the signed-in account) or when its recipient is theirs. W3102 (FU-2314) - "asked for it" by the
    account id stamped beside requested_by (owner_ids.is_mine), never by the bare name: a row stamped before W3102 is
    read by the migration's rule over requested_by and the time it states (requested_at, allocated_at), so an account
    given a name removed before the names' history was kept, or a name reused later, is not listed the earlier
    person's requests. Review 1: a row that states no time is no one's (owner_ids.STATED_ONLY), never read by the fund
    store's last write, which every asker moves."""
    if not isinstance(row, dict) or not isinstance(user, dict):
        return False
    if row.get("requested_by_verified") is True and _oi3102.is_mine(user, row, "requested_by", _oi3102.STATED_ONLY):
        return True
    return _recipient_is_yours(row.get("project_id"), user, seen)


@router.get("/fund/portfolio")
async def fund_portfolio(user: dict | None = Depends(get_current_user)):
    """Portfolio view of all capital allocations. W1701 - with sign-in on, a person is listed their own allocations,
    requests and reversals (the fund's own figures are PLATFORM_WIDE); an administrator, sign-in off or a call from code
    that names no account, every one."""
    fund = _load_fund_or_503()
    allocations = fund.get("allocations", [])
    _caller = user if isinstance(user, dict) else None
    everyone = user_can_access(_caller, None)
    _seen: dict = {}
    if not everyone:
        allocations = [a for a in allocations if _yours(a, _caller, _seen)]
    else:                                # review 2 of G08 (FU-2644) - a customer business's allocation: a grant
        from agentic_core.auth import owner_ids as _oi2644
        allocations = _oi2644.listed_rows(_caller, allocations)

    by_domain: dict[str, float] = {}
    by_realm: dict[str, float] = {}
    for a in allocations:
        if a.get("status", "active") != "active":
            continue                    # W861 (FU-1005) - a reversed allocation holds nothing of the fund now
        by_domain[a.get("domain", "unknown")] = by_domain.get(a.get("domain", "unknown"), 0) + a["amount"]
        by_realm[a.get("realm", "unknown")] = by_realm.get(a.get("realm", "unknown"), 0) + a["amount"]

    #  FU-794 - what was ASKED and where each request stands, beside what was applied. A held request is in
    #  `allocation_requests` and never in `allocations`: every total on this page sums `allocations`, and a
    #  request has moved nothing.
    _requests, _requests_basis = _fund_requests(fund)
    _reversals861, _reversals_basis861 = _reversal_requests()          # W861 (FU-1005)
    _ids = {a.get("allocation_id") for a in allocations} - {None}
    if not everyone:                     # W1701 - a person's own requests, and the reversals of their own allocations
        _requests = None if _requests is None else [r for r in _requests if _yours(r, _caller, _seen)]
        _reversals861 = None if _reversals861 is None else [r for r in _reversals861 if r.get("allocation_id") in _ids]
    else:                                # review 2 of G08 (FU-2644) - and an administrator's, a customer's by a grant
        _requests = None if _requests is None else _oi2644.listed_rows(_caller, _requests)
        _hidden2644 = {a.get("allocation_id") for a in fund.get("allocations", [])} - _ids
        _reversals861 = None if _reversals861 is None else [
            r for r in _oi2644.listed_rows(_caller, _reversals861) if r.get("allocation_id") not in _hidden2644]
    out = {
        "total_capital": fund["total_capital"],
        "allocated": fund["allocated"],
        "available": fund["available"],
        "currency": fund["currency"],
        "allocations": [_allocation_row(a) for a in allocations],
        "allocation_count": len(allocations),
        "allocation_requests": _requests,
        "allocation_requests_basis": _requests_basis,
        #  W861 (FU-1005) - the reversal requests, each as its Change Control record stands
        "reversal_requests": _reversals861,
        "reversal_requests_basis": _reversals_basis861,
        "by_domain": by_domain,
        "by_realm": by_realm,
        # W577 (FU-298) — a PORTFOLIO is the one place a missing allocation is most invisible: every
        # per-domain and per-realm total is a sum over rows that may not all be here.
        "store_incomplete": fund.get("store_incomplete"),
        "allocations_are_incomplete": bool(fund.get("balances_are_incomplete")),
        "allocations_basis": (
            "the fund store could not be read whole, so allocations after the readable part are "
            "MISSING from this portfolio and from every by_domain and by_realm total in it"
            if fund.get("balances_are_incomplete")
            else "every allocation recorded in the fund store" if everyone
            else "every allocation recorded in the fund store that is yours (listed_basis says which)"),
    }
    if auth_enabled():
        out["listed_basis"] = LISTED_ALL if everyone else LISTED_YOURS
    return out


class FundReportRequest(BaseModel):
    period: str = "current"
    focus: str = "performance"  # performance | risk | opportunity


@router.post("/fund/report")
async def generate_fund_report(req: FundReportRequest, user: dict | None = Depends(get_current_user)):
    """AI-generated Capital Fund performance report. W1701 - with sign-in on, the largest allocations its prompt names
    are the caller's own (an administrator's, every one); the fund's figures in it are the whole fund's."""
    #  W1975 (F05) - the reserved screen at this door, on the person's words, before anything is composed
    from agentic_core.legal import specialist as _sp1975
    _sp1975.refuse_at_door("this fund report", "fund", ("the period", req.period), ("the focus", req.focus))
    fund = _load_fund_or_503()
    _caller = user if isinstance(user, dict) else None
    everyone = user_can_access(_caller, None)
    _seen: dict = {}
    #  review 2 of G08 (FU-2644) - a customer business's allocation is named or counted only for a caller who reaches it
    from agentic_core.auth import owner_ids as _oi2644
    _counted2644 = _oi2644.listed_rows(_caller, fund.get("allocations") or [])
    _named = (_counted2644 if everyone else
              [a for a in (fund.get("allocations") or []) if _yours(a, _caller, _seen)])
    from agentic_core.ai import words_owner as _wo186         # G186 review 1 - an administrator's report names every one
    _wo186.reads_anothers(_caller, lambda: all(_yours(a, _caller, _seen) for a in _named), "the fund's allocations")
    portfolio_summary = (
        f"Total capital: {fund['total_capital']} WST\n"
        f"Allocated: {fund['allocated']} WST ({round(fund['allocated']/fund['total_capital']*100, 1)}%)\n"
        f"Available: {fund['available']} WST\n"
        f"Active allocations: {len(_counted2644)}\n"
    )

    if _named:
        top_allocs = sorted(_named, key=lambda x: x["amount"], reverse=True)[:5]
        portfolio_summary += ("Top allocations:\n" if everyone else
                              "Top allocations to your own entities and projects, or asked for by you:\n") + "\n".join(
            f"  - {a['project_name']} ({a['domain']}): {a['amount']} WST — {a['purpose']}"
            for a in top_allocs
        )
    elif not everyone and fund.get("allocations"):
        portfolio_summary += ("Top allocations: none of the fund's allocations is to your own entities or projects or "
                              "asked for by you, so none is named.\n")

    prompt = (
        f"You are writing a report on a VIRTUAL capital fund (no real money is held or invested). "
        f"Generate a {req.focus} report for the {req.period} period.\n\n"
        f"Portfolio summary:\n{portfolio_summary}\n\n"
        "Deliver:\n"
        "## Executive Summary\n"
        "## Portfolio Performance Analysis\n"
        "## Domain Allocation Analysis\n"
        "## Risk Assessment\n"
        "## Value Creation Highlights\n"
        "## Recommendations (capital reallocation, new opportunities)\n"
        "## Outlook (what to watch, in words)\n\n"
        + _FIGURES
    )

    biobus.fire_signal("cognitive", "fund.report", f"Fund report: {req.focus}/{req.period}", 0.5)
    # W444 — provenance: a floor-served scaffold used to ship as an unlabelled CIO analysis.
    #  W1701 review 1 - with sign-in on the caller is in scope, so the call threads them (FU-276's rule, test_w575): the
    #  prompt, which names their own allocations (an administrator's, every one), is kept in their own namespace, as the
    #  valuation's is; with sign-in off no account is named, and it is kept unattributed, as before
    #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): the fund's allocations, named with their entities' domains
    from agentic_core.ai import data_class as _dc1754
    with _dc1754.by_rule([str(a.get("domain") or "") for a in (_named or []) if isinstance(a, dict)] + ["finance"], prompt):
        meta = await gateway.query_meta(prompt, agent="fund_manager", augment=False,
                                        owner_id=(_caller or {}).get("username"), user_text=(req.focus or None))
    biobus.record_operation("fund_report", "fund.report", success=True)

    return {**_reply_evidence(meta.get('served_by')), 
        "report_id": uuid.uuid4().hex[:10],
        "period": req.period,
        "focus": req.focus,
        "report": meta.get("output"),
        "served_by": meta.get("served_by"),
        "is_external": meta.get("is_external"),
        **({"floor_note": "structured floor — a deterministic outline, not model analysis"}
           if meta.get("served_by") == "native" else {}),
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        **({"named_basis": (
            "the largest allocations the report's prompt names are the whole fund's: an administrator reads every "
            "allocation" if everyone else
            "the largest allocations the report's prompt names are yours only (to your own entities and projects, or "
            "asked for by you); the fund's figures in it are the whole fund's")} if auth_enabled() else {}),
    }


# ── Marketplace ───────────────────────────────────────────────────────────────
# W444 — RETIRED: this file used to carry a PARALLEL marketplace (GET /marketplace/listings +
# POST /marketplace/list) writing to its own store. The GET was permanently shadowed by
# marketplace.py's identical path (registered first), so a listing created here returned
# status "active" while being invisible to every consumer forever — fabricated success — and
# the create path bypassed the §11 compliance screen, auth, ownership and bounds the real
# marketplace enforces. The real, screened create path is POST /api/v1/marketplace/listings.
# Only the AI valuation helper survives, with provenance fixed.


class ValuationRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)   # empty is a legal stored state
    domain: str = "general"
    market_context: str = Field(default="", max_length=2000)


@router.post("/marketplace/value")
async def ai_valuation(req: ValuationRequest, user: dict | None = Depends(get_current_user)):
    """What setting a price for a product or service needs. G155 (FU-3443): it asked a model for a market valuation, which
    the Owner's rulings exclude and no model can know; it now asks for the questions, the comparisons to look up and the
    assumptions a person fills in, and for no figure. W444 — provenance-honest: refuses when only the deterministic floor
    would serve, and carries served_by/is_external so the UI renders the provenance badge."""
    #  W1975 (F05) - the reserved screen at this door, on the person's words, before anything is composed
    from agentic_core.legal import specialist as _sp1975
    _sp1975.refuse_at_door("this pricing guide", "fund", ("the title", req.title), ("the description", req.description), ("the domain", req.domain), ("the market context", req.market_context))
    prompt = (
        f"Draft what a person needs to know to set a price for this product or service. Give no value for it.\n\n"
        f"Product/Service: {req.title}\n"
        f"Description: {req.description}\n"
        f"Domain: {req.domain}\n"
        + (f"Market context: {req.market_context}\n" if req.market_context else "")
        + "\nDeliver:\n"
        "## Questions To Ask Buyers\n"
        "## What To Compare It With (the kinds of product to look up, and where; no price)\n"
        "## What Makes It Worth More\n"
        "## What Makes It Worth Less\n"
        "## Ways To Price It\n"
        "## Assumptions To Fill In (each the person's stated figure or \"not stated\")\n\n"
        + _FIGURES
    )

    # §17.5 invariant 1 (W343, FU-276) — the caller's identity reaches the memory layer, or what they asked for is stored where even they cannot recall it.
    _owner_id = user.get("username") if isinstance(user, dict) else None
    #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): the product the person describes, of the domain they name
    from agentic_core.ai import data_class as _dc1754
    #  G149 review 1 (FU-3037) - the fields beside the first are the person's words too: read by the forecast-figure rule
    from agentic_core.ai import forecast_rule as _fr3037
    with _dc1754.by_rule([req.domain], prompt), _fr3037.asking(req.market_context, req.domain):
        meta = await gateway.query_meta(prompt, agent="marketplace_valuation", augment=False, owner_id=_owner_id, user_text=(chr(10).join(x for x in (req.title, req.description) if isinstance(x, str) and x.strip()) or None))
    if meta.get("served_by") == "native":
        raise HTTPException(status_code=503, detail=(
            "No model is available to write this pricing guide — the deterministic floor can only "
            "emit an outline, and an outline presented as advice on a price would be fabrication. "
            "Load a local model or enable an external provider (Owner-gated)."))

    return {**_reply_evidence(meta.get('served_by')), 
        "guide_id": uuid.uuid4().hex[:10],
        "title": req.title,
        "domain": req.domain,
        "guide": meta.get("output"),
        "served_by": meta.get("served_by"),
        "is_external": meta.get("is_external"),
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "disclaimer": "Written by AI to help you set your own price. It gives no value and no forecast; any figure in it that you did not state is not to be relied on.",
    }
