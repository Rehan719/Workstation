"""W3329 (AP-30, P17.29; merged round G36) - THE AP2 FLOWS, IN SIMULATION ONLY, AND THE VIEW OF THE TRUSTED PAGE.

The trusted surface (the page /payments/trusted, TrustedPayment.tsx: a deterministic page, never A2UI, no model text)
reads view() and nothing else of a request. A view is FIXED VOCABULARY PLUS IDS: its keys are VIEW_KEYS; each value is
an id matched by its pattern (a Change Control id, an entity id, an account id label, an item id), a status of STATUSES,
an integer (an amount in minor units, an instant), a digest (64 hex), a boolean, or the currency XTS; no text a person,
a model or a peer wrote reaches it (an item that is not an id is refused when the request is filed, and again here).
The page formats every amount with one function and draws its words from its own fixed list.

THE DECISION is a W2111 exact approval (ap2.mandate.sign, HIGH, commerce_high): request() files it with Change Control
(a request, never a decision); with sign-in on a person decides it on the page through Change Control's own review route
(an administrator's verified override, with the Board's ratification by another person), and with sign-in off the
Owner decides it at the console (python -m agentic_core.ops.approvals decide, then ratify): the page then decides
nothing and says so. The person's open mandate is then signed by the trusted surface's signing route alone
(agentic_core/api/ap2_surface.py), with the person's key.

THE FLOWS (the five roles: roles.py), synthetic only:
  human present      the person, signed in (or the platform with sign-in off), completes against their own signed open
                     mandate: the deterministic closer mints the closed hop inside the open mandate's limits (Decimal),
                     the merchant verifies the chain presented to it (key binding, audience, nonce), the simulated
                     Credential Provider binds a credential to the closed leaf, and the Processor fixture charges the
                     person's synthetic balance once.
  human not present  the Shopping Agent asks the closer for a hop later, inside the person's open mandate: the same
                     steps, and REFUSED IN ANY MODE BUT synthetic, before anything is read.
A DUPLICATE COMPLETION CHARGES ONCE: each flow runs under the commerce store's lock (one store for every commerce and
AP2 money record); its idempotency key answers the first result, and an open mandate (and each closed leaf) is charged
once whatever key comes.
THE STOP (safety.stopped, protocol AP2, the merchant entity) is read at the start and again before the charge. Nothing
here connects, publishes or moves real money; the closer is imported here and nowhere else
(closer.ALLOWED_IMPORTERS)."""
from __future__ import annotations

import datetime
import re
import secrets
from typing import Any, Dict, List, Optional

from agentic_core.interop.ap2 import closer, mandates, roles

PROTOCOL = "AP2"
MODE = mandates.MODE
NOT_SYNTHETIC = ("refused: a human-not-present flow runs in simulation only (synthetic); {mode} is refused, and "
                 "nothing was read")
PRESENT_NOT_SYNTHETIC = "refused: an AP2 flow runs in simulation only (synthetic); {mode} is refused"
NOT_YOURS = "refused: a person completes only against their own open mandate"
CHARGE_PREFIX = "ap2c_"
#  G44a (FU-2969): "signed" - the signed mandate is kept for its person and no flow charged it; "completed" - one did
STATUSES = ("awaiting_decision", "awaiting_ratification", "ready_to_sign", "refused", "used", "expired", "signed",
            "completed")
VIEW_KEYS = ("cca_id", "status", "kind", "merchant", "person", "mode", "currency", "limit_minor", "items", "payee",
             "expires_at", "claims_digest", "payload_sha256", "claims")
CCA_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,119}\Z")
ITEM_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}\Z")
LABEL = re.compile(r"^(platform|account:[A-Za-z0-9_.:-]{1,120})\Z")
HEX64 = re.compile(r"^[0-9a-f]{64}\Z")
SHOWN = 20
CONSOLE = ("python -m agentic_core.ops.approvals decide <cca_id>",
           "python -m agentic_core.ops.approvals ratify <cca_id>")


class Refused(ValueError):
    def __init__(self, why: str, status: int = 409):
        super().__init__(why)
        self.status = status


def _now() -> int:
    return int(datetime.datetime.now(datetime.timezone.utc).timestamp())


def _iso(t: int) -> str:
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ids_only(claims: Dict[str, Any]) -> None:
    """A request's claims carry ids only where the surface shows them (fixed vocabulary plus ids)."""
    from agentic_core.interop import delegation
    if not LABEL.match(str(claims.get("person"))) or not delegation.ENTITY.match(str(claims.get("merchant"))):
        raise Refused("refused: a request names its person and merchant by their ids", 422)
    for it in (claims.get("constraints") or {}).get("items") or []:
        if not ITEM_ID.match(str(it)):
            raise Refused("refused: an open checkout's items are listing ids (the trusted surface shows ids only)", 422)


def _stopped(entity: Any) -> None:
    from agentic_core.interop.commerce import safety
    try:
        safety.stopped(protocol=PROTOCOL, entity=entity)
    except safety.Refused as r:
        raise Refused(str(r), r.status) from None


def _person(principal: Any) -> str:
    from agentic_core.interop.commerce import checkout
    try:
        return checkout.person(principal)[0]
    except checkout.Refused as r:
        raise Refused(str(r), r.status) from None


# ── the trusted surface: the request, and its view ─────────────────────────────────────────────────────────────────

async def request(claims: Any, *, principal: Any, filed_by: Optional[str] = None) -> Dict[str, Any]:
    """A person asks to sign an open mandate: the claims read strictly (their own, ids only, synthetic, within 24
    hours), then ap2.mandate.sign filed with Change Control. A request, never a decision: nothing is signed here."""
    from agentic_core.ops import approvals
    label = _person(principal)
    try:
        c = mandates.check_open_claims(claims)
    except mandates.Refused as r:
        raise Refused(str(r), r.status) from None
    if c["person"] != label:
        raise Refused("refused: a person asks to sign only their own mandate", 403)
    _ids_only(c)
    try:
        roles.merchant(c["merchant"])
    except roles.Refused as r:
        raise Refused(str(r), r.status) from None
    t = _now()
    if not t < c["expires_at"] <= t + mandates.MAX_HOURS * 3600:
        raise Refused("refused: a mandate expires within 24 hours", 422)
    _stopped(c["merchant"])
    args = mandates.approval_args(c)
    try:
        p = approvals.payload_for(mandates.ACTION, [args["claims_digest"]],
                                  environment=approvals.machine_environment()[0], expires_at=_iso(c["expires_at"]),
                                  args=args)
        out = await approvals.file_approval(p, filed_by, rationale="AP2: a person asks to sign this open mandate "
                                                                   "(simulation only: synthetic, XTS)")
    except approvals.Refused as r:
        raise Refused(f"refused: {r.code}: {r.reason}", getattr(r, "status", 409)) from None
    return {"cca_id": out.get("cca_id"), "payload_sha256": approvals.digest(p), "claims_digest": args["claims_digest"],
            "status": "awaiting_decision"}


def _status(c: Dict[str, Any], p: Dict[str, Any]) -> str:
    from agentic_core.api import change_control as CC
    from agentic_core.ops import approvals
    if c.get("status") == "rejected":
        return "refused"
    try:
        used = bool((approvals._read().get("uses") or {}).get(c.get("cca_id")))
    except Exception:                                   # noqa: BLE001 - a store not read whole: shown as used
        used = True
    if used:
        return _kept_status(c.get("cca_id"))
    exp = approvals._parse(p.get("expires_at"))
    if exp is None or exp <= approvals._clock():
        return "expired"
    if c.get("status") != "approved":
        return "awaiting_decision"
    r = c.get("board_ratification") if isinstance(c.get("board_ratification"), dict) else {}
    if r.get("decision") != "ratified" or CC.awaiting_board_ratification(c):
        return "awaiting_ratification"
    return "ready_to_sign"


def _kept_status(cca_id: Any) -> str:
    """"signed" (kept, in date, not charged), "completed" (its one charge made), "expired", or "used" (not kept)."""
    from agentic_core.interop.commerce import checkout
    try:
        d = checkout.read()
    except Exception:                                   # noqa: BLE001 - a store not read whole: used, offered to no flow
        return "used"
    r = d["ap2_mandates"].get(cca_id)
    if not isinstance(r, dict):
        return "used"
    if any(isinstance(ch, dict) and ch.get("parent") == r.get("parent") for ch in d["ap2_charges"].values()):
        return "completed"
    if not r.get("token"):
        return "used"
    return "signed" if type(r.get("expires_at")) is int and r["expires_at"] > _now() else "expired"


def keep_signed(cca_id: Any, claims: Dict[str, Any], token: str) -> None:
    """G44a (FU-2969): the open mandate a person just signed, kept in the one commerce and AP2 store under its request's
    id, where the person's own flow (complete_kept) reads it. Called by the signing route alone. Expired tokens kept
    before are blanked as this one is written."""
    from agentic_core.interop.commerce import checkout
    with checkout.lock():
        d = checkout.read()
        for r in d["ap2_mandates"].values():
            if isinstance(r, dict) and r.get("token") and not (type(r.get("expires_at")) is int
                                                               and r["expires_at"] > _now()):
                r["token"] = None
        d["ap2_mandates"][str(cca_id)] = {
            "person": claims["person"], "merchant": claims["merchant"], "kind": claims["type"], "mode": MODE,
            "expires_at": claims["expires_at"], "parent": mandates.parent_digest(token), "signed_at": checkout.stamp(),
            "token": token}
        checkout.write(d)


NO_KEPT = "refused: no signed mandate of yours is kept under that request"


def complete_kept(cca_id: Any, *, principal: Any, idempotency_key: Any, present: Any = True,
                  cart: Optional[Dict[str, Any]] = None, payment: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """G44a (FU-2969): the flow a PERSON asks for over their OWN kept mandate (another person's, and an id that names
    none, answer alike). present: the person completes; else the simulated Shopping Agent closes the hop later, in
    simulation only, inside the same mandate. With no cart or payment given the hop is the mandate's own: each allowed
    item once at the merchant's synthetic price, or its payment limit."""
    from agentic_core.interop.commerce import checkout
    label = _person(principal)
    if type(present) is not bool:
        raise Refused("refused: present is true or false", 422)
    r = checkout.read()["ap2_mandates"].get(cca_id) if isinstance(cca_id, str) else None
    if not isinstance(r, dict) or r.get("person") != label or not r.get("token"):
        raise Refused(NO_KEPT, 404)
    if cart is None and payment is None:
        try:
            k = mandates.read_open_as_closer(r["token"], _now())["constraints"]
        except mandates.Refused as e:
            raise Refused(str(e), e.status) from None
        if r["kind"] == "OpenCheckoutMandate":
            try:
                rows = [{"id": i, "quantity": 1, "unit_amount": checkout.synthetic_price(r["merchant"], i)[0]}
                        for i in k["items"]]
            except checkout.Refused as e:
                raise Refused(str(e), e.status) from None
            cart = {"currency": k["currency"], "total": sum(x["unit_amount"] for x in rows), "items": rows}
        else:
            payment = {"currency": k["currency"], "amount": k["max_amount"], "payee": k["payee"]}
    if present:
        return human_present(r["token"], principal=principal, idempotency_key=idempotency_key, cart=cart,
                             payment=payment)
    return human_not_present(r["token"], agent=SIMULATED_AGENT, mode=MODE, idempotency_key=idempotency_key, cart=cart,
                             payment=payment)


SIMULATED_AGENT = "agent:shopping"


def view(c: Any) -> Optional[Dict[str, Any]]:
    """One request as the surface shows it (VIEW_KEYS; fixed vocabulary plus ids), or None when the record is not an
    ap2.mandate.sign request whose every shown value is an id, an amount, a digest or a fixed word."""
    from agentic_core.ops import approvals
    if not isinstance(c, dict) or not CCA_ID.match(str(c.get("cca_id"))):
        return None
    p, _why = approvals.payload_of(c)
    if not isinstance(p, dict) or p.get("action_id") != mandates.ACTION:
        return None
    args = p.get("args") if isinstance(p.get("args"), dict) else {}
    claims = args.get("claims")
    try:
        k = mandates.check_open_claims(claims)
        _ids_only(k)
    except (mandates.Refused, Refused):
        return None
    if args.get("claims_digest") != mandates.digest(k) or p.get("targets") != [args.get("claims_digest")]:
        return None
    cons = k["constraints"]
    out = {"cca_id": c["cca_id"], "status": _status(c, p), "kind": k["type"], "merchant": k["merchant"],
           "person": k["person"], "mode": k["mode"], "currency": cons["currency"],
           "limit_minor": cons.get("max_total", cons.get("max_amount")), "items": list(cons.get("items") or []),
           "payee": cons.get("payee"), "expires_at": k["expires_at"], "claims_digest": args["claims_digest"],
           "payload_sha256": approvals.digest(p), "claims": k}
    if tuple(out) != VIEW_KEYS or out["status"] not in STATUSES:
        return None
    return out


def surface(principal: Any) -> Dict[str, Any]:
    """What the trusted surface shows its person: their own requests (newest first, at most SHOWN), whether a decision
    is taken on the page (sign-in on) or at the Owner's console (sign-in off: the page decides nothing)."""
    from agentic_core.api import change_control as CC
    from agentic_core.auth.core import auth_enabled
    label = _person(principal)
    rows: List[Dict[str, Any]] = []
    for path in sorted(CC._CCA_STORE.glob("*.json"), key=CC._mtime, reverse=True):
        try:
            c = CC._load_change(path.stem)
        except Exception:                               # noqa: BLE001 - a record that cannot be read is not shown
            continue
        if not isinstance(c, dict) or c.get("change_type") != "commerce_high":
            continue
        v = view(c)
        if v is not None and v["person"] == label:
            rows.append(v)
        if len(rows) >= SHOWN:
            break
    on = bool(auth_enabled())
    return {"signin_on": on, "decides_here": on, "console": [] if on else list(CONSOLE), "requests": rows,
            "mode": MODE}


# ── the flows ──────────────────────────────────────────────────────────────────────────────────────────────────────

def human_present(open_token: Any, *, principal: Any, idempotency_key: Any, cart: Optional[Dict[str, Any]] = None,
                  payment: Optional[Dict[str, Any]] = None, mode: Any = MODE) -> Dict[str, Any]:
    """The person completes against their own signed open mandate (synthetic only)."""
    if mode != MODE:
        raise Refused(PRESENT_NOT_SYNTHETIC.format(mode=mode), 403)
    label = _person(principal)
    return _complete(open_token, cart=cart, payment=payment, actor=label, payer=label, present=True,
                     idempotency_key=idempotency_key)


def human_not_present(open_token: Any, *, agent: Any, mode: Any, idempotency_key: Any,
                      cart: Optional[Dict[str, Any]] = None,
                      payment: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The Shopping Agent closes a hop later, inside the person's open mandate: IN SIMULATION ONLY (synthetic), refused
    in any other mode before anything is read."""
    if mode != MODE:
        raise Refused(NOT_SYNTHETIC.format(mode=mode), 403)
    try:
        who = roles.shopping_agent(agent)
    except roles.Refused as r:
        raise Refused(str(r), r.status) from None
    return _complete(open_token, cart=cart, payment=payment, actor=who, payer=None, present=False,
                     idempotency_key=idempotency_key)


def _complete(open_token: Any, *, cart: Any, payment: Any, actor: str, payer: Optional[str], present: bool,
              idempotency_key: Any) -> Dict[str, Any]:
    from agentic_core.interop.commerce import checkout, safety
    try:
        open_c = mandates.read_open_as_closer(open_token, _now())
    except mandates.Refused as r:
        raise Refused(str(r), r.status) from None
    if payer is not None and open_c["person"] != payer:
        raise Refused(NOT_YOURS, 403)
    merchant = open_c["merchant"]
    _stopped(merchant)
    key = checkout.idem_key(actor, f"ap2.flow:{mandates.parent_digest(open_token)}", idempotency_key)
    digest = checkout.jcs_digest({"op": "ap2.flow", "open": mandates.parent_digest(open_token), "cart": cart,
                                  "payment": payment, "present": present})
    with checkout.lock():
        d = checkout.read()
        first = checkout.idem_seen(d, key, digest, MODE)
        if first is not None:
            return first
        try:
            closed = closer.close(open_token, cart=cart, payment=payment)       # inside the open mandate (Decimal)
            shown = closer.present(open_token, aud=merchant)                     # the merchant's audience, a nonce
            verified = mandates.verify_chain(shown["presented"], closed, aud=merchant, nonce=shown["nonce"])
        except mandates.Refused as r:
            raise Refused(str(r), r.status) from None
        out = charge(d, verified, closed, by=actor, present=present)
        checkout.idem_keep(d, key, digest, MODE, out)
        checkout.write(d)
    return out


def charge(d: Dict[str, Any], verified: Dict[str, Any], closed: str, *, by: str, present: bool) -> Dict[str, Any]:
    """THE PROCESSOR FIXTURE: the person's synthetic balance charged ONCE per open mandate and per closed leaf (a
    duplicate completion, whatever its key, answers the first charge and charges nothing). Called with the commerce
    store's lock held and its records read (d); the caller writes."""
    from agentic_core.interop.commerce import checkout, modes, safety
    leaf = verified["leaf_sha256"]
    parent = verified["closed"].get("parent")
    charges = d.setdefault("ap2_charges", {})
    for ch in charges.values():
        #  once per closed leaf, and once per open mandate: a second hop closed on the same open mandate is a duplicate
        #  completion, answered with the first charge (an open mandate's limit is never spent twice)
        if isinstance(ch, dict) and (ch.get("leaf_sha256") == leaf or (parent and ch.get("parent") == parent)):
            return dict(ch, duplicate=True)
    open_c, closed_c = verified["open"], verified["closed"]
    merchant, person = open_c["merchant"], open_c["person"]
    _stopped(merchant)                                                           # read again before the charge
    amount = modes.minor(closed_c["cart"]["total"] if "cart" in closed_c else closed_c["payment"]["amount"])
    try:
        safety.within_limits(d, merchant=merchant, amount=amount)
    except safety.Refused as r:
        raise Refused(str(r), r.status) from None
    cred = roles.credential(leaf, person)
    buyers = d["synthetic_balances"].setdefault("buyers", {})
    have = buyers.get(person)
    if not isinstance(have, int) or have < amount:
        raise Refused("refused: the person's synthetic fixture balance is less than the amount; nothing was charged",
                      402)
    buyers[person] = have - amount
    cid = CHARGE_PREFIX + secrets.token_hex(12)
    rec = {"id": cid, "mode": MODE, "currency": mandates.CURRENCY, "merchant": merchant, "person": person,
           "amount": amount, "leaf_sha256": leaf, "parent": parent, "kind": closed_c["type"], "present": present,
           "closed_by": "the person" if present else by, "credential": cred["credential"], "at": checkout.stamp(),
           "receipt": mandates.receipt(closed, receipt_id=cid), "duplicate": False,
           "said": "simulation only: a synthetic fixture balance was charged; no real money moved"}
    charges[cid] = rec
    return dict(rec)
