"""W3325 (AP-26, P17.25; merged round G35) - THE FOUR MONEY MODES of the Agentic Commerce facade.

  wst                inside this instance only: completion calls the marketplace's own purchase logic
                     (agentic_core/api/marketplace.py purchase(), extracted from the purchase route so both share one
                     sequence; the ledger write stays the marketplace's, never this package's). Its currency field
                     is XWS, never "WST" (S-14: WST is the international currency code of Samoa's tala; the code
                     standard keeps the X codes for private use). A WST session is never offered to an outside agent
                     (OD-P8) and never serialised to the wire schema while that schema is pending (types.wire()).
  synthetic          fixture balances held in this package's own store; no ledger is touched. Currency XTS, the
                     code standard's code for testing.
  processor_sandbox  AP-28 (P17.27; G97): an adapter that answers recorded fixtures only (adapters/processor_sandbox.py, its
                     switch PROCESSOR_SANDBOX off). NO CHECKOUT IS MADE IN IT: refused here whatever is set.
  real               ALWAYS REFUSED: "real money is not available" (OD-P7, P17.45), whatever any switch says. No
                     setting is read to decide it: the real-money switch is never read here, so no value of it, of any
                     environment variable or of any argument opens it.

THE MODE IS FIXED when a session is made: a change is refused, and every record (session, order, refund, dispute,
webhook event, idempotency record, mandate claim) carries its mode; a reference across modes (a synthetic order
refunded in WST) is refused (same_mode()).

NO FLOATS. Amounts are integer minor units (two decimal places: 1 XWS = 100 minor units, as the ledger rounds WST to
two places). The ONE function that makes a float is to_ledger_wst(): the single conversion into the ledger's float WST,
checked by a round trip. The ledger's own float price is read into minor units through its JSON text (minor_of_json),
never through a float operation in this package. The guard (test_w3325_) walks every module of this package's AST and
refuses a float literal, the name float, or a true division anywhere but inside to_ledger_wst; payloads are parsed with
parse_float refusing (types.parse_json)."""
from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation
from typing import Any, Dict

WST, SYNTHETIC, SANDBOX, REAL = "wst", "synthetic", "processor_sandbox", "real"
MODES = (WST, SYNTHETIC, SANDBOX, REAL)
#  what each mode writes in a currency field: never "WST" (S-14)
CURRENCY = {WST: "XWS", SYNTHETIC: "XTS"}
FORBIDDEN_CURRENCY = "WST"
MINOR_PER_UNIT = 100
EXPONENT = 2
REAL_REFUSED = "refused: real money is not available (OD-P7): no switch, setting or argument enables it"
SANDBOX_REFUSED = ("refused: no checkout is made in the processor sandbox (AP-28, P17.27): its adapter answers recorded "
                   "fixtures only, and no processor is called")
UNKNOWN_MODE = "refused: a checkout's mode is one of wst or synthetic (real and the processor sandbox are refused)"
CROSS_MODE = "refused: a record of one money mode never refers to a record of another ({a} and {b})"
NOT_MINOR = "refused: an amount is a whole number of minor units (an integer), never a fraction or a float"


class Refused(ValueError):
    """A fixed sentence; nothing was changed."""


def usable(mode: Any) -> str:
    """The mode, when a checkout may be made in it; else Refused. real and the processor sandbox are refused whatever
    is set: nothing is read here but the argument."""
    if mode == REAL:
        raise Refused(REAL_REFUSED)
    if mode == SANDBOX:
        raise Refused(SANDBOX_REFUSED)
    if mode not in (WST, SYNTHETIC):
        raise Refused(UNKNOWN_MODE)
    return mode


def currency_of(mode: Any) -> str:
    return CURRENCY[usable(mode)]


def same_mode(a: Dict[str, Any], b: Dict[str, Any]) -> None:
    """Refused unless two records carry the same mode (S-14: no reference across modes)."""
    ma, mb = (a or {}).get("mode"), (b or {}).get("mode")
    if ma not in MODES or mb not in MODES or ma != mb:
        raise Refused(CROSS_MODE.format(a=ma, b=mb))


def minor(v: Any) -> int:
    """An amount in minor units: a non-negative int (never a bool, a float or text)."""
    if type(v) is not int or v < 0:
        raise Refused(NOT_MINOR)
    return v


def minor_of_json(text: Any) -> int:
    """The ledger's price, read through its JSON number text (json.dumps of the stored value) into minor units, exactly:
    a price with more than two decimal places, a negative one, or one that is not a finite number is refused."""
    if not isinstance(text, str) or not text or len(text) > 40:
        raise Refused("refused: the ledger's price could not be read as a number")
    try:
        d = Decimal(text)
    except InvalidOperation:
        raise Refused("refused: the ledger's price could not be read as a number") from None
    if not d.is_finite() or d < 0:
        raise Refused("refused: the ledger's price is not a finite amount of zero or more")
    m = d * MINOR_PER_UNIT
    if m != m.to_integral_value():
        raise Refused("refused: the ledger's price has more than two decimal places, so it is not an exact amount")
    return int(m)


def minor_of_ledger(value: Any) -> int:
    """The ledger's stored price (whatever the ledger keeps) into minor units, through its JSON text."""
    if isinstance(value, bool) or value is None:
        raise Refused("refused: the ledger's price is not a number")
    return minor_of_json(json.dumps(value))


def to_ledger_wst(amount_minor: Any):
    """THE ONE CONVERSION INTO THE LEDGER'S FLOAT WST (marketplace.py keeps WST as a float rounded to two places).
    Checked by a round trip: the float read back through its JSON text is the same number of minor units, or Refused."""
    m = minor(amount_minor)
    value = round(m / 100.0, 2)
    if minor_of_json(json.dumps(value)) != m:
        raise Refused("refused: the amount does not survive the round trip into the ledger's WST")
    return value


def shown(amount_minor: Any, currency: str) -> str:
    """An amount as text (one function formats every amount): '12.50 XWS'."""
    m = minor(amount_minor)
    return f"{m // MINOR_PER_UNIT}.{m % MINOR_PER_UNIT:02d} {currency}"
