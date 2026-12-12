"""Inter-VSB transfers (§federation seed) — generated Enterprise IDBOs TRANSACT with each other.

Semantics (virtual WST only — no real funds, real-money rails stay Owner-gated):
  • The SENDER pays from its reserve fund — a balanced double-entry posting
    (Dr transfer_out expense / Cr reserve_fund), refused when the fund can't cover it
    (no negative virtual balances, no money from nothing).
  • The RECEIVER's amount queues as PENDING and is consumed by its NEXT metabolic cycle as
    intake revenue — so the received WST genuinely enters the receiver's §4 waterfall
    (the same recycle pattern as venture returns, W259).
  • The receiver must be a REGISTERED living VSB (no transfers into the void).
"""
from __future__ import annotations

import calendar
import logging
import math
import time
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple

from agentic_core.config import atomic_write_json, data_path, store_lock
from agentic_core.economy.ledger import LedgerUnavailable

_PENDING_STORE = data_path("economy_pending_transfers.json")
logger = logging.getLogger(__name__)


class SenderLedgerUnavailable(LedgerUnavailable):
    """W466 (third refutation) — the sender's ledger exists but cannot be read whole: no transfer is posted (a tolerant
    read would debit against a valid prefix while a stranded debit on the unreadable part stays hidden). W468: one kind
    of LedgerUnavailable, raised from the ledger's own strict read."""


class SimulationCannotFund(ValueError):
    """W658 - the sender is not a registered entity. A ValueError, so every caller's existing 400 path answers
    it with this message and nothing is posted."""


class TransferNotDebited(RuntimeError):
    """W466 — a replay-only call (require_debit=True) found no debit for its transfer id on the sender's ledger.
    Nothing was posted: a reconciliation never debits."""


class PendingStoreUnavailable(RuntimeError):
    """The pending-transfers store exists but cannot be read whole. Nothing is written. (Deliberately not a ValueError:
    the transfer route reads ValueError as a refused funds check.)"""


def _read_pending() -> Dict[str, Any]:
    """W465 — STRICT read of the pending-transfers store for every WRITER. The tolerant read answered {} for a store it
    could not read (re-encoded, a BOM, an OSError), and the write that followed replaced every receiver's pending
    intake and credited-id record with one receiver's — destroying queued receipts, and letting a settlement's late
    replay credit its provider a second time."""
    import json as _json
    if not _PENDING_STORE.exists():
        return {}
    raw = None
    for attempt in range(5):
        try:
            raw = _PENDING_STORE.read_text(encoding="utf-8")
            break
        except FileNotFoundError:
            return {}
        except UnicodeDecodeError as e:
            raise PendingStoreUnavailable(f"the pending-transfers store is not valid UTF-8 ({e}); nothing was written") from e
        except PermissionError as e:
            if attempt == 4:
                raise PendingStoreUnavailable(f"the pending-transfers store stayed locked ({e})") from e
            time.sleep(0.05 * (attempt + 1))
        except OSError as e:
            raise PendingStoreUnavailable(f"the pending-transfers store could not be read ({e})") from e
    try:
        d = _json.loads(raw)
    except ValueError as e:
        raise PendingStoreUnavailable(f"the pending-transfers store is unreadable ({e}); nothing was written") from e
    if not isinstance(d, dict):
        raise PendingStoreUnavailable("the pending-transfers store is not a pending-transfers document; nothing was written")
    # W465 (fifth refutation) — every record's shape too: a record the intake could not do arithmetic on (a null
    # consumed total, a string, NaN or negative amount, a non-list queue) passed the document check, so the gate
    # measured receipts the cycle then refused (an Owner approval spent on a cycle that took nothing), and a transfer
    # to that receiver debited the sender before failing. The store is refused whole, before any debit or estimate.
    bad = next((k for k, rec in d.items() if not _record_ok(rec)), None)
    if bad is not None:
        raise PendingStoreUnavailable(f"the pending-transfers store holds a malformed record for {str(bad)[:80]}; "
                                      "nothing was written")
    return d


def _amount_ok(v: Any) -> bool:
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return False
    try:
        return math.isfinite(v) and v >= 0
    except OverflowError:          # an integer too large for a float is no amount any writer produces
        return False


def _record_ok(rec: Any) -> bool:
    """A receiver's pending record as record_transfer and consume_pending_transfers write it — down to the ids,
    which record_transfer hashes after the debit (an unhashable id failed there, leaving the sender debited)."""
    if not isinstance(rec, dict):
        return False
    if not _amount_ok(rec.get("pending_wst", 0.0)) or not _amount_ok(rec.get("consumed_total_wst", 0.0)):
        return False
    transfers = rec.get("transfers")
    if transfers is not None and not (isinstance(transfers, list) and all(
            isinstance(t, dict) and isinstance(t.get("transfer_id"), (str, type(None))) for t in transfers)):
        return False
    credited = rec.get("credited_ids")
    return credited is None or (isinstance(credited, list) and all(isinstance(i, str) for i in credited))


def _receiver_id_ok(to_vsb: Any, transfer_id: str = "xfer-0000000000") -> None:
    """W465 (register FU-046) — a debit is recognised by its system memo head, which ends at the first ' — '. The
    memo record_transfer WRITES is checked, not the bare id: a receiver or transfer id that puts the separator into
    that memo (inside the id, or a dash at its edge, which the template's spaces complete) would hide the transfer's own
    debit from a replay, which would then debit again."""
    if not _memo_names(f"inter-VSB transfer → {to_vsb} ({transfer_id})", transfer_id):
        raise ValueError("A receiver or transfer id cannot put ' — ' into the transfer's memo (it would hide the "
                         "transfer's own debit from a replay).")


def _intake_fields(what: str) -> dict:
    """W502 (FU-163) — the queued-intake wording, computed from whether a next cycle is actually coming."""
    try:
        from agentic_core.economy.living_vsbs import intake_note
        n = intake_note(what)
        return {"settlement": n["note"], "autonomous_cycles": n["autonomous_cycles"]}
    except Exception:
        # the fact cannot be known: say that, rather than promising a cycle
        return {"settlement": (f"{what} is queued as intake revenue; whether a next metabolic cycle is "
                               f"scheduled could not be determined here"),
                "autonomous_cycles": None}


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _validate_shape(from_vsb: str, to_vsb: str, amount: float) -> float:
    # W442 — NaN passed EVERY guard below (nan <= 0 and reserve < nan are both False), and one
    # NaN posting set reserve_fund=NaN, permanently disabling the insufficient-funds check.
    if not math.isfinite(float(amount)):
        raise ValueError("Transfer amount must be a finite number.")
    amount = round(float(amount), 2)
    if amount <= 0:
        raise ValueError("Transfer amount must be positive.")
    if from_vsb == to_vsb:
        raise ValueError("A VSB cannot transfer to itself.")
    _receiver_id_ok(to_vsb)
    from agentic_core.economy.living_vsbs import _load as _living
    if to_vsb not in _living():
        raise KeyError(f"Receiver '{to_vsb}' is not a registered living VSB — no transfers into the void.")
    return amount


def validate_transfer(from_vsb: str, to_vsb: str, amount: float) -> float:
    """Side-effect-free validation (callable BEFORE the governance gate so errors map to clean HTTP
    codes). Raises ValueError (→400) on bad amounts/self-transfer/insufficient funds, KeyError
    (→404) when the receiver is not a registered living VSB, SenderLedgerUnavailable (→503) when the
    sender's ledger cannot be read whole. Returns the rounded amount."""
    # W442 — NaN passed EVERY guard below (nan <= 0 and reserve < nan are both False), and one
    # NaN posting set reserve_fund=NaN, permanently disabling the insufficient-funds check.
    amount = _validate_shape(from_vsb, to_vsb, amount)
    #  W658 (Owner ruling 2026-10-10) - A SIMULATION DOES NOT FUND AN ENTITY. The receiver has always had to be
    #  registered; the sender did not, so an unregistered scope's simulated reserve could be moved into a
    #  registered entity's books. Refused here, before anything is read or posted. StoreUnavailable propagates
    #  (-> 503): an unreadable roster is not an answer.
    from agentic_core.economy.living_vsbs import is_registered as _is_registered
    if not _is_registered(from_vsb):
        raise SimulationCannotFund(
            f"'{from_vsb}' is not a registered living entity: its books are a simulation, and a simulation's "
            f"funds are not transferred into a registered entity. Nothing was debited or credited.")
    from agentic_core.economy.ledger import VirtualLedger
    sender = VirtualLedger(from_vsb)
    if sender.load_error:
        # W468 (register FU-041) — an unreadable ledger read as empty books, so this answered "insufficient funds:
        # 0.0" (a 400) for an entity whose funds are unknown
        raise SenderLedgerUnavailable(f"{sender.load_error}; nothing was debited")
    # W505 (FU-065) — A LEDGER THAT PREDATES DOUBLE ENTRY IS NOT AN EMPTY FUND. `accounts` is the
    # double-entry view, added in W256. A ledger written before it carries `entries` and `balances` and no
    # `accounts` at all, and the strict read accepts that (it refuses entries without BALANCES, not
    # without accounts). This then read reserve_fund as 0.0 and refused every transfer with "reserve fund
    # holds 0.0 WST" — a false statement about the entity's money, made while the legacy view showed
    # reserves. Migrating the books here would mean synthesising postings for history nobody recorded,
    # which in a money ledger is the worse defect, so the cause is SAID and the repair is named.
    _accounts = sender._data.get("accounts")
    #  W1000 - NEW BOOKS ARE NOT OLD BOOKS. A ledger that has never posted is written with an empty accounts view
    #  (ledger._new_books), and this read it as one that predates double entry: a new entity's first transfer was
    #  refused with "repair the books first", and a repair rebuilds nothing from no postings, so every transfer
    #  from it was refused that way until a cycle had posted. Books with no posting, no legacy entry and no legacy
    #  balance hold 0.0 in every account, and are answered as the empty fund they are.
    _never_posted = (isinstance(_accounts, dict) and not _accounts and not sender._data.get("postings")
                     and not sender._data.get("entries")
                     and not any((sender._data.get("balances") or {}).values()))
    if not _never_posted and (not isinstance(_accounts, dict) or "reserve_fund" not in _accounts):
        _legacy = round((sender._data.get("balances") or {}).get("reserves", 0.0), 2)
        raise SenderLedgerUnavailable(
            f"{from_vsb}'s ledger predates double-entry bookkeeping: it has no `accounts` view, so the "
            f"reserve fund's balance cannot be read and no transfer can be validated against it. "
            + (f"Its legacy cumulative view shows {_legacy} WST of reserves, which is NOT the same figure "
               f"and is not a spendable balance. " if _legacy else "")
            + f"Nothing was debited. Repair the books first (POST /api/v1/economy/ledger/{from_vsb}/repair), "
              f"which rebuilds the double-entry accounts from the postings.")
    reserve = round(_accounts.get("reserve_fund", 0.0), 2)
    if reserve < amount:
        raise ValueError(f"Insufficient virtual funds: {from_vsb} reserve fund holds {reserve} WST "
                         f"< transfer {amount} WST.")
    return amount


def record_transfer(from_vsb: str, to_vsb: str, amount: float, memo: str = "",
                    transfer_id: str | None = None, require_debit: bool = False) -> Dict[str, Any]:
    """One inter-VSB transfer: checks the amount's shape and refuses a self-transfer, then — only for a
    transfer id not yet debited — checks the receiver's liveness and the sender's funds inside the ledger lock
    (a replay skips both and repairs a missing receiver leg), posts the sender's books, queues
    the receiver's intake. Virtual funds are conserved — nothing created, nothing negative.

    W442 — the funds check now runs ATOMICALLY with the debit (inside the ledger's store lock):
    two concurrent transfers both reading reserve=100 used to both pass validation and both post.
    A caller-supplied transfer_id makes the posting IDEMPOTENT (the gaas fallback path could
    retry after the action had already executed — one request, two debits).

    W466 — a new debit carries its transfer as DATA (`transfer`: id, receiver, amount; `receiver_leg`: open), and
    the leg is closed once the receiver's queue holds the id, so a debit whose receiver leg never landed can be
    FOUND and completed (reconcile_receiver_legs). require_debit=True is the replay-only mode a completion uses: a
    transfer id with no debit raises TransferNotDebited and nothing is posted."""
    from agentic_core.economy.ledger import VirtualLedger
    sender = VirtualLedger(from_vsb)
    transfer_id = transfer_id or f"xfer-{uuid.uuid4().hex[:10]}"
    # W465 — refuse BEFORE debiting while the receiver's queue cannot be read (a debit then had nowhere to land)
    _read_pending()
    # W463 — a REPLAY of a transfer whose debit already posted must reach the W442 receiver-leg repair. The
    # funds pre-check (the post-debit reserve can be below the amount) and the receiver-liveness check (the
    # receiver was checked when the debit posted; a later deregistration or a raced registry read would
    # strand the debited WST) used to refuse it first. So only the amount's own shape is checked up front;
    # liveness and funds are checked INSIDE the ledger lock, and only for a transfer not yet debited.
    if not math.isfinite(float(amount)):
        raise ValueError("Transfer amount must be a finite number.")
    amount = round(float(amount), 2)
    if amount <= 0:
        raise ValueError("Transfer amount must be positive.")
    if from_vsb == to_vsb:
        raise ValueError("A VSB cannot transfer to itself.")
    _receiver_id_ok(to_vsb, transfer_id)
    with store_lock(sender.path):
        # W468 — the ledger's own strict read (one reader): the books this debit is checked and posted against are
        # the whole file, or nothing is posted
        try:
            sender._data = sender._load()
        except LedgerUnavailable as err:
            raise SenderLedgerUnavailable(f"{err}; nothing was debited") from err
        reserve = round((sender._data.get("accounts") or {}).get("reserve_fund", 0.0), 2)
        # W504 (FU-285) — THE DEBIT, not just the fact of one. This asked only whether a posting for this
        # id exists; the repair below then credited the receiver with the `amount` and `to_vsb` the CALLER
        # passed. A settlement replay re-reads those from its contract, so the receiver's credit came from
        # the contract while the sender's debit came from an earlier attempt. A repair completes ONE
        # specific debit, so its figures must be that debit's.
        _prior = next((p for p in sender._data.get("postings", []) if _posting_names(p, transfer_id)), None)
        already = _prior is not None
        if already:
            posted = False
        elif require_debit:
            raise TransferNotDebited(f"no debit for transfer {transfer_id} on {from_vsb}'s ledger — nothing was posted")
        else:
            from agentic_core.economy.living_vsbs import _load as _living
            _roster658 = _living()
            if to_vsb not in _roster658:
                raise KeyError(f"Receiver '{to_vsb}' is not a registered living VSB — no transfers into the void.")
            if from_vsb not in _roster658:
                raise SimulationCannotFund(
                    f"'{from_vsb}' is not a registered living entity: its books are a simulation, and a "
                    f"simulation's funds are not transferred into a registered entity. Nothing was debited.")
            if reserve < amount:
                raise ValueError(f"Insufficient virtual funds: {from_vsb} reserve fund holds "
                                 f"{reserve} WST < transfer {amount} WST.")
            posting = sender._apply_posting("transfer_out", "reserve_fund", amount,
                                            source="inter_vsb_transfer",
                                            memo=f"inter-VSB transfer → {to_vsb} ({transfer_id})"
                                                 + (f" — {memo}" if memo else ""))
            posting["transfer"] = {"id": transfer_id, "to_vsb": to_vsb, "amount_wst": amount}
            posting["receiver_leg"] = "open"
            sender._save()
            posted = True

    # W504 (FU-285) — a REPAIR credits what was DEBITED. The ledger is the truth about a posted debit;
    # the caller's arguments are only a request to finish it. Where they disagree the debit wins and the
    # disagreement is reported, because silently crediting a different figure than was debited is the
    # defect. Not reachable today (a contract's price_wst and provider_vsb are written once at creation and
    # no route amends them), so this closes the shape before it can become reachable.
    _debited = (_prior or {}).get("transfer") or {} if already else {}
    _credit_amount, _credit_to = amount, to_vsb
    _repair_mismatch = None
    if already and _debited:
        _dam = _debited.get("amount_wst")
        _dto = _debited.get("to_vsb")
        _differs = {}
        if isinstance(_dam, (int, float)) and round(float(_dam), 2) != amount:
            _differs["amount_wst"] = {"debited": round(float(_dam), 2), "requested": amount}
            _credit_amount = round(float(_dam), 2)
        if isinstance(_dto, str) and _dto and _dto != to_vsb:
            _differs["to_vsb"] = {"debited": _dto, "requested": to_vsb}
            _credit_to = _dto
            _receiver_id_ok(_credit_to, transfer_id)   # the receiver actually credited is validated too
        if _differs:
            _repair_mismatch = {
                "transfer_id": transfer_id, "differs": _differs,
                "credited": "the DEBITED figures — a repair completes the debit on the sender's ledger, "
                            "it does not re-price the transfer from the caller's arguments",
            }

    # queue the receiver's intake (consumed by its next metabolic cycle → enters its waterfall)
    repaired = False
    with store_lock(_PENDING_STORE):
        d = _read_pending()
        # W504 (FU-285) — keyed on the receiver the DEBIT names. Correcting only the amount would credit
        # the right figure into the queue of the receiver the caller named, which is the same defect one
        # field over: the idempotency check below reads THIS entity's credited_ids, so the key decides
        # whether a replay is seen as already credited at all.
        rec = d.get(_credit_to) or {"vsb_id": _credit_to, "pending_wst": 0.0, "transfers": []}
        # W442 refuter catch: a first attempt can die BETWEEN the sender's debit and this queue
        # write; the replay then found the debit, skipped the queue unconditionally, and reported
        # green — sender debited, receiver never credited. A replay now REPAIRS the missing leg.
        # W465 — whether this id was already credited is read from a DURABLE, untrimmed record. The display list keeps
        # only the last 50 transfers, and a settlement now replays its persisted transfer id after any delay: once 50
        # other transfers had reached the receiver, the replay found nothing and credited the receiver again (virtual
        # WST created). Records written before W465 seed the durable list from the display list (a late replay was
        # impossible then: every id was minted per request).
        credited = rec.get("credited_ids")
        if not isinstance(credited, list):
            credited = [t.get("transfer_id") for t in (rec.get("transfers") or []) if t.get("transfer_id")]
        queued = transfer_id in set(credited)
        # never credit an id already credited, even on a fresh debit: once a settlement retries under the id its claim
        # persisted, two requests can carry one id, and "posted" alone credited the receiver a second time when the
        # other request had queued it first
        if not queued:
            repaired = (not posted) and (not queued)
            rec["pending_wst"] = round(rec.get("pending_wst", 0.0) + _credit_amount, 2)
            rec["transfers"] = (rec.get("transfers") or [])[-49:] + [{
                "transfer_id": transfer_id, "from_vsb": from_vsb, "amount_wst": _credit_amount,
                **({"requested_amount_wst": amount} if _credit_amount != amount else {}),
                "memo": memo, "at": _now()}]
            rec["credited_ids"] = credited + [transfer_id]
            d[_credit_to] = rec
            atomic_write_json(_PENDING_STORE, d)

    # W466 — the receiver's queue holds the id: close the debit's leg (a close that does not land leaves it open; the
    # reconciliation then finds the id already credited and only closes it)
    leg_closed = _close_receiver_leg(from_vsb, transfer_id)

    return {
        "transfer_id": transfer_id, "from_vsb": from_vsb, "to_vsb": _credit_to,
        "amount_wst": _credit_amount, "memo": memo, "at": _now(),
        # W504 (FU-285) — when a repair's figures came from the debit rather than from the caller's
        # arguments, the answer says so and says what disagreed. Silence here would let a caller book a
        # figure it never moved.
        # The settlement route returns this whole record as its `transfer` field (economy.py:1425), so the
        # disclosure TRAVELS to the API caller. No page arm renders it, deliberately: the condition cannot
        # occur while price_wst and provider_vsb are written once at creation, and an arm for an
        # unreachable state is dead UI no guard can exercise. If either field ever becomes amendable, the
        # surface that shows a settlement has to read this.
        **({"repair_used_debited_figures": _repair_mismatch,
            "requested_amount_wst": amount, "requested_to_vsb": to_vsb} if _repair_mismatch else {}),
        # on an idempotent replay the debit already happened — reserve is already post-debit
        "idempotent_replay": not posted,
        "replay_repaired_receiver_leg": repaired,
        "sender_reserve_fund_after_wst": round(reserve - amount, 2) if posted else reserve,
        "receiver_pending_wst": rec["pending_wst"],
        "receiver_leg_closed": leg_closed,
        # W502 (FU-163) — this promised a cycle that is not coming: autonomous cycles are OFF by
        # default, and the entity's own living statement says so while this line said otherwise
        **_intake_fields("this transfer"),
        "disclaimer": "Virtual/simulated WST — no real funds moved.",
    }


def _memo_names(memo, transfer_id: str) -> bool:
    """Whether a posting memo is THE memo record_transfer wrote for this id: "inter-VSB transfer → <to> (<id>)",
    optionally followed by " — <caller's memo>". W465: the id used to be matched anywhere in the memo, and the
    caller's memo text is appended verbatim — a transfer whose memo merely CONTAINED "(<id>)" read as that id's
    debit (harmless while ids were minted per request; a settlement's id is persisted and reused on a retry).
    Only the system-written part before the caller's memo counts; the bracket keeps xfer-abc from matching xfer-abcd."""
    head = str(memo or "").split(" — ", 1)[0]
    return head.startswith("inter-VSB transfer → ") and head.endswith(f"({transfer_id})")


def _posting_names(posting, transfer_id: str) -> bool:
    """A posting is this transfer's DEBIT: the transfer_out/reserve_fund entry with its system memo."""
    return (isinstance(posting, dict) and posting.get("debit") == "transfer_out"
            and _memo_names(posting.get("memo"), transfer_id))


def debit_posted(from_vsb: str, transfer_id: str) -> bool:
    """W463 — whether the sender's books carry this transfer's debit. record_transfer posts the debit
    and queues the receiver in two steps, so a failure after the debit is not "nothing posted": a caller
    deciding whether to give back a spent approval must ask the ledger, not its own progress flag.
    Raises if the ledger cannot be read (the caller must then assume it posted).

    Reads STRICTLY: the ledger's own loader is tolerant by design (an unreadable or half-written file reads
    as empty books), and "empty" here would mean "never debited" — giving back an approval whose transfer
    did debit. Only a ledger file that does not exist is a genuine "no debit". It reads WITHOUT the store
    lock: every write of this transfer id was made by the asking request's own calls, which have returned,
    and atomic_write_json (os.replace) means an unlocked read sees a whole file — so a writer holding the
    lock for another transfer can no longer keep the answer (and the approval) hostage."""
    path = _ledger_path(from_vsb)
    if not path.exists():
        return False
    data = _read_ledger_strict(path)
    return any(_posting_names(p, transfer_id) for p in data.get("postings", []))


def _ledger_path(vsb_id: str):
    from agentic_core.economy.ledger import _STORE as _LEDGERS
    return _LEDGERS / f"{vsb_id}_ledger.json"


def _read_ledger_strict(path) -> Dict[str, Any]:
    """A ledger read that raises (LedgerUnavailable) rather than answering empty books. W468: the ledger's own strict
    read, shape-checked — this module no longer keeps a second reader of its own."""
    from agentic_core.economy.ledger import read_strict
    name = getattr(path, "name", str(path))
    return read_strict(path, name[: -len("_ledger.json")] if name.endswith("_ledger.json") else name)


def _close_receiver_leg(from_vsb: str, transfer_id: str) -> bool:
    """W466 — mark the debit's receiver leg credited, under the ledger's lock, from a STRICT read (a tolerant read of
    an unreadable ledger would write empty books back). Returns whether a leg was closed; never raises."""
    path = _ledger_path(from_vsb)
    try:
        with store_lock(path):
            if not path.exists():
                return False
            data = _read_ledger_strict(path)
            closed, dirty = False, False
            for p in data.get("postings", []) or []:
                if not (_posting_names(p, transfer_id) and isinstance(p.get("transfer"), dict)):
                    continue
                if p.get("receiver_leg") == "open":
                    p["receiver_leg"], p["receiver_leg_closed_at"] = "credited", _now()
                    closed = dirty = True
                elif p.get("receiver_leg") == "credited":
                    closed = True          # closed already (a concurrent completion or the original request)
            if dirty:
                atomic_write_json(path, data)
            return closed
    except Exception as err:
        logger.warning("could not close the receiver leg of %s on %s's ledger: %s", transfer_id, from_vsb, err)
        return False


def _age_s(ts: Any, now: float) -> Optional[float]:
    try:
        return now - calendar.timegm(time.strptime(str(ts), "%Y-%m-%dT%H:%M:%SZ"))
    except (ValueError, OverflowError):
        return None


def _open_receiver_legs(min_age_s: float, from_vsb: Optional[str] = None) -> Tuple[List[Dict[str, Any]], int]:
    """Every debit whose receiver leg is still open, from a strict read of each ledger (unreadable ledgers are
    counted, never guessed at). Only debits made since W466 carry the marker: an unmarked debit is never a candidate
    (records written before W466 could not tell a credited id from an uncredited one once it left the receiver's
    50-row window, so completing them could credit a receiver twice)."""
    from agentic_core.economy.ledger import _STORE as _LEDGERS
    now = time.time()
    legs: List[Dict[str, Any]] = []
    unreadable = 0
    paths = [_ledger_path(from_vsb)] if from_vsb is not None else sorted(_LEDGERS.glob("*_ledger.json"))
    for path in paths:
        if not path.exists():
            continue
        try:
            data = _read_ledger_strict(path)
        except Exception:
            unreadable += 1
            continue
        sender = path.name[: -len("_ledger.json")]
        for p in data.get("postings", []) or []:
            t = p.get("transfer") if isinstance(p, dict) else None
            if not (isinstance(t, dict) and p.get("receiver_leg") == "open" and p.get("debit") == "transfer_out"):
                continue
            tid, to_vsb = t.get("id"), t.get("to_vsb")
            if not (isinstance(tid, str) and isinstance(to_vsb, str) and _posting_names(p, tid)):
                continue
            amount = p.get("amount")
            if not (_amount_ok(amount) and _amount_ok(t.get("amount_wst")) and round(float(amount), 2)
                    == round(float(t.get("amount_wst")), 2) and amount > 0):
                continue
            age = _age_s(p.get("ts"), now)
            if age is None or age < min_age_s:
                continue
            memo = str(p.get("memo") or "")
            legs.append({"transfer_id": tid, "from_vsb": sender, "to_vsb": to_vsb, "amount_wst": round(float(amount), 2),
                         "memo": memo.split(" — ", 1)[1] if " — " in memo else "", "debited_at": p.get("ts"),
                         "age_s": round(age, 1)})
    return legs, unreadable


def open_legs_for(from_vsb: str) -> Dict[str, Any]:
    """W466 (second refutation) — a sender's open legs as the page must show them: only a debit whose receiver credit is
    MISSING is stranded. A leg the receiver's queue already holds (its close did not land) is nothing to complete, and a
    payment a live settlement claim is completing belongs to that settlement — both listed apart, never as stranded.
    When the receiver queue cannot be read, the legs are listed with receiver_unknown (whether they landed is unknown)."""
    legs, unreadable = _open_receiver_legs(0.0, from_vsb)
    out: Dict[str, Any] = {"open": [], "credited_unclosed": [], "settling": [], "ledger_unreadable": bool(unreadable),
                           "receiver_queue_unreadable": False}
    try:
        pending = _read_pending()
    except PendingStoreUnavailable:
        pending, out["receiver_queue_unreadable"] = None, True
    claims = _live_settle_claims() or set()
    for g in legs:
        row = {k: g[k] for k in ("transfer_id", "to_vsb", "amount_wst", "debited_at")}
        if g["transfer_id"] in claims:
            out["settling"].append(row)
            continue
        if pending is None:
            out["open"].append({**row, "receiver_unknown": True})
            continue
        rec = pending.get(g["to_vsb"]) or {}
        credited = rec.get("credited_ids") if isinstance(rec.get("credited_ids"), list) else [
            t.get("transfer_id") for t in (rec.get("transfers") or []) if isinstance(t, dict)]
        (out["credited_unclosed"] if g["transfer_id"] in set(credited) else out["open"]).append(row)
    return out


def _live_settle_claims() -> Optional[set]:
    """Transfer ids a service-contract settle is completing right now (a live claim). None when the contract store
    cannot be read (a completion stays money-safe then: the settle's own replay and this one credit the id once)."""
    try:
        from agentic_core.api.economy import _claim_live, _read_contracts
        return {c["settling"].get("transfer_id") for c in _read_contracts()
                if isinstance(c, dict) and isinstance(c.get("settling"), dict) and _claim_live(c["settling"])}
    except Exception:
        return None


_RECONCILE_FAILURES_LOGGED: set = set()


def audit_unmarked_debits(from_vsb: Optional[str] = None, limit: int = 200,
                          keep: Optional[Callable[[str], bool]] = None) -> Dict[str, Any]:
    """§15 (W502, FU-047) — LIST the transfer_out debits that carry no W466 marker, so a stranded one no
    longer has to be found by hand. READ-ONLY: it completes nothing and recommends nothing.

    A marked debit is handled by `reconcile_receiver_legs`. An unmarked one cannot be completed safely
    because nothing recorded whether its receiver was credited, so each is an Owner decision. What this
    can say per entry: the sender, the amount, the memo and whether the ledger names a credited id for it.
    What it cannot say, and says so: whether the receiver was actually credited.
    """
    from agentic_core.economy.ledger import _STORE as _LEDGERS
    out: Dict[str, Any] = {"unmarked": [], "unmarked_total": 0, "ledgers_read": 0,
                           "ledgers_unreadable": 0, "truncated": False}
    paths = [_ledger_path(from_vsb)] if from_vsb is not None else sorted(_LEDGERS.glob("*_ledger.json"))
    for path in paths:
        if not path.exists():
            continue
        #  review 2 of G08 (FU-2644) - `keep`: the entities whose ledgers this caller's listing holds (owner_ids.listed);
        #  a ledger it does not hold is neither read nor counted nor named
        if keep is not None and not keep(path.name[: -len("_ledger.json")]):
            continue
        try:
            data = _read_ledger_strict(path)
        except Exception as err:
            out["ledgers_unreadable"] += 1
            out.setdefault("unreadable_detail", []).append(f"{path.name}: {type(err).__name__}")
            continue
        out["ledgers_read"] += 1
        sender = path.name[: -len("_ledger.json")]
        credited = [str(x) for x in (data.get("credited_ids") or []) if isinstance(x, (str, int))]
        for i, p in enumerate(data.get("postings", []) or []):
            if not isinstance(p, dict) or p.get("debit") != "transfer_out":
                continue
            if isinstance(p.get("transfer"), dict):
                continue                       # marked since W466: reconcile_receiver_legs owns it
            out["unmarked_total"] += 1
            if len(out["unmarked"]) >= max(1, int(limit)):
                out["truncated"] = True
                continue
            out["unmarked"].append({
                "from_vsb": sender, "posting_index": i,
                "amount_wst": p.get("amount"), "memo": str(p.get("memo") or "")[:160],
                "at": p.get("at") or p.get("ts"),
                # what the record CAN answer, and what it cannot
                "sender_names_a_credited_id": bool(credited),
                "receiver_credited": None,
                "why_unknown": ("this debit carries no W466 transfer marker, so the receiver it was meant "
                                "for and whether that receiver was credited are not recorded on it"),
            })
    out["basis"] = (
        f"{out['unmarked_total']} transfer_out debit(s) across {out['ledgers_read']} readable ledger(s) "
        f"carry no W466 marker" + (f"; {out['ledgers_unreadable']} ledger(s) could not be read and are "
                                   f"NOT included" if out["ledgers_unreadable"] else "") + ". "
        "This is a LISTING, not a recommendation: an unmarked debit cannot be completed safely because "
        "nothing recorded whether its receiver was credited, and completing one could credit twice. Each "
        "is an Owner decision. Nothing here was changed. Virtual/simulated WST.")
    return out


def reconcile_receiver_legs(min_age_s: float = 120.0, limit: int = 50, transfer_id: Optional[str] = None,
                            from_vsb: Optional[str] = None) -> Dict[str, Any]:
    """W466 (register FU-023) — complete every transfer whose sender was debited and whose receiver was never
    credited. A candidate is a MARKED debit (made since W466) whose receiver leg is still open, at least min_age_s
    old (a transfer still in flight is not stranded). Each is replayed with require_debit=True, holding no lock, so a
    completion credits the receiver once and can never debit; an id the receiver's queue already holds is only
    closed. A transfer a live settlement claim is completing is left to that settlement. Returns what it did; logs
    every completion (economy.transfer_leg_reconciled) and each failure once per process."""
    from agentic_core.economy.governance import _ueg_log
    report: Dict[str, Any] = {"open_legs": 0, "reconciled": 0, "closed_only": 0, "skipped_settling": 0, "failed": 0,
                              "close_failed": 0, "ledgers_unreadable": 0, "items": []}
    try:
        pending = _read_pending()
    except PendingStoreUnavailable as err:
        report["skipped"] = f"the pending-transfers store could not be read ({err})"
        return report
    legs, report["ledgers_unreadable"] = _open_receiver_legs(min_age_s, from_vsb)
    if transfer_id is not None:
        legs = [g for g in legs if g["transfer_id"] == transfer_id and (from_vsb is None or g["from_vsb"] == from_vsb)]
    report["open_legs"] = len(legs)
    claims = _live_settle_claims()
    if claims is None:
        report["settle_claims_unreadable"] = True
        claims = set()
    for leg in legs[: max(0, int(limit))]:
        tid = leg["transfer_id"]
        if tid in claims:
            report["skipped_settling"] += 1
            report["items"].append({**leg, "outcome": "left_to_settlement"})
            continue
        rec = pending.get(leg["to_vsb"]) or {}
        credited = rec.get("credited_ids") if isinstance(rec.get("credited_ids"), list) else [
            t.get("transfer_id") for t in (rec.get("transfers") or []) if isinstance(t, dict)]
        if tid in set(credited):
            if _close_receiver_leg(leg["from_vsb"], tid):
                report["closed_only"] += 1
                report["items"].append({**leg, "outcome": "already_credited"})
            else:
                # the receiver holds the id (nothing is missing); only the ledger's mark could not be written — said, and
                # left for a later pass
                report["close_failed"] += 1
                report["items"].append({**leg, "outcome": "close_failed",
                                        "error": "the receiver was credited; its leg could not be marked closed"})
            continue
        try:
            out = record_transfer(leg["from_vsb"], leg["to_vsb"], leg["amount_wst"], leg["memo"], transfer_id=tid,
                                  require_debit=True)
        except Exception as err:
            report["failed"] += 1
            why = f"{type(err).__name__}: {str(err)[:160]}"
            report["items"].append({**leg, "outcome": "failed", "error": why})
            if tid not in _RECONCILE_FAILURES_LOGGED:
                _RECONCILE_FAILURES_LOGGED.add(tid)
                _ueg_log({"type": "economy.transfer_leg_reconcile_failed", "vsb_id": leg["from_vsb"], **leg,
                          "error": why, "disclaimer": "Virtual/simulated WST — no real funds moved."})
                logger.warning("could not complete stranded transfer %s: %s", tid, why)
            continue
        if not out.get("replay_repaired_receiver_leg"):
            report["closed_only"] += 1           # credited meanwhile (a settle or another completion got there first)
            report["items"].append({**leg, "outcome": "already_credited"})
            continue
        report["reconciled"] += 1
        _RECONCILE_FAILURES_LOGGED.discard(tid)
        try:
            from agentic_core.economy.living_vsbs import _load as _living
            receiver_living = leg["to_vsb"] in _living()
        except Exception:
            receiver_living = None
        report["items"].append({**leg, "outcome": "completed", "receiver_living": receiver_living})
        _ueg_log({"type": "economy.transfer_leg_reconciled", "vsb_id": leg["from_vsb"], **leg,
                  "receiver_living": receiver_living,
                  "note": "the sender had been debited and the receiver never credited; the receiver was credited once "
                          "(a replay that cannot debit)",
                  "disclaimer": "Virtual/simulated WST — no real funds moved."})
    return report


def peek_pending_transfers(vsb_id: str) -> float:
    """W442 — READ-ONLY view of the queued receipts, for the §3 materiality estimate: the gate
    used to see only the request's revenue while run_cycle added these receipts AFTER the gate,
    so stuffing the queue bypassed Change Control entirely.

    W465 — it reads the store the way the cycle's intake does: a tolerant read measured receipts a store the
    intake refuses still held (a whole document followed by stray bytes), so the Owner was asked to approve — and
    spent an approval on — a cycle that then took nothing. A store the intake cannot read measures nothing."""
    try:
        d = _read_pending()
    except PendingStoreUnavailable:
        return 0.0
    rec = d.get(vsb_id)
    if not rec:
        return 0.0
    # the strict read has checked every record's shape, so this is exactly the amount consume_pending_transfers
    # can take — a store it would refuse measures nothing (above)
    return round(rec.get("pending_wst", 0.0), 2)


_VENTURE_MEMO_HEAD = "§12 reinvestment from "       # the memo ventures.py writes for a position's credit


def intake_sources(vsb_id: str) -> Dict[str, Any]:
    """P3.30 (FU-745; OWNER RULING 2026-10-10: not reversed, but flagged) - WHERE THIS ENTITY'S RECORDED
    CREDITS CAME FROM. READ-ONLY: it moves nothing, reverses nothing and writes nothing.

    Since W658 a scope that is not a registered living entity cannot fund one. Credits made BEFORE that
    stand on the receivers' records, and nothing read a record and said which of them came from such a
    scope. This reads the receiver's own pending record - the rows record_transfer and credit_venture_intake
    wrote - and, for each, whether its sender is on the living roster NOW. Three states per row: True,
    False (flagged), None (not known: the row names no sender, or the roster could not be read).

    What it cannot say is stated, not implied: 'registered' is the roster as it stands when this is read,
    not as it stood when the credit was made; and the record keeps recent rows only, so an older credit is
    known by its id alone."""
    try:
        d = _read_pending()
    except PendingStoreUnavailable as e:
        return {"vsb_id": vsb_id, "readable": False, "credits": [], "recorded_credits": None,
                "from_unregistered_now": None, "sender_not_known": None, "credited_ids_on_record": None,
                "basis": f"NOT KNOWN: the pending-transfers store could not be read ({e}). Nothing is flagged "
                         f"and nothing is cleared.",
                "disclaimer": "Virtual/simulated WST — no real funds moved."}
    rec = d.get(vsb_id) or {}
    _roster_why = None

    def _registered(sender):
        nonlocal _roster_why
        try:
            from agentic_core.economy.living_vsbs import is_registered as _is_registered
            return bool(_is_registered(sender))
        except Exception as _e:                              # noqa: BLE001 - not known is said, never guessed
            _roster_why = f"{type(_e).__name__}: {_e}"
            return None

    credits: List[Dict[str, Any]] = []
    for t in (rec.get("transfers") or []):
        if not isinstance(t, dict):
            continue
        _venture = t.get("kind") == "venture_position"
        if _venture:
            _memo = str(t.get("memo") or "")
            _sender = _memo[len(_VENTURE_MEMO_HEAD):].strip() if _memo.startswith(_VENTURE_MEMO_HEAD) else ""
            _how = ("read from the memo this platform wrote for the position's credit" if _sender else
                    "this venture credit's row names no investor, so its sender is not known from it")
        else:
            _sender = str(t.get("from_vsb") or "")
            _how = ("the sender this transfer's row records" if _sender else
                    "this row records no sender")
        _reg = _registered(_sender) if _sender else None
        credits.append({
            "id": t.get("transfer_id") or t.get("ref"),
            "kind": "venture_position" if _venture else "transfer",
            "amount_wst": t.get("amount_wst"), "at": t.get("at"),
            "sender": _sender or None, "sender_basis": _how,
            "sender_registered_now": _reg,
            "flag": ("FROM A SCOPE THAT IS NOT A REGISTERED LIVING ENTITY: its books are a simulation. "
                     "Flagged, not reversed." if _reg is False else None)})
    _ids = rec.get("credited_ids") if isinstance(rec.get("credited_ids"), list) else None
    _older = (len(_ids) - len(credits)) if _ids is not None else None
    _flagged = sum(1 for c in credits if c["sender_registered_now"] is False)
    _unknown = sum(1 for c in credits if c["sender_registered_now"] is None)
    return {
        "vsb_id": vsb_id, "readable": True, "credits": credits,
        "recorded_credits": len(credits),
        "from_unregistered_now": _flagged,
        "sender_not_known": _unknown,
        "credited_ids_on_record": (len(_ids) if _ids is not None else None),
        "basis": (
            f"FLAGGED, NOT REVERSED (Owner ruling 2026-10-10): {_flagged} of {len(credits)} recorded credit(s) "
            f"name a sender that is not a registered living entity on the roster as it is read NOW - which is "
            f"not a statement about the roster when the credit was made. {_unknown} name no sender or could "
            f"not be checked"
            + (f" (the roster could not be read: {_roster_why})" if _roster_why else "")
            + ". "
            + (f"{_older} older credit(s) are on this record by id only: their rows are no longer kept, so "
               f"their sender is not known from it. " if (_older or 0) > 0 else
               "Every credited id on this record still has its row. " if _older == 0 else
               "This record keeps no list of credited ids, so whether older credits exist is not known from it. ")
            + "Nothing here was moved, reversed or written."),
        "disclaimer": "Virtual/simulated WST — no real funds moved.",
    }


def return_pending_transfers(vsb_id: str, amount: float) -> None:
    """W467 (register FU-044) — give back inter-VSB receipts a cycle drained (consume_pending_transfers) when that cycle
    then wrote nothing to the ledger: they reached no books, so they wait for the next cycle."""
    amount = round(float(amount), 2)
    if amount <= 0:
        return
    with store_lock(_PENDING_STORE):
        d = _read_pending()
        rec = d.get(vsb_id)
        if not isinstance(rec, dict):
            raise PendingStoreUnavailable(f"no pending record for {vsb_id} to give {amount} WST of drained receipts back to")
        rec["pending_wst"] = round(rec.get("pending_wst", 0.0) + amount, 2)
        rec["consumed_total_wst"] = round(max(0.0, rec.get("consumed_total_wst", 0.0) - amount), 2)
        d[vsb_id] = rec
        atomic_write_json(_PENDING_STORE, d)



def credit_venture_intake(investee_id: str, amount: float, ref: str, memo: str = "") -> dict:
    """Queue an investee's intake for a venture position. CREDIT ONLY — no debit, no posting. FU-300.

    The §12 reinvestment loop: the investor's debit ALREADY happened as the waterfall's user_projects
    distribution, so this must not debit anything. `record_transfer` cannot be reused for exactly that
    reason - it debits the sender, and a second debit for money already distributed is the W504 defect
    ("a spend is not a second distribution").

    IDEMPOTENT per `ref`: a retried cycle must not credit twice. A ref already present is reported as
    `already_credited` and nothing is written.

    Returns what it did, always, so a caller never has to infer it.
    """
    amount = round(float(amount), 2)
    if amount <= 0:
        return {"credited": False, "reason": "the amount is not positive", "amount_wst": amount,
                "investee_id": investee_id, "ref": ref, "pending_wst": None}
    _receiver_id_ok(investee_id, ref or "venture-0000")
    with store_lock(_PENDING_STORE):
        d = _read_pending()
        rec = d.get(investee_id) or {"vsb_id": investee_id, "pending_wst": 0.0, "transfers": []}
        credited = rec.get("credited_ids") if isinstance(rec.get("credited_ids"), list) else []
        if ref and ref in set(credited):
            return {"credited": False, "reason": "already_credited", "ref": ref,
                    "investee_id": investee_id, "amount_wst": amount,
                    "pending_wst": round(rec.get("pending_wst", 0.0), 2)}
        rec["pending_wst"] = round(rec.get("pending_wst", 0.0) + amount, 2)
        #  W700 - the same bound the transfer writer above keeps (the last fifty rows). This writer appended
        #  without one, so one record grew for ever and the other did not. The bound is on the LISTED rows
        #  only: `credited_ids` below is what refuses a replay, and it is not cut.
        rec["transfers"] = (rec.get("transfers") or [])[-49:] + [{
            "ref": ref, "amount_wst": amount, "at": _now(), "kind": "venture_position",
            "memo": memo or "§12 reinvestment - a venture position funding this entity",
            # the fact a reader needs and could not otherwise recover: this credit has NO matching debit
            # here, because the investor's debit was the waterfall distribution that created the position.
            "debit_side": "the investor's user_projects distribution (already posted); no second debit",
        }]
        if ref:
            credited.append(ref)
            rec["credited_ids"] = credited
        d[investee_id] = rec
        atomic_write_json(_PENDING_STORE, d)
    return {"credited": True, "reason": None, "investee_id": investee_id, "amount_wst": amount, "ref": ref,
            "pending_wst": round(d[investee_id]["pending_wst"], 2),
            "basis": ("queued as the investee's intake; it enters its §4 waterfall when its next metabolic "
                      "cycle runs, which is not automatic unless that entity is being tended")}

def consume_pending_transfers(vsb_id: str, max_amount: Optional[float] = None) -> float:
    """Drain the queued inter-VSB receipts for a VSB — called by the metabolic cycle at intake.
    Returns the consumed amount (0.0 when none pending). W463 — `max_amount` caps the drain at what the
    materiality gate measured; the remainder stays pending for the next cycle."""
    with store_lock(_PENDING_STORE):
        d = _read_pending()
        rec = d.get(vsb_id)
        if not rec:
            return 0.0
        pending = round(rec.get("pending_wst", 0.0), 2)
        take = pending if max_amount is None else round(min(pending, max(0.0, float(max_amount))), 2)
        if take <= 0:
            return 0.0
        rec["pending_wst"] = round(pending - take, 2)
        rec["consumed_total_wst"] = round(rec.get("consumed_total_wst", 0.0) + take, 2)
        d[vsb_id] = rec
        atomic_write_json(_PENDING_STORE, d)
    return take
