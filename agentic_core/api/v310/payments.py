"""
Payments — honest, launch-ready rails.

Safety model (NEVER moves real money autonomously):
- mode "simulation": no STRIPE_SECRET_KEY → clearly-labelled simulated sessions.
- mode "test":       an explicit test key (sk_test_… or rk_test_…, W3200) → Stripe TEST sessions, no real charge.
- mode "live_gated": any other key (sk_live_…, rk_live_…, any unknown shape; W3200) without the FULL triple gate → charges refused.
- mode "live":       requires ALL THREE: REAL_MONEY_ENABLED=True in code (a reviewed code change,
  currently False — the Owner's standing constraint) + a live key + STRIPE_LIVE_ENABLED=true.
  While the code constant is False, live charging is structurally unreachable (W331).

WST balances are read from the real Capital Fund — never fabricated. The previous
version returned a hardcoded wallet and `stripe_connected: True`; that has been removed.
"""
import os
import re
import uuid
from decimal import Decimal
from typing import Union

from fastapi import APIRouter, Depends, HTTPException, Request
from agentic_core.auth.core import get_current_user, user_can_access   # F04 (W1974)
from pydantic import BaseModel, StrictFloat, StrictInt, StrictStr

router = APIRouter(prefix="/payments", tags=["Economic Sovereignty"])


#  W3200 - A PROVIDER KEY IS TEST MODE ONLY WHEN IT SAYS SO; EVERY OTHER KEY IS REFUSED WHILE REAL MONEY IS OFF. _mode
#  classed a key as live only when it began "sk_live_" and every other non-empty key as test, so a restricted live
#  key ("rk_live_..."), a padded or mixed-case live key, or any key of an unknown shape was handed to the provider as
#  if it were a test key and could open a real live Checkout session while REAL_MONEY_ENABLED was False. Keys are now
#  classed by an allow-list: only an explicit test key ("sk_test_" or "rk_test_", exactly, unpadded) is test mode.
#  Any other non-empty key is a live-mode key, and with REAL_MONEY_ENABLED off every money operation through a
#  provider is refused by require_money_allowed() before any provider call. The key is never logged or echoed: a
#  refusal names only its class. Stripe is the only provider this module (or any other) calls.
TEST_KEY_PREFIXES = ("sk_test_", "rk_test_")
#  review 1 of W3200: the whole key is matched, not only its start - an explicit test prefix followed by plain ASCII
#  letters and digits only, so an embedded newline, a control character, a space or a non-ASCII lookalike in the body
#  of a "sk_test_" key does not count as test
_TEST_KEY = re.compile(r"(?:sk|rk)_test_[A-Za-z0-9]+", re.ASCII)
REAL_MONEY_OFF_REFUSAL = ("Real money is off: REAL_MONEY_ENABLED is False in agentic_core/economy/owner_payments.py, "
                          "and a {cls} is configured, so nothing was charged, paid out, refunded or transferred and no "
                          "session was created.")
#  reached only once the Owner has turned REAL_MONEY_ENABLED on in code: the key or STRIPE_LIVE_ENABLED still says no
REAL_MONEY_NOT_ON_FOR_KEY = ("Nothing was charged, paid out, refunded or transferred and no session was created: a {cls} "
                             "is configured, and real money needs REAL_MONEY_ENABLED on in code, a live-mode key and "
                             "STRIPE_LIVE_ENABLED=true together.")


def key_class(key) -> str:
    """'none' (no key), 'test' (an explicit test key, by the allow-list) or 'live' (every other key). Never returns
    or records the key itself."""
    if not isinstance(key, str) or key == "":
        return "none"
    return "test" if key.startswith(TEST_KEY_PREFIXES) and key == key.strip() and _TEST_KEY.fullmatch(key) else "live"


_CLASS_NAMES = {"none": "an empty key", "test": "a test-mode key", "live": "a live-mode key"}


class RealMoneyOff(HTTPException):
    """W3200 - a money operation refused because real money is off and the key is not an explicit test key."""


def require_money_allowed(key=None) -> str:
    """THE single guard every provider money operation (checkout, charge, payout, refund, transfer) calls first, before
    any network call. Returns the provider mode it may run in: 'test' for an explicit test key, 'live' only when
    REAL_MONEY_ENABLED is True in code and STRIPE_LIVE_ENABLED=true with a live-mode key. Raises RealMoneyOff (403)
    otherwise, naming only the key's class. With no key given it reads STRIPE_SECRET_KEY; an empty key is refused.
    It classifies the key itself, so nothing that stands in for _mode can open it."""
    if key is None:
        key = os.getenv("STRIPE_SECRET_KEY", "")
    cls = key_class(key)
    if cls == "test":
        return "test"
    from agentic_core.economy.owner_payments import REAL_MONEY_ENABLED
    if REAL_MONEY_ENABLED and cls == "live" and os.getenv("STRIPE_LIVE_ENABLED", "false").lower() == "true":
        return "live"
    if not REAL_MONEY_ENABLED:
        raise RealMoneyOff(status_code=403, detail=REAL_MONEY_OFF_REFUSAL.format(cls=_CLASS_NAMES[cls]))
    raise RealMoneyOff(status_code=403, detail=REAL_MONEY_NOT_ON_FOR_KEY.format(cls=_CLASS_NAMES[cls]))


def _mode() -> str:
    key = os.getenv("STRIPE_SECRET_KEY", "")
    cls = key_class(key)        # W3200: by the allow-list - only an explicit test key is test mode
    if cls == "none":
        return "simulation"
    if cls == "test":
        return "test"
    # W331 / W3200 - every other key (sk_live_, rk_live_, padded, mixed-case, unknown) is a live-mode key. The
    # platform-wide MASTER gate governs above the env switches: while REAL_MONEY_ENABLED is False in code (the
    # Owner's standing constraint - flipping it is a CODE change the Owner reviews, not an env tweak), live charging
    # is structurally unreachable even with both Stripe switches set.
    from agentic_core.economy.owner_payments import REAL_MONEY_ENABLED
    if not REAL_MONEY_ENABLED:
        return "live_gated"
    return "live" if os.getenv("STRIPE_LIVE_ENABLED", "false").lower() == "true" else "live_gated"


def _stripe():
    try:
        import stripe
        #  review 2 of W3200: the provider module's global key is never set. It was set here from STRIPE_SECRET_KEY,
        #  unchecked, on every call (/status included), so any provider call that left out api_key would have used
        #  whatever key was configured, a live one included, outside the guard. Each call carries the checked key.
        return stripe
    except Exception:
        return None


def _wst_available(strict: bool = False):
    """The fund's available WST, and WHY it may be wrong: `(value, unreadable_reason)`.

    W577 (FU-395/FU-298) — `available` is the one figure a partial read OVERSTATES: an unreadable
    tail is dropped allocations, so less is spoken for than the store really records. This function
    returned that number bare, and `create-session` compared a price against it and answered
    "settled". A balance used to AUTHORISE something is read strictly: a payment recorded as settled
    against a balance that may not exist is the same defect as a write over an unreadable store, and
    virtual WST does not make the record of it any less false.
    """
    try:
        from agentic_core.api.capital_fund import _load_fund
        fund = _load_fund(strict=strict)
        return fund.get("available"), fund.get("store_incomplete")
    except Exception as e:
        return None, f"the capital fund could not be read ({e.__class__.__name__}: {e})"


#  W1686 (FU-1987) - REAL CHARGES ARE OFF IN CODE, AND WHETHER THEY ARE EVER TAKEN IS THE OWNER'S TO DECIDE. The route
#  said that one setting enables real charges ("Set STRIPE_LIVE_ENABLED=true to enable real charges"), and its status
#  and payout notes named the same setting. It does not: while REAL_MONEY_ENABLED is False in
#  agentic_core/economy/owner_payments.py, _mode answers live_gated for a live key whatever STRIPE_LIVE_ENABLED says,
#  and turning the constant on is a reviewed code change, the Owner's decision, which no setting makes. So no message
#  here names a setting as the way to real charges or payouts: each says they are off in code and the Owner's to
#  decide. The sentences are true while the constant is False, which test_w1686 holds beside them. No switch changes.
REAL_CHARGES_OFF = ("Real charges are off in code: REAL_MONEY_ENABLED is False in agentic_core/economy/"
                    "owner_payments.py, and no setting turns them on. Whether real charges are ever taken is the "
                    "Owner's to decide.")
PAYOUT_SIMULATED = ("Payout simulated: no real money moved. Real payouts are off in code as real charges are "
                    "(REAL_MONEY_ENABLED is False, and no setting turns them on); whether either is ever made is the "
                    "Owner's to decide.")

_NOTES = {
    "simulation": "No STRIPE_SECRET_KEY set — sessions are clearly-labelled simulations; no real money.",
    "test": "Stripe TEST mode — real Stripe sessions, but no real charges.",
    "live_gated": "A live-mode key is present, but nothing is charged. " + REAL_CHARGES_OFF,
    #  reached only once the Owner has turned REAL_MONEY_ENABLED on in code; it names all three, never one setting
    "live": ("LIVE: real charges are on, by the Owner's decision: REAL_MONEY_ENABLED is True in code (a reviewed code "
             "change), with a live key and STRIPE_LIVE_ENABLED=true."),
}


#  W1686 (FU-1987) - POUNDS BECOME PENCE BY INTEGER ARITHMETIC. The amount was int(max(amount_gbp, 0) * 100), a float
#  multiplied: 19.99 * 100 is 1998.9999999999998 in binary floating point, so int() asked Stripe for 1998 pence for
#  £19.99, and a negative amount was made 0 in silence. The amount is now read as decimal digits: text as sent, or a
#  JSON number, which arrives here already parsed to a float or an int, by its shortest decimal form (repr, written
#  out in full by Decimal's format and never rounded). For any amount of pounds and pence that form is the amount as
#  written (up to fifteen significant digits read back exactly); a literal of more digits is read as the number it
#  parsed to, and 0.30000000000000004 is refused as finer than a penny. The digits are counted as pounds times 100
#  plus the pence, both integers. An amount below zero, one with more than two decimal places (trailing zeros aside),
#  and anything that is not digits with at most one point are refused (422), each in its own sentence, and nothing is
#  charged or created. Zero, however written ("0", "0.00", "-0"), is 0 pence; create-session refuses a card session
#  for nothing, an amount not given included, in a sentence of its own.
_POUNDS = re.compile(r"([0-9]{1,9})(?:\.([0-9]+))?")
NEGATIVE_AMOUNT = ("The amount in pounds is below zero. A payment is never a negative sum, so nothing was charged and "
                   "no session was created.")
FINER_THAN_A_PENNY = ("The amount in pounds has more than two decimal places, and a penny is the smallest amount: "
                      "write it as, for example, 12.34. Nothing was charged and no session was created.")
NOT_AN_AMOUNT = ("The amount in pounds is not pounds and pence written in digits, such as 12.34 or 12, with at most "
                 "nine digits before the point. Nothing was charged and no session was created.")
NO_AMOUNT = ("The amount in pounds is zero, or none was given. A card payment is never for nothing, so nothing was "
             "charged and no session was created.")


def pence_from_pounds(amount) -> int:
    """An amount in pounds as a whole number of pence, by integer arithmetic alone. Raises ValueError, with the
    sentence that says why, for an amount below zero, one finer than a penny, or one not written in digits. Zero,
    however written, is 0 (a minus sign before zero makes nothing below zero)."""
    if isinstance(amount, bool) or not isinstance(amount, (str, int, float)):
        raise ValueError(NOT_AN_AMOUNT)
    text = (amount if isinstance(amount, str) else format(Decimal(repr(amount)), "f")).strip()
    signed = text.startswith("-")
    m = _POUNDS.fullmatch(text[1:] if signed else text)
    if not m:
        raise ValueError(NOT_AN_AMOUNT)
    pounds, pence = m.group(1), (m.group(2) or "").rstrip("0")
    if signed and (pounds.strip("0") or pence):
        raise ValueError(NEGATIVE_AMOUNT)
    if len(pence) > 2:
        raise ValueError(FINER_THAN_A_PENNY)
    return int(pounds) * 100 + int(pence.ljust(2, "0"))


class CheckoutSession(BaseModel):
    item_id: str
    price_wst: float = 0.0
    #  W1686 (FU-1987) - pounds as the caller wrote them, text ("12.34") or a JSON number; read by pence_from_pounds
    amount_gbp: Union[StrictStr, StrictInt, StrictFloat] = 0
    user_id: str = "default"
    payment_method: str = "card"   # card | wst_balance


@router.get("/status")
async def payments_status():
    """Truthful payment-rail status — never claims a connection that isn't real."""
    mode = _mode()
    return {
        "mode": mode,
        "stripe_configured": mode in ("test", "live", "live_gated"),
        "stripe_library_installed": _stripe() is not None,
        "live_charges_enabled": mode == "live",
        "wst_available": _wst_available()[0],
        "wst_available_basis": _wst_available()[1],          # W577 (FU-298)
        "note": _NOTES[mode],
    }


NO_WAY_BACK = ("No session was created and nothing was charged: the payment provider sends a payer back to this "
               "platform's own address, and this request came to none this platform is configured to serve its pages "
               "on (WORKSTATION_PAGE_ORIGINS on the release machine; localhost, 127.0.0.1 or [::1] elsewhere).")


def return_addresses(request: Request) -> dict:
    """W1975 (F05) - where the payment provider sends a payer back after paying or cancelling: the platform's own
    address, never a fixed outside one. Real charges stay off in code (REAL_MONEY_ENABLED); this names only the way back.
    Review (F05): the address is chosen ONLY from an allow-list, never taken from what a request says of itself. A Host
    header, an Origin header or a forwarded header is the caller's to write, and the local request guard lets an IP
    address or a one-label name through as Host, so the request's own origin, unchecked, could send a payer to any
    address the caller names. The allow-list is the request guard's configuration: on the release machine the page
    origins it is given (WORKSTATION_PAGE_ORIGINS), elsewhere the local origins (localhost, 127.0.0.1, [::1]). The page's
    Origin, then the address the request came to, is used when it is on that list; on the release machine its first
    page origin otherwise. None on the list: refused (409), before the provider is asked anything."""
    from agentic_core import request_guard as _rg
    state = _rg.guard_state()
    allowed = list(state.origins) if state.on else []

    def _listed(o):
        return (o in allowed) if state.on else _rg.is_local_origin(o)
    for given in (request.headers.get("origin"), str(request.base_url).rstrip("/")):
        o = _rg.normal_origin(given or "")
        if o and _listed(o):
            return {"success_url": f"{o}/checkout/success", "cancel_url": f"{o}/checkout/cancel"}
    if allowed:
        return {"success_url": f"{allowed[0]}/checkout/success", "cancel_url": f"{allowed[0]}/checkout/cancel"}
    raise HTTPException(status_code=409, detail=NO_WAY_BACK)


@router.post("/create-session")
async def create_checkout_session(session: CheckoutSession, request: Request):
    mode = _mode()

    # Pay from the virtual WST balance (Capital Fund) — always available, no real money.
    if session.payment_method == "wst_balance":
        # W577 (FU-395) — strict: an unreadable fund REFUSES rather than settling against a figure
        # that is overstated by exactly the allocations it could not read.
        from agentic_core.config import StoreUnavailable
        try:
            bal, _why = _wst_available(strict=True)
        except StoreUnavailable as e:
            raise HTTPException(
                status_code=503,
                detail=f"{e}; nothing was settled, because the available balance could not be "
                       f"established and the figure a partial read gives is OVERSTATED") from None
        ok = bal is not None and bal >= session.price_wst
        return {"mode": "wst_ledger", "status": "settled" if ok else "insufficient",
                "wst_available": bal, "price_wst": session.price_wst, "currency": "WST (virtual)",
                "balance_basis": ("the whole recorded fund" if not _why else _why)}

    #  W1686 (FU-1987) - the amount is read first, in every mode: below zero, finer than a penny, not written in
    #  digits, or nothing at all is refused (422) with nothing charged or created; Stripe is sent the pence counted here
    try:
        pence = pence_from_pounds(session.amount_gbp)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from None
    if pence < 1:
        raise HTTPException(status_code=422, detail=NO_AMOUNT)

    if mode == "live_gated":
        #  W1686 (FU-1987) - no setting is named as the way to real charges: they are off in code, the Owner's to decide
        raise HTTPException(status_code=403, detail=("A live-mode key is present, but nothing was charged and no "
                                                     "session was created. " + REAL_CHARGES_OFF))

    if mode in ("test", "live"):
        #  W3200: the single guard, before any provider call. It classifies the key itself, so a mode that says
        #  "test" for a key that is not an explicit test key is refused here (403), naming only the key's class
        #  review 1 of W3200: the key the guard checked is the one the provider is sent (api_key on the call), so a key
        #  swapped in the environment or on the provider's module between the check and the call is never used
        checked_key = os.getenv("STRIPE_SECRET_KEY", "")
        mode = require_money_allowed(checked_key)
        s = _stripe()
        if s is None:
            return {"mode": f"stripe_{mode}", "status": "unavailable",
                    "error": "stripe library not installed — run: pip install stripe"}
        back = return_addresses(request)     # review (F05): from the allow-list, before the provider is asked
        try:
            cs = s.checkout.Session.create(
                mode="payment",
                line_items=[{"price_data": {"currency": "gbp",
                    "product_data": {"name": session.item_id},
                    "unit_amount": pence}, "quantity": 1}],     # W1686 (FU-1987): whole pence, counted in integers
                **back,     # W1975 (F05): the platform's own origin, never a fixed outside one
                api_key=checked_key,    # review 1 of W3200: the checked key, never one read again after the guard
            )
            return {"mode": f"stripe_{mode}", "status": "session_created",
                    "session_id": cs.get("id"), "payment_url": cs.get("url")}
        except Exception as e:
            return {"mode": f"stripe_{mode}", "status": "error", "error": str(e)[:160]}

    # simulation
    return {"mode": "simulation", "status": "simulated_session",
            "tx_ref": f"SIM-{uuid.uuid4().hex[:8].upper()}", "payment_url": None,
            "note": "Simulated — set a Stripe test key (sk_test_…) for real test sessions. No real money."}


@router.get("/wallet/{user_id}")
async def get_wallet(user_id: str, user: dict | None = Depends(get_current_user)):
    """This user's own WST balance — not the platform's pool.

    W401 - this reported `wst_available` from the CAPITAL FUND, which is a platform-level pool, and
    ignored user_id entirely. Every id, including ones with no account at all, came back with the
    same figure (10,000,000 WST at the time of writing) presented as that user's wallet. The number
    was real; the attribution was not, which is the more dangerous kind of wrong.

    The per-user ledger already existed and was already used for marketplace purchases. It is used
    here now: an unknown user gets null and known_user false, never a balance they do not have.
    The platform pool is still reported, under a name that cannot be mistaken for the user's money.

    F04 (W1974; found by test_w1719_'s user_id recipe) - another person's wallet is answered exactly as an id with no
    ledger (known_user false, no balance): with sign-in on, a person reads only their own (an administrator any).
    """
    mode = _mode()
    report = None
    _unread3201 = _fix3201 = None
    try:
        from agentic_core.commercial.token_ledger import TokenLedger
        if user_can_access(user if isinstance(user, dict) else None, user_id):          # F04 (W1974)
            from agentic_core.commercial.token_ledger import key_for as _key2707
            _l2707 = TokenLedger()
            _unread3201, _fix3201 = _l2707.load_error, _l2707.repair_note()
            #  review 2 of W2707 - the caller's own wallet by their account, never an earlier account's under the name
            report = _l2707.get_ledger_report(_key2707(user_id, user if isinstance(user, dict) else None,
                                                       _l2707.ledgers))
    except Exception:
        report = None
    if _unread3201:
        #  W3201 (review) - an unreadable wallet store is not "no wallet": say it could not be read
        raise HTTPException(status_code=503, detail=(
            f"The wallet store could not be read whole ({_unread3201}); no balance is reported and nothing was spent. "
            f"{_fix3201}."))
    known = isinstance(report, dict) and "balance" in report
    return {
        "user_id": user_id,
        "known_user": known,
        "wst_balance": report["balance"] if known else None,
        "tier": report.get("tier") if known else None,
        "currency": "WST (virtual)",
        "platform_capital_fund_available": _wst_available()[0],
        "platform_capital_fund_incomplete": _wst_available()[1],   # W577 (FU-298)
        "payment_mode": mode,
        "stripe_configured": mode in ("test", "live", "live_gated"),
        "note": ("wst_balance is this user's own ledger balance and is null when they have no "
                 "ledger. platform_capital_fund_available is the PLATFORM pool, not this user's "
                 "money."),
    }

@router.get("/wallet/{user_id}/v2")
async def get_wallet_v2(user_id: str, user: dict | None = Depends(get_current_user)):
    """Back-compat alias for the prior wallet path."""
    return await get_wallet(user_id, user)


@router.post("/payout")
async def request_payout(user_id: str, amount: float):
    mode = _mode()
    if mode == "live":
        mode = require_money_allowed()          # W3200: the single guard, even for a prepared (unexecuted) intent
    if mode != "live":
        #  W1686 (FU-1987) - no setting is named as the way to real payouts: they are off in code, the Owner's to decide
        return {"status": "simulated", "mode": mode, "user_id": user_id, "amount": amount, "note": PAYOUT_SIMULATED}
    # Even in live mode we do NOT auto-execute a real payout: that needs Stripe
    # Connect setup and an explicit Owner action. We return a prepared intent only.
    return {"status": "prepared", "mode": "live", "user_id": user_id, "amount": amount,
            "note": "Live payout prepared — execution requires Stripe Connect configuration by the Owner."}
