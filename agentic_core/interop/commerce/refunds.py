"""W3326 (AP-27, P17.26; merged round G35) - REFUNDS, decided by a person only (commerce.refund, HIGH).

A refund is asked by the order's merchant's owner (or the platform, sign-in off) and made ONLY with a person's exact
approval commerce.refund (W2111 item 10: filed as commerce_high, HIGH, so a person approves and the Board ratifies
another person's approval; single use, at most 24 hours; no implement step: Change Control applies nothing), whose
digest binds the order, its mode, its currency and the amount. No agent, model, loop, peer or review account asks or
makes one (checkout.person refuses each).

NEVER ABOVE THE CAPTURED AMOUNT: the amount plus every earlier refund of the order is at most what was captured
(read under the store's lock, so two refunds cannot together pass it). The refund carries the order's mode; a
reference across modes (a synthetic order refunded in WST) is refused (S-14).

WST: the buyer's wallet is credited through the marketplace's own _refund_or_record (agentic_core/api/marketplace.py),
under the ledger's lock, and the merchant entity's books carry the refund as a cost event naming the order (so the
virtual WST given back is not also kept as the seller's revenue). Synthetic: the fixture balance is credited.
A dispute never calls this (disputes.py): a refund is its own act."""
from __future__ import annotations

import secrets
from typing import Any, Dict

from agentic_core.interop.commerce import checkout, modes, orders, types

ACTION = "commerce.refund"
EXECUTOR = "interop.commerce.refunds"
KEYS = ("amount", "mode", "currency", "approval_id", "reason", "idempotency_key")
ABOVE = "refused: a refund is never above what was captured, less what was refunded already"


def approval_args(o: Dict[str, Any], amount: int, reason: str) -> Dict[str, Any]:
    return {"order_id": o["id"], "merchant": o["merchant"], "mode": o["mode"], "currency": o["currency"],
            "amount": amount, "reason": reason}


def execution(o: Dict[str, Any], amount: int, reason: str, approval_id: Any) -> Dict[str, Any]:
    from agentic_core.ops import approvals
    env = approvals.machine_environment()[0]
    args = approval_args(o, amount, reason)
    return {"action_id": ACTION, "targets": [o["id"]], "args": args, "approval_id": approval_id,
            "digest": approvals.execution_digest(ACTION, [o["id"]], args, env), "executor": EXECUTOR}


async def refund(order_id: Any, raw: Any, *, principal: Any) -> Dict[str, Any]:
    from agentic_core.ops import approvals
    b = types.body(raw, KEYS)
    label, acct = checkout.person(principal)
    amount = modes.minor(b.get("amount"))
    if amount <= 0:
        raise checkout.Refused("refused: a refund is of a whole number of minor units above nothing", 422)
    reason = b.get("reason") if isinstance(b.get("reason"), str) else ""
    if len(reason) > 300:
        raise checkout.Refused("refused: a refund's reason is at most 300 characters", 422)
    key = checkout.idem_key(label, f"refund:{order_id}", b.get("idempotency_key"))
    with checkout.lock():
        d = checkout.read()
        o = d["orders"].get(order_id) if isinstance(order_id, str) else None
        if not isinstance(o, dict) or not orders.merchant_side(label, acct, o):
            raise checkout.Refused("refused: no order of your entity has that id", 404)
        #  S-14: the request names its mode (and currency); a reference across modes is refused
        modes.same_mode({"mode": b.get("mode")}, o)
        if b.get("currency") not in (None, o["currency"]):
            raise checkout.Refused(modes.CROSS_MODE.format(a=b.get("currency"), b=o["currency"]), 409)
        digest = checkout.jcs_digest({"op": "refund", "order": o["id"], "amount": amount, "reason": reason,
                                      "approval_id": b.get("approval_id")})
        first = checkout.idem_seen(d, key, digest, o["mode"])
        if first is not None:
            return first
        checkout.stopped(o["merchant"])
        #  G36 (W3330): an order under a dispute that stands is held: no refund while it is opened or under review
        from agentic_core.interop.commerce import safety
        try:
            safety.dispute_hold(d, o)
        except safety.Refused as r:
            raise checkout.Refused(str(r), r.status) from None
        if amount + modes.minor(o["refunded"]) > modes.minor(o["captured"]):
            raise checkout.Refused(ABOVE, 409)
        #  review 1 of G35: the buyer's wallet is found BEFORE the approval is spent; a buyer account that cannot be
        #  read now (erased, or the users store not read whole) is refused, never credited to another wallet
        payee = _wst_payee(o) if o["mode"] == modes.WST else None
        ex = execution(o, amount, reason, b.get("approval_id"))
        try:
            approvals.claim_exact(ex)                    # a person's decision, the exact digest, single use
        except approvals.Refused as r:
            raise checkout.Refused(f"refused: {r.code}: {r.reason}", 403) from None
        if o["mode"] == modes.WST:
            said = await _wst(o, amount, payee)
        else:
            buyers = d["synthetic_balances"].setdefault("buyers", {})
            buyers[o["buyer"]] = modes.minor(buyers.get(o["buyer"], 0)) + amount
            said = "the synthetic fixture balance was credited (no ledger)"
        rid = "rf_" + secrets.token_hex(12)
        r = {"id": rid, "mode": o["mode"], "order_id": o["id"], "merchant": o["merchant"], "currency": o["currency"],
             "amount": amount, "reason": reason, "approval_id": b.get("approval_id"), "made_at": checkout.stamp(),
             "said": said}
        modes.same_mode(r, o)
        d["refunds"][rid] = r
        o["refunded"] = modes.minor(o["refunded"]) + amount
        o["status"] = "refunded" if o["refunded"] == o["captured"] else "partially_refunded"
        out = {**r, "order_status": o["status"], "compat": types.COMPAT,
               "amount_said": modes.shown(amount, o["currency"])}
        checkout.idem_keep(d, key, digest, o["mode"], out)
        checkout.write(d)
    return out


UNREAD_BUYER = ("refused: the order's buyer account cannot be read now (erased, or the users store not read whole), "
                "so the refund has no wallet to reach; nothing was refunded and the approval was not spent")


def _wst_payee(o: Dict[str, Any]):
    """(the ledger name, the account) of the buyer a WST refund credits: the buyer's own account re-read now, or the
    platform's owner only for an order the platform made (sign-in off). Refused when an account buyer cannot be read:
    the single-user owner's wallet is never the fallback for another person's refund (review 1 of G35)."""
    from agentic_core.auth import owner_ids
    buyer = str(o.get("buyer") or "")
    if buyer.startswith("account:"):
        acct = owner_ids.account_by_id(buyer[len("account:"):])
        if not isinstance(acct, dict) or not acct.get("username"):
            raise checkout.Refused(UNREAD_BUYER, 409)
        return str(acct["username"]), acct
    if buyer != "platform":
        raise checkout.Refused(UNREAD_BUYER, 409)
    return checkout.buyer_name(buyer, None), None


async def _wst(o: Dict[str, Any], amount: int, payee=None) -> str:
    """The buyer's wallet credited through the marketplace's _refund_or_record, under the ledger's lock; the merchant's
    books carry the refund as a cost event naming the order."""
    from agentic_core.api import marketplace as M
    from agentic_core.auth.core import auth_enabled
    from agentic_core.commercial.token_ledger import TokenLedger, key_for
    from agentic_core.config import data_path, store_lock
    name, acct = payee if payee is not None else _wst_payee(o)
    wst = modes.to_ledger_wst(amount)
    with store_lock(data_path("token_ledger_snapshot.json")):
        ledger = TokenLedger()
        ledger.payer_key = key_for(name, acct if auth_enabled() else None, ledger.ledgers)
        note = await M._refund_or_record(ledger, name, wst, f"refund of commerce order {o['id']}")
    if "could NOT" in note:
        raise checkout.Refused("refused: the refund could not be credited; the debt is recorded for reconciliation "
                               "(the marketplace's record)", 503)
    from agentic_core.economy.revenue import record_event
    record_event(o["merchant"], "cost", wst, "commerce_refund", ref=o["id"],
                 note="a refund of an Agentic Commerce order (virtual WST)")
    return "the buyer's virtual WST was credited by the marketplace; the merchant's books carry it as a cost"
