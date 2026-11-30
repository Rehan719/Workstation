"""THE PRICE OF GENERATING AN ENTITY - one place holds it, and nothing charges it yet.

OWNER RULING 2026-10-13, from comparable prices read at their publishers' pages: ninety-nine pounds, once,
credited against the first profit share; waived for a charitable or non-distributing entity; and NOTHING IS
CHARGED until three things exist - a named reviewer's pass on what is generated, a solicitor's view on whether a
founder buying this is a consumer, and the real-money switch, which is the Owner's and last.

OWNER RULING 2026-11-22 (P5.16, the recommendation accepted): the credit is to carry forward against later fees
until it is used up, with no conversion while money is virtual; the unit it is held in goes to the accountant
(docs/business/FORMATION_WORKPACK.md, question 3 for an accountant). W1204 (FU-1881) says so where the credit is
read: CREDIT_RULE is the one statement of it, which this answer's credit_basis (the sentence the price panel
draws) and the cycle's fee (metabolism.py) each take.

This module states the price and why it is not charged. It posts nothing and calls no payment provider. Every
sentence a page shows about the price is built here, from these constants, so the figure is written once.

W1781 (merged round M26, P5.2): the figure and its dates are the price catalogue's (price_catalogue.json, version
v1-ruled-2026: generation), read through its loader, never typed here. statement() reads the version a new entity
would be made under on each call, so its mode (once, or free) decides; a refused catalogue is refused, not defaulted.
"""
from __future__ import annotations

from typing import Any, Dict, List

from . import price_catalogue as _pc

PRICE_GBP = _pc.pounds_of(_pc.ruled("generation", "price_pence"))
RULED_ON = _pc.ruled("generation", "ruled_on")
CREDITED_AGAINST_FIRST_PROFIT_SHARE = True
#  W1204 (FU-1881) - the flag above and the answer's field credited_against_first_profit_share keep their names,
#  which the price panel and three guards read: each says whether the price is credited at all. CREDIT_RULE says
#  how, as the Owner ruled on 2026-11-22: carried forward against the fees until it is used up.
CREDIT_RULED_ON = _pc.ruled("generation", "credit", "ruled_on")
CREDIT_RULE = _pc.ruled("generation", "credit", "rule")
WAIVED_FOR_NON_DISTRIBUTING = True

#  the three things that must exist before anything is charged; each is read, never assumed
CONDITIONS = ("a named reviewer's pass on what is generated",
              "a solicitor's view on whether a founder buying this is a consumer",
              "the real-money switch, which is the Owner's")


def _real_money_on() -> bool:
    try:
        #  READ ONLY. The switch lives in one module and is the Owner's; nothing here sets it.
        from agentic_core.economy import owner_payments as _op
        return bool(getattr(_op, "REAL_MONEY_ENABLED", False))
    except Exception:                       # noqa: BLE001 - a switch that cannot be read is not on
        return False


def conditions_met() -> List[Dict[str, Any]]:
    """Each condition and whether it holds, with how that is known. The first two have no record anywhere yet,
    and are reported as not met BECAUSE no record exists - not because one was read and found wanting."""
    return [
        {"condition": CONDITIONS[0], "met": False,
         "basis": "no record of a reviewer's pass on a generated entity exists on this platform"},
        {"condition": CONDITIONS[1], "met": False,
         "basis": "no record of a solicitor's view exists on this platform; the Owner arranges it"},
        {"condition": CONDITIONS[2], "met": _real_money_on(),
         "basis": "read from the platform's own setting"},
    ]


def statement(non_distributing: bool = False) -> Dict[str, Any]:
    """What a person is told about the price of generating an entity, and what is charged now: nothing. The terms
    are the catalogue version a new entity would be made under now; a refused catalogue raises CatalogueRefused,
    which the route answers 503 with its reasons (the Genesis panel then says the price could not be read)."""
    gen = _pc.operative_for_new_entity()["generation"]
    conds = conditions_met()
    chargeable = all(c["met"] for c in conds)
    if gen["mode"] == "free":
        free = {"price_gbp": 0, "price_basis": "generating an entity is free under the terms in force: no price is set",
                "credited_against_first_profit_share": False, "credit_basis": None, "waived": False,
                "waived_basis": None}
        return {**free, "charged_now": False, "charged_now_gbp": 0, "chargeable": chargeable, "conditions": conds,
                "not_charged_basis": "nothing is charged for generating an entity: no price is set for it",
                "this_answer_charges": False}
    price = _pc.pounds_of(gen["price_pence"])
    waived = bool(non_distributing and "non_distributing" in (gen.get("waived_for") or ()))
    return {
        "price_gbp": 0 if waived else price,
        "price_basis": (f"set by the Owner on {gen['ruled_on']} from comparable prices read at their publishers' pages: "
                        f"{price} pounds, once"),
        "credited_against_first_profit_share": CREDITED_AGAINST_FIRST_PROFIT_SHARE and not waived,
        "credit_basis": (f"the price, once charged, is {gen['credit']['rule']} (ruled by the Owner on "
                         f"{gen['credit']['ruled_on']}); the unit the credit is held in is a question for an accountant"),
        "waived": waived,
        "waived_basis": ("a charitable or non-distributing entity pays no price and no share; a stated gift, "
                         "decided on the fund's written criteria") if waived else None,
        "charged_now": False,
        "charged_now_gbp": 0,
        "chargeable": chargeable,
        "conditions": conds,
        "not_charged_basis": ("nothing is charged for generating an entity. It will not be until each of these "
                              "exists: " + "; ".join(CONDITIONS) + ". "
                              + f"{sum(1 for c in conds if c['met'])} of {len(conds)} exist today"),
        #  even with every condition met THIS MODULE charges nothing: it only states. The charge is other work.
        "this_answer_charges": False,
    }
