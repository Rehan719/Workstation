"""
VSB Economy API — the living economic metabolism (virtual/simulated).

Exposes the biomimetic economic subsystem: legal-entity-type selection, the
virtual ledger, and the metabolic profit-distribution cycle (intake → reserves →
circulation waterfall → intelligent charitable giving), wired to the organism's
biomimetic systems and governed by gaas.v5.

  GET  /api/v1/economy/entity-types          — selectable legal forms (Sole/Ltd/PLC/Trust/Waqf/…/Hybrid)
  GET  /api/v1/economy/status                — metabolism status for a VSB
  POST /api/v1/economy/cycle                 — run one metabolic distribution cycle
  GET  /api/v1/economy/ledger/{vsb_id}       — virtual ledger statement
  GET  /api/v1/economy/charity/candidates    — ranked charitable causes
"""
from __future__ import annotations

import asyncio
import re
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from agentic_core.api._strict_models import STRICT
from agentic_core.auth.core import get_current_user, require_admin, user_can_access   # W879: require_admin
from agentic_core.economy.entities import ENTITY_TEMPLATES, DEFAULT_ENTITY, get_template
from agentic_core.economy.entities import NO_COMPANY_FORMED     # W1757 (M19)
from agentic_core.economy.metabolism import (
    EconomicMetabolism, validate_waterfall, _load_waterfall_overrides,
    _save_waterfall_overrides, _WATERFALL_STAGES, _WATERFALL_OVERRIDES as _WATERFALL_OVERRIDES_PATH,
)
from agentic_core.economy.charity import CharityIntelligence
from agentic_core.config import StoreUnavailable
from agentic_core.economy.ledger import LedgerUnavailable, LedgerWriteRefused
from agentic_core.economy.price_catalogue import CatalogueRefused     # W1781 (review 2 of M26)

router = APIRouter(prefix="/api/v1/economy", tags=["vsb-economy"])


def _require_economy_access(vsb_id: str, user: dict | None) -> None:
    """§14×§12 (W320) — economy operations on a VSB are OWNER-scoped: previously the whole router
    had zero tenant isolation, so any authenticated user could run cycles, set waterfalls, read
    ledgers, or DRAIN another tenant's reserve via /transfer. 404 (never 403) when scoped out.
    Platform-level ids with no stored record (e.g. 'workstation-idbo') are admin-only under auth;
    single-user mode (auth off) stays unguarded (no tenant boundary to protect)."""
    if user is not None and not isinstance(user, dict):
        user = None
    from agentic_core.auth.core import auth_enabled
    if not auth_enabled():
        return
    ent = None
    try:
        from agentic_core.api.vsb import _load_vsb
        ent = _load_vsb(vsb_id)
    except Exception:
        pass
    #  W2703 - an entity's owner is its account id; an id with no record is the administrator's, as before
    from agentic_core.auth import owner_ids as _oi2703
    #  review 2 of G08 (FU-2644) - an id whose record cannot be read is the administrator's as before, unless it is a
    #  customer business's: then a current grant (admin_reach reads the customer list, not the record)
    if not (_oi2703.may(user, ent) if isinstance(ent, dict) else _oi2703.admin_reach(user, vsb_id, "entity")):
        raise HTTPException(status_code=404, detail=f"VSB {vsb_id} not found.")


class EntityFormRequest(BaseModel):
    vsb_id: str
    entity_type: str


@router.post("/entity-form")
async def record_entity_form(req: EntityFormRequest, user: dict | None = Depends(get_current_user)):
    """§4 (W502, FU-250) — record the legal/economic form of an entity that is STORED WITH NONE.

    A stored entity with no recorded form is refused by every economy surface, which is right: the
    waterfall bounds cannot be known and a caller's claim must not become the binding (W313). What was
    missing was any way to answer that refusal — the message named `POST /entity-types`, which is a
    GET-only list. This is the action it should have named.

    CHANGING a recorded form is refused here. W313 exists because the form decides whether an Owner
    profit share may be paid at all; flipping it is not something a request should be able to do.
    """
    _require_economy_access(req.vsb_id, user)
    form = str(req.entity_type or "").strip()
    if form not in ENTITY_TEMPLATES:
        raise HTTPException(status_code=400, detail=(
            f"'{form or 'nothing'}' is not one of the recorded forms "
            f"({', '.join(sorted(ENTITY_TEMPLATES))}); nothing was recorded."))
    from agentic_core.api.vsb import _load_vsb, _save_vsb, _vsb_path
    from agentic_core.config import store_lock
    with store_lock(_vsb_path(req.vsb_id)):
        v = _load_vsb(req.vsb_id)
        if not v:
            raise HTTPException(status_code=404, detail=(
                f"VSB '{req.vsb_id}' is not in the entity store, so there is nothing to record a form "
                f"on. Establish it first (POST /api/v1/genesis/establish)."))
        existing = v.get("entity_type") or (v.get("economy") or {}).get("entity_type")
        if existing:
            if str(existing) == form:
                # the same keys as the recording return: a reader indexing `name` used to get undefined
                return {"vsb_id": req.vsb_id, "entity_type": form, "recorded": False,
                        "name": ENTITY_TEMPLATES[form]["name"],
                        "note": f"This entity already records the form '{form}' — nothing was changed."}
            raise HTTPException(status_code=409, detail=(
                f"VSB '{req.vsb_id}' already records the form '{existing}'. A recorded form is not "
                f"changed here: it binds the waterfall (W313 — a nonprofit could otherwise pay an Owner "
                f"profit share by claiming another form), so changing it is an Owner decision taken "
                f"through Change Control, not a request. Nothing was changed."))
        econ = dict(v.get("economy") or {})
        econ["entity_type"] = form
        v["economy"] = econ
        _save_vsb(v)
    _contract_ueg({"type": "economy.entity_form_recorded", "vsb_id": req.vsb_id, "entity_type": form})
    return {"vsb_id": req.vsb_id, "entity_type": form, "recorded": True,
            "name": ENTITY_TEMPLATES[form]["name"],
            "note": ("The form is now recorded on the entity, so its economy surfaces can compute the "
                     "waterfall bounds. All flows are virtual/simulated WST.")}


@router.get("/transfers/unmarked-audit")
async def unmarked_debit_audit(vsb_id: Optional[str] = None, limit: int = 200,
                               user: dict | None = Depends(get_current_user)):
    """§15 (W502, FU-047) — the transfer_out debits with no W466 marker, listed. READ-ONLY.

    A stranded transfer made before W466 could only be found by reading ledgers by hand: the reconcile
    pass skips unmarked debits on purpose (completing one could credit a receiver twice) and
    /transfers/{id}/complete refuses them. This lists them so the Owner can decide each one; it completes
    nothing and recommends nothing.
    """
    if vsb_id:
        _require_economy_access(vsb_id, user)
    else:
        #  W884 (FU-1061) - asked without an entity this read EVERY entity's ledgers for any signed-in person. The
        #  list across all of them is the Owner's to decide from, so under sign-in it is an administrator's; a
        #  person names their own entity.
        from agentic_core.auth.core import auth_enabled as _auth_on884
        _u884 = user if isinstance(user, dict) else None
        if _auth_on884() and not (_u884 and _u884.get("role") == "admin"):
            raise HTTPException(status_code=403, detail=(
                "Listing the unmarked debits of every entity is an administrator's, because each one is the "
                "Owner's to decide. Name your own entity with vsb_id."))
    from agentic_core.economy.transfers import audit_unmarked_debits
    #  review 2 of G08 (FU-2644) - across every entity, a customer business's ledger is read, listed and counted only
    #  for a caller who reaches it (an administrator under a current grant: owner_ids.listed)
    from agentic_core.auth import owner_ids as _oi2644
    _u2644 = user if isinstance(user, dict) else None
    return audit_unmarked_debits(from_vsb=vsb_id, limit=limit,
                                 keep=None if vsb_id else (lambda v: _oi2644.listed(_u2644, v)))


@router.get("/entity-types")
async def entity_types():
    """The legal forms a user can select when generating their VSB."""
    return {
        "default": DEFAULT_ENTITY,
        "types": [
            {"id": k, "name": v["name"], "description": v["description"],
             "distributes_profit": v["distributes_profit"],
             "capital_preserved": v["capital_preserved"], "waterfall": v["waterfall"]}
            for k, v in ENTITY_TEMPLATES.items()
        ],
        "note": "Selectable at VSB generation. All flows are virtual/simulated WST.",
        "no_company_formed": NO_COMPANY_FORMED,       # W1757 (M19) - beside the forms, for every page that offers one
    }


@router.get("/status")
async def economy_status(vsb_id: str = "workstation-idbo", entity_type: str | None = None,
                         user: dict | None = Depends(get_current_user)):
    """W442 — this surface re-committed the defects /cycle already fixed: it reported owner
    "a first name" for EVERY tenant's VSB (the constructor default) and took entity_type from the
    caller's claim, so a stored nonprofit could be reported with a profit-distributing template's
    waterfall and capital rules. Now resolved from the stores, with the basis disclosed."""
    _require_economy_access(vsb_id, user)
    _claimed_type = entity_type
    entity_type, et_source = _resolve_entity_type(vsb_id, entity_type)
    #  W813 (FU-887) - an entity with no registration is shown under the configured owner, not a name in the code
    from agentic_core.config import single_user_owner as _suo813
    owner, owner_source = _suo813()["owner_id"], _suo813()["source"]
    try:
        from agentic_core.economy.living_vsbs import _load as _lv_load
        rec = _lv_load().get(vsb_id)
        if rec and rec.get("owner"):
            owner, owner_source = str(rec["owner"]), "living_registry"
    except Exception as e:                        # W472 — an unreadable roster is not the platform default
        if e.__class__.__name__ == "StoreUnavailable":
            owner_source = "living_registry_unavailable"
    out = EconomicMetabolism(vsb_id, entity_type, owner).status()
    out.update(_registration(vsb_id))          # the same fact a cycle states, on the answer a reload reads
    out["attribution"] = {"entity_type_source": et_source, "owner_source": owner_source,
                          **_form_disclosure(_claimed_type, entity_type, et_source)}
    return out


class CycleRequest(BaseModel):
    vsb_id: str = "workstation-idbo"
    # W488 (refutation) — OPTIONAL: None means the caller stated no form, so no claim is reported
    entity_type: str | None = None
    # W414 — this defaulted to 10000.0, and the UI posts only {vsb_id}. So every "Run Metabolic
    # Cycle" click processed ten thousand WST of revenue that nobody earned or supplied, and the
    # resulting distributions, reserves and charity allocations were written to the real ledger as
    # if they had happened. A default that silently manufactures the input to a financial
    # calculation is worse than a missing field. Zero means zero.
    # W442 — NaN/inf/negative inputs are refused at the model: a NaN revenue would have written
    # NaN into every waterfall account (and negative figures corrupt shared totals).
    # W468 (refutation) — bounded: two cycles of costs=1e308 overflowed the ledger's balances to Infinity (the ledger now
    # refuses to save that, but a figure no enterprise reports is refused here first, with a clean 422)
    revenue: float = Field(default=0.0, ge=0.0, le=1e15, allow_inf_nan=False)
    costs: float = Field(default=0.0, ge=0.0, le=1e15, allow_inf_nan=False)
    reserve_rate: float = Field(default=0.20, ge=0.0, le=1.0, allow_inf_nan=False)
    owner: str = ""                  # W813 (FU-887) - none named: the registry's owner, else the configured one


def _intake_not_back(e: BaseException) -> str:
    """W468 (third refutation) — a cycle that drained receipts or venture returns and then wrote nothing gives them
    back; when that give-back failed, 'nothing was posted' is true of the ledger but the drained intake is on no queue."""
    lost = getattr(e, "intake_not_given_back", None) or []
    if not lost:
        return ""
    return (" The " + " and ".join(k.replace("_", " ") for k in lost) + " it had drained could not be put back on their "
            "queue — running the cycle again does not bring them back. Each failed give-back is written to the server "
            "log with its amount, and to the UEG as economy.cycle_intake_give_back_failed when the UEG can be written.")


def _registration(vsb_id: str) -> Dict[str, Any]:
    """Whether `vsb_id` is a registered living entity - READ from the roster, the fact a cycle already states.
    Three answers and not two: when the roster cannot be read the registration is NOT KNOWN, never assumed."""
    try:
        from agentic_core.economy.living_vsbs import _load as _lv_load
        _rec = _lv_load().get(vsb_id)
    except Exception as _e:                                  # noqa: BLE001 - reported, never read as either answer
        return {"registration": "NOT KNOWN",
                "registration_basis": (f"the roster of living entities could not be read ({_e.__class__.__name__}), so "
                                       f"whether '{vsb_id}' is a registered entity is not known. Virtual WST only.")}
    if _rec:
        return {"registration": "REGISTERED",
                "registration_basis": f"'{vsb_id}' is on the roster of living entities. Virtual WST only."}
    return {"registration": "UNREGISTERED",
            "registration_basis": (f"'{vsb_id}' is not a registered living entity: these books and any Owner accrual "
                                   f"were written by SIMULATION cycles run on request values and belong to no entity "
                                   f"that exists. Virtual WST only.")}


def _cycle_raised(req, kind: str, detail: str, exc=None) -> None:
    """§3 (W502, FU-058) — a cycle that RAISED leaves a record. The heartbeat path wrote
    `economy.cycle_raised`; this route did not, so a cycle that died on a locked or unwritable store left
    nothing in the chain to find it by. Whether the ledger had already been written is part of the record,
    because it decides whether the cycle may be run again."""
    try:
        from agentic_core.economy.governance import _ueg_log
        _ueg_log({"type": "economy.cycle_raised", "vsb_id": getattr(req, "vsb_id", None),
                  "error": kind, "detail": str(detail)[:200],
                  "ledger_written": bool(getattr(exc, "ledger_written", False)),
                  "disclaimer": "Virtual/simulated WST — no real funds moved."})
    except Exception:
        pass


def intake_said1824(vsb_id: str, consumed_ids: list, held: bool = False, offered_ids: list | None = None,
                    why: str | None = None) -> Dict[str, Any]:
    """W1824 - what a cycle took as its intake from the entity's recorded events: each event (its kind, amount, where
    it entered and the receipt it names), read back from the event store, and one sentence. A cycle that took none of
    the events it was offered says what became of each, read back from the store (review 2 of M45): those still
    pending stay pending for the cycle that runs them; those a cycle consumed first (another cycle that ran between
    the peek and the consume) are said to be no longer pending, never said to stay pending."""
    from agentic_core.economy.revenue import _read_rows
    want = set(consumed_ids or [])
    offered = set(offered_ids or [])
    all_rows = [e for e in _read_rows() if e.get("vsb_id") == vsb_id and e.get("id") in (want | offered)]
    rows = [e for e in all_rows if e.get("id") in want]
    events = [{"id": e.get("id"), "kind": e.get("kind"), "amount_wst": e.get("amount_wst"),
               "source": e.get("source"), "receipt_id": e.get("ref") or None, "consumed": bool(e.get("consumed"))}
              for e in rows]
    if held or not events:
        rest = [e for e in all_rows if e.get("id") in offered and e.get("id") not in want]
        pending = [e for e in rest if not e.get("consumed")]
        elsewhere = [e for e in rest if e.get("consumed")]
        fate = []
        if elsewhere:
            fate.append(f"{len(elsewhere)} are no longer pending: a cycle had consumed them first")
        if pending:
            fate.append(f"{len(pending)} stay pending for the cycle that runs them")
        said = "this cycle took none of the entity's recorded events"
        if why:
            said += f" ({why})"
        if fate:
            said += ": " + "; ".join(fate)
        elif held and not offered_ids:
            said += ": they stay pending for the cycle that runs them"
        said += ". Virtual WST; no real money moved."
    else:
        parts = [f"{e['kind']} {e['amount_wst']} WST ({e['source']}"
                 + (f", receipt {e['receipt_id']}" if e["receipt_id"] else "") + ")" for e in events]
        said = (f"this cycle took the entity's {len(events)} recorded event(s) as its intake, each consumed once: "
                + "; ".join(parts) + ". Virtual WST; no real money moved.")
    return {"from": "the entity's recorded events (economy/revenue)", "events": events, "said": said}


@router.post("/cycle")
async def run_cycle(req: CycleRequest, user: dict | None = Depends(get_current_user)):
    """Run one living metabolic cycle under the FULL §3 governance chain (economy/governance.py):
    materiality → Change Control hold when the estimated distributable meets the threshold; the
    gaas.v5 gate (a failed gate is a LOUD UEG bypass event, never silent); and an explicit UEG
    event logging every cycle's per-stage split amounts. Virtual WST only."""
    _require_economy_access(req.vsb_id, user)
    # §14 (W295) — HONEST attribution: when vsb_id names a LIVING entity, its REGISTERED identity
    # (owner + entity type) is authoritative — the request's defaults ("a first name" + the default
    # template) previously mis-attributed every user's VSB cycles. Request values remain the
    # fallback for ad-hoc/simulation ids; an override mismatch is reported, never silent.
    # W488 (refutation) — a caller who states no form gets the PLATFORM default, said to be the
    # platform's; only a stated form is ever reported as the caller's claim (or as ignored).
    owner, entity_type = req.owner, (req.entity_type or DEFAULT_ENTITY)
    attribution = "request_values" if req.entity_type else "platform_default_form"
    try:
        from agentic_core.economy.living_vsbs import list_living
        _living = list_living() or {}
        if _living.get("roster_unavailable"):
            # W472 (refutation) — the cycle never runs on request values while the roster cannot be read
            raise HTTPException(status_code=503, detail=(f"{_living['roster_unavailable']}; the entity's owner and "
                                                         "form cannot be known — no cycle ran, nothing was written"))
        reg = next((v for v in _living.get("living_vsbs", [])
                    if v.get("vsb_id") == req.vsb_id), None)
        if reg:
            owner = reg.get("owner") or owner
            entity_type = reg.get("entity_type") or entity_type
            attribution = "living_registration"
            if req.owner and req.owner != owner:          # W813 (FU-887) - an owner the request named
                attribution = f"living_registration (request owner '{req.owner}' overridden)"
            # W488 (sweep S1.8, C5) — the OWNER override was disclosed and the FORM override was not.
            # The page highlighted a 'Charity · non-profit' card, sent entity_type='charity', and this
            # cycle ran as the registered waqf_ltd_hybrid and paid the Owner 20% — saying nothing.
            if req.entity_type and req.entity_type != entity_type:
                attribution += (f"; the requested form '{req.entity_type}' was NOT used — the form is "
                                f"fixed at registration as '{entity_type}'")
    except HTTPException:
        raise
    except Exception:
        pass
    #  M17 review 2 - THE MANUAL CYCLE HOLDS A TEST ACCOUNT'S ENTITY, as the heartbeat and the establishment do: a
    #  cycle pays the entity's share into the shared Capital Fund, and a reviewer is refused this route (W1672) while
    #  an administrator, a review account or a tester-role account could still run it for such an entity. Held
    #  before anything is written; nothing of the entity is changed.
    from agentic_core.economy.living_vsbs import TEST_MAKER_HELD as _held1751, test_account_maker as _maker1751
    _why1751 = _maker1751({"vsb_id": req.vsb_id, "owner": owner if attribution.startswith("living_registration")
                         else None})
    if _why1751:
        raise HTTPException(status_code=409, detail=(
            f"{_why1751}, so no economy cycle ran for it and nothing entered the Capital Fund (held: {_held1751}); "
            "its record and flags are unchanged. Virtual/simulated WST - no real funds moved."))
    from agentic_core.economy.governance import governed_cycle
    #  W1824 (merged round M45; P5.1, P5.2) - THE OWNER'S CYCLE TAKES WHAT THE ENTITY RECORDED. A sale of the entity's
    #  deliverable records a revenue event and its cost (W1787, naming the receipt), and only the heartbeat's cycle took
    #  them: a cycle run here for the entity with no revenue or costs stated ran on zero and left the sale pending. Now,
    #  for a registered entity whose request states neither figure, the recorded events pending are the intake, taken
    #  as the heartbeat takes them (peeked, the gates run on them, consumed once, after the gates, under a token); a
    #  request that states a figure, an id on no roster, or an entity with nothing pending runs exactly as before.
    _stated1824 = set(getattr(req, "model_fields_set", None) or set())
    _events1824 = None
    _screen_held1824 = None
    if attribution.startswith("living_registration") and not ({"revenue", "costs"} & _stated1824):
        try:
            from agentic_core.economy.revenue import peek_pending as _peek1824
            _p1824 = _peek1824(req.vsb_id)
            _events1824 = _p1824 if int(_p1824.get("events") or 0) > 0 else None
        except Exception:                 # noqa: BLE001 - an unreadable event store: the cycle runs as before, on zero
            _events1824 = None
    #  review 1 of M45 - THE COMPLIANCE HOLD THE HEARTBEAT KEEPS ON THESE EVENTS HOLDS HERE TOO. The heartbeat takes
    #  an entity's recorded events only while its latest compliance screen is not FAIL and its screening history can
    #  be read whole (living_vsbs._operate_vsb_claimed); this route took the same events with neither check, so a
    #  founder's click distributed the sale the heartbeat was holding. Now the events stay pending, and the answer
    #  says why; the cycle runs as a request stating no figure ran before (on zero).
    #  review 2 of M45 - AND A STATED FIGURE IS HELD THE SAME WAY. A request for a registered entity that states its
    #  own revenue or costs ran past a FAIL screen and distributed that figure, the hold the heartbeat keeps (no cycle
    #  while the screen is FAIL or the history unreadable) applying to recorded events only. Now such a request is
    #  refused before anything is written, naming the hold.
    if attribution.startswith("living_registration") and (_events1824 is not None
                                                          or {"revenue", "costs"} & _stated1824):
        try:
            from agentic_core.economy.living_vsbs import HISTORY_UNREADABLE as _hu1824, _latest_screen as _ls1824
            _scr1824 = _ls1824(req.vsb_id)
        except Exception:                 # noqa: BLE001 - the standing cannot be known: held, as the heartbeat holds it
            _scr1824, _hu1824 = "unreadable", "unreadable"
        if _scr1824 == "fail":
            _screen_held1824 = ("the entity's latest compliance screen is FAIL, so its distributions are held until a "
                                "re-screen clears it")
        elif _scr1824 == _hu1824:
            _screen_held1824 = ("the entity's compliance history could not be read whole, so its standing cannot be "
                                "known")
        if _screen_held1824 and {"revenue", "costs"} & _stated1824:
            raise HTTPException(status_code=409, detail=(
                f"{_screen_held1824}: no economy cycle ran on the stated figure and nothing was written, as the "
                "heartbeat holds it. Virtual/simulated WST - no real funds moved."))
        if _screen_held1824:
            _events1824 = None
    try:
        if _events1824 is not None:
            from starlette.concurrency import run_in_threadpool
            from agentic_core.economy.governance import governed_cycle_sync
            result = await run_in_threadpool(governed_cycle_sync, req.vsb_id, entity_type, owner,
                                             _events1824["revenue"], _events1824["costs"], req.reserve_rate,
                                             "api", _events1824)
            if isinstance(result, dict):
                _gov1824 = result.get("governance") if isinstance(result.get("governance"), dict) else {}
                result["intake"] = intake_said1824(
                    req.vsb_id, result.get("consumed_event_ids") or [], held=result.get("cycle") is None,
                    offered_ids=list(_events1824.get("ids") or []),
                    why=(str(_gov1824.get("note") or _gov1824.get("status") or "")[:240] or None)
                    if result.get("cycle") is None else None)
        else:
            result = await governed_cycle(req.vsb_id, entity_type, owner,
                                          req.revenue, req.costs, req.reserve_rate, source="api")
            if _screen_held1824 and isinstance(result, dict):
                result["intake"] = {"from": "the entity's recorded events (economy/revenue)", "events": [],
                                    "said": (f"this cycle took none of the entity's recorded events: {_screen_held1824}. "
                                             "They stay pending, and this cycle ran on no stated figure. Virtual WST; "
                                             "no real money moved.")}
    except CatalogueRefused as e:
        # W1781 (review 2 of M26) - the entity's terms could not be read from the price catalogue, so the cycle was
        # refused before it drained or posted anything (EconomicMetabolism.run_cycle)
        _cycle_raised(req, "CatalogueRefused", str(e), e)
        raise HTTPException(status_code=503, detail=(
            f"{e.said()}. No cycle ran and nothing was posted or circulated: the intake waits for a cycle that can "
            f"read this entity's terms." + _intake_not_back(e))) from None
    except StoreUnavailable as e:
        # §12 (W496, FU-118) — the Owner's charity directives (the priorities AND the EXCLUSIONS a
        # grant must honour) could not be read whole, so no cycle ran and nothing was allocated. The
        # old tolerant read answered this case with the platform's defaults and granted to a cause the
        # Owner had excluded.
        raise HTTPException(status_code=503, detail=(
            f"{e}. No cycle ran and nothing was allocated: a charity grant must honour the Owner's "
            f"recorded exclusions, and they cannot be read from that store.")) from None
    except LedgerUnavailable as e:
        # W468 (register FU-041) — this used to post onto empty books and answer 200, replacing the real ones
        written = bool(getattr(e, "ledger_written", False))
        raise HTTPException(status_code=503, detail=(
            f"{e}. " + ("The cycle stopped after writing part of its ledger — do NOT run it again; the ledger needs "
                        "checking first." if written else
                        "No cycle ran and nothing was posted — run it again once the ledger can be read.")
            + _intake_not_back(e))) from None
    except LedgerWriteRefused as e:
        # W468 (second refutation) — a posting that would leave the books in a shape the ledger refuses was not saved
        written = bool(getattr(e, "ledger_written", False))
        raise HTTPException(status_code=409, detail=(
            f"{e}. " + ("The cycle stopped after writing part of its ledger — do NOT run it again; the ledger needs "
                        "checking first." if written else "No cycle ran and nothing was posted.")
            + _intake_not_back(e))) from None
    except TimeoutError as e:
        # W502 (FU-058) — a store_lock timeout escaped as a BARE 500: no status, and no statement of
        # whether the ledger had already been written, which is the one thing a caller of a posting
        # route needs. TimeoutError is an OSError subclass, so it is matched before the generic handler.
        _cycle_raised(req, "TimeoutError", str(e), e)
        written = bool(getattr(e, "ledger_written", False))
        raise HTTPException(status_code=503, detail=(
            f"A store this cycle writes was held by another writer for longer than the wait "
            f"({e or 'lock timeout'}). "
            + ("The cycle stopped after writing part of its ledger — do NOT run it again; the ledger "
               "needs checking first." if written else
               "No cycle ran and nothing was posted — run it again once the other writer has finished.")
            + _intake_not_back(e))) from None
    except PermissionError as e:
        # W502 (FU-058) — a PermissionError from atomic_write_json, the same treatment as a lock timeout.
        # NOT `except OSError`: that swallowed an OSError test_w467 deliberately raises and expects to
        # propagate, which is the cost of catching a class broader than the defect.
        _cycle_raised(req, type(e).__name__, str(e), e)
        written = bool(getattr(e, "ledger_written", False))
        raise HTTPException(status_code=503, detail=(
            f"A store this cycle writes could not be written ({type(e).__name__}: {e}). "
            + ("The cycle stopped after writing part of its ledger — do NOT run it again; the ledger "
               "needs checking first." if written else "No cycle ran and nothing was posted.")
            + _intake_not_back(e))) from None
    if isinstance(result, dict):
        result["attribution"] = {"owner": owner, "entity_type": entity_type, "basis": attribution,
                                 **_form_disclosure(req.entity_type, entity_type,
                                                    "living_registry" if attribution.startswith("living_registration")
                                                    else ("caller_claimed" if req.entity_type
                                                          else "platform_default"))}
        #  W631 (FU-558) - a cycle for an id that is NOT a registered living entity is a SIMULATION, and says so:
        #  it wrote books and an Owner accrual for nothing that exists, and the response never mentioned it
        if not attribution.startswith("living_registration"):
            result["registration"] = "UNREGISTERED"
            result["registration_basis"] = (
                f"'{req.vsb_id}' is not a registered living entity: this cycle is a SIMULATION run on request "
                f"values, and the ledger entries and any Owner accrual it wrote belong to no entity that exists. "
                f"Virtual WST only.")
        # §13 (W338) — USER-driven cycles drift the living record too: a cycle that genuinely
        # moved the ledger marks the shipped repo stale (the audit found only AUTONOMOUS cycles
        # marked drift — an owner-run cycle silently outdated the shipped body).
        if result.get("cycle") is not None and (float(req.revenue or 0) > 0 or _events1824 is not None):
            try:
                from agentic_core.api.vsb import mark_repo_stale
                mark_repo_stale(req.vsb_id, "owner-driven economic cycle")
            except Exception:
                pass
    return result


class VentureFundingShareRequest(BaseModel):
    vsb_id: str = "workstation-idbo"
    share: float


@router.get("/venture-funding-share")
async def get_venture_funding_share(vsb_id: str = "workstation-idbo",
                                    user: dict | None = Depends(get_current_user)):
    """§12 (OWNER RULING 2026-09-29, FU-300) — what fraction of this entity's user_projects allocation
    actually reaches the investees.

    TWO DIFFERENT SETTINGS, and this is the second: /waterfall sets the SIZE of the user_projects stage
    (0.05-0.15 by template); this sets whether that allocation ARRIVES. Before the ruling it always
    arrived nowhere - positions were recorded against named entities and none was ever credited.
    """
    _require_economy_access(vsb_id, user)
    from agentic_core.economy.ventures import venture_funding_share
    share, source = venture_funding_share(vsb_id)
    return {
        "vsb_id": vsb_id, "venture_funding_share": share, "source": source,
        "default": 1.0,
        "means": ("the fraction of the user_projects allocation queued as the named investees' intake. At "
                  "1.0 the whole allocation reaches them, which is what §6 and §12 describe. At 0.0 positions "
                  "are recorded and no investee is credited, and every figure then reads "
                  "'recorded, unfunded'."),
        "not_this": ("this is NOT the size of the allocation - that is the user_projects stage of the "
                     "waterfall, set at /waterfall and bounded by the entity template"),
        "never": ("a position naming a demo candidate is never credited whatever the share, because a demo "
                  "candidate is not an entity; virtual/simulated WST only — no real funds move"),
    }


@router.post("/venture-funding-share")
async def set_venture_funding_share_route(req: VentureFundingShareRequest,
                                          user: dict | None = Depends(get_current_user)):
    """Set the §12 reinvestment share for one entity (0.0-1.0, virtual). UEG-logged. FU-300."""
    _require_economy_access(req.vsb_id, user)
    if not isinstance(req.share, (int, float)) or req.share != req.share:      # NaN is not a share
        raise HTTPException(status_code=400, detail="share must be a number between 0.0 and 1.0")
    if not (0.0 <= float(req.share) <= 1.0):
        raise HTTPException(
            status_code=400,
            detail=(f"share must be between 0.0 and 1.0; {req.share} was given. "
                    + ("Above 1.0 would credit more than was allocated, which would CREATE virtual funds "
                       "rather than move them." if float(req.share) > 1.0 else
                       "Below 0.0 has no meaning: 0.0 already means no investee is credited, and a negative "
                       "share would have to take WST back out of an investee's queue.")))
    from agentic_core.config import StoreUnavailable
    from agentic_core.economy.ventures import set_venture_funding_share, venture_funding_share
    _before, _before_src = venture_funding_share(req.vsb_id)
    try:
        out = set_venture_funding_share(req.vsb_id, float(req.share))
    except StoreUnavailable as e:
        raise HTTPException(status_code=503,
                            detail=f"{e} — the reinvestment share is unchanged") from e
    except TimeoutError as e:
        raise HTTPException(status_code=503,
                            detail=f"the share store is busy ({e}); nothing was written") from e
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({"type": "economy.venture_funding_share_set", "vsb_id": req.vsb_id,
                         "share_before": _before, "share_before_source": _before_src,
                         "share_after": out["venture_funding_share"], "by": "owner"})
    except Exception:
        pass
    return {**out, "previous": _before, "previous_source": _before_src, "applied": True,
            "effective": ("from the next allocation this entity makes; allocations already recorded are not "
                          "revisited, and credits already queued with an investee stay queued"),
            "note": "virtual/simulated WST only — no real funds move"}


def _bound_report_r5(waterfall: dict, template: dict, entity_type: str, source: str) -> dict:
    """P3.30 r5 - the Owner's bound, and whether the waterfall in force is inside it. Computed on every read."""
    from agentic_core.economy.metabolism import WATERFALL_BOUND_RULE, waterfall_bound_violations
    _v = waterfall_bound_violations(waterfall, template, entity_type)
    return {"bound_rule": WATERFALL_BOUND_RULE, "out_of_bound": _v,
            "out_of_bound_basis": ((f"this waterfall ({source}) was stored before the bound applied. It is "
                                    f"reported, not rewritten, and it still applies to the next cycle; saving "
                                    f"a waterfall inside the bound replaces it.") if _v else None)}


@router.get("/waterfall")
async def get_waterfall(vsb_id: str = "workstation-idbo", entity_type: str | None = None,
                        user: dict | None = Depends(get_current_user)):
    """The current effective profit-distribution waterfall for a VSB (Owner override if set, else the entity
    template default) + the template's binding constraints the Owner must respect."""
    _require_economy_access(vsb_id, user)
    _claimed_type = entity_type
    entity_type, et_source = _resolve_entity_type(vsb_id, entity_type)
    m = EconomicMetabolism(vsb_id, entity_type)
    t = m.template
    return {
        "vsb_id": vsb_id, **_form_disclosure(_claimed_type, entity_type, et_source),
        "entity_name": t["name"],
        "waterfall": m.waterfall, "source": m.waterfall_source,
        "template_default": t["waterfall"], "stages": _WATERFALL_STAGES,
        #  P3.30 r5 (Owner ruling 2026-10-11) - a waterfall stored before the bound is NOT rewritten; it is
        #  reported here as out of bound, with each rule it breaks, and it goes on applying until it is reset.
        **_bound_report_r5(m.waterfall, t, entity_type, m.waterfall_source),
        "constraints": {"distributes_profit": t["distributes_profit"],
                        "capital_preserved": t["capital_preserved"]},
        "note": "Proportions of distributable profit (after reserves), summing to 1.0. Virtual/simulated WST.",
    }


class WaterfallRequest(BaseModel):
    vsb_id: str = "workstation-idbo"
    entity_type: str | None = None
    proportions: Dict[str, float]


def _resolve_entity_type(vsb_id: str, claimed: str | None) -> tuple:
    """§4 (W313) — the template bounds bind to the VSB's REAL stored entity type, never the caller's
    claim: previously a nonprofit VSB could pay an Owner profit share by claiming entity_type='sole'
    at set time. Falls back to the claim only when the entity is unknown to both stores.

    W488 (refutation, sweep S1.8) — the vsb-store leg read a key NO WRITER SETS. `/vsb` records the
    form at `economy.entity_type` (vsb.py: the generated entity's economy block); the top-level
    `entity_type` this function looked for is never written, so for every VSB that exists in the vsb
    store but not on the living roster the W313 binding silently evaporated and the caller's claim
    became the form — and the new disclosure then reported that as 'nothing was ignored'. It now reads
    the key the writer actually sets, and a KNOWN entity whose form is not recorded anywhere is
    REFUSED rather than bound to a claim (the same rule as the unreadable-roster leg above: when the
    form cannot be known, nothing is computed under a guess). `claimed=None` means the caller stated
    no form at all — the platform default is then used and SAID to be the platform's, not theirs."""
    try:
        from agentic_core.economy.living_vsbs import _load as _lv_load
        rec = _lv_load().get(vsb_id)
        if rec and rec.get("entity_type"):
            return str(rec["entity_type"]), "living_registry"
    except StoreUnavailable as e:
        # W472 (refutation) — an unreadable roster used to fall through to the caller's CLAIM, reopening W313
        # (a nonprofit paid an Owner profit share under a claimed 'sole' form); the binding cannot be known
        raise HTTPException(status_code=503, detail=f"{e}; the entity's form cannot be known — nothing was changed")
    except Exception:
        pass
    try:
        from agentic_core.api.vsb import _load_vsb
        v = _load_vsb(vsb_id) or {}
        stored = v.get("entity_type") or (v.get("economy") or {}).get("entity_type")
        if stored:
            return str(stored), "vsb_store"
        if v:
            # the entity IS known here and records no form: a claim must not become the binding
            # W502 (FU-250) — this refusal used to say "Register the entity (POST
            # /api/v1/economy/entity-types is the list of forms)", and /entity-types is GET-only with no
            # registration action anywhere: the owner was told to call a route that does not exist.
            raise HTTPException(status_code=422, detail=(
                f"VSB '{vsb_id}' is stored but records no legal/economic form, so the waterfall bounds "
                f"cannot be known; nothing was computed under the requested form. Record its form with "
                f"POST /api/v1/economy/entity-form {{\"vsb_id\": \"{vsb_id}\", \"entity_type\": \"...\"}} "
                f"(GET /api/v1/economy/entity-types lists the forms), then run its economy."))
    except HTTPException:
        raise
    except Exception:
        pass
    if not claimed:
        return DEFAULT_ENTITY, "platform_default"
    return claimed, "caller_claimed"


def _form_disclosure(claimed: str | None, resolved: str, source: str) -> Dict[str, Any]:
    """W488 (sweep S1.8, C5) — SAY WHEN THE CALLER'S FORM WAS NOT THE ONE USED.

    Binding the waterfall to the REGISTERED form is deliberate and stays (W313: a nonprofit could
    otherwise pay an Owner profit share by claiming entity_type='sole'). What was wrong is that the
    substitution was SILENT: the page highlighted a 'Charity · capital preserved · non-profit' card, the
    API quietly used the registry's waqf_ltd_hybrid, and the cycle paid the Owner 20% under that
    highlighted card. Every response that resolves a form now says which form was used, where it came
    from, and — when they differ — that the claim was ignored.

    W488 (refutation) — the first cut of this function read the FastAPI/pydantic DEFAULT as a claim: a
    request that stated no form at all was told 'the requested waqf_ltd_hybrid was NOT used', which is
    a claim the caller never made. A disclosure that invents the thing it discloses is the very defect
    this round exists to kill. The claim is now OPTIONAL at every surface (`entity_type: str | None =
    None`), so `claimed is None` means 'the caller stated nothing' and no claim is reported."""
    ignored = bool(claimed) and str(claimed) != str(resolved) and source != "caller_claimed"
    return {
        "entity_type": resolved,
        "entity_type_source": source,
        "claimed_entity_type": (str(claimed) if ignored else None),
        "claim_ignored": ignored,
        "form_note": (f"the form is fixed at registration: this entity is registered as '{resolved}' "
                      f"({source}), so the requested '{claimed}' was NOT used" if ignored else
                      (f"form '{resolved}' from {source} — no form was requested"
                       if not claimed else f"form '{resolved}' from {source}")),
    }


@router.post("/waterfall")
async def set_waterfall(req: WaterfallRequest, user: dict | None = Depends(get_current_user)):
    """§4/§8/§10 Owner sovereignty: adjust the profit-distribution proportions for a VSB (virtual). The
    proposal is normalised to 1.0 and BOUND by the entity template (a non-distributing form forces owner=0;
    a capital-preserving form requires capital_fund>0) — the template resolves from the VSB's STORED
    entity type, never the caller's claim. Persisted, UEG-logged, effective from the next cycle.
    Virtual/simulated only — no real funds move."""
    _require_economy_access(req.vsb_id, user)
    entity_type, et_source = _resolve_entity_type(req.vsb_id, req.entity_type)
    template = get_template(entity_type)
    waterfall, violations = validate_waterfall(req.proportions, template)
    if violations:
        raise HTTPException(status_code=400, detail={
            "violations": violations,
            "constraints": {"distributes_profit": template["distributes_profit"],
                            "capital_preserved": template["capital_preserved"]},
            "stages": _WATERFALL_STAGES})
    #  P3.30 r5 (Owner ruling 2026-10-11) - the bound, refused HERE and before the store is opened, as a plain
    #  sentence the page can print. The two older violations above keep their shape for their readers.
    from agentic_core.economy.metabolism import waterfall_bound_violations as _wbv_r5
    _out_r5 = _wbv_r5(waterfall, template, entity_type)
    if _out_r5:
        raise HTTPException(status_code=400, detail=(
            "Not saved - the waterfall is out of bound. " + " ".join(_out_r5)
            + " Nothing was written; the waterfall in force is unchanged."))
    # W472 (register FU-051) — locked, strict, atomic: an unreadable store is refused, never replaced
    from agentic_core.config import StoreUnavailable, store_lock
    try:
        with store_lock(_WATERFALL_OVERRIDES_PATH):
            overrides = _load_waterfall_overrides()
            overrides[req.vsb_id] = waterfall
            _save_waterfall_overrides(overrides)
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e} — the Owner's waterfall overrides are unchanged")
    except TimeoutError as e:
        raise HTTPException(status_code=503, detail=f"the waterfall store is busy ({e}); nothing was written")
    # Constitutional audit — the Owner adjusting the distribution policy is a material, logged act.
    #  W790 (FU-1159) - WHETHER IT WAS LOGGED IS SAID, NEVER ASSUMED. The reply said "logged to the UEG" after a
    #  try/except that swallowed a failed write, so a change the constitutional log never received read as logged.
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({
            "type": "waterfall_override", "vsb_id": req.vsb_id, "entity_type": entity_type,
            "entity_type_source": et_source,
            "entity_type_claimed": req.entity_type if req.entity_type != entity_type else None,
            "waterfall": waterfall, "by": "owner"})
        _ueg_logged, _ueg_basis = True, "written to the constitutional log (the UEG)"
    except Exception as _exc:                       # noqa: BLE001 - the change stands; the failed log is said
        _ueg_logged, _ueg_basis = False, (f"NOT written to the constitutional log ({_exc.__class__.__name__}); "
                                          f"the proportions were saved all the same")
    return {
        "vsb_id": req.vsb_id, **_form_disclosure(req.entity_type, entity_type, et_source),
        "waterfall": waterfall,
        "source": "owner_override", "applied": True,
        "ueg_logged": _ueg_logged, "ueg_basis": _ueg_basis,
        "note": ("Owner-set proportions persisted (virtual). Effective next cycle; "
                 + ("logged to the UEG. " if _ueg_logged else "NOT logged to the UEG - see ueg_basis. ")
                 + "Reset by posting the template defaults."),
    }


@router.get("/owner-payments")
async def owner_payments(vsb_id: str = "workstation-idbo", user: dict | None = Depends(get_current_user)):
    """§7 — the Owner's accrued share (virtual WST) from each cycle's §4 owner stage, plus history. Real-money
    payout rails are DISABLED and gated; no real funds move."""
    _require_economy_access(vsb_id, user)
    from agentic_core.economy.owner_payments import OwnerPaymentsUnavailable, status
    try:
        account = status(vsb_id)
    except OwnerPaymentsUnavailable as e:
        # W465 (FU-016) — an unreadable store is said, never shown as zero balances
        raise HTTPException(status_code=503, detail=str(e))
    #  Owner ruling 2026-10-12 - the payout requests for this account and where each stands, read from the
    #  Change Control records every time (a request's state is never stored on the account)
    #  W880 (FU-1009) - the owner's share on the book of record, beside what this account accrued, read every time
    from agentic_core.economy.populations import owner_share as _owner_share880
    return {**account, **_payout_requests(vsb_id), "owner_share_reconciliation": _owner_share880(vsb_id)}


class PayoutRequest(BaseModel):
    #  OWNER RULING 2026-10-12 (R1) - `owner` is REMOVED: the payee is the owner recorded on the account, and
    #  a typed name can only be wrong (the old field was never read). The model is STRICT, so a request that
    #  still sends it - or any other undeclared field - is refused 422 naming the field, never dropped.
    model_config = STRICT
    vsb_id: str = "workstation-idbo"
    amount: float = Field(gt=0, allow_inf_nan=False)   # W442 — NaN/inf/≤0 refused at the model


@router.post("/owner-payments/payout")
async def owner_payout(req: PayoutRequest, user: dict | None = Depends(get_current_user)):
    """REQUEST a VIRTUAL Owner payout. NO real funds move — real-money rails are gated until the Owner
    explicitly authorises them AND a compliance/KYC review passes.

    OWNER RULINGS 2026-10-12: the request pays nothing. It is held at Change Control until a person approves
    it, and it is paid - once, to the owner recorded on the account - when the same payout is requested again
    and the economy's gate spends that approval."""
    _require_economy_access(req.vsb_id, user)
    return _payout_governed(req, user if isinstance(user, dict) else None)


#  OWNER RULINGS 2026-10-12 - AN OWNER PAYOUT IS GOVERNED.
#
#  Until these rulings the route above paid any amount the balance covered the moment it was asked, and took
#  a payee name it never read. It now takes the path the capital fund's allocation takes (FU-794): the
#  economy's own gate (economy.governance._materiality_gate), class "payout", which has no threshold.
#    - a request files (or finds) the hold and answers "held"; the account is not touched;
#    - only an explicit decision at Change Control approves it (the hold is CRITICAL);
#    - the payout is paid when the same payout is requested again and the gate spends that approval; the
#      amount approved bounds the amount paid; approving pays nothing by itself;
#    - a rejection pays nothing, and the same request is answered "rejected" until the amount changes;
#    - an approval that was spent on a payout that was not recorded is handed back.
#  The balance is checked twice: read-only before anything is filed, and again under the store's own lock
#  when the payout is recorded (owner_payments.payout) - the second is the one that counts.
PAYOUT_STATE_LABELS = {
    "held": "held - awaiting a person's decision at Change Control; NOT PAID",
    "approved_not_applied": "approved - not paid yet: request the same payout again to apply it",
    "applied": "approved and paid (virtual)",
    "approval_spent": "approved - the approval was spent and no payout entry is stored for it",
    "rejected": "rejected - nothing was paid",
    "withdrawn": "withdrawn - nothing was paid",
}


def _payout_decision(c: dict) -> dict:
    """Who decided a payout's change, read from its own audit trail - never from a request, never assumed."""
    ev = next((e for e in reversed((c or {}).get("audit_trail") or [])
               if isinstance(e, dict) and e.get("event") in ("approved", "rejected")), None)
    if ev is None:
        return {"decision": None, "decided_by": None, "decided_by_verified": None, "decided_at": None,
                "decision_source": None}
    return {"decision": ev.get("event"), "decided_by": ev.get("by"),
            "decided_by_verified": ev.get("by_verified"), "decided_at": ev.get("ts"),
            "decision_source": (c or {}).get("decision_source")}


def _payout_request_view(c: dict, entry: dict | None) -> dict:
    """One payout request, as its Change Control record says it stands NOW. `entry` is the stored payout
    entry that names this change, when there is one."""
    from agentic_core.economy import governance as _gov
    st = c.get("status")
    if st in ("submitted", "under_review"):
        state, label = "held", PAYOUT_STATE_LABELS["held"]
    elif st == "approved" and _gov._owner_decided(c):
        state, label = "approved_not_applied", PAYOUT_STATE_LABELS["approved_not_applied"]
    elif st == "approved":
        #  an approval that is not an explicit decision releases nothing (the gate's own rule)
        state, label = "held", (PAYOUT_STATE_LABELS["held"] + " (an approval that was not an explicit decision "
                                                              "releases nothing)")
    elif st == "implemented" and entry:
        state, label = "applied", PAYOUT_STATE_LABELS["applied"]
    elif st == "implemented":
        state, label = "approval_spent", PAYOUT_STATE_LABELS["approval_spent"]
    elif st == "rejected":
        state, label = "rejected", PAYOUT_STATE_LABELS["rejected"]
    else:
        state, label = "withdrawn", PAYOUT_STATE_LABELS["withdrawn"]
    asked = c.get("payout_request") if isinstance(c.get("payout_request"), dict) else {}
    return {
        "cca_id": c.get("cca_id"), "state": state, "state_label": label, "change_status": st,
        "amount_wst": c.get("est_distributable_wst"),
        "requested_by": asked.get("requested_by"), "requested_by_verified": asked.get("requested_by_verified"),
        "requested_at": asked.get("first_requested_at") or c.get("submitted_at"),
        "payee_at_request": asked.get("payee"), "balance_at_request_wst": asked.get("balance_at_request_wst"),
        **_payout_decision(c),
        "entry_id": (entry or {}).get("id"), "paid_wst": (entry or {}).get("amount_wst"),
    }


def _payout_requests(vsb_id: str) -> dict:
    """Every payout request for one account, newest first, read from the Change Control records the gate
    filed for it. `payout_requests` is None, with the reason, when they could not be read: an unreadable
    list is never answered as an empty one."""
    try:
        from agentic_core.api import change_control as _cca
        from agentic_core.economy import governance as _gov
        from agentic_core.economy import owner_payments as _op
        title = _gov._hold_title(vsb_id, _gov.PAYOUT_SOURCE)
        paid = _op.paid_changes(vsb_id)
        rows = []
        for x in _cca._list_changes():
            if x.get("change_type") != "economy_material" or x.get("title") != title:
                continue
            c = _cca._load_change(x["cca_id"])
            if not c or not _gov._is_economy_hold(c, vsb_id, title, _gov.PAYOUT_SOURCE):
                continue
            rows.append(_payout_request_view(c, paid.get(c["cca_id"])))
        rows.sort(key=lambda r: str(r.get("requested_at") or ""), reverse=True)
        return {"payout_requests": rows,
                "payout_requests_basis": ("every Change Control record the payout gate filed for this account; "
                                          "each state is computed from that record when this is read")}
    except Exception as _err:                            # noqa: BLE001 - said, never an empty list
        return {"payout_requests": None,
                "payout_requests_basis": f"the payout requests could not be read ({type(_err).__name__})"}


def _payout_governed(req: "PayoutRequest", user: dict | None) -> dict:
    from agentic_core.api import change_control as _cca
    from agentic_core.auth.core import auth_enabled, request_owner_id
    from agentic_core.economy import governance as _gov
    from agentic_core.economy import owner_payments as _op

    #  1 - BEFORE ANYTHING IS FILED: the store is read whole (503 otherwise - W465), and an amount that is
    #  not positive or that the balance does not cover is refused, so nobody is asked to decide a payout that
    #  cannot be paid. Read-only; the check that counts is made again under the store's lock in step 3.
    try:
        facts = _op.payout_check(req.vsb_id, req.amount)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=(
            f"{e} Nothing was filed with Change Control and nothing was paid."))
    except _op.OwnerPaymentsUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e} — no payout was recorded.")
    amount, balance = facts["amount_wst"], facts["balance_wst"]
    _shown = str(req.vsb_id)[:80]
    payee = {k: facts[k] for k in ("payee", "payee_recorded", "payee_basis")}
    requester = request_owner_id(user, "single-user-mode")
    requester_verified = bool(auth_enabled() and user)
    _virtual = {"simulated": facts["simulated"], "real_money_moved": False, "real_money_rails": "DISABLED"}

    #  2 - THE GOVERNED PATH: the economy's own gate, with the account as the actor. It returns
    #  (held, consumed): held -> nothing may be paid; consumed -> an approval was spent for THIS payout and
    #  bounds it. The payout's class has no threshold (economy.governance).
    held, consumed = _gov._materiality_gate(req.vsb_id, amount, source=_gov.PAYOUT_SOURCE)

    if held is not None:
        cca_id = held.get("cca_id")
        rejected = held.get("status") == "rejected_by_change_control"
        request_recorded = None
        if cca_id and not rejected:
            #  what was asked, written onto the hold the gate filed - while it is still undecided only, so a
            #  record under review keeps exactly what its decider was shown
            _at = _gov._now()
            asked = {"vsb_id": req.vsb_id, "amount_wst": amount, "requested_by": requester,
                     "requested_by_verified": requester_verified, "requested_at": _at,
                     "payee": payee["payee"], "payee_basis": payee["payee_basis"],
                     "balance_at_request_wst": balance, "currency": "WST"}

            def _note(fresh: dict) -> None:
                if fresh.get("status") != "submitted":
                    return
                _before = fresh.get("payout_request") if isinstance(fresh.get("payout_request"), dict) else {}
                fresh["payout_request"] = {**asked, "first_requested_at": _before.get("first_requested_at") or _at}
            try:
                _cca._update_change(cca_id, _note)
                request_recorded = "recorded"
            except Exception as _note_err:               # noqa: BLE001 - said, never silent
                request_recorded = f"NOT recorded ({type(_note_err).__name__})"
        _state = "rejected" if rejected else "held"
        if rejected:
            _basis = (f"REJECTED, NOT PAID: Change Control record {cca_id} rejected exactly this payout "
                      f"({amount} WST from the account '{_shown}'). Nothing was paid and the balance is unchanged "
                      f"at {balance} WST. It is asked again, as a fresh hold, when the amount changes.")
        elif cca_id:
            _basis = (f"HELD, NOT PAID: this request is Change Control record {cca_id}. Nothing is paid until a "
                      f"person approves it there and the same payout is then requested again; the balance is "
                      f"unchanged at {balance} WST.")
        else:
            _basis = ("HELD, NOT PAID: the governed path could not file or read a hold for this request, and a "
                      "payout is never paid without one. The balance is unchanged.")
        return {
            "status": _state, "status_label": PAYOUT_STATE_LABELS[_state], "applied": False,
            "paid_wst": 0.0, "requested_wst": amount, "remaining_balance_wst": balance,
            "cca_id": cca_id, **payee,
            "requested_by": requester, "requested_by_verified": requester_verified,
            **_virtual,
            "governance": {"change_control": _state, "cca_id": cca_id, "request_recorded": request_recorded,
                           "note": held.get("note"), "basis": _basis},
            "note": _basis,
        }

    #  NOTHING IS PAID WITHOUT AN APPROVAL THE GATE SPENT FOR IT. The gate has no "proceed" answer for a
    #  payout; if it ever gave one, this refuses rather than paying on it.
    if not consumed or not consumed.get("cca_id"):
        raise HTTPException(status_code=503, detail=(
            "The governed path returned neither a hold nor an approval for this payout, so nothing was paid: "
            "a payout is paid only against an approved Change Control record."))
    cca_id, consume_id = consumed["cca_id"], consumed.get("consume_id")

    def _give_back(reason: str) -> str:
        """The approval was spent and the payout was not recorded: hand it back, and SAY what happened."""
        _r = _gov._restore_consumed_approval(consumed, vsb_id=req.vsb_id, reason=reason)
        return (f"the approval {cca_id} was given back and can be applied again" if _r == "restored" else
                f"the approval {cca_id} was NOT given back ({_r}) and stays spent; a new request files a new hold")

    #  3 - THE PAYOUT ITSELF: the balance is checked again and the entry written under the store's own lock.
    try:
        out = _op.payout(req.vsb_id, amount, requested_by=requester, requested_by_verified=requester_verified,
                         cca_id=cca_id, consume_id=consume_id)
    except ValueError as e:
        #  refused under the lock, before anything was written (the balance moved since step 1)
        raise HTTPException(status_code=400, detail=(
            f"{e} Nothing was paid; " + _give_back("the balance no longer covers the payout") + "."))
    except _op.OwnerPaymentsUnavailable as e:
        #  the strict read under the lock refused: nothing was written
        raise HTTPException(status_code=503, detail=(
            f"{e} — no payout was recorded; " + _give_back("the owner-payments store could not be read whole")
            + "."))
    except TimeoutError:
        raise HTTPException(status_code=503, detail=(
            "The owner-payments store is busy (another write held its lock) — no payout was recorded; "
            + _give_back("the owner-payments store was busy") + ". Retry."))
    except Exception as e:                               # noqa: BLE001 - the STORE says whether it was paid
        try:
            _landed = (_op.paid_changes(req.vsb_id).get(cca_id) or {}).get("consume_id") == consume_id
        except Exception:                                # noqa: BLE001 - unknown is never read as "not paid"
            _landed = None
        if _landed is False:
            raise HTTPException(status_code=503, detail=(
                f"The owner-payments store could not record the payout ({type(e).__name__}) — no payout was "
                f"recorded; " + _give_back("the owner-payments store could not record the payout") + "."))
        if _landed:
            _gov._mark_action_ran(consumed, req.vsb_id, "owner payout recorded; the request failed afterwards")
        raise HTTPException(status_code=503, detail=(
            f"The payout request failed ({type(e).__name__}) "
            + (f"AFTER the payout was recorded: the account holds an entry released by {cca_id}. Do not "
               f"request it again; read the account." if _landed else
               f"and the owner-payments store could not be read to see whether the payout was recorded, so "
               f"the approval {cca_id} stays spent. Read the account before requesting again.")))

    #  the payout is recorded: the spent approval records that its action ran (never given back after this)
    _gov._mark_action_ran(consumed, req.vsb_id, "owner payout recorded")
    approved = _cca._load_change(cca_id) or {}
    decided = _payout_decision(approved)
    _by = decided.get("decided_by")

    #  R3 - the audit event, written after the payout is stored so it never describes a payout that was not
    #  recorded; whether it landed is said in the response. (The request, the decision and the spend are
    #  already on the constitutional ledger from the gate and from Change Control, and are not written twice.)
    ueg_logged = False
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({"type": "economy.owner_payout", "vsb_id": req.vsb_id, "amount_wst": amount,
                         "entry_id": out.get("entry_id"), "payee": out.get("payee"),
                         "payee_recorded": out.get("payee_recorded"),
                         "requested_by": requester, "requested_by_verified": requester_verified,
                         "cca_id": cca_id, "consume_id": consume_id, "decided_by": _by,
                         "simulated": out.get("simulated"), "real_money_moved": False,
                         "disclaimer": "Virtual/simulated WST — no real funds moved."})
        ueg_logged = True
        _audit_event = "recorded"
    except Exception as _ueg_err:                        # noqa: BLE001 - said, never silent
        _audit_event = f"NOT recorded ({type(_ueg_err).__name__})"

    _basis = (f"PAID (VIRTUAL): Change Control record {cca_id} was approved by "
              + (f"'{_by}'" if _by else "a decider its record does not name")
              + (" (an authenticated principal)" if decided.get("decided_by_verified") else
                 " (a name the platform did not check)")
              + f" as an explicit decision, and this payout spent that approval. {amount} WST left the "
                f"owner-payments account '{_shown}'"
              + (f" for '{out.get('payee')}', the owner the entity's record names" if out.get("payee_recorded") else
                 "; the entity has no owner record, so no payee is named")
              + ". No real money moved.")
    return {
        **out,
        "status": "paid", "status_label": PAYOUT_STATE_LABELS["applied"], "applied": True,
        "requested_wst": amount,
        "ueg_logged": ueg_logged, "audit_event": _audit_event,
        "governance": {"change_control": "approved", "cca_id": cca_id, "consume_id": consume_id,
                       "decided_by": _by, "decided_by_verified": decided.get("decided_by_verified"),
                       "decided_at": decided.get("decided_at"), "decision_source": decided.get("decision_source"),
                       "approved_amount_wst": approved.get("est_distributable_wst"), "basis": _basis},
        "note": (str(out.get("note") or "")
                 + (" The audit event is on the constitutional ledger." if ueg_logged else
                    f" The audit event was {_audit_event} on the constitutional ledger.")),
    }


class LifecycleRequest(BaseModel):
    to: str                       # juvenile · mature · senescent · dormant · awake (retired is refused)
    note: str = ""


@router.post("/living-vsbs/{vsb_id}/lifecycle")
async def living_vsb_lifecycle(vsb_id: str, req: LifecycleRequest, user: dict | None = Depends(get_current_user)):
    """P3.26 clause (2) — move an entity along its life cycle: dormancy is self-service and reversible, and
    retirement is refused here because death is governed through Change Control. The transition is recorded
    against the caller; a refusal names its rule and is a 409, so it cannot be read as a success."""
    _require_economy_access(vsb_id, user)
    from agentic_core.economy.living_vsbs import set_lifecycle
    _who = ((user.get("username") or user.get("user_id")) if isinstance(user, dict) else None)
    res = set_lifecycle(vsb_id, req.to, by=str(_who or "owner (single-user mode)"), note=req.note)
    if res.get("refused"):
        raise HTTPException(status_code=409, detail=res)
    return res


class RemovalRequest(BaseModel):
    why: str


def _owner_only_r5(user: dict | None, what: str) -> None:
    """P3.30 r5 (Owner ruling 2026-10-11) - an act that is the Owner's alone. With authentication on, the
    Owner is the admin; anyone else is refused with a plain sentence. With authentication off there is one
    user and it is the Owner (single-user mode), as everywhere else in this router. The switch is READ here
    and never set."""
    from agentic_core.auth.core import auth_enabled
    if not auth_enabled():
        return
    if not isinstance(user, dict) or user.get("role") != "admin":
        raise HTTPException(status_code=403, detail=(
            f"Only the Owner may {what} (Owner ruling 2026-10-11). Nothing was changed."))


class ProtectedEntitiesRequest(BaseModel):
    model_config = STRICT   # W1796 (G14): an edit refuses a field it does not take, by name - see _strict_models
    entities: Dict[str, str] = {}      # {vsb_id: why it is protected}
    owner_confirms: bool = False       # the caller states this is the Owner's own direction


class MitosisRequest(BaseModel):
    child_name: str
    amount_wst: float
    why: str


@router.post("/living-vsbs/{vsb_id}/propose-mitosis")
async def living_vsb_propose_mitosis(vsb_id: str, req: MitosisRequest, user: dict | None = Depends(get_current_user)):
    """P3.26 clause (5) — a MATURE entity proposes to divide through Change Control: the child inherits its
    constitution verbatim and is funded from the parent's reserve fund. Nothing moves until implemented."""
    _require_economy_access(vsb_id, user)
    from agentic_core.economy.turnover import propose_mitosis
    _who = ((user.get("username") or user.get("user_id")) if isinstance(user, dict) else None)
    res = await propose_mitosis(vsb_id, req.child_name, req.amount_wst, req.why, by=str(_who or "owner (single-user mode)"))
    if not res.get("filed"):
        raise HTTPException(status_code=409, detail=res)
    return res


@router.post("/living-vsbs/{vsb_id}/propose-removal")
async def living_vsb_propose_removal(vsb_id: str, req: RemovalRequest, user: dict | None = Depends(get_current_user)):
    """P3.26 clause (7) — PROPOSE a removal through Change Control, naming what and why. Refused (409) for an
    entity any never-auto-retire rule protects or cannot clear; nothing moves until the change is approved and
    implemented, which re-checks before it retires anything."""
    _require_economy_access(vsb_id, user)
    _owner_only_r5(user, "propose the removal of an entity")     # P3.30 r5 - removable only by the Owner
    from agentic_core.economy.turnover import propose_removal
    _who = ((user.get("username") or user.get("user_id")) if isinstance(user, dict) else None)
    res = await propose_removal(vsb_id, req.why, by=str(_who or "owner (single-user mode)"))
    if not res.get("filed"):
        raise HTTPException(status_code=409, detail=res)
    return res


class RestoreRequest(BaseModel):
    why: str


@router.post("/living-vsbs/{vsb_id}/propose-restore")
async def living_vsb_propose_restore(vsb_id: str, req: RestoreRequest, user: dict | None = Depends(get_current_user)):
    """FU-869 (W833, Owner ruling 2026-10-11) — PROPOSE returning a retired entity to the living roster, through
    Change Control: the way back from a removal, built before any removal can be performed. The Owner's alone, as a
    removal is. Refused (409) for an entity that is not retired, or whose state before retirement is not recorded;
    nothing changes until the change is approved and implemented, which re-checks before it restores anything. The
    balance its retirement moved to the Capital Fund stays in the fund."""
    _require_economy_access(vsb_id, user)
    _owner_only_r5(user, "propose the restore of an entity")
    from agentic_core.economy.turnover import propose_restore
    _who = ((user.get("username") or user.get("user_id")) if isinstance(user, dict) else None)
    res = await propose_restore(vsb_id, req.why, by=str(_who or "owner (single-user mode)"))
    if not res.get("filed"):
        raise HTTPException(status_code=409, detail=res)
    return res


@router.get("/living-vsbs/{vsb_id}/retirement-check")
async def living_vsb_retirement_check(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """P3.26 clause (4) — every never-auto-retire rule for this entity, each with its verdict and basis. Read-only:
    it retires nothing. An entity is refused when ANY rule protects it or cannot be checked."""
    _require_economy_access(vsb_id, user)
    from agentic_core.economy.turnover import retirement_refusal
    return retirement_refusal(vsb_id)


@router.get("/protected-entities")
async def protected_entities(user: dict | None = Depends(get_current_user)):
    """P3.30 r5 (Owner ruling 2026-10-11) - the Owner's rule and what is protected now. Read-only."""
    _owner_only_r5(user, "read the protected-entities record")
    from agentic_core.economy.turnover import protected_state
    return protected_state()


@router.put("/protected-entities")
async def name_protected_entities(req: ProtectedEntitiesRequest, user: dict | None = Depends(get_current_user)):
    """P3.30 r5 (Owner ruling 2026-10-11) - the Owner NAMES the entities the rule protects beside the apex.

    The repository cannot know which entities are the Owner's own, so nothing here guesses: the record is
    written only from what the Owner states, each id must be a stored entity, and an empty list is refused
    (that would clear every entity for removal by saying nothing). The earlier record, if any, is KEPT in the
    new one's history. Virtual-only; nothing is removed, retired or moved by this route."""
    _owner_only_r5(user, "name the protected entities")
    if not req.owner_confirms:
        raise HTTPException(status_code=400, detail=(
            "Not recorded: state that this is the Owner's own direction (owner_confirms). Nothing was written."))
    named = {str(k).strip(): str(v).strip() for k, v in (req.entities or {}).items() if str(k).strip()}
    if not named:
        raise HTTPException(status_code=400, detail=(
            "Not recorded: no entity was named. An empty record would clear every entity for removal, so it "
            "is refused. Nothing was written."))
    _no_why = sorted(k for k, v in named.items() if not v)
    if _no_why:
        raise HTTPException(status_code=400, detail=(
            f"Not recorded: no reason was given for {', '.join(_no_why)}. Nothing was written."))
    from agentic_core.api.vsb import _load_vsb
    _absent = sorted(k for k in named if not _load_vsb(k))
    if _absent:
        raise HTTPException(status_code=400, detail=(
            f"Not recorded: {', '.join(_absent)} is not a stored entity, so naming it would protect nothing. "
            f"Nothing was written."))
    import time as _time
    from agentic_core.config import atomic_write_json, data_path, read_json_strict, store_lock
    from agentic_core.economy import turnover as _to
    _who = ((user.get("username") or user.get("user_id")) if isinstance(user, dict) else None)
    _path = data_path(_to.PROTECTED_RECORD)
    try:
        _path.parent.mkdir(parents=True, exist_ok=True)
        with store_lock(_path):
            _prev = read_json_strict(_path, missing=None, expect=dict)
            _hist = list((_prev or {}).get("history") or [])
            if _prev is not None:
                _hist.append({"entities": _prev.get("entities"), "named_by": _prev.get("named_by"),
                              "named_at": _prev.get("named_at")})
            atomic_write_json(_path, {
                "entities": named, "named_by": str(_who or "owner (single-user mode)"),
                "named_at": _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime()),
                "ruling": _to.protected_rule().get("ruling"), "history": _hist})
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001 - an unreadable record is refused, never replaced
        raise HTTPException(status_code=503, detail=(
            f"Not recorded: the protected-entities record could not be read or written "
            f"({e.__class__.__name__}). The earlier record is unchanged."))
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({"type": "protected_entities_named", "entities": sorted(named),
                         "by": str(_who or "owner (single-user mode)")})
    except Exception:  # noqa: BLE001 - the record is written; the ledger entry is best-effort, as elsewhere here
        pass
    return _to.protected_state()


@router.get("/living-vsbs")
async def living_vsbs(user: dict | None = Depends(get_current_user)):
    """§4 — the established VSB enterprises the organism autonomously tends (each continually operated via
    paced virtual economy cycles on the circadian heartbeat). Virtual/simulated."""
    from agentic_core.economy.living_vsbs import list_living
    res = list_living()
    # §14 (W320) — under auth the listing is tenant-scoped: entities whose stored record the caller
    # cannot access are omitted (registered-only/platform entities remain admin-only).
    from agentic_core.auth.core import auth_enabled
    if auth_enabled():
        from agentic_core.api.vsb import _load_vsb
        u = user if isinstance(user, dict) else None
        rows = []
        for v in res.get("living_vsbs", []):
            try:
                ent = _load_vsb(v.get("vsb_id"))
            except Exception:
                ent = None
            #  W2703 - by the entity's account id; an entity with no readable record, the administrator's
            from agentic_core.auth import owner_ids as _oi2703
            #  review 2 of G08 (FU-2644) - a customer business's unreadable record: a current grant, nothing logged
            if _oi2703.may(u, ent) if isinstance(ent, dict) else _oi2703.admin_reach(u, v.get("vsb_id"), "entity",
                                                                                      log_denied=False):
                rows.append(v)
        res["living_vsbs"] = rows
        for count_key in ("living", "total", "count"):
            if count_key in res:
                res[count_key] = len(rows)
    # W475 (ledger v4 R2.0) — the listing says whether the organism tends the roster at all (the lever), so
    # 'the established VSB enterprises the organism autonomously tends' is never read as a present-tense fact
    # while Self-run is off.
    try:
        from agentic_core.organism.heartbeat import heartbeat as _hb
        _lever, _beating = bool(getattr(_hb, "auto_economy", False)), bool(getattr(_hb, "running", False))
        res["autonomous_cycles"] = _lever and _beating      # (refutation) a stopped heartbeat tends nothing
        if not res["autonomous_cycles"]:
            res["autonomous_cycles_note"] = ("OFF — " + ("the heartbeat's Self-run lever is off" if not _lever else
                                                         "the heartbeat is stopped although Self-run is on")
                                             + ": no roster cycle runs until both are on (the Heartbeat page)")
    except Exception:
        res["autonomous_cycles"] = None
    return res


class TransferRequest(BaseModel):
    from_vsb: str
    to_vsb: str
    # W442 — NaN passed every engine guard (nan <= 0 is False) and permanently poisoned the
    # sender's reserve_fund; refused at the model AND at validate_transfer (belt and braces).
    amount: float = Field(gt=0, allow_inf_nan=False)
    memo: str = ""
    #  W759 (FU-874) - a caller that may resend names the request: the same key from the same sender is the SAME
    #  transfer (replayed, never posted twice). With no key, two requests are two transfers, as they may mean.
    idempotency_key: Optional[str] = Field(default=None, min_length=8, max_length=80, pattern=r"^[A-Za-z0-9._:-]+$")


@router.post("/transfer")
async def inter_vsb_transfer(req: TransferRequest, user: dict | None = Depends(get_current_user)):
    """Federation seed — generated Enterprise IDBOs TRANSACT: the sender pays from its reserve fund
    (balanced double-entry posting, refused on insufficient virtual funds) and the receiver's next
    metabolic cycle consumes the amount as intake revenue (enters its §4 waterfall). gaas.v5-gated;
    MATERIAL transfers are held for Change Control like material distributions; UEG-logged.
    Virtual WST only — no real funds."""
    # §14 (W320) — the SENDER must be the caller's own entity: previously any authenticated user
    # could drain any tenant's reserve by naming it as from_vsb. (Receiving is a payment — the
    # recipient needs no consent to be paid.)
    _require_economy_access(req.from_vsb, user)
    from agentic_core.api.vsb import refuse_restricted as _rr3111
    _rr3111(str(req.from_vsb or ""), "payment")   # BM-10 (W3111, G38) - a restricted customer business pays nobody
    _tid = None
    if req.idempotency_key:
        import hashlib as _hl
        _tid = "xfer-" + _hl.sha256(f"{req.from_vsb}\x1f{req.idempotency_key}".encode()).hexdigest()[:20]
    return await _transfer_core(req, transfer_id=_tid)


class CompleteTransferRequest(BaseModel):
    from_vsb: str


_TRANSFER_ID_RE = re.compile(r"^xfer-[A-Za-z0-9]{1,40}$")


@router.post("/transfers/{transfer_id}/complete")
async def complete_transfer(transfer_id: str, req: CompleteTransferRequest,
                            user: dict | None = Depends(get_current_user)):
    """W466 (register FU-023) — complete ONE transfer whose sender was debited and whose receiver was never credited:
    the receiver is credited once, and nothing is ever debited (a replay that requires the debit). Only a debit made
    since W466 carries the marker this needs; the sender must be the caller's own entity."""
    _require_economy_access(req.from_vsb, user)
    if not _TRANSFER_ID_RE.match(transfer_id):
        raise HTTPException(status_code=422, detail="Not a transfer id.")
    from agentic_core.economy import transfers as _tr
    rep = await asyncio.to_thread(_tr.reconcile_receiver_legs, 0.0, 1, transfer_id, req.from_vsb)
    if rep.get("skipped"):
        raise HTTPException(status_code=503, detail=f"{rep['skipped']} — nothing was done; complete it again later.")
    item = (rep.get("items") or [{}])[0]
    outcome = item.get("outcome")
    if outcome == "completed":
        return {"status": "completed", "transfer_id": transfer_id, "to_vsb": item.get("to_vsb"),
                "amount_wst": item.get("amount_wst"), "receiver_living": item.get("receiver_living"),
                "note": "The receiver was credited once; nothing was debited again (virtual WST)."}
    if outcome in ("already_credited", "close_failed"):
        return {"status": "already_credited", "transfer_id": transfer_id,
                "note": "The receiver's queue already held this transfer — nothing more was credited."
                        + (" Its ledger mark could not be closed just now (nothing is missing); completing it again, or "
                           "the reconciliation pass, closes it." if outcome == "close_failed" else "")}
    if outcome == "left_to_settlement":
        raise HTTPException(status_code=409, detail=(
            "A service-contract settlement is completing this payment right now — settle it again if it fails; "
            "nothing was done here."))
    if outcome == "failed":
        raise HTTPException(status_code=503, detail=f"The transfer could not be completed ({item.get('error')}) — "
                                                    "nothing was debited; complete it again once the cause clears.")
    # no open leg: say which of the three it is
    try:
        path = _tr._ledger_path(req.from_vsb)
        postings = _tr._read_ledger_strict(path).get("postings", []) if path.exists() else []
    except Exception as err:
        raise HTTPException(status_code=503, detail=(
            f"{req.from_vsb}'s ledger could not be read ({type(err).__name__}) — nothing was done."))
    mine = [p for p in postings if _tr._posting_names(p, transfer_id)]
    if not mine:
        raise HTTPException(status_code=404, detail=(
            f"No debit for transfer {transfer_id} on {req.from_vsb}'s ledger — there is nothing to complete."))
    if any(isinstance(p.get("transfer"), dict) and p.get("receiver_leg") == "credited" for p in mine):
        return {"status": "already_credited", "transfer_id": transfer_id,
                "note": "This transfer's receiver was already credited — nothing more was done."}
    if any(isinstance(p.get("transfer"), dict) for p in mine):
        # W466 (refutation) — a MARKED debit the pass could not examine (its ledger unreadable for a moment, or not yet
        # old enough to be seen): never the "before W466" answer, which would be untrue and discourage the retry
        raise HTTPException(status_code=503, detail=(
            f"Transfer {transfer_id}'s receiver leg is still open but could not be examined just now "
            f"({rep.get('ledgers_unreadable') or 0} ledger(s) unreadable) — nothing was done; complete it again."))
    raise HTTPException(status_code=409, detail=(
        f"Transfer {transfer_id} was debited before W466 and carries no receiver-leg record, so whether its receiver "
        "was credited cannot be proven — completing it could credit the receiver twice. Check the receiver's queue "
        "for this id; nothing was done."))


@router.get("/transfers/open")
async def open_transfers(from_vsb: str, user: dict | None = Depends(get_current_user)):
    """W466 (refutation) — the sender's transfers whose debit posted and whose receiver credit is missing (marked since
    W466), so the page can offer Complete for each even after a reload or an entity switch; legs whose receiver WAS
    credited (only the ledger mark is open) and payments a live settlement is completing are listed apart. Read-only."""
    _require_economy_access(from_vsb, user)
    from agentic_core.economy import transfers as _tr
    res = await asyncio.to_thread(_tr.open_legs_for, from_vsb)
    return {"from_vsb": from_vsb, **res, "disclaimer": "Virtual/simulated WST — no real funds moved."}


@router.get("/transfers/intake-sources")
async def transfer_intake_sources(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """P3.30 (FU-745; OWNER RULING 2026-10-10: not reversed, but flagged) - the credits recorded for an
    entity, each with whether its sender is a registered living entity now. READ-ONLY: nothing is moved,
    reversed or written. Owner-scoped like every other read of an entity's economy."""
    _require_economy_access(vsb_id, user)
    from agentic_core.economy import transfers as _tr
    return await asyncio.to_thread(_tr.intake_sources, vsb_id)


@router.post("/transfers/reconcile")
async def reconcile_transfers(user: dict | None = Depends(get_current_user)):
    """W466 (register FU-023) — complete every stranded transfer (a debited sender, an uncredited receiver) older than
    two minutes. Platform-scoped (admin-only under auth). The heartbeat runs the same pass every fifth beat while
    autonomous economy is on."""
    _require_economy_access("workstation-idbo", user)
    from agentic_core.economy.transfers import reconcile_receiver_legs
    rep = await asyncio.to_thread(reconcile_receiver_legs)
    return {**rep, "disclaimer": "Virtual/simulated WST — no real funds moved."}


def _debited_phrase(reused_id: Optional[str]) -> str:
    """W502 (FU-057) — "Nothing was debited" is true of THIS request. A settlement retries under
    the transfer id its claim persisted, so when the caller supplied the id an EARLIER attempt may
    have debited: saying nothing was debited then tells the client its money is untouched when it
    may not be. Settling again is still safe — it asks the ledger first and never pays twice."""
    if reused_id:
        return (f"This attempt debited nothing; an earlier attempt under transfer id {reused_id} may "
                f"have, and this answer cannot tell")
    return "Nothing was debited"


def _refusal_reason(e: Exception) -> str:
    """W1000 - the reason a transfer refusal gives, without the sentence its answer adds for itself. Both answers
    that carry a ledger refusal say whether anything was debited, and a reason that said "Nothing was debited."
    as well was answered "... from the postings.. Nothing was debited - retry again ..."; the two read it one way,
    here."""
    return (str(e).replace("; nothing was written", "").replace("; nothing was debited", "")
            .replace(" Nothing was debited.", "") or type(e).__name__).strip("'\"")


async def _transfer_core(req: TransferRequest, transfer_id: Optional[str] = None, *,
                         context: str = "transfer", gate_source: Optional[str] = None) -> dict:
    """The transfer itself, after the caller's access check. W465: a service-contract settlement passes the
    transfer id its claim persisted, so a retry after a crash posts under the SAME id (record_transfer is idempotent
    on it) instead of minting a fresh one and debiting the client twice. Every dependency stays imported at call
    time (tests substitute them on their modules)."""
    from agentic_core.economy.governance import _materiality_gate, _ueg_log
    from agentic_core.economy.transfers import (PendingStoreUnavailable, SenderLedgerUnavailable, record_transfer,
                                                validate_transfer)

    # side-effect-free validation FIRST → clean HTTP codes, nothing posted on refusal
    try:
        # W505 (FU-286) — OFF THE LOOP. This reads the sender ledger and the living roster through the strict
        # read, whose retries sleep up to 0.50s on a lasting sharing violation. to_thread re-raises, so every
        # handler below still answers on the same exception.
        await asyncio.to_thread(validate_transfer, req.from_vsb, req.to_vsb, req.amount)
    except SenderLedgerUnavailable as e:
        # W468 (register FU-041) — an unreadable sender ledger read as empty books and answered 400 "insufficient funds"
        why = _refusal_reason(e).rstrip(".")          # W1000: its answer ends the sentence
        again = "settle" if context == "settlement" else "try"
        raise HTTPException(status_code=503,
                            headers={"X-Transfer-Debited": "unknown" if transfer_id else "false",
                                     **({"X-Transfer-Id": transfer_id} if transfer_id else {})},
                            detail=(f"{why}. {_debited_phrase(transfer_id)} — {again} again once the ledger is "
                                    "readable (a debit from an earlier transfer may be stranded on it)."))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e).strip("'\""))
    except StoreUnavailable as e:
        # W472 (refutation) — the living roster could not be read whole: the receiver cannot be known, nothing debited
        raise HTTPException(status_code=503,
                            headers={"X-Transfer-Debited": "unknown" if transfer_id else "false",
                                     **({"X-Transfer-Id": transfer_id} if transfer_id else {})},
                            detail=(f"{e}; the receiver cannot be confirmed — "
                                    f"{_debited_phrase(transfer_id).lower()}"))

    # W463 — the gate binds the approval to this amount AND this counterparty, and hands back exactly
    # what it spent (None when nothing was spent) so a transfer that does not post gives back only that
    # W502 (FU-035) — a contract settlement passes source "contract:<id>", which gives its hold its
    # own class and a title naming the contract. Without it, two material contracts between the
    # same client and provider shared one hold: approving one released the other.
    held, consumed = _materiality_gate(req.from_vsb, round(float(req.amount), 2),
                                       source=gate_source or "transfer",
                                       counterparty=req.to_vsb)
    if held is not None:
        return {"transfer": None, "governance": held}
    from agentic_core.economy.governance import _mark_action_ran, _restore_consumed_approval

    # W442 — one transfer_id for the whole request: the gaas fallback could re-run the action
    # after it had ALREADY posted (an interceptor exception after execution), debiting the sender
    # twice for one request. record_transfer is idempotent on the id, so the retry is now a no-op.
    import uuid as _uuid
    _xfer_id = transfer_id or f"xfer-{_uuid.uuid4().hex[:10]}"
    posted = {"done": False}

    def _give_back_unless_debited(reason: str) -> None:
        # record_transfer debits and queues in two steps, so the approval comes back only when the sender's
        # ledger shows NO debit for this transfer id; an unreadable ledger keeps it spent (a second release
        # would be the worse error) and says so
        if not consumed or posted["done"]:
            return None
        from agentic_core.economy.transfers import debit_posted
        ledger_error = None
        try:
            debited = bool(debit_posted(req.from_vsb, _xfer_id))
        except Exception as err:
            debited, ledger_error = None, f"{type(err).__name__}: {str(err)[:120]}"
        if debited is False:
            _restore_consumed_approval(consumed, vsb_id=req.from_vsb, reason=reason)
            return "returned"
        # the debit posted, or cannot be ruled out: never given back. Only a CONFIRMED debit counts as the released
        # action having run (W463, fifth refutation): an unknown one stays unmarked, so it never lifts an older
        # rejection — a request for the rejected transfer is then asked again only for an explicit decision
        if debited:
            _mark_action_ran(consumed, req.from_vsb, "transfer debit posted")
        # W463 (fourth refutation) — the record says which: a confirmed debit, or a ledger that could not be read
        _ueg_log({"type": "economy.materiality_approval_spent_cycle_failed", "vsb_id": req.from_vsb,
                  "source": "transfer", "cca_id": consumed.get("cca_id"),
                  "consume_id": consumed.get("consume_id"), "transfer_id": _xfer_id,
                  "debit_confirmed": bool(debited), **({"ledger_error": ledger_error} if ledger_error else {}),
                  "note": ("the transfer did not complete, but the sender's ledger shows its debit; the approval "
                           "stays spent. Do NOT re-run the transfer — the debit posted and the receiver leg may be "
                           "missing (repairing it replays this transfer_id)" if debited else
                           "the transfer did not complete and the sender's ledger could not be read, so whether its "
                           "debit posted is unknown; the approval was kept spent for that reason. Check the sender's "
                           "ledger for this transfer_id before re-approving or re-running the transfer")})
        return "kept_debited" if debited else "kept_unknown"

    def _failure_answer(e: Exception):
        """What the caller is told when the transfer did not complete: the sender's ledger decides. Returns the
        exception to raise (the original one only for an unexpected fault that debited nothing)."""
        from agentic_core.economy.transfers import debit_posted
        try:
            debited = bool(debit_posted(req.from_vsb, _xfer_id))
        except Exception:
            debited = None
        settling = context == "settlement"
        why = _refusal_reason(e)                      # W1000
        headers = {"X-Transfer-Id": _xfer_id,
                   "X-Transfer-Debited": "true" if debited else ("false" if debited is False else "unknown")}
        again = "settle" if settling else "try"
        if isinstance(e, StoreUnavailable) and debited is False:
            headers["X-Transfer-Debited"] = "false"
            return HTTPException(status_code=503, headers=headers, detail=(
                f"{why}. Nothing was debited — {again} again once the store is readable."))
        if isinstance(e, SenderLedgerUnavailable):
            # refused under the ledger's lock before any posting: THIS request debited nothing.
            # W502 (FU-057) — the header used to be overridden to "false" even when `debited` came
            # back UNKNOWN (debit_posted itself raised), publishing an unknown as a certainty; and a
            # settlement reuses a persisted id, so an earlier attempt under it may have debited.
            _reused = _xfer_id if settling else None
            # A FRESH id: this request is the only attempt under it and the refusal happened under the
            # ledger's lock before any posting, so "false" is TRUE even when debit_posted cannot read.
            # A REUSED id (a settlement retrying under its claim's id) is the only case where an earlier
            # attempt may have debited, and only there is the honest answer "unknown".
            if not _reused:
                headers["X-Transfer-Debited"] = "false"
            elif debited is not None:
                headers["X-Transfer-Debited"] = "true" if debited else "unknown"
            return HTTPException(status_code=503, headers=headers, detail=(
                f"{why}. {_debited_phrase(_reused)} — {again} again once the ledger is readable (a debit "
                "from an earlier transfer may be stranded on it)."))
        if debited is False:
            if isinstance(e, ValueError):
                return HTTPException(status_code=400, detail=str(e), headers=headers)
            if isinstance(e, LedgerWriteRefused):
                # W468 (second refutation) — the posting would have left the sender's books in a refused shape
                return HTTPException(status_code=409, headers=headers, detail=f"{why}. Nothing was debited.")
            if isinstance(e, KeyError):
                return HTTPException(status_code=404, detail=why, headers=headers)
            if isinstance(e, PendingStoreUnavailable):
                return HTTPException(status_code=503, headers=headers, detail=(
                    f"{why}. Nothing was debited — {again} again once the store is readable."))
            if isinstance(e, TimeoutError):
                return HTTPException(status_code=503, headers=headers, detail=(
                    f"A store this {'settlement' if settling else 'transfer'} needs was busy ({why}). Nothing was "
                    f"debited — {again} again."))
            return e
        if debited:
            # …and the receiver's queue says whether the credit landed (an error raised after both steps is not a
            # missing leg, and must not be told to complete one)
            try:
                from agentic_core.economy.transfers import _read_pending
                rec = _read_pending().get(req.to_vsb) or {}
                ids = rec.get("credited_ids") if isinstance(rec.get("credited_ids"), list) else [
                    t.get("transfer_id") for t in (rec.get("transfers") or []) if isinstance(t, dict)]
                receiver = "credited" if _xfer_id in set(ids) else "not_credited"
            except Exception:
                receiver = "unknown"
            headers["X-Transfer-Receiver"] = receiver
            if receiver == "credited":
                return HTTPException(status_code=500, headers=headers, detail=(
                    f"{'This settlement' if settling else f'Transfer {_xfer_id}'} posted — the "
                    f"{'client' if settling else 'sender'} was debited and the {'provider' if settling else 'receiver'} "
                    f"credited — but the request then failed ({type(e).__name__}: {why}). Nothing is missing; "
                    + ("settle again to record it — it pays nothing more." if settling else "do NOT re-run it.")))
            logged = _ueg_log({"type": "economy.transfer_receiver_leg_missing", "vsb_id": req.from_vsb,
                               "to_vsb": req.to_vsb, "amount_wst": req.amount, "transfer_id": _xfer_id,
                               "context": context, "error": f"{type(e).__name__}: {why[:200]}",
                               "receiver_credited": None if receiver == "unknown" else False,
                               "note": "the sender was debited and the receiver was not credited; completing this "
                                       "transfer id credits the receiver once and never debits again"})
            reached = ("has not reached the {q}'s queue" if receiver == "not_credited" else
                       "may not have reached the {q}'s queue (that queue could not be read)")
            if settling:
                detail = (f"{why}. This settlement's payment ({_xfer_id}) debited the client but "
                          + reached.format(q="provider") + " — settle again once the cause clears: it completes the "
                          "payment without paying twice.")
            else:
                detail = (f"{why}. Transfer {_xfer_id} debited the sender (its ledger shows the debit) but "
                          + reached.format(q="receiver") + ". Do NOT re-run the transfer — a new request debits again. "
                          f"Complete it once the cause clears (POST /api/v1/economy/transfers/{_xfer_id}/complete, the "
                          "page's Complete button): the receiver is credited once and nothing is debited again"
                          + (" (recorded on the constitutional ledger)." if logged else
                             "; the ledger entry recording it did not land — note the transfer id now."))
            return HTTPException(status_code=503, detail=detail, headers=headers)
        return HTTPException(status_code=503, headers=headers, detail=(
            f"{why}. Whether this {'settlement' if settling else 'transfer'} ({_xfer_id}) debited the "
            + ("client is unknown (its ledger could not be read) — settle again: it asks the ledger first and never "
               "pays twice." if settling else
               "sender is unknown (its ledger could not be read) — check the sender's ledger for this id before "
               "re-running; a new request would debit again.")))

    async def _action():
        posted["started"] = True
        out = await asyncio.to_thread(record_transfer, req.from_vsb, req.to_vsb, req.amount, req.memo,
                                                transfer_id=_xfer_id)
        posted["done"], posted["out"] = True, out
        _mark_action_ran(consumed, req.from_vsb, "transfer posted inside the gate")
        return out

    try:
        try:
            from agentic_core.gaas.v5 import UnifiedConstitutionalInterceptorV16Omega, UEGLogger
            gov = UnifiedConstitutionalInterceptorV16Omega("economy-node", UEGLogger())
            result = await gov.intercept({"intent": "inter_vsb_transfer", "from": req.from_vsb,
                                          "to": req.to_vsb, "amount_wst": req.amount}, _action)
            transfer = result.output
            governance = {"status": result.status, "checkpoint": result.checkpoint_id}
            if not isinstance(transfer, dict) and posted["done"]:
                #  W3201 (review) - THE ACTION POSTED AND THE GATE THEN WITHHELD ITS OUTPUT (a Horizon guardrail over
                #  the transfer's own words - its memo - answers "blocked" after execution). The money moved: this
                #  used to answer {"transfer": None}, read as "nothing was paid", and a retry without an idempotency
                #  key paid again. The posted transfer is returned, with the gate's verdict beside it.
                transfer = posted["out"]
                governance.update({"action_ran": True, "reason": getattr(result, "reason", None),
                                   "note": "the gate answered after the transfer had posted; it is not undone and "
                                           "must not be re-run"})
                _ueg_log({"type": "economy.transfer_posted_gate_withheld", "vsb_id": req.from_vsb,
                          "to_vsb": req.to_vsb, "transfer_id": _xfer_id, "status": result.status,
                          "note": "the transfer posted; the gate's answer came after execution"})
            elif not isinstance(transfer, dict):   # the gate blocked the action — never fabricate a transfer
                if consumed:
                    governance["approval_cca_id"] = consumed.get("cca_id")   # W465 — the settle note names it
                # W442 refuter catch: the materiality approval was consumed before this gate ran;
                # blocked means nothing posted, so the Owner's approval must not stay spent.
                if not posted["done"]:
                    returned = _restore_consumed_approval(consumed, vsb_id=req.from_vsb,
                                                          reason=f"gaas gate {result.status} — no transfer posted")
                    if consumed:
                        governance["approval_returned"] = returned   # W465 — what the give-back actually did
                elif consumed:
                    governance["approval_returned"] = "not_returned_action_ran"
                return {"transfer": None, "governance": governance}
        except ValueError:
            raise
        except Exception as e:
            if posted["done"]:
                # W463 (refuter) — the action fully POSTED and the gate raised afterwards (e.g. its checkpoint
                # write): the transfer is returned as posted, never replayed — a replay that met a second fault
                # reported a posted transfer as failed, and a client retry paid twice
                transfer = posted["out"]
                _ueg_log({"type": "economy.governance_bypass", "vsb_id": req.from_vsb, "source": "transfer",
                          "error": str(e)[:200], "note": "the transfer posted; the gate raised after execution (logged loudly)."})
                governance = {"status": "gate_raised_after_execution", "error": str(e)[:160]}
            elif posted.get("started"):
                # W463 (third refutation) — the gate ALLOWED the action and the action raised part-way (e.g. the
                # receiver queue's lock timed out after the debit). That is not a gate outage.
                #  W3201 (review) - THE RETRY GOES BACK THROUGH THE GATE. It used to replay record_transfer here,
                #  outside the gate's output check and checkpoint. Now one idempotent retry runs inside a fresh
                #  interception (record_transfer completes a debit that posted, under the same id, and never debits
                #  twice). If that retry is refused, raises or does not post, nothing runs outside the gate: the
                #  error goes to the handler below, which answers from the sender's ledger (a posted debit is named
                #  with its id and completed by /transfers/{id}/complete or the reconciliation pass; an approval
                #  comes back only when no debit posted).
                _first = f"{type(e).__name__}: {str(e)[:160]}"
                try:
                    retry_gov = UnifiedConstitutionalInterceptorV16Omega("economy-node", UEGLogger())
                    result = await retry_gov.intercept({"intent": "inter_vsb_transfer", "from": req.from_vsb,
                                                        "to": req.to_vsb, "amount_wst": req.amount}, _action)
                except Exception as e2:
                    if not posted["done"]:
                        raise e2 from None
                    result = None                      # it posted inside the gate; the gate raised after
                if not posted["done"]:
                    raise e
                transfer = posted["out"]
                governance = {"status": getattr(result, "status", None) or "gate_raised_after_execution",
                              "checkpoint": getattr(result, "checkpoint_id", None),
                              "retried_inside_gate": True, "first_attempt_error": _first}
                _ueg_log({"type": "economy.transfer_retried_inside_gate", "vsb_id": req.from_vsb,
                          "to_vsb": req.to_vsb, "transfer_id": _xfer_id, "error": _first[:200],
                          "status": governance["status"],
                          "note": "the gate allowed the transfer and the action raised; it was retried once, "
                                  "idempotently, inside a fresh interception"})
            else:
                #  W3201 - FAIL CLOSED: the constitutional gate failed before the transfer started, so it judged
                #  nothing. This used to post the transfer "ungated (logged loudly)"; now nothing is debited, the
                #  Owner's approval (if this transfer spent one) is given back, and the caller is told to try again
                #  once the gate answers.
                _given3201 = _give_back_unless_debited("the constitutional gate was unavailable — nothing was debited")
                _ueg_log({"type": "economy.transfer_blocked", "vsb_id": req.from_vsb, "source": "transfer",
                          "to_vsb": req.to_vsb, "amount_wst": req.amount, "transfer_id": _xfer_id,
                          "gate": "gaas.v5", "status": "gate_unavailable", "error": str(e)[:200]})
                #  a caller-supplied id (a settlement's persisted id, an idempotency key) may name an EARLIER attempt
                #  that debited: then this answer says "this attempt debited nothing", never "nothing was debited"
                raise HTTPException(status_code=503,
                                    headers={"X-Transfer-Id": _xfer_id,
                                             "X-Transfer-Debited": "unknown" if transfer_id else "false",
                                             #  G62 (FU-2429) - the page says this refusal as the gate's own
                                             "X-Transfer-Refused-By": "gate"},
                                    detail=(f"Refused: the constitutional gate could not be reached "
                                            f"({type(e).__name__}), so this "
                                            f"{'settlement' if context == 'settlement' else 'transfer'} did not "
                                            f"run. {_debited_phrase(transfer_id)}; "
                                            #  W3201 (review 2) - said as the give-back went: an id reused from an
                                            #  earlier attempt whose debit is (or may be) on the ledger keeps the
                                            #  approval spent, and the answer must not say it came back
                                            + ("any approval it spent was given back" if _given3201 in (None, "returned")
                                               else "the approval it spent was KEPT spent, because the sender's ledger "
                                                    + ("shows a debit under this transfer id"
                                                       if _given3201 == "kept_debited" else
                                                       "could not be read to rule out a debit under this transfer id"))
                                            + f" — {'settle' if context == 'settlement' else 'try'} again once "
                                            "the gate answers."))
    except Exception as e:
        if isinstance(e, HTTPException):
            raise
        # W442 refuter catch: the atomic in-lock funds re-check (a concurrent drain won the race) is a clean refusal,
        # and the consumed approval is restored when nothing posted. W463: "nothing posted" is the LEDGER's answer,
        # not a progress flag. W466 (register FU-023): EVERY failure asks the ledger — a failure after the debit (a
        # busy or unwritable receiver queue, twice) used to answer a bare 500 with no transfer id, and a retry minted
        # a new id and paid again.
        _give_back_unless_debited("funds re-check refused — nothing posted" if isinstance(e, ValueError)
                                  else "the transfer raised before it posted — nothing was debited")
        answer = _failure_answer(e)
        if answer is e:
            raise
        raise answer from None
    except BaseException:
        # an interruption (not an error): the approval comes back only when the ledger shows no debit
        _give_back_unless_debited("the transfer was interrupted before it posted — nothing was debited")
        raise

    _ueg_log({"type": "economy.inter_vsb_transfer", **{k: transfer[k] for k in
              ("transfer_id", "from_vsb", "to_vsb", "amount_wst")},
              "disclaimer": "Virtual/simulated WST — no real funds moved."})
    return {"transfer": transfer, "governance": governance}


# ── §15 (W330) — the inter-entity organ beyond one verb: SERVICE CONTRACTS ────────────────────
# Entity A COMMISSIONS entity B: offer → accept → deliver (a real cascade scoped to the provider)
# → settle (the existing gaas-gated, materiality-held transfer primitive; the provider's next
# cycle recognises the intake). Tenant-scoped end-to-end. Virtual WST only.

class ContractRequest(BaseModel):
    client_vsb: str
    provider_vsb: str
    brief: str
    # W465 — a NaN price was stored and then broke GET /contracts for every party (JSON refuses NaN), and a price of 0
    # or below could never settle (its transfer is refused at the model): both refused at the offer
    price_wst: float = Field(default=100.0, gt=0, allow_inf_nan=False)


# W465 (register FU-015) — the contract store is written only by a read-modify-write under its lock. Every route used
# to load the whole list, change one row and save the whole list: deliver held its copy across a 15–25 minute cascade
# and wrote it back, erasing whatever happened meanwhile — a settlement of another contract included, whose Settle
# button then reappeared and paid the provider a second time — and two settles of one contract could both pass the
# 'delivered' check. A settle now CLAIMS the contract, and its transfer id is persisted on the claim, so a retry after a
# crash completes the same transfer (the ledger is idempotent on the id) instead of paying twice.
_CONTRACT_CAP = 500
_SETTLE_CLAIM_STALE_S = 600      # a settle takes seconds; its locks time out in tens of seconds


def _contracts_path():
    from agentic_core.config import data_path
    return data_path("vsb_contracts.json")


def _contract_ts() -> str:
    import time as _time
    return _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime())


def _read_contracts() -> list:
    """STRICT read: a missing store is empty; a store that exists but cannot be read whole is refused (503). The
    tolerant read answered [] for an unreadable store, and the next offer then wrote a store of one contract."""
    import json as _json
    import time as _time
    p = _contracts_path()
    if not p.exists():
        return []
    raw = None
    for attempt in range(5):
        try:
            raw = p.read_text(encoding="utf-8")
            break
        except FileNotFoundError:
            return []
        except UnicodeDecodeError:
            raise HTTPException(status_code=503, detail=(
                "The service-contract store is not valid UTF-8 — nothing was done (an unreadable store is never overwritten)."))
        except PermissionError:
            if attempt == 4:
                raise HTTPException(status_code=503, detail="The service-contract store stayed locked — nothing was done. Retry.")
            _time.sleep(0.05 * (attempt + 1))
        except OSError as e:
            raise HTTPException(status_code=503,
                                detail=f"The service-contract store could not be read ({str(e)[:120]}) — nothing was done.")
    try:
        rows = _json.loads(raw)
    except ValueError:
        raise HTTPException(status_code=503, detail=(
            "The service-contract store is unreadable — nothing was done (an unreadable store is never overwritten)."))
    if not isinstance(rows, list) or not all(isinstance(r, dict) and r.get("id") for r in rows):
        raise HTTPException(status_code=503, detail="The service-contract store is not a list of contracts — nothing was done.")
    return rows


def _load_contracts() -> list:
    return _read_contracts()


def _trim_contracts(rows: list, keep: Optional[str] = None) -> list:
    """Beyond the cap only the oldest SETTLED contracts are dropped — never `keep`, the contract the current change
    touched (a settle's own write dropped the row it had just settled once the store held 500 unsettled rows). The old
    `rows[-500:]` dropped the oldest rows whatever their state — an accepted contract whose cascade was running, or a
    delivered one still owed. With nothing droppable the store stays above the cap: nothing is lost."""
    excess = len(rows) - _CONTRACT_CAP
    if excess <= 0:
        return rows
    drop = set()
    for i, r in enumerate(rows):
        if len(drop) >= excess:
            break
        if r.get("status") == "settled" and not r.get("settling") and r.get("id") != keep:
            drop.add(i)
    return [r for i, r in enumerate(rows) if i not in drop]


def _mutate_contracts(change, keep: Optional[str] = None):
    """Read-modify-write under the store lock. `change(rows)` raises HTTPException to refuse (nothing is written). It
    never awaits: the lock is held only for the synchronous read, change and atomic write. `keep` names the contract
    the change touched, which the cap never drops in the same write."""
    from agentic_core.config import atomic_write_json, store_lock
    lock = store_lock(_contracts_path(), timeout=5.0)
    try:
        lock.__enter__()
    except TimeoutError:
        raise HTTPException(status_code=503,
                            detail="The service-contract store is busy — another change is being written. Retry.") from None
    try:
        rows = _read_contracts()
        out = change(rows)
        atomic_write_json(_contracts_path(), _trim_contracts(rows, keep))
        return out
    finally:
        lock.__exit__(None, None, None)


def _find_contract(rows: list, cid: str, user=None) -> dict:
    c = next((x for x in rows if x.get("id") == cid), None)
    if not c:
        raise HTTPException(status_code=404, detail=f"Contract {cid} not found.")
    #  F04 (W1974; found by test_w1719_'s contract recipe) - a caller who reaches neither side of the contract is
    #  answered exactly as for an id that names no contract: the party check after this said "VSB <id> not found.",
    #  which told a second person the contract exists and named its entity. A party's own checks are unchanged.
    if user is not None and not any(_reaches_entity1974(c.get(k), user) for k in ("client_vsb", "provider_vsb")):
        raise HTTPException(status_code=404, detail=f"Contract {cid} not found.")
    return c


def _reaches_entity1974(vsb_id, user) -> bool:
    try:
        _require_economy_access(vsb_id, user)
        return True
    except HTTPException:
        return False


def _claim_live(cl) -> bool:
    """A settle claim that still holds the contract: the same test the claim itself applies."""
    import time as _time
    return (isinstance(cl, dict) and bool(cl.get("claim"))
            and _time.time() - float(cl.get("at_epoch") or 0) < _SETTLE_CLAIM_STALE_S)


def _public_contract(c: dict) -> dict:
    """A contract as the parties see it: a LIVE settle claim shows only since when (its transfer id stays server-side);
    a released or stale claim, kept only so a retry reuses its transfer id, is not shown as a settlement in progress."""
    out = dict(c)
    for key in ("settling", "delivering"):     # W502 (FU-037) — a delivery claims like a settlement does
        cl = out.get(key)
        if isinstance(cl, dict) and _claim_live(cl):
            out[key] = {"since": cl.get("at")}
        else:
            out.pop(key, None)
    from agentic_core.economy.not_for_sale import held as _held3441      # G165 (FU-3441) - named to the parties, not changed
    why = _held3441(c)
    if why:
        out["not_for_sale"] = why
    return out


def _refuse_held_contract(c: dict, what: str) -> None:
    """G165 (FU-3441) - a contract accepted before the rule whose brief carries the Qur'an's text is neither delivered nor
    paid, and is kept as it is. A settlement whose payment already left the client is not stopped: it is completed."""
    from agentic_core.economy.not_for_sale import held as _held3441
    why = _held3441(c)
    if not why:
        return
    xid = (c.get("settling") or {}).get("transfer_id") if isinstance(c.get("settling"), dict) else None
    if what == "paid" and xid:
        from agentic_core.economy import transfers as _tr
        try:
            if _tr.debit_posted(c["client_vsb"], xid):
                return
        except Exception as err:                         # noqa: BLE001 - not known: nothing is paid, and it says which
            raise HTTPException(status_code=503, detail=(
                f"Not paid. The client's ledger could not be read ({type(err).__name__}), so whether an earlier attempt already "
                f"paid this contract is not known, and nothing was done. {why['said']}")) from None
    raise HTTPException(status_code=409, detail=f"Not {what}. {why['said']}")


def _require_known_party(vsb_id: str, role: str) -> None:
    """§15 (W502, FU-034) — a contract names REGISTERED entities on both sides.

    A contract to an entity that exists nowhere was accepted, delivered (a whole provider-scoped org
    cascade ran) and only refused at settle with 404, leaving a 'delivered' contract that could never
    be paid and could not be withdrawn. An unreadable roster answers 503: when existence cannot be
    known, nothing is recorded under a guess.
    """
    try:
        from agentic_core.economy.living_vsbs import _load as _lv_load
        if _lv_load().get(vsb_id):
            return
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=(
            f"{e}; whether the {role} entity '{vsb_id}' is registered cannot be known — nothing was "
            f"recorded.")) from None
    except HTTPException:
        raise
    except Exception:
        pass
    try:
        from agentic_core.api.vsb import _load_vsb
        if _load_vsb(vsb_id):
            return
    except Exception:
        pass
    raise HTTPException(status_code=404, detail=(
        f"The {role} entity '{vsb_id}' is not a registered entity here, so no contract was recorded. "
        f"Establish it first (POST /api/v1/genesis/establish) — a contract to an unknown entity can be "
        f"delivered but never paid."))


def _contract_ueg(event: dict) -> None:
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({**event, "disclaimer": "Virtual/simulated WST — no real funds moved."})
    except Exception:
        pass


@router.post("/contracts")
async def offer_contract(req: ContractRequest, user: dict | None = Depends(get_current_user)):
    """§15 (W330) — entity-to-entity commissioning: the CLIENT entity offers a service contract
    to a PROVIDER entity. The caller must own the client entity; the offer is a real persisted
    record the provider must ACCEPT before any work or money moves."""
    _require_economy_access(req.client_vsb, user)
    if not req.brief.strip():
        raise HTTPException(status_code=400, detail="A contract needs a brief.")
    if req.client_vsb == req.provider_vsb:
        raise HTTPException(status_code=400, detail="An entity cannot contract itself.")
    from agentic_core.economy.not_for_sale import source_text_refusal as _str152      # G152: a contract is always priced
    _why152 = _str152(req.brief)
    if _why152:
        raise HTTPException(status_code=409, detail=f"Not offered: {_why152}.")
    _require_known_party(req.client_vsb, "client")
    _require_known_party(req.provider_vsb, "provider")
    import uuid as _uuid
    contract = {
        "id": f"ctr-{_uuid.uuid4().hex[:10]}", "client_vsb": req.client_vsb,
        "provider_vsb": req.provider_vsb, "brief": req.brief[:1000],
        "price_wst": round(float(req.price_wst), 2), "status": "offered",
        "delivery": None, "settlement": None,
        "offered_at": _contract_ts(),
    }
    _mutate_contracts(lambda rows: rows.append(contract))
    _contract_ueg({"type": "economy.contract_offered", "contract_id": contract["id"],
                   "client_vsb": req.client_vsb, "provider_vsb": req.provider_vsb,
                   "price_wst": contract["price_wst"]})
    return contract


@router.get("/contracts")
async def list_contracts(vsb_id: Optional[str] = None,
                         user: dict | None = Depends(get_current_user)):
    """Contracts the caller is party to (client- or provider-side access)."""
    def _can(vid: str) -> bool:
        try:
            _require_economy_access(vid, user)
            return True
        except HTTPException:
            return False
    rows = [_public_contract(c) for c in _load_contracts() if _can(c["client_vsb"]) or _can(c["provider_vsb"])]
    if vsb_id:
        rows = [c for c in rows if vsb_id in (c["client_vsb"], c["provider_vsb"])]
    return {"contracts": rows[::-1], "total": len(rows)}


@router.post("/contracts/{cid}/accept")
async def accept_contract(cid: str, user: dict | None = Depends(get_current_user)):
    def _accept(rows: list) -> dict:
        c = _find_contract(rows, cid, user)
        _require_economy_access(c["provider_vsb"], user)   # only the provider accepts
        # W502 (FU-034) — again at accept: an entity can stop being registered between the offer
        # and the acceptance, and accepting commits the provider to a cascade
        _require_known_party(c["provider_vsb"], "provider")
        _require_known_party(c["client_vsb"], "client")
        if c["status"] != "offered":
            raise HTTPException(status_code=409, detail=f"Contract is {c['status']}, not offered.")
        from agentic_core.economy.not_for_sale import source_text_refusal as _str152, words_of as _words165   # review 1 of G152: one offered
        _why152 = _str152(_words165(c))                                              # before the rule
        if _why152:
            raise HTTPException(status_code=409, detail=f"Not accepted: {_why152}.")
        c["status"] = "accepted"
        return _public_contract(c)
    c = _mutate_contracts(_accept)
    _contract_ueg({"type": "economy.contract_accepted", "contract_id": cid})
    return c


_WITHDRAWABLE = ("offered", "accepted", "delivered")


def _withdraw_contract(cid: str, user: dict | None, *, by: str, new_status: str, party_key: str) -> dict:
    """§15 (W502, FU-034) — the provider DECLINES and the client CANCELS. Neither existed, so a contract
    that could never be settled stayed on the books forever.

    A SETTLED contract is never withdrawn: money moved (virtual WST), and the record of that stands. A
    delivered one may be withdrawn — the provider's work is recorded in `delivery` either way, and the
    event says which status it was withdrawn from, so nothing is erased."""
    def _apply(rows: list) -> dict:
        c = _find_contract(rows, cid, user)
        _require_economy_access(c[party_key], user)
        if c["status"] == "settled":
            raise HTTPException(status_code=409, detail=(
                f"Contract {cid} is settled — the payment is recorded and cannot be withdrawn."))
        if c["status"] not in _WITHDRAWABLE:
            raise HTTPException(status_code=409, detail=f"Contract {cid} is {c['status']}, not withdrawable.")
        cl = c.get("settling") if isinstance(c.get("settling"), dict) else None
        if cl and _claim_live(cl):
            raise HTTPException(status_code=409, detail=(
                f"A settlement of contract {cid} is in progress (since {cl.get('at')}) — nothing was "
                f"withdrawn. Retry when it has finished."))
        c["withdrawn"] = {"by": by, "from_status": c["status"], "at": _contract_ts()}
        c["status"] = new_status
        c.pop("settling", None)
        return _public_contract(c)
    out = _mutate_contracts(_apply, keep=cid)
    _contract_ueg({"type": f"economy.contract_{new_status}", "contract_id": cid, "by": by,
                   "from_status": out.get("withdrawn", {}).get("from_status")})
    return out


@router.post("/contracts/{cid}/decline")
async def decline_contract(cid: str, user: dict | None = Depends(get_current_user)):
    """The PROVIDER declines — it will not do the work."""
    return _withdraw_contract(cid, user, by="provider", new_status="declined", party_key="provider_vsb")


@router.post("/contracts/{cid}/cancel")
async def cancel_contract(cid: str, user: dict | None = Depends(get_current_user)):
    """The CLIENT cancels — it withdraws the commission."""
    return _withdraw_contract(cid, user, by="client", new_status="cancelled", party_key="client_vsb")


@router.post("/contracts/{cid}/deliver")
async def deliver_contract(cid: str, user: dict | None = Depends(get_current_user)):
    """The provider DELIVERS: a REAL org cascade runs scoped to the provider entity (its own
    Chief/CEO tiers ground in ITS living plan — W280), and the run's summary + QMS verdict bind
    to the contract. Honest: a weak delivery carries its real verdict, never a fabricated pass.
    W465 — the cascade runs outside the store's lock and binds only if the contract is still accepted when it
    finishes (a concurrent delivery that bound first wins; this run is reported unbound, never written over it)."""
    import time as _time
    import uuid as _uuid
    c = _find_contract(_read_contracts(), cid, user)
    _require_economy_access(c["provider_vsb"], user)
    if c["status"] != "accepted":
        raise HTTPException(status_code=409, detail=f"Contract is {c['status']}, not accepted.")
    _refuse_held_contract(c, "delivered")
    # W452 (P1.4, refuter F5) — the provider's Mode 3 review gate holds its delivery cascade too,
    # and the refusal names THIS mover (the inner cascade would have said "cascade")
    from agentic_core.api.vsb import _load_vsb as _gate_load, _refuse_gated
    _prov = _gate_load(c["provider_vsb"])
    if _prov:
        _refuse_gated(_prov, "contract delivery")

    # W502 (FU-037) — CLAIM BEFORE THE CASCADE. The bind used to happen only after the cascade
    # returned, so a second Deliver while the first ran started a second provider-scoped org cascade
    # and had its entire output discarded with 409. `settle` already claimed first; this did not.
    _dtoken = _uuid.uuid4().hex

    def _claim_delivery(rows: list) -> dict:
        cur = _find_contract(rows, cid)
        if cur["status"] != "accepted":
            raise HTTPException(status_code=409, detail=f"Contract is {cur['status']}, not accepted.")
        cl = cur.get("delivering") if isinstance(cur.get("delivering"), dict) else None
        if cl and _claim_live(cl):
            raise HTTPException(status_code=409, detail=(
                f"A delivery of contract {cid} is already in progress (since {cl.get('at')}) — this "
                f"request ran no cascade. Retry when it has finished."))
        cur["delivering"] = {"claim": _dtoken, "at": _contract_ts(), "at_epoch": _time.time()}
        return dict(cur)

    c = _mutate_contracts(_claim_delivery, keep=cid)

    def _release_delivery() -> None:
        def _rel(rows: list) -> None:
            cur = next((x for x in rows if x.get("id") == cid), None)
            cl = (cur or {}).get("delivering")
            if isinstance(cl, dict) and cl.get("claim") == _dtoken:
                cl["claim"], cl["at_epoch"] = None, 0
        try:
            _mutate_contracts(_rel, keep=cid)
        except Exception:
            pass                       # the claim goes stale on its own

    from agentic_core.api.swarm import CascadeRequest, cascade_orchestration, cascade_for as _for1752
    try:
        with _for1752(user):      # W1752 (FU-2044) - the ledger's event is the signed-in person's
            run = await cascade_orchestration(CascadeRequest(
                mission=f"Deliver the commissioned work: {c['brief'][:400]}",
                domain="enterprise", scope=c["provider_vsb"]))
    except BaseException:
        _release_delivery()            # a cascade that raised must not hold the contract
        raise
    #  W672 (ledger v16 R6.9) - a paid delivery between entities passes no check on either party's
    #  objectives, and the record said nothing about it. The fact is stated on the delivery; the scope
    #  sentence is the business plan's own, imported and not retyped. Whether a paid delivery SHOULD be
    #  held on measurable objectives is the Owner's decision: nothing is checked or refused here.
    from agentic_core.api.business_plan import _KPI_GATE_SCOPE as _gate_scope
    delivery = {"run_id": run.get("run_id"), "quality": run.get("quality"),
                "served_by": (run.get("ai_provenance") or {}).get("served_by"),
                "kpi_gate": {"applied": False,
                             "basis": "No KPI check was made on either party before this delivery. " + _gate_scope}}

    def _bind(rows: list) -> dict:
        cur = next((x for x in rows if x.get("id") == cid), None)
        if cur is None:
            raise HTTPException(status_code=409, detail=(
                f"Contract {cid} no longer exists; delivery run {run.get('run_id')} ran but is bound to nothing."))
        if cur["status"] != "accepted":
            raise HTTPException(status_code=409, detail=(
                f"Contract {cid} became {cur['status']} while this delivery ran (another delivery bound first); "
                f"run {run.get('run_id')} is not bound to it."))
        cur["delivery"] = delivery
        cur["status"] = "delivered"
        cur.pop("delivering", None)               # W502 — the claim is spent
        return _public_contract(cur)
    try:
        c = _mutate_contracts(_bind)
    except BaseException:
        _release_delivery()
        raise
    _contract_ueg({"type": "economy.contract_delivered", "contract_id": cid,
                   "run_id": run.get("run_id")})
    return c


def _settlement_outcome(gov: dict, client: str, provider: str) -> tuple:
    """W465 (register FU-024) — what a transfer answered without a transfer MEANS for the settlement. Every such answer
    used to be recorded as `held: True` with "settlement HELD by governance — retry after the hold clears", including a
    rejection (no hold exists; retrying the same price is refused), a gate refusal and a gate error."""
    from agentic_core.economy.governance import _REJECTED_BY_WORDS
    st = str((gov or {}).get("status") or "")
    if st == "rejected_by_change_control":
        by = _REJECTED_BY_WORDS.get(str(gov.get("rejected_by") or ""), "by Change Control")
        return "rejected", (f"Change Control rejected exactly this payment ({by}) — nothing was paid. Settling again at "
                            f"this price is refused while that rejection is the newest decision on payments from "
                            f"{client} to {provider}.")
    if st == "held_for_change_control":
        if gov.get("decided_concurrently"):
            return "decided_concurrently", ("The Change Control hold for this payment was decided while this settle ran "
                                             "— nothing was paid; settle again.")
        if not gov.get("cca_id"):
            return "gate_error", ("The governance check could not complete — nothing was paid; any Change Control hold "
                                  "already filed for this payment is unchanged. Settle again.")
        return "held", (f"Held for the Owner's decision (Change Control hold {gov.get('cca_id')}, decided in the "
                        "Governance hub's Sovereign Sanctum) — nothing was paid; settle again once it is approved.")
    ref, returned = gov.get("approval_cca_id"), gov.get("approval_returned")
    if not ref:
        spent = ""
    elif returned == "restored":
        spent = f" The Owner approval {ref} spent on this attempt was handed back — settling again spends it."
    elif returned == "superseded":
        spent = (f" The Owner approval {ref} spent on this attempt stays spent: a newer Change Control record for this "
                 "payment replaced it.")
    else:
        spent = (f" The Owner approval {ref} spent on this attempt could not be handed back (its Change Control record "
                 "was busy or had changed) and stays spent — settling again asks the Owner again.")
    return "blocked", f"The constitutional gate answered '{st or 'no status'}' — nothing was paid." + spent


@router.post("/contracts/{cid}/settle")
async def settle_contract(cid: str, user: dict | None = Depends(get_current_user)):
    """The client SETTLES: payment moves through the EXISTING transfer primitive (gaas-gated,
    materiality-held, double-entry, UEG-logged); the provider's next metabolic cycle recognises
    the intake. W465: the settle CLAIMS the contract first (a second settle while one runs is refused, 409), under a
    transfer id persisted on the claim — a retry after a crash asks the client's ledger whether that id already
    debited and, if so, completes it instead of paying again. What an unpaid settlement means (held for the Owner,
    rejected, refused by the gate, a gate error) is recorded and said as it is; the contract stays 'delivered'."""
    import time as _time
    import uuid as _uuid
    c0 = _find_contract(_read_contracts(), cid, user)
    _require_economy_access(c0["client_vsb"], user)     # only the client pays
    from agentic_core.api.vsb import refuse_restricted as _rr3111
    _rr3111(str(c0.get("client_vsb") or ""), "payment")   # review 2 of G38 (W3111): a restricted business pays nobody
    if c0.get("status") != "settled":
        _refuse_held_contract(c0, "paid")
    token = _uuid.uuid4().hex

    def _claim(rows: list) -> dict:
        c = _find_contract(rows, cid)
        if c["status"] == "settled":
            return {"state": "settled", "contract": _public_contract(c)}
        if c["status"] != "delivered":
            raise HTTPException(status_code=409, detail=f"Contract is {c['status']}, not delivered.")
        cl = c.get("settling") if isinstance(c.get("settling"), dict) else None
        if cl and _claim_live(cl):
            raise HTTPException(status_code=409, detail=(
                f"A settlement of contract {cid} is already in progress (since {cl.get('at')}) — this request paid "
                "nothing. Retry when it has finished."))
        # a stale or released claim's transfer id is REUSED: its attempt may have debited the client
        xid = (cl or {}).get("transfer_id") or f"xfer-{_uuid.uuid4().hex[:10]}"
        c["settling"] = {"claim": token, "transfer_id": xid, "at": _contract_ts(), "at_epoch": _time.time()}
        return {"state": "claimed", "contract": dict(c), "transfer_id": xid}

    claim = _mutate_contracts(_claim, keep=cid)
    if claim["state"] == "settled":
        return {**claim["contract"], "note": "Already settled — nothing more was paid."}
    xid, c = claim["transfer_id"], claim["contract"]
    client, provider, price = c["client_vsb"], c["provider_vsb"], c["price_wst"]
    memo = f"contract {cid} settlement"

    def _release(raised: Optional[str] = None) -> None:
        # the claim stays on the contract with its transfer id, immediately reclaimable: the next settle asks the
        # ledger first, so reusing the id can never pay twice
        # W502 (FU-039) — and when this attempt ENDED IN AN EXCEPTION, the outcome is recorded here as
        # 'unknown' with what happened. It used to be left untouched, so the contract kept the EARLIER
        # attempt's outcome and a page could still say "held for the Owner's decision" after the Owner
        # had approved and a later attempt failed for another reason.
        def _rel(rows: list) -> None:
            cur = next((x for x in rows if x.get("id") == cid), None)
            if cur is None:
                return
            cl = cur.get("settling")
            if isinstance(cl, dict) and cl.get("claim") == token:
                cl["claim"], cl["at_epoch"] = None, 0
            if raised and cur.get("status") != "settled":
                cur["settlement"] = {
                    "outcome": "unknown", "at": _contract_ts(), "raised": raised,
                    "note": (f"This settlement attempt ended in an error ({raised}) — whether it paid is "
                             "not recorded here. Settle again: it asks the client's ledger first and never "
                             "pays twice."),
                }
        try:
            _mutate_contracts(_rel, keep=cid)
        except Exception:
            pass                       # the claim goes stale on its own

    from agentic_core.economy import transfers as _tr
    try:
        try:
            already = bool(_tr.debit_posted(client, xid))
        except Exception as err:
            raise HTTPException(status_code=503, detail=(
                f"The client's ledger could not be read ({type(err).__name__}), so whether an earlier attempt of this "
                "settlement debited it is unknown — nothing was done. Retry."))
        if already:
            # an earlier attempt of THIS settlement debited the client and did not finish: complete it (the replay
            # repairs a missing receiver leg); no second debit, and no second approval asked for or spent
            try:
                replayed = _tr.record_transfer(client, provider, price, memo, transfer_id=xid)
            except _tr.PendingStoreUnavailable as err:
                raise HTTPException(status_code=503, detail=(
                    f"An earlier attempt of this settlement debited the client; completing it needs the provider's "
                    f"pending-transfers store, which could not be read ({err}). Nothing more was paid — settle again "
                    "once it is readable; it completes the payment without paying twice.")) from None
            except Exception as err:
                # W466 — a busy or unwritable queue here used to answer a bare 500; the claim keeps the id either way
                raise HTTPException(status_code=503, headers={"X-Transfer-Id": xid, "X-Transfer-Debited": "true"},
                                    detail=(f"An earlier attempt of this settlement debited the client; completing it "
                                            f"failed ({type(err).__name__}: {str(err)[:160]}). Nothing more was paid — "
                                            "settle again once the cause clears; it completes the payment without "
                                            "paying twice.")) from None
            result = {"transfer": replayed,
                      "governance": {"status": "replay_of_posted_debit",
                                     "note": "an earlier attempt of this settlement had already debited the client; "
                                             "it was completed, not paid again"}}
        else:
            result = await _transfer_core(TransferRequest(from_vsb=client, to_vsb=provider, amount=price, memo=memo),
                                          transfer_id=xid, context="settlement",
                                          gate_source=f"contract:{cid}")
    except BaseException as _exc:
        # an HTTPException carries its own detail to the caller; the CONTRACT still has to stop showing
        # the previous attempt's outcome, which is what FU-039 was about
        _detail = getattr(_exc, "detail", None)
        _release(raised=(f"{type(_exc).__name__}: {str(_detail or _exc)[:160]}"))
        raise

    transfer, gov, unknown = result.get("transfer"), (result.get("governance") or {}), False
    unknown_why = None
    if not transfer:
        # a gate that answers without a transfer after the action ran must not leave a paid contract unsettled
        try:
            debited_now = _tr.debit_posted(client, xid)
        except Exception:
            unknown, unknown_why = True, None
        else:
            if debited_now:
                try:
                    transfer = _tr.record_transfer(client, provider, price, memo, transfer_id=xid)
                    gov = {**gov, "note": "the gate answered without a transfer, but the client's ledger shows this "
                                          "settlement's debit; it was completed"}
                except Exception as err:
                    # W466 — the debit is CONFIRMED; only completing it failed (the note used to blame the ledger)
                    unknown, unknown_why = True, f"{type(err).__name__}: {str(err)[:160]}"
    answer: dict = {}

    def _apply(rows: list):
        cur = next((x for x in rows if x.get("id") == cid), None)
        if cur is None:
            return None
        cl = cur.get("settling") if isinstance(cur.get("settling"), dict) else {}
        mine = cl.get("claim") == token
        if transfer:
            if cur["status"] == "delivered":
                cur["status"] = "settled"
                cur["settlement"] = {"outcome": "paid", "transfer_id": transfer.get("transfer_id"),
                                     "governance": gov, "at": _contract_ts()}
            cur.pop("settling", None)
            return _public_contract(cur)
        if not mine:
            answer["note"] = "Another settle of this contract took over while this one ran; its answer stands."
            return _public_contract(cur)
        if unknown:
            kind, note = "unknown", (
                "Whether this payment posted could not be determined (the client's ledger could not be read) — settle "
                "again: it asks the ledger first and never pays twice." if unknown_why is None else
                f"This payment debited the client, but completing it failed ({unknown_why}) — settle again: it "
                "completes the payment without paying twice.")
            cl["claim"], cl["at_epoch"] = None, 0
        else:
            kind, note = _settlement_outcome(gov, client, provider)
            cur.pop("settling", None)
        prior_cca = (cur.get("settlement") or {}).get("cca_id") if isinstance(cur.get("settlement"), dict) else None
        cca_ref = gov.get("cca_id") or (prior_cca if kind in ("gate_error", "blocked", "unknown", "decided_concurrently") else None)
        cur["settlement"] = {"outcome": kind, "held": kind == "held", "governance": gov, "at": _contract_ts(),
                             **({"cca_id": cca_ref} if cca_ref else {}),
                             **({"rejected_by": gov.get("rejected_by")} if gov.get("rejected_by") else {})}
        answer["note"] = note
        return _public_contract(cur)

    try:
        out = _mutate_contracts(_apply, keep=cid)
    except Exception:
        # the claim is released (its transfer id kept): the "settle again" this answer asks for must not meet a 409
        _release()
        if transfer:
            _contract_ueg({"type": "economy.contract_settlement_record_failed", "contract_id": cid,
                           "transfer_id": transfer.get("transfer_id"), "price_wst": price,
                           "note": "the payment posted but the contract record could not be updated; settling again "
                                   "completes the record without paying twice"})
            raise HTTPException(status_code=503, detail=(
                f"The payment posted (transfer {transfer.get('transfer_id')}) but the contract record could not be "
                "updated — settle again to record it; it will not pay twice.")) from None
        raise
    if out is None:
        if transfer:
            _contract_ueg({"type": "economy.contract_settlement_record_failed", "contract_id": cid,
                           "transfer_id": transfer.get("transfer_id"), "price_wst": price,
                           "note": "the payment posted but the contract no longer exists in the store"})
        raise HTTPException(status_code=409, detail=(
            f"Contract {cid} no longer exists"
            + (f"; its payment posted (transfer {transfer.get('transfer_id')})." if transfer else "; nothing was paid.")))
    if transfer and out.get("status") == "settled":
        _contract_ueg({"type": "economy.contract_settled", "contract_id": cid,
                       "transfer_id": transfer.get("transfer_id"), "price_wst": price,
                       "governance": gov.get("status")})
    return {**out, **({"note": answer["note"]} if answer.get("note") else {})}


class ClosePeriodRequest(BaseModel):
    vsb_id: str = "workstation-idbo"
    entity_type: str | None = None
    owner: str = ""                  # W813 (FU-887) - none named: the configured single-user owner


@router.post("/close-period")
async def close_period(req: ClosePeriodRequest, user: dict | None = Depends(get_current_user)):
    """§9.1 PERIOD CLOSE — the CFO closes the books: P&L · balance sheet · cash flow computed from the
    REAL double-entry postings, then closing entries roll income/expenses into retained earnings so the
    next period starts clean. UEG-logged (tamper-evident). Virtual WST only."""
    _require_economy_access(req.vsb_id, user)
    # W442 — the close report was labelled with the CALLER-CLAIMED legal form (a §4.5 cousin on a
    # financial statement header); resolve from the stores like /waterfall does.
    entity_type, et_source = _resolve_entity_type(req.vsb_id, req.entity_type)
    m = EconomicMetabolism(req.vsb_id, entity_type, req.owner)
    try:
        # W505 (FU-286) — OFF THE LOOP. close_period is a read-modify-write under store_lock, whose bound is
        # 10s (and whose in-process RLock acquire is unbounded); measured, a 2s hold by another writer stalled
        # the whole worker for 1.97s. to_thread re-raises here, so every handler below still answers.
        result = await asyncio.to_thread(m.ledger.close_period)
    except LedgerUnavailable as e:
        # W468 (register FU-041) — an unreadable ledger was closed as empty books and saved over the real ones (200)
        raise HTTPException(status_code=503, detail=(
            f"{e}. Nothing was closed — close the period again once the ledger can be read.")) from None
    except LedgerWriteRefused as e:
        raise HTTPException(status_code=409, detail=f"{e}. Nothing was closed.") from None
    except TimeoutError:
        raise HTTPException(status_code=503, detail=(
            "The ledger is busy with another posting. Nothing was closed — close the period again.")) from None
    # W442 — the docstring claims "UEG-logged (tamper-evident)" but the log call was swallowed
    # try/except-pass; the response now SAYS whether the tamper-evident event actually landed.
    ueg_logged = False
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({
            "type": "economy.period_close", "vsb_id": req.vsb_id,
            "net_profit_wst": result["close"]["net_profit_wst"],
            "retained_earnings_wst": result["retained_earnings_wst"],
            #  W593 (FU-438, M1 R6.2) - this read "CFO agent (AI C-Suite)". No such agent is on any
            #  roster: the figures are deterministic arithmetic over the postings, and a named actor
            #  is a claim about what exists.
            "prepared_by": "the ledger's own close routine - deterministic arithmetic over the double-entry postings. No C-Suite resource was consulted and no agent reviewed these figures",
            "disclaimer": "Virtual/simulated WST — no real funds moved.",
        })
        ueg_logged = True
    except Exception:
        pass
    return {"vsb_id": req.vsb_id, **_form_disclosure(req.entity_type, entity_type, et_source),
            "ueg_logged": ueg_logged, **result}


def _postings_split(ledger) -> dict:
    """The board pack's posting split, or why it is absent. W506 (P2.7(8)).

    Wrapped because the pack must still render when the books cannot be read whole: a split that raised would
    take the whole pack down, and a split silently replaced by {} would read as "no postings" - which is a
    different statement from "the books could not be read".
    """
    try:
        return ledger.postings_by_source()
    except Exception as exc:
        return {"unavailable": f"{exc.__class__.__name__}: {exc}",
                "basis": "the postings could not be read whole, so no split is shown - this is not a "
                         "statement that there are no postings"}


@router.get("/board-pack")
async def board_pack(vsb_id: str = "workstation-idbo", entity_type: str | None = None,
                     user: dict | None = Depends(get_current_user)):
    """§7 Financial Board Pack — the live owner-facing financial statement, assembled on demand: the P&L
    summary, the effective distribution waterfall, the Owner's accrued payments, the venture portfolio, charity
    given, and the §8 organism posture. Virtual/simulated WST only — no real funds; assembled fresh (≤5-min
    staleness invariant)."""
    _require_economy_access(vsb_id, user)
    import time as _t
    from agentic_core.economy.owner_payments import status as _owner_status
    from agentic_core.economy.ventures import portfolio as _venture_portfolio

    # W442 refuter catch: the owner-facing financial pack still took entity_type from the caller's
    # query and owner from the constructor default ("a first name") — the claim-echo class W442 fixed on
    # /status and /close-period, left live on the surface the UI actually renders.
    _claimed_type = entity_type
    entity_type, _et_source = _resolve_entity_type(vsb_id, entity_type)
    from agentic_core.config import single_user_owner as _suo813      # W813 (FU-887) - as /status resolves it
    _owner, _owner_source = _suo813()["owner_id"], _suo813()["source"]
    try:
        from agentic_core.economy.living_vsbs import _load as _lv_load
        _rec = _lv_load().get(vsb_id)
        if _rec and _rec.get("owner"):
            _owner, _owner_source = str(_rec["owner"]), "living_registry"
    except Exception:
        pass
    m = EconomicMetabolism(vsb_id, entity_type, _owner)
    if m.ledger.load_error:
        # W468 (register FU-041) — an unreadable ledger was shown as zero revenue and balanced, empty statements
        raise HTTPException(status_code=503, detail=(
            f"{m.ledger.load_error}. The board pack is not shown rather than showing empty books; nothing was "
            "changed."))
    stmt = m.ledger.statement()
    bal = stmt["balances"]
    stages = ("owner", "self_investment", "capital_fund", "user_projects", "charity")
    revenue = round(bal.get("revenue", 0.0), 2)
    reserves = round(bal.get("reserves", 0.0), 2)
    distributed = round(sum(bal.get(s, 0.0) for s in stages), 2)
    try:
        owner = _owner_status(vsb_id)
        owner_section = {"accrued_wst": owner["accrued_total_wst"], "paid_out_wst": owner["paid_out_total_wst"],
                         "balance_wst": owner["balance_wst"], "real_money_rails": owner["real_money_rails"],
                         "available": True}
    except Exception as _own_err:
        # W465 (FU-016) — the rest of the pack stands; this section says it could not be read (never zeros)
        owner_section = {"available": False, "real_money_rails": "DISABLED",
                         "error": f"the owner-payments store could not be read: {str(_own_err)[:160]}"}
    ventures = _venture_portfolio(vsb_id)

    try:
        from agentic_core.organism.biobus import biobus
        ctx = biobus.organism_context(advance_atp=False)  # W1737 (FU-1870) - a read advances no simulator
        # W494 (refutation) — clause (3): this forwarded the blend alone and VSBEconomy printed it as
        # plain "health NN%". The measured figure and its basis travel with it now.
        organism = {"mode": ctx.get("mode"), "composite_health": ctx.get("composite_health"),
                    "composite_health_measured_only": ctx.get("composite_health_measured_only"),
                    "composite_health_measured_weight": ctx.get("composite_health_measured_weight"),
                    "composite_health_basis": ctx.get("composite_health_basis"),
                    "atp_ratio": (ctx.get("metabolic") or {}).get("atp_ratio"),
                    #  W901 (FU-1112, S18.1) - the figure derived from the work budget, for the economy page
                    "energy_ratio": (ctx.get("metabolic") or {}).get("energy_ratio"),
                    "energy_acts": bool((ctx.get("metabolic") or {}).get("energy_acts")),
                    "energy_basis": (ctx.get("metabolic") or {}).get("energy_basis"),
                    #  W1765 (OWNER RULING 2026-11-22) - whose figure it is, as the work budget says it
                    "energy_scope": (ctx.get("metabolic") or {}).get("energy_scope"),
                    "energy_scope_said": (ctx.get("metabolic") or {}).get("energy_scope_said")}
    except Exception:
        organism = {}

    return {
        "vsb_id": vsb_id, "entity_type": entity_type, "entity_name": m.template["name"],
        # W488 (S1.8) — THE CYCLE THAT PAID THE OWNER UNDER A HIGHLIGHTED 'non-profit' CARD. The page
        # sent entity_type='charity'; the registry's waqf_ltd_hybrid was used and 20% went to the Owner,
        # and nothing in the response said the claim had been ignored. Now it does.
        "attribution": {"entity_type_source": _et_source, "owner_source": _owner_source,
                        **_form_disclosure(_claimed_type, entity_type, _et_source)},
        "currency": "WST (virtual)", "generated_at": _t.strftime("%Y-%m-%dT%H:%M:%SZ", _t.gmtime()),
        "profit_and_loss": {
            "total_revenue_wst": revenue, "total_reserves_wst": reserves,
            # W503 (FU-169, S1.19 C5) — TWO FIGURES OF THE SAME NAME. `total_reserves_wst` reads the
            # legacy cumulative `balances` view, which only `record()` moves: a transfer out of the
            # reserve fund and a period close never touch it. The balance sheet in `statements()` below
            # is computed from the real double-entry postings, so the pack printed "Reserves 2,020"
            # beside its own "2,019 assets" with nothing saying why. Both figures now travel with the
            # basis that separates them, and the page prints the live one whenever they differ.
            "reserve_fund_live_wst": stmt.get("reserve_fund_wst"),
            "total_reserves_wst_basis": ("cumulative reserve allocations recorded by cycles; excludes "
                                         "transfers out of the fund and period closes"),
            "reserve_fund_live_wst_basis": ("the live double-entry reserve_fund balance — what the fund "
                                            "actually holds now"),
            "total_costs_wst": round(bal.get("costs", 0.0), 2),     # W475 (ledger v4 R6.1) — an expense of its own
            #  W1124 (FU-1057) - P5.16 clause 3: the platform's fee, taken first, as one line of the entity's books
            "total_platform_fee_wst": round(bal.get("platform_fee", 0.0), 2),
            "total_platform_fee_wst_basis": ("the platform's fee (P5.16 clause 3): a quarter of each profitable "
                                             "cycle's profit, taken first and posted as one line. The apex and a "
                                             "non-distributing entity pay none, and a simulation's fee is shown on "
                                             "its cycle and never posted, so it is in no book"),
            "total_distributed_wst": distributed,
            "distribution_by_stage": {s: round(bal.get(s, 0.0), 2) for s in stages},
        },
        "waterfall": {"effective": m.waterfall, "source": m.waterfall_source},
        "owner_payments": owner_section,
        "venture_portfolio": {"invested_total_wst": ventures["invested_total"],
                              "positions": ventures.get("positions_count", 0),
                              # W506 (P2.7(7)) - this block rendered a WST figure and a position
                              # count beside named investees, and no investee was ever credited.
                              # Read from the portfolio rather than restated here, so the pack
                              # cannot word it differently from the API.
                              "funding_state": ventures.get("funding_state"),
                              "funding_basis": ventures.get("funding_basis"),
                              "holdings": ventures.get("holdings", [])[:5],
                              #  W1695 (FU-1992, review 2) - the count and the total above include positions in
                              #  records this entity's owner cannot read, which the holdings leave out; the pack
                              #  says how many and how much, as the portfolio does, and names none of them
                              **({"withheld_positions": ventures["withheld_positions"]}
                                 if ventures.get("withheld_positions") else {})},
        #  W804 (FU-985, ledger v17 R6[5]) - WHAT THE FIGURE IS. Its key and the card under it read as money given;
        #  it is the charity pot's balance in virtual WST. The key stays (the page reads it) and the pack says the rest.
        "charitable_giving": {"total_given_wst": round(bal.get("charity", 0.0), 2),
                              "label": "allocated (virtual, every grant unassessed)",
                              "basis": ("the charity pot's balance in virtual WST: allocated, not given - no real "
                                        "money moves here - and each grant carries the compliance screen's verdict, "
                                        "which can refuse a grant and cannot clear one ('review' means unassessed)")},
        "organism_posture": organism,
        # §9.1 — the CFO's three statements (current period, from the REAL double-entry postings)
        "statements": m.ledger.statements(),
        # W506 (P2.7(8)) - the pack SPLITS the books by what moved the money. It carried an entry count
        # and the latest few rows, so a reader could not ask how much of any figure came from transfers
        # rather than from cycles: a posting was {ts, debit, credit, amount, memo} and the memo is prose
        # written per call site. Postings from before the tag existed are reported as NOT STATED and
        # attributed to nothing, because the books held no source then.
        "ledger": {"entry_count": stmt["entry_count"], "recent": stmt["recent"],
                   "by_source": _postings_split(m.ledger)},
        **_registration(vsb_id),               # the same fact a cycle states, on the answer a reload reads
        "governance": "gaas.v5-gated cycles · UEG append-only audit · arms-length distribution policy",
        "disclaimer": "Virtual/simulated WST only — no real funds. Real-money rails are gated until the Owner "
                      "authorises them AND a compliance review passes.",
    }


@router.get("/ledger/{vsb_id}")
async def get_ledger(vsb_id: str, user: dict | None = Depends(get_current_user)):
    _require_economy_access(vsb_id, user)
    m = EconomicMetabolism(vsb_id)
    if m.ledger.load_error:
        # W468 (register FU-041) — never zero balances for books that could not be read
        raise HTTPException(status_code=503, detail=(
            f"{m.ledger.load_error}. No balances are shown rather than empty books; nothing was changed."))
    #  W1803 (P5.9 clause 3) - the postings with their identifiers, each saying whether it was or can be reversed, and
    #  how many carry none (made before postings carried an identifier)
    return {**m.status()["ledger"], "postings": m.ledger.postings_read()}


@router.post("/ledger/{vsb_id}/repair")
async def repair_ledger(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """W472 (register FU-056) — repair a ledger the strict read refuses: the file is quarantined beside the books,
    what can be recovered without inventing a figure is written back, and what was lost is said here and on the
    constitutional ledger. Owner-scoped. Refuses (409) when nothing recoverable remains."""
    _require_economy_access(vsb_id, user)
    from agentic_core.economy import ledger as _ledger
    try:
        return _ledger.repair(_ledger._STORE / f"{vsb_id}_ledger.json", vsb_id)
    except LedgerUnavailable as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.get("/reconciliation")
async def books_reconciliation(user: dict = Depends(require_admin)):
    """W879 (FU-1008) - THE FOUR POPULATIONS, READ TOGETHER: the roster, the entity records, the ledgers and the
    owner accounts. For every id any of them holds, which stores hold it and what that shape means, with the ids a
    person must explain. Read only. Admin-only under sign-in, because it lists every entity's id."""
    from agentic_core.economy.populations import reconcile
    #  review 2 of G08 (FU-2644) - an administrator's reading of every entity holds a customer business only under a
    #  current grant (owner_ids.listed): its id is in no population, shape, count or share otherwise
    from agentic_core.auth import owner_ids as _oi2644
    _keep2644 = (lambda v: _oi2644.listed(user, v))
    out = reconcile(keep=_keep2644)
    #  W1804 (P5.9 clause 2; the first of the four rulings) - the invoices against the payers' ledgers, the three ways
    #  they can disagree, and the capital fund's set-asides, in the same read. Read only
    from agentic_core.economy import invoices as _inv1804
    try:
        out["invoices"] = _inv1804.reconcile(keep=_keep2644)
    except StoreUnavailable as e:
        out["invoices"] = {"known": False, "basis": f"{e}; the invoices are not reconciled"}
    from agentic_core.api.capital_fund import set_aside_reconciliation as _fund1804
    out["capital_fund"] = _fund1804(user)
    return out


@router.get("/charity/candidates")
async def charity_candidates(top: int = 8, user: dict | None = Depends(get_current_user)):
    """§5 — the ranked charitable-cause pool the directives act on. Weights are CURATED editorial
    values (or Owner-gated ingested signals) — nothing is measured; every row says which."""
    # W496 (FU-118) — the pool is EXCLUSION-filtered, so an unreadable directives store cannot be
    # answered with the platform's defaults here either: this route would present a ranked pool as the
    # one the Owner's directives act on.
    try:
        ranked = CharityIntelligence().ranked(top)
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=(
            f"{e}. The ranked pool is filtered by the Owner's exclusions, which cannot be read from "
            f"that store, so no pool is shown rather than one filtered by this platform's defaults.")) from None
    # W442 — the disclaimer was STATIC ("sources curated") and became false the moment ingested
    # signals joined the pool; it is now computed from what the pool actually contains.
    n_signal = sum(1 for c in ranked if str(c.get("weights_source", "")).startswith("owner_signal"))
    # W442 refuter catch: the ranked pool is EXCLUSION-FILTERED, so the UI's typo check against it
    # flagged every CORRECT exclusion as "matches no cause". Typed ids validate against the
    # unfiltered id universe instead.
    from agentic_core.economy.charity import _CANDIDATES, approved_signals
    all_ids = sorted({c["id"] for c in _CANDIDATES} | {s["id"] for s in approved_signals()})
    return {"candidates": ranked,
            "all_cause_ids": all_ids,
            "method": ("weighted rank over CURATED priority weights (urgency · gravity · reach · "
                       "marginal-impact · trust) — editorial values, not measurements"),
            "pool": {"curated": len(ranked) - n_signal, "ingested_signals": n_signal},
            "disclaimer": ("Virtual/simulated. " +
                           ("Pool includes Owner-gated ingested signal rows (caller-asserted values) "
                            "alongside the curated set." if n_signal else
                            "Sources curated; live feeds pending Owner approval."))}


@router.get("/charity/directives")
async def get_charity_directives(user: dict | None = Depends(get_current_user)):
    """§5 — the Owner's charity directives (priorities · exclusions · 100%-donation rule), honoured
    by every allocation. Also reports the live-signal gate state (read-only) so the UI can say
    whether ingestion is enabled without probing the POST."""
    import os as _os
    from agentic_core.economy.charity import approved_signals, get_directives
    d = get_directives()
    d["live_signals"] = {
        "enabled": _os.getenv("CHARITY_LIVE_SIGNALS_ENABLED", "false").lower() == "true",
        "approved_signal_count": len(approved_signals()),
        "note": "Owner-gated — no fabricated feeds; sources must be Owner-approved.",
    }
    return d


class CharityDirectivesRequest(BaseModel):
    priorities: list[str] = []
    exclusions: list[str] = []
    require_100pct: bool = True


@router.post("/charity/directives")
async def set_charity_directives(req: CharityDirectivesRequest,
                                 user: dict | None = Depends(get_current_user)):
    """§5 — the Owner SETS the charity directives at runtime; persisted + UEG-logged + honoured by
    the metabolic cycle's allocations from the next cycle on.

    W442 — these directives are GLOBAL (they steer the charity stage of EVERY tenant's waterfall)
    yet the route had no auth dependency at all: under multi-user auth any caller could rewrite
    the Owner's priorities/exclusions/100% rule. Platform-scoped now (admin-only under auth)."""
    _require_economy_access("workstation-idbo", user)
    from agentic_core.economy.charity import set_directives
    result = set_directives(req.priorities or None, req.exclusions, req.require_100pct)
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({"type": "economy.charity_directives_set", **{k: result[k] for k in
                        ("priorities", "exclusions", "require_100pct")}})
    except Exception:
        pass
    return result


class CharitySignalsRequest(BaseModel):
    signals: list[dict] = []   # each mirrors a candidate: {id, cause, region, urgency, gravity, reach, trust, donation_100pct}


@router.post("/charity/signals")
async def ingest_charity_signals(req: CharitySignalsRequest,
                                 user: dict | None = Depends(get_current_user)):
    """§5 — the REAL live-signal ingestion seam (humanitarian/disaster/needs feeds). OWNER-GATED:
    disabled unless CHARITY_LIVE_SIGNALS_ENABLED=true (no fabricated feeds; sources must be
    Owner-approved). Accepted signals persist and join the candidate pool."""
    import math as _math
    import os as _os
    import time as _time
    if _os.getenv("CHARITY_LIVE_SIGNALS_ENABLED", "false").lower() != "true":
        raise HTTPException(status_code=403, detail=(
            "Live charity-signal ingestion is Owner-gated (set CHARITY_LIVE_SIGNALS_ENABLED=true "
            "after approving the sources). No fabricated feeds are ever used."))
    # W442 — even with the flag on, the route had NO auth dependency: any network caller could
    # fabricate the "Owner-approved" feed steering every tenant's charity stage. Platform-scoped
    # (admin-only under auth), each row stamped with who submitted it and validated per-field —
    # junk values used to raise an unhandled 500; they are now rejected and REPORTED.
    _require_economy_access("workstation-idbo", user)
    from agentic_core.config import atomic_write_json, store_lock
    from agentic_core.economy.charity import _SIGNALS_STORE, approved_signals

    def _finite01(v) -> bool:
        try:
            f = float(v)
        except (TypeError, ValueError):
            return False
        return _math.isfinite(f) and 0.0 <= f <= 1.0

    valid, rejected = [], []
    for s in req.signals:
        if (isinstance(s, dict) and s.get("id") and s.get("cause")
                and all(_finite01(s.get(k, 0.5)) for k in ("urgency", "gravity", "reach", "trust"))):
            valid.append({**s, "submitted_by": (user or {}).get("username") or "anonymous",
                          "submitted_at": _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime())})
        else:
            rejected.append({"id": (s.get("id") if isinstance(s, dict) else None),
                             "reason": "missing id/cause or non-finite/out-of-range weight"})
    with store_lock(_SIGNALS_STORE):
        existing = {s["id"]: s for s in approved_signals()}
        replaced = [s["id"] for s in valid if s["id"] in existing]
        for s in valid:
            existing[s["id"]] = s
        atomic_write_json(_SIGNALS_STORE, list(existing.values()))
    ueg_logged = False
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({"type": "economy.charity_signals_ingested", "count": len(valid),
                         "rejected": len(rejected), "replaced": replaced,
                         "submitted_by": (user or {}).get("username") or "anonymous"})
        ueg_logged = True
    except Exception:
        pass
    return {"ingested": len(valid), "rejected": rejected, "replaced_ids": replaced,
            "total_signals": len(existing), "ueg_logged": ueg_logged,
            "note": ("Signals join the candidate pool labelled 'owner_signal (ingested; "
                     "caller-asserted values)' — still subject to the 100%-donation rule + "
                     "compliance screening.")}


@router.get("/ventures/candidates")
async def venture_candidates(top: int = 8, vsb_id: str = "workstation-idbo",
                             user: dict | None = Depends(get_current_user)):
    """§6 — candidate ventures by POLICY SCORE, harvested from the platform's REAL projects and living
    VSB offspring. W489: the candidates are real and the harvest is real, but the score is a weighted
    sum of eligibility CONSTANTS (stage, whether a cycle has run, governance, domain bucket) — entities
    in the same bucket tie exactly, so this is an eligibility ordering, not a measured ranking. The
    curated demo set only when the platform is empty (honestly flagged). Virtual/simulated."""
    _require_economy_access(vsb_id, user)
    from agentic_core.economy.ventures import VentureIntelligence, candidates_cut, cycle_reader, real_candidates
    # W442 — the harvest leaked every tenant's project titles + living enterprises to any caller;
    # scoped to what THIS user can access (the internal cycle path keeps the federation view).
    #  W1695 (FU-1992) - the cycle now reads through the entity's owner, so this reads the same view: "the ranked
    #  investment candidates the next cycle selects from" stays true when an administrator opens another person's
    #  entity. The caller is that owner or an administrator (W320 above), so it names nothing the caller cannot read;
    #  with sign-in off, and for an entity that names no owner, the reader is the caller's, as before.
    #  W1704 - the same harvest the cycle reads, the owner's view read before the cut; with sign-in on the
    #  answer says how many records the cut left out (counts, naming no record)
    _owner1695 = cycle_reader(vsb_id)[0]
    _cut1704: Dict[str, Any] = {}
    vi = VentureIntelligence(real_candidates(exclude_vsb=vsb_id, user=_owner1695 or user, cut=_cut1704) or None)
    out = {"candidates": vi.ranked(top),
           "method": ("policy score: weighted sum of eligibility constants "
                      "(outcome .30 + value .25 + benefit .20 + feasibility .15 + strategic_fit .10)"),
           "method_basis": ("nothing here is measured: the five inputs are constants keyed on stage, "
                            "operating history, governance and domain, so candidates in the same bucket "
                            "share a score and their order between each other is arbitrary"),
           "using_demo_candidates": vi.using_demo,
           "disclaimer": ("Virtual/simulated WST. Candidates are the platform's REAL projects/VSBs with "
                          "deterministically-derived metrics — the demo set only when the platform is empty.")}
    from agentic_core.auth.core import auth_enabled as _signin1704
    if _signin1704():                         # W1704 - with sign-in off the answer is as it was
        out["candidates_cut"] = candidates_cut(_cut1704)
        #  W1751 (FU-2040) - WHEN THE DEMO SET STANDS IN, SAID AS IT IS. With sign-in on the harvest is read as the
        #  entity's owner may read it, so the curated demo set stands in whenever none of the records that owner may
        #  read is a candidate, while other people's records stand on the platform: "only when the platform is empty"
        #  was untrue. With sign-in off the answer says what it said.
        out["disclaimer"] = ("Virtual/simulated WST. Candidates are the REAL projects and entities this entity's owner "
                             "may read, with deterministically-derived metrics — the demo set only when none of those "
                             "is a candidate.")
        if vi.using_demo:
            out["demo_set_basis"] = DEMO_SET_STANDS_IN
    if _cut1704.get("living_entities_unread"):   # W1751 (FU-2041) - in either view, when any could not be read
        out["living_entities_unread"] = _cut1704["living_entities_unread"]
        out["living_entities_unread_basis"] = ("entries of the living roster, or their entity records, that could not "
                                               "be read: passed over, neither scored nor credited; the rest were read")
    return out


#  W1751 (FU-2040) - the sentence the panel shows in place of "platform has no real candidates yet", with sign-in on
DEMO_SET_STANDS_IN = ("none of the projects and living entities this entity's owner may read is a candidate, so the "
                      "curated demo set stands in; other people's records are not read for this owner")


class VentureReturnRequest(BaseModel):
    vsb_id: str = "workstation-idbo"
    holding_id: str
    amount: float = Field(gt=0, allow_inf_nan=False)   # W442 — inf/NaN minted WST from nothing
    memo: str = ""


@router.post("/ventures/return")
async def venture_return(req: VentureReturnRequest, user: dict | None = Depends(get_current_user)):
    """§6 — record a virtual RETURN on a portfolio holding; it queues as a pending return that the
    NEXT metabolic cycle consumes as intake revenue, so returns genuinely recycle into the waterfall.
    UEG-logged. Virtual WST only — no real funds."""
    _require_economy_access(req.vsb_id, user)
    from agentic_core.economy.ventures import record_return
    try:
        result = record_return(req.vsb_id, req.holding_id, req.amount, req.memo)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    ueg_logged = False
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({"type": "economy.venture_return", "vsb_id": req.vsb_id,
                         "holding_id": req.holding_id, "amount_wst": result["returned_wst"],
                         "amount_source": "caller_asserted (bounded at 10× invested)",
                         "disclaimer": "Virtual/simulated WST — no real funds moved."})
        ueg_logged = True
    except Exception:
        pass
    return {**result, "ueg_logged": ueg_logged}


@router.get("/ventures/portfolio")
async def venture_portfolio(vsb_id: str = "workstation-idbo",
                            user: dict | None = Depends(get_current_user)):
    """§6 — the VSB's venture portfolio: positions accrued from each cycle's user_projects allocation (virtual)."""
    _require_economy_access(vsb_id, user)
    from agentic_core.economy.ventures import portfolio
    return portfolio(vsb_id)


#  W1803 (P5.9 clause 3, OWNER RULING 2026-10-12) - CORRECTION BY REVERSAL. A wrong posting is answered by ONE second
#  posting that names it, its reason and who asked, and nothing already posted is changed. The entity's owner or an
#  administrator asks (with sign-in off, whoever sends the request, and the answer says so); the ask is held at Change
#  Control for an administrator's explicit decision whatever its amount, and the contra posting is made when the
#  reversal is asked again after approval. Virtual WST only.
REVERSAL_ASKER_UNNAMED = "whoever sent this request (sign-in is off, so no person is named)"
REVERSAL_POTS_SAID = ("The reversal is made in the chart of accounts, the book of record. The waterfall pots (the "
                      "legacy view the cycle keeps) are not changed by it.")


class ReverseRequest(BaseModel):
    model_config = STRICT
    reason: str = ""


@router.post("/{vsb_id}/postings/{posting_id}/reverse")
async def reverse_posting(vsb_id: str, posting_id: str, req: ReverseRequest,
                          user: dict | None = Depends(get_current_user)):
    """W1803 - ask for a wrong posting's reversal: held at Change Control until an administrator decides; asked again
    after approval, ONE contra posting is made. Refused for an unknown posting, one with no identifier, a reversal and a
    posting already reversed; nothing already posted is changed."""
    import time as _time
    _require_economy_access(vsb_id, user)
    from agentic_core.api import change_control as _cca
    from agentic_core.auth.core import auth_enabled, request_owner_id
    from agentic_core.economy import governance as _gov, owner_payments as _op
    from agentic_core.economy.ledger import ReversalRefused, VirtualLedger
    u = user if isinstance(user, dict) else None
    led = VirtualLedger(vsb_id)
    if led.load_error:
        raise HTTPException(status_code=503, detail=f"{led.load_error}. Nothing was posted.")
    who = (request_owner_id(u, None) if auth_enabled() else None) or REVERSAL_ASKER_UNNAMED
    try:
        why = led.reversal_reason(req.reason)
    except ReversalRefused as e:
        raise HTTPException(status_code=e.status, detail=str(e)) from None
    with led.reversal_lock():
        try:
            target = led.reversal_target(posting_id)
        except ReversalRefused as e:
            raise HTTPException(status_code=e.status, detail=str(e)) from None
        except LedgerUnavailable as e:
            raise HTTPException(status_code=503, detail=f"{e}. Nothing was posted.") from None
        pid = target["posting_id"]
        source = _gov.POSTING_REVERSAL_SOURCE_PREFIX + pid
        try:
            begun = _op.taken_back_under(vsb_id, pid)
        except Exception:                                # noqa: BLE001 - not read: asked as a new one, and the act below refuses
            begun = ""
        held, consumed = (None, {"cca_id": begun}) if begun else _gov._materiality_gate(
            vsb_id, float(target["amount"]), source=source, counterparty=pid)
        if held is not None:
            cca_id = held.get("cca_id")
            asked = {"posting_id": pid, "reason": why, "requested_by": who,
                     "requested_at": _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime())}

            def _note(fresh: dict) -> None:
                if fresh.get("status") == "submitted" and not fresh.get("posting_reversal_request"):
                    fresh["posting_reversal_request"] = asked
            if cca_id:
                try:
                    _cca._update_change(cca_id, _note)
                except Exception:                      # noqa: BLE001 - the hold's own description names the posting
                    pass
            rejected = held.get("status") == "rejected_by_change_control"
            return {"state": "rejected" if rejected else "held", "posting_id": pid, "posted": False,
                    "cca_id": cca_id, "hold": held,
                    "note": ("Change Control rejected this reversal: nothing was posted, and it never will be." if rejected
                             else f"Held at Change Control ({cca_id}) for an administrator's explicit decision, whatever "
                                  f"its amount. Nothing was posted; once approved, ask for the reversal again."),
                    "requested_by": who, "virtual_only": True}
        if not consumed or not consumed.get("cca_id"):
            raise HTTPException(status_code=503, detail=(
                "The governed path returned neither a hold nor an approval for this reversal, so nothing was posted."))
        recorded = (_cca._load_change(consumed["cca_id"]) or {}).get("posting_reversal_request") or {}

        def _give_back(reason: str) -> str:
            if begun or taken:                           # the share is back already: the approval is spent, and it covers the rest
                return f"the approval {consumed['cca_id']} still covers what is missing"
            r = _gov._restore_consumed_approval(consumed, vsb_id=vsb_id, reason=reason)
            return (f"the approval {consumed['cca_id']} was given back" if r == "restored" else
                    f"the approval {consumed['cca_id']} was not given back ({r})")
        share, taken = None, ""
        try:
            #  G193 (FU-3554) - the Owner's share that posting made is taken back with it, first: a stop between the two is finished by
            #  asking for either reversal again, under the approval it had
            share = _op.accrual_of(vsb_id, pid)
            if share and not share["reversed_by"]:
                _op.reverse_entry(vsb_id, share["id"], "accrual", consumed["cca_id"])
                _gov._mark_action_ran(consumed, vsb_id, "a reversal begun")
                taken = (f" The Owner's share {share['id']} was taken back already: ask again, and only what is missing is made.")
            contra = led.reverse(pid, recorded.get("reason") or why, recorded.get("requested_by") or who)
        except (ReversalRefused, _op.EntryRefused) as e:
            raise HTTPException(status_code=e.status, detail=f"{e} ({_give_back('the reversal was refused')})") from None
        except (LedgerUnavailable, LedgerWriteRefused, _op.OwnerPaymentsUnavailable, ValueError, OSError) as e:
            raise HTTPException(status_code=503, detail=(
                f"The ledger could not be written ({type(e).__name__}): nothing was posted; "
                + _give_back("the ledger refused") + "." + taken)) from None
        if not begun:
            _gov._mark_action_ran(consumed, vsb_id, "posting reversed")
        #  review 1 of G193 - the Owner's part of a cycle whose share cannot be found by this posting: said, never passed over
        apart = ""
        if share is None and target["debit"] == "distribution_owner":
            try:
                waits = _op.waits_for(vsb_id, pid)
            except Exception:                            # noqa: BLE001 - not known is said as not found
                waits = False
            apart = (" The Owner's share of it is not accrued yet, and is answered when it is." if waits else
                     " No share in the Owner's account names this posting (it is older than the ids, or no longer listed), so the "
                     "Owner's account was not changed: look there too.")
    return {"state": "reversed", "posting_id": pid, "posted": True, "reversal": contra, "cca_id": consumed["cca_id"],
            "released_by": who, "trial_balance": led.trial_balance(), "pots_said": REVERSAL_POTS_SAID,
            "virtual_only": True,
            "note": (f"Reversed against Change Control record {consumed['cca_id']}: one contra posting, "
                     f"{contra['posting_id']}, names {pid}, its reason and who asked. {pid} is unchanged." + apart)}


#  G193 (FU-3554) - THE OTHER BOOKS: a payout, the Owner's share, a recognised event, a venture's return, a sale.
#  agentic_core/economy/book_reversals.py holds each book's rule and the written reason where none is needed
@router.get("/{vsb_id}/books/entries")
async def other_books(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """The entries of the entity's other books, which of them are reversed and which can be, and what has no id of its own."""
    _require_economy_access(vsb_id, user)
    from agentic_core.economy import book_reversals as _br
    try:
        return _br.listed(vsb_id)
    except _br.Refused as e:
        raise HTTPException(status_code=e.status, detail=str(e)) from None
    except (StoreUnavailable, LedgerUnavailable, RuntimeError, OSError) as e:
        raise HTTPException(status_code=503, detail=f"A book could not be read whole ({type(e).__name__}), so none is shown.") from None


@router.post("/{vsb_id}/books/{book}/{entry_id}/reverse")
async def reverse_book_entry(vsb_id: str, book: str, entry_id: str, req: ReverseRequest,
                             user: dict | None = Depends(get_current_user)):
    """G193 (FU-3554) - ask for the reversal of one entry of another book: held at Change Control until an administrator decides; asked
    again after approval, one opposite entry is made in each book that holds a side of it. Nothing already kept is changed."""
    _require_economy_access(vsb_id, user)
    from agentic_core.auth.core import auth_enabled, request_owner_id
    from agentic_core.economy import book_reversals as _br, governance as _gov
    from agentic_core.economy.ledger import ReversalRefused, VirtualLedger
    from agentic_core.economy.owner_payments import EntryRefused
    from agentic_core.economy.revenue import EventRefused
    from agentic_core.economy.ventures import ReturnRefused
    refusals = (_br.Refused, EntryRefused, EventRefused, ReturnRefused, ReversalRefused)
    who = (request_owner_id(user if isinstance(user, dict) else None, None) if auth_enabled() else None) or REVERSAL_ASKER_UNNAMED
    led, key, consumed = VirtualLedger(vsb_id), f"{book}:{entry_id}", None
    try:
        why = led.reversal_reason(req.reason)
        with led.reversal_lock():
            amount, begun = _br.find(vsb_id, book, entry_id)
            if not begun:
                held, consumed = _gov._materiality_gate(vsb_id, float(amount), source=_gov.POSTING_REVERSAL_SOURCE_PREFIX + key,
                                                        counterparty=key)
                if held is not None:
                    rejected = held.get("status") == "rejected_by_change_control"
                    return {"state": "rejected" if rejected else "held", "entry": key, "posted": False, "cca_id": held.get("cca_id"),
                            "hold": held, "virtual_only": True,
                            "note": ("Change Control rejected this reversal: nothing was changed, and it never will be." if rejected else
                                     f"Held at Change Control ({held.get('cca_id')}) for an administrator's explicit decision, whatever "
                                     f"its amount. Nothing was changed; once approved, ask for the reversal again.")}
                if not consumed or not consumed.get("cca_id"):
                    raise HTTPException(status_code=503, detail="No hold and no approval came back, so nothing was changed.")
            made = _br.act(vsb_id, book, entry_id, why, who, begun or consumed["cca_id"])
    except (*refusals, StoreUnavailable, LedgerUnavailable, LedgerWriteRefused, LookupError, RuntimeError, ValueError, OSError) as e:
        #  an approval is given back only when no book was changed: a reversal begun is finished by asking again
        said = ""
        if consumed:
            try:
                begun = _br.find(vsb_id, book, entry_id)[1]
            except refusals as now:                      # review 2 - refused for what moved meanwhile: nothing was begun
                begun = "unknown" if "already reversed" in str(now) else ""
            except Exception:                            # noqa: BLE001 - not known: the approval is not given back
                begun = "unknown"
            if begun:
                _gov._mark_action_ran(consumed, vsb_id, "a reversal begun")
                said = " It was begun and is not finished: ask for it again once the books can be written, and nothing is made twice."
            else:
                _gov._restore_consumed_approval(consumed, vsb_id=vsb_id, reason="the reversal was not made")
                said = " Nothing was changed, and the approval was given back."
        if isinstance(e, refusals):
            raise HTTPException(status_code=e.status, detail=str(e) + said) from None
        raise HTTPException(status_code=503, detail=f"A book could not be read or written ({type(e).__name__}).{said}") from None
    if consumed:
        _gov._mark_action_ran(consumed, vsb_id, "entry reversed")
    return {"state": "reversed", "entry": key, "posted": True, "reversal": made, "virtual_only": True,
            "cca_id": begun or consumed["cca_id"],
            "note": f"Reversed: one new entry, {made}, answers {key}. {key} is unchanged."}


#  W1803 (P5.9 clause 1) - THE FINANCIAL PROFILE: each field declared by the Owner and not verified, with its date, or
#  not declared; the status read from the roster when read; the template said as one. agentic_core/economy/profiles.py
@router.get("/{vsb_id}/profile")
async def entity_profile(vsb_id: str, user: dict | None = Depends(get_current_user)):
    _require_economy_access(vsb_id, user)
    from agentic_core.economy import profiles as _pf
    try:
        return _pf.profile(vsb_id)
    except _pf.ProfileRefused as e:
        raise HTTPException(status_code=404, detail=str(e)) from None
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. No profile is shown rather than an empty one.") from None


@router.put("/{vsb_id}/profile")
async def declare_entity_profile(vsb_id: str, body: Dict[str, Any], user: dict | None = Depends(get_current_user)):
    """Declare fields of the entity's financial profile (a value) or take one back (null). A bank detail, a password,
    a tax reference or any field not on the list is refused naming the field, and nothing is written."""
    _require_economy_access(vsb_id, user)
    from agentic_core.auth.core import auth_enabled, request_owner_id
    from agentic_core.economy import profiles as _pf
    u = user if isinstance(user, dict) else None
    who = (request_owner_id(u, None) if auth_enabled() else None) or REVERSAL_ASKER_UNNAMED
    try:
        return _pf.declare(vsb_id, body, who)
    except _pf.ProfileRefused as e:
        raise HTTPException(status_code=422, detail=({"field": e.field, "message": str(e)} if e.field else str(e))) from None
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was written.") from None


#  W1804 (P5.9 clause 2, OWNER RULING 2026-10-12) - INVOICES AND BILLS between registered entities: raised as a draft by
#  the issuer's owner, the payer's bill once a person approves it, never edited once approved, and settled only through
#  the transfer between the two entities, held at Change Control for a person's decision whatever its size; it reads
#  settled only when that transfer's debit is in the payer's ledger. agentic_core/economy/invoices.py
class InvoiceRequest(BaseModel):
    model_config = STRICT
    issuer_vsb: str = ""
    payer_vsb: str = ""
    number: str = ""
    lines: list = []
    total_wst: Any = None
    contract_id: Optional[str] = None


class InvoiceEdit(BaseModel):
    model_config = STRICT
    lines: list = []
    total_wst: Any = None


def _invoice_who(user) -> str:
    from agentic_core.auth.core import auth_enabled, request_owner_id
    from agentic_core.economy.invoices import APPROVER_UNNAMED
    u = user if isinstance(user, dict) else None
    return (request_owner_id(u, None) if auth_enabled() else None) or APPROVER_UNNAMED


def _invoice_http(e) -> HTTPException:
    return HTTPException(status_code=getattr(e, "status", 503), detail=str(e))


def _invoice_reached(inv: dict, user, role: Optional[str] = None) -> None:
    """The invoice is answered only to its issuer's or payer's owner (or `role`'s, when named) or an administrator; any
    other person is answered as for no invoice (404)."""
    sides = [inv[role]] if role else [inv["issuer_vsb"], inv["payer_vsb"]]
    for v in sides:
        try:
            _require_economy_access(v, user)
            return
        except HTTPException:
            continue
    raise HTTPException(status_code=404, detail=f"No invoice '{inv.get('invoice_id')}' is recorded.")


def _invoice_answer(inv: dict, **more) -> dict:
    from agentic_core.auth.core import auth_enabled
    from agentic_core.economy import invoices as _inv
    return {**inv, **_inv.reads_as(inv), **more, "virtual_only": True,
            **({} if auth_enabled() else {"approver_said": ("Sign-in is off: a decision on an invoice is whoever sends "
                                                            "it, and the record says so. " + _inv.OWN_ONLY)})}


@router.post("/invoices")
async def raise_invoice(req: InvoiceRequest, user: dict | None = Depends(get_current_user)):
    """W1804 - raise a draft invoice from one registered entity on another (the issuer's owner or an administrator)."""
    _require_economy_access(req.issuer_vsb, user)
    from agentic_core.economy import invoices as _inv
    try:
        inv = _inv.raise_invoice(req.issuer_vsb, req.payer_vsb, req.number, req.lines, req.total_wst, req.contract_id,
                                 _invoice_who(user))
    except _inv.InvoiceRefused as e:
        raise _invoice_http(e) from None
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was written.") from None
    return _invoice_answer(inv, note=("The same invoice sent again is the one invoice: nothing new was raised."
                                      if inv.get("already_raised") else
                                      "Raised as a draft: it is the payer's bill only once a person approves it."))


@router.get("/invoices")
async def list_invoices(vsb_id: str = "", user: dict | None = Depends(get_current_user)):
    """W1804 - the invoices naming an entity as issuer or payer (the entity's owner or an administrator); every
    invoice to an administrator, or with sign-in off, when no entity is named."""
    from agentic_core.auth.core import auth_enabled
    from agentic_core.economy import invoices as _inv
    if vsb_id:
        _require_economy_access(vsb_id, user)
    elif auth_enabled() and not (isinstance(user, dict) and user.get("role") == "admin"):
        raise HTTPException(status_code=422, detail="Name your entity with vsb_id: its invoices are listed.")
    try:
        rows = _inv.listing({vsb_id} if vsb_id else None)
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. No invoice is shown rather than none.") from None
    if not vsb_id:
        #  review 2 of G08 (FU-2644) - every invoice to an administrator: one naming a customer business (as issuer or
        #  payer) only under a current grant (owner_ids.listed_rows)
        from agentic_core.auth import owner_ids as _oi2644
        rows = _oi2644.listed_rows(user if isinstance(user, dict) else None, rows)
    return {"invoices": rows, "vsb_id": vsb_id or None, "settled_from": _inv.SETTLED_FROM, "vat": _inv.VAT,
            "virtual_only": True}


@router.get("/invoices/{invoice_id}")
async def read_invoice(invoice_id: str, user: dict | None = Depends(get_current_user)):
    from agentic_core.economy import invoices as _inv
    try:
        inv = _inv.get(invoice_id)
    except _inv.InvoiceRefused as e:
        raise _invoice_http(e) from None
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=str(e)) from None
    _invoice_reached(inv, user)
    return _invoice_answer(inv)


@router.put("/invoices/{invoice_id}")
async def edit_invoice(invoice_id: str, req: InvoiceEdit, user: dict | None = Depends(get_current_user)):
    """W1804 - a draft's lines changed by its issuer's owner; an approved invoice is never edited (409)."""
    from agentic_core.economy import invoices as _inv
    try:
        inv = _inv.get(invoice_id)
        _invoice_reached(inv, user, "issuer_vsb")
        inv = _inv.edit(invoice_id, req.lines, req.total_wst, _invoice_who(user))
    except _inv.InvoiceRefused as e:
        raise _invoice_http(e) from None
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was written.") from None
    return _invoice_answer(inv)


@router.post("/invoices/{invoice_id}/approve")
async def approve_invoice(invoice_id: str, user: dict | None = Depends(get_current_user)):
    """W1804 - a person's decision (the issuer's owner or an administrator): the draft becomes the payer's bill."""
    from agentic_core.auth.core import auth_enabled
    from agentic_core.economy import invoices as _inv
    try:
        inv = _inv.get(invoice_id)
        _invoice_reached(inv, user, "issuer_vsb")
        from agentic_core.api.vsb import refuse_restricted as _rr3111
        _rr3111(str(inv.get("issuer_vsb") or ""), "invoice")   # review 2 of G38: a bill put before another, refused
        who = _invoice_who(user)
        basis = ("a person's decision, entered by the signed-in account named" if auth_enabled() else
                 _inv.APPROVER_UNNAMED)
        inv = _inv.approve(invoice_id, who, basis)
    except _inv.InvoiceRefused as e:
        raise _invoice_http(e) from None
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was written.") from None
    return _invoice_answer(inv, note="Approved: it is the payer's bill from now, and is never edited.")


@router.post("/invoices/{invoice_id}/settle")
async def settle_invoice(invoice_id: str, user: dict | None = Depends(get_current_user)):
    """W1804 - the payer settles (the payer's owner or an administrator), only through the transfer between the two
    entities, whose memo carries the invoice's number; held at Change Control whatever its size, and settled when asked
    again after approval. The transfer id is kept on the invoice's claim, so a repeat completes the same transfer and
    never makes a second. It reads settled only when that transfer's debit is in the payer's ledger."""
    import time
    import uuid as _uuid
    from agentic_core.economy import invoices as _inv
    from agentic_core.economy import transfers as _tr
    from agentic_core.economy.governance import INVOICE_SOURCE_PREFIX
    try:
        inv0 = _inv.get(invoice_id)
    except _inv.InvoiceRefused as e:
        raise _invoice_http(e) from None
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was paid.") from None
    _invoice_reached(inv0, user, "payer_vsb")              # only the payer pays
    from agentic_core.api.vsb import refuse_restricted as _rr3111
    _rr3111(str(inv0.get("payer_vsb") or ""), "payment")   # review 2 of G38 (W3111): a restricted business pays nobody
    token = _uuid.uuid4().hex
    try:
        cl = _inv.claim(invoice_id, token)
    except _inv.InvoiceRefused as e:
        raise _invoice_http(e) from None
    inv = cl["invoice"]
    if cl["state"] == "settled":
        return _invoice_answer(inv, note="Already settled: nothing more was paid.")
    xid, payer, issuer = cl["transfer_id"], inv["payer_vsb"], inv["issuer_vsb"]
    amount, memo = float(inv["total_wst"]), _inv.memo_of(inv)
    at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    try:
        try:
            already = bool(_tr.debit_posted(payer, xid))
        except Exception as err:
            raise HTTPException(status_code=503, detail=(
                f"The payer's ledger could not be read ({type(err).__name__}), so whether an earlier attempt of this "
                "settlement debited it is unknown: nothing was done. Settle again.")) from None
        if already:
            result = {"transfer": _tr.record_transfer(payer, issuer, amount, memo, transfer_id=xid),
                      "governance": {"status": "replay_of_posted_debit",
                                     "note": ("an earlier attempt of this settlement had already debited the payer; it "
                                              "was completed, not paid again")}}
        else:
            result = await _transfer_core(TransferRequest(from_vsb=payer, to_vsb=issuer, amount=amount, memo=memo),
                                          transfer_id=xid, context="settlement",
                                          gate_source=INVOICE_SOURCE_PREFIX + invoice_id)
    except BaseException as exc:
        _detail = getattr(exc, "detail", None)
        try:
            _inv.release(invoice_id, token, settlement={
                "outcome": "unknown", "at": at, "raised": f"{type(exc).__name__}: {str(_detail or exc)[:160]}",
                "note": ("This settlement attempt ended in an error: settle again. It asks the payer's ledger first "
                         "and never pays twice.")})
        except Exception:                               # noqa: BLE001 - the claim goes stale on its own
            pass
        raise
    gov = result.get("governance") or {}
    try:
        posted = bool(_tr.debit_posted(payer, xid))
    except Exception:                                   # noqa: BLE001 - said as not known, never as settled
        posted = None
    if posted:
        out = _inv.release(invoice_id, token, state="settled", settled_at=at,
                           settlement={"outcome": "settled", "transfer_id": xid, "at": at})
        note = (f"Settled through transfer {xid}, whose debit is in the payer's ledger. Settling again pays nothing.")
    else:
        rejected = gov.get("status") == "rejected_by_change_control"
        out = _inv.release(invoice_id, token, state="settlement_held",
                           settlement={"outcome": gov.get("status") or "not settled", "cca_id": gov.get("cca_id"),
                                       "at": at, "note": gov.get("note")})
        note = ("Change Control rejected this settlement: nothing was paid." if rejected else
                f"Held at Change Control ({gov.get('cca_id')}) for a person's explicit decision, whatever its size. "
                f"Nothing was paid; once approved, settle again." if posted is False else
                "Whether the transfer's debit is in the payer's ledger could not be read, so it does not read settled.")
    return _invoice_answer(out, governance=gov, note=note)


#  merged round G30 (M42: W1805, P5.9 clauses 4 and 5; W1806, clause 6 and the ACCEPT) - WHAT IS OWED AND WHEN, WHAT
#  HAS BEEN ASKED FOR, AND ONE READ-ONLY VIEW OF THE BOOKS. Each route is the entity's owner's or an administrator's
#  under a grant (_require_economy_access: another person meets the unknown id's 404); a write is a person's (a loop
#  principal, a machine name or an API key is refused 403) and its answer says who recorded it. Nothing here computes
#  tax, files, sends, applies for, receives or pays anything: agentic_core/economy/obligations.py, funding.py, books.py
def _books_person(user) -> str:
    """The person recording an entry or a move: refused (403) when the caller is not one; named by account id with
    sign-in on (W3102: every ownership check by account id), and said as unnamed with it off."""
    from agentic_core.auth import owner_ids as _oi
    from agentic_core.auth.core import auth_enabled
    u = user if isinstance(user, dict) else None
    why = _oi.person_refusal(u)
    if why:
        raise HTTPException(status_code=403, detail=why)
    return (_oi.account_id_of(u) if auth_enabled() else None) or REVERSAL_ASKER_UNNAMED


def _books_http(e) -> HTTPException:
    field = getattr(e, "field", None)
    return HTTPException(status_code=getattr(e, "status", 422),
                         detail=({"field": field, "message": str(e)} if field else str(e)))


class ObligationWithdraw(BaseModel):
    model_config = STRICT
    reason: str = ""


class FundingMove(BaseModel):
    model_config = STRICT
    to: str = ""
    done_on: Optional[str] = None
    note: Optional[str] = None


@router.get("/{vsb_id}/obligations")
async def entity_obligations(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """W1805 (clause 4) - the entity's calendar: the Owner's entries, each with its source and the date it was read,
    and the approved bills not yet settled; the fixed sentence that Workstation computes no tax and files nothing."""
    _require_economy_access(vsb_id, user)
    from agentic_core.economy import obligations as _ob
    try:
        return _ob.calendar(vsb_id)
    except _ob.ObligationRefused as e:
        raise _books_http(e) from None
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. No calendar is shown rather than an empty one.") from None


@router.post("/{vsb_id}/obligations")
async def enter_obligation(vsb_id: str, body: Dict[str, Any], user: dict | None = Depends(get_current_user)):
    """W1805 - one entry as the Owner types it (what, to whom, the date, the source and the date it was read; an amount,
    when given, in whole minor units with its currency). Nothing is computed; a field not on the list is refused."""
    _require_economy_access(vsb_id, user)
    who = _books_person(user)
    from agentic_core.economy import obligations as _ob
    try:
        entry = _ob.enter(vsb_id, body, who)
    except _ob.ObligationRefused as e:
        raise _books_http(e) from None
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was written.") from None
    return {"entry": entry, "said": _ob.SAID, "recorded_by": who}


@router.post("/{vsb_id}/obligations/{entry_id}/withdraw")
async def withdraw_obligation(vsb_id: str, entry_id: str, req: ObligationWithdraw,
                              user: dict | None = Depends(get_current_user)):
    """W1805 - a wrong entry withdrawn by a second record naming it, its reason and who asked; the entry stays."""
    _require_economy_access(vsb_id, user)
    who = _books_person(user)
    from agentic_core.economy import obligations as _ob
    try:
        w = _ob.withdraw(vsb_id, entry_id, req.reason, who)
    except _ob.ObligationRefused as e:
        raise _books_http(e) from None
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was written.") from None
    return {"withdrawal": w, "said": _ob.SAID}


@router.get("/{vsb_id}/funding")
async def entity_funding(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """W1805 (clause 5) - the entity's funding records, each with its source's address and the date it was read, its
    state and history, whether it bears interest as declared, and its permissibility NOT ASSESSED until a certificate
    is recorded."""
    _require_economy_access(vsb_id, user)
    from agentic_core.economy import funding as _fd
    try:
        return _fd.listing(vsb_id)
    except _fd.FundingRefused as e:
        raise _books_http(e) from None
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. No record is shown rather than none.") from None


@router.post("/{vsb_id}/funding")
async def create_funding(vsb_id: str, body: Dict[str, Any], user: dict | None = Depends(get_current_user)):
    _require_economy_access(vsb_id, user)
    who = _books_person(user)
    from agentic_core.economy import funding as _fd
    try:
        rec = _fd.create(vsb_id, body, who)
    except _fd.FundingRefused as e:
        raise _books_http(e) from None
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was written.") from None
    return {"record": rec, "said": _fd.SAID}


@router.post("/{vsb_id}/funding/{funding_id}/move")
async def move_funding(vsb_id: str, funding_id: str, req: FundingMove, user: dict | None = Depends(get_current_user)):
    """W1805 - one step of a funding record; "submitted" and later are the Owner recording what they did, with its date;
    "received" is refused while money is virtual (409), whatever any setting says."""
    _require_economy_access(vsb_id, user)
    who = _books_person(user)
    from agentic_core.economy import funding as _fd
    try:
        rec = _fd.move(vsb_id, funding_id, req.to, who, req.done_on, req.note)
    except _fd.FundingRefused as e:
        raise _books_http(e) from None
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was written.") from None
    return {"record": rec, "said": _fd.SAID}


@router.post("/{vsb_id}/funding/{funding_id}/certificate")
async def certify_funding(vsb_id: str, funding_id: str, body: Dict[str, Any],
                          user: dict | None = Depends(get_current_user)):
    """W1805 - the Owner records a permissibility certificate as stated on it; never verified by the platform."""
    _require_economy_access(vsb_id, user)
    who = _books_person(user)
    from agentic_core.economy import funding as _fd
    try:
        rec = _fd.certify(vsb_id, funding_id, body, who)
    except _fd.FundingRefused as e:
        raise _books_http(e) from None
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was written.") from None
    return {"record": rec, "said": _fd.SAID}


@router.get("/{vsb_id}/books")
async def entity_books(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """W1806 (clause 6) - ONE READ-ONLY VIEW: the profile, the ledger, the invoices and their reconciliation, what is
    owed and what was asked for; every figure labelled virtual, declared or forecast, none added across labels, and
    what could not be read said as not read. Nothing is written."""
    _require_economy_access(vsb_id, user)
    from agentic_core.auth import owner_ids as _oi
    from agentic_core.economy import books as _bk
    u = user if isinstance(user, dict) else None
    #  review of G08 (FU-2644) - an invoice or a ledger naming a customer business is read only for a caller reaching it
    return _bk.books(vsb_id, keep=lambda v: _oi.listed(u, v))
