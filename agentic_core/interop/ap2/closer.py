"""W3328 (AP-29, P17.28; merged round G35) - THE DETERMINISTIC CLOSER: the only maker of a closed hop.

close(open_token, cart_or_payment) reads the person's open mandate as its holder (the key the open hop's cnf names is
this module's: trust.closer_key), checks the closed hop against the open one with Decimal arithmetic over integer minor
units (mandates.check_closed_within: never above max_total or max_amount, only allowed items, the same currency, merchant
and mode), and only then mints the closed hop: an SD-JWT signed by the closer's key, terminal (no cnf), naming its parent
by the sha-256 of the open hop, expiring no later than it. It is a function of its inputs and its key; no model, no
setting and no network is read.

NOT MODEL-CALLABLE: no tool, loop, agent or fabric registration imports this module (an AST guard over agentic_core
proves it; ALLOWED_IMPORTERS names the one later module, AP-30's flows.py, that will). present() makes the key-binding
presentation of the open hop to a merchant (aud) with a fresh nonce. In simulation only (synthetic, XTS)."""
from __future__ import annotations

import secrets
from typing import Any, Dict, Optional

from agentic_core.interop.ap2 import mandates, sdjwt, trust

ALLOWED_IMPORTERS = ("agentic_core/interop/ap2/flows.py",)


def close(open_token: Any, *, cart: Optional[Dict[str, Any]] = None, payment: Optional[Dict[str, Any]] = None,
          now: Optional[int] = None) -> str:
    t = mandates._now() if now is None else now
    open_c = mandates.read_open_as_closer(open_token, t)
    kind = mandates.OPEN[open_c["type"]]
    body: Dict[str, Any] = {"type": kind, "ap2_version": mandates.VERSION, "mode": open_c["mode"],
                            "merchant": open_c["merchant"], "parent": mandates.parent_digest(open_token)}
    disclose = {"cart": cart} if kind == "CheckoutMandate" else {"payment": payment}
    if (kind == "CheckoutMandate" and payment is not None) or (kind == "PaymentMandate" and cart is not None):
        raise mandates.Refused("refused: a checkout closes with a cart, a payment with a payment", 422)
    mandates.check_closed_within(open_c, {**body, **disclose})
    return sdjwt.issue(trust.closer_key(), typ=mandates.TYP, claims=body, disclose=disclose, iat=t,
                       exp=open_c["expires_at"])


def present(open_token: Any, *, aud: str, now: Optional[int] = None) -> Dict[str, str]:
    """The open hop presented to a merchant with key binding: (the presentation, the nonce used)."""
    t = mandates._now() if now is None else now
    mandates.read_open_as_closer(open_token, t)
    nonce = secrets.token_urlsafe(16)
    return {"presented": sdjwt.present(open_token, trust.closer_key(), aud=aud, nonce=nonce, iat=t), "nonce": nonce}
