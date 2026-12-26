"""W3328 (AP-29, P17.28; merged round G35) - AP2 MANDATES (v0.2) AS SD-JWT CHAINS, ON STAND-IN TEST ROOTS, IN SIMULATION.

THE FOUR KINDS: OpenCheckoutMandate -> CheckoutMandate (closed), OpenPaymentMandate -> PaymentMandate (closed). They are
v0.2's four IN THIS PLATFORM'S OWN SHAPE: the published v0.2 types name other members (vct, a list of constraints,
checkout_jwt and the rest) and join a chain another way, so the official SDK refuses ours as its types and ours refuses
its chain, while the SD-JWT itself agrees both ways (W3498, FU-2886's run). DEVIATIONS (below, and the register's AP2
row, word for word) names each difference with its reason; nothing is exchanged with anyone, and P17.44 and any outside
peer (P17.38, FU-3482) wait until each is aligned: no route, tool or job of this platform hands a mandate to a party.
An OPEN hop carries cnf (the deterministic closer's key, closer.py) and its constraints; a CLOSED hop is
terminal (no cnf), signed by the key its open hop's cnf names, and names its parent by the sha-256 of the open hop's
issuer part. A receipt binds the sha-256 of the closed leaf. v0.1's IntentMandate and CartMandate, a mandate that names
no ap2_version (as the published types do not), and any ap2_version but 0.2 are each refused, each for its own reason
(the register's downgrade policy).

NO AGENT, MODEL OR PEER SIGNS ANY MANDATE (S-7). The Shopping Agent only PROPOSES a cart (propose_cart: a record of
words, signed by no one). A person's OPEN mandate is signed only by sign_open():
  * only from the trusted surface's route (agentic_core/api/ap2_surface.py), which alone holds SURFACE: any other
    caller (a tool, a loop, an agent, a test that does not pass it) is refused, and the guard proves no other module
    names SURFACE or sign_open;
  * by a PERSON (checkout.person: never an agent, a model, a loop, a peer, the biobus or a machine; never a review
    account), the claims naming that person;
  * with a person's exact approval ap2.mandate.sign (W2111 item 10: HIGH, commerce_high: a person approves and the
    Board ratifies another person's approval; single use; at most 24 hours) whose args carry the unsigned claims and
    their digest sha256(JCS(claims)), checked at signing: a digest that differs by one byte is refused;
  * signed with the person's own key (trust.person_key, under data/, 0600), certified by the stand-in test root.
The token carries approved_digest; every verification recomputes it from the claims the token discloses, so a mandate
never says more than the person approved. A closed hop never widens its open hop (closer.py and verify_chain: Decimal
arithmetic over integer minor units; the currency, the merchant, the items and the mode the same; the expiry no later).

SIMULATION ONLY: the mode is synthetic (XTS) in every mandate; wst and real are refused (OD-P7). Nothing here connects,
publishes or moves money."""
from __future__ import annotations

import datetime
import hashlib
import re
from decimal import Decimal
from typing import Any, Callable, Dict, List, Optional

from agentic_core.interop.ap2 import sdjwt, trust

VERSION = "0.2"
TYP = "dc+sd-jwt"
ACTION = "ap2.mandate.sign"
EXECUTOR = "interop.ap2.surface"
PROTOCOL = "AP2"
OPEN = {"OpenCheckoutMandate": "CheckoutMandate", "OpenPaymentMandate": "PaymentMandate"}
CLOSED = tuple(OPEN.values())
V01 = ("IntentMandate", "CartMandate")
MODE = "synthetic"
CURRENCY = "XTS"
MAX_HOURS = 24
NONCES = ("interop", "ap2", "nonces.json")
KEEP_NONCE = 600
V01_REFUSED = "refused: AP2 v0.1's IntentMandate and CartMandate are not accepted (0.2 only, no downgrade)"
#  G160 (FU-3450): each refusal says its own reason; a mandate that names no version is not called v0.1
NO_VERSION = ("refused: the mandate names no ap2_version; only this platform's own mandates, which name 0.2, are read here "
              "(an AP2 0.2 mandate in the published shape is not: DEVIATIONS)")
OTHER_VERSION = "refused: the mandate names another ap2_version; only 0.2 is accepted (no downgrade)"
#  G160 (FU-3450) - WHAT DIFFERS FROM THE PUBLISHED v0.2 (code/sdk/schemas/ap2 at the register's commit, and the SDK's
#  chain), each with its reason: (name, difference, reason). Every member the official SDK missed in our mandates (the
#  kept run, docs/ci_live_runs_2026-12-26.json) is in one of these. An item leaves this list only by being aligned.
DEVIATIONS = (
    ("kind", "a mandate names its kind and version in `type` and `ap2_version`; the published types name both in `vct`",
     "written from the design's text before the published files were read; the type is part of the claims a person approves "
     "and signs by digest, so it is changed with the rest, once, and not member by member"),
    ("constraints", "an open mandate's `constraints` is one object (currency, a most, and the items or the payee); published, "
                    "it is a list of typed constraints (line items with quantities, allowed merchants and payees, amount "
                    "range, budget, recurrence and others)",
     "one object with one most is what the closer checks whole; the published list allows kinds this platform holds to no "
     "check, and an unchecked constraint would let a mandate mean more than the person read"),
    ("checkout", "a closed checkout carries its `cart`; published, it carries `checkout_jwt` (the merchant's own signed "
                 "checkout) and `checkout_hash`",
     "no merchant signs anything here: every seller is this instance's own simulation, so there is no merchant's token to carry"),
    ("payment", "a closed payment carries `payment` {currency, amount, payee}; published, it carries `transaction_id`, `payee` "
                "(an object with a name), `payment_amount` and `payment_instrument`",
     "no payment instrument exists here (real money is refused, P17.45), and the transaction id is the hash of the "
     "checkout_jwt there is none of"),
    ("our own members", "`mode` and `merchant` are in every mandate, `person`, `expires_at`, `approved_digest` and `key_cert` in an "
                        "open one, and in no published type",
     "they hold this platform's rules: synthetic only, the named person, and never more than the person approved; they stay, "
     "as added members, when the rest is aligned"),
    ("chain", "a closed hop's typ is `dc+sd-jwt` and it names its parent by a sha-256 (`parent`); published, hops are joined by "
              "`~~`, the first is not typed `dc+sd-jwt`, a later hop's typ is `kb+sd-jwt` and it binds the one before by "
              "`sd_hash`, and every hop's members stand inside `delegate_payload`",
     "each hop is read by itself with its own key, strictly; the joined form needs a second reader, written when there is a "
     "party to read it"),
    ("receipt", "a receipt is {receipt_id, leaf_sha256, mode}; published, it is a status, `iss`, `iat`, `reference` and an order's or a "
                "payment's id",
     "the receipt is this instance's own record that a simulated flow ended; it is issued to no one"),
)
NOT_SURFACE = ("refused: a person's mandate is signed only through the trusted surface's route; no other path (a tool, "
               "a loop, an agent, a model or a peer) signs one")


class Refused(ValueError):
    def __init__(self, why: str, status: int = 409):
        super().__init__(why)
        self.status = status


class _Surface:
    """The trusted surface's mark: held by agentic_core/api/ap2_surface.py alone (the guard proves it)."""
    __slots__ = ()


SURFACE = _Surface()


def _now() -> int:
    return int(datetime.datetime.now(datetime.timezone.utc).timestamp())


def digest(claims: Any) -> str:
    from agentic_core.ops import approvals
    return approvals.digest(claims)


def _int(v: Any, what: str) -> int:
    if type(v) is not int or v < 0:
        raise Refused(f"refused: {what} is a whole number of minor units", 422)
    return v


def check_version(claims: Any) -> None:
    if not isinstance(claims, dict):
        raise Refused("refused: a mandate's claims are an object", 422)
    named = claims.get("ap2_version")
    if claims.get("type") in V01 or isinstance(named, str) and re.match(r"0\.1(?:\.|\Z)", named):
        raise Refused(V01_REFUSED, 422)
    if "ap2_version" not in claims:
        raise Refused(NO_VERSION, 422)
    if named != VERSION:
        raise Refused(OTHER_VERSION, 422)


def check_open_claims(c: Any) -> Dict[str, Any]:
    """The unsigned claims of an open mandate, read strictly."""
    check_version(c)
    keys = {"type", "ap2_version", "mode", "person", "merchant", "constraints", "expires_at"}
    if set(c) != keys or c["type"] not in OPEN:
        raise Refused("refused: an open mandate is {type, ap2_version, mode, person, merchant, constraints, "
                      "expires_at} of OpenCheckoutMandate or OpenPaymentMandate", 422)
    if c["mode"] != MODE:
        raise Refused("refused: AP2 runs in simulation only (synthetic, XTS); WST and real money are refused", 403)
    k = c["constraints"]
    if c["type"] == "OpenCheckoutMandate":
        if not isinstance(k, dict) or set(k) != {"currency", "max_total", "items"} or not isinstance(k["items"], list) \
                or not 1 <= len(k["items"]) <= 20 or not all(isinstance(i, str) and 0 < len(i) <= 80 for i in k["items"]):
            raise Refused("refused: an open checkout's constraints are {currency, max_total, items}", 422)
        _int(k["max_total"], "max_total")
    else:
        if not isinstance(k, dict) or set(k) != {"currency", "max_amount", "payee"} or k["payee"] != c["merchant"]:
            raise Refused("refused: an open payment's constraints are {currency, max_amount, payee (the merchant)}",
                          422)
        _int(k["max_amount"], "max_amount")
    if k["currency"] != CURRENCY:
        raise Refused("refused: a mandate's currency is XTS (synthetic); never WST or a real currency", 422)
    if type(c["expires_at"]) is not int:
        raise Refused("refused: expires_at is an integer instant", 422)
    if not isinstance(c["person"], str) or not isinstance(c["merchant"], str):
        raise Refused("refused: a mandate names its person and its merchant", 422)
    return c


def approval_args(claims: Dict[str, Any]) -> Dict[str, Any]:
    """What the person approves: the unsigned claims themselves and their digest sha256(JCS(claims))."""
    return {"claims": claims, "claims_digest": digest(claims)}


def execution(claims: Dict[str, Any], approval_id: Any) -> Dict[str, Any]:
    from agentic_core.ops import approvals
    env = approvals.machine_environment()[0]
    args = approval_args(claims)
    targets = [args["claims_digest"]]
    return {"action_id": ACTION, "targets": targets, "args": args, "approval_id": approval_id,
            "digest": approvals.execution_digest(ACTION, targets, args, env), "executor": EXECUTOR}


def propose_cart(*, by: Any, merchant: Any, items: Any) -> Dict[str, Any]:
    """THE SHOPPING AGENT'S ONLY ACT: a proposed cart, words for a person to read. Signed by no one; mints nothing."""
    return {"proposed_by": str(by)[:60], "merchant": merchant, "items": items, "signed": False,
            "said": "a proposal only: a person signs an open mandate on the trusted surface, or nothing happens"}


def sign_open(claims: Any, *, principal: Any, approval_id: Any, surface: Any, now: Optional[int] = None) -> str:
    """A person's open mandate, signed with their key, ONLY through the trusted surface and ONLY with a person's exact
    approval of these very claims (see the module's rules). Refused otherwise, and nothing is signed."""
    from agentic_core.interop import stop
    from agentic_core.interop.commerce import checkout
    from agentic_core.ops import approvals
    if surface is not SURFACE:
        raise Refused(NOT_SURFACE, 403)
    try:
        label, _acct = checkout.person(principal)
    except checkout.Refused as r:
        raise Refused(str(r), 403) from None
    c = check_open_claims(claims)
    t = _now() if now is None else now
    if c["person"] != label:
        raise Refused("refused: a person signs only their own mandate", 403)
    if not t < c["expires_at"] <= t + MAX_HOURS * 3600:
        raise Refused("refused: a mandate expires within 24 hours", 422)
    why = stop.refusal(protocol=PROTOCOL, entity=c["merchant"])
    if why:
        raise Refused(why, 423)
    try:
        approvals.claim_exact(execution(c, approval_id))
    except approvals.Refused as r:
        raise Refused(f"refused: {r.code}: {r.reason}", 403) from None
    cert = trust.certify(label, t)
    visible = {"type": c["type"], "ap2_version": VERSION, "mode": c["mode"], "person": label,
               "merchant": c["merchant"], "key_cert": cert, "approved_digest": digest(c)}
    return sdjwt.issue(trust.person_key(label), typ=TYP, claims=visible, iat=t, exp=c["expires_at"],
                       disclose={"constraints": c["constraints"], "expires_at": c["expires_at"]},
                       cnf_jwk=trust.closer_jwk())


def _unverified_payload(token: str) -> Dict[str, Any]:
    try:
        jws = token.split("~", 1)[0]
        p = sdjwt._json(sdjwt.unb64u(jws.split(".")[1]))
    except (sdjwt.Refused, IndexError, AttributeError):
        raise Refused("refused: not a mandate") from None
    if not isinstance(p, dict):
        raise Refused("refused: not a mandate")
    return p


def _open_claims(token: Any, now: int, **verify_kw: Any) -> Dict[str, Any]:
    if not isinstance(token, str):
        raise Refused("refused: not a mandate")
    head = _unverified_payload(token)
    check_version(head)
    try:
        signer = trust.certified_key(head.get("key_cert"), now)
        out = sdjwt.verify(token, signer["pub"], typ=TYP, now=now, **verify_kw)
    except (sdjwt.Refused, trust.Refused) as r:
        raise Refused(str(r), 403) from None
    check_version(out)
    if out.get("type") not in OPEN:
        raise Refused("refused: not an open mandate", 403)
    if out.get("person") != signer["sub"]:
        raise Refused("refused: the mandate's person is not the one its key is certified to", 403)
    claims = {"type": out["type"], "ap2_version": out["ap2_version"], "mode": out.get("mode"),
              "person": out["person"], "merchant": out.get("merchant"), "constraints": out.get("constraints"),
              "expires_at": out.get("expires_at")}
    check_open_claims(claims)
    if out.get("approved_digest") != digest(claims) or claims["expires_at"] != out.get("exp"):
        raise Refused("refused: the mandate says more than (or other than) what the person approved", 403)
    if not trust.same_key((out.get("cnf") or {}).get("jwk"), trust.closer_jwk()):
        raise Refused("refused: an open mandate binds the deterministic closer's key, and no other", 403)
    return {**claims, "cnf": out["cnf"]}


def read_open_as_closer(token: Any, now: int) -> Dict[str, Any]:
    """The closer reads an open mandate it holds (no key binding to itself)."""
    return _open_claims(token, now, as_holder=trust.closer_jwk())


def seen(aud: str, nonce: str) -> bool:
    """Whether this audience's nonce was presented already; records it when not (the replay store, 10 minutes)."""
    from agentic_core.config import atomic_write_json, data_path, read_json_strict, store_lock
    p = data_path(*NONCES)
    p.parent.mkdir(parents=True, exist_ok=True)
    k = hashlib.sha256(f"{aud}\n{nonce}".encode("utf-8")).hexdigest()
    t = _now()
    with store_lock(p):
        d = read_json_strict(p, {}, dict)
        d = {x: at for x, at in d.items() if type(at) is int and t - at <= KEEP_NONCE}
        if k in d:
            return True
        d[k] = t
        atomic_write_json(p, d)
    return False


def check_closed_within(open_c: Dict[str, Any], closed: Dict[str, Any]) -> None:
    """A closed hop never widens its open hop: Decimal arithmetic over integer minor units."""
    k = open_c["constraints"]
    if closed.get("mode") != open_c["mode"] or closed.get("merchant") != open_c["merchant"]:
        raise Refused("refused: a closed hop keeps its open hop's mode and merchant", 403)
    if open_c["type"] == "OpenCheckoutMandate":
        cart = closed.get("cart")
        if not isinstance(cart, dict) or set(cart) != {"currency", "total", "items"} or cart["currency"] != k["currency"]:
            raise Refused("refused: the cart is {currency, total, items} in the open mandate's currency", 403)
        items = cart["items"]
        if not isinstance(items, list) or not items:
            raise Refused("refused: a cart has items", 403)
        total = Decimal(0)
        for it in items:
            if not isinstance(it, dict) or set(it) != {"id", "quantity", "unit_amount"} or it["id"] not in k["items"]:
                raise Refused("refused: a cart item is one the open mandate allows", 403)
            total += Decimal(_int(it["quantity"], "a quantity")) * Decimal(_int(it["unit_amount"], "a unit amount"))
        if Decimal(_int(cart["total"], "the total")) != total:
            raise Refused("refused: the cart's total is not the sum of its lines", 403)
        if total > Decimal(k["max_total"]):
            raise Refused("refused: the cart exceeds the open mandate's max_total", 403)
    else:
        pay = closed.get("payment")
        if not isinstance(pay, dict) or set(pay) != {"currency", "amount", "payee"} or pay["currency"] != k["currency"] \
                or pay["payee"] != k["payee"]:
            raise Refused("refused: the payment is {currency, amount, payee} within the open mandate", 403)
        if Decimal(_int(pay["amount"], "the amount")) > Decimal(k["max_amount"]):
            raise Refused("refused: the payment exceeds the open mandate's max_amount", 403)


def parent_digest(open_token: str) -> str:
    return hashlib.sha256(sdjwt.issuer_part(open_token).encode("ascii")).hexdigest()


def verify_chain(presented_open: Any, closed_token: Any, *, aud: str, nonce: str,
                 now: Optional[int] = None) -> Dict[str, Any]:
    """An open mandate presented with key binding (aud, nonce, replay) and its closed hop: every check, or Refused."""
    t = _now() if now is None else now
    open_c = _open_claims(presented_open, t, require_kb=True, aud=aud, nonce=nonce, seen=seen)
    if not isinstance(closed_token, str):
        raise Refused("refused: not a closed mandate")
    head = _unverified_payload(closed_token)
    check_version(head)
    try:
        closer_pub = sdjwt.key_of_jwk(open_c["cnf"]["jwk"])
        closed = sdjwt.verify(closed_token, closer_pub, typ=TYP, now=t)
    except sdjwt.Refused as r:
        raise Refused(str(r), 403) from None
    check_version(closed)
    if closed.get("type") != OPEN[open_c["type"]] or "cnf" in closed:
        raise Refused("refused: a closed hop is its open hop's closed kind, and terminal (no cnf)", 403)
    if closed.get("parent") != parent_digest(presented_open):
        raise Refused("refused: the closed hop names another parent", 403)
    if closed.get("exp", 0) > open_c["expires_at"]:
        raise Refused("refused: a closed hop never outlives its open hop", 403)
    check_closed_within(open_c, closed)
    return {"open": open_c, "closed": closed, "leaf_sha256": leaf_digest(closed_token)}


def leaf_digest(closed_token: str) -> str:
    return hashlib.sha256(sdjwt.issuer_part(closed_token).encode("ascii")).hexdigest()


def receipt(closed_token: str, *, receipt_id: str) -> Dict[str, Any]:
    return {"receipt_id": receipt_id, "leaf_sha256": leaf_digest(closed_token), "mode": MODE}


def check_receipt(r: Any, closed_token: str) -> None:
    if not isinstance(r, dict) or r.get("leaf_sha256") != leaf_digest(closed_token) or r.get("mode") != MODE:
        raise Refused("refused: the receipt is bound to another leaf", 403)
