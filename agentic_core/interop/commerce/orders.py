"""W3326 (AP-27, P17.26; merged round G35) - ORDER RECORDS, made only from a completed checkout session.

An order carries its mode (S-14), its merchant entity, its buyer's account id label, its lines and total in minor
units of its currency (XWS or XTS), the captured amount, the amount refunded so far, the receipt it was made from and
the approval that completed it. It is never written by a request: checkout.complete() makes it under the store's lock
in the same write that completes the session. get() answers an order to its buyer, or to the owner of its merchant
entity (owner_ids.is_owner, never an administrator's access grant), and to no one else (404 as for no order)."""
from __future__ import annotations

import secrets
from typing import Any, Dict

from agentic_core.interop.commerce import checkout, modes, types

STATES = ("confirmed", "partially_refunded", "refunded")


def from_session(d: Dict[str, Any], s: Dict[str, Any], receipt: Dict[str, Any], *, approval_id: Any) -> Dict[str, Any]:
    oid = checkout.ORDER_ID_PREFIX + secrets.token_hex(12)
    total = types.total_of(s)
    o = {"id": oid, "mode": s["mode"], "session_id": s["id"], "merchant": s["merchant"], "buyer": s["buyer"],
         "currency": s["currency"], "line_items": s["line_items"], "totals": s["totals"], "captured": total,
         "refunded": 0, "status": "confirmed", "receipt_id": receipt.get("receipt_id"), "ledger": receipt.get("ledger"),
         "approval_id": approval_id, "made_at": checkout.stamp()}
    modes.same_mode(o, s)
    types.check_currency(o)
    d["orders"][oid] = o
    return o


def answer(o: Dict[str, Any]) -> Dict[str, Any]:
    out = {k: v for k, v in o.items() if k != "buyer"}
    out["compat"] = types.COMPAT
    out["amount_said"] = modes.shown(o["captured"], o["currency"])
    out["virtual"] = "no real money moved: virtual WST inside this instance, or synthetic"
    return out


def merchant_side(label: str, acct: Any, o: Dict[str, Any]) -> bool:
    """Whether a person speaks for the order's merchant entity: its owner (owner_ids.is_owner, never an administrator's
    access grant), or the platform with sign-in off."""
    if acct is None:
        return label == "platform"
    try:
        from agentic_core.api.vsb import _load_vsb
        from agentic_core.auth import owner_ids
        return owner_ids.is_owner(acct, _load_vsb(str(o.get("merchant"))) or {})
    except Exception:                                           # noqa: BLE001 - unreadable: not the merchant's
        return False


def may_read(o: Dict[str, Any], label: str, acct: Any) -> bool:
    return label == o.get("buyer") or merchant_side(label, acct, o)


def get(order_id: Any, *, principal: Any) -> Dict[str, Any]:
    label, acct = checkout.person(principal)
    o = checkout.read()["orders"].get(order_id) if isinstance(order_id, str) else None
    if not isinstance(o, dict) or not may_read(o, label, acct):
        raise checkout.Refused("refused: no order of yours has that id", 404)
    return answer(o)
