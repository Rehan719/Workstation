"""W3325 (AP-26, P17.25; merged round G35) - THE AGENTIC COMMERCE TYPES, built to the 2026-04-17 specification's shapes.

The specification's JSON Schema was vendored at agentic_core/interop/schemas/acp_commerce/2026-04-17/schema.json at the
Owner's sitting G (23 Dec 2026; docs/PROTOCOL_REGISTER.json, row ACP_COMMERCE). G93 read its currency fields only:
  * the shapes here are the specification's (checkout session, line items, totals, fulfilment, buyer, payment data,
    messages, links, errors) written by hand, each read strictly (unknown keys refused, every amount an integer of minor
    units);
  * a session's currency is any string there (ISO 4217 is named in words, not enforced), so XWS and XTS pass; a Coupon's
    and an Adjustment's must match ^[a-z]{3}$, so an upper-case code fails there (CURRENCY_CONSTRAINT). object_currency()
    is the one source of a code for those two: lower-case for a synthetic session, refused in WST mode; and
    check_currency() refuses any session or order holding another (FU-2885);
  * wire() still refuses: the types are not yet checked against the schema one by one, so nothing is serialised to it, and
    a WST session never is (S-14, OD-P8). Nothing here writes "WST" in a currency field.

parse_json() reads every payload with parse_float refusing, so no float enters from outside; amounts are ints.
Every answer carries COMPAT: compatible in shape, accepted by no platform."""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional

from agentic_core.interop.commerce import modes

NAMESPACE = "ACP_COMMERCE"
VERSION = "2026-04-17"
COMPAT = "Agentic Commerce compatible in shape (2026-04-17, beta upstream); not accepted by any platform"
CURRENCY_CONSTRAINT = ("read by G93 from the vendored 2026-04-17 schema: a checkout session's currency (CheckoutSessionBase "
                       "and CheckoutSessionCreateRequest) is any string, described as an ISO 4217 code; a Coupon's and an "
                       "Adjustment's match ^[a-z]{3}$, so an upper-case XWS or XTS fails there")
#  the two objects whose currency the schema holds to three lower-case letters, by the member that carries each
LOWER_CASE_IN = {"coupon": "Coupon", "adjustments": "Adjustment"}
LOWER_CASE = re.compile(r"^[a-z]{3}\Z")
STATUSES = ("not_ready_for_payment", "ready_for_payment", "in_progress", "completed", "canceled")
TOTAL_TYPES = ("items_base_amount", "items_discount", "subtotal", "discount", "fulfillment", "tax", "fee", "total")
MESSAGE_TYPES = ("info", "error")
LINK_TYPES = ("terms_of_use", "privacy_policy", "seller_shop_policies")
ERROR_CODES = ("invalid_request", "request_not_idempotent", "processing_error", "service_unavailable")
ITEM_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}\Z")
MAX_ITEMS = 20
MAX_QUANTITY = 1000
MAX_BODY = 64 * 1024
CREATE_KEYS = ("items", "buyer", "fulfillment_address", "mode", "merchant", "idempotency_key", "principal")
UPDATE_KEYS = ("items", "buyer", "fulfillment_address", "idempotency_key", "principal")
COMPLETE_KEYS = ("approval_id", "payment_data", "buyer", "idempotency_key", "principal")
CANCEL_KEYS = ("idempotency_key", "principal")
BUYER_KEYS = ("first_name", "last_name", "email", "phone_number")
FLOAT_REFUSED = "refused: a number with a fraction or an exponent is not an amount here (integers of minor units only)"


class Refused(ValueError):
    """A fixed sentence; nothing was changed. status is what a route answers."""

    def __init__(self, why: str, status: int = 422):
        super().__init__(why)
        self.status = status


def _no_float(text: str):
    raise Refused(FLOAT_REFUSED)


def _no_constant(text: str):
    raise Refused("refused: NaN and Infinity are not JSON numbers")


def parse_json(raw: Any) -> Any:
    """A payload read strictly: UTF-8 JSON, at most 64 KiB, no float, no NaN or Infinity."""
    if isinstance(raw, (bytes, bytearray)):
        if len(raw) > MAX_BODY:
            raise Refused("refused: the payload is larger than 64 KiB", 413)
        try:
            raw = bytes(raw).decode("utf-8")
        except UnicodeDecodeError:
            raise Refused("refused: the payload is not UTF-8") from None
    if not isinstance(raw, str):
        raise Refused("refused: the payload is not JSON text")
    if len(raw) > MAX_BODY:
        raise Refused("refused: the payload is larger than 64 KiB", 413)
    try:
        return json.loads(raw, parse_float=_no_float, parse_constant=_no_constant)
    except Refused:
        raise
    except ValueError:
        raise Refused("refused: the payload is not JSON") from None


def no_floats(v: Any, path: str = "$") -> None:
    """Refused when a float is anywhere in a value (a payload already parsed elsewhere)."""
    if type(v).__name__ == "float":
        raise Refused(f"{FLOAT_REFUSED} (at {path})")
    if isinstance(v, dict):
        for k, x in v.items():
            no_floats(x, f"{path}.{k}")
    elif isinstance(v, list):
        for i, x in enumerate(v):
            no_floats(x, f"{path}[{i}]")


def body(raw: Any, keys: tuple) -> Dict[str, Any]:
    d = parse_json(raw) if not isinstance(raw, dict) else raw
    if not isinstance(d, dict):
        raise Refused("refused: the payload is a JSON object")
    no_floats(d)
    unknown = sorted(str(k) for k in d if k not in keys)
    if unknown:
        raise Refused(f"refused: {', '.join(repr(k[:40]) for k in unknown)} is not a field of this request")
    return d


def items(v: Any) -> List[Dict[str, Any]]:
    """[{id, quantity}]: 1 to 20 items, each a listing id and an integer quantity 1..1000, no id twice."""
    if not isinstance(v, list) or not 1 <= len(v) <= MAX_ITEMS:
        raise Refused(f"refused: items is a list of 1 to {MAX_ITEMS} {{id, quantity}}")
    out, seen = [], set()
    for it in v:
        if not isinstance(it, dict) or set(it) - {"id", "quantity"} or "id" not in it:
            raise Refused("refused: an item is {id, quantity}")
        iid, q = it.get("id"), it.get("quantity", 1)
        if not isinstance(iid, str) or not ITEM_ID.match(iid):
            raise Refused("refused: an item's id is a listing id")
        if type(q) is not int or not 1 <= q <= MAX_QUANTITY:
            raise Refused(f"refused: an item's quantity is a whole number from 1 to {MAX_QUANTITY}")
        if iid in seen:
            raise Refused("refused: an item is named once, with its quantity")
        seen.add(iid)
        out.append({"id": iid, "quantity": q})
    return out


def buyer(v: Any) -> Optional[Dict[str, Any]]:
    """The specification's buyer object is accepted in shape and KEPT NOWHERE: the buyer is the signed-in account (or
    the platform, sign-in off), never a name or an address a caller types (no person's data enters the store)."""
    if v is None:
        return None
    if not isinstance(v, dict) or set(v) - set(BUYER_KEYS) or not all(isinstance(x, str) for x in v.values()):
        raise Refused("refused: a buyer is {first_name, last_name, email, phone_number} as text")
    return None


def line_item(listing_id: str, quantity: int, unit_minor: int) -> Dict[str, Any]:
    base = modes.minor(unit_minor) * quantity
    return {"id": f"li_{listing_id}", "item": {"id": listing_id, "quantity": quantity},
            "base_amount": base, "discount": 0, "subtotal": base, "tax": 0, "total": base}


def totals(lines: List[Dict[str, Any]], currency: str) -> List[Dict[str, Any]]:
    base = sum(modes.minor(li["total"]) for li in lines)
    return [{"type": "items_base_amount", "display_text": "Items", "amount": base},
            {"type": "subtotal", "display_text": "Subtotal", "amount": base},
            {"type": "tax", "display_text": "Tax (none: virtual units)", "amount": 0},
            {"type": "total", "display_text": f"Total ({currency})", "amount": base}]


def total_of(session: Dict[str, Any]) -> int:
    return modes.minor(next(t["amount"] for t in session["totals"] if t["type"] == "total"))


def object_currency(defname: str, mode: Any) -> str:
    """The code a Coupon or an Adjustment carries (FU-2885): the mode's, in lower case, as the vendored schema demands.
    Refused in WST mode: XWS is this instance's own private-use code, and no such object is made for it."""
    if defname not in LOWER_CASE_IN.values():
        raise Refused("refused: only a coupon or an adjustment takes its currency here")
    if modes.usable(mode) == modes.WST:
        raise Refused("refused: a coupon or an adjustment is never made in WST mode")
    return modes.currency_of(mode).lower()


def _object_currencies(v: Any, holds: Optional[str] = None):
    """(the definition, its currency) of every Coupon and Adjustment in a value, wherever it is nested."""
    if isinstance(v, list):
        for x in v:
            yield from _object_currencies(x, holds)
    elif isinstance(v, dict):
        if holds and "currency" in v:
            yield holds, v["currency"]
        for k, x in v.items():
            yield from _object_currencies(x, LOWER_CASE_IN.get(k))


def check_currency(session: Dict[str, Any]) -> None:
    """Refused when a currency field holds WST, or does not match the session's mode (S-14); or when a Coupon or an
    Adjustment anywhere in it carries a code other than object_currency()'s (FU-2885)."""
    for defname, code in _object_currencies(session):
        if not isinstance(code, str) or not LOWER_CASE.match(code) or \
                code != object_currency(defname, session.get("mode")):
            raise Refused("refused: a coupon's or an adjustment's currency is the mode's code in lower case")
    c = session.get("currency")
    if c == modes.FORBIDDEN_CURRENCY or c != modes.CURRENCY.get(session.get("mode")):
        raise Refused("refused: a currency field holds XWS (WST mode) or XTS (synthetic), never WST")


def wire(session: Dict[str, Any]) -> Dict[str, Any]:
    """The session as the 2026-04-17 wire schema carries it. REFUSED: with the register's fixed answer were the schema
    pending, missing or changed, and until every type is checked against it (FU-2885); a WST session is never serialised
    for an outside agent (OD-P8) whatever the schema says."""
    from agentic_core.interop import versions
    if session.get("mode") == modes.WST:
        raise Refused("refused: a WST session is inside this instance only and is never offered to an outside agent "
                      "(OD-P8)", 403)
    try:
        versions.schema(NAMESPACE)
    except Exception as e:                                      # noqa: BLE001 - the register's fixed answer is said
        raise Refused(str(e) or versions.SCHEMA_PENDING, 409) from None
    raise Refused("refused: serialising to the vendored schema is not built: the types are not yet checked against it (FU-2885)", 409)
