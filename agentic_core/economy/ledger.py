"""
Virtual double-entry ledger (per VSB) — denominated in WST (internal unit).

VIRTUAL/SIMULATED by design: these are internal accounting entries only. No real
money moves. The ledger backs the economic metabolism's statements and audit.
"""
from __future__ import annotations

import json
import math
import re
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from agentic_core.config import atomic_write_json, data_path, store_lock
from typing import Any, Dict, List, Optional

_STORE = data_path("economy")


class LedgerUnavailable(RuntimeError):
    """W468 (register FU-041) — a VSB's ledger file exists but cannot be read whole (not UTF-8, not JSON, not a ledger's
    shape, or unreadable on disk). Nothing is written to it: the tolerant loader it replaces read such a file as EMPTY
    books, and the next posting saved those empty books over the real ones. (Deliberately not a ValueError: the transfer
    route reads ValueError as a refused funds check.)"""


class ReversalRefused(RuntimeError):
    """W1803 (P5.9 clause 3) - a reversal that cannot be made, with the status its route answers and the reason, said
    whole. Nothing was posted."""

    def __init__(self, status: int, why: str):
        super().__init__(why)
        self.status = status


class LedgerWriteRefused(RuntimeError):
    """W468 (refutation) — a write would save books in a shape the strict read refuses (e.g. a posting that overflows a
    balance to Infinity): nothing is saved. The writer keeps the reader's shape, so the ledger's own writes can never
    freeze it."""


class PostingRefused(RuntimeError):
    """Merged round G30 (BM-12 W3113, P16.15; the Owner's decision D1 of 11 Dec: no real money) - a posting this
    ledger never takes, refused at the one posting function before anything is moved or saved: a posting whose
    source is the migration (an imported finance record is a record of the business's past, never WST), or a posting
    that names real money (a bank, a card, a payment rail, open banking, or a currency other than WST).
    REAL_MONEY_ENABLED is never read here as permission: the refusal holds whatever any setting says."""

    def __init__(self, why: str):
        super().__init__(why)
        self.status = 403


#  the roots of a posting's `source` this ledger refuses (the part before the first ':' or '/', any case)
REFUSED_SOURCE_ROOTS = ("migration", "migrations", "finance_import", "real_money", "bank", "open_banking",
                        "payment_rail", "card", "payout_rail")
LEDGER_CURRENCY = "WST"
#  G56 (W1921) - the roots of QEP's own ledger's sources and its trust id: refused in every Workstation ledger
QEP_TRUST_ROOTS = ("qep_trust", "trust_gift", "trust_spend", "trust_grant", "trust_charge", "trust_reversal")
QEP_TRUST_ID = "qep-trust"
#  merged round G70 (FU-2921; the ruling of 2026-11-29, 13:10 UTC) - THE WORKSTATION'S HOST BOOKS for QEP's trust: the
#  one Workstation ledger an approved, purpose-named grant to the trust or charge from it is posted in
#  (agentic_core/economy/qep_movements.py), each posting naming the trust's. It takes those two sources and accounts
#  alone, and no other ledger takes them, so nothing of the trust's is co-mingled with an entity's books.
#  G82 (FU-2983) - and the books' own funding from a stated source (host_funding: Dr cash / Cr host_endowment), posted only
#  by the Owner's act there. A grant above the books' virtual cash is refused here too, on the one function every
#  posting passes, so no caller can put them below zero by a grant.
QEP_HOST_ID = "workstation-host"
QEP_HOST_SOURCES = ("host_grant_to_qep", "host_charge_from_qep", "host_funding")
QEP_HOST_ACCOUNTS = ("qep_trust_grant", "qep_trust_charge", "host_endowment")


def posting_refusal(source: Optional[str], terms: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """Why a posting is refused here, or None (G30): its source's root is a migration's or real money's, or its terms
    name a currency other than WST."""
    if source is not None:
        root = str(source).strip().lower().replace("\\", "/").split(":", 1)[0].split("/", 1)[0].strip()
        #  review 1 of G30 - a root written with a hyphen or a space, or with an invisible character inside it
        #  ("open-banking", "payment rail", "mig\u200bration"), is the same root: it was taken as another source
        root = re.sub(r"[\s\-]+", "_", re.sub(r"[\u200b-\u200f\u2060\ufeff\u00ad]", "", root))
        if root in REFUSED_SOURCE_ROOTS:
            return (f"a posting whose source is {root!r} is refused: imported finance records stay records under the "
                    f"migration, and no real money is ever posted to this virtual WST ledger; nothing was posted")
        #  merged round G56 (W1921, P6.11 clause 4; the Owner's rulings of 2026-11-29) - QEP KEEPS ITS OWN BOOKS: a
        #  posting sourced from QEP's trust ledger (agentic_core/economy/qep_trust.py) is never made in a Workstation
        #  ledger, so nothing is co-mingled between them
        if root in QEP_TRUST_ROOTS:
            return (f"a posting whose source is {root!r} is refused: QEP keeps its own books as a trust, and nothing "
                    f"is posted between them and the Workstation's books; nothing was posted")
    if isinstance(terms, dict) and "currency" in terms and str(terms.get("currency")).strip().upper() != LEDGER_CURRENCY:
        return ("a posting in a currency other than WST is refused: this ledger is virtual WST only and posts no real "
                "money; nothing was posted")
    return None


def _read_ledger_file(path: Path) -> bytes:
    """The ledger's bytes. A Windows reader can meet PermissionError while another process replaces the file
    (os.replace), so a few retries come first."""
    for attempt in range(5):
        try:
            return path.read_bytes()
        except (PermissionError, FileNotFoundError):
            if attempt == 4:
                raise
            time.sleep(0.05)
    raise PermissionError(str(path))


def _new_books(vsb_id: str) -> Dict[str, Any]:
    return {"vsb_id": vsb_id, "currency": "WST", "entries": [],
            "balances": {a: 0.0 for a in ACCOUNTS},
            "postings": [], "accounts": {}, "closes": []}


def _number_ok(v: Any) -> bool:
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return False
    try:
        return math.isfinite(v)
    except OverflowError:          # an integer too large for a float is no amount any writer produces
        return False


def _nonfinite_figure(obj: Any, path: str = "") -> Optional[str]:
    """W502 (FU-061) — the first `<path> = <value>` in a nested structure that is a float but not a
    finite one, or None. Used to refuse a close whose sums overflowed before anything is posted."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            found = _nonfinite_figure(v, f"{path}.{k}" if path else str(k))
            if found:
                return found
        return None
    if isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            found = _nonfinite_figure(v, f"{path}[{i}]")
            if found:
                return found
        return None
    if isinstance(obj, float) and not math.isfinite(obj):
        return f"{path or 'value'} = {obj}"
    return None


def _shape_problem(data: Any) -> Optional[str]:
    """What makes a parsed file not a ledger this code can post to, or None. A key that is present must be
    well-formed; a missing key takes its default (ledgers written before a key existed stay readable)."""
    if not isinstance(data, dict):
        return f"not a ledger object ({type(data).__name__})"
    entries = data.get("entries", [])
    if not (isinstance(entries, list) and all(isinstance(e, dict) for e in entries)):
        return "'entries' is not a list of entries"
    for key in ("balances", "accounts"):
        book = data.get(key, {})
        if not isinstance(book, dict):
            return f"'{key}' is not an account map"
        bad = [k for k, v in book.items() if not _number_ok(v)]
        if bad:
            return f"'{key}' holds a non-finite or non-numeric balance ({str(bad[0])[:40]})"
    # W502 (FU-061) — the close MARKERS are checked too. They were not, so a statement sum that
    # overflowed to Infinity was saved on the marker and the route then answered a bare 500 (JSON
    # cannot carry inf). A ledger must not be writable into a state its own reader refuses.
    closes = data.get("closes", [])
    if not isinstance(closes, list):
        return "'closes' is not a list"
    for i, cl in enumerate(closes):
        if not isinstance(cl, dict):
            return f"close {i} is not a close marker"
        for k, v in cl.items():
            if k.endswith("_wst") and not _number_ok(v):
                return f"close {i} holds a non-finite or non-numeric {k} ({str(v)[:40]})"
    postings = data.get("postings", [])
    if not isinstance(postings, list):
        return "'postings' is not a list"
    for i, p in enumerate(postings):
        if not (isinstance(p, dict) and isinstance(p.get("debit"), str) and isinstance(p.get("credit"), str)
                and _number_ok(p.get("amount"))):
            return f"posting {i} is not a balanced posting (debit, credit, finite amount)"
    # W468 (refutation) — a key is defaulted only where some writer could have left it out: postings and accounts have
    # always been written together (W256), entries with balances, and a period close's postings with its close marker.
    # Defaulting them instead read books whose map was lost as EMPTY double-entry books.
    if postings and "accounts" not in data:
        return "postings without the 'accounts' they were posted to"
    if entries and "balances" not in data:
        return "entries without the 'balances' they were recorded to"
    if "closes" not in data and any(str(p.get("memo") or "").startswith("period close") for p in postings):
        return "period-close postings without the 'closes' that mark them"
    closes = data.get("closes", [])
    if not isinstance(closes, list):
        return "'closes' is not a list"
    for i, c in enumerate(closes):
        idx = c.get("posting_index") if isinstance(c, dict) else None
        if not (isinstance(idx, int) and not isinstance(idx, bool) and 0 <= idx <= len(postings)):
            return f"close {i} does not name a posting index within the postings"
    return None


def read_strict(path: Path, vsb_id: str) -> Dict[str, Any]:
    """W468 (register FU-041) — THE ledger read. A file that does not exist is new, empty books; a file that exists is
    read whole or refused (LedgerUnavailable) — never answered with empty books or a valid prefix."""
    path = Path(path)
    try:
        if not path.exists():
            return _new_books(vsb_id)
        raw = _read_ledger_file(path)
    except FileNotFoundError as err:
        # gone for every retry: new books only when it is really gone (a file seen during a replace is not "no ledger")
        try:
            gone = not path.exists()
        except OSError:
            gone = False
        if gone:
            return _new_books(vsb_id)
        raise LedgerUnavailable(f"{vsb_id}'s ledger could not be read ({type(err).__name__})") from err
    except OSError as err:
        raise LedgerUnavailable(f"{vsb_id}'s ledger could not be read ({type(err).__name__})") from err
    try:
        data = json.loads(raw.decode("utf-8"))
        problem = _shape_problem(data)
    except Exception as err:
        # W468 (refutation) — not UTF-8, not JSON, nested too deep to parse (RecursionError) or a number no float holds:
        # every way a file cannot be read whole is the same refusal (these used to escape and make construction raise)
        raise LedgerUnavailable(f"{vsb_id}'s ledger could not be read whole ({type(err).__name__}: "
                                f"{str(err)[:80]})") from err
    if problem:
        raise LedgerUnavailable(f"{vsb_id}'s ledger could not be read whole: {problem}")
    fresh = _new_books(vsb_id)
    for key in ("vsb_id", "currency", "entries", "balances", "postings", "accounts", "closes"):
        data.setdefault(key, fresh[key])
    return data


def repair(path: Path, vsb_id: str) -> Dict[str, Any]:
    """W472 (register FU-056) — the way back for a ledger the strict read refuses. The bytes are QUARANTINED first
    (a copy beside the ledger, never deleted), then what can be recovered without inventing a figure is recovered: a
    byte-order mark stripped; the valid JSON prefix when the tail is garbage or a truncation; postings whose amount
    no float holds dropped and COUNTED. A balance that is non-finite is not reset — that needs a hand audit, and the
    repair refuses. The recovered books must pass the strict read before they are written, and what was lost is
    said in the answer and on the constitutional ledger."""
    import codecs
    import shutil
    from agentic_core.config import atomic_write_json, store_lock
    path = Path(path)
    with store_lock(path):
        try:
            read_strict(path, vsb_id)
            return {"vsb_id": vsb_id, "repaired": False, "reason": "the ledger reads whole — nothing to repair"}
        except LedgerUnavailable as err:
            problem = str(err)
        if not path.exists():
            return {"vsb_id": vsb_id, "repaired": False, "reason": "no ledger file"}
        raw = _read_ledger_file(path)
        ts = time.strftime("%Y-%m-%dT%H-%M-%SZ", time.gmtime())
        quarantine = path.with_name(f"{path.stem}.quarantine-{ts}.json")
        shutil.copyfile(path, quarantine)
        lost: List[str] = []
        text = raw
        if text.startswith(codecs.BOM_UTF8):
            text = text[len(codecs.BOM_UTF8):]
            lost.append("a byte-order mark (removed)")
        try:
            s = text.decode("utf-8")
        except UnicodeDecodeError as e:
            raise LedgerUnavailable(f"{vsb_id}'s ledger is not UTF-8 (byte {e.start}); quarantined as "
                                    f"{quarantine.name}, nothing recovered") from e
        try:
            data = json.loads(s)
        except ValueError:
            try:
                data, end = json.JSONDecoder().raw_decode(s.lstrip())
                tail = len(s.lstrip()) - end
                lost.append(f"{tail} trailing byte(s) after the valid JSON (a truncation or garbage)")
            except ValueError as e:
                raise LedgerUnavailable(f"{vsb_id}'s ledger holds no valid JSON prefix; quarantined as "
                                        f"{quarantine.name}, nothing recovered") from e
        if not isinstance(data, dict):
            raise LedgerUnavailable(f"{vsb_id}'s ledger is not a ledger object ({type(data).__name__}); "
                                    f"quarantined as {quarantine.name}, nothing recovered")
        # (refutation) the three W468 'written together' rules are refused BEFORE any key is defaulted: defaulting
        # 'accounts' or 'balances' here wrote exactly the empty books the strict read exists to refuse
        postings = data.get("postings")
        entries = data.get("entries")
        if isinstance(postings, list) and postings and "accounts" not in data:
            raise LedgerUnavailable(f"{vsb_id}'s ledger holds postings without the accounts they were posted to — a hand "
                                    f"audit is needed; quarantined as {quarantine.name}, nothing written")
        if isinstance(entries, list) and entries and "balances" not in data:
            raise LedgerUnavailable(f"{vsb_id}'s ledger holds entries without the balances they were recorded to — a hand "
                                    f"audit is needed; quarantined as {quarantine.name}, nothing written")
        if isinstance(postings, list) and "closes" not in data and any(
                isinstance(p, dict) and str(p.get("memo") or "").startswith("period close") for p in postings):
            raise LedgerUnavailable(f"{vsb_id}'s ledger holds period-close postings without the closes that mark them — a "
                                    f"hand audit is needed; quarantined as {quarantine.name}, nothing written")
        if isinstance(postings, list):
            # a posting whose amount is finite is never dropped: its figure is already in the accounts (a malformed
            # debit/credit on a finite amount needs a hand audit); only an amount no float holds is dropped
            malformed = [i for i, p in enumerate(postings)
                         if not (isinstance(p, dict) and isinstance(p.get("debit"), str) and isinstance(p.get("credit"), str))
                         and _number_ok((p or {}).get("amount") if isinstance(p, dict) else None)]
            if malformed:
                raise LedgerUnavailable(f"{vsb_id}'s posting {malformed[0]} is malformed but its amount is finite and "
                                        f"already in the accounts — a hand audit is needed; quarantined as "
                                        f"{quarantine.name}, nothing written")
            drop = [i for i, p in enumerate(postings) if not (isinstance(p, dict) and _number_ok(p.get("amount")))]
            if drop:
                keep = [p for i, p in enumerate(postings) if i not in set(drop)]
                lost.append(f"{len(drop)} posting(s) whose amount no float holds (dropped; the accounts were not "
                            "adjusted — a non-finite amount was never applied to them)")
                data["postings"] = keep
                closes = data.get("closes")
                if isinstance(closes, list):
                    # a period boundary names a posting index: every boundary after a dropped posting moves back by
                    # the number dropped before it, so no posting silently changes period; a boundary ON a dropped
                    # posting is refused
                    reindexed = []
                    for c in closes:
                        idx = c.get("posting_index") if isinstance(c, dict) else None
                        if not isinstance(idx, int):
                            continue
                        if idx in drop:
                            raise LedgerUnavailable(f"{vsb_id}'s period close marks a posting whose amount no float holds "
                                                    f"— a hand audit is needed; quarantined as {quarantine.name}, nothing "
                                                    "written")
                        shift = sum(1 for d in drop if d < idx)
                        reindexed.append(dict(c, posting_index=idx - shift))
                    if reindexed != closes:
                        lost.append(f"{len(reindexed)} period close boundary(ies) re-indexed after the dropped posting(s)")
                        data["closes"] = reindexed
        for key in ("balances", "accounts"):
            book = data.get(key, {})
            if isinstance(book, dict) and any(not _number_ok(v) for v in book.values()):
                raise LedgerUnavailable(f"{vsb_id}'s '{key}' holds a balance no float holds — a hand audit is needed; "
                                        f"quarantined as {quarantine.name}, nothing written")
        fresh = _new_books(vsb_id)
        for key in ("vsb_id", "currency", "entries", "balances", "postings", "accounts", "closes"):
            data.setdefault(key, fresh[key])
        still = _shape_problem(data)
        if still:
            raise LedgerUnavailable(f"{vsb_id}'s ledger is still not a ledger after recovery ({still}); quarantined as "
                                    f"{quarantine.name}, nothing written")
        atomic_write_json(path, data)
        read_strict(path, vsb_id)                     # what was written reads whole — or the raise says it did not
    record = {"vsb_id": vsb_id, "repaired": True, "problem": problem, "quarantine": quarantine.name, "lost": lost,
              "postings": len(data.get("postings") or []), "entries": len(data.get("entries") or []),
              "note": "recovered without inventing a figure; the original bytes are kept in the quarantine copy"}
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({"type": "economy.ledger_repaired", **record})
        record["ueg_logged"] = True
    except Exception:
        record["ueg_logged"] = False
    return record


# Chart of accounts (simplified, biomimetic-aware).
ACCOUNTS = ["revenue", "reserves", "owner", "self_investment",
            "capital_fund", "user_projects", "charity"]

# ── Double-entry chart (VSB_ECONOMIC_LEGAL_MODEL §3/§9.1) ─────────────────────
# account → type; asset/expense are DEBIT-normal, income/equity/liability are CREDIT-normal.
CHART: Dict[str, str] = {
    "cash":                          "asset",
    "reserve_fund":                  "asset",
    "revenue":                       "income",
    "distribution_owner":            "expense",
    "distribution_self_investment":  "expense",
    # W504 (FU-060) — what the self-investment fund was actually SPENT on. A spend used to post the same
    # entry as the allocation, so the distribution expense grew on both and counted the money twice.
    "development_spend":             "expense",
    "distribution_capital_fund":     "expense",
    "distribution_user_projects":    "expense",
    "distribution_charity":          "expense",
    "transfer_out":                  "expense",   # inter-VSB transfers (federation seed, W262)
    "operating_costs":               "expense",   # W475 (ledger v4 R6.1) — a cycle's declared costs
    "platform_fee":                  "expense",   # W1124 (FU-1057) - P5.16 clause 3: the platform's 25% of a cycle's profit
    "pay_run":                       "expense",   # W1801 (P5.8 clause 2) - a virtual pay run's lines, from the reserve
    "qep_trust_grant":               "expense",   # G70 (FU-2921) - a grant to QEP's trust (the host books alone)
    "qep_trust_charge":              "income",    # G70 (FU-2921) - a charge QEP's trust paid (the host books alone)
    "retained_earnings":             "equity",
    "host_endowment":                "equity",    # G82 (FU-2983) - what the host books were funded with (they alone)
}
_DEBIT_NORMAL = ("asset", "expense")

# Legacy single-sided record(account, …) → the balanced posting it really means.
_COMPAT_POSTING: Dict[str, tuple] = {
    "revenue":         ("cash", "revenue"),                        # intake: Dr Cash / Cr Revenue
    "reserves":        ("reserve_fund", "cash"),                   # homeostasis: Dr Reserve Fund / Cr Cash
    "costs":           ("operating_costs", "cash"),                # W475: declared costs: Dr Operating Costs / Cr Cash
    "platform_fee":    ("platform_fee", "cash"),                   # W1124: the platform fee: Dr Platform Fee / Cr Cash
    "owner":           ("distribution_owner", "cash"),             # circulation: Dr Distribution / Cr Cash
    "self_investment": ("distribution_self_investment", "cash"),
    "capital_fund":    ("distribution_capital_fund", "cash"),
    "user_projects":   ("distribution_user_projects", "cash"),
    "charity":         ("distribution_charity", "cash"),
}

# W504 (FU-060) — consulted FIRST for a `kind="debit"` record, because _COMPAT_POSTING is keyed on the
# account alone and therefore gave a spend the same entry as the allocation that funded it. Only the
# accounts listed here change behaviour; every other account keeps exactly the entry it had (W495 — a
# field's meaning belongs to its readers, and so does an account's).
#
# A spend from self_investment RECLASSIFIES an expense already recognised when the money was set aside:
# Dr development_spend / Cr distribution_self_investment. Total expense stays at what was allocated, and the
# books now say how much of it has been spent on development rather than merely earmarked.
_COMPAT_POSTING_DEBIT: Dict[str, tuple] = {
    "self_investment": ("development_spend", "distribution_self_investment"),
}


class VirtualLedger:
    """Append-only virtual ledger for one VSB. WST units; never real money."""

    def __init__(self, vsb_id: str):
        self.vsb_id = vsb_id
        #  review 1 of M45 - opening the books to READ them writes nothing: the directory is made by the writes that
        #  need it (store_lock and atomic_write_json each make the parent), not here. A reader (the journey's summary,
        #  GET /economy/price through EconomicMetabolism) made the economy directory on a data root that had none.
        self.path = _STORE / f"{vsb_id}_ledger.json"
        # W468 (register FU-041) — construction never raises (entity establishment builds a metabolism only for its
        # template): an unreadable ledger is held as `load_error`, every reader says so, and every write re-reads
        # strictly under the lock and is refused.
        self.load_error: Optional[str] = None
        try:
            self._data = read_strict(self.path, vsb_id)
        except LedgerUnavailable as err:
            self.load_error = str(err)
            self._data = _new_books(vsb_id)

    def _load(self) -> Dict[str, Any]:
        # W468 (register FU-041) — strict. The W442 tolerant loader's comment said "quarantine, never silent-wipe", but a
        # file it could not parse (a BOM, a truncation, a list, UTF-16, a sharing violation) read as EMPTY books and the
        # next posting saved them over the real ones — one heartbeat cycle wiped a ledger by itself.
        return read_strict(self.path, self.vsb_id)

    def require_readable(self) -> None:
        """Raise LedgerUnavailable when this ledger could not be read at construction."""
        if self.load_error:
            raise LedgerUnavailable(self.load_error)

    def check_readable(self) -> None:
        """A fresh strict read (no lock): raises LedgerUnavailable when the file cannot be read whole now."""
        try:
            read_strict(self.path, self.vsb_id)
        except LedgerUnavailable as err:
            self.load_error = str(err)
            raise

    def _save(self) -> None:
        # W468 (refutation) — the writer keeps the reader's shape: two ordinary cycles could overflow a balance to
        # Infinity, and the strict read then refused the ledger's own file for good
        problem = _shape_problem(self._data)
        if problem:
            raise LedgerWriteRefused(f"{self.vsb_id}'s ledger was not saved: the books would hold {problem}")
        atomic_write_json(self.path, self._data)

    @contextmanager
    def _locked(self):
        """W442 — the money store had NO lock: /transfer, /close-period and heartbeat cycles all
        construct independent instances on the same file, and last-writer-wins silently lost
        postings (the shared-store concurrency class). Every mutation now re-loads INSIDE the
        cross-process lock — the __init__ snapshot is never trusted for a write. W468: the re-load is
        strict, so a ledger that cannot be read whole raises here and nothing is saved over it."""
        with store_lock(self.path):
            self._data = read_strict(self.path, self.vsb_id)
            self.load_error = None
            yield
            try:
                self._save()
            except LedgerWriteRefused:
                self._data = read_strict(self.path, self.vsb_id)     # this instance keeps the books as saved
                raise

    # ── double-entry core ─────────────────────────────────────────────────────
    def post(self, debit: str, credit: str, amount: float, memo: str = "",
             save: bool = True, source: Optional[str] = None,
             terms: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """One BALANCED posting (VSB_ECONOMIC_LEGAL_MODEL §3): every movement debits one account and
        credits another for the same amount, so the books always balance (trial_balance).
        save=True runs under the store lock; save=False assumes the CALLER holds the lock
        (record/close_period batch postings inside one locked mutation)."""
        if save:
            with self._locked():
                return self._apply_posting(debit, credit, amount, memo, source=source, terms=terms)
        return self._apply_posting(debit, credit, amount, memo, source=source, terms=terms)

    def _apply_posting(self, debit: str, credit: str, amount: float, memo: str = "",
                       source: Optional[str] = None, terms: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """W506 (P2.7(8)) - `source` names WHAT MOVED THE MONEY, on the one function every posting passes
        through. `post` is not that function: transfers calls this directly, so tagging `post` alone would
        have left every inter-VSB debit untagged.

        None is recorded as ABSENT, never as a default source: the postings already in the store predate this
        field and are genuinely not stated, and a default of "cycle" would have had each of them claim to be
        one. `postings_by_source` names that group rather than attributing it.
        """
        #  merged round G30 (BM-12 W3113; P16.15) - THE RUNTIME REFUSAL: a migration's posting or real money's, before
        #  anything else is read or moved (the static guard over migration/ is its pair; test_w3113_)
        _why = posting_refusal(source, terms)
        #  merged round G56 (W1921) - QEP's trust has its own ledger and is never a Workstation ledger's: a posting
        #  made for its id here is refused, whatever its source (test_w1921_)
        if not _why and str(self.vsb_id).strip().lower() == QEP_TRUST_ID:
            _why = ("QEP keeps its own books as a trust (agentic_core/economy/qep_trust.py): nothing is posted to it "
                    "through a Workstation ledger; nothing was posted")
        #  merged round G70 (FU-2921) - the host books take a trust movement's posting alone, and only they take one
        _host = str(self.vsb_id).strip().lower() == QEP_HOST_ID
        _moves = source in QEP_HOST_SOURCES or debit in QEP_HOST_ACCOUNTS or credit in QEP_HOST_ACCOUNTS
        if not _why and _moves and not _host:
            _why = ("a grant to or charge from QEP's trust is posted in the Workstation's host books alone "
                    f"({QEP_HOST_ID}), never in an entity's; nothing was posted")
        if not _why and _host and source not in QEP_HOST_SOURCES:
            _why = ("the Workstation's host books for QEP's trust take only an approved grant or charge, or their own "
                    "stated funding (agentic_core/economy/qep_movements.py); nothing was posted")
        if not _why and _host and debit == "qep_trust_grant" and credit == "cash":      # G82 (FU-2983)
            _cash = round(float((self._data.get("accounts") or {}).get("cash") or 0.0), 2)
            if float(amount) > _cash:
                _why = (f"the Workstation's host books hold {_cash} WST of virtual cash, less than this grant; "
                        "nothing was posted")
        if _why:
            raise PostingRefused(_why)
        #  §3 (W575, FU-354) — AN ACCOUNT THAT IS NOT IN THE CHART IS REFUSED. `CHART.get(name, "asset")`
        #  below silently invents any name it is handed and files it as an asset, so a caller passing a
        #  WATERFALL POT name — `reserves`, `owner`, `charity`, which are `balances()` keys and NOT
        #  accounts — created a phantom account that then entered `trial_balance`. That is how FU-354's
        #  author produced an apparent divergence between the two projections: post("revenue","reserves",
        #  500) wrote a brand-new `reserves` asset beside the real `reserve_fund`.
        #  MEASURED BEFORE REFUSING: every internal caller already passes chart accounts — the
        #  _COMPAT_POSTING pairs, retained_earnings on period close, and transfer_out/reserve_fund in
        #  transfers.py — so nothing in the tree is broken by this, and a typo can no longer open an
        #  account. The message names the pot confusion because that is the mistake actually made.
        for _name, _role in ((debit, "debit"), (credit, "credit")):
            if _name not in CHART:
                _pot = _name in _COMPAT_POSTING or _name in ("reserves", "costs")
                raise ValueError(
                    f"{_role} account {_name!r} is not in the chart of accounts. "
                    + (f"{_name!r} is a WATERFALL POT (a `balances()` key), not an account — the pot is "
                       f"moved with record({_name!r}, ...), which makes the balanced posting it means. "
                       if _pot else "")
                    + f"Accounts: {', '.join(sorted(CHART))}")
        amount = round(float(amount), 2)
        #  W759 (FU-876) - THE ONE POSTING FUNCTION HAS A FLOOR. A non-finite or zero amount moves nothing and is
        #  refused. A NEGATIVE amount is the same movement the other way round (the period close posts a contra
        #  balance that way), so it is stored as debit and credit swapped with the amount positive: every balance
        #  is identical, and no stored posting carries a negative amount.
        import math as _math
        if not _math.isfinite(amount) or abs(amount) < 0.005:
            raise ValueError(f"a posting must move a finite, non-zero amount (got {amount!r}); nothing was posted")
        if amount < 0:
            debit, credit, amount = credit, debit, -amount
        accts = self._data.setdefault("accounts", {})
        for name, side in ((debit, "debit"), (credit, "credit")):
            atype = CHART.get(name, "asset")
            normal_debit = atype in _DEBIT_NORMAL
            delta = amount if (side == "debit") == normal_debit else -amount
            accts[name] = round(accts.get(name, 0.0) + delta, 2)
        posting = {
            #  W760 (FU-875) - an identifier, so a correction, settlement or reconciliation can name the posting it
            #  concerns. Postings written before it carry none and are left as they are (no id is invented for them).
            "posting_id": f"pst-{uuid.uuid4().hex[:16]}",
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "debit": debit, "credit": credit, "amount": amount, "memo": memo,
            # W506 (P2.7(8)) - omitted entirely when not stated, so a reader can tell an untagged posting
            # from one tagged with an unknown source
            **({"source": source} if source else {}),
            #  W1782 (merged round M30, P5.2) - the price terms a posting was made under ({version, digest}): written by
            #  the cycle's fee; omitted when not stated, and postings made before are left as they are (UNRECORDED)
            **({"terms": dict(terms)} if terms else {}),
        }
        self._data.setdefault("postings", []).append(posting)
        return posting

    def record(self, account: str, amount: float, memo: str = "", kind: str = "credit",
               ref: Optional[str] = None, source: Optional[str] = None,
               entered_as: Optional[Dict[str, float]] = None,
               terms: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Record an entry (LEGACY single-sided surface — kept intact for existing readers). Also
        makes the corresponding BALANCED double-entry posting, so the real books stay double-entry
        while the legacy balances/statement remain byte-compatible.
        G193 (FU-3554): last_posting_id then names the posting it made, None when it made none."""
        self.last_posting_id = None
        with self._locked():
            if account not in self._data["balances"]:
                self._data["balances"][account] = 0.0
            delta = amount if kind == "credit" else -amount
            self._data["balances"][account] = round(self._data["balances"][account] + delta, 2)
            entry = {
                "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "account": account, "kind": kind, "amount": round(amount, 2),
                "memo": memo, "balance_after": self._data["balances"][account],
                **({"ref": ref} if ref else {}),
                #  W881 (FU-1010) - what this intake was made of, when its writer says (a cycle's intake does)
                **({"entered_as": dict(entered_as)} if entered_as is not None else {}),
            }
            self._data["entries"].append(entry)
            # the balanced posting this legacy entry really means
            # W504 (FU-060) — a DEBIT may mean something different from a credit to the same account
            dr, cr = (_COMPAT_POSTING_DEBIT.get(account) if kind == "debit" else None) \
                or _COMPAT_POSTING.get(account) \
                or ((account, "cash") if kind == "debit" else ("cash", account))
            #  W759 (FU-876) - a zero record keeps its entry and makes no balanced posting (there is nothing to move)
            if abs(round(float(amount), 2)) >= 0.005:
                self.last_posting_id = self.post(dr, cr, amount, memo=memo or f"legacy:{account}", save=False, source=source,
                                                 terms=terms)["posting_id"]
            return entry

    def spend_from(self, account: str, amount: float, memo: str = "",
                   source: Optional[str] = None) -> Dict[str, Any]:
        """W504 (FU-060) — draw from a legacy fund balance, CHECKING AND WRITING UNDER ONE LOCK.

        The caller used to read the balance from `statement()` and then call `record()`, which takes the lock
        separately: two concurrent spends both saw the whole balance and both drew it, so the fund went
        negative (the shared-store concurrency class). Returns what was actually drawn — never more than the
        balance, never negative — and the balance both before and after, so the caller reports facts rather
        than its own assumption."""
        with self._locked():
            available = round(float(self._data.get("balances", {}).get(account, 0.0)), 6)
            spend = round(min(max(available, 0.0), max(float(amount), 0.0)), 6)
            if spend <= 0:
                return {"account": account, "requested_wst": round(float(amount), 6), "spent_wst": 0.0,
                        "balance_before_wst": available, "balance_after_wst": available, "entry": None}
            # inline rather than calling record(): that would take this same lock a second time
            bals = self._data.setdefault("balances", {})
            bals.setdefault(account, 0.0)
            bals[account] = round(bals[account] - spend, 2)
            entry = {
                "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "account": account, "kind": "debit", "amount": round(spend, 2),
                "memo": memo, "balance_after": bals[account],
            }
            self._data["entries"].append(entry)
            dr, cr = (_COMPAT_POSTING_DEBIT.get(account) or _COMPAT_POSTING.get(account)
                      or (account, "cash"))
            self.post(dr, cr, spend, memo=memo or f"spend:{account}", save=False, source=source)
            return {"account": account, "requested_wst": round(float(amount), 6), "spent_wst": spend,
                    "balance_before_wst": available, "balance_after_wst": bals[account], "entry": entry}

    # W506 (P2.7(8)) — the sources a posting may declare. A tag outside this set is reported as it was
    # written rather than corrected, because inventing a bucket for it would hide that a caller went its own
    # way; `postings_by_source` counts it under its own name and `unknown_sources` names it.
    # "transfer_repair" was in this list and NOTHING emits it: a repaired transfer leg credits the
    # receiver's PENDING QUEUE, not the books, so no posting is written for it. A declared value with
    # no producer is the same defect one layer over - it tells a reader a source exists that cannot
    # appear - so it is out rather than aspirational.
    #  P3.11 clause (3) — the two QEP contribution channels (vision A.8: Zakat-eligible funds and
    #  Sponsor-a-Student). Declared here because `/api/v1/qep/contribute/*` EMITS them: a tag the routes
    #  post without declaring reads to a donor as a source nobody recognises, and a tag declared without a
    #  producer tells a reader a source exists that cannot appear (which is why transfer_repair was removed).
    #  W1124 (FU-1057) - cycle_platform_fee: the platform's fee, a quarter of a cycle's profit, taken first (P5.16)
    POSTING_SOURCES = ("cycle_intake", "cycle_costs", "cycle_reserve", "cycle_distribution", "cycle_platform_fee",
                       "inter_vsb_transfer", "self_investment", "period_close",
                       "qep_zakat", "qep_sponsor_a_student",
                       "pay_run",      # W1801 - a released virtual pay run's lines (agentic_core/api/people.py)
                       "reversal",     # W1803 - a contra posting that answers a wrong one, naming it (reverse())
                       "host_grant_to_qep", "host_charge_from_qep")   # G70 (FU-2921) - the host books' movements

    def postings_by_source(self) -> Dict[str, Any]:
        """Every posting split by WHAT MOVED THE MONEY. W506 (P2.7(8)).

        Before this the books held totals and prose memos, so a reader could not ask how much of a figure
        came from transfers rather than from cycles. The postings written before the tag existed are
        genuinely NOT STATED and are reported as such - never folded into a source they might not have had.
        """
        self.require_readable()
        by: Dict[str, Dict[str, Any]] = {}
        not_stated = {"source": None, "count": 0, "total_wst": 0.0,
                      "basis": "written before postings carried a source, or by a caller that states none - "
                               "these are NOT attributed to any source"}
        for p in self._data.get("postings", []) or []:
            src = p.get("source")
            amt = round(float(p.get("amount") or 0.0), 2)
            if not src:
                not_stated["count"] += 1
                not_stated["total_wst"] = round(not_stated["total_wst"] + amt, 2)
                continue
            row = by.setdefault(src, {"source": src, "count": 0, "total_wst": 0.0,
                                      "declared": src in self.POSTING_SOURCES})
            row["count"] += 1
            row["total_wst"] = round(row["total_wst"] + amt, 2)
        rows = sorted(by.values(), key=lambda r: r["total_wst"], reverse=True)
        unknown = [r["source"] for r in rows if not r["declared"]]
        total = round(sum(r["total_wst"] for r in rows) + not_stated["total_wst"], 2)
        return {
            "by_source": rows,
            "not_stated": not_stated,
            "unknown_sources": unknown,
            "total_wst": total,
            "tagged_share": (round(round(total - not_stated["total_wst"], 2) / total, 4) if total else None),
            "basis": ("split from each posting's own `source` tag, which names what moved the money. A "
                      "posting with no tag is counted under `not_stated` and attributed to nothing - the "
                      "books held no source before this, so an untagged posting is not evidence of any."),
        }

    #  W1803 (P5.9 clause 3, OWNER RULING 2026-10-12) - CORRECTION BY REVERSAL. A wrong posting is answered by a second
    #  posting that names it, its reason and who asked: debit and credit swapped, the same amount, so every balance is
    #  as it was before the wrong one. Nothing already posted is changed or removed. A posting made before postings
    #  carried an identifier (before W760) cannot be named, so it cannot be reversed, and the read says how many there
    #  are. The waterfall pots (balances(), the legacy view record() keeps) are not touched: the chart of accounts is
    #  the book of record, and a reversal is made there.
    REVERSAL_SOURCE = "reversal"
    NO_ID_SAID = "made before postings carried an identifier"
    REASON_LIMIT = 500

    def postings_read(self, recent: int = 20) -> Dict[str, Any]:
        """The latest postings that carry an identifier, each saying whether it was reversed (and by which) and whether
        it can be; and how many postings carry none, said as made before postings carried one."""
        self.require_readable()
        ps = [p for p in (self._data.get("postings") or []) if isinstance(p, dict)]
        reversed_by = {p.get("reverses"): p.get("posting_id") for p in ps if p.get("reverses")}
        named = [p for p in ps if p.get("posting_id")]
        n_none = len(ps) - len(named)
        rows = []
        for p in named[-max(0, int(recent)):] if recent else []:
            row = dict(p)
            if p["posting_id"] in reversed_by:
                row["reversed_by"] = reversed_by[p["posting_id"]]
            row["reversible"] = not p.get("reverses") and p["posting_id"] not in reversed_by
            rows.append(row)
        return {"recent": rows, "with_id": len(named),
                "without_id": {"count": n_none,
                               "said": (f"{n_none} posting(s) here were {self.NO_ID_SAID}: none of them can be named, "
                                        f"so none can be reversed" if n_none else None)},
                "basis": ("each posting is read from the books as written; a reversal is a posting of its own that "
                          "names the one it answers, and the one it answers is never changed")}

    def _reversal_target(self, posting_id: Any) -> Dict[str, Any]:
        ps = [p for p in (self._data.get("postings") or []) if isinstance(p, dict)]
        pid = str(posting_id or "").strip()
        target = next((p for p in ps if p.get("posting_id") == pid), None) if pid else None
        if target is None:
            n = sum(1 for p in ps if not p.get("posting_id"))
            raise ReversalRefused(404, (
                f"No posting in {self.vsb_id}'s books has the identifier '{pid[:40]}'"
                + (f"; {n} posting(s) there were {self.NO_ID_SAID} and cannot be named, so none of them can be "
                   f"reversed" if n else "") + ". Nothing was posted."))
        if target.get("source") == "inter_vsb_transfer" or isinstance(target.get("transfer"), dict):
            #  review 1 (M28) - a transfer's debit is one side of a movement between two entities: a contra posting in
            #  this entity's books alone gave the payer its money back while the receiver kept the credit, and an
            #  invoice that transfer settled still read settled (its debit is still found). Refused: a transfer is
            #  answered by a transfer back between the two entities, which a person enters and Change Control holds.
            raise ReversalRefused(409, (
                f"Posting {pid} is the debit of a transfer between two entities: a reversal in one entity's books "
                f"would give the money back on one side while the other keeps it. A transfer is answered by a "
                f"transfer back between the two entities. Nothing was posted."))
        if target.get("reverses"):
            raise ReversalRefused(409, (
                f"Posting {pid} is itself the reversal of {target['reverses']}, and a reversal is not reversed: if the "
                f"posting it answered was right after all, post that movement again. Nothing was posted."))
        prior = next((p for p in ps if p.get("reverses") == pid), None)
        if prior:
            raise ReversalRefused(409, (
                f"Posting {pid} was already reversed, by {prior.get('posting_id')} at {prior.get('ts')}. A posting is "
                f"reversed once. Nothing was posted."))
        return target

    def reversal_target(self, posting_id: Any) -> Dict[str, Any]:
        """The posting a reversal of `posting_id` would answer, read now, or ReversalRefused saying why there is none."""
        self.require_readable()
        #  review 1 (M28) - the books read now, never the snapshot this instance took when it was made: a second ask
        #  waiting on the reversal lock saw the posting as not yet reversed and filed a fresh hold for it
        self._data = read_strict(self.path, self.vsb_id)
        return dict(self._reversal_target(posting_id))

    @classmethod
    def reversal_reason(cls, reason: Any) -> str:
        """The reason as it is kept, or ReversalRefused when there is none or it is too long."""
        why = " ".join(str(reason or "").split())
        if not why:
            raise ReversalRefused(422, "A reversal says why the posting was wrong (its reason). Nothing was posted.")
        if len(why) > cls.REASON_LIMIT:
            raise ReversalRefused(422, (f"A reversal's reason is at most {cls.REASON_LIMIT} characters ({len(why)} were "
                                        f"sent). Nothing was posted."))
        return why

    def reversal_lock(self):
        """The lock one reversal request holds from its check to its posting, beside this ledger's books."""
        return store_lock(_STORE / f"{self.vsb_id}_reversal")

    def reverse(self, posting_id: Any, reason: Any, requested_by: Any) -> Dict[str, Any]:
        """ONE contra posting answering `posting_id`, made under the books' lock: its debit and credit swapped, the
        same amount, naming the posting it reverses, the reason and who asked. Refused (ReversalRefused) for an unknown
        identifier, a posting that is itself a reversal, and one already reversed; the posting answered stays as it
        was, byte for byte."""
        why = self.reversal_reason(reason)
        who = " ".join(str(requested_by or "").split())
        if not who:
            raise ReversalRefused(422, "A reversal names who asked for it. Nothing was posted.")
        with self._locked():
            target = self._reversal_target(posting_id)
            contra = self._apply_posting(target["credit"], target["debit"], float(target["amount"]),
                                         memo=f"reversal of {target['posting_id']}: {why}", source=self.REVERSAL_SOURCE)
            contra.update({"reverses": target["posting_id"], "reason": why, "requested_by": who})
            return dict(contra)

    def trial_balance(self) -> Dict[str, Any]:
        """The double-entry invariant, GENUINELY verified: the sum of debit-normal account balances
        (assets + expenses) must equal the sum of credit-normal balances (income + equity + liabilities)."""
        self.require_readable()
        accts = self._data.get("accounts", {})
        debit_side = round(sum(v for k, v in accts.items() if CHART.get(k, "asset") in _DEBIT_NORMAL), 2)
        credit_side = round(sum(v for k, v in accts.items() if CHART.get(k, "asset") not in _DEBIT_NORMAL), 2)
        return {"debit_side_total": debit_side, "credit_side_total": credit_side,
                "balanced": abs(debit_side - credit_side) < 0.02,
                "postings": len(self._data.get("postings", [])),
                # W575 (FU-354) — WHICH SET OF FIGURES THIS IS. A reader who compares these totals with
                # `balances()` is comparing two different questions, and the difference is not a
                # disagreement. Worked example, because the arithmetic is what misled the row's author:
                # record("reserves", 750) posts Dr reserve_fund / Cr cash — BOTH ASSETS — so the chart
                # records it in full and the debit-side TOTAL is 0.00, which is the correct answer for
                # moving cash into a reserve. Nothing was missed.
                "scope": ("the double-entry CHART OF ACCOUNTS, summed by normal balance. These totals "
                          "are not comparable with balances(), which is the seven waterfall pots: an "
                          "asset-to-asset movement nets to zero here and still shows in a pot, and "
                          "that is agreement, not divergence")}

    #  W575 (FU-354) — THE SEVEN WATERFALL POTS, and that is the whole of what this returns. It is NOT
    #  the double-entry chart (`trial_balance`), and the two are not two views of one number: a pot
    #  movement is an asset-to-asset posting in the chart, which nets to zero on the debit side. The
    #  return type is unchanged — a bare {pot: amount} dict, because its readers index it — so the
    #  scope is stated here and on `trial_balance`'s own payload rather than by changing this shape.
    BALANCES_SCOPE = ("the waterfall pots maintained by record(); not the double-entry chart of "
                      "accounts, whose totals answer a different question and are not comparable")

    def chart_balances(self) -> Dict[str, float]:
        """W608 (P3.26 clause 3) — the DOUBLE-ENTRY chart's account balances (cash, reserve_fund, ...), which is
        what an entity actually holds. balances() is the seven waterfall pots and is a different question."""
        self.require_readable()
        return {k: round(float(v), 2) for k, v in (self._data.get("accounts") or {}).items()}

    def balances(self) -> Dict[str, float]:
        self.require_readable()
        return dict(self._data["balances"])

    # ── statements + period close (§9.1: P&L · balance sheet · cash flow, CFO-prepared) ──
    def _period_start_index(self) -> int:
        closes = self._data.get("closes", [])
        return int(closes[-1]["posting_index"]) if closes else 0

    def statements(self) -> Dict[str, Any]:
        """The three statements for the CURRENT period (postings since the last close), computed ONLY
        from the real double-entry postings — nothing estimated, nothing fabricated."""
        self.require_readable()
        start = self._period_start_index()
        period = self._data.get("postings", [])[start:]

        def _sum(pred) -> float:
            return round(sum(p["amount"] for p in period if pred(p)), 2)

        # P&L — income vs expenses this period
        income_by = {a: 0.0 for a, t in CHART.items() if t == "income"}
        expense_by = {a: 0.0 for a, t in CHART.items() if t == "expense"}
        for p in period:
            if CHART.get(p["credit"]) == "income":
                income_by[p["credit"]] = round(income_by.get(p["credit"], 0.0) + p["amount"], 2)
            if CHART.get(p["debit"]) == "income":   # closing/contra entries reduce income
                income_by[p["debit"]] = round(income_by.get(p["debit"], 0.0) - p["amount"], 2)
            if CHART.get(p["debit"]) == "expense":
                expense_by[p["debit"]] = round(expense_by.get(p["debit"], 0.0) + p["amount"], 2)
            if CHART.get(p["credit"]) == "expense":
                expense_by[p["credit"]] = round(expense_by.get(p["credit"], 0.0) - p["amount"], 2)
        total_income = round(sum(income_by.values()), 2)
        total_expense = round(sum(expense_by.values()), 2)
        net_profit = round(total_income - total_expense, 2)

        # Balance sheet — LIVE account balances (all periods); equity includes the unclosed period's
        # net profit so the sheet always balances (assets = liabilities + equity).
        accts = self._data.get("accounts", {})
        assets = {k: v for k, v in accts.items() if CHART.get(k, "asset") == "asset" and abs(v) > 0.005}
        liabilities = {k: v for k, v in accts.items() if CHART.get(k) == "liability" and abs(v) > 0.005}
        equity = {k: v for k, v in accts.items() if CHART.get(k) == "equity" and abs(v) > 0.005}
        equity["current_period_net_profit"] = net_profit
        assets_total = round(sum(assets.values()), 2)
        liab_equity_total = round(sum(liabilities.values()) + sum(equity.values()), 2)

        # Cash flow — movements through the cash account this period
        receipts = _sum(lambda p: p["debit"] == "cash")
        payments = _sum(lambda p: p["credit"] == "cash")

        return {
            "period": {"from_posting": start, "postings": len(period),
                       "opened_after_close": len(self._data.get("closes", []))},
            #  W624 (FU-540, M1 v9 R6.1) — WHAT THE BOTTOM LINE IS, SAID WHERE IT IS READ. This chart types every
            #  distribution_* pot as an EXPENSE and has no liability account, so "net profit" is the surplus LEFT
            #  AFTER the waterfall paid out - retained funds and the Owner's share included - not a profit; and an
            #  owner share accrued but unpaid is booked as cash paid (owner_payments holds the payable). The
            #  chart is not rebuilt here (that is a ledger migration, and these books are replay-verified); the
            #  figures are labelled for what they are, and the operating result before distributions is added.
            "profit_and_loss": {"income": income_by, "expenses": expense_by,
                                "total_income_wst": total_income, "total_expenses_wst": total_expense,
                                "net_profit_wst": net_profit,
                                "distributions_wst": round(sum(v for k, v in expense_by.items() if k.startswith("distribution_")), 2),
                                "operating_result_before_distributions_wst": round(
                                    total_income - sum(v for k, v in expense_by.items() if not k.startswith("distribution_")), 2),
                                "net_profit_basis": ("SURPLUS AFTER WATERFALL DISTRIBUTIONS, not a profit: this chart types "
                                                     "every distribution pot (owner, self-investment, capital fund, user "
                                                     "projects, charity) as an expense and has no liability account, so "
                                                     "retained funds and the Owner's share are counted as spent, and an "
                                                     "owner share accrued but unpaid is booked as paid (the payable is in "
                                                     "owner payments). operating_result_before_distributions_wst is the "
                                                     "figure before the waterfall.")},
            "balance_sheet": {"assets": assets, "liabilities": liabilities, "equity": equity,
                              "assets_total_wst": assets_total,
                              "liabilities_and_equity_total_wst": liab_equity_total,
                              "balanced": abs(assets_total - liab_equity_total) < 0.02},
            #  W593 (FU-437, M1 R6.1) — THE SCOPE IS STATED, the way `trial_balance` states its own.
            #  These three figures come only from postings that TOUCH THE `cash` ACCOUNT, and the cycle's
            #  compat postings route everything through `cash` in equal and opposite totals — so the net
            #  movement is zero BY CONSTRUCTION, not as a finding about the period. A reader took that zero
            #  as "cash in matched cash out". The arithmetic is right for what it measures; what was missing
            #  was what it measures. The computation is deliberately NOT changed: deciding what a cash
            #  movement is across inter-VSB transfers and reserve movements is an economic decision, not a
            #  defect fix.
            "cash_flow": {"operating_receipts_wst": receipts, "operating_payments_wst": payments,
                          "net_cash_movement_wst": round(receipts - payments, 2),
                          "scope": "postings that touch the `cash` account only",
                          "basis": ("receipts are postings DEBITING `cash` and payments are postings "
                                    "CREDITING it, so this is movement through one account and not a "
                                    "statement about the enterprise's whole cash position. The cycle's "
                                    "compat postings route their amounts through `cash` in equal and "
                                    "opposite totals, so net_cash_movement_wst is ZERO BY CONSTRUCTION on "
                                    "any period built from them — a zero here is not a finding that cash "
                                    "in matched cash out. Inter-VSB transfers and reserve movements post "
                                    "against `reserve_fund` and are NOT counted here")},
            "trial_balance": self.trial_balance(),
            #  W593 (FU-438, M1 R6.2) - the second writer of the same claim. The "computed from the
            #  double-entry postings" half was true and is kept; the actor is what goes.
            "prepared_by": "the ledger's own close routine - deterministic arithmetic over the double-entry postings. No C-Suite resource was consulted and no agent reviewed these figures",
            "disclaimer": "Virtual/simulated WST units — not real money.",
        }

    def close_period(self) -> Dict[str, Any]:
        """PERIOD CLOSE (§9.1): produce the statements, then post the closing entries — income and
        expense balances roll into retained_earnings — so the next period starts clean. Append-only:
        the close itself is recorded as real postings + a close marker."""
        with self._locked():
            stmts = self.statements()
            # W502 (FU-061) — REFUSE BEFORE POSTING when any figure is not finite. The statements are
            # computed first, so an overflowed sum is knowable here; it used to be written onto the close
            # marker and the route answered a bare 500 when JSON could not carry it.
            bad = _nonfinite_figure(stmts)
            if bad:
                raise LedgerWriteRefused(
                    f"{self.vsb_id}'s books were not closed: the statements hold a figure that is not a "
                    f"number ({bad}) — the balances are beyond what can be summed. Nothing was posted.")
            accts = self._data.get("accounts", {})
            for name, atype in CHART.items():
                bal = round(accts.get(name, 0.0), 2)
                if abs(bal) < 0.005:
                    continue
                if atype == "income":
                    self.post(name, "retained_earnings", bal, memo="period close — income → retained earnings",
                              source="period_close",
                              save=False)
                elif atype == "expense":
                    self.post("retained_earnings", name, bal, memo="period close — expenses → retained earnings",
                              source="period_close",
                              save=False)
            close = {
                "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "posting_index": len(self._data.get("postings", [])),
                "net_profit_wst": stmts["profit_and_loss"]["net_profit_wst"],
            }
            self._data.setdefault("closes", []).append(close)
        return {"close": close, "statements": stmts,
                "retained_earnings_wst": round(self._data.get("accounts", {}).get("retained_earnings", 0.0), 2)}

    def statement(self) -> Dict[str, Any]:
        if self.load_error:
            # W468 — no figures at all rather than zeros: empty books read as "this entity has nothing"
            return {"vsb_id": self.vsb_id, "currency": "WST (virtual)", "available": False,
                    "error": self.load_error,
                    "note": "this ledger could not be read whole, so no balance is shown and nothing is posted to it "
                            "until it can be",
                    "disclaimer": "Virtual/simulated WST units — not real money."}
        bal = self._data["balances"]
        return {
            "vsb_id": self.vsb_id,
            "currency": "WST (virtual)",
            "available": True,
            "balances": bal,
            # W442 — TWO BOOKS, disclosed: 'balances' is the legacy cumulative intake/distribution
            # view (record()-driven flows only) — transfers out and period closes never touch it,
            # so after a transfer it still shows the pre-transfer reserves. The live double-entry
            # balance is reported beside it so no reader mistakes the cumulative view for funds.
            "reserve_fund_wst": round((self._data.get("accounts") or {}).get("reserve_fund", 0.0), 2),
            "balances_note": ("'balances' is the cumulative legacy view (excludes transfers/closes); "
                              "'reserve_fund_wst' is the live double-entry reserve balance."),
            "total_revenue": round(bal.get("revenue", 0.0), 2),
            #  W862 (FU-1004) - `total_revenue` and `total_distributed` are the POTS' cumulative figures, kept under
            #  their names for their readers; the book of record is the double-entry book, reconciled beside them
            "totals_book": "pots",
            "book_of_record": self.BOOK_OF_RECORD,
            "revenue_reconciliation": self.revenue_reconciliation(),
            "revenue_entered": self.revenue_entered(),      # W881 (FU-1010) - where the revenue's value entered
            "total_distributed": round(sum(bal.get(a, 0.0) for a in
                                       ("owner", "self_investment", "capital_fund",
                                        "user_projects", "charity")), 2),
            "entry_count": len(self._data["entries"]),
            # W491 (FU-192) — the BOOKS' own count of metabolic cycles. The living roster's
            # `operating_cycles` counts only the cycles that roster itself ran, so an entity cycled
            # through any other path showed a smaller number beside a fuller ledger. Counted here from
            # what a cycle actually writes: one intake entry per cycle, carrying its cycle token.
            **self._cycles_posted(),
            "recent": self._data["entries"][-10:],
            "disclaimer": "Virtual/simulated WST units — not real money.",
        }

    #  W862 (FU-1004; OWNER RULING 2026-10-12 - double-entry is the book of record) - THE TWO BOOKS RECONCILED.
    BOOK_OF_RECORD = "double_entry"

    def revenue_reconciliation(self) -> Dict[str, Any]:
        """Revenue as each book records it, and where they part: pot revenue recorded before the first double-entry
        posting (history that book never held), and each pot revenue entry since then that no posting matches by
        amount and memo. Read only; nothing is posted to close a gap - the gap is said."""
        pots = round(float((self._data.get("balances") or {}).get("revenue", 0.0) or 0.0), 2)
        postings = [p for p in (self._data.get("postings") or []) if isinstance(p, dict)]
        rev_postings = [p for p in postings if p.get("credit") == "revenue"]
        de = round(sum(float(p.get("amount") or 0.0) for p in rev_postings), 2)
        first = min((str(p.get("ts") or "") for p in postings if p.get("ts")), default=None)
        unmatched = {}
        for p in rev_postings:
            k = (round(float(p.get("amount") or 0.0), 2), str(p.get("memo") or ""))
            unmatched[k] = unmatched.get(k, 0) + 1
        before, unposted = 0.0, []
        for e in (self._data.get("entries") or []):
            if not isinstance(e, dict) or e.get("account") != "revenue" or e.get("kind", "credit") != "credit":
                continue
            amt = round(float(e.get("amount") or 0.0), 2)
            k = (amt, str(e.get("memo") or ""))
            if unmatched.get(k):                 # its own posting first: an entry and its posting can straddle a second
                unmatched[k] -= 1
                continue
            if first is None or str(e.get("ts") or "") < first:
                before = round(before + amt, 2)
            elif amt >= 0.005:
                unposted.append({"ts": e.get("ts"), "amount_wst": amt, "memo": e.get("memo"), "ref": e.get("ref")})
        unposted_total = round(sum(u["amount_wst"] for u in unposted), 2)
        return {
            "book_of_record": self.BOOK_OF_RECORD,
            "revenue_double_entry_wst": de, "revenue_pots_wst": pots,
            "difference_wst": round(pots - de, 2),
            "double_entry_began": first,
            "pots_revenue_before_double_entry_wst": before,
            "pots_revenue_unposted_since_wst": unposted_total,
            "pots_revenue_unposted_since": unposted[-20:],
            "basis": (
                f"the book of record is the double-entry book (Owner ruling 2026-10-12): it records {de} of revenue; "
                f"the pots record {pots}. "
                + (f"{before} of the pots' revenue was recorded before the first double-entry posting ({first}), so "
                   f"the book of record never held it. " if first else
                   "These books hold no double-entry posting at all, so none of the pots' revenue is on the book of "
                   "record. ")
                + (f"{len(unposted)} pot revenue entr{'y' if len(unposted) == 1 else 'ies'} since then, {unposted_total} "
                   f"in all, {'has' if len(unposted) == 1 else 'have'} no matching posting. " if unposted else
                   ("Since then every pot revenue entry has its posting. " if first else ""))
                + "Nothing is posted to close a gap here: it is said."),
        }

    #  W881 (FU-1010; OWNER RULING 2026-10-12 - every figure in the view says where its value entered)
    REVENUE_ORIGINS = {
        "typed_at_cycle": "typed at a cycle: a number the cycle's caller supplied, not earned from a customer",
        "recognised:marketplace_sale": "a buyer's spend of virtual WST on a listing attributed to this entity",
        "recognised:cascade_delivery": "the declared simulated tariff for a delivery that passed its quality gate",
        "venture_returns": "returns from venture positions, recycled into the cycle",
        "transfers_received": "received by transfer from another entity",
        "not_stated": "part of an intake whose caller did not say where it entered",
    }

    def revenue_entered(self) -> Dict[str, Any]:
        """Where this ledger's revenue entered, from what each cycle's intake recorded. An intake recorded before
        intakes said so is counted as not stated, never attributed to a way it might have entered."""
        by: Dict[str, float] = {}
        before, n_before = 0.0, 0
        for e in (self._data.get("entries") or []):
            if not isinstance(e, dict) or e.get("account") != "revenue" or e.get("kind", "credit") != "credit":
                continue
            parts = e.get("entered_as")
            if not isinstance(parts, dict):
                before = round(before + float(e.get("amount") or 0.0), 2)
                n_before += 1
                continue
            for k, v in parts.items():
                try:
                    by[str(k)] = round(by.get(str(k), 0.0) + float(v or 0.0), 2)
                except (TypeError, ValueError):
                    continue
        rows = [{"entered_as": k, "wst": v,
                 "what": self.REVENUE_ORIGINS.get(k) or (f"a recorded revenue event ({k.split(':', 1)[1]})"
                                                         if k.startswith("recognised:") else "not described")}
                for k, v in sorted(by.items(), key=lambda kv: -kv[1])]
        said = "; ".join(f"{r['wst']:,.2f} WST {r['what']}" for r in rows)
        return {"by_entry": rows, "said_wst": round(sum(by.values()), 2),
                "not_said_wst": round(before, 2), "intakes_not_said": n_before,
                "basis": ("Revenue on these books entered as each cycle's intake recorded it: "
                          + (said + ". " if rows else "no intake has said yet. ")
                          + (f"{before:,.2f} WST in {n_before} intake(s) was recorded before intakes said where "
                             f"their value entered, and is not attributed. " if n_before else "")
                          + "Every distributed figure on these books - the owner's share, charity, the fund, the "
                            "reserves - is a share of this revenue, so its value entered as the revenue did. "
                            "Virtual WST only.")}

    def _cycles_posted(self) -> Dict[str, Any]:
        """Cycles as the LEDGER records them: distinct cycle tokens on the intake entries a cycle writes,
        plus the untokened intake entries (a cycle whose governance produced no token still posts intake).
        Not a count of roster visits, and not a count of postings."""
        tokens, untokened = set(), 0
        for e in (self._data.get("entries") or []):
            if not isinstance(e, dict) or not str(e.get("memo", "")).startswith("cycle intake"):
                continue
            ref = e.get("ref")
            if ref:
                tokens.add(str(ref))
            else:
                untokened += 1
        return {
            "cycles_posted": len(tokens) + untokened,
            "cycles_posted_basis": ("counted on these books: one intake entry per metabolic cycle "
                                    f"({len(tokens)} carrying a distinct cycle token, {untokened} without one). "
                                    "Cycles run before intake entries carried a token are not distinguishable "
                                    "and are counted once each."),
        }
