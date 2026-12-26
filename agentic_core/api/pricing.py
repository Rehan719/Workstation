"""A PRICE IN WST, DERIVED FROM THE WATERFALL, NEVER TYPED (P5.2) - part 1: every price is recomputed on read from
inputs it names, and is null, with the reason, while any input is absent.

OWNER RULING 2026-09-27 (P5.2): a price is a stated amount for a named deliverable, with the arithmetic that produced
it, derived from the waterfall and the entity's own costs; never a hardcoded number. A deliverable whose cost inputs
are missing has NO price - not a default one.

    GET  /api/v1/economy/price?vsb_id=...&deliverable_id=...           the price, recomputed on this read
    POST /api/v1/economy/deliverable-cost                              declare what a deliverable costs the entity
    GET  /api/v1/economy/deliverable-cost?vsb_id=...&deliverable_id=   the cost declared, with its history

THE INPUTS, each named in every answer:
- the entity's effective waterfall, read through the resolver GET /api/v1/economy/waterfall uses (the Owner's
  override when set, else the form's template);
- the entity's declared cost for the deliverable: a person's statement in WST, with what it is made of, who declared
  it and when. A later declaration supersedes an earlier one, which is kept;
- the arithmetic, as the Owner ruled on 2026-11-19 (FU-1185): price = the declared cost / (1 - the prudential
  reserve rate - a platform margin set once, 20%). The reserve rate is the one a cycle applies by default, read from
  the cycle. The waterfall splits the distributable profit the price leaves; it does not set the price (W1123).

WHAT IS NOT FOR SALE (P5.5, W940) is read here from its one register (agentic_core/economy/not_for_sale.py): a
deliverable that names an excluded capability - the faith content, the Fitrah Spectrum, or anything needing a
real-money rail - is refused a price and a cost declaration, with the ruling in the reason.
GET /api/v1/economy/not-for-sale serves the register.

Virtual WST throughout. Nothing here sells, charges, posts or records a sale.

W1782 (merged round M30, P5.2): a price's answer names the terms it was computed under ("terms": the version, its
digest and how the entity's terms are known: price_catalogue.terms_of).
W1783 (merged round M30, P5.2; decision 2 and 5 of 2026-11-27):
    GET  /api/v1/pricing/catalogue                   every version with its status and figures: administrators only
    POST /api/v1/pricing/choice                      an entity's owner records a choice of terms (held from the public)
    GET  /api/v1/pricing/choice?vsb_id=...           the entity's recorded choices and its terms now (the export)
A choice of a version not in force (v2 while proposed) is refused; a choice takes effect from the next UTC month; a
repeated request id adds nothing. Every answer says nothing is charged, with the five gates and charged_now false.
W1786 (merged round M38; decision 4): v2 is in force for new entities from the day that round states (v2's
effective_from, written in the round, never the day it was applied: review 1 of M38), and an existing entity's owner may
choose it. The catalogue view says a version in force is in force and that its operating fee is still a hypothesis under
test, not offered and not charged (decision 2, P5.5's amended words, unchanged). The would-bill view counts each entity
under the terms it is under (its choice, else what it was made under): an entity under v1 has no operating fee and is
never counted under v2; a choice's free months count from its month, once per entity (OQ21). GET /pricing/choice also
answers the terms kept for the entity when it left the roster (its export).
"""
from __future__ import annotations

import math
import time
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from agentic_core.auth.core import get_current_user, require_admin, user_can_access
from agentic_core.economy import price_catalogue as _pc

router = APIRouter(prefix="/api/v1/economy", tags=["economy-pricing"])

STORE = "deliverable_costs.json"
#  W1123 (FU-1279) - OWNER RULING 2026-11-19 (FU-1185, the recommendation accepted): price = the declared cost /
#  (1 - the prudential reserve rate - a platform margin set once). The reserve rate is the one a cycle applies by
#  default, read from EconomicMetabolism.run_cycle itself so the two never drift; the margin is set once.
#  W1781 (merged round M26, P5.2) - the margin and the ruling are the price catalogue's (price_catalogue.json, version
#  v1-ruled-2026: deliverable_pricing), read through its loader, never typed here; ARITHMETIC reads the entity's
#  version on each call, and a refused catalogue answers 503 with its reasons.
PLATFORM_MARGIN = _pc.rate_of(_pc.ruled("deliverable_pricing", "margin"))
RULING = _pc.ruled("deliverable_pricing", "ruling")


def deliverable_terms(vsb_id: Optional[str] = None, vid: Optional[str] = None) -> Dict[str, Any]:
    """The deliverable pricing of the entity's catalogue version (`vid` when the caller has read it: review 2 of M30);
    503 with the reasons when the catalogue is refused, so no price is computed from a defaulted figure."""
    try:
        terms = (_pc.version(vid) if vid else _pc.terms_for_entity(vsb_id))["deliverable_pricing"]
    except KeyError as e:
        raise HTTPException(status_code=503, detail=f"{e}. No price is computed and none is declared.")
    except _pc.CatalogueRefused as e:
        raise HTTPException(status_code=503, detail=e.said() + ". No price is computed and none is declared.")
    if terms["rule"] not in _pc.DELIVERABLE_RULES:
        raise HTTPException(status_code=503, detail=f"The price catalogue's rule {terms['rule']!r} is not one this "
                                                    f"module computes, so no price is computed.")
    #  review 2 of M26: a margin the file accepts can leave no price (with the cycle's reserve, "0.80" divided by
    #  zero and "0.9" gave a negative price); 1 - reserve - margin must be above zero, read now, never assumed
    m = _pc.rate_of(terms.get("margin"))
    if m is None or 1.0 - reserve_rate() - m <= 0.0:
        raise HTTPException(status_code=503, detail=(f"The price catalogue's margin {terms.get('margin')!r} with the "
                                                     f"cycle's reserve rate {reserve_rate()} leaves no positive price, "
                                                     f"so no price is computed."))
    return terms


def reserve_rate() -> float:
    """The prudential reserve rate a cycle applies by default, read from the cycle itself, never typed here."""
    import inspect
    from agentic_core.economy.metabolism import EconomicMetabolism
    return float(inspect.signature(EconomicMetabolism.run_cycle).parameters["reserve_rate"].default)


def ARITHMETIC(cost_wst: float, waterfall: Dict[str, Any], terms: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The ruled arithmetic: the price, and what it is made of - the cost, the reserve and the distributable profit the
    entity's waterfall splits. The waterfall does not move the price; it splits what the price leaves. `terms` is the
    catalogue version's deliverable_pricing (read now when not given)."""
    t = terms or deliverable_terms()
    r, m = reserve_rate(), _pc.rate_of(t["margin"])
    price = round(cost_wst / (1.0 - r - m), 2)
    reserve = round(price * r, 2)
    distributable = round(price - cost_wst - reserve, 2)
    return {"price_wst": price, "ruling": t["ruling"], "reserve_rate": r, "platform_margin": m,
            "reserve_rate_source": "the rate a cycle applies by default (EconomicMetabolism.run_cycle's reserve_rate)",
            "cost_wst": round(float(cost_wst), 2), "reserve_wst": reserve, "distributable_profit_wst": distributable,
            "split_of_distributable_wst": {s: round(distributable * float(share), 2) for s, share in waterfall.items()},
            "basis": ("the price is the declared cost divided by one less the reserve rate and the platform margin. The "
                      "entity's waterfall splits the distributable profit the price leaves and does not move the price; "
                      "a cycle whose energy reading raises its reserve does not reprice, since the price reads the "
                      "default rate. Virtual WST; nothing is sold, charged or posted.")}
BASIS = ("A price is recomputed on every read from the inputs named here, and is null while any input is absent - "
         "never a default figure. Virtual WST; nothing is sold, charged or posted.")


class DeclaredCost(BaseModel):
    model_config = {"extra": "forbid"}
    vsb_id: str
    deliverable_id: str
    cost_wst: float = Field(gt=0, le=1e12, allow_inf_nan=False)
    made_of: str                                   # what the cost is made of, in the person's words


def _path():
    from agentic_core.config import data_path
    return data_path(STORE)


def _read() -> Dict[str, List[Dict[str, Any]]]:
    p = _path()
    if not p.exists():
        return {}
    from agentic_core.config import read_json_strict
    try:
        data = read_json_strict(p, dict, expect=dict)
    except Exception as e:                              # noqa: BLE001 - said, never read as "no cost declared"
        raise HTTPException(status_code=503, detail=(
            f"The declared costs could not be read ({type(e).__name__}), so no price is computed and none is declared."))
    return {k: [r for r in v if isinstance(r, dict)] for k, v in (data or {}).items() if isinstance(v, list)}


def _key(vsb_id: str, deliverable_id: str) -> str:
    return f"{vsb_id}/{deliverable_id}"


def _deliverable_of(vsb_id: str, deliverable_id: str, user: Any) -> Dict[str, Any]:
    """The deliverable, when it is this entity's and the caller may read it; otherwise not found."""
    from agentic_core.api import deliverables as _dl
    u = user if isinstance(user, dict) else None
    for d in _dl._load():
        if d.get("id") == deliverable_id and d.get("vsb_id") == vsb_id and __import__("agentic_core.auth.owner_ids", fromlist=["may_reach"]).may_reach(
                u, d, "owner_id", _dl._STORE):                                        # W2707 - by the account id
            return d
    raise HTTPException(status_code=404, detail=f"Deliverable {deliverable_id} is not one of entity {vsb_id}'s.")


def _refuse_if_not_for_sale(deliverable: Dict[str, Any]) -> None:
    """P5.5: a deliverable that names an excluded capability has no price, and the refusal names the ruling."""
    from agentic_core.economy.not_for_sale import named_exclusion
    ex = named_exclusion(deliverable)
    if ex:
        by = ex["named_by"]
        how = (f"its domain is '{by['value']}'" if by["field"] == "domain" else
               f"its content: {by['term']}" if by["field"] == "content" else            # G152: what it holds
               f"its {by['field']} names '{by['term']}'")
        raise HTTPException(status_code=409, detail=(
            f"Not priced: this deliverable names {ex['what']} ({how}), which is not for sale and is not a paid "
            f"tier. The ruling: {ex['ruling']}."))


def price_of(vsb_id: str, deliverable_id: str) -> Dict[str, Any]:
    """The price of one deliverable, recomputed now from its inputs, or null with each absent input named."""
    from agentic_core.api.economy import _resolve_entity_type
    from agentic_core.economy.metabolism import EconomicMetabolism
    #  review 2 of M30: the entity's terms read once, and the price computed under the version the answer names (read
    #  twice, a choice coming into force between the reads priced under one version and named another)
    try:
        said = _pc.terms_of(vsb_id)
    except _pc.CatalogueRefused as e:
        raise HTTPException(status_code=503, detail=e.said() + ". No price is computed and none is declared.")
    terms = deliverable_terms(vsb_id, said["version"])
    entity_type, et_source = _resolve_entity_type(vsb_id, None)
    m = EconomicMetabolism(vsb_id, entity_type)
    history = _read().get(_key(vsb_id, deliverable_id), [])
    cost = history[-1] if history else None
    missing = []
    if cost is None:
        missing.append({"input": "cost", "says": (
            "no cost has been declared for this deliverable (POST /api/v1/economy/deliverable-cost), and a "
            "deliverable whose cost is missing has no price")})
    priced = None if missing else ARITHMETIC(cost["cost_wst"], dict(m.waterfall), terms)
    arithmetic = priced or {"ruling": terms["ruling"], "reserve_rate": reserve_rate(),
                            "platform_margin": _pc.rate_of(terms["margin"]),
                            "basis": "no price until a cost is declared; this is the arithmetic it will be priced by"}
    return {"vsb_id": vsb_id, "deliverable_id": deliverable_id, "price_wst": priced["price_wst"] if priced else None,
            "currency": "WST (virtual)", "arithmetic": arithmetic,
            #  W1782 - the version whose deliverable_pricing this price used, and how the entity's terms are known
            "terms": {"version": said["version"], "digest": said["digest"], "source": said["source"],
                      "says": said["says"]},
            "inputs": {"waterfall": {"proportions": dict(m.waterfall), "source": m.waterfall_source,
                                     "entity_type": entity_type, "entity_type_source": et_source},
                       "cost": cost},
            "missing": missing, "basis": BASIS,
            "computed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}


@router.get("/price")
async def get_price(vsb_id: str, deliverable_id: str, user: dict | None = Depends(get_current_user)):
    from agentic_core.api.economy import _require_economy_access
    _require_economy_access(vsb_id, user)
    _refuse_if_not_for_sale(_deliverable_of(vsb_id, deliverable_id, user))
    return price_of(vsb_id, deliverable_id)


@router.post("/deliverable-cost")
async def declare_cost(req: DeclaredCost, user: dict | None = Depends(get_current_user)):
    """A person declares what one of the entity's deliverables costs it, in WST, and what that cost is made of.
    Refused, with nothing written, when the amount is not above zero, the cost says nothing of what it is made of,
    or the deliverable is not the entity's."""
    from agentic_core.api.economy import _require_economy_access
    _require_economy_access(req.vsb_id, user)
    made_of = str(req.made_of or "").strip()
    if not made_of:
        raise HTTPException(status_code=422, detail="Not declared: a cost says what it is made of.")
    if not math.isfinite(req.cost_wst):
        raise HTTPException(status_code=422, detail="Not declared: the cost is not a finite amount.")
    if round(float(req.cost_wst), 2) <= 0:
        #  review 2 of M38: the cost is kept to the cent; one that rounds to nothing would price the deliverable at nothing
        raise HTTPException(status_code=422, detail="Not declared: the cost rounds to nothing at two decimal places.")
    _refuse_if_not_for_sale(_deliverable_of(req.vsb_id, req.deliverable_id, user))
    deliverable_terms(req.vsb_id)                        # a refused catalogue refuses before anything is written
    entry = {"vsb_id": req.vsb_id, "deliverable_id": req.deliverable_id, "cost_wst": round(float(req.cost_wst), 2),
             "made_of": made_of,
             "declared_by": (user.get("username") if isinstance(user, dict) else None) or "single-user-mode",
             "declared_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    from agentic_core.config import mutate_json

    def _add(existing):
        data = existing if isinstance(existing, dict) else {}
        data.setdefault(_key(req.vsb_id, req.deliverable_id), []).append(entry)
        return data
    _read()                                              # an unreadable store refuses before any write
    mutate_json(_path(), _add, dict)
    return {"declared": True, "cost": entry, "price_now": price_of(req.vsb_id, req.deliverable_id)}


@router.get("/deliverable-cost")
async def get_declared_cost(vsb_id: str, deliverable_id: str, user: dict | None = Depends(get_current_user)):
    from agentic_core.api.economy import _require_economy_access
    _require_economy_access(vsb_id, user)
    _deliverable_of(vsb_id, deliverable_id, user)
    history = _read().get(_key(vsb_id, deliverable_id), [])
    if not history:
        raise HTTPException(status_code=404, detail=(
            f"No cost has been declared for deliverable {deliverable_id}, so it has no price."))
    return {"cost": history[-1], "superseded": history[:-1][::-1], "basis": (
        "the latest declaration is the cost a price reads; earlier ones are kept, newest first")}


@router.get("/not-for-sale")
async def not_for_sale(user: dict | None = Depends(get_current_user)):
    """P5.5: what is not for sale, and not offered as a paid tier, each with its ruling - the register the price reads."""
    from agentic_core.economy.not_for_sale import register
    return register()


# ── W1783 (merged round M30, P5.2): the catalogue for administrators; an owner's choice of terms ──────────────────
pricing_router = APIRouter(prefix="/api/v1/pricing", tags=["pricing"])
#  the holds register's row for the choice routes (docs/HOLDS_REGISTER.json), found there by HOLD_WHAT
HOLD_ID = "H31"
HOLD_WHAT = "an entity owner's recorded choice of price terms, and its export"
HELD = ("Held from the public: an entity owner's choice of price terms is built and ON for the Owner's review accounts "
        "only (its row of the holds register); nothing here is released to the public, and this account is not one of "
        "those. Nothing is charged.")
NOT_OFFERED = ("not offered and not charged: a proposed version is the Owner's hypothesis under test, shown to "
               "administrators only until the retest passes (decision 2 of 2026-11-27); nothing is charged")


class PriceChoice(BaseModel):
    model_config = {"extra": "forbid"}
    vsb_id: str = Field(min_length=1, max_length=120)
    version: str = Field(min_length=1, max_length=80)
    request_id: str = Field(min_length=1, max_length=80)


def _uncharged(**more: Any) -> Dict[str, Any]:
    from agentic_core.economy import quote as _quote
    return {**more, "nothing_is_charged": _quote.NOTHING_CHARGED, "charged_now": False, "this_answer_charges": False,
            "conditions_before_any_charge": _quote.gates_state()}


def _owners_entity(vsb_id: str, user: Any, held: bool = True) -> str:
    """The entity's id when the caller is its owner; otherwise 404 in the words an id naming no entity gets (another
    person's, an administrator's included); then, with sign-in on, the hold: a review account is answered, every other
    account 423. With sign-in off (the Owner's own install) the Owner is answered."""
    from agentic_core import holds
    from agentic_core.api.vsb import entity_for_caller
    from agentic_core.auth.core import auth_enabled
    u = user if isinstance(user, dict) else None
    vid = str(vsb_id)[:120]
    vsb = entity_for_caller(vid, u)
    from agentic_core.auth import owner_ids as _oi2703     # W2703 - the entity's owner, by its account id
    if not isinstance(vsb, dict) or (auth_enabled() and not _oi2703.is_owner(u, vsb)):
        raise HTTPException(status_code=404, detail=f"No entity '{vid[:80]}' is recorded.")
    if held and auth_enabled() and not holds.is_open("H31", u):     # W1784: the usage read asks its own hold
        raise HTTPException(status_code=423, detail=HELD)
    return vid


def _in_force_said_1786(v: Dict[str, Any]) -> str:
    """W1786: how an administrator is shown a version in force: open to new entities or closed to them (and in force
    for those under it), and, for a flat operating fee, that the fee is a hypothesis under test, not offered and not
    charged (decision 2)."""
    shut = v.get("closed_to_new_entities_from")
    said = (f"in force from {v.get('effective_from')}; closed to new entities from {shut}, in force for every entity "
            f"under it" if shut else f"in force from {v.get('effective_from')}, open to new entities")
    if (v.get("operation") or {}).get("mode") == "flat_per_entity":
        said += "; its operating fee is a hypothesis under test: " + NOT_OFFERED
    return said


@pricing_router.get("/catalogue")
async def price_catalogue_view(admin: dict = Depends(require_admin)):
    """Every version with its status and figures, for administrators only (decision 2: the operating price is shown as
    a hypothesis under test, not offered and not charged, to administrators only); another account is refused 403."""
    try:
        cat = _pc.load()
    except _pc.CatalogueRefused as e:
        raise HTTPException(status_code=503, detail=e.said() + ". Nothing is shown and nothing is charged.")
    versions = [{**v, "shown_as": (_in_force_said_1786(v) if v["status"] == "operative" else
                                   "a hypothesis under test: " + NOT_OFFERED if v["status"] == "proposed" else
                                   "held: no figures")} for v in cat["versions"]]
    return _uncharged(versions=versions, unrecorded_reads_as=cat["unrecorded_reads_as"],
                      currency=cat["currency"], not_offered=NOT_OFFERED)


@pricing_router.post("/choice")
async def choose_terms(req: PriceChoice, user: dict | None = Depends(get_current_user)):
    """The entity's owner records a choice of terms (decision 5): in force from the next UTC month; a version not in
    force is refused; a repeated request id adds nothing."""
    from agentic_core.economy import price_choices as _ch
    u = user if isinstance(user, dict) else None
    vid = _owners_entity(req.vsb_id, u)
    by = (u or {}).get("username") or "single-user-mode"
    try:
        res = _ch.record(vid, req.version, req.request_id, by)
    except _ch.ChoiceRefused as e:
        raise HTTPException(status_code=e.status, detail=_uncharged(refused=e.why))
    rec = res["record"]
    return _uncharged(chosen=True, added=res["added"], choice=rec, effective_from=rec["effective_from"],
                      basis=(f"the entity's terms are {rec['version']} from {rec['effective_from']}, the first instant "
                             f"of the next UTC month, and its free months count from that month" if res["added"] else
                             "this request id was recorded already: nothing was added, and the choice is as recorded"))


@pricing_router.get("/choice")
async def chosen_terms(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """The entity's recorded choices (its export) and the terms its prices are read under now."""
    from agentic_core.config import StoreUnavailable
    from agentic_core.economy import price_choices as _ch
    u = user if isinstance(user, dict) else None
    vid = _owners_entity(vsb_id, u)
    try:
        rows = _ch.of_entity(vid)
        now = _pc.terms_of(vid)
        kept = _ch.kept_terms(vid)                       # W1786: the terms kept when it left the roster, if it did
    except (StoreUnavailable, _pc.CatalogueRefused) as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing is shown and nothing is charged.")
    return _uncharged(vsb_id=vid, choices=rows, terms_now=now, terms_kept=kept)


# ── W1784 and W1785 (merged round M34, P5.2 and P3.32): the usage read, the terms on every surface ──────────────────
#  the holds register's row for the round's surfaces (docs/HOLDS_REGISTER.json), found there by HOLD_WHAT_1784; with
#  sign-in on, every account but a review account is answered 423 (the routes are built and held from the public)
HOLD_ID_1784 = "H36"
HOLD_WHAT_1784 = ("the commercial terms stated from the backend: the pricing page and estimator, the entity's terms and "
                  "its month's AI usage against its allowance")
HELD_1784 = ("Held from the public: the pricing page, the estimator and an entity's terms and AI usage are built and ON "
             "for the Owner's review accounts only (their row of the holds register); this account is not one of "
             "those. Nothing is charged.")
HYPOTHETICAL = "HYPOTHETICAL"
WOULD_BILL_SAYS = ("HYPOTHETICAL: what the catalogue's flat operating fee would bill each entity for this UTC month, "
                   "counted by its rules (C8, C9) and multiplied by the catalogue's price; not offered, not charged, "
                   "and no forecast: no later month is projected")
QEP_NAME = "the Quran Education Platform"


def _held_1784(u: Any) -> None:
    from agentic_core import holds
    from agentic_core.auth.core import auth_enabled
    if auth_enabled() and not holds.is_open("H36", u):
        raise HTTPException(status_code=423, detail=HELD_1784)


def _is_admin_1784(u: Any) -> bool:
    from agentic_core.auth.core import auth_enabled
    return (not auth_enabled()) or (isinstance(u, dict) and u.get("role") == "admin")


def _free_always_1784() -> Dict[str, Any]:
    """QEP and every Domain by name, free: the Domains read from the catalogue's expansion of the taxonomy."""
    cat = _pc.load()
    said = "free always: no price, no fee and no allowance counts it"
    return {"qep": {"name": QEP_NAME, "free": True, "said": said},
            "domains": [{"name": d, "free": True, "said": said} for d in cat["expanded"]["domains"]],
            "basis": cat["free_always"]["basis"], "heading": "Free always"}


def _flat_version_1784(cat: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    return next((v for v in cat["versions"] if (v.get("operation") or {}).get("mode") == "flat_per_entity"), None)


def _operating_offer_1784(cat: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """For an administrator only (decision 2): the flat operating offers, each the quote engine's answer, labelled a
    hypothesis under test, not offered and not charged."""
    from agentic_core.economy import quote as _quote
    v = _flat_version_1784(cat)
    if v is None:
        return None
    return {"shown_as": "a hypothesis under test: " + NOT_OFFERED, "version": v["id"], "status": v["status"],
            "offers": [_quote.quote(o["id"], version=v) for o in v["operation"]["offers"]]}


def _means_1784(v: Dict[str, Any], admin: bool) -> List[str]:
    """What a version would mean for an entity under it, in the catalogue's own words; an operating figure only for an
    administrator (the founder is told only that one is shown to administrators)."""
    out: List[str] = []
    g = v.get("generation") or {}
    out.append("generating an entity is free under these terms" if g.get("mode") == "free" else
               "a generation price is set under these terms; nothing is charged until the conditions before any "
               "charge exist")
    f = v.get("entity_fee") or {}
    out.append(f["memo"] + " (virtual WST)" if f.get("mode") == "profit_share_taken_first" else
               "no profit share is taken under these terms")
    op = v.get("operation") or {}
    if op.get("mode") == "flat_per_entity":
        out.append(op["ruling"] if admin else "an operating fee is a hypothesis under test, shown to administrators "
                                              "only; it is not offered and not charged")
    else:
        out.append("no operating fee is set under these terms")
    al = _pc.allowance(v)
    if al:
        #  review 1 of M34: the share and the rate are said unruled wherever they show, and an account is not told them
        #  (with the offer's name they give its price, which is an administrator's only)
        out.append(f"AI work is included up to a monthly limit ({al['share_in_words']} of the monthly offer at "
                   f"{al['usd_per_gbp']} US dollars to the pound: the share {al['share_is']}; the rate "
                   f"{al['usd_per_gbp_is']}); past it, " + al["past_the_limit"] if admin else
                   "AI work is included up to a monthly limit (" + _usage_limit_is() + "); past it, "
                   + al["past_the_limit"])
    return out


def _usage_limit_is() -> str:
    from agentic_core.economy import usage as _usage
    return _usage.LIMIT_IS


@pricing_router.get("/usage/{vsb_id}")
async def entity_usage(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """W1784 (FU-1975, FU-1978): the entity's month's tally of AI work against its allowance, for its owner only (an
    id naming another person's entity, an administrator's included, is answered as one naming none); held from the
    public. The tally unread is said NOT READ, never 0. Nothing is charged."""
    from agentic_core.economy import usage as _usage
    u = user if isinstance(user, dict) else None
    vid = _owners_entity(vsb_id, u, held=False)
    _held_1784(u)
    return _uncharged(**_usage.usage_of(vid, admin=_is_admin_1784(u)))


@pricing_router.get("/terms")
async def pricing_terms(user: dict | None = Depends(get_current_user)):
    """W1785 (FU-1976): the terms from the backend. QEP and every Domain by name, free; the terms of the caller's own
    entities, what each would mean, nothing is charged and the five gates; an administrator also sees the operating
    offer, labelled a hypothesis under test, not offered and not charged (decision 2). Held from the public."""
    from agentic_core.auth.core import auth_enabled
    from agentic_core.economy import living_vsbs as _lv
    u = user if isinstance(user, dict) else None
    _held_1784(u)
    admin = _is_admin_1784(u)
    try:
        cat = _pc.load()
        free = _free_always_1784()
        roster = _lv._load()
    except _pc.CatalogueRefused as e:
        raise HTTPException(status_code=503, detail=e.said() + ". Nothing is shown and nothing is charged.")
    except Exception as e:                                # noqa: BLE001 - said, never guessed
        raise HTTPException(status_code=503, detail=f"The living roster could not be read ({type(e).__name__}). "
                                                    "Nothing is shown and nothing is charged.")
    me = (u or {}).get("username")
    mine = [r for r in roster.values() if isinstance(r, dict)
            and (not auth_enabled() or (me and __import__("agentic_core.auth.owner_ids", fromlist=["is_mine"]).is_mine(
                u, r, "owner")))][:50]                       # W2707 review 1 - the roster's owner by the account id
    entities = []
    for r in mine:
        try:
            t = _pc.terms_of(r)
            v = _pc.version(t["version"])
            entities.append({"vsb_id": r.get("vsb_id"), "name": r.get("name"), "version": t["version"],
                             "source": t["source"], "says": t["says"], "means": _means_1784(v, admin)})
        except _pc.CatalogueRefused as e:
            entities.append({"vsb_id": r.get("vsb_id"), "name": r.get("name"), "version": None,
                             "says": "its terms could not be read: " + "; ".join(e.reasons)[:300], "means": []})
    out = _uncharged(free_always=free, entities=entities,
                     entities_says=("the terms of your own entities, as each is recorded" if entities else
                                    "you have no registered entity, so no terms apply to you yet"),
                     operating_offer=_operating_offer_1784(cat) if admin else None,
                     operating_offer_says=(None if admin else "no operating price is shown to this account: it is a "
                                           "hypothesis under test, shown to administrators only until the retest "
                                           "passes"))
    return out


@pricing_router.get("/estimate")
async def pricing_estimate(commercial: bool = True, distributing: bool = True,
                           user: dict | None = Depends(get_current_user)):
    """W1785 (FU-1976): for a described entity (commercial or not, distributing or not), what would apply to a new
    entity today: the generation quote, the free list, and, for an administrator only, the operating offer labelled a
    hypothesis under test. Held from the public. Nothing is charged."""
    from agentic_core.economy import quote as _quote
    u = user if isinstance(user, dict) else None
    _held_1784(u)
    admin = _is_admin_1784(u)
    nd = not (commercial and distributing)
    try:
        cat = _pc.load()
        v = _pc.operative_for_new_entity()
        gen = _quote.quote("generation", non_distributing=nd)
    except _pc.CatalogueRefused as e:
        raise HTTPException(status_code=503, detail=e.said() + ". Nothing is shown and nothing is charged.")
    return _uncharged(described={"commercial": bool(commercial), "distributing": bool(distributing)},
                      version=v["id"], generation=gen, means=_means_1784(v, admin), free_always=_free_always_1784(),
                      operating_offer=_operating_offer_1784(cat) if admin else None,
                      operating_offer_says=(None if admin else "no operating price is shown to this account: it is a "
                                            "hypothesis under test, shown to administrators only"))


def _anchor_1786(r: Dict[str, Any], t: Dict[str, Any], cat: Dict[str, Any], now: str) -> Dict[str, Any]:
    """W1786: where an entity's free months count from under the flat version: its establishment when it was made under
    it, else the month its owner's choice came into force, with no free months when it was under terms with free
    months before (OQ21, once per entity)."""
    from agentic_core.economy import billing_months as _bm
    from agentic_core.economy import price_choices as _ch
    if t["source"] != "choice":
        return {"anchor": "establishment"}
    choices = _ch.of_entity(str(r.get("vsb_id")))
    #  review 2 of M38: the instant the view's terms were read at (one clock read for the row), not a second read
    now_in = max((c for c in choices if c["effective_from"] <= _pc._instant(now)),
                 key=lambda c: (c["effective_from"], c["at"], choices.index(c)))   # review 1 of M38: recorded order
    bu = r.get("born_under")
    born = (bu.get("version") if isinstance(bu, dict) else None) if "born_under" in r else cat["unrecorded_reads_as"]
    if "born_under" in r and not born:
        raise _bm.NotKnown("the terms it was made under were not recorded at its registration")
    free = {x["id"] for x in cat["versions"] if (x.get("operation") or {}).get("mode") == "flat_per_entity"
            and (x["operation"].get("free_months") or {}).get("following_full_months")}
    given = _bm.free_months_given_before(born, [c for c in choices if c is not now_in and c["effective_from"]
                                                <= now_in["effective_from"]], now_in["effective_from"],
                                         lambda vid: vid in free)
    return {"anchor": "choice", "from_at": now_in["effective_from"], "free_given": given}


WOULD_BILL_PAGE_MAX = 500


@pricing_router.get("/would-bill")
async def would_bill(admin: dict = Depends(require_admin),
                     offset: int = Query(0, ge=0),
                     limit: int = Query(WOULD_BILL_PAGE_MAX, ge=1, le=WOULD_BILL_PAGE_MAX),
                     roster_digest: Optional[str] = Query(None, max_length=64)):
    """W1785 (FU-1976): administrators only. What the catalogue's flat operating fee would bill each entity for this UTC
    month, by its counting rules, every figure HYPOTHETICAL: a count times the catalogue's price, no forecast.

    The would-bill fix: billable_count and would_bill_total_pence count EVERY living entity; only the rows listed
    are paged (offset, limit; at most WOULD_BILL_PAGE_MAX). The answer says whether the list is truncated, how many
    entities there are in all, and the next page's offset and path; no entity is dropped without saying so.

    Review 2 of the would-bill fix: the pages are offsets into the roster as it stands at each request, so a roster that
    changed between two pages shifted them (an entity skipped or listed twice, and totals from another roster). Every
    answer carries roster_digest (the listed order of every entity's id), next_page carries it, and a page asked with a
    digest the roster no longer has is refused (409), never answered from a roster the earlier pages were not. The
    count reads each entity's stores (its terms, its choices, the protected rule): seconds at ten thousand entities, so
    it runs off the event loop and never stalls every other request."""
    import asyncio
    return await asyncio.to_thread(_would_bill_1785, offset, limit, roster_digest)


def _would_bill_1785(offset: int, limit: int, roster_digest: Optional[str]) -> Dict[str, Any]:
    """would_bill's count, off the event loop (review 2 of the would-bill fix)."""
    import hashlib
    from datetime import datetime, timezone
    from agentic_core.economy import billing_months as _bm
    from agentic_core.economy import living_vsbs as _lv
    from agentic_core.economy import quote as _quote
    try:
        cat = _pc.load()
        roster = _lv._load()
    except _pc.CatalogueRefused as e:
        raise HTTPException(status_code=503, detail=e.said() + ". Nothing is shown and nothing is charged.")
    except Exception as e:                                # noqa: BLE001 - said, never guessed
        raise HTTPException(status_code=503, detail=f"The living roster could not be read ({type(e).__name__}).")
    v = _flat_version_1784(cat)
    if v is None:
        raise HTTPException(status_code=404, detail="No version of the catalogue sets an operating fee.")
    price = next(o["price_pence"] for o in v["operation"]["offers"] if o["id"] == "operate_monthly")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows, billable, not_known = [], 0, 0
    every = [r for r in roster.values() if isinstance(r, dict)]
    digest = hashlib.sha256("\n".join(str(r.get("vsb_id")) for r in every).encode("utf-8")).hexdigest()[:32]
    if roster_digest is not None and roster_digest != digest:
        raise HTTPException(status_code=409, detail="The living roster changed since the page this one follows was "
                            "read: its pages no longer line up. Ask again from offset 0; nothing is charged.")
    for i, r in enumerate(every):
        row = {"vsb_id": r.get("vsb_id"), "name": r.get("name"), "label": HYPOTHETICAL}
        shown = offset <= i < offset + limit             # every entity is counted; only the page's rows are listed
        try:
            #  W1786: each entity under the terms it is under now (never moved to v2: decision 5); an entity under
            #  terms with no operating fee would bill nothing, and its row says under which terms
            t = _pc.terms_of(r, now)
            if t["version"] != v["id"]:
                tv = _pc.version(t["version"])
                if (tv.get("operation") or {}).get("mode") != "flat_per_entity":
                    row.update(terms=t["version"], terms_source=t["source"], billable=False, would_bill_pence=0,
                               why=f"under {t['version']} ({t['says']}), which takes no operating fee")
                    if shown:
                        rows.append(row)
                    continue
                raise _bm.NotKnown(f"its terms ({t['version']}) are not the version this view counts")
            f = _quote._facts(r)
            if f.get("non_distributing") is None or f.get("apex") is None:
                raise _bm.NotKnown("its form or whether it is the apex could not be read")
            m = _bm.months(v, established_at=r.get("registered_at"), history=r.get("lifecycle_history") or (),
                           through=now, registered=True, distributing=not f["non_distributing"], apex=f["apex"],
                           **_anchor_1786(r, t, cat, now))[-1]
            row.update(terms=t["version"], terms_source=t["source"], month=m["month"], billable=m["billable"],
                       why=m["why"], would_bill_pence=price if m["billable"] else 0)
            billable += 1 if m["billable"] else 0
        except (_bm.NotKnown, ValueError, TypeError) as e:
            row.update(billable=None, would_bill_pence=None, why=f"not known: {str(e)[:160]}")
            not_known += 1
        except _pc.CatalogueRefused as e:                 # its terms could not be read: never counted on a guess
            row.update(billable=None, would_bill_pence=None, why=f"not known: {'; '.join(e.reasons)[:160]}")
            not_known += 1
        if shown:
            rows.append(row)
    total = len(every)
    end = min(offset + limit, total)
    truncated = offset > 0 or end < total
    next_offset = end if end < total else None
    if truncated:
        listed = f"entities {offset + 1}-{offset + len(rows)}" if rows else f"no entity (offset {offset})"
        page_says = (f"PARTIAL LIST: {listed} of {total} listed; the billable count and total count all {total}"
                     + (f"; the next page is offset={next_offset}" if next_offset is not None else ""))
    else:
        page_says = f"every entity is listed ({total} of {total})"
    return _uncharged(label=HYPOTHETICAL, says=WOULD_BILL_SAYS, version=v["id"], status=v["status"],
                      shown_as="a hypothesis under test: " + NOT_OFFERED,
                      price_pence=price, entities=rows, billable_count=billable,
                      would_bill_total_pence=billable * price,
                      arithmetic=f"HYPOTHETICAL: {billable} billable entities x {price} pence",
                      entities_total=total, entities_listed=len(rows), not_known_count=not_known,
                      truncated=truncated, offset=offset, limit=limit, next_offset=next_offset,
                      next_page=(f"/api/v1/pricing/would-bill?offset={next_offset}&limit={limit}"
                                 f"&roster_digest={digest}" if next_offset is not None else None),
                      roster_digest=digest, page_says=page_says)
