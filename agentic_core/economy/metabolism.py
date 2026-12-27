"""
EconomicMetabolism — the living, biomimetic economic cycle of a VSB.

Value flows through the VSB like a biogeochemical nutrient cycle, mapped onto the
organism's metabolism:

    INTAKE (revenue)          ≈ feeding / photosynthesis  → raises metabolic energy
    HOMEOSTASIS (reserves)    ≈ internal balance kept first (legal/operating)
    CIRCULATION (waterfall)   ≈ cardiovascular distribution to organs:
        owner            ≈ nourishing the sovereign/host
        self_investment  ≈ growth & tissue repair (anabolism)
        capital_fund     ≈ energy storage (fat/glycogen)
        user_projects    ≈ symbiosis / seeding offspring (mutualism, pollination)
        charity          ≈ the nutrient-RETURN loop (decomposition → shared soil)
    ADAPTATION                ≈ homeostatic + evolutionary self-tuning

Runs continuously and adaptively, under governance, integrated with the ATP
metabolic system and the nervous signal bus. Virtual/simulated throughout.
"""
from __future__ import annotations

import json
import logging
import time
from typing import Any, Dict, List, Optional, Tuple

from agentic_core.config import StoreUnavailable, atomic_write_json, data_path, read_json_strict
from .entities import get_template
from .ledger import VirtualLedger
from .charity import CharityIntelligence
from . import price_catalogue as _pc

logger = logging.getLogger(__name__)

# §4/§8/§10 — the Owner can adjust the profit-distribution proportions per VSB (virtual). Overrides persist
# here and are loaded over the entity-template default; they are always bounded by the template's binding
# constraints (a non-distributing form forces owner=0; a capital-preserving form requires capital_fund>0).
_WATERFALL_STAGES = ["owner", "self_investment", "capital_fund", "user_projects", "charity"]
_WATERFALL_OVERRIDES = data_path("economy_waterfall_overrides.json")


def _load_waterfall_overrides() -> Dict[str, Dict[str, float]]:
    """W472 (register FU-051) — whole or StoreUnavailable: one save on an unreadable store used to keep only the new
    override, and a cycle on one silently used the template."""
    return read_json_strict(_WATERFALL_OVERRIDES, dict, expect=dict)


def _save_waterfall_overrides(d: Dict[str, Dict[str, float]]) -> None:
    atomic_write_json(_WATERFALL_OVERRIDES, d)          # W472 — atomic; the route holds the store lock


def validate_waterfall(proportions: Dict[str, Any], template: Dict[str, Any]) -> Tuple[Dict[str, float], List[str]]:
    """Validate + normalise an Owner-proposed waterfall against the entity template's BINDING constraints.
    Returns (normalised_waterfall summing to 1.0, violations). Virtual-only — the Owner sets, the form bounds."""
    violations: List[str] = []
    w: Dict[str, float] = {}
    for s in _WATERFALL_STAGES:
        try:
            w[s] = max(0.0, min(1.0, float(proportions.get(s, 0.0))))
        except (TypeError, ValueError):
            w[s] = 0.0
    total = sum(w.values())
    if total <= 0:
        return dict(template["waterfall"]), ["All proportions are zero — provide a distribution."]
    w = {k: round(v / total, 4) for k, v in w.items()}
    if not template.get("distributes_profit", True) and w["owner"] > 0:
        violations.append("This entity form distributes no owner profit — set the owner share to 0.")
    if template.get("capital_preserved", False) and w["capital_fund"] <= 0:
        violations.append("This entity form preserves capital — the capital_fund share must be greater than 0.")
    return w, violations


#  P3.30 r5 (Owner ruling 2026-10-11) - THE WATERFALL BOUND. "Template-bounded" had two rules (no owner share
#  for a non-distributing form, a capital share above zero for a capital-preserving one), and a Waqf-Ltd
#  Hybrid was accepted with owner 97% and charity 0%. Two more, as the Owner ruled them:
#    * a stage the entity's template funds cannot be set to zero;
#    * a waqf-form entity keeps at least its template's charity share.
#  A SEPARATE FUNCTION, ON PURPOSE. validate_waterfall is also run over every STORED override each time a
#  metabolism is built, and an override that fails it is silently replaced by the template. Putting the new
#  bound there would rewrite, in effect, every waterfall stored before the ruling. The ruling says they are
#  not rewritten: this is called where a NEW waterfall is set (refused) and where one is READ (reported).
WATERFALL_BOUND_RULE = ("a stage the entity's template funds cannot be set to zero, and a waqf-form entity "
                        "keeps at least its template's charity share (Owner ruling 2026-10-11)")
_BOUND_TOLERANCE = 0.00005          # shares are normalised and rounded to four places


def waterfall_bound_violations(waterfall: Dict[str, Any], template: Dict[str, Any],
                               entity_type: str = "") -> List[str]:
    """Every way `waterfall` is outside the Owner's bound for this form; [] when it is inside."""
    from .entities import WAQF_FORMS
    out: List[str] = []
    tw = template.get("waterfall") or {}

    def _f(d: Dict[str, Any], k: str) -> float:
        try:
            return float(d.get(k) or 0.0)
        except (TypeError, ValueError):
            return 0.0
    for s in _WATERFALL_STAGES:
        if _f(tw, s) > 0 and _f(waterfall, s) <= 0:
            out.append(f"The {s} share cannot be zero: this entity's form ({template.get('name')}) funds that "
                       f"stage ({_f(tw, s):.2%} in its template), and a stage the template funds is never set "
                       f"to zero.")
    if entity_type in WAQF_FORMS and _f(waterfall, "charity") < _f(tw, "charity") - _BOUND_TOLERANCE:
        out.append(f"The charity share ({_f(waterfall, 'charity'):.2%}) is below this waqf-form entity's "
                   f"template share ({_f(tw, 'charity'):.2%}), and a waqf-form entity keeps at least its "
                   f"template's charity share.")
    return out

#  W1124 (FU-1057) - P5.16 CLAUSES 3 AND 4. OWNER RULING 2026-10-12: each generated entity pays 25% OF ITS PROFIT
#  for updates and maintenance, TAKEN FIRST. The profit is the cycle's own figure - revenue less declared costs less
#  the prudential reserve, never below zero - the fee is one ledger line the entity's owner can see, and the entity's
#  own split applies to what remains. No profit, no fee; the apex and a non-distributing entity pay none; an
#  unregistered simulation's fee is shown and never posted, as its owner share is (W658). No loss is carried from
#  one cycle to the next (ruling 29.4 item 7), so the fee starts with the first profitable cycle. OWNER RULING
#  2026-11-19 (FU-1057): released for a made-up entity now, ahead of the first walk.
#  W1781 (merged round M26, P5.2) - the rate, the ruling and the memo are the price catalogue's
#  (price_catalogue.json, version v1-ruled-2026: entity_fee), read through its loader at import, never typed here;
#  platform_fee_of reads the entity's version on each call, so its mode (a profit share taken first, or none) decides.
PLATFORM_FEE_RATE = _pc.rate_of(_pc.ruled("entity_fee", "rate"))
PLATFORM_FEE_RULING = _pc.ruled("entity_fee", "ruling")
PLATFORM_FEE_MEMO = _pc.ruled("entity_fee", "memo")


def _generation_credit(terms: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """P5.16 clause 2: the price of generating an entity, once it has been charged, is credited against the
    platform's fees as they fall due, from the first, and carried forward until it is used up, with no conversion
    while money is virtual (OWNER RULING 2026-11-22; W1204, FU-1881): the rule is generation_price.CREDIT_RULE, said
    once. Nothing is charged for generating an entity, so nothing is credited.
    W1782 (merged round M30; review 1 of M26's low item): the price, the rule and its date are read from the entity's
    own catalogue version (`terms`; the version unrecorded records read as when none is given), so the names read at
    import are only the defaults; a version with no generation price credits nothing and says so."""
    try:
        from .generation_price import CREDIT_RULE, CREDIT_RULED_ON, PRICE_GBP, gates_met, gates_said
        conds = gates_met()          # W1824 (M45): the five gates the catalogue quotes, each with its state
        gen = (terms or _pc.terms_for_entity())["generation"]
        if gen["mode"] != "once":
            return {"applied_wst": 0.0, "basis": (
                f"no price for generating an entity is set under this entity's terms (the price catalogue's version "
                f"{(terms or {}).get('id') or 'unrecorded'}), so nothing is credited")}
        PRICE_GBP, CREDIT_RULE, CREDIT_RULED_ON = (_pc.pounds_of(gen["price_pence"]), gen["credit"]["rule"],
                                                   gen["credit"]["ruled_on"])
    except Exception as e:                       # noqa: BLE001 - said, never assumed
        return {"applied_wst": 0.0, "basis": (f"whether the price of generating this entity was charged could not "
                                               f"be read ({type(e).__name__}), so nothing is credited")}
    held = sum(1 for c in conds if c.get("met"))
    return {"applied_wst": 0.0, "basis": (
        f"the price of generating an entity ({PRICE_GBP} pounds, P5.16 clause 2), once it has been charged, is "
        f"{CREDIT_RULE} (ruled by the Owner on {CREDIT_RULED_ON}). It has not been charged: nothing is charged for "
        f"generating an entity until {len(conds)} things exist ({gates_said(conds)}), and {held} of them exist today. "
        f"Nothing is credited")}


def platform_fee_of(vsb_id: str, template: Dict[str, Any], profit: float,
                    terms: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The platform's fee on one cycle's profit, the base the entity's split uses, and whether the fee is posted.
    Never raises: a fact it cannot read is said, and the fee is then shown and NOT posted, so nothing is taken on
    a guess. A fee shown and not posted still comes off the split base, so the split is what it would be.
    W1781: the rate, its words and its ruling are the entity's version of the price catalogue, read on this call; a
    version whose entity_fee mode is none takes nothing, and a refused catalogue computes and posts no fee and
    circulates none of the profit (review 1 of M26): with the rate unread, the share the split would leave is not
    known, so nothing moves on a guess in either direction and the profit stays in the entity's books. run_cycle
    refuses a cycle on a refused catalogue before anything moves (review 2), so this answer is reached only when
    the file is refused during a cycle."""
    profit = round(max(0.0, float(profit)), 2)
    try:
        #  W1782: the version the cycle read for this entity (`terms`), else read now; the same version on one cycle
        terms = terms or _pc.terms_for_entity(vsb_id)
    except _pc.CatalogueRefused as e:
        return {"rate": None, "profit_wst": profit, "fee_wst": 0.0, "split_base_wst": 0.0, "posted": False,
                "exempt": None, "simulated": False, "ruling": None, "credit": _generation_credit(),
                "basis": (f"{e.said()}. So no fee is computed and none is posted on a guess, and none of the "
                          f"{profit:,.2f} WST of profit is circulated this cycle: it stays in the entity's books, "
                          f"since the share the split would apply to cannot be known")}
    fee_terms = terms["entity_fee"]
    rate = _pc.rate_of(fee_terms.get("rate"))
    out: Dict[str, Any] = {"rate": rate, "profit_wst": profit, "fee_wst": 0.0,
                           "split_base_wst": profit, "posted": False, "exempt": None, "simulated": False,
                           "ruling": fee_terms.get("ruling"), "credit": _generation_credit(terms)}
    if fee_terms["mode"] != "profit_share_taken_first":
        out["basis"] = (f"this entity's terms (the price catalogue's version {terms['id']}) take no share of its "
                        f"profit, so no fee is taken or posted, and its split applies to the whole profit")
        return out
    words = fee_terms["share_in_words"]
    if profit < 0.005:
        out["basis"] = ("no profit this cycle, so no fee (P5.16 clause 4). No loss is carried to the next cycle: "
                        f"each cycle's fee is {words} of that cycle's own profit")
        return out
    if not template.get("distributes_profit", True):
        out["exempt"] = "non_distributing"
        out["basis"] = (f"this entity's form ({template.get('name')}) distributes no profit, and a non-distributing "
                        f"entity pays no fee (P5.16 clause 4); its split applies to the whole profit")
        return out
    try:
        from .turnover import _apex_ids, protected_rule
        apex, apex_err = str(vsb_id) in _apex_ids(protected_rule()), None
    except Exception as e:                       # noqa: BLE001 - said below; the fee is then not posted
        apex, apex_err = None, e
    if apex:
        out["exempt"] = "apex"
        out["basis"] = ("this is the apex, which pays no fee (P5.16 clause 4); its split applies to the whole "
                        "profit")
        return out
    fee = round(profit * rate, 2)
    out["fee_wst"], out["split_base_wst"] = fee, round(profit - fee, 2)
    if apex is None:
        out["basis"] = (f"the Owner's protected-entities rule could not be read ({type(apex_err).__name__}), so "
                        f"whether this is the apex, which pays none, is not known: the fee of {fee:,.2f} WST is shown and NOT "
                        f"posted, and the split applies to the {out['split_base_wst']:,.2f} WST that remains")
        return out
    try:
        from .living_vsbs import is_registered
        registered = is_registered(vsb_id)
    except Exception as e:                       # noqa: BLE001 - said; the fee is then not posted
        out["basis"] = (f"whether this is a registered entity could not be read ({type(e).__name__}), so the fee "
                        f"of {fee:,.2f} WST is shown and NOT posted, and the split applies to the {out['split_base_wst']:,.2f} WST "
                        f"that remains")
        return out
    if not registered:
        out["simulated"] = True
        out["basis"] = (f"this scope is not a registered entity, so this cycle is a simulation: its fee of {fee:,.2f} WST "
                        f"is shown and never posted (P5.16 clause 4), and the split applies to the "
                        f"{out['split_base_wst']:,.2f} WST that remains, as it would for a registered entity")
        return out
    out["posted"] = True
    out["basis"] = (f"{words} of this cycle's profit ({profit:,.2f} WST) is {fee:,.2f} WST, taken first and posted as one line in "
                    f"this entity's books; the entity's own split applies to the {out['split_base_wst']:,.2f} WST that "
                    f"remains; virtual WST")
    return out


_CYCLE_ROLE = {
    "owner": "nourishing the sovereign (host)",
    "self_investment": "growth & tissue repair (anabolism)",
    "capital_fund": "energy storage (fat/glycogen)",
    "user_projects": "symbiosis — seeding offspring ventures",
    "charity": "nutrient-return loop — giving back to the shared ecosystem",
}


def revenue_entered_as(typed: float, origin: Any, returns: float, transfers: float) -> Dict[str, float]:
    """W881 (FU-1010) - WHAT ONE CYCLE'S INTAKE WAS MADE OF. `origin` is the caller's statement of where the revenue
    it supplied entered (the heartbeat names the recorded events it consumed, by their source); without one, the
    revenue is a number the caller typed at the cycle. What the cycle drained itself is added by name. A statement
    that claims more than the caller supplied is not used, and one that claims less leaves the rest not stated."""
    out: Dict[str, float] = {}
    stated: Dict[str, float] = {}
    if isinstance(origin, dict) and origin:
        for k, v in origin.items():
            try:
                amt = round(float(v), 2)
            except (TypeError, ValueError):
                continue
            if amt >= 0.005:
                stated[str(k)] = round(stated.get(str(k), 0.0) + amt, 2)
    total = round(sum(stated.values()), 2)
    if stated and total <= typed + 0.005:
        out.update(stated)
        if typed - total >= 0.005:
            out["not_stated"] = round(typed - total, 2)
    elif stated:
        out["not_stated"] = round(typed, 2)
    elif typed >= 0.005:
        out["typed_at_cycle"] = round(typed, 2)
    if returns >= 0.005:
        out["venture_returns"] = round(returns, 2)
    if transfers >= 0.005:
        out["transfers_received"] = round(transfers, 2)
    return out


class EconomicMetabolism:
    def __init__(self, vsb_id: str, entity_type: str = "waqf_ltd_hybrid", owner: str | None = None):
        self.vsb_id = vsb_id
        #  W813 (FU-887) - a cycle built naming no owner carries the configured single-user owner, not a name in
        #  the code. What was NAMED is kept apart and is what the owner account is offered: it resolves its own
        #  owner when first opened (the living registry's for a registered entity, else this, else the configured)
        self.owner_named = owner or None
        if not owner:
            from agentic_core.config import single_user_owner as _suo813
            owner = _suo813()["owner_id"]
        self.owner = owner
        self.template = get_template(entity_type)
        self.entity_type = entity_type
        self.waterfall = dict(self.template["waterfall"])
        # §4/§8/§10 — apply any Owner-set override (re-normalised; bounded by the template) over the default.
        self.waterfall_source = "entity_template"
        self.overrides_error: Optional[str] = None
        try:
            _ov = _load_waterfall_overrides().get(vsb_id)
        except StoreUnavailable as e:
            # W472 (FU-051) — the Owner's overrides cannot be known: the template applies and the cycle SAYS so
            _ov, self.overrides_error, self.waterfall_source = None, str(e), "overrides_unavailable"
        if _ov:
            merged = {s: float(_ov.get(s, self.waterfall.get(s, 0.0))) for s in _WATERFALL_STAGES}
            # W472 (refutation) — a STORED override is re-validated against the form every time it is applied: one
            # saved while the roster could not be read was bound to the caller's claim, not the entity's form
            _bounded, _violations = validate_waterfall(merged, self.template)
            if _violations:
                self.waterfall_source = "entity_template (stored override violates the form; ignored)"
                self.override_violations = _violations
            else:
                self.waterfall = _bounded
                self.waterfall_source = "owner_override"
        self.ledger = VirtualLedger(vsb_id)
        self.charity = CharityIntelligence()

    # ── the living cycle ──────────────────────────────────────────────────────
    def run_cycle(self, revenue: float, costs: float = 0.0, reserve_rate: float = 0.20,
                  max_returns_wst: Optional[float] = None,
                  max_transfers_wst: Optional[float] = None,
                  progress: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """One metabolic cycle: intake → homeostasis → circulation → giving-back → adaptation.

        W463 — `max_returns_wst` / `max_transfers_wst` cap what this cycle drains from the pending
        queues: the governed paths pass what the §3 materiality gate MEASURED, so a receipt that lands
        between the gate and this cycle waits for the next one (it used to be drained and distributed
        without the Change Control hold its size required). None = drain everything (ungoverned use)."""
        revenue = max(0.0, float(revenue))
        _typed881 = revenue          # W881 (FU-1010) - what the caller supplied, before this cycle drains anything
        costs = max(0.0, float(costs))

        # W468 (register FU-041) — a ledger that cannot be read whole is refused BEFORE anything is drained from the
        # return and receipt queues (its first write would be refused anyway, and the drained intake only given back)
        self.ledger.check_readable()
        # W1781 (review 2 of M26) - the entity's terms are read BEFORE anything is drained or posted. A refused price
        # catalogue refuses the cycle (CatalogueRefused, which the route answers 503): nothing is drained, posted or
        # circulated, and the intake and queues wait for a cycle that can read its terms. A cycle that posted its
        # intake and then held the profit back kept that cycle's share from every stage for good, since no profit
        # is carried to a later cycle and nothing recorded what was held.
        #  W1782 (merged round M30): the terms are read once here and carried to the fee and its posting, so the
        #  posting names the version it was taken under and its memo is that version's own (review 1 of M26)
        _terms1782 = _pc.terms_of(self.vsb_id)
        _version1782 = _pc.version(_terms1782["version"])

        # §6 — venture RETURNS RECYCLE into the waterfall: queued returns on this VSB's portfolio
        # are consumed here as intake revenue, so they genuinely enter this cycle's distribution.
        returns_recycled = 0.0
        venture_store_note: Optional[str] = None
        try:
            from .ventures import consume_pending_returns
            returns_recycled = consume_pending_returns(self.vsb_id, max_amount=max_returns_wst)
            if returns_recycled > 0:
                revenue = round(revenue + returns_recycled, 2)
        except StoreUnavailable as e:
            # W472 (refutation) — the portfolio could not be read whole: no returns entered, and the report says so
            returns_recycled, venture_store_note = 0.0, f"venture returns not consumed: {e}"
        except Exception as e:
            # W505 (FU-040) — NOT SILENT. This was a bare `except Exception: returns_recycled = 0.0`, so any
            # failure other than an unreadable store reported 0.0 recycled — indistinguishable from a portfolio
            # that simply had no returns — and the cycle then ran its whole waterfall on revenue that should
            # have been higher. Its neighbour (the inter-VSB receipts intake, W465) already reports and logs;
            # this now matches it.
            returns_recycled = 0.0
            venture_store_note = (f"venture returns not consumed ({type(e).__name__}: {str(e)[:160]}); this "
                                  f"cycle ran WITHOUT them, so its revenue is lower than the portfolio's "
                                  f"pending returns would have made it. Nothing was consumed, so they are "
                                  f"still pending for the next cycle.")
            logger.warning("venture returns intake FAILED for %s: %s — the cycle ran without them",
                           self.vsb_id, f"{type(e).__name__}: {e}")

        # federation — inter-VSB RECEIPTS enter this cycle's waterfall the same way (W262).
        transfers_received = 0.0
        receipts_error = None
        try:
            from .transfers import consume_pending_transfers
            transfers_received = consume_pending_transfers(self.vsb_id, max_amount=max_transfers_wst)
            if transfers_received > 0:
                revenue = round(revenue + transfers_received, 2)
        except Exception as _rx_err:
            # W465 — the receipts stay queued (nothing was taken); the report says why none entered this cycle
            transfers_received = 0.0
            receipts_error = f"{type(_rx_err).__name__}: {str(_rx_err)[:160]}"
            logger.warning("cycle for %s took no inter-VSB receipts: %s", self.vsb_id, receipts_error)

        # §8→§12 ECONOMIC SURVIVAL INSTINCT — when the LIVING ORGANISM's metabolic energy is depleted, the
        # economic organism conserves more (raises reserves), mirroring the §8 homeostatic survival instinct.
        # W506 (P2.7(4), FU-265c) — THE RESERVE IS NO LONGER DECIDED ON THIS TERM, and that is a
        # deliberate behaviour change. The term is an ATPSimulator whose production exceeds its consumption
        # (computed in biobus.atp_depletion_state; its 0.5 floor never binds), so `metabolic_energy < 0.3`
        # can never be true and energy_state could only ever read
        # "healthy" — yet every VSB cycle recorded a reserve rate as though a living organism's energy
        # had been consulted, in the economy that writes the virtual ledger. A reserve decided on a
        # simulator is not a decision.
        #
        # THREE states so the record says which happened: adjusted (the term fell, once it can),
        # not_adjusted_term_unmeasured (today's answer), or unavailable (it could not be read at all).
        # The §8→§12 survival instinct returns the moment the term can actually fall — see P2.7(4).
        metabolic_energy = self._atp_ratio(self.owner, self.vsb_id)   # W1765 - this entity's own chain, as ruled
        effective_reserve = float(reserve_rate)
        #  W901 (FU-1112, S18.1) - MEASURED while the work budget is switched on: the term is then the budget's
        #  remaining share (W900), seconds actually spent, so the reserve raise below can be reached. Off, it is
        #  the simulator, as W494 measured, and the reserve is not adjusted for it
        from agentic_core.molecular import work_budget as _wb901
        _energy901 = _wb901.energy(self.owner, self.vsb_id)     # W1765 - whose figure: this entity's chain, as ruled
        _atp_measured = bool(_energy901["acts"])
        if metabolic_energy is None:
            energy_state = "unavailable (the organism's metabolic term could not be read)"
        elif not _atp_measured:
            #  W742 - the reason is COMPUTED. This named the simulator's floor as the mechanism, and that
            #  floor never binds (W506): production exceeds consumption. The page prints this sentence.
            try:
                from agentic_core.organism.biobus import atp_depletion_state as _atp_dep
                _why_inert = _atp_dep()["basis"]
            except Exception as _e:                    # noqa: BLE001 - said, never substituted
                _why_inert = f"(why it cannot fall could not be computed: {_e.__class__.__name__})"
            energy_state = ("not_adjusted_term_unmeasured — the reserve was NOT adjusted: the metabolic "
                            "term is a simulator, so it carries no evidence about this entity's energy. "
                            + _why_inert)
        elif metabolic_energy < 0.3:
            effective_reserve = round(min(0.6, reserve_rate + 0.15), 3)
            energy_state = "conserving (low organism energy)"
        else:
            energy_state = "healthy"
        #  G57 (Q01: W1960; P6.14 clause 3) - the regulation: off by default (WORKSTATION_REGULATION), the rate as given;
        #  on, the circadian map and the enforced water setpoint add to the reserve, each step recorded (regulation.py)
        from agentic_core import regulation as _reg57
        effective_reserve, _regulation57 = _reg57.reserve(self.vsb_id, effective_reserve, self.owner)

        if progress is not None:
            progress["returns_drained_wst"], progress["receipts_drained_wst"] = returns_recycled, transfers_received

        # 1. Intake
        # W467 (register FU-044) — the first write is ONE atomic save: when it raises, nothing was written, so the returns
        # and receipts this cycle drained go back to their queues (they used to vanish, posted nowhere). W467 (FU-022):
        # the caller learns whether the ledger was written (`progress`), so a cycle that wrote nothing can give back the
        # events it consumed, and the released action counts as run only once it has written.
        _entered881 = revenue_entered_as(_typed881, (progress or {}).get("revenue_origin"),
                                         returns_recycled, transfers_received)
        try:
            self.ledger.record("revenue", revenue, memo="cycle intake (revenue)",
                               source="cycle_intake",
                               ref=(progress or {}).get("cycle_token"),
                               entered_as=_entered881)
        except BaseException:
            given = self._give_back_drained(returns_recycled, transfers_received)
            if progress is not None:
                progress["intake_given_back"] = given
            raise
        if progress is not None:
            progress["ledger_written"] = True
            hook = progress.get("on_ledger_written")
            if callable(hook):
                try:
                    hook()
                except Exception as _hook_err:
                    logger.warning("cycle for %s: the first-write hook raised: %s", self.vsb_id, _hook_err)

        # 2. Homeostasis — reserves first (legal/operating + prudential; energy-adjusted §8→§12)
        # W475 (ledger v4 R6.1) — declared costs are an EXPENSE (Dr operating_costs / Cr cash), never a reserve:
        # the P&L used to show no cost and the balance sheet a reserve that included spent money.
        if costs > 0:
            self.ledger.record("costs", costs, memo="declared operating costs",
                               source="cycle_costs")
        reserves = round(revenue * effective_reserve, 2)
        self.ledger.record("reserves", reserves, memo="homeostasis (prudential reserve)",
                           source="cycle_reserve")

        # 3. Distributable profit — what remains after costs and the reserve (the same total as before)
        distributable = round(max(0.0, revenue - costs - reserves), 2)

        # 3b. W1124 (FU-1057) - P5.16 clauses 3 and 4: the platform's fee, a quarter of the profit, TAKEN FIRST, as
        #     one line in the entity's books; the entity's own split applies to what remains (platform_fee_of)
        platform_fee = platform_fee_of(self.vsb_id, self.template, distributable, terms=_version1782)
        if platform_fee["posted"]:
            #  W1782 - the posting carries its terms {version, digest}; postings made before carry none and are
            #  left as they are (read as UNRECORDED, read as v1-ruled-2026)
            self.ledger.record("platform_fee", platform_fee["fee_wst"], memo=_version1782["entity_fee"]["memo"],
                               source="cycle_platform_fee",
                               terms={"version": _terms1782["version"], "digest": _terms1782["digest"]})
        split_base = platform_fee["split_base_wst"]

        # 4. Circulation — the waterfall, over what the fee leaves
        splits: Dict[str, float] = {}
        for stage, frac in self.waterfall.items():
            splits[stage] = round(split_base * frac, 2)
        #  W1124 - the stages and the fee sum to the profit TO THE CENT: the waterfall is normalised to one, so what
        #  is left is rounding, and it goes to the largest stage (the first of equals)
        _rem1124 = round(split_base - sum(splits.values()), 2)
        if splits and abs(_rem1124) >= 0.005 and abs(sum(self.waterfall.values()) - 1.0) <= 0.001:
            _big1124 = max(splits, key=lambda s: float(self.waterfall.get(s) or 0.0))
            splits[_big1124] = round(splits[_big1124] + _rem1124, 2)
        _owner_posting = None                    # G193 (FU-3554) - the posting the Owner's share is the other side of
        for stage, amount in splits.items():
            if amount > 0:
                self.ledger.record(stage, amount, memo=f"circulation → {_CYCLE_ROLE.get(stage, stage)}",
                                   source="cycle_distribution")
                if stage == "owner":
                    _owner_posting = getattr(self.ledger, "last_posting_id", None)

        # 4b. §7 — the Owner's share accrues to the Owner-Payments ledger (virtual WST; real rails gated).
        # W465 (FU-016) — a failed accrual used to vanish (`except: pass`) while the ledger above already showed
        # the owner stage as distributed; it is now said in the report and on the UEG.
        owner_accrual: Dict[str, Any] = {"accrued": False, "amount_wst": splits.get("owner", 0.0)}
        # W505 (FU-036) — REPAIR FIRST. A cycle whose accrual failed left the Owner permanently short: the
        # entity's ledger showed the owner stage distributed and the owner-payments store never received it,
        # and nothing re-applied the difference. Every cycle now applies what earlier cycles could not, before
        # accruing its own share, so a working cycle repairs a broken one.
        try:
            from .owner_payments import reconcile_missed as _reconcile_owner
            _rec = _reconcile_owner(self.vsb_id)
            if _rec.get("applied") or _rec.get("already_applied") or _rec.get("still_pending"):
                owner_accrual["reconciled_missed"] = _rec
        except Exception as _rec_err:
            owner_accrual["reconcile_failed"] = f"{type(_rec_err).__name__}: {str(_rec_err)[:160]}"
        if splits.get("owner", 0.0) > 0:
            try:
                from .owner_payments import accrue as _accrue_owner
                #  W658 - accrue() decides the mark itself (one floor for both of its callers); the cycle reads
                #  it back from the ENTRY just written, so its own answer says what was recorded, not a second
                #  opinion formed here
                _acct658 = _accrue_owner(self.vsb_id, splits["owner"], self.owner_named,
                                         memo="cycle owner share (§4 waterfall)", posting_id=_owner_posting)
                owner_accrual["accrued"] = True
                _last658 = ((_acct658 or {}).get("entries") or [{}])[-1] if isinstance(_acct658, dict) else {}
                if _last658.get("simulated"):
                    owner_accrual["simulated"] = True
            except Exception as _acc_err:
                owner_accrual["error"] = f"{type(_acc_err).__name__}: {str(_acc_err)[:160]}"
                # W505 (FU-036) — a DURABLE CLAIM on the amount, so the next cycle or heartbeat can apply it.
                # Saying so (W465) was the right first step; it left the Owner short for ever.
                try:
                    from .owner_payments import record_missed as _park_owner
                    _parked = _park_owner(self.vsb_id, splits["owner"], self.owner_named,
                                          "cycle owner share (§4 waterfall)", owner_accrual["error"],
                                          posting_id=_owner_posting)
                    if isinstance(_parked, dict) and _parked.get("parked") is False:
                        owner_accrual["recoverable"] = False
                        owner_accrual["not_recoverable_because"] = _parked.get("why")
                    else:
                        owner_accrual["recoverable"] = True
                        owner_accrual["pending_accrual_id"] = (_parked or {}).get("id")
                except Exception as _park_err:
                    owner_accrual["recoverable"] = False
                    owner_accrual["not_recoverable_because"] = f"{type(_park_err).__name__}: {_park_err}"
                try:
                    from agentic_core.gaas.v5 import UEGLogger
                    UEGLogger().log({"type": "economy.owner_accrual_failed", "vsb_id": self.vsb_id,
                                     "amount_wst": splits["owner"], "error": owner_accrual["error"],
                                     "note": "the cycle distributed the owner stage but the owner-payments store "
                                             "did not record it; the Owner's balance is short by this amount",
                                     "disclaimer": "Virtual/simulated WST — no real funds moved."})
                    owner_accrual["ueg_logged"] = True
                    logger.warning("owner accrual NOT recorded for %s (%s WST): %s", self.vsb_id, splits["owner"],
                                   owner_accrual["error"])
                except Exception as _ueg_err:
                    owner_accrual["ueg_logged"] = False
                    # the page sends the Owner to the server log for this case: the record must be here
                    logger.error("owner accrual NOT recorded and NOT on the UEG for %s (%s WST): accrual error %s; "
                                 "UEG error %s", self.vsb_id, splits["owner"], owner_accrual["error"],
                                 f"{type(_ueg_err).__name__}: {str(_ueg_err)[:160]}")
        else:
            owner_accrual["note"] = "no owner share this cycle"

        # 4c. §12 (W294) — the capital_fund stage COMPOUNDS into the shared Capital Fund
        #     (energy storage genuinely STORES — previously only a ledger row; the endowment loop
        #     was three disconnected WST pools). Attributed + UEG-logged; best-effort.
        capital_contribution = None
        try:
            if splits.get("capital_fund", 0.0) > 0:
                from agentic_core.api.capital_fund import contribute_from_cycle
                capital_contribution = contribute_from_cycle(self.vsb_id, splits["capital_fund"])
                #  G56 review 2 (W1921, P6.11 clause 4) - AN ENTITY OF QEP'S FORM NEVER JOINS THE SHARED FUND
                #  (capital_fund.never_joins), so its capital_fund stage is not a distribution to the fund: the share
                #  was posted above as one (Dr distribution_capital_fund / Cr cash) and then left the books for nowhere.
                #  It is kept in the entity as its own endowment reserve (A.8: the endowment's retained share), in the
                #  same cycle, and the answer says so.
                from agentic_core.api.capital_fund import never_joins as _nj
                if isinstance(capital_contribution, dict) and capital_contribution.get("contributed") is False \
                        and _nj(self.vsb_id):
                    _kept = round(float(splits["capital_fund"]), 2)
                    self.ledger.post("reserve_fund", "distribution_capital_fund", _kept,
                                     memo="kept as the entity's own endowment reserve: an entity of QEP's form "
                                          "never pays into the shared Capital Fund (G56)",
                                     source="cycle_capital_kept")
                    capital_contribution["kept_in_entity_wst"] = _kept
                    capital_contribution["kept_as"] = "reserve_fund (the entity's own endowment reserve)"
        except Exception as _cf_err:
            #  W814 (FU-877) - a contribution that could not be written is said, in the shape a refused one has; it
            #  read as None, the same as a cycle with no capital-fund share at all
            capital_contribution = {"vsb_id": self.vsb_id, "contributed": False,
                                    "amount_wst": round(float(splits.get("capital_fund", 0.0) or 0.0), 2),
                                    "reason": (f"the capital fund could not be written ({type(_cf_err).__name__}: "
                                               f"{str(_cf_err)[:240]})")}

        # 5. Giving-back — intelligent charity allocation (nutrient-return loop)
        charity_alloc = self.charity.allocate(splits.get("charity", 0.0)) if splits.get("charity", 0.0) > 0 else None

        # 5b. §6 — user-project investment: competitively allocate the user_projects stage to top ventures and
        #     track them as portfolio positions (seeding offspring; returns recycle into the waterfall). Virtual.
        ventures_alloc = None
        try:
            if splits.get("user_projects", 0.0) > 0:
                from .ventures import (VentureIntelligence, candidates_cut, cycle_reader, record_positions,
                                       real_candidates)
                # §6 — competitively select from the platform's REAL projects + living VSB offspring
                # (deterministic metrics from live state); the curated demo set only when the
                # platform is empty (honestly flagged via using_demo_candidates).
                #  W1695 (FU-1992) - READ THROUGH THE ENTITY'S OWNER, on every path that runs a cycle (the route and
                #  the heartbeat's rotation both come here). With no user this was the federation view, which with
                #  sign-in on scored every person's projects and entities, named them in this answer and recorded
                #  them in this entity's portfolio. The split, the platform fee and the Capital Fund's posting are
                #  made above, before this stage, and read no candidate, so none of them moves.
                #  W1704 - and the owner's view is read BEFORE the cut, so other people's records no longer
                #  crowd the owner's own out of the first 40; the cut says how many it left out (sign-in on only)
                _reader1695, _read_as1695 = cycle_reader(self.vsb_id)
                _cut1704: Dict[str, Any] = {}
                cands = real_candidates(exclude_vsb=self.vsb_id, user=_reader1695, cut=_cut1704)
                ventures_alloc = VentureIntelligence(cands or None).allocate(splits["user_projects"])
                if _read_as1695:                       # sign-in on: whose view was read, said without anyone's name
                    ventures_alloc["candidates_read_as"] = _read_as1695
                    ventures_alloc["candidates_cut"] = candidates_cut(_cut1704)      # W1704 - counts, no names
                record_positions(self.vsb_id, ventures_alloc)
                #  W623 (FU-539, M1 v9 R6.0) — THE FUNDING STATE IS READ BACK, NOT ASSUMED. allocate() is written
                #  before anything is funded and stamps every position "recorded_unfunded"; record_positions then
                #  credits the live investees, and the cycle returned the stamp - telling the reader the investees
                #  were NOT credited when every one was. The state now comes from this round's own outcome.
                try:
                    from agentic_core.economy.ventures import _load_portfolio as _lp623
                    _last = ((_lp623().get(self.vsb_id) or {}).get("last_funding") or {})
                    _fund = {f.get("id"): f for f in (_last.get("funded") or [])}
                    _unf = {u.get("id"): u for u in (_last.get("unfunded") or [])}
                    for _pos in (ventures_alloc.get("positions") or []):
                        _pid = str(_pos.get("id") or "")
                        if _pid in _fund:
                            _pos.update(funding_state="funded", funding_basis=(
                                f"{_fund[_pid].get('amount_wst')} WST credited to the investee's intake this cycle"))
                        elif _pid in _unf:
                            _pos.update(funding_state="recorded_unfunded",
                                        funding_basis=str(_unf[_pid].get("why") or "not credited"))
                    _n = len(ventures_alloc.get("positions") or [])
                    _nf = sum(1 for p in (ventures_alloc.get("positions") or []) if p.get("funding_state") == "funded")
                    if _last:
                        ventures_alloc["funding_state"] = ("funded" if _n and _nf == _n else
                                                           "partly_funded" if _nf else "recorded_unfunded")
                        ventures_alloc["funding_basis"] = (f"{_nf} of {_n} position(s) were credited to their investee "
                                                           f"this cycle; each position states its own reason")
                except Exception as _ve:                     # noqa: BLE001 - the stamp is then explicitly stale
                    ventures_alloc["funding_basis"] = (f"the funding outcome could not be read back "
                                                       f"({type(_ve).__name__}), so this state is the pre-funding stamp")
        except StoreUnavailable as e:
            # W472 (refutation) — the stage was distributed; the positions were NOT recorded, and the report says so
            ventures_alloc = {"positions_recorded": False, "reason": str(e), "allocation": ventures_alloc}
            venture_store_note = (venture_store_note + "; " if venture_store_note else "") + f"positions not recorded: {e}"
        except Exception:
            ventures_alloc = None

        # 6. Biomimetic links — nervous signal (metabolic energy already read above for the §8→§12 coupling)
        self._fire_signal(revenue, distributable)

        report = {
            "vsb_id": self.vsb_id,
            "entity_type": self.entity_type,
            "entity_name": self.template["name"],
            "cycle_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "intake_revenue": revenue,
            "venture_returns_recycled_wst": returns_recycled,   # §6 — returns that re-entered this waterfall
            "inter_vsb_received_wst": transfers_received,       # federation — receipts from other VSBs (W262)
            "revenue_entered_as": _entered881,                  # W881 (FU-1010) - what this intake was made of
            **({"inter_vsb_receipts_error": receipts_error} if receipts_error else {}),   # W465 — none taken, and why
            "homeostasis_reserves": reserves,
            "operating_costs": costs,                  # W475 — posted as an expense, not inside the reserve
            "reserve_rate_applied": effective_reserve,   # §8→§12: energy-adjusted (conserves more when low)
            "energy_state": energy_state,
            "regulation": _regulation57,              # G57 (P6.14 clause 3): off, the rate as given, and said so
            "distributable_profit": distributable,
            #  W1124 (FU-1057) - P5.16 clauses 3 and 4: the platform's fee, taken first, and the base the split used
            "platform_fee": platform_fee,
            "split_base_wst": split_base,
            #  W672 (ledger v16 R6.8) - `distributable_profit` is floored at zero, so a cycle that spent more
            #  than it took in read the same as one that broke even. The signed result and the two shortfalls
            #  are added beside it; the reserve rule itself is unchanged (whether a reserve should be set
            #  aside at all on a loss is the Owner's decision).
            "cycle_result_wst": round(revenue - costs - reserves, 2),
            "operating_loss_wst": round(max(0.0, costs - revenue), 2),
            "shortfall_after_reserve_wst": round(max(0.0, costs + reserves - revenue), 2),
            "cycle_result_basis": (
                (f"LOSS: costs ({costs}) exceeded intake ({revenue}) by {round(costs - revenue, 2)}. A reserve of "
                 f"{reserves} was still posted (intake x {effective_reserve}), so costs and reserve together "
                 f"exceeded intake by {round(costs + reserves - revenue, 2)}. Nothing was distributable.")
                if costs > revenue else
                (f"intake {revenue} less costs {costs} left {round(revenue - costs, 2)}, and the reserve posted "
                 f"({reserves}) exceeded that by {round(costs + reserves - revenue, 2)}. Nothing was distributable.")
                if costs + reserves > revenue else
                (f"intake {revenue} less costs {costs} less reserve {reserves} = "
                 f"{round(revenue - costs - reserves, 2)} distributable")),
            "circulation": {k: {"amount_wst": v, "role": _CYCLE_ROLE.get(k, k)} for k, v in splits.items()},
            "capital_fund_contribution": capital_contribution,   # §12 (W294) — compounded into the pool
            "owner_accrual": owner_accrual,                      # §7 (W465) — whether the owner share was recorded
            "giving_back": charity_alloc,
            "venture_investment": ventures_alloc,
            "venture_store_note": venture_store_note,          # W472 — an unreadable portfolio is said, not silent
            "metabolic_energy": metabolic_energy,
            #  W901 (FU-1112) - the basis the economy page reads (typed since W617): set only when the term is
            #  measured, so the page's 'simulated, not measured' label stays true while the budget is off
            "metabolic_energy_basis": _energy901["basis"] if _atp_measured else None,
            #  W1765 (OWNER RULING 2026-11-22) - whose figure it is, as the work budget says it, on or off
            "metabolic_energy_scope": _energy901.get("scope"),
            "metabolic_energy_scope_said": _energy901.get("scope_said"),
            "capital_preserved": self.template["capital_preserved"],
            #  W672 (ledger v16 R6.8) - the flag is a property of the entity FORM and was read as a result
            "capital_preserved_basis": (
                ("an entity-FORM flag: this form's waterfall must keep a capital_fund share above zero. It is a "
                 "rule on the proportions" if self.template["capital_preserved"] else
                 "an entity-FORM flag, and this form does not carry it: no rule on the capital_fund share applies")
                + ". It is not a statement about what this cycle did to capital - see cycle_result_wst."),
            "biogeochemical_model": "nutrient cycle: intake → homeostasis → circulation → return → storage → growth",
            "disclaimer": "Virtual/simulated WST — no real funds moved.",
        }
        return report

    # ── adaptation (self-improvement; called by the Sovereign Evolution Office) ─
    def tune(self, adjustments: Dict[str, float]) -> Dict[str, Any]:
        """Adapt the waterfall within bounds, then re-normalise. Owner-bounded self-improvement."""
        for stage, frac in adjustments.items():
            if stage in self.waterfall:
                self.waterfall[stage] = max(0.0, min(1.0, float(frac)))
        total = sum(self.waterfall.values()) or 1.0
        self.waterfall = {k: round(v / total, 4) for k, v in self.waterfall.items()}
        return {"waterfall": self.waterfall, "status": "adapted"}

    def status(self) -> Dict[str, Any]:
        return {
            "vsb_id": self.vsb_id,
            "owner": self.owner,
            "entity_type": self.entity_type,
            "entity_name": self.template["name"],
            "waterfall": self.waterfall,
            # W472 (FU-051) — where the proportions came from; an override store that could not be read whole is SAID
            "waterfall_source": self.waterfall_source,
            "overrides_error": self.overrides_error,
            "capital_preserved": self.template["capital_preserved"],
            "metabolic_energy": self._atp_ratio(self.owner, self.vsb_id),
            "ledger": self.ledger.statement(),
        }

    def _give_back_drained(self, returns_wst: float, receipts_wst: float) -> Dict[str, bool]:
        """W467 (register FU-044) — put back what this cycle drained before its first write failed. Never raises: a
        give-back that fails is written to the UEG and the log with its amount, so it can be reconciled by hand.
        Returns, per intake that was drained, whether it went back."""
        outcome: Dict[str, bool] = {}
        for kind, amount in (("venture_returns", returns_wst), ("inter_vsb_receipts", receipts_wst)):
            if not amount or amount <= 0:
                continue
            try:
                if kind == "venture_returns":
                    from .ventures import return_pending_returns
                    return_pending_returns(self.vsb_id, amount)
                else:
                    from .transfers import return_pending_transfers
                    return_pending_transfers(self.vsb_id, amount)
                event = {"type": "economy.cycle_intake_given_back", "vsb_id": self.vsb_id, "intake": kind,
                         "amount_wst": amount, "note": "the cycle's first ledger write failed; nothing was posted"}
                outcome[kind] = True
            except Exception as err:
                outcome[kind] = False
                why = f"{type(err).__name__}: {str(err)[:160]}"
                logger.error("cycle for %s drained %s WST of %s, wrote nothing, and could not give it back: %s",
                             self.vsb_id, amount, kind, why)
                event = {"type": "economy.cycle_intake_give_back_failed", "vsb_id": self.vsb_id, "intake": kind,
                         "amount_wst": amount, "error": why,
                         "note": "drained from its queue and posted nowhere — put it back by hand"}
            try:
                from agentic_core.gaas.v5 import UEGLogger
                UEGLogger().log({**event, "disclaimer": "Virtual/simulated WST — no real funds moved."})
            except Exception:
                pass
        return outcome

    # ── biomimetic integration helpers (guarded) ──────────────────────────────
    @staticmethod
    def _atp_ratio(owner_id: Optional[str] = None, vsb_id: Optional[str] = None) -> Optional[float]:
        # The SAME shared organism ATP simulator the §8 homeostasis reads, NOT a fresh one (W742: and NOT a live
        # measurement of energy - production exceeds consumption on the current model, so it cannot fall).
        try:
            from agentic_core.organism.biobus import _get_atp
            atp = _get_atp()
            # ATP/ADP energy state (0.5–15); normalise to 0–1.
            _sim = round(max(0.0, min(1.0, float(atp.ratio) / 15.0)), 3) if atp else None
            #  W900 (FU-1112, S18.1) - the work budget's remaining share while the budget is switched on: the
            #  cycle's reserve raise reads this, and it stays inert until the Owner's setting turns it on
            from agentic_core.molecular import work_budget as _wb900
            return _wb900.energy_term(_sim, _wb900.energy(owner_id, vsb_id))[0]   # W1765 - the entity's chain
        except Exception:
            return None

    def _fire_signal(self, revenue: float, distributable: float) -> None:
        try:
            from agentic_core.organism.biobus import biobus
            biobus.fire_signal("motor", f"economy.metabolism.{self.vsb_id}",
                               f"cycle: rev {revenue} → dist {distributable}",
                               min(1.0, 0.4 + revenue / 100000))
        except Exception:
            pass
