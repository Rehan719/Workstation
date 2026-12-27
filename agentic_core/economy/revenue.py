"""
Revenue recognition (§12×§5×§7, W293) — the economic organism is fed by the enterprise's REAL work.

Before this module, the autonomous economy ran on a fabricated flat 1000-WST-per-tick constant:
the delivery org's actual work never funded anything, and marketplace WST sales never reached any
VSB's books. Now every economic event is RECORDED when the real activity happens and CONSUMED
(exactly once) by the entity's next autonomous cycle:

  - marketplace_sale   — a buyer's WST spend on a VSB-attributed listing (the same amount the
                         TokenLedger deducted from the buyer is recognised as the seller's revenue —
                         two ledgers, one flow, counted once per side).
  - cascade_delivery   — a QMS-PASSED, VSB-scoped org-cascade delivery earns the DECLARED simulated
                         tariff (virtual WST — an honest simulation constant, never real money);
                         its cost side is the W271 BMS estimate for the run.

  - marketplace_sale_cost (W1787, P5.2; OWNER RULING 2026-11-22) - a sale of a listing made from an entity's
                         deliverable posts the deliverable's declared cost, naming the receipt, unless a cost for
                         that deliverable is already on the books (looked up by its key, "vsb_id/deliverable_id"):
                         record_sale() writes the revenue and, once, the cost under one store lock.

With NO recorded events, the next cycle is an honest ZERO-revenue maintenance cycle — the organism
still tends the entity (governed), but distributes only what real activity brought. Never fabricated.
Virtual/simulated WST only; real-money rails remain Owner-gated.
"""
from __future__ import annotations

import math
import time
import uuid
from typing import Any, Dict, List, Optional

from agentic_core.config import atomic_write_json, data_path, store_lock

_STORE = data_path("revenue_events.json")
_CAP = 2000


class RevenueStoreUnavailable(RuntimeError):
    """W467 (register FU-043) — the revenue-events store exists but cannot be read whole. Nothing is written."""

# DECLARED simulation constants (virtual WST) — labelled at every use, never presented as real.
SIM_DELIVERY_TARIFF_WST = 250.0     # earned per QMS-passed, VSB-scoped cascade delivery


def _load() -> list:
    """Tolerant read - READ-ONLY summaries only (pending_summary). Writers and the governed peek use _read_rows."""
    return _load_reported()[0]


def _load_reported() -> tuple:
    """W506 (FU-075) - the rows AND whether the store could be read whole.

    `pending_summary` is built on this. A truncated revenue store returned a recoverable prefix and the
    summary reported FEWER pending events with nothing said - money-shaped silence. The value still keeps
    the tolerant behaviour so a summary endpoint never goes down; the reason lets it say the count is
    incomplete.
    """
    from agentic_core.config import read_json_reported
    rows, why = read_json_reported(_STORE, [])
    return (rows or []), why


def _event_ok(ev: Any) -> bool:
    if not (isinstance(ev, dict) and isinstance(ev.get("id"), str) and isinstance(ev.get("vsb_id"), str)):
        return False
    amount = ev.get("amount_wst")
    if isinstance(amount, bool) or not isinstance(amount, (int, float)):
        return False
    try:
        return math.isfinite(amount) and isinstance(ev.get("consumed", False), bool)
    except OverflowError:
        return False


def _read_rows() -> List[Dict[str, Any]]:
    """W467 (register FU-043) — STRICT read for every writer and for the governed peek. The tolerant read answered []
    for a store it could not read (a BOM, a re-encoding, a partial write), and the next record_event wrote one event
    back over every recognised event (reproduced: 1 of 2000 kept)."""
    import json as _json
    if not _STORE.exists():
        return []
    raw = None
    for attempt in range(5):
        try:
            raw = _STORE.read_text(encoding="utf-8")
            break
        except FileNotFoundError:
            return []
        except UnicodeDecodeError as e:
            raise RevenueStoreUnavailable(f"the revenue-events store is not valid UTF-8 ({e}); nothing was written") from e
        except PermissionError as e:
            if attempt == 4:
                raise RevenueStoreUnavailable(f"the revenue-events store stayed locked ({e})") from e
            time.sleep(0.05 * (attempt + 1))
        except OSError as e:
            raise RevenueStoreUnavailable(f"the revenue-events store could not be read ({e})") from e
    try:
        rows = _json.loads(raw)
    except ValueError as e:
        raise RevenueStoreUnavailable(f"the revenue-events store is unreadable ({e}); nothing was written") from e
    if not isinstance(rows, list) or not all(_event_ok(ev) for ev in rows):
        raise RevenueStoreUnavailable("the revenue-events store holds something that is not an event list; nothing "
                                      "was written")
    return rows


def _trim(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """W467 (register FU-043) — the cap drops only CONSUMED events, oldest first. It used to drop the oldest rows
    whatever their state, so a held entity's pending revenue vanished once 2000 newer events existed anywhere."""
    excess = len(rows) - _CAP
    if excess <= 0:
        return rows
    kept: List[Dict[str, Any]] = []
    for ev in rows:
        # W467 (refutation) — an event a cycle consumed and has not settled (it still carries the cycle's token) is in
        # flight: dropping it would leave that cycle nothing to give back if its first ledger write then fails
        # W1787 — a deliverable's cost on the books (its key) is the record a later sale reads to post it once: kept
        # G193 review 1 — nor a reversal (a person approved each): an event kept above whose answer was dropped would read as
        # never reversed, and could be reversed a second time
        if excess > 0 and ev.get("consumed") and not ev.get("consume_token") and not ev.get("deliverable_key") \
                and not ev.get("reverses"):
            excess -= 1
            continue
        kept.append(ev)
    return kept


def record_event(vsb_id: str, kind: str, amount_wst: float, source: str, ref: str = "",
                 note: str = "") -> Dict[str, Any]:
    """Append one economic event (kind: revenue | cost; VIRTUAL simulated WST only).
    §12 (W349) — the append is SERIALISED: the Round-10 concurrency audit measured 89% of
    recorded events destroyed under concurrent writers (unserialised load-modify-write clobbered
    the store). The cross-process store_lock makes recording exactly-once."""
    amount = float(amount_wst)
    if not math.isfinite(amount):
        # W472 (register FU-062) — a NaN or Infinity event would be written to a store its own reader then refuses
        raise ValueError(f"revenue event refused: amount must be finite, got {amount_wst!r}")
    ev = {"id": f"rev-{uuid.uuid4().hex[:10]}", "vsb_id": vsb_id, "kind": kind,
          "amount_wst": round(amount, 6), "source": source, "ref": ref,
          "note": note, "consumed": False,
          "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    with store_lock(_STORE):
        rows = _read_rows()
        rows.append(ev)
        atomic_write_json(_STORE, _trim(rows))
    return ev


def cost_on_the_books(deliverable_key: str) -> Optional[Dict[str, Any]]:
    """W1787 - the cost event already recorded for a deliverable (by its key), pending or consumed, or None."""
    return _cost_in(_read_rows(), deliverable_key)


def answered(rows: List[Dict[str, Any]]) -> Dict[str, str]:
    """Each event a reversal answered, and that reversal's id."""
    return {ev["reverses"]: ev["id"] for ev in rows if ev.get("reverses")}


def _cost_in(rows: List[Dict[str, Any]], deliverable_key: str) -> Optional[Dict[str, Any]]:
    """The deliverable's cost that stands. G193 (FU-3781) - one that was reversed is not on the books: the next sale posts it again."""
    gone = answered(rows)
    return next((dict(ev) for ev in rows if ev.get("kind") == "cost" and ev.get("deliverable_key") == deliverable_key
                 and ev.get("id") not in gone), None)


def record_sale(vsb_id: str, price_wst: float, receipt_id: str, deliverable_key: str, declared_cost_wst: float,
                note: str = "") -> Dict[str, Any]:
    """W1787 (P5.2; OWNER RULING 2026-11-22) - one sale of a listing made from an entity's deliverable, in virtual WST:
    a revenue event for the seller's entity (source marketplace_sale, ref the receipt) and, unless a cost event for the
    deliverable (its key) is already on the books, its declared cost as a cost event (source marketplace_sale_cost, ref
    the receipt). Both are appended under the store's one lock, so two sales cannot both post the cost; the next cycle
    consumes them as it consumes every event. Returns {"revenue": event, "cost": event or None, "cost_on_the_books":
    the earlier cost event or None}. Raises before writing anything when an amount is not finite and above zero."""
    for what, amount in (("price", price_wst), ("declared cost", declared_cost_wst)):
        if isinstance(amount, bool) or not isinstance(amount, (int, float)) or not math.isfinite(amount) or amount <= 0:
            raise ValueError(f"sale refused: the {what} must be a finite amount above zero, got {amount!r}")
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    def _ev(kind: str, amount: float, source: str, why: str) -> Dict[str, Any]:
        return {"id": f"rev-{uuid.uuid4().hex[:10]}", "vsb_id": vsb_id, "kind": kind,
                "amount_wst": round(float(amount), 6), "source": source, "ref": receipt_id,
                "note": why, "consumed": False, "at": now}
    with store_lock(_STORE):
        rows = _read_rows()
        rev = _ev("revenue", price_wst, "marketplace_sale", note or "a sale of the entity's deliverable (virtual WST)")
        rows.append(rev)
        before = _cost_in(rows, deliverable_key)
        cost = None
        if before is None:
            cost = {**_ev("cost", declared_cost_wst, "marketplace_sale_cost",
                          f"the declared cost of {deliverable_key}, posted once at its first sale (virtual WST)"),
                    "deliverable_key": deliverable_key}
            rows.append(cost)
        atomic_write_json(_STORE, _trim(rows))
    return {"revenue": rev, "cost": cost, "cost_on_the_books": before}


def peek_pending(vsb_id: str) -> Dict[str, Any]:
    """§12 (W313) — NON-CONSUMING view of a VSB's pending intake, with the exact event ids.
    The governed cycle peeks first and consumes ONLY after every gate passes — a materiality or
    policy hold must PRESERVE the recognised revenue it holds, never destroy it."""
    revenue = costs = 0.0
    sources: Dict[str, int] = {}
    ids = []
    items: Dict[str, Dict[str, Any]] = {}
    for ev in _read_rows():
        if ev.get("vsb_id") == vsb_id and not ev.get("consumed"):
            if ev.get("kind") == "revenue":
                revenue += float(ev.get("amount_wst") or 0.0)
            else:
                costs += float(ev.get("amount_wst") or 0.0)
            sources[ev.get("source", "?")] = sources.get(ev.get("source", "?"), 0) + 1
            ids.append(ev["id"])
            # W463 — per-event amounts, so a governed cycle can release exactly the events an approval names
            items[ev["id"]] = {"kind": ev.get("kind"), "amount_wst": float(ev.get("amount_wst") or 0.0),
                               "source": ev.get("source")}       # W881 (FU-1010) - where its value entered
    return {"revenue": round(revenue, 6), "costs": round(costs, 6), "events": len(ids),
            "sources": sources, "ids": ids, "items": items}


def consume_events(vsb_id: str, ids: list, token: Optional[str] = None) -> Dict[str, Any]:
    """Consume (exactly once) the SPECIFIC events a passed cycle recognised — the ids its peek saw.
    Events that arrived after the peek stay pending for the next cycle (never silently absorbed).
    §12 (W349) — serialised under the same store lock so exactly-once genuinely holds.

    W467 (register FU-022) — a governed cycle consumes BEFORE it runs, under a `token` stamped on each event it flips,
    and the answer names exactly the ids it flipped (`ids`), so a cycle that then writes nothing can give back exactly
    its own events (unconsume_events)."""
    want = set(ids or [])
    with store_lock(_STORE):
        return _consume_locked(vsb_id, want, token)


def _consume_locked(vsb_id: str, want: set, token: Optional[str] = None) -> Dict[str, Any]:
    rows = _read_rows()
    revenue = costs = 0.0
    sources: Dict[str, int] = {}
    flipped: List[str] = []
    for ev in rows:
        if ev.get("id") in want and ev.get("vsb_id") == vsb_id and not ev.get("consumed"):
            if ev.get("kind") == "revenue":
                revenue += float(ev.get("amount_wst") or 0.0)
            else:
                costs += float(ev.get("amount_wst") or 0.0)
            sources[ev.get("source", "?")] = sources.get(ev.get("source", "?"), 0) + 1
            ev["consumed"] = True
            ev["consumed_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            if token:
                ev["consume_token"] = token
            flipped.append(ev["id"])
    if flipped:
        atomic_write_json(_STORE, _trim(rows))
    return {"revenue": round(revenue, 6), "costs": round(costs, 6), "events": len(flipped), "sources": sources,
            "ids": flipped}


def unconsume_events(vsb_id: str, token: str) -> Dict[str, Any]:
    """W467 (register FU-022) — give back the events ONE cycle consumed (those stamped with its token) when that cycle
    wrote nothing to the ledger. Events another consumer took are never touched."""
    if not token:
        return {"events": 0, "ids": []}
    with store_lock(_STORE):
        rows = _read_rows()
        back: List[str] = []
        for ev in rows:
            if ev.get("vsb_id") == vsb_id and ev.get("consumed") and ev.get("consume_token") == token:
                ev["consumed"] = False
                ev.pop("consumed_at", None)
                ev.pop("consume_token", None)
                back.append(ev["id"])
        if back:
            atomic_write_json(_STORE, _trim(rows))
    return {"events": len(back), "ids": back}


def settle_consume_token(vsb_id: str, token: str) -> int:
    """W467 (refutation) — a cycle that wrote its ledger settles its consume: the token is cleared (the events stay
    consumed), so the cap may drop them in time. A settle that fails only keeps them longer."""
    if not token:
        return 0
    with store_lock(_STORE):
        rows = _read_rows()
        n = 0
        for ev in rows:
            if ev.get("vsb_id") == vsb_id and ev.get("consume_token") == token:
                ev.pop("consume_token", None)
                n += 1
        if n:
            atomic_write_json(_STORE, _trim(rows))
    return n


def _approval_for_token(vsb_id: str, token: str) -> Optional[Dict[str, Any]]:
    """W505 (FU-048) — the approval a cycle token spent, read from the constitutional ledger.

    `economy.cycle_intake_consumed` is written with the token and the approval's cca_id and consume_id, so the
    chain is where the link lives. Returns the `consumed` handle `_restore_consumed_approval` takes, or None
    when this token spent no approval (a non-material cycle) or the chain cannot be read — in which case
    nothing is restored, which is the old, restrictive behaviour rather than a guess.

    It returns None when `released_action_ran` is on the record for that consume_id: the caller must not give
    back an approval whose action started. That is checked HERE as well as inside the restore, because the two
    readers of this condition must not drift apart.
    """
    try:
        from agentic_core.gaas.v5.ueg import UEGLogger
        nodes = UEGLogger().recent(limit=2000)
    except Exception:
        return None
    hit = None
    for n in reversed(nodes):                       # newest first: the most recent consume of this token
        data = (n or {}).get("data") or {}
        if (data.get("type") == "economy.cycle_intake_consumed" and data.get("vsb_id") == vsb_id
                and data.get("token") == token):
            hit = data
            break
    if not hit or not hit.get("cca_id") or not hit.get("consume_id"):
        return None
    try:
        from agentic_core.api import change_control as _cca
        rec = _cca._load_change(hit["cca_id"])
    except Exception:
        return None
    if not isinstance(rec, dict):
        return None
    if any(e.get("event") == "released_action_ran" and e.get("consume_id") == hit["consume_id"]
           for e in (rec.get("audit_trail") or [])):
        # the action started and may have posted: never given back
        return None
    return {"cca_id": hit["cca_id"], "consume_id": hit["consume_id"],
            "release": hit.get("release"), "gate": hit.get("gate")}


def reconcile_stranded_consumes(min_age_s: float = 900.0) -> Dict[str, Any]:
    """W467 (refutation) — a cycle consumes its events BEFORE it runs; a process that died between that consume and the
    cycle's first ledger write left them consumed and never distributed, with nothing to find them. A consume still
    carrying a cycle token older than `min_age_s` is checked against its VSB's ledger (read strictly): an intake entry
    stamped with that token means the cycle posted — the token is settled; no such entry means nothing was posted —
    the events are given back to pending (economy.cycle_intake_reconciled). An unreadable ledger is skipped.

    W505 (FU-048) — the APPROVAL is given back too. Leaving it spent meant the next beat filed a fresh CRITICAL
    hold for the same events and the Owner decided the same distribution twice. The consume's own UEG record
    names the approval (cca_id + consume_id), and this pass has just proved from the ledger that the cycle wrote
    nothing — so the released action demonstrably never ran, which is the condition the restore exists for. An
    approval whose trail carries `released_action_ran` for that consume_id is still never given back: that
    marker means the action started and may have posted."""
    import calendar as _cal
    from agentic_core.economy.transfers import _ledger_path, _read_ledger_strict
    from agentic_core.economy.governance import _ueg_log
    report: Dict[str, Any] = {"stranded": 0, "given_back": 0, "settled": 0, "ledgers_unreadable": 0}
    now = time.time()
    groups: Dict[tuple, List[Dict[str, Any]]] = {}
    for ev in _read_rows():
        tok = ev.get("consume_token")
        if not (ev.get("consumed") and isinstance(tok, str) and tok.startswith("cyc-")):
            continue
        try:
            age = now - _cal.timegm(time.strptime(str(ev.get("consumed_at")), "%Y-%m-%dT%H:%M:%SZ"))
        except (ValueError, OverflowError):
            continue
        if age >= min_age_s:
            groups.setdefault((ev["vsb_id"], tok), []).append(ev)
    for (vsb_id, tok), evs in groups.items():
        report["stranded"] += 1
        path = _ledger_path(vsb_id)
        try:
            entries = _read_ledger_strict(path).get("entries", []) if path.exists() else []
        except Exception:
            report["ledgers_unreadable"] += 1
            continue
        if any(isinstance(e, dict) and e.get("ref") == tok for e in entries):
            settle_consume_token(vsb_id, tok)
            report["settled"] += 1
            try:        # a hold filed for events that were in fact distributed is retired now, not on some later cycle
                from agentic_core.economy.governance import retire_heartbeat_holds_for_consumed_events
                retire_heartbeat_holds_for_consumed_events(vsb_id)
            except Exception:
                pass
            continue
        back = unconsume_events(vsb_id, tok)
        report["given_back"] += 1
        # W505 (FU-048) — and the approval the consume spent, so the Owner is not asked twice for one
        # distribution. `_restore_consumed_approval` keeps every W463 give-back rule: it restores only while
        # that record's latest spend is still this consume, under the gate's own lock, and refuses when a newer
        # live or rejected record exists for the action.
        _appr = _approval_for_token(vsb_id, tok)
        if _appr:
            from agentic_core.economy.governance import _restore_consumed_approval
            _outcome = _restore_consumed_approval(
                _appr, vsb_id=vsb_id,
                reason=(f"the cycle holding token {tok} consumed these events and wrote no ledger entry, so the "
                        f"action this approval released never ran"))
            report.setdefault("approvals_restored", []).append({"cca_id": _appr.get("cca_id"),
                                                                "outcome": _outcome})
        else:
            report.setdefault("approvals_not_found", []).append(tok)
        _ueg_log({"type": "economy.cycle_intake_reconciled", "vsb_id": vsb_id, "token": tok, "event_ids": back["ids"],
                  "revenue_wst": round(sum(float(e.get("amount_wst") or 0.0) for e in evs if e.get("kind") == "revenue"), 6),
                  "note": "a cycle consumed these events and never wrote its ledger (its process stopped, or its "
                          "own give-back failed); they are pending again for the next cycle",
                  "disclaimer": "Virtual/simulated WST — no real funds moved."})
    return report


# W503 (FU-045) — `consume_pending` and its `_consume_pending_locked` helper are DELETED. Nothing called
# either (measured: no import, no reference outside this file and the register row), and the pair drained
# EVERY pending event with no governance gate. The live path is the gated trio `peek_pending` →
# `consume_events` → `unconsume_events` (W465-W467), which exists because consuming before the gates
# destroyed money a hold then refused. An ungated drain sitting beside the gated one is a defect waiting
# for its first caller, so it is removed rather than left as a convenience.


def pending_summary(vsb_id: str | None = None) -> Dict[str, Any]:
    """Read-only view of unconsumed events (all VSBs, or one).

    W506 (FU-075) - the counts say whether the store could be read WHOLE. A truncated revenue store used
    to yield a recoverable prefix and this summary reported fewer pending events with nothing said, so a
    reader could not tell a small number from an incomplete one.
    """
    _all, _why = _load_reported()
    rows = [e for e in _all if not e.get("consumed")
            and (vsb_id is None or e.get("vsb_id") == vsb_id)]
    return {"pending_events": len(rows),
            **({"store_incomplete": _why,
                "counts_are_incomplete": True} if _why else {}),
            "pending_revenue_wst": round(sum(e["amount_wst"] for e in rows if e["kind"] == "revenue"), 6),
            "pending_cost_wst": round(sum(e["amount_wst"] for e in rows if e["kind"] == "cost"), 6),
            "events": rows[-50:]}


# ── G193 (FU-3554): a wrong event is answered by one opposite event ────────────────────────────────────────────────────
#  sources whose other side stands in another book: why such an event is not reversed by itself
OTHER_SIDE = {
    "marketplace_sale": "a sale is reversed whole, by its receipt, so that the buyer's wallet is credited too",
    "commerce_refund": "a refund credited the buyer's wallet, and is answered by a new purchase",
    "event_reversal": "a reversal is not reversed: record what happened again",
    "return_reversal": "a reversal is not reversed: record what happened again",
}


class EventRefused(ValueError):
    def __init__(self, status: int, why: str):
        super().__init__(why)
        self.status = status


def events_of(vsb_id: str) -> List[Dict[str, Any]]:
    """The entity's events, each saying which event answers it, if one does."""
    rows = [e for e in _read_rows() if e.get("vsb_id") == vsb_id]
    by = answered(rows)
    return [{**e, "reversed_by": by.get(e["id"])} for e in rows]


def reverse_event(vsb_id: str, event_id: str, cca_id: str, whole: bool = False) -> Dict[str, Any]:
    """ONE new event of the other kind and the same amount, naming the event it answers and the approval. An event no cycle took yet
    and its opposite are closed together, so neither enters the books; one that was taken is answered in the next cycle's intake. The
    amount answered never changes. `whole`: a sale's own reversal, which credits the wallet too."""
    with store_lock(_STORE):
        rows = _read_rows()
        e = next((x for x in rows if x["id"] == event_id and x["vsb_id"] == vsb_id), None)
        if e is None:
            raise EventRefused(404, f"This entity's events hold no '{event_id[:40]}'. Nothing was changed.")
        done = next((x for x in rows if x.get("reverses") == event_id), None)
        if done:
            raise EventRefused(409, f"The event {event_id} was already reversed, by {done['id']}. Nothing was changed.")
        if e.get("source") in OTHER_SIDE and not whole:
            raise EventRefused(409, f"This event is not reversed by itself: {OTHER_SIDE[e['source']]}. Nothing was changed.")
        contra = _opposite(vsb_id, "cost" if e.get("kind") == "revenue" else "revenue", e["amount_wst"], "event_reversal",
                           event_id, cca_id)
        if not e.get("consumed"):
            at = contra["at"]
            e.update(consumed=True, consumed_at=at, closed_by=contra["id"])
            contra.update(consumed=True, consumed_at=at)
        rows.append(contra)
        atomic_write_json(_STORE, _trim(rows))
    return contra


def _opposite(vsb_id: str, kind: str, amount: float, source: str, reverses: str, cca_id: str) -> Dict[str, Any]:
    return {"id": f"rev-{uuid.uuid4().hex[:10]}", "vsb_id": vsb_id, "kind": kind, "amount_wst": amount, "source": source,
            "ref": reverses, "reverses": reverses, "cca_id": cca_id, "consumed": False,
            "note": f"reversal of {reverses} (virtual WST)", "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}


def answer_return(vsb_id: str, return_id: str, amount: float, cca_id: str) -> Dict[str, Any]:
    """The part of a wrong venture return a cycle took already, as one cost for the next cycle; asked twice, the same one."""
    with store_lock(_STORE):
        rows = _read_rows()
        ev = next((x for x in rows if x.get("reverses") == return_id), None)
        if ev is None:
            ev = _opposite(vsb_id, "cost", round(amount, 2), "return_reversal", return_id, cca_id)
            atomic_write_json(_STORE, _trim([*rows, ev]))
    return ev

