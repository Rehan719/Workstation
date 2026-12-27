"""
Owner-Payments Ledger (§7) — the Owner's accrued share, VIRTUAL/simulated WST only.

Each metabolic cycle's Owner stage (the §4 waterfall's `owner` split) accrues here. The Owner can record a
payout, but **real-money rails are intentionally DISABLED and gated**: no real funds move — a payout is a
virtual ledger entry until the Owner explicitly authorises real rails AND a compliance/KYC review passes.
This keeps a clean seam so real rails can be added later behind that gate, without ever representing simulated
finance as real.

W465 (register FU-016) — the store follows the shared-store convention. It used to be read with every error
swallowed (a corrupt or momentarily locked file read as EMPTY, and the next accrual or even a page view then wrote
back a store holding only one account — every other account's history gone), written with a bare, non-atomic
write_text, with no lock (two accruals lost one; two payouts could both pass the balance check), and a GET wrote
the file. Now: every change is a read-modify-write under the store lock with an atomic write; the read is STRICT —
a store that exists but cannot be read is refused (OwnerPaymentsUnavailable) and never overwritten; status() only
reads, and an account that has never accrued is answered as zeros without creating it.
"""
from __future__ import annotations

import json
import math
import time
import uuid
from typing import Any, Callable, Dict

from agentic_core.config import data_path

_STORE = data_path("economy_owner_payments.json")
# W505 (FU-036) — missed accruals wait HERE, not in the store above: an accrual fails precisely when that store
# cannot be read or locked, so parking the claim in it would lose the claim for the same reason.
_PENDING = data_path("economy_owner_accruals_pending.json")

# BINDING SAFEGUARD — real-money payout rails are OFF until the Owner explicitly authorises them AND a
# compliance/KYC review passes. Until then every payout is a virtual ledger entry; no real funds move.
REAL_MONEY_ENABLED = False


class OwnerPaymentsUnavailable(RuntimeError):
    """The owner-payments store exists but cannot be read (or is not an owner-payments document). Nothing was
    written; the caller answers honestly (503) instead of reporting zero balances."""


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def _account_ok(a: Any) -> bool:
    return (isinstance(a, dict) and _number(a.get("accrued")) and _number(a.get("paid_out"))
            and isinstance(a.get("entries"), list))


def _read() -> Dict[str, Any]:
    """STRICT read: a missing store is empty; anything else that cannot be read whole is refused."""
    if not _STORE.exists():
        return {}
    raw = None
    for attempt in range(5):
        try:
            raw = _STORE.read_text(encoding="utf-8")
            break
        except FileNotFoundError:
            return {}
        except UnicodeDecodeError as e:       # not an OSError: without this a re-encoded store escaped as a 500/400
            raise OwnerPaymentsUnavailable(f"the owner-payments store is not valid UTF-8 ({e}); nothing was written") from e
        except PermissionError as e:          # Windows: a read that meets an atomic replace mid-flight — retry
            if attempt == 4:
                raise OwnerPaymentsUnavailable(f"the owner-payments store stayed locked ({e})") from e
            time.sleep(0.05 * (attempt + 1))
        except OSError as e:
            raise OwnerPaymentsUnavailable(f"the owner-payments store could not be read ({e})") from e
    try:
        d = json.loads(raw)
    except ValueError as e:
        raise OwnerPaymentsUnavailable(f"the owner-payments store is unreadable ({e}); nothing was written") from e
    if not isinstance(d, dict) or not all(_account_ok(a) for a in d.values()):
        raise OwnerPaymentsUnavailable("the owner-payments store is not an owner-payments document; nothing was written")
    return d


def _mutate(change: Callable[[Dict[str, Any]], Any]) -> Any:
    """Read-modify-write under the store lock. `change` raises to refuse (nothing is written); it must not call
    anything that takes this lock again (store_lock is not re-entrant on its lockfile)."""
    from agentic_core.config import atomic_write_json, store_lock
    with store_lock(_STORE):
        d = _read()
        out = change(d)
        atomic_write_json(_STORE, d)
    return out


def _new_account(vsb_id: str, owner: str) -> Dict[str, Any]:
    return {"vsb_id": vsb_id, "owner": owner, "currency": "WST", "accrued": 0.0, "paid_out": 0.0, "entries": []}


def _registry_owner(vsb_id: str) -> Dict[str, Any]:
    """The owner the living registry records for this id: {"owner": name or None, "unreadable": reason or None}."""
    try:
        from agentic_core.economy.living_vsbs import _load as _lv_load
        _rec = (_lv_load() or {}).get(vsb_id)
    except Exception as exc:
        return {"owner": None, "unreadable": f"{type(exc).__name__}: {str(exc)[:160]}"}
    _o = (_rec or {}).get("owner") if isinstance(_rec, dict) else None
    return {"owner": (_o.strip() or None) if isinstance(_o, str) else None, "unreadable": None}


def resolve_owner(vsb_id: str, offered: str | None = None) -> Dict[str, Any]:
    """W813 (FU-887) - WHO A NEW ACCOUNT IS OPENED UNDER, and where that came from: {"owner", "source", "basis",
    "unreadable"}. A registered entity's owner is the one its living registry records - the resolution the board
    pack and the cycle make - whatever name the caller passed; a scope that is not registered takes the owner the
    caller named, else the configured single-user owner. Used only when an account is first opened: an existing
    account's owner is never rewritten (Owner ruling 2026-10-12, R1)."""
    reg = _registry_owner(vsb_id)
    if reg["unreadable"]:
        return {"owner": None, "source": "living_registry_unavailable", "unreadable": reg["unreadable"],
                "basis": f"the living registry could not be read ({reg['unreadable']}), so the owner cannot be known"}
    if reg["owner"]:
        return {"owner": reg["owner"], "source": "living_registry", "unreadable": None,
                "basis": "opened under the owner the living registry records for this entity"}
    named = offered.strip() if isinstance(offered, str) else ""
    if named:
        return {"owner": named, "source": "caller", "unreadable": None,
                "basis": "opened under the owner its first accrual named (this scope is not a registered entity)"}
    from agentic_core.config import single_user_owner
    _s = single_user_owner()
    return {"owner": _s["owner_id"], "source": _s["source"], "unreadable": None,
            "basis": (f"opened under {_s['basis']}; its first accrual named no owner and this scope is not a "
                      f"registered entity")}


def _registry_check(stored: Any) -> Dict[str, Any]:
    """W813 (FU-887) - the recorded owner, checked against the living registry. Read only: a disagreement is said,
    and the account is never rewritten - a payout is for the recorded owner."""
    if not isinstance(stored, dict):
        return {"registry_owner": None, "owner_matches_registry": None,
                "owner_registry_basis": "no account exists for this id, so there is no recorded owner to check"}
    reg = _registry_owner(stored.get("vsb_id") or "")
    if reg["unreadable"]:
        return {"registry_owner": None, "owner_matches_registry": None,
                "owner_registry_basis": f"the living registry could not be read ({reg['unreadable']}); not checked"}
    if not reg["owner"]:
        return {"registry_owner": None, "owner_matches_registry": None,
                "owner_registry_basis": "this id is not a registered entity with an owner, so there is nothing "
                                        "to check the recorded owner against"}
    rec = stored.get("owner").strip() if isinstance(stored.get("owner"), str) else ""
    if rec == reg["owner"]:
        return {"registry_owner": reg["owner"], "owner_matches_registry": True,
                "owner_registry_basis": "the recorded owner is the one the living registry records"}
    return {"registry_owner": reg["owner"], "owner_matches_registry": False,
            "owner_registry_basis": (f"the living registry records {reg['owner']!r} for this entity, and this "
                                     f"account was opened under {rec or 'no owner'!r}. That name is not "
                                     f"rewritten and is kept as history: a payout is for {reg['owner']!r}, the "
                                     f"owner the entity's record names (Owner ruling 2026-10-12, amended)")}


#  OWNER RULINGS 2026-10-12 (R3) - THE HISTORY IS CUT, AND NOW SAYS SO. An account keeps its last
#  _KEEP_ENTRIES entries; the cut used to be silent. Retention is NOT changed here: the cut stays, and the
#  account now counts what it dropped and records where the kept history starts. The running totals
#  (accrued, paid_out) were never derived from the entries, so they are not affected by a drop.
_KEEP_ENTRIES = 200
_SHOWN_ENTRIES = 50


def _cut_entries(a: Dict[str, Any]) -> None:
    """Keep the last _KEEP_ENTRIES entries and RECORD the drop on the account (called under the store lock)."""
    over = len(a["entries"]) - _KEEP_ENTRIES
    if over <= 0:
        return
    before = a.get("entries_dropped")
    a["entries_dropped"] = (before if isinstance(before, int) and not isinstance(before, bool) else 0) + over
    #  W700 - the reconcile below recognises a missed accrual as ALREADY APPLIED by finding its reference among
    #  the entries. Once the entry was cut the reference was gone, and the same accrual could be applied a
    #  second time. The references of the entries being dropped are kept on the account, outside the cut.
    _refs = [e.get("ref") for e in a["entries"][:over] if isinstance(e, dict) and e.get("ref")]
    if _refs:
        a["applied_refs_dropped"] = [r for r in (a.get("applied_refs_dropped") or []) if r not in _refs] + _refs
    a["entries"] = a["entries"][-_KEEP_ENTRIES:]
    first = a["entries"][0] if a["entries"] else {}
    a["entries_kept_from"] = first.get("at") if isinstance(first, dict) else None


def _history(a: Dict[str, Any]) -> Dict[str, Any]:
    """What the stored history covers, computed when read. Three answers, and the third is never given as
    either of the others: a counted drop (truncated True), a full account with no count (truncated None -
    entries dropped before drops were counted are not known), and an account below the limit (False)."""
    stored = len(a["entries"])
    raw = a.get("entries_dropped")
    dropped = raw if isinstance(raw, int) and not isinstance(raw, bool) and raw > 0 else 0
    if dropped:
        truncated: Any = True
        basis = (f"TRUNCATED: {dropped} older entr{'y was' if dropped == 1 else 'ies were'} dropped (an account "
                 f"keeps its last {_KEEP_ENTRIES}); the stored history starts at "
                 f"{a.get('entries_kept_from') or 'a time that was not recorded'}. The accrued and paid-out totals "
                 f"are running totals and are not affected; a dropped entry can no longer be listed. The "
                 f"reference of a dropped accrual is kept ({len(a.get('applied_refs_dropped') or [])} on this "
                 f"account), so a missed accrual that was applied is still recognised as applied.")
    elif stored >= _KEEP_ENTRIES:
        truncated = None
        basis = (f"POSSIBLY TRUNCATED: the account holds the maximum of {_KEEP_ENTRIES} entries and no drop count "
                 f"is recorded on it, so whether older entries were dropped before drops were counted is not known.")
    else:
        truncated = False
        basis = (f"complete: all {stored} entr{'y' if stored == 1 else 'ies'} recorded for this account "
                 f"{'is' if stored == 1 else 'are'} stored (an account keeps at most {_KEEP_ENTRIES})")
    return {"entries_stored": stored, "entries_shown": min(stored, _SHOWN_ENTRIES),
            "entries_dropped": (dropped if truncated is not None else None),
            "entries_kept_from": a.get("entries_kept_from"),
            "entries_truncated": truncated, "entries_history_basis": basis}


def payee_of(a: Any) -> Dict[str, Any]:
    """OWNER RULING 2026-10-12, AMENDED THE SAME DAY (FU-1007, W860) - WHO A PAYOUT IS FOR: the owner the ENTITY'S
    RECORD in the living registry names - never a name a request supplies, and no longer the name stored on the
    account, which was whatever its first accrual passed and is kept as history (`account_name`). An account whose
    entity has no owner record has no payee, and none is invented; nor does an unreadable registry name one.
    `a` is the stored account, or None when none exists. `payee_recorded` is true only when a payee is named."""
    if not isinstance(a, dict):
        return {"payee": None, "payee_recorded": False, "account_name": None,
                "payee_basis": ("no account exists for this id - nothing has accrued to it, so there is nothing "
                                "to pay")}
    stored = a.get("owner").strip() if isinstance(a.get("owner"), str) else ""
    _how = a.get("owner_source_basis") if isinstance(a.get("owner_source_basis"), str) else ""
    _hist = (f"; the account's own name, {stored!r}" + (f" ({_how})" if _how else "")
             + ", is kept as history and is not the payee") if stored else ""
    reg = _registry_owner(a.get("vsb_id") or "")
    if reg["unreadable"]:
        return {"payee": None, "payee_recorded": False, "account_name": stored or None,
                "payee_basis": (f"the living registry could not be read ({reg['unreadable']}), so the entity's "
                                f"owner record, which names the payee, was not read and no payee is named" + _hist)}
    if not reg["owner"]:
        return {"payee": None, "payee_recorded": False, "account_name": stored or None,
                "payee_basis": ("this entity has no owner record in the living registry, so the account has no "
                                "payee and none is invented (Owner ruling 2026-10-12, amended)" + _hist)}
    return {"payee": reg["owner"], "payee_recorded": True, "account_name": stored or None,
            "payee_basis": ("the entity's owner record in the living registry (Owner ruling 2026-10-12, amended), "
                            "not a name this request supplied"
                            + (_hist.replace(", is kept as history and is not the payee",
                                             ", differs and is kept as history")
                               if stored and stored != reg["owner"] else ""))}


def _pending_read() -> list:
    """The missed accruals waiting to be applied. A store that cannot be read whole is refused rather than
    answered as empty: answering empty would report the Owner as fully paid while credits are outstanding."""
    from agentic_core.config import read_json_strict
    rows = read_json_strict(_PENDING, list, expect=list)
    return [r for r in rows if isinstance(r, dict)]


def record_missed(vsb_id: str, amount: float, owner: str, memo: str, why: str,
                  posting_id: str | None = None) -> Dict[str, Any] | None:
    """W505 (FU-036) — park an accrual that could not be applied, so it can be applied later.

    Never raises: this runs on the failure path of a cycle that has already posted its waterfall, and a cycle
    must not be turned into an exception by its own bookkeeping. A failure to park is returned, so the caller
    can say the credit is neither applied nor recoverable, which is the worst case and must not be silent.
    """
    from agentic_core.config import atomic_write_json, store_lock
    amount = round(max(0.0, float(amount or 0)), 2)
    if amount <= 0:
        return None
    row = {"id": uuid.uuid4().hex[:12], "vsb_id": vsb_id, "owner": owner, "amount_wst": amount,
           "memo": memo, "why": why, "at": _now(), "attempts": 0, **({"posting_id": posting_id} if posting_id else {})}
    try:
        with store_lock(_PENDING):
            rows = _pending_read() if _PENDING.exists() else []
            rows.append(row)
            atomic_write_json(_PENDING, rows)
        return row
    except Exception as exc:
        import logging
        logging.getLogger("owner_payments").error(
            "a missed owner accrual for %s (%s WST) could not even be PARKED: %s — the Owner's balance is "
            "short by this amount and there is no durable claim on it", vsb_id, amount, exc)
        return {"parked": False, "why": f"{type(exc).__name__}: {exc}", "amount_wst": amount}


def _answer_reversed(row: Dict[str, Any]) -> None:
    """G193 (FU-3554) - a share applied late whose posting a person had reversed meanwhile is answered at once, under that approval; once,
    however often it is asked. Books that cannot be read raise: the row waits, and is asked again."""
    pid = row.get("posting_id")
    if not pid:
        return
    from agentic_core.economy.ledger import VirtualLedger
    led = VirtualLedger(row["vsb_id"])
    led.require_readable()
    contra = next((p for p in (led._data.get("postings") or []) if p.get("reverses") == pid), None)
    share = accrual_of(row["vsb_id"], pid) if contra else None
    if share and not share["reversed_by"]:
        reverse_entry(row["vsb_id"], share["id"], "accrual", f"the reversal {contra['posting_id']}")


def waits_for(vsb_id: str, posting_id: str) -> bool:
    """Whether the Owner's share of this posting is still to be accrued."""
    return _PENDING.exists() and any(r.get("vsb_id") == vsb_id and r.get("posting_id") == posting_id for r in _pending_read())


def reconcile_missed(vsb_id: str | None = None) -> Dict[str, Any]:
    """W505 (FU-036) — apply the missed accruals, idempotently.

    For each pending row: if an entry with its ref is ALREADY on the account it was applied by an attempt that
    died before clearing, so the row is only dropped. Otherwise it is accrued with its id as the ref and then
    dropped. A row whose accrual fails again stays pending with its attempt count raised - it is a claim on the
    Owner's money and must not be discarded for failing twice.

    G193 review 1 - the whole of it under the claims' own lock: a claim parked while this ran was written over and lost,
    and two at once could each accrue the same claim.
    """
    from agentic_core.config import store_lock
    try:
        with store_lock(_PENDING):
            return _reconcile_held(vsb_id)
    except TimeoutError as exc:
        return {"applied": [], "already_applied": [], "still_pending": [], "store_unreadable": f"TimeoutError: {exc}"}


def _reconcile_held(vsb_id: str | None) -> Dict[str, Any]:
    from agentic_core.config import atomic_write_json, store_lock
    out = {"applied": [], "already_applied": [], "still_pending": [], "store_unreadable": None}
    try:
        rows = _pending_read() if _PENDING.exists() else []
    except Exception as exc:
        out["store_unreadable"] = f"{type(exc).__name__}: {exc}"
        return out
    if not rows:
        return out
    try:
        accounts = _read()
    except OwnerPaymentsUnavailable as exc:
        out["store_unreadable"] = f"{type(exc).__name__}: {exc}"
        return out

    keep, changed = [], False
    for row in rows:
        if vsb_id is not None and row.get("vsb_id") != vsb_id:
            keep.append(row)
            continue
        rid = row.get("id")
        acct = accounts.get(row.get("vsb_id")) or {}
        if (rid in (acct.get("applied_refs_dropped") or [])
                or any((e or {}).get("ref") == rid for e in (acct.get("entries") or []))):
            changed = True
            try:
                _answer_reversed(row)            # G193 review 1 - a stop between the share and its answer is finished here
            except Exception as exc:             # noqa: BLE001 - kept and said, as below
                row["last_attempt_error"] = f"{type(exc).__name__}: {str(exc)[:160]}"
                keep.append(row)
                out["still_pending"].append({"id": rid, "amount_wst": row.get("amount_wst"), "attempts": row.get("attempts") or 0,
                                             "why": row["last_attempt_error"]})
                continue
            out["already_applied"].append({"id": rid, "amount_wst": row.get("amount_wst")})
            continue
        try:
            accrue(row["vsb_id"], row["amount_wst"], row.get("owner") or None,     # W813 (FU-887)
                   memo=f"{row.get('memo') or 'missed cycle owner share'} (reconciled)", ref=rid,
                   posting_id=row.get("posting_id"))
            _answer_reversed(row)
            out["applied"].append({"id": rid, "amount_wst": row.get("amount_wst")})
            changed = True
        except Exception as exc:
            row["attempts"] = int(row.get("attempts") or 0) + 1
            row["last_attempt_error"] = f"{type(exc).__name__}: {str(exc)[:160]}"
            keep.append(row)
            out["still_pending"].append({"id": rid, "amount_wst": row.get("amount_wst"),
                                         "attempts": row["attempts"], "why": row["last_attempt_error"]})
            changed = True
    if changed:
        try:
            with store_lock(_PENDING):
                atomic_write_json(_PENDING, keep)
        except Exception as exc:
            # the credits ARE applied; the pending file still names them. Said, because the next run would
            # otherwise re-apply them - which it will not, because the ref check above catches it.
            out["pending_not_cleared_because"] = f"{type(exc).__name__}: {exc}"
    return out


def pending_missed(vsb_id: str | None = None) -> Dict[str, Any]:
    """READ-ONLY: what the Owner is still owed from accruals that failed."""
    try:
        rows = _pending_read() if _PENDING.exists() else []
    except Exception as exc:
        return {"unreadable": f"{type(exc).__name__}: {exc}", "rows": [], "total_wst": None}
    rows = [r for r in rows if vsb_id is None or r.get("vsb_id") == vsb_id]
    return {"rows": rows, "total_wst": round(sum(float(r.get("amount_wst") or 0) for r in rows), 2),
            "unreadable": None}


def accrue(vsb_id: str, amount: float, owner: str | None = None, memo: str = "cycle owner share",
           ref: str | None = None, simulated: bool | None = None,
           posting_id: str | None = None) -> Dict[str, Any] | None:
    """Accrue the Owner's share from a cycle (virtual WST). Returns the account, or None for a zero amount.
    Raises ValueError for a non-finite amount and OwnerPaymentsUnavailable / TimeoutError when the store cannot be
    read or locked — the caller must say so (an accrual is never silently dropped)."""
    if not math.isfinite(float(amount)):
        raise ValueError("An owner accrual must be a finite amount.")
    amount = round(max(0.0, float(amount)), 2)
    if amount <= 0:
        return None
    if simulated is None:
        try:
            from agentic_core.economy.living_vsbs import is_registered as _is_registered
            simulated = not _is_registered(vsb_id)
        except Exception:
            simulated = False                 # unknown is not marked: a mark is a statement, and this is not known
    #  W813 (FU-887) - resolved before the lock (the registry is another store), used only if the account is new
    _opening = resolve_owner(vsb_id, owner)

    def change(d: Dict[str, Any]) -> Dict[str, Any]:
        a = d.get(vsb_id)
        if not a:                             # as before: an absent or empty record is a new account
            if _opening["unreadable"]:
                raise OwnerPaymentsUnavailable(
                    f"{_opening['basis']}; no account was opened and nothing was accrued")
            a = _new_account(vsb_id, _opening["owner"])
            a["owner_source"], a["owner_source_basis"] = _opening["source"], _opening["basis"]
        d[vsb_id] = a
        a["accrued"] = round(a["accrued"] + amount, 2)
        if simulated:
            #  W658 (Owner ruling 2026-10-10) - MARKED, on the account and on the entry: this accrual came from
            #  a cycle of a scope that is not a registered entity. Virtual WST, and a simulation's at that.
            a["simulated"] = True
            a["simulated_basis"] = ("this account belongs to a scope that is not a registered living entity; "
                                    "its accruals come from simulated cycles")
        a["entries"].append({"id": uuid.uuid4().hex[:8], "type": "accrual",
                             **({"simulated": True} if simulated else {}),
                             "amount_wst": amount, "memo": memo, "at": _now(),
                             # W505 (FU-036) — the reconciliation's idempotence key: a re-applied accrual
                             # carries the pending row's id, so a second attempt can see its own work.
                             **({"ref": ref} if ref else {}),
                             # G193 (FU-3554) - the posting in the entity's books this share is the other side of
                             **({"posting_id": posting_id} if posting_id else {})})
        _cut_entries(a)
        return json.loads(json.dumps(a))
    return _mutate(change)


def status(vsb_id: str) -> Dict[str, Any]:
    """READ-ONLY: the account as stored, or zeros for an account that has never accrued (nothing is created).

    OWNER RULING 2026-10-12 (R1): this took an `owner` argument and answered a never-accrued account with
    whatever name the caller sent. It takes none now. `owner` is the name stored on the account, or None;
    `account_exists` and `owner_basis` say which case this is."""
    stored = _read().get(vsb_id)
    a = stored or _new_account(vsb_id, None)
    balance = round(a["accrued"] - a["paid_out"], 2)
    who = payee_of(stored)
    return {
        "vsb_id": vsb_id, "owner": who["payee"], "currency": "WST",
        "account_exists": stored is not None, "owner_recorded": who["payee_recorded"],
        "owner_basis": who["payee_basis"],
        #  W860 (FU-1007) - the name stored on the account, kept as history beside the payee
        "account_name": who["account_name"],
        **_registry_check(stored),          # W813 (FU-887) - checked against the living registry, never rewritten
        "accrued_total_wst": a["accrued"], "paid_out_total_wst": a["paid_out"],
        "balance_wst": balance, "entries": a["entries"][-_SHOWN_ENTRIES:][::-1],
        #  R3 - what the stored history covers, said beside the entries it limits
        **_history(a),
        # W505 (FU-036) - what the Owner is OWED from accruals that failed. Without this the balance reads as
        # the whole picture while credits sit unapplied in the pending store, which is the same silence the row
        # is about one layer along.
        "pending_from_failed_accruals": pending_missed(vsb_id),
        #  W658 - the mark, read back where the balance is read
        "simulated": bool(a.get("simulated")), "simulated_basis": a.get("simulated_basis"),
        "real_money_rails": "DISABLED", "real_money_enabled": REAL_MONEY_ENABLED,
        "note": "Virtual/simulated WST only. Real-money payouts are gated until the Owner explicitly "
                "authorises real rails AND a compliance/KYC review passes — no real funds move.",
    }


def payout_check(vsb_id: str, amount: float) -> Dict[str, Any]:
    """READ-ONLY (R2): whether a payout of this amount could be paid NOW, asked before anything is filed with
    Change Control, so nobody is asked to decide a payout that cannot be paid. The store is read first (an
    unreadable store raises OwnerPaymentsUnavailable whatever the amount); ValueError for a non-finite,
    non-positive or over-balance amount. It decides nothing about the payout itself: the check that counts is
    made again by payout(), under the store lock."""
    a = _read().get(vsb_id)
    if not math.isfinite(float(amount)):
        raise ValueError("Payout amount must be a finite number.")
    amount = round(max(0.0, float(amount)), 2)
    if amount <= 0:
        raise ValueError("Payout amount must be positive.")
    balance = round(a["accrued"] - a["paid_out"], 2) if a else 0.0
    if a and a.get("simulated"):
        #  refused HERE, at the first check, so no hold is filed for a share that can never be paid
        raise SimulatedShareNotPayable(SIMULATED_NOT_PAID)
    if amount > balance:
        raise ValueError(f"Insufficient balance: {balance} WST available, {amount} WST requested.")
    return {"amount_wst": amount, "balance_wst": balance, "simulated": bool(a.get("simulated")), **payee_of(a)}


class PayoutNotReleased(Exception):
    """OWNER RULING 2026-10-13: a payout is recorded only against an approval record. Raised by payout() itself,
    so the rule does not depend on a caller remembering it."""


class SimulatedShareNotPayable(ValueError):
    """OWNER RULING 2026-10-13: a simulated entity's accrued share is shown and never paid. A ValueError, so the
    route answers it as a refusal of the request and files no hold for it."""


SIMULATED_NOT_PAID = ("This entity is a simulation, so its accrued share is shown and never paid (the Owner's "
                      "ruling of 2026-10-13). Nothing was paid and nothing was held for approval.")


def paid_changes(vsb_id: str) -> Dict[str, Dict[str, Any]]:
    """READ-ONLY: the STORED payout entries that name the Change Control record that released them, by that
    record's id. An entry dropped by the history cut is not here (status() says how many were dropped)."""
    a = _read().get(vsb_id) or {}
    return {e["cca_id"]: e for e in (a.get("entries") or [])
            if isinstance(e, dict) and e.get("type") == "payout_virtual" and e.get("cca_id")}


def payout(vsb_id: str, amount: float, *, requested_by: str | None = None,
           requested_by_verified: bool | None = None, cca_id: str | None = None,
           consume_id: str | None = None) -> Dict[str, Any]:
    """Record a VIRTUAL payout (reduces the accrued balance). Never moves real funds — rails are disabled. The
    balance check and the write happen under one lock, so two payouts can never both spend the same balance.

    OWNER RULINGS 2026-10-12: it takes no `owner` (R1 - the payee is the owner recorded on the account, read
    under the lock), and the entry it appends names who requested the payout and the Change Control record
    whose approval released it (R3). The route holds every payout for a person's decision and calls this only
    with an approval the economy's gate spent.

    OWNER RULINGS 2026-10-13: THIS FUNCTION REFUSES A CALL WITH NO APPROVAL RECORD (it used to record the payout
    and say that Change Control had not released it - a rule that held only while every caller remembered it),
    and a SIMULATED entity's share is never paid. Both are checked before anything is written."""
    if not str(cca_id or "").strip():
        raise PayoutNotReleased(
            "No payout was recorded: a payout is recorded only against a Change Control record that approved "
            "it, and this call named none.")
    if not math.isfinite(float(amount)):
        raise ValueError("Payout amount must be a finite number.")
    amount = round(max(0.0, float(amount)), 2)
    if amount <= 0:
        raise ValueError("Payout amount must be positive.")

    def change(d: Dict[str, Any]) -> float:
        a = d.get(vsb_id)
        balance = round(a["accrued"] - a["paid_out"], 2) if a else 0.0
        if a and a.get("simulated"):
            raise SimulatedShareNotPayable(SIMULATED_NOT_PAID)      # again under the lock: the first check is not the gate
        if amount > balance:
            raise ValueError(f"Insufficient balance: {balance} WST available, {amount} WST requested.")
        a["paid_out"] = round(a["paid_out"] + amount, 2)
        _who.update(payee_of(a))
        _entry = {"id": uuid.uuid4().hex[:8], "type": "payout_virtual", "amount_wst": amount,
                  "memo": "virtual payout — no real funds moved (rails disabled)", "at": _now(),
                  "payee": _who["payee"],
                  "requested_by": requested_by, "requested_by_verified": requested_by_verified,
                  "cca_id": cca_id, "consume_id": consume_id}
        a["entries"].append(_entry)
        _who["entry_id"] = _entry["id"]
        _cut_entries(a)
        _sim658.append(bool(a.get("simulated")))
        return round(a["accrued"] - a["paid_out"], 2)
    _sim658: list = []
    _who: Dict[str, Any] = {}
    remaining = _mutate(change)
    return {
        "paid_wst": amount, "remaining_balance_wst": remaining,
        "entry_id": _who.get("entry_id"),
        "payee": _who.get("payee"), "payee_recorded": bool(_who.get("payee_recorded")),
        "payee_basis": _who.get("payee_basis"),
        "requested_by": requested_by, "requested_by_verified": requested_by_verified,
        "cca_id": cca_id, "consume_id": consume_id,
        "released_by": f"Change Control record {cca_id}",
        "simulated": bool(_sim658 and _sim658[-1]),
        "real_money_moved": False, "real_money_rails": "DISABLED",
        "note": "Virtual payout recorded. No real money moved — real rails are gated pending Owner "
                "authorisation + a compliance/KYC review.",
    }


# ── G193 (FU-3554): a wrong entry is answered by one opposite entry ────────────────────────────────────────────────────
ENTRY_TYPES = {"payout_virtual": "payout", "accrual": "accrual"}


class EntryRefused(ValueError):
    def __init__(self, status: int, why: str):
        super().__init__(why)
        self.status = status


def _answered(a: Dict[str, Any]) -> Dict[str, str]:
    return {e["reverses"]: e.get("id") for e in a["entries"] if isinstance(e, dict) and e.get("reverses")}


def entry_of(vsb_id: str, entry_id: str, kind: str, d: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """One entry of the account as it stands, with `reversed_by`, or EntryRefused."""
    a = (d if d is not None else _read()).get(vsb_id)
    e = next((x for x in (a or {}).get("entries") or [] if isinstance(x, dict) and x.get("id") == entry_id
              and ENTRY_TYPES.get(x.get("type")) == kind), None)
    if e is None:
        raise EntryRefused(404, f"This entity's owner account holds no {kind} '{str(entry_id)[:40]}'. Nothing was changed.")
    return {**e, "reversed_by": _answered(a).get(entry_id), "balance_wst": round(a["accrued"] - a["paid_out"], 2)}


def accrual_of(vsb_id: str, posting_id: str) -> Dict[str, Any] | None:
    """The Owner's share accrued from one posting of the entity's books, or None when no accrual names it."""
    a = _read().get(vsb_id)
    e = next((x for x in (a or {}).get("entries") or [] if isinstance(x, dict) and x.get("type") == "accrual"
              and x.get("posting_id") == posting_id), None)
    return entry_of(vsb_id, e["id"], "accrual") if e else None


def taken_back_under(vsb_id: str, posting_id: str) -> str:
    """Review 2 of G193 - the approval under which the share of this posting was taken back, or "": a posting still unanswered then is a
    reversal cut off between the two books, finished under that approval and never under a second one."""
    share = accrual_of(vsb_id, posting_id)
    if not share or not share["reversed_by"]:
        return ""
    return next((str(e.get("cca_id") or "") for e in _read()[vsb_id]["entries"] if e.get("id") == share["reversed_by"]), "")


def reverse_entry(vsb_id: str, entry_id: str, kind: str, cca_id: str) -> str:
    """ONE new entry opposite to a payout or an accrual, naming it and the approval; the entry answered stays as it was. A share that
    was paid out already is not taken back below nothing: the payout is reversed first."""
    if not str(cca_id or "").strip():
        raise EntryRefused(409, "An entry is reversed only against a person's approval, named. Nothing was changed.")

    def change(d: Dict[str, Any]) -> str:
        e = entry_of(vsb_id, entry_id, kind, d)
        if e["reversed_by"]:
            raise EntryRefused(409, f"The {kind} {entry_id} was already reversed, by {e['reversed_by']}. Nothing was changed.")
        a, amount = d[vsb_id], round(float(e["amount_wst"]), 2)
        if kind == "accrual" and amount > e["balance_wst"]:
            raise EntryRefused(409, SHARE_PAID.format(amount=amount, balance=e["balance_wst"]))
        k = "paid_out" if kind == "payout" else "accrued"
        a[k] = round(a[k] - amount, 2)
        rid = uuid.uuid4().hex[:8]
        a["entries"].append({"id": rid, "type": f"{kind}_reversal", "reverses": entry_id, "amount_wst": amount, "at": _now(),
                             "memo": f"reversal of the {kind} {entry_id} (virtual WST)", "cca_id": cca_id})
        _cut_entries(a)
        return rid
    return _mutate(change)


SHARE_PAID = ("The share of {amount} WST cannot be taken back: {balance} WST of the account is unpaid. Reverse the payout first. "
              "Nothing was changed.")

