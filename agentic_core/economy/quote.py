"""THE QUOTE ENGINE - what an offer would cost under a catalogue version, in integer pence, and what is charged: nothing.

W1782 (merged round M30, P5.2; part 2 of the row on the price catalogue). quote(offer, ...) is a pure reading of the
price catalogue (price_catalogue.py) and, for a named entity, of the roster's facts (registered, non-distributing, the
apex, its life cycle). It writes nothing, posts nothing and calls no payment provider. Every GBP figure is an integer
number of pence, worked in Decimal and rounded half up (ROUND_HALF_UP) where a figure is derived; no binary floating
point is used here. Each figure carries its basis; VAT is not determined (no VAT figure is computed); the answer says
charged_now false and this_answer_charges false, and lists each condition before any charge with its state.

Offers: "generation" (the version's generation terms: a price once, waived for a non-distributing entity, or free);
"operate_monthly" and "operate_yearly" (a flat operating fee's offers, W1783's model C; a version whose operation is
none has no such offer). The Genesis panel's statement (generation_price.statement) is built from quote("generation").
"""
from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Dict, List, Optional

from . import price_catalogue as _pc

OFFERS = ("generation", "operate_monthly", "operate_yearly")
CURRENCY = {"code": "GBP", "unit": "pence"}
NOTHING_CHARGED = "nothing is charged: this is a quote, and no payment is taken or asked for"
#  review 2 of M30: a decimal string of pence as written in ASCII ("12", "-0.5"); Decimal() also read "1_000", " 7 " and
#  other scripts' digits
_DECIMAL = re.compile(r"\A-?[0-9]+(?:\.[0-9]+)?\Z")


class NoSuchOffer(Exception):
    """The version has no such offer (a version whose operation is none has no operating offer)."""


def pence(amount: Any) -> int:
    """A sum of pence (an int, a Decimal or a decimal string) as whole pence, half a penny rounded up (ROUND_HALF_UP)."""
    if isinstance(amount, bool):
        raise TypeError("a yes or no is not an amount")
    if isinstance(amount, int):
        return amount
    if not isinstance(amount, (Decimal, str)):
        raise TypeError(f"an amount of pence is an int, a Decimal or a decimal string, not {type(amount).__name__}")
    if isinstance(amount, str) and not _DECIMAL.match(amount):
        raise ValueError(f"{amount[:40]!r} is not a decimal string of pence (ASCII digits, an optional point)")
    return int(Decimal(amount).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def gates_state() -> List[Dict[str, Any]]:
    """The five gates before any charge (the catalogue quotes them; decision 1 of 2026-11-27), each with its state:
    the first four have no record anywhere on this platform; the last is the Owner's switch, read."""
    from .generation_price import _real_money_on
    gates = _pc.conditions_before_any_charge()["gates"]
    out = [{"gate": g, "met": False, "basis": "no record of it exists on this platform"} for g in gates[:-1]]
    out.append({"gate": gates[-1], "met": _real_money_on(), "basis": "read from the platform's own setting"})
    return out


def _facts(entity: Any) -> Dict[str, Any]:
    """The roster's facts a quote for a named entity reads: registered, non-distributing, the apex, operable."""
    from agentic_core.economy import living_vsbs as _lv
    rec = entity if isinstance(entity, dict) else _pc._roster_record(entity)
    vsb_id = str((rec or {}).get("vsb_id") or entity)
    out: Dict[str, Any] = {"vsb_id": vsb_id, "registered": isinstance(rec, dict)}
    try:
        from agentic_core.economy.entities import get_template
        if not isinstance(rec, dict):
            #  review 2 of M30: an id on no roster record names no form; the default form was read as its own
            raise LookupError("no roster record names its form")
        tpl = get_template(str(rec.get("entity_type") or "waqf_ltd_hybrid"))
        out["non_distributing"] = not tpl.get("distributes_profit", True)
    except Exception as e:                       # noqa: BLE001 - said, never guessed
        out["non_distributing"], out["non_distributing_unread"] = None, (str(e) if isinstance(e, LookupError)
                                                                          else type(e).__name__)
    try:
        from agentic_core.economy.turnover import _apex_ids, protected_rule
        out["apex"] = vsb_id in _apex_ids(protected_rule())
    except Exception as e:                       # noqa: BLE001 - said, never guessed
        out["apex"], out["apex_unread"] = None, type(e).__name__
    lc = _lv.lifecycle(rec) if isinstance(rec, dict) else {"state": None, "operable": False}
    out["lifecycle"], out["operable"] = lc.get("state"), bool(lc.get("operable"))
    return out


def quote(offer: str = "generation", *, entity: Any = None, non_distributing: Optional[bool] = None, at: Any = None,
          version: Optional[Dict[str, Any]] = None, path: Any = None) -> Dict[str, Any]:
    """What `offer` would cost under a version, in integer pence, with each figure's basis; nothing is charged.
    The version: `version` when given; else, for a named `entity` (a roster record or an id), its terms
    (price_catalogue.terms_of); else the version open to a new entity at `at`. `non_distributing` says the case for
    an offer to no named entity (the Genesis panel's two cases). Raises CatalogueRefused when the file is refused,
    NoSuchOffer when the version has no such offer."""
    if offer not in OFFERS:
        raise NoSuchOffer(f"no offer {str(offer)[:40]!r}; the offers are {', '.join(OFFERS)}")
    facts = _facts(entity) if entity not in (None, "") else None
    terms_said = None
    if version is None and facts is not None:
        terms_said = _pc.terms_of(entity, at, path)
        version = _pc.version(terms_said["version"], path)
    if version is None:
        version = _pc.operative_for_new_entity(at, path)
    if offer != "generation" and facts is not None:
        #  review 2 of M30: an operating offer quoted for a named entity follows the version's exemptions (it quoted the
        #  full figure for a non-distributing, unregistered, apex or retired entity, which the terms exempt)
        exempt = _operating_exempt(facts, version)
        if exempt is not None:
            out0 = _operating(version, offer)
            listed = out0["list_pence"]
            out0.update(amount_pence=0, waived=True, exempt_as=exempt, lines=out0["lines"] + [
                {"what": "exempt", "pence": -listed, "basis": f"this entity is exempt under the terms ({exempt})"}])
            return _answer(offer, version, terms_said, facts, out0)
    if non_distributing is None:
        if facts is not None and facts.get("non_distributing") is None:
            #  review 1 of M30: whether a named entity distributes could not be read, so whether its price is waived
            #  is not known: it is not quoted as a distributing entity's on a guess
            raise _pc.TermsUnknown([f"whether this entity distributes its profit could not be read "
                                    f"({facts.get('non_distributing_unread')})"])
        non_distributing = bool(facts and facts.get("non_distributing"))
    body = _generation(version, non_distributing) if offer == "generation" else _operating(version, offer)
    return _answer(offer, version, terms_said, facts, body)


def _operating_exempt(facts: Dict[str, Any], version: Dict[str, Any]) -> Optional[str]:
    """review 2 of M30: why a named entity is exempt from a flat operating fee (the version's exempt terms), None when
    it is not; a fact that could not be read raises TermsUnknown (nothing quoted on a guess). Paused throughout is a
    month's fact, counted by billing_months.py, not a quote's."""
    op = version.get("operation") or {}
    if op.get("mode") != "flat_per_entity":
        return None                              # _operating says the version has no such offer
    ex = set(op.get("exempt") or ())
    if "unregistered" in ex and not facts.get("registered"):
        return "unregistered"
    for k in ("non_distributing", "apex"):
        if facts.get(k) is None:
            raise _pc.TermsUnknown([f"whether this entity is {k.replace('_', '-')} could not be read "
                                    f"({facts.get(k + '_unread')})"])
        if facts[k] and k in ex:
            return k
    if facts.get("lifecycle") == "retired" and "retired" in ex:
        return "retired"
    return None


def _answer(offer: str, version: Dict[str, Any], terms_said: Any, facts: Any, body: Dict[str, Any]) -> Dict[str, Any]:
    vat = version["tax"]
    out: Dict[str, Any] = {"offer": offer, "version": version["id"], "digest": version["digest"],
                           "terms": terms_said, "currency": dict(CURRENCY), "facts": facts,
                           "tax": {"vat": vat["vat"], "basis": vat["reason"]}}
    out.update(body)
    conds = _generation_conditions()
    out_gates = gates_state()
    out.update({"charged_now": False, "charged_now_pence": 0, "this_answer_charges": False,
                "conditions_before_any_charge": {"generation": conds, "gates": out_gates},
                #  W1824 (M45): chargeable only when every one of the five gates is met (decision 1 of 2026-11-27)
                "chargeable": all(g["met"] for g in out_gates), "nothing_is_charged": NOTHING_CHARGED})
    return out


def _generation_conditions() -> List[Dict[str, Any]]:
    from .generation_price import conditions_met
    return conditions_met()


def _generation(version: Dict[str, Any], non_distributing: bool) -> Dict[str, Any]:
    from .generation_price import CREDITED_AGAINST_FIRST_PROFIT_SHARE
    gen = version["generation"]
    gates = gates_state()
    if gen["mode"] == "free":
        return {"list_pence": 0, "amount_pence": 0, "waived": False, "credited": False,
                "lines": [{"what": "generation", "pence": 0, "basis": "generating an entity is free under the terms in "
                                                                       "force: no price is set"}],
                "said": {"price": "generating an entity is free under the terms in force: no price is set",
                         "credit": None, "waived": None,
                         "not_charged": "nothing is charged for generating an entity: no price is set for it"}}
    listed = pence(gen["price_pence"])
    waived = bool(non_distributing and "non_distributing" in (gen.get("waived_for") or ()))
    price = _pc.pounds_of(listed)
    lines = [{"what": "generation, once", "pence": listed,
              "basis": f"the catalogue's version {version['id']}: generation price_pence, ruled on {gen['ruled_on']}"}]
    if waived:
        lines.append({"what": "waived", "pence": -listed,
                      "basis": "a charitable or non-distributing entity pays no price (waived_for non_distributing)"})
    return {
        "list_pence": listed, "amount_pence": 0 if waived else listed, "waived": waived,
        "credited": CREDITED_AGAINST_FIRST_PROFIT_SHARE and not waived, "lines": lines,
        "said": {
            "price": (f"set by the Owner on {gen['ruled_on']} from comparable prices read at their publishers' pages: "
                      f"{price} pounds, once"),
            "credit": (f"the price, once charged, is {gen['credit']['rule']} (ruled by the Owner on "
                       f"{gen['credit']['ruled_on']}); the unit the credit is held in is a question for an accountant"),
            "waived": ("a charitable or non-distributing entity pays no price and no share; a stated gift, decided on "
                       "the fund's written criteria") if waived else None,
            #  W1824 (M45): the five gates the catalogue quotes (decision 1 of 2026-11-27), not the three of 2026-10-13
            "not_charged": ("nothing is charged for generating an entity. It will not be until each of these exists: "
                            + "; ".join(g["gate"] for g in gates) + ". "
                            + f"{sum(1 for g in gates if g['met'])} of {len(gates)} exist today"),
        },
    }


def _operating(version: Dict[str, Any], offer: str) -> Dict[str, Any]:
    op = version["operation"]
    if op["mode"] != "flat_per_entity":
        raise NoSuchOffer(f"the version {version['id']} has no operating fee (operation {op['mode']}), so it has no "
                          f"offer {offer}")
    found = [o for o in op["offers"] if o["id"] == offer]
    if not found:
        raise NoSuchOffer(f"the version {version['id']} has no offer {offer}")
    o = found[0]
    listed = pence(o["price_pence"])
    lines = [{"what": offer, "pence": listed, "basis": f"the catalogue's version {version['id']}: {o['covers']}"}]
    if offer == "operate_yearly":
        lines.append({"what": "a month of the year, as a figure", "pence": pence(Decimal(listed) / Decimal(12)),
                      "basis": "the yearly price over twelve billable months, rounded half up to a whole penny; shown, "
                               "never billed by the month"})
    return {"list_pence": listed, "amount_pence": listed, "waived": False, "credited": False, "lines": lines,
            "covers": o["covers"], "free_months": op["free_months"], "billable": op["billable"],
            "exempt": op["exempt"], "status": version["status"],
            "said": {"price": f"{_pc.pounds_of(listed)} pounds: {o['covers']}", "credit": None, "waived": None,
                     "not_charged": "not offered and not charged: " + NOTHING_CHARGED}}
