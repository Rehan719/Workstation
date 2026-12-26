"""W3325 (AP-26, P17.25; merged round G35) - THE CHECKOUT FACADE over the marketplace's purchase.

create, update, complete, cancel (and get) a checkout session for an ENTITY acting as merchant (VSB as merchant); the
buyer is a signed-in account (the platform, the one person at the console, with sign-in off) or a synthetic buyer in
tests. Every item is one of THAT entity's own listings (marketplace sovereignty: another entity's listing is refused),
active, priced and read now (W1787's price for an entity's deliverable).

WHO DOES WHAT (B-4, decision C6):
  * prepare (create, update, cancel): the buyer, or an internal agent (the Shopping Agent, the BTO, a loop: a principal
    "agent:<name>") naming the buyer it prepares for. Preparing moves nothing.
  * complete: ONLY THE BUYER, a person (delegation.principal_of: never a model, an agent, a loop, a peer, the biobus or
    a machine), and ONLY with a person's exact approval commerce.checkout_wst (W2111 item 10: MEDIUM, single use, at
    most 24 hours) whose digest binds the session, the merchant, the buyer, the mode, the currency, every line's
    listing, quantity and unit amount, and the total (approval_args). An internal agent can prepare a session and can
    never complete one, approval or not. In synthetic mode the same exact approval is asked (stricter than the design,
    which asks it in WST mode: every purchase is a person's, whatever its money). A review account (the reviewer role,
    or any account the Owner's review command made) never completes or refunds: refused here as well as at the floor
    (auth/core.py REVIEWER_REFUSED, which scripts/reviewer_money_census.py holds).
  * WST amounts at or above MATERIALITY_WST (economy/governance.py) also go through the EXISTING materiality hold (the
    Owner's decision at Change Control), as a material virtual transfer to the merchant: not a new Board path.
  * commerce.checkout (HIGH, commerce_high) is for a non-synthetic OUTSIDE sale, which cannot exist before P17.42:
    nothing here files or reads it, and an outside buyer is refused.

THE WST COMPLETION calls agentic_core/api/marketplace.py purchase() (the route's own sequence, one lock, one debit, the
ledger written by the marketplace only) with the approved amount, which purchase() compares INSIDE its lock before it
debits (a price that moved since the approval charges nothing). One listing per WST session: purchase() is one
listing's, so a WST session with two items would be two debits that could part; synthetic sessions take up to 20.

IDEMPOTENCY (AP-05's rule): every mutating call carries a key; the record keeps sha256(principal, operation, key) and
the request's digest and its mode. The same key with the same digest answers the first result; with another digest,
409. Kept 24 hours.

THE STORE: data_path("interop", "commerce", "records.json"), under store_lock and the whole-file writer; read whole or
refused (StoreUnavailable: nothing is written). It holds sessions, orders, refunds, disputes, webhook nonces,
idempotency records and the synthetic fixture balances; a person is named by an account id label only (never a name,
an e-mail or an address). Nothing here listens, connects, or moves real money; every answer says COMPAT."""
from __future__ import annotations

import datetime
import hashlib
import json
import secrets
from typing import Any, Dict, List, Optional, Tuple

from agentic_core.interop.commerce import modes, types

STORE = ("interop", "commerce", "records.json")
ACTION = "commerce.checkout_wst"
EXECUTOR = "interop.commerce.checkout"
PROTOCOL = "ACP_COMMERCE"
SESSION_ID_PREFIX = "cs_"
ORDER_ID_PREFIX = "ord_"
KEEP_IDEMPOTENCY = datetime.timedelta(hours=24)
#  G36 (W3329): ap2_charges - the AP2 flows' processor fixture's charges (synthetic, one per closed leaf), kept here so
#  one store holds every commerce and AP2 money record and the limits count both
SECTIONS = ("sessions", "orders", "refunds", "disputes", "webhook_nonces", "idempotency", "synthetic_balances",
            "ap2_charges", "ap2_mandates")            # G44a (FU-2969): ap2_mandates - signed open mandates, by request
AGENT_PREFIX = "agent:"
AGENT_MAY_NOT = ("refused: an internal agent may prepare a checkout; only the buyer, a person, completes one, with a "
                 "person's exact approval (commerce.checkout_wst)")
REVIEW_MAY_NOT = ("refused: a review account may not pay or refund: it is for trying the platform and leaving "
                  "feedback. Nothing was changed.")
NOT_FOUND = "refused: no checkout session of yours has that id"
OUTSIDE_SALE = ("refused: an outside sale (commerce.checkout, HIGH) cannot exist before P17.42; a buyer here is a "
                "signed-in account or the platform")


class Refused(ValueError):
    def __init__(self, why: str, status: int = 409, **more: Any):
        super().__init__(why)
        self.status = status
        self.more = more


# ── the store ──────────────────────────────────────────────────────────────────────────────────────────────────────

def store_path():
    from agentic_core.config import data_path
    return data_path(*STORE)


def _new() -> Dict[str, Any]:
    return {"version": 1, **{s: {} for s in SECTIONS}}


def read() -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    d = read_json_strict(store_path(), _new, dict)
    for s in SECTIONS:
        if not isinstance(d.get(s), dict):
            d[s] = {}
    return d


def write(d: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    p = store_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    types.no_floats(d)
    atomic_write_json(p, d)


def lock():
    from agentic_core.config import store_lock
    p = store_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    return store_lock(p)


def now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def stamp(t: Optional[datetime.datetime] = None) -> str:
    return (t or now()).strftime("%Y-%m-%dT%H:%M:%SZ")


def jcs_digest(v: Any) -> str:
    from agentic_core.ops import approvals
    return approvals.digest(v)


# ── who is acting ──────────────────────────────────────────────────────────────────────────────────────────────────

def person(principal: Any) -> Tuple[str, Optional[Dict[str, Any]]]:
    """(label, account) of a PERSON: "platform" with sign-in off (the one person at the console), "account:<id>" with
    sign-in on; Refused for an agent, a model, a loop, a peer, the biobus, a machine, a child, or a review account."""
    from agentic_core.auth import core
    from agentic_core.interop import delegation
    if isinstance(principal, str) and principal.startswith(AGENT_PREFIX):
        raise Refused(AGENT_MAY_NOT, 403)
    try:
        label, acct = delegation.principal_of(principal)
    except delegation.Refused as r:
        raise Refused(str(r), 403) from None
    on = core.auth_enabled()
    if on and label == delegation.PLATFORM:
        raise Refused("refused: with sign-in on, a purchase is a signed-in person's", 403)
    if not on and label != delegation.PLATFORM:
        raise Refused("refused: with sign-in off the buyer is the platform: the one person, at the console", 403)
    if acct is not None and (core.is_reviewer(acct) or core._review_kind_of(acct)):
        raise Refused(REVIEW_MAY_NOT, 403)
    return label, acct


def preparer(principal: Any) -> str:
    """The label of whoever prepares: an internal agent ("agent:<name>") or a person."""
    from agentic_core.interop import delegation
    if isinstance(principal, str) and delegation.AGENT.match(principal):
        return principal
    return person(principal)[0]


def buyer_name(label: str, acct: Optional[Dict[str, Any]]) -> str:
    """The name the marketplace's ledger keys the buyer's wallet by (read now, never stored)."""
    if isinstance(acct, dict) and acct.get("username"):
        return str(acct["username"])
    from agentic_core.config import single_user_owner
    return str(single_user_owner().get("owner_id") or "default")


def stopped(entity: Any) -> None:
    """G36 (W3330): the commerce stop, read through the one set of checks (safety.stopped) at every call."""
    from agentic_core.interop.commerce import safety
    try:
        safety.stopped(protocol=PROTOCOL, entity=entity)
    except safety.Refused as r:
        raise Refused(str(r), r.status) from None


# ── idempotency (AP-05) ────────────────────────────────────────────────────────────────────────────────────────────

def idem_key(principal_label: str, operation: str, client_key: Any) -> str:
    if not isinstance(client_key, str) or not 8 <= len(client_key) <= 128:
        raise Refused("refused: every change carries an idempotency_key (8 to 128 characters)", 422)
    return hashlib.sha256(f"{principal_label}\n{operation}\n{client_key}".encode("utf-8")).hexdigest()


def idem_seen(d: Dict[str, Any], key: str, digest: str, mode: Optional[str]) -> Optional[Dict[str, Any]]:
    """The first result for this key and digest; Refused 409 for the key with another digest; None when new."""
    t = now()
    for k, r in list(d["idempotency"].items()):
        at = _parse(r.get("at"))
        if at is None or t - at > KEEP_IDEMPOTENCY:
            del d["idempotency"][k]
    r = d["idempotency"].get(key)
    if r is None:
        return None
    if r.get("digest") != digest:
        raise Refused("refused: this idempotency key was used with another request (409); nothing was changed", 409)
    if mode is not None and r.get("mode") != mode:
        raise Refused(modes.CROSS_MODE.format(a=r.get("mode"), b=mode), 409)
    return r.get("result")


def idem_keep(d: Dict[str, Any], key: str, digest: str, mode: str, result: Dict[str, Any]) -> None:
    d["idempotency"][key] = {"digest": digest, "mode": mode, "result": result, "at": stamp()}


def _parse(s: Any) -> Optional[datetime.datetime]:
    try:
        return datetime.datetime.strptime(str(s), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        return None


# ── the merchant's listings ────────────────────────────────────────────────────────────────────────────────────────

def merchant_refusal(merchant: Any) -> Optional[str]:
    from agentic_core.interop import delegation
    if not isinstance(merchant, str) or not delegation.ENTITY.match(merchant):
        return "refused: the merchant is an entity id"
    try:
        from agentic_core.api.vsb import _load_vsb
        ent = _load_vsb(merchant)
    except Exception:                                           # noqa: BLE001 - unreadable: no merchant
        ent = None
    if not isinstance(ent, dict):
        return "refused: no entity has that id"
    return None


def unit_price(merchant: str, listing_id: str, user: Any = None) -> Tuple[int, Dict[str, Any]]:
    """(unit price in minor units, the listing) of one of the merchant's own listings, read now; Refused otherwise."""
    from fastapi import HTTPException
    from agentic_core.api import marketplace as M
    try:
        listing = M._load(listing_id)
    except HTTPException:
        raise Refused("refused: the merchant lists nothing with that id", 404) from None
    if str(listing.vsb_id or "") != merchant:
        #  marketplace sovereignty: a session sells only its merchant's own listings
        raise Refused("refused: that listing is not this merchant's; a checkout sells only its merchant's own listings",
                      403)
    if listing.status != "active":
        raise Refused("refused: the merchant lists nothing with that id that is offered for sale", 404)
    shown = M._shown(listing)
    if not shown.get("priced"):
        raise Refused("refused: that listing is not priced, so it cannot be bought", 409)
    unit = modes.minor_of_ledger(shown.get("price_wst"))
    if unit <= 0:
        raise Refused("refused: that listing is not priced above nothing, so it cannot be bought", 409)
    return unit, {"id": listing.id, "name": listing.name}


def _lines(merchant: str, mode: str, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if mode == modes.WST and len(items) != 1:
        raise Refused("refused: a WST session holds one listing (the marketplace's purchase is one listing's)", 422)
    out = []
    for it in items:
        if mode == modes.SYNTHETIC:
            unit, _l = synthetic_price(merchant, it["id"])
        else:
            unit, _l = unit_price(merchant, it["id"])
        out.append(types.line_item(it["id"], it["quantity"], unit))
    return out


#  synthetic mode: FIXTURE prices and balances, kept in this store (never the ledger). A fixture is made by
#  synthetic_fixture() (the tests' and a person's own demonstration), never by a request
def synthetic_price(merchant: str, listing_id: str) -> Tuple[int, Dict[str, Any]]:
    d = read()
    row = (d["synthetic_balances"].get("prices") or {}).get(f"{merchant}/{listing_id}")
    if not isinstance(row, int) or row <= 0:
        raise Refused("refused: the merchant has no synthetic listing with that id (synthetic prices are fixtures)", 404)
    return row, {"id": listing_id}


def synthetic_fixture(*, merchant: str, listing_id: str, price_minor: int, buyer: str, balance_minor: int) -> None:
    """A synthetic fixture: one listing's price and one buyer's balance, in minor units of XTS. Moves no money."""
    with lock():
        d = read()
        sb = d["synthetic_balances"]
        sb.setdefault("prices", {})[f"{merchant}/{listing_id}"] = modes.minor(price_minor)
        sb.setdefault("buyers", {})[buyer] = modes.minor(balance_minor)
        write(d)


# ── the session ────────────────────────────────────────────────────────────────────────────────────────────────────

def _answer(s: Dict[str, Any]) -> Dict[str, Any]:
    out = {k: v for k, v in s.items() if k not in ("buyer", "prepared_by")}
    out["compat"] = types.COMPAT
    out["amount_said"] = modes.shown(types.total_of(s), s["currency"])
    return out


def _ready(s: Dict[str, Any]) -> None:
    s["status"] = "ready_for_payment" if s["line_items"] else "not_ready_for_payment"


def create(raw: Any, *, principal: Any, buyer: Any = None) -> Dict[str, Any]:
    """A new session (prepared, nothing moved). An agent names the buyer (a person) it prepares for."""
    b = types.body(raw, types.CREATE_KEYS)
    if "principal" in b:
        raise Refused("refused: who is acting is never a field of the request", 422)
    mode = modes.usable(b.get("mode"))
    merchant = b.get("merchant")
    why = merchant_refusal(merchant)
    if why:
        raise Refused(why, 404)
    stopped(merchant)
    who = preparer(principal)
    if who.startswith(AGENT_PREFIX):
        if buyer is None:
            raise Refused("refused: an agent prepares a session for a person, whom it names", 422)
        blabel = person(buyer)[0]
    else:
        if buyer is not None and buyer != principal:
            raise Refused(OUTSIDE_SALE, 403)
        blabel = who
    types.buyer(b.get("buyer"))
    its = types.items(b.get("items"))
    key = idem_key(who, "create", b.get("idempotency_key"))
    digest = jcs_digest({"op": "create", "mode": mode, "merchant": merchant, "items": its, "buyer": blabel})
    lines = _lines(merchant, mode, its)
    cur = modes.currency_of(mode)
    with lock():
        d = read()
        first = idem_seen(d, key, digest, mode)
        if first is not None:
            return first
        sid = SESSION_ID_PREFIX + secrets.token_hex(12)
        s = {"id": sid, "mode": mode, "merchant": merchant, "buyer": blabel, "prepared_by": who,
             "status": "not_ready_for_payment", "currency": cur, "line_items": lines,
             "totals": types.totals(lines, cur), "fulfillment_options": [], "messages": [], "links": [],
             "created_at": stamp(), "updated_at": stamp(), "order_id": None}
        types.check_currency(s)
        _ready(s)
        d["sessions"][sid] = s
        out = _answer(s)
        idem_keep(d, key, digest, mode, out)
        write(d)
    return out


def _mine(d: Dict[str, Any], session_id: Any, label: str) -> Dict[str, Any]:
    s = d["sessions"].get(session_id) if isinstance(session_id, str) else None
    if not isinstance(s, dict) or (label != s.get("buyer") and label != s.get("prepared_by")):
        raise Refused(NOT_FOUND, 404)
    return s


def get(session_id: Any, *, principal: Any) -> Dict[str, Any]:
    who = preparer(principal)
    return _answer(_mine(read(), session_id, who))


def update(session_id: Any, raw: Any, *, principal: Any) -> Dict[str, Any]:
    """New items for an open session (its mode never changes: a mode in the request is refused)."""
    b = types.body(raw, types.UPDATE_KEYS + ("mode",))
    who = preparer(principal)
    key = idem_key(who, f"update:{session_id}", b.get("idempotency_key"))
    with lock():
        d = read()
        s = _mine(d, session_id, who)
        if "mode" in b and b["mode"] != s["mode"]:
            raise Refused("refused: a session's mode is fixed when it is made; a change is refused", 409)
        stopped(s["merchant"])
        if s["status"] not in ("not_ready_for_payment", "ready_for_payment"):
            raise Refused(f"refused: the session is {s['status']}; it is not changed", 409)
        types.buyer(b.get("buyer"))
        its = types.items(b.get("items")) if "items" in b else [li["item"] for li in s["line_items"]]
        digest = jcs_digest({"op": "update", "session": s["id"], "items": its})
        first = idem_seen(d, key, digest, s["mode"])
        if first is not None:
            return first
        lines = _lines(s["merchant"], s["mode"], its)
        s.update(line_items=lines, totals=types.totals(lines, s["currency"]), updated_at=stamp())
        _ready(s)
        out = _answer(s)
        idem_keep(d, key, digest, s["mode"], out)
        write(d)
    return out


def cancel(session_id: Any, raw: Any, *, principal: Any) -> Dict[str, Any]:
    b = types.body(raw, types.CANCEL_KEYS)
    who = preparer(principal)
    key = idem_key(who, f"cancel:{session_id}", b.get("idempotency_key"))
    with lock():
        d = read()
        s = _mine(d, session_id, who)
        digest = jcs_digest({"op": "cancel", "session": s["id"]})
        first = idem_seen(d, key, digest, s["mode"])
        if first is not None:
            return first
        if s["status"] == IN_PROGRESS and _recover(d, s) is not None:   # paid before it was cut off: never cancelled
            write(d)
        if s["status"] in ("completed", "canceled"):
            raise Refused(f"refused: the session is {s['status']}; it is not cancelled", 409)
        s.update(status="canceled", updated_at=stamp())
        out = _answer(s)
        idem_keep(d, key, digest, s["mode"], out)
        write(d)
    return out


def approval_args(s: Dict[str, Any]) -> Dict[str, Any]:
    """What the person approves, exactly: the session, the merchant, the buyer, the mode, the currency, every line's
    listing, quantity and unit amount (minor units), and the total. The approval's digest binds all of it."""
    return {"session_id": s["id"], "merchant": s["merchant"], "buyer": s["buyer"], "mode": s["mode"],
            "currency": s["currency"], "total": types.total_of(s),
            "lines": [{"listing": li["item"]["id"], "quantity": li["item"]["quantity"],
                       "unit_amount": li["base_amount"] // li["item"]["quantity"]} for li in s["line_items"]]}


def execution(s: Dict[str, Any], approval_id: Any) -> Dict[str, Any]:
    from agentic_core.ops import approvals
    env = approvals.machine_environment()[0]
    args = approval_args(s)
    return {"action_id": ACTION, "targets": [s["id"]], "args": args, "approval_id": approval_id,
            "digest": approvals.execution_digest(ACTION, [s["id"]], args, env), "executor": EXECUTOR}


async def complete(session_id: Any, raw: Any, *, principal: Any, user: Any = None) -> Dict[str, Any]:
    """The buyer completes their own session with a person's exact approval. WST: through the marketplace's purchase;
    synthetic: the fixture balance. Returns the order."""
    from agentic_core.ops import approvals
    b = types.body(raw, types.COMPLETE_KEYS)
    if "principal" in b:
        raise Refused("refused: who is acting is never a field of the request", 422)
    label, acct = person(principal)                      # an agent, a model, a review account: refused here
    types.buyer(b.get("buyer"))
    if b.get("payment_data") is not None and not isinstance(b.get("payment_data"), dict):
        raise Refused("refused: payment_data is an object (nothing in it is a card or a real instrument)", 422)
    if b.get("payment_data"):
        raise Refused("refused: no payment instrument is taken: real money is not available (OD-P7)", 403)
    key = idem_key(label, f"complete:{session_id}", b.get("idempotency_key"))
    with lock():
        d = read()
        s = _mine(d, session_id, label)
        if s.get("buyer") != label:
            raise Refused(NOT_FOUND, 404)
        modes.usable(s.get("mode"))
        digest = jcs_digest({"op": "complete", "session": s["id"], "approval_id": b.get("approval_id")})
        first = idem_seen(d, key, digest, s["mode"])
        if first is not None:
            return first
        if s["status"] == IN_PROGRESS:                   # a completion this process, or one killed, did not finish
            done = _recover(d, s)
            if done is not None:
                idem_keep(d, key, digest, s["mode"], done)
                write(d)
                return done
        stopped(s["merchant"])
        if s["status"] != "ready_for_payment":
            raise Refused(f"refused: the session is {s['status']}; only a session ready for payment completes", 409)
        types.check_currency(s)
        ex = execution(s, b.get("approval_id"))
        try:
            approvals.authorise(ex)                     # checked first; spent only when everything else holds
        except approvals.Refused as r:
            raise Refused(f"refused: {r.code}: {r.reason}", 403) from None
        total = types.total_of(s)
        #  G36 (W3330): the entity's daily limits, counted from this store's own orders and AP2 charges
        from agentic_core.interop.commerce import safety
        try:
            safety.within_limits(d, merchant=s["merchant"], amount=total)
        except safety.Refused as r:
            raise Refused(str(r), r.status) from None
        consumed = None
        if s["mode"] == modes.WST:
            line = s["line_items"][0]
            unit_now, _l = unit_price(s["merchant"], line["item"]["id"], user)
            if unit_now * line["item"]["quantity"] != total:
                raise Refused("refused: the price read now is not the amount the person approved; nothing was charged",
                              409)
            consumed = _material(s, total)
            #  G44a (P17.35 J): written BEFORE the approval is spent and the purchase made: whatever kills this process
            #  after here, the session says a completion began, and _recover finds the purchase by its receipt
            s.update(status=IN_PROGRESS, approval_id=b.get("approval_id"), updated_at=stamp())
            write(d)
        try:
            approvals.claim_exact(ex)
        except approvals.Refused as r:
            _give_back(consumed, s, "the approval could not be taken")
            _unfinished(d, s)
            raise Refused(f"refused: {r.code}: {r.reason}", 403) from None
        try:
            if s["mode"] == modes.WST:
                receipt = await _purchase_wst(s, label, acct, user)
            else:
                receipt = _pay_synthetic(d, s, label, total)
        except Refused:
            #  FU-8980 - refused AFTER the debit (neither the receipt nor the refund could be written): the sale is open
            #  and will be finished, so the session is not made ready to be paid a second time; _recover settles it
            if s["mode"] == modes.WST and _sale_is_open(s):
                raise
            _give_back(consumed, s, "the purchase did not complete")
            _unfinished(d, s)
            raise
        from agentic_core.interop.commerce import orders
        order = orders.from_session(d, s, receipt, approval_id=b.get("approval_id"))
        s.update(status="completed", order_id=order["id"], updated_at=stamp())
        out = orders.answer(order)
        idem_keep(d, key, digest, s["mode"], out)
        write(d)
    return out


IN_PROGRESS = "in_progress"


def _unfinished(d: Dict[str, Any], s: Dict[str, Any]) -> None:
    """A completion that ended with nothing bought: the session is ready again, for a new approval."""
    if s.get("status") == IN_PROGRESS:
        s.pop("approval_id", None)
        _ready(s)
        write(d)


def _sale_is_open(s: Dict[str, Any]) -> bool:
    """FU-8980: whether the wallet store still names a debit made for this session whose receipt or refund is to come
    (marketplace.py settle_sales). A store that cannot be read is answered yes: it is not known that nothing was paid."""
    from agentic_core.commercial.token_ledger import TokenLedger
    ledger = TokenLedger()
    return bool(ledger.load_error) or any(
        (x.get("receipt") or {}).get("reference") == s["id"] for x in ledger.open_sales.values())


def _recover(d: Dict[str, Any], s: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """G44a (P17.35 J, "nothing lost"): a WST session whose completion was cut off. Its purchase is the marketplace
    receipt that names this session (purchase()'s reference): found, the order is made from it once, with the approval
    that was spent, and nothing is bought again; not found, nothing was bought, and the session is ready again. Called
    with the store's lock held; buys nothing, so the stop does not keep a paid order from its buyer.
    FU-8980: the marketplace's open sales are settled FIRST (a debit whose receipt is still to come is finished or given
    back, once); while this session's is still open, whether it was paid is not known and it is refused (503)."""
    import json as _json
    from agentic_core.api import marketplace as M
    from agentic_core.config import data_path
    from agentic_core.interop.commerce import orders
    M.settle_sales()
    still_open = _sale_is_open(s)                        # read before the receipts: a sale closed after this has its own
    paid = None
    folder = data_path("marketplace/receipts")
    for p in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        try:
            r = _json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise Refused("refused: a marketplace receipt could not be read whole, so whether this checkout was paid is "
                          "not known; nothing was charged now", 503) from None
        if isinstance(r, dict) and r.get("reference") == s["id"]:
            paid = r
            break
    if paid is None and still_open:
        raise Refused("refused: this checkout was charged and its sale is not finished yet; nothing was charged now, and "
                      "it is finished, or the charge given back, once, when the wallet store can be written", 503)
    if paid is None:
        _unfinished(d, s)
        return None
    order = next((o for o in d["orders"].values() if o.get("session_id") == s["id"]), None) or orders.from_session(
        d, s, {"receipt_id": paid.get("receipt_id"), "ledger": "the marketplace's purchase (virtual WST)"},
        approval_id=s.get("approval_id"))
    s.update(status="completed", order_id=order["id"], updated_at=stamp())
    return orders.answer(order)


def _material(s: Dict[str, Any], total: int) -> Optional[Dict[str, Any]]:
    """WST at or above MATERIALITY_WST: the existing materiality hold (the Owner's decision), as a material virtual
    transfer to the merchant named by the session. Held: Refused 409 naming the hold; nothing spent."""
    from agentic_core.economy import governance as G
    wst = modes.to_ledger_wst(total)
    if wst < G.MATERIALITY_WST:
        return None
    held, consumed = G._materiality_gate(s["merchant"], wst, "transfer", counterparty=f"commerce-checkout:{s['id']}")
    if held is not None:
        raise Refused("refused: held for the Owner's decision: the amount is at or above the materiality threshold "
                      "(the existing materiality hold at Change Control); nothing was charged", 409,
                      hold=held.get("cca_id"))
    return consumed


def _give_back(consumed: Optional[Dict[str, Any]], s: Dict[str, Any], why: str) -> None:
    if consumed:
        from agentic_core.economy import governance as G
        G._restore_consumed_approval(consumed, vsb_id=s["merchant"], reason=why)


async def _purchase_wst(s: Dict[str, Any], label: str, acct: Any, user: Any) -> Dict[str, Any]:
    from fastapi import HTTPException
    from agentic_core.api import marketplace as M
    line = s["line_items"][0]
    req = M.PurchaseRequest(user_id=buyer_name(label, acct), quantity=line["item"]["quantity"])
    try:
        r = await M.purchase(line["item"]["id"], req, user if isinstance(user, dict) else None,
                             expect_total_wst=modes.to_ledger_wst(types.total_of(s)), reference=s["id"])
    except HTTPException as e:
        raise Refused(f"refused: the marketplace said: {str(e.detail)[:300]}", e.status_code) from None
    return {"receipt_id": r.get("receipt_id"), "ledger": "the marketplace's purchase (virtual WST)"}


def _pay_synthetic(d: Dict[str, Any], s: Dict[str, Any], label: str, total: int) -> Dict[str, Any]:
    buyers = d["synthetic_balances"].setdefault("buyers", {})
    have = buyers.get(label)
    if not isinstance(have, int) or have < total:
        raise Refused("refused: the synthetic buyer's fixture balance is less than the total; nothing was charged",
                      402)
    buyers[label] = have - total
    return {"receipt_id": "syn_" + secrets.token_hex(8), "ledger": "synthetic fixture balance (no ledger)"}


# ── erasure (G36, FU-2887) ─────────────────────────────────────────────────────────────────────────────────────────

ERASED = "an erased account"
ERASED_WORDS = "[erased]"


def erase_hook(name: str, acct: Any) -> int:
    """The erasure of a person (auth/erase_person.py's hook row "interop_commerce"): the person's account id label
    ("account:<id>") becomes "an erased account" wherever this store names a buyer, a preparer or an AP2 charge's
    person, and the words of a dispute they opened (its reason, every note) become "[erased]"; their synthetic fixture
    balance (a fixture, never books) is taken out, and so is their AP2 signing key. Amounts, modes, currencies,
    merchants and states are kept for the books; no record is removed. Returns how many records it changed."""
    from agentic_core.auth import owner_ids
    uid = owner_ids.account_id_of(acct) if isinstance(acct, dict) else None
    if not uid:
        return 0
    label = "account:" + str(uid)
    n = 0
    words_of: set = set()
    with lock():
        d = read()
        for sec, fields in (("sessions", ("buyer", "prepared_by")), ("orders", ("buyer",)),
                            ("disputes", ("buyer",)), ("ap2_charges", ("person",))):
            for r in d[sec].values():
                if not isinstance(r, dict):
                    continue
                hit = [f for f in fields if r.get(f) == label]
                for f in hit:
                    r[f] = ERASED
                if sec == "disputes" and hit:
                    _blank_words(r)
                    words_of.add(r.get("id"))
                n += 1 if hit else 0
        #  an idempotency record keeps the first answer for 24 hours: a dispute's answer carries its words too
        for r in d["idempotency"].values():
            res = r.get("result") if isinstance(r, dict) else None
            if not isinstance(res, dict):
                continue
            hit = res.get("id") in words_of
            if hit:
                _blank_words(res)
            #  review 1 of G36: an AP2 flow's kept first answer is the charge itself, which names its person (and a
            #  duplicate's answer is that charge again): the label is erased there too
            for f in ("buyer", "prepared_by", "person"):
                if res.get(f) == label:
                    res[f] = ERASED
                    hit = True
            n += 1 if hit else 0
        #  G44a (FU-2969): a signed open mandate kept for the person's flow names them inside its token: both go
        for r in d["ap2_mandates"].values():
            if isinstance(r, dict) and r.get("person") == label:
                r.update(person=ERASED, token=None)
                n += 1
        buyers = d["synthetic_balances"].get("buyers")
        if isinstance(buyers, dict) and label in buyers:
            del buyers[label]
            n += 1
        if n:
            write(d)
    #  the person's AP2 signing key (interop/ap2/keys/person-<digest of the label>.pem): removed, so nothing is signed
    #  in their name again; the mandates already signed stay verifiable by their certificate until they expire
    from agentic_core.interop.ap2 import trust
    if trust.forget_person_key(label):
        n += 1
    return n


def _blank_words(r: Dict[str, Any]) -> None:
    r["reason"] = ERASED_WORDS
    for h in r.get("history") or []:
        if isinstance(h, dict) and h.get("note"):
            h["note"] = ERASED_WORDS
