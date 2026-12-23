"""W3330 (AP-31, P17.30; merged round G36) - TRANSACTION SAFETY: ONE SET OF CHECKS every commerce and AP2 path calls.

  amounts      integer minor units only (modes.minor); arithmetic over them is integer or Decimal, never a float.
               allocate() splits an amount into parts (thirds of a minor unit, a share by weights) so that the parts
               always sum to the whole: no unit is made or lost by rounding (largest remainder, ties to the earliest).
  signatures   verify_hmac() (the webhooks' HMAC-SHA256, compared in constant time) and, for AP2, the mandate chain's
               own verification (mandates.verify_chain), which the flows call; nothing here signs anything.
  replay       fresh() (a timestamp inside its window, either way) and the replay stores the paths keep (webhook ids,
               key-binding nonces, idempotency keys).
  idempotency  every mutating call carries a key (checkout.idem_key, idem_seen, idem_keep: the same key with the same
               request answers the first result; with another, 409). A completion is also once by its state: a
               session completes only from ready_for_payment, under the store's lock, and an AP2 charge once per
               closed leaf (the leaf's sha-256 is its key), so a duplicate completion charges once.
  disputes     dispute_hold(): an order with a dispute opened or under review is held: no refund is made on it while
               it stands (a dispute's own resolution comes first; a refund is then its own act).
  limits       within_limits(): per entity, at most ENTITY_DAILY_COUNT completions and ENTITY_DAILY_MINOR minor units a
               UTC day, counted from the store's own orders and AP2 charges; per peer, PEER_DAILY_COUNT (none: no
               commerce peer is admitted before P17.42, so any peer's completion is refused).
  the stop     stopped() reads the Owner's scoped stop (interop/stop.py) for the protocol, the entity and the peer at
               every call; commerce_stop() is the stop SCOPED TO COMMERCE: "all" stops ACP_COMMERCE and AP2 (every
               commerce and AP2 job cancelled, every new commerce or AP2 act refused) and nothing else; "entity:<id>"
               or "peer:<id>" stops that entity or peer (interop/stop.py's own scopes, which also halt its other
               protocols: a stop only narrows). Lifting is the Owner's alone, at the terminal (stop.lift).

Nothing here listens, connects, signs or moves money."""
from __future__ import annotations

import datetime
import hashlib
import hmac
from typing import Any, Dict, List, Optional, Sequence

from agentic_core.interop.commerce import modes

COMMERCE_PROTOCOLS = ("ACP_COMMERCE", "AP2")
ENTITY_DAILY_COUNT = 200
ENTITY_DAILY_MINOR = 10_000_000
PEER_DAILY_COUNT = 0
HELD_STATES = ("opened", "under_review")
DISPUTE_HELD = ("refused: the order has a dispute opened or under review; no refund is made while it stands (the "
                "dispute is resolved first, and a refund is then its own act)")
OVER_LIMIT = "refused: the entity's daily limit of commerce completions ({what}) would be passed; nothing was charged"
PEER_LIMIT = ("refused: no commerce peer is admitted (P17.42 is the Owner's act), so a peer's completion is over its "
              "limit of none")
COMMERCE_SCOPES = ("all", "entity", "peer")


class Refused(ValueError):
    def __init__(self, why: str, status: int = 409):
        super().__init__(why)
        self.status = status


# ── amounts ────────────────────────────────────────────────────────────────────────────────────────────────────────

def allocate(total: Any, weights: Any) -> List[int]:
    """total (minor units) split by weights (positive integers) into integer parts that sum to total exactly: each part
    the floor of its exact share, and the units left over given one each to the largest remainders (ties to the
    earliest). allocate(100, [1, 1, 1]) == [34, 33, 33]: thirds of a minor unit never make or lose a unit."""
    t = modes.minor(total)
    if not isinstance(weights, (list, tuple)) or not weights or len(weights) > 1000:
        raise Refused("refused: a split names 1 to 1000 weights", 422)
    ws = [modes.minor(w) for w in weights]
    whole = sum(ws)
    if whole <= 0:
        raise Refused("refused: a split's weights sum to more than nothing", 422)
    #  integer arithmetic only: each part is floor(t * w / whole) and its remainder (t * w) mod whole, both exact
    parts = [(t * w) // whole for w in ws]
    rems = [(t * w) % whole for w in ws]
    left = t - sum(parts)
    order = sorted(range(len(ws)), key=lambda i: (-rems[i], i))
    for i in order[:left]:
        parts[i] += 1
    if sum(parts) != t:                                     # never: the arithmetic above is exact
        raise Refused("refused: a split did not keep its whole", 500)
    return parts


def line_total(quantity: Any, unit: Any) -> int:
    return modes.minor(quantity) * modes.minor(unit)


# ── signatures and replay ──────────────────────────────────────────────────────────────────────────────────────────

def verify_hmac(key: bytes, message: bytes, signature: str, *, prefix: str = "v1,") -> bool:
    """HMAC-SHA256 of message under key, base64, compared in constant time with what the sender wrote."""
    import base64
    mac = base64.b64encode(hmac.new(key, message, hashlib.sha256).digest()).decode("ascii")
    return hmac.compare_digest((prefix + mac).encode("ascii"), str(signature or "").encode("ascii", "replace"))


def fresh(at: datetime.datetime, now: datetime.datetime, window: datetime.timedelta) -> bool:
    """Whether an instant is inside its window of now, either way."""
    return abs(now - at) <= window


# ── disputes ───────────────────────────────────────────────────────────────────────────────────────────────────────

def dispute_hold(d: Dict[str, Any], order: Dict[str, Any]) -> None:
    for r in (d.get("disputes") or {}).values():
        if isinstance(r, dict) and r.get("order_id") == order.get("id") and r.get("state") in HELD_STATES:
            raise Refused(DISPUTE_HELD, 409)


# ── limits ─────────────────────────────────────────────────────────────────────────────────────────────────────────

def _day(stamp: Any) -> str:
    return str(stamp or "")[:10]


def within_limits(d: Dict[str, Any], *, merchant: Any, amount: Any, peer: Any = None,
                  now: Optional[datetime.datetime] = None) -> None:
    """Refused when this completion would pass the entity's (or a peer's) daily limits; counted from the store."""
    if peer is not None:
        raise Refused(PEER_LIMIT, 403)
    t = now or datetime.datetime.now(datetime.timezone.utc)
    today = t.strftime("%Y-%m-%d")
    count, minor_sum = 0, 0
    for o in (d.get("orders") or {}).values():
        if isinstance(o, dict) and o.get("merchant") == merchant and _day(o.get("made_at")) == today:
            count += 1
            minor_sum += modes.minor(o.get("captured", 0))
    for c in (d.get("ap2_charges") or {}).values():
        if isinstance(c, dict) and c.get("merchant") == merchant and _day(c.get("at")) == today:
            count += 1
            minor_sum += modes.minor(c.get("amount", 0))
    if count + 1 > ENTITY_DAILY_COUNT:
        raise Refused(OVER_LIMIT.format(what=f"{ENTITY_DAILY_COUNT} a day"), 429)
    if minor_sum + modes.minor(amount) > ENTITY_DAILY_MINOR:
        raise Refused(OVER_LIMIT.format(what=f"{ENTITY_DAILY_MINOR} minor units a day"), 429)


# ── the stop ───────────────────────────────────────────────────────────────────────────────────────────────────────

def stopped(*, protocol: str, entity: Any = None, peer: Any = None) -> None:
    """Refused (423) when the Owner's scoped stop reaches this protocol, entity or peer. Read at every call."""
    from agentic_core.interop import stop
    if protocol not in COMMERCE_PROTOCOLS:
        raise Refused("refused: the commerce checks are for ACP_COMMERCE and AP2", 500)
    why = stop.refusal(peer=peer, protocol=protocol, entity=entity)
    if why:
        raise Refused(why, 423)


def commerce_stop(scope: Any, *, by: str, why: str = "the Owner's commerce stop") -> Dict[str, Any]:
    """THE COMMERCE STOP: "all" (ACP_COMMERCE and AP2, nothing else), "entity:<id>" or "peer:<id>". Each is a record
    of interop/stop.py (never deleted; lifted only by the Owner at the terminal), and cancels the jobs in its scope."""
    from agentic_core.interop import stop
    if scope == "all":
        out = [stop.stop(f"protocol:{p}", by=by, why=why) for p in COMMERCE_PROTOCOLS]
    else:
        sc = stop.parse(scope)
        if sc["kind"] not in COMMERCE_SCOPES:
            raise Refused("refused: the commerce stop's scope is all, entity:<entity id> or peer:<peer id>", 422)
        out = [stop.stop(scope, by=by, why=why)]
    return {"stops": [o["stop"] for o in out], "cancelled": [j for o in out for j in (o.get("cancelled") or [])],
            "revoked": [r for o in out for r in (o.get("revoked") or [])]}


def scopes_of(stops: Sequence[Dict[str, Any]]) -> List[str]:
    return [str(s.get("scope")) for s in stops]
