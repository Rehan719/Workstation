"""W3330 (AP-31, P17.30; merged round G36) - THE AGENTIC COMMERCE <-> AP2 MAPPING, OR ITS REFUSAL.

ROWS is the mapping table; docs/PROTOCOL_TRANSLATION.json carries it (agentic_core/interop/translation.py renders its
rows from here, so the table is written once). Each row is {from, to, kind, condition, authority_effect} as the
translation matrix's: lossless, conditional (its condition said) or unsupported (its reason said). authority_effect is
"none" on every row: a mapping never carries authority (a token never signs a mandate; a mandate never approves a
checkout).

lookup(frm, to) answers the row when the pair is lossless or conditional, and refuses every other pair WITH ITS REASON:
an unsupported row's own reason, or "no row maps it" for a pair the table does not name.

THE ONE MAPPING MADE HERE (synthetic only; the vendored Agentic Commerce file is the checkout bundle, read by
interop/commerce/types.py (FU-2885); the delegated payment token's own schema is another file of that release, not
vendored yet (FU-2869), so its shape follows the 2026-04-17 specification's text by hand and is serialised nowhere):
  closed PaymentMandate -> delegated payment token: token_of(verified) from a chain mandates.verify_chain verified:
      the allowance is one_time, its max_amount the closed hop's amount, its currency XTS, its merchant the payee, its
      expiry the closed hop's, and it names the closed leaf's sha-256 (so the token is the mandate's and no other's).
  delegated payment token -> PaymentMandate's payment: payment_of(token) reads the allowance back to the {currency,
      amount, payee} a closed PaymentMandate carries: the deterministic closer (closer.py) alone mints the hop, after
      its Decimal check against the person's open mandate. Nothing here signs or mints.
Every other mode (wst, processor_sandbox, real) is refused before anything is read. Nothing here connects or moves
money."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

AUTHORITY = "none"
SYNTHETIC = "synthetic"
CURRENCY = "XTS"
TOKEN_TYPE = "delegated_payment_token"
NO_ROW = "refused: no row maps {frm} to {to}; the pair is not mappable"
NOT_SYNTHETIC = "refused: the mapping runs in simulation only (synthetic, XTS); {mode} is refused"
PAYMENT_TOKEN = "Agentic Commerce delegated payment token"
CLOSED_PAYMENT = "AP2 closed PaymentMandate"


class Refused(ValueError):
    def __init__(self, why: str, status: int = 422):
        super().__init__(why)
        self.status = status


def _row(frm: str, to: str, kind: str, condition: Optional[str]) -> Dict[str, Any]:
    return {"from": frm, "to": to, "kind": kind, "condition": condition, "authority_effect": AUTHORITY}


ROWS: List[Dict[str, Any]] = [
    _row(CLOSED_PAYMENT, PAYMENT_TOKEN, "conditional",
         "synthetic only; the chain verified first; a one-time allowance of the closed hop's amount, payee and expiry, "
         "naming the closed leaf's sha-256; else refused"),
    _row(PAYMENT_TOKEN, CLOSED_PAYMENT, "conditional",
         "synthetic only; the allowance read back to {currency, amount, payee}; only the deterministic closer mints "
         "the hop, inside the person's open mandate; else refused"),
    _row("Agentic Commerce checkout session", "AP2 closed CheckoutMandate", "conditional",
         "synthetic only; the session's lines become the cart's items (listing id, quantity, unit amount in minor "
         "units) and its total the cart's total; only the closer mints the hop, inside the open mandate"),
    _row("AP2 OpenPaymentMandate", PAYMENT_TOKEN, "unsupported",
         "an open mandate is a person's limits, not a payment: a token is minted only from a closed hop"),
    _row("AP2 OpenCheckoutMandate", "Agentic Commerce checkout session", "unsupported",
         "an open mandate is a person's limits, not a cart: a session is made by its buyer or an agent preparing it"),
    _row("Agentic Commerce refund", "AP2 mandate", "unsupported",
         "AP2 v0.2 has no refund mandate: a refund is its own act (commerce.refund, a person's HIGH approval)"),
    _row("Agentic Commerce dispute", "AP2 mandate", "unsupported",
         "AP2 v0.2 has no dispute mandate: a dispute is a record that moves no money"),
    _row("AP2 IntentMandate", "Agentic Commerce checkout session", "unsupported",
         "AP2 v0.1's IntentMandate is refused (0.2 only, no downgrade)"),
    _row("AP2 CartMandate", "Agentic Commerce checkout session", "unsupported",
         "AP2 v0.1's CartMandate is refused (0.2 only, no downgrade)"),
    _row("Agentic Commerce WST session", "AP2 mandate", "unsupported",
         "a WST session stays inside this instance (OD-P8); AP2 runs in simulation only (synthetic, XTS)"),
]


def lookup(frm: Any, to: Any) -> Dict[str, Any]:
    """The row mapping frm to to when it is lossless or conditional; Refused with the reason otherwise."""
    for r in ROWS:
        if r["from"] == frm and r["to"] == to:
            if r["kind"] == "unsupported":
                raise Refused(f"refused: {frm} to {to} is not mappable: {r['condition']}")
            return dict(r)
    raise Refused(NO_ROW.format(frm=frm, to=to))


def _synthetic(mode: Any) -> None:
    if mode != SYNTHETIC:
        raise Refused(NOT_SYNTHETIC.format(mode=mode), 403)


def token_of(verified: Any, *, checkout_session_id: Any = None) -> Dict[str, Any]:
    """A delegated payment token (its shape by hand, synthetic) from a chain mandates.verify_chain verified, whose
    closed hop is a PaymentMandate."""
    lookup(CLOSED_PAYMENT, PAYMENT_TOKEN)
    closed = (verified or {}).get("closed") if isinstance(verified, dict) else None
    if not isinstance(closed, dict) or closed.get("type") != "PaymentMandate":
        raise Refused("refused: only a verified closed PaymentMandate maps to a delegated payment token")
    _synthetic(closed.get("mode"))
    pay = closed.get("payment") or {}
    if pay.get("currency") != CURRENCY or type(pay.get("amount")) is not int or pay.get("amount") < 0:
        raise Refused("refused: the payment is a whole number of XTS minor units")
    return {"type": TOKEN_TYPE, "mode": SYNTHETIC, "simulated": True,
            "allowance": {"reason": "one_time", "max_amount": pay["amount"], "currency": CURRENCY,
                          "merchant_id": pay.get("payee"), "checkout_session_id": checkout_session_id,
                          "expires_at": closed.get("exp")},
            "mandate_leaf_sha256": verified.get("leaf_sha256")}


def payment_of(token: Any) -> Dict[str, Any]:
    """A delegated payment token read back to the payment a closed PaymentMandate carries (the closer mints the hop)."""
    lookup(PAYMENT_TOKEN, CLOSED_PAYMENT)
    if not isinstance(token, dict) or token.get("type") != TOKEN_TYPE:
        raise Refused("refused: not a delegated payment token")
    _synthetic(token.get("mode"))
    a = token.get("allowance")
    if not isinstance(a, dict) or a.get("reason") != "one_time" or a.get("currency") != CURRENCY \
            or type(a.get("max_amount")) is not int or a["max_amount"] < 0 or not isinstance(a.get("merchant_id"), str):
        raise Refused("refused: the allowance is one_time, of a whole number of XTS minor units, to a merchant")
    return {"currency": CURRENCY, "amount": a["max_amount"], "payee": a["merchant_id"]}
