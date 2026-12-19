"""W3326 (AP-27, P17.26; merged round G35) - DISPUTES, AS RECORDS AND STATES ONLY.

A dispute is opened by an order's buyer about that order, and moved through its states by a PERSON (the merchant
entity's owner, or the platform with sign-in off): opened -> under_review -> resolved_for_buyer | resolved_for_merchant,
or withdrawn by the buyer. A DISPUTE NEVER MOVES MONEY BY ITSELF: no state calls a ledger, a balance or refunds.py (an
AST guard holds it); a resolution for the buyer says that a refund is its own act (commerce.refund, a person's HIGH
approval). Every dispute carries its order's mode (S-14). No agent, model, loop, peer or review account opens or moves
one (checkout.person)."""
from __future__ import annotations

import secrets
from typing import Any, Dict

from agentic_core.interop.commerce import checkout, modes, orders, types

STATES = ("opened", "under_review", "resolved_for_buyer", "resolved_for_merchant", "withdrawn")
MOVES = {"opened": ("under_review", "withdrawn"), "under_review": ("resolved_for_buyer", "resolved_for_merchant",
                                                                    "withdrawn")}
BUYER_MOVES = ("withdrawn",)
OPEN_KEYS = ("order_id", "reason", "idempotency_key")
MOVE_KEYS = ("to", "note", "idempotency_key")
NO_MONEY = ("a dispute moves no money: a refund, if one is due, is its own act (commerce.refund, a person's HIGH "
            "approval)")


def _text(v: Any, most: int = 500) -> str:
    if v is None:
        return ""
    if not isinstance(v, str) or len(v) > most:
        raise checkout.Refused(f"refused: a dispute's words are text of at most {most} characters", 422)
    return v


def open_dispute(raw: Any, *, principal: Any) -> Dict[str, Any]:
    b = types.body(raw, OPEN_KEYS)
    label, _acct = checkout.person(principal)
    reason = _text(b.get("reason"))
    key = checkout.idem_key(label, "dispute", b.get("idempotency_key"))
    with checkout.lock():
        d = checkout.read()
        o = d["orders"].get(b.get("order_id")) if isinstance(b.get("order_id"), str) else None
        if not isinstance(o, dict) or o.get("buyer") != label:
            raise checkout.Refused("refused: no order of yours has that id", 404)
        digest = checkout.jcs_digest({"op": "dispute", "order": o["id"], "reason": reason})
        first = checkout.idem_seen(d, key, digest, o["mode"])
        if first is not None:
            return first
        did = "dp_" + secrets.token_hex(12)
        rec = {"id": did, "mode": o["mode"], "order_id": o["id"], "merchant": o["merchant"], "buyer": label,
               "state": "opened", "history": [{"to": "opened", "by": "the buyer", "at": checkout.stamp()}],
               "reason": reason}
        modes.same_mode(rec, o)
        d["disputes"][did] = rec
        out = answer(rec)
        checkout.idem_keep(d, key, digest, o["mode"], out)
        checkout.write(d)
    return out


def move(dispute_id: Any, raw: Any, *, principal: Any) -> Dict[str, Any]:
    b = types.body(raw, MOVE_KEYS)
    label, acct = checkout.person(principal)
    to, note = b.get("to"), _text(b.get("note"))
    key = checkout.idem_key(label, f"dispute:{dispute_id}", b.get("idempotency_key"))
    with checkout.lock():
        d = checkout.read()
        rec = d["disputes"].get(dispute_id) if isinstance(dispute_id, str) else None
        if not isinstance(rec, dict):
            raise checkout.Refused("refused: no dispute of yours has that id", 404)
        o = d["orders"].get(rec["order_id"]) or {}
        modes.same_mode(rec, o)
        is_buyer = label == rec.get("buyer")
        is_merchant = orders.merchant_side(label, acct, o)
        if not (is_buyer or is_merchant):
            raise checkout.Refused("refused: no dispute of yours has that id", 404)
        if to not in MOVES.get(rec["state"], ()):
            raise checkout.Refused(f"refused: a dispute that is {rec['state']} does not move to {to!r}", 409)
        if not is_merchant and to not in BUYER_MOVES:
            raise checkout.Refused("refused: the buyer withdraws a dispute; the merchant's owner reviews and resolves "
                                   "it", 403)
        digest = checkout.jcs_digest({"op": "dispute_move", "dispute": rec["id"], "to": to, "note": note})
        first = checkout.idem_seen(d, key, digest, rec["mode"])
        if first is not None:
            return first
        rec["state"] = to
        rec["history"].append({"to": to, "by": "the merchant's owner" if is_merchant else "the buyer",
                               "at": checkout.stamp(), "note": note})
        out = answer(rec)
        checkout.idem_keep(d, key, digest, rec["mode"], out)
        checkout.write(d)
    return out


def answer(rec: Dict[str, Any]) -> Dict[str, Any]:
    out = {k: v for k, v in rec.items() if k != "buyer"}
    out["money"] = NO_MONEY
    out["compat"] = types.COMPAT
    return out
