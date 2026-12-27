"""FINANCE IMPORT AS RECORDS, NEVER MONEY (W3113, BM-12; P16.15; merged round G30).

A business's finance history arrives as RECORDS of its past, kept under the mandate's own zones
(data/migrations/<mandate_id>/finance/finance.json), never as money and never as WST:
  * A CHART OF ACCOUNTS MAP: each source account code maps to one declared Workstation account kind (ACCOUNT_KINDS);
    a journal line on a code the map does not hold is an exception naming every such code (Unmapped), never a guess.
  * JOURNALS {journal_ref, date, lines [{account, debit_minor, credit_minor, currency, source_ref}], source_ref}:
    amounts in INTEGER MINOR UNITS ONLY (pence for GBP, cents for USD, yen for JPY: spec.MINOR_UNITS). A float, a
    boolean, a fraction of a minor unit or a text that does not read exactly is refused (minor, minor_of_text: an
    amount is read from text through Decimal, never a float, and a figure with more places than the currency has is
    refused, never rounded). Every journal balances per currency, exactly.
  * CURRENCIES ARE KEPT, NEVER CONVERTED: a line keeps its own currency; FX rates are imported as records only
    (fx_rates), never applied; nothing here multiplies an amount by a rate. WST is refused as a currency: it is the
    platform's virtual unit and no imported record is WST.
  * THE TRIAL BALANCE AT THE CUT-OFF MUST EQUAL ZERO PER CURRENCY, EXACTLY; otherwise the import stops with an
    exception (Unbalanced) listing the accounts and the difference. NO PLUG, SUSPENSE OR ROUNDING LINE IS EVER MADE:
    a line whose kind is one (PLUG_KINDS) is refused, and so is any line not traceable to a source_ref (its own, or
    its journal's; and with records from an upload, a reference the mandate's staging holds past quarantine).
  * MODES: opening balances at a cut-off plus the archive as historical records (the default), full history,
    federated (a reference to the source's own report; nothing copied) and progressive (batches appended to one
    import, each checked, the whole trial balance checked again at each batch).
  * UNTRUSTED FILES: a finance export is a customer's upload, screened by G16's screens, landed in quarantine and
    read into raw only when the screens passed it or a person released it (staging.py); journals_from_upload reads
    the raw zone's records of one upload and refuses an upload still in quarantine. A text cell that a spreadsheet
    could read as a formula is kept as text, flagged, and neutralised on every CSV written here (export_csv).

NEVER economy/ledger.py, NEVER WST: no module under migration/ imports agentic_core.economy or the people pay run
(a static guard over every module of the folder), and the ledger's one posting function refuses any posting whose
source is a migration's (economy/ledger.py posting_refusal: the runtime guard). The real-money switch is never read
here, as permission or otherwise. Every finance view says NOT_REVIEWED until a person records a professional's
review (reconcile.py). Only the mandate's representative (a person) imports; a reader reaches the records as the
crosswalk's reach allows (the representative, or an administrator under a current grant). Nothing here pays,
files, submits, instructs a bank or calls the network; nothing here deletes, except the erasure rows of the one
erasure journal (erase_hook)."""
from __future__ import annotations

import datetime
import re
import uuid
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, Iterable, List, Optional, Tuple

from agentic_core.migration import mandate as M

API = "finance/1"
ACCOUNT_KINDS = ("asset", "liability", "equity", "income", "expense")
MODES = ("opening_balances", "full_history", "federated", "progressive")
DEFAULT_MODE = "opening_balances"
PLUG_KINDS = ("plug", "suspense", "rounding", "round", "balancing", "balancing_figure", "adjustment_to_balance",
              "difference", "made_up", "generated")
NOT_REVIEWED = "not reviewed by a professional"
NO_CONVERSION = "currencies are kept as imported and never converted; FX rates are records only, never applied"
NOT_MONEY = ("imported finance records are records of the business's past: never money, never WST, never posted to "
             "a ledger, and nothing here pays, files or instructs a bank")
CURRENCY = re.compile(r"^[A-Z]{3}$")
REFUSED_CURRENCIES = ("WST",)
TEXT_MOST = 200
CODE_MOST = 64
ACCOUNTS_MOST = 5_000
JOURNALS_MOST = 50_000
LINES_MOST = 200_000
FX_MOST = 10_000
MINOR_DIGITS_MOST = 18
IMPORTS_MOST = 200
ERASED = "(erased)"


def minor_units() -> Dict[str, int]:
    from agentic_core.migration.spec import MINOR_UNITS
    return dict(MINOR_UNITS)


class Refused(ValueError):
    def __init__(self, why: str, status: int = 422):
        super().__init__(why)
        self.status = status


class Unmapped(Refused):
    """A journal line on an account code the chart-of-accounts map does not hold: an exception naming every code."""

    def __init__(self, codes: Iterable[str]):
        self.codes = sorted({str(c) for c in codes})
        super().__init__("unmapped account code(s), each an exception for a person, never a guess: "
                         + ", ".join(c[:CODE_MOST] for c in self.codes[:50]))


class Unbalanced(Refused):
    """A journal or a trial balance that does not equal zero per currency: the import stops here, listing the accounts
    and the difference; no plug, suspense or rounding line is made to close it."""

    def __init__(self, where: str, differences: Dict[str, int], accounts: Dict[str, List[str]]):
        self.where, self.differences, self.accounts = where, dict(differences), {k: list(v) for k, v in accounts.items()}
        said = "; ".join(f"{cur} differs by {d} minor unit(s) across {', '.join(accounts.get(cur, [])[:20]) or 'no account'}"
                         for cur, d in sorted(differences.items()))
        super().__init__(f"{where} does not balance to zero exactly ({said}); the import stops here, and no plug, "
                         f"suspense or rounding line is made")


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ── exact amounts ─────────────────────────────────────────────────────────────────────────────────────────────────

def minor(v: Any, field: str = "amount") -> int:
    """An amount in integer minor units, exactly: an int (never a bool), an integral Decimal, or a text of digits with
    an optional sign. A float is refused (it cannot hold money exactly), and so is anything that does not read."""
    if isinstance(v, bool):
        raise Refused(f"{field}: a true or false is not an amount")
    if isinstance(v, float):
        raise Refused(f"{field}: a binary float is refused; amounts are integer minor units")
    if isinstance(v, int):
        out = v
    elif isinstance(v, Decimal):
        if not v.is_finite() or v != v.to_integral_value():
            raise Refused(f"{field}: not a whole number of minor units")
        out = int(v)
    elif isinstance(v, str) and re.fullmatch(r"[+-]?\d{1,%d}" % MINOR_DIGITS_MOST, v.strip()):
        out = int(v.strip())
    else:
        raise Refused(f"{field}: not an exact whole number of minor units")
    if len(str(abs(out))) > MINOR_DIGITS_MOST:
        raise Refused(f"{field}: larger than this import holds")
    return out


_MAJOR = re.compile(r"^(?P<neg>-)?(?P<int>\d{1,3}(?:,\d{3})+|\d+)(?:\.(?P<frac>\d+))?$")
_SYMBOLS = ("£", "$", "€", "¥", "US$", "A$", "C$", "NZ$")


def minor_of_text(cell: Any, currency: str, *, field: str = "amount") -> int:
    """A money cell written in major units (1,234.56; -12.30; (12.30); with a currency symbol or code beside it) as
    integer minor units of `currency`, through Decimal: never a float. More decimal places than the currency has is
    refused, never rounded. An empty cell is nought."""
    if isinstance(cell, float):
        raise Refused(f"{field}: a binary float is refused; amounts are read from their text")
    if isinstance(cell, int) and not isinstance(cell, bool):
        cell = str(cell)
    if not isinstance(cell, str):
        raise Refused(f"{field}: not a money cell")
    exp = minor_units().get(currency)
    if exp is None:
        raise Refused(f"{field}: the currency {currency[:8]!r} is not one whose minor unit this import knows")
    s = cell.replace(" ", " ").replace("−", "-").strip()
    if not s:
        return 0
    neg = False
    if s.startswith("(") and s.endswith(")"):
        neg, s = True, s[1:-1].strip()
    if s.upper().endswith(" " + currency):
        s = s[: -len(currency) - 1].strip()
    if s.upper().startswith(currency + " "):
        s = s[len(currency) + 1:].strip()
    sign = ""
    if s[:1] in "+-":
        sign, s = s[:1], s[1:].strip()
    for sym in sorted(_SYMBOLS, key=len, reverse=True):
        if s.startswith(sym):
            s = s[len(sym):].strip()
            break
    if s[:1] in "+-" and not sign:
        sign, s = s[:1], s[1:].strip()
    m = _MAJOR.match(s)
    if not m or (neg and sign):
        raise Refused(f"{field}: '{cell[:24]}' is not an amount this import reads exactly")
    frac = m.group("frac") or ""
    if len(frac) > exp:
        raise Refused(f"{field}: '{cell[:24]}' has more decimal places than {currency} has; it is refused, not rounded")
    try:
        d = Decimal(m.group("int").replace(",", "") + ("." + frac if frac else ""))
    except InvalidOperation:
        raise Refused(f"{field}: '{cell[:24]}' is not an exact amount") from None
    value = int(d.scaleb(exp))
    if neg or sign == "-":
        value = -value
    return minor(value, field)


def currency_of(v: Any, field: str = "currency") -> str:
    if not isinstance(v, str) or not CURRENCY.fullmatch(v.strip().upper()):
        raise Refused(f"{field}: a three-letter currency code is needed")
    c = v.strip().upper()
    if c in REFUSED_CURRENCIES:
        raise Refused(f"{field}: WST is the platform's virtual unit; no imported finance record is WST")
    if c not in minor_units():
        raise Refused(f"{field}: {c} is not a currency whose minor unit this import knows")
    return c


def _date(v: Any, field: str) -> str:
    try:
        if isinstance(v, str) and len(v) == 10 and datetime.date.fromisoformat(v).isoformat() == v:
            return v
    except ValueError:
        pass
    raise Refused(f"{field}: a date written year-month-day is needed")


def _text(v: Any, field: str, most: int = TEXT_MOST, need: bool = True) -> str:
    if v is None and not need:
        return ""
    if not isinstance(v, str) or (need and not v.strip()):
        raise Refused(f"{field}: text is needed")
    if "�" in v or "\x00" in v:
        raise Refused(f"{field}: holds characters that are not text")
    return v.strip()[:most]


def _code(v: Any, field: str) -> str:
    """review 1 of G30 - an account code, whole: one longer than CODE_MOST is refused, never cut short (two codes cut to
    one prefix were one account, the second's kind written over the first's and both accounts' lines added together)."""
    c = _text(v, field, CODE_MOST + 1)
    if len(c) > CODE_MOST:
        raise Refused(f"{field}: {c[:40]!r}... is longer than {CODE_MOST} characters; it is refused, not cut short")
    return c


# ── the chart of accounts map ────────────────────────────────────────────────────────────────────────────────────

def check_chart(chart: Any) -> Dict[str, str]:
    """{source code: declared Workstation account kind}; every kind one of ACCOUNT_KINDS."""
    if not isinstance(chart, dict) or not chart:
        raise Refused("a chart of accounts map is {source code: account kind}, and is needed")
    if len(chart) > ACCOUNTS_MOST:
        raise Refused(f"a chart of accounts map holds at most {ACCOUNTS_MOST} codes")
    out = {}
    for code, kind in chart.items():
        c = _code(code, "account code")
        if kind not in ACCOUNT_KINDS:
            raise Refused(f"account {c[:40]!r}: its kind is one of {', '.join(ACCOUNT_KINDS)}")
        out[c] = kind
    return out


# ── journals ─────────────────────────────────────────────────────────────────────────────────────────────────────

def _line(ln: Any, chart: Dict[str, str], jref: str, unmapped: set) -> Dict[str, Any]:
    if not isinstance(ln, dict):
        raise Refused(f"journal {jref[:40]}: a line is an object")
    kind = str(ln.get("kind") or ln.get("line_kind") or "").strip().lower().replace(" ", "_").replace("-", "_")
    if kind in PLUG_KINDS or ln.get("generated") or ln.get("made_by"):
        raise Refused(f"journal {jref[:40]}: a {kind or 'generated'} line is refused; no plug, suspense or rounding "
                      f"line is ever made or taken")
    ref = ln.get("source_ref", jref)
    if not isinstance(ref, str) or not ref.strip():
        raise Refused(f"journal {jref[:40]}: a line not traceable to a source_ref is refused")
    #  review 1 of G30 - a reference under the journal's, or one the journal's is under, at a ':' boundary: a bare prefix
    #  ("J1" in journal "J10") names another journal and is refused
    if ref != jref and not ref.startswith(jref + ":") and not jref.startswith(ref + ":"):
        raise Refused(f"journal {jref[:40]}: a line's source_ref names another journal; each line is traceable to "
                      f"its own journal's source")
    acct = _code(ln.get("account"), "account")
    if acct not in chart:
        unmapped.add(acct)
    dr, cr = minor(ln.get("debit_minor", 0), "debit_minor"), minor(ln.get("credit_minor", 0), "credit_minor")
    if dr < 0 or cr < 0:
        raise Refused(f"journal {jref[:40]}: a debit or a credit below nought; a line is a debit or a credit")
    if (dr == 0) == (cr == 0):
        raise Refused(f"journal {jref[:40]}: each line is a debit or a credit, not both and not neither")
    out = {"account": acct, "kind": chart.get(acct), "debit_minor": dr, "credit_minor": cr,
           "currency": currency_of(ln.get("currency")), "source_ref": ref.strip()[:TEXT_MOST]}
    memo = ln.get("memo") if ln.get("memo") is not None else ln.get("description")
    if isinstance(memo, str) and memo.strip():
        out["memo"] = memo.strip()[:TEXT_MOST]
        from agentic_core.migration.screens import formula_like
        if formula_like(out["memo"]):
            out["formula_like"] = True
    return out


def balance_by_currency(lines: Iterable[Dict[str, Any]]) -> Dict[str, int]:
    """Debits less credits per currency, in integer minor units (zero when balanced)."""
    out: Dict[str, int] = {}
    for ln in lines:
        out[ln["currency"]] = out.get(ln["currency"], 0) + ln["debit_minor"] - ln["credit_minor"]
    return out


def check_journal(j: Any, chart: Dict[str, str], unmapped: Optional[set] = None) -> Dict[str, Any]:
    """One journal, checked: dated, traceable, every line exact, balanced per currency."""
    if not isinstance(j, dict):
        raise Refused("a journal is an object")
    jref = _text(j.get("source_ref") or j.get("journal_ref"), "journal source_ref")
    lines_in = j.get("lines")
    if not isinstance(lines_in, list) or len(lines_in) < 2:
        raise Refused(f"journal {jref[:40]}: a journal holds two lines or more")
    own = set() if unmapped is None else unmapped
    lines = [_line(ln, chart, jref, own) for ln in lines_in]
    if unmapped is None and own:
        raise Unmapped(own)
    diff = {c: d for c, d in balance_by_currency(lines).items() if d != 0}
    if diff:
        raise Unbalanced(f"journal {jref[:40]}", diff,
                         {c: sorted({ln["account"] for ln in lines if ln["currency"] == c}) for c in diff})
    return {"source_ref": jref, "journal_ref": str(j.get("journal_ref") or jref)[:TEXT_MOST],
            "date": _date(j.get("date"), f"journal {jref[:40]} date"), "lines": lines}


def trial_balance(journals: Iterable[Dict[str, Any]], cut_off: Optional[str] = None) -> Dict[str, Dict[str, int]]:
    """{currency: {account: net minor units (debit positive)}} of the journals dated on or before the cut-off."""
    tb: Dict[str, Dict[str, int]] = {}
    for j in journals:
        if cut_off is not None and j["date"] > cut_off:
            continue
        for ln in j["lines"]:
            acc = tb.setdefault(ln["currency"], {})
            acc[ln["account"]] = acc.get(ln["account"], 0) + ln["debit_minor"] - ln["credit_minor"]
    return tb


def check_trial_balance(tb: Dict[str, Dict[str, int]], where: str = "the trial balance at the cut-off") -> None:
    """Zero per currency, exactly; otherwise Unbalanced listing the accounts with a balance in that currency."""
    diff = {c: sum(a.values()) for c, a in tb.items() if sum(a.values()) != 0}
    if diff:
        raise Unbalanced(where, diff, {c: sorted(k for k, v in tb[c].items() if v != 0) for c in diff})


def opening_journal(rows: Any, cut_off: str, source_ref: str) -> Dict[str, Any]:
    """Opening balances (a trial balance report's rows {account, debit_minor, credit_minor, currency, source_ref}) as
    one journal at the cut-off; each row keeps its own source_ref."""
    if not isinstance(rows, list) or not rows:
        raise Refused("opening balances are a list of the trial balance's rows")
    lines = []
    for r in rows:
        if not isinstance(r, dict):
            raise Refused("an opening balance row is an object")
        ln = dict(r)
        ln.setdefault("source_ref", source_ref)
        if ln["source_ref"] != source_ref and not str(ln["source_ref"]).startswith(source_ref + ":"):
            ln["source_ref"] = f"{source_ref}:{ln['source_ref']}"
        lines.append(ln)
    return {"source_ref": source_ref, "journal_ref": source_ref, "date": cut_off, "lines": lines}


def check_fx(rates: Any) -> List[Dict[str, Any]]:
    """FX rates as records only: {from, to, rate (an exact decimal text), on, source_ref}; never applied here."""
    if rates is None:
        return []
    if not isinstance(rates, list) or len(rates) > FX_MOST:
        raise Refused(f"FX rates are a list of at most {FX_MOST} records")
    out = []
    for r in rates:
        if not isinstance(r, dict):
            raise Refused("an FX rate is a record")
        rate = r.get("rate")
        if isinstance(rate, float) or not isinstance(rate, str):
            raise Refused("an FX rate is kept as its exact text; a float is refused")
        try:
            d = Decimal(rate.strip())
        except InvalidOperation:
            raise Refused("an FX rate's text is not an exact decimal") from None
        if not d.is_finite() or d <= 0:
            raise Refused("an FX rate is a positive, finite decimal")
        out.append({"from": currency_of(r.get("from"), "from"), "to": currency_of(r.get("to"), "to"),
                    "rate": rate.strip(), "on": _date(r.get("on"), "rate date"),
                    "source_ref": _text(r.get("source_ref"), "rate source_ref"), "applied": False})
    return out


# ── the store ────────────────────────────────────────────────────────────────────────────────────────────────────

def _path(mandate_id: str):
    return M.zone_path(mandate_id, "finance", "finance.json")


def _new() -> Dict[str, Any]:
    return {"api": API, "imports": {}, "erasures": []}


def _read(mandate_id: str) -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    return read_json_strict(_path(mandate_id), _new, expect=dict)


def _write(mandate_id: str, doc: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    p = _path(mandate_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(p, doc)


def _lock(mandate_id: str):
    from agentic_core.config import store_lock
    return store_lock(_path(mandate_id))


def representative(mandate_id: Any, by: Any, op: str = "import") -> Dict[str, Any]:
    """The person making a finance act: the mandate's current representative (anyone else meets the unknown id's
    404), a person (a machine or a loop principal 403), on a mandate that names the operation now (403)."""
    from agentic_core.auth import owner_ids
    from agentic_core.auth.core import auth_enabled
    from agentic_core.migration.spec import person_refusal
    if not M.valid_id(mandate_id):
        raise Refused("no such mandate", 404)
    try:
        rec = M.current(mandate_id)
    except M.VersionRewritten:
        raise Refused("no such mandate", 404) from None
    if rec is None or not M.is_representative(by, rec):
        raise Refused("no such mandate", 404)
    why = person_refusal(by)
    if why:
        raise Refused(why, 403)
    chk = M.check(mandate_id, op)
    if not chk["allowed"]:
        raise Refused(f"the mandate does not allow this now: {chk['why']}", 403)
    return {"account_id": owner_ids.account_id_of(by) if auth_enabled() else None,
            "signin": "on" if auth_enabled() else "off"}


def staged_ref(line_ref: str) -> Optional[str]:
    """The staging record a line's source_ref ends with (an upload's record: up-<16 hex>:...), or None."""
    at = str(line_ref).rfind("up-")
    return str(line_ref)[at:] if at >= 0 else None


def _traceable(mandate_id: str, journals: Iterable[Dict[str, Any]]) -> None:
    """With records from an upload: every line's source_ref ends with a record the mandate's staging holds past
    quarantine (screened, or released by a person). A line traceable to no such record is refused."""
    from agentic_core.migration import staging as ST
    seen: Dict[str, Optional[str]] = {}
    for j in journals:
        for ln in j["lines"]:
            r = staged_ref(ln["source_ref"])
            if r is not None and r not in seen:
                seen[r] = ST.zone_of(mandate_id, r)
            if r is None or seen[r] in (None, "quarantine"):
                raise Refused(f"source_ref {str(ln['source_ref'])[:60]!r} is not traceable to a record this mandate's "
                              f"staging holds past quarantine; such a line is refused")


def import_records(mandate_id: str, *, chart: Any, by: Any, mode: str = DEFAULT_MODE, cut_off: Optional[str] = None,
                   journals: Any = (), opening: Any = None, fx_rates: Any = None, federated: Any = None,
                   continues: Optional[str] = None, from_staging: bool = True) -> Dict[str, Any]:
    """One finance import (or one progressive batch), checked whole before anything is kept; nothing is kept when any
    check fails. Returns the import's record."""
    who = representative(mandate_id, by)
    if mode not in MODES:
        raise Refused(f"the mode is one of {', '.join(MODES)}")
    fx = check_fx(fx_rates)
    if mode == "federated":
        if journals or opening:
            raise Refused("a federated import copies nothing: it keeps a reference to the source's own report")
        if not isinstance(federated, dict):
            raise Refused("a federated import names {source, report, read_on}")
        rec = {"import_id": "fin-" + uuid.uuid4().hex[:16], "mode": mode, "made_at": _now(), "by": who,
               "federated": {"source": _text(federated.get("source"), "source"),
                             "report": _text(federated.get("report"), "report"),
                             "read_on": _date(federated.get("read_on"), "read_on")},
               "journals": [], "historical": [], "fx_rates": fx, "copied": False, "review": NOT_REVIEWED,
               "said": NOT_MONEY}
        return _keep(mandate_id, rec, by)
    chart_m = check_chart(chart)
    if cut_off is not None:
        cut_off = _date(cut_off, "cut_off")
    jin = list(journals or [])
    if len(jin) > JOURNALS_MOST or sum(len(j.get("lines") or []) for j in jin if isinstance(j, dict)) > LINES_MOST:
        raise Refused(f"an import holds at most {JOURNALS_MOST:,} journals and {LINES_MOST:,} lines", 413)
    unmapped: set = set()
    checked = [check_journal(j, chart_m, unmapped) for j in jin]
    open_j = None
    if mode == "opening_balances":
        if cut_off is None or opening is None:
            raise Refused("opening balances need a cut-off and the trial balance's rows at it")
        oref = _text(opening.get("source_ref") if isinstance(opening, dict) else None, "opening balances source_ref")
        rows = opening.get("rows") if isinstance(opening, dict) else None
        open_j = check_journal(opening_journal(rows, cut_off, oref), chart_m, unmapped)
    if unmapped:
        raise Unmapped(unmapped)
    if from_staging:
        _traceable(mandate_id, checked + ([open_j] if open_j else []))
    if len(set(j["source_ref"] for j in checked)) != len(checked):
        raise Refused("two journals carry one source_ref; each journal is one record of the source")
    if mode == "opening_balances":
        check_trial_balance(trial_balance([open_j]), "the opening trial balance at the cut-off")
        rec = {"journals": [open_j], "historical": checked, "cut_off": cut_off}
    elif mode == "full_history":
        if not checked:
            raise Refused("a full history holds the journals")
        cut = cut_off or max(j["date"] for j in checked)
        check_trial_balance(trial_balance(checked, cut))
        rec = {"journals": checked, "historical": [], "cut_off": cut}
    else:                                                # progressive
        doc = _read(mandate_id)
        prior = doc["imports"].get(continues) if continues else None
        if continues and (not isinstance(prior, dict) or prior.get("mode") != "progressive"):
            raise Refused("a progressive batch continues a progressive import of this mandate", 404)
        before = list(prior["journals"]) if prior else []
        held = {j["source_ref"] for j in before}
        if held & {j["source_ref"] for j in checked}:
            raise Refused("a batch holds a journal the import holds already; each is imported once")
        cut = cut_off or max([j["date"] for j in before + checked] or ["9999-12-31"])
        check_trial_balance(trial_balance(before + checked, cut), "the progressive import's trial balance")
        if prior:
            return _extend(mandate_id, continues, checked, fx, who, cut, by)
        rec = {"journals": checked, "historical": [], "cut_off": cut, "batches": 1}
    rec.update({"import_id": "fin-" + uuid.uuid4().hex[:16], "mode": mode, "made_at": _now(), "by": who,
                "chart": chart_m, "fx_rates": fx, "currencies": sorted({ln["currency"] for j in rec["journals"]
                                                                        for ln in j["lines"]}),
                "trial_balance": trial_balance(rec["journals"], rec.get("cut_off")), "converted": False,
                "conversion": NO_CONVERSION, "review": NOT_REVIEWED, "said": NOT_MONEY, "erased": []})
    return _keep(mandate_id, rec, by)


def _keep(mandate_id: str, rec: Dict[str, Any], by: Any) -> Dict[str, Any]:
    with M.acting(mandate_id, Refused, lambda: representative(mandate_id, by), by), _lock(mandate_id):       # G193 (FU-3580)
        doc = _read(mandate_id)
        if len(doc["imports"]) >= IMPORTS_MOST:
            raise Refused(f"a mandate keeps at most {IMPORTS_MOST} finance imports", 409)
        doc["imports"][rec["import_id"]] = rec
        _write(mandate_id, doc)
    return rec


def _extend(mandate_id: str, import_id: str, batch: List[Dict[str, Any]], fx: List[Dict[str, Any]], who: Dict[str, Any],
            cut: str, by: Any) -> Dict[str, Any]:
    with M.acting(mandate_id, Refused, lambda: representative(mandate_id, by), by), _lock(mandate_id):
        doc = _read(mandate_id)
        rec = doc["imports"][import_id]
        held = {j["source_ref"] for j in rec["journals"]}
        if held & {j["source_ref"] for j in batch}:
            raise Refused("a batch holds a journal the import holds already; each is imported once", 409)
        journals = rec["journals"] + batch
        check_trial_balance(trial_balance(journals, cut), "the progressive import's trial balance")
        rec["journals"] = journals
        rec["fx_rates"] = list(rec.get("fx_rates") or []) + fx
        rec["cut_off"] = cut
        rec["batches"] = int(rec.get("batches") or 1) + 1
        rec["trial_balance"] = trial_balance(journals, cut)
        rec["currencies"] = sorted({ln["currency"] for j in journals for ln in j["lines"]})
        rec.setdefault("batch_log", []).append({"at": _now(), "by": who, "journals": len(batch)})
        doc["imports"][import_id] = rec
        _write(mandate_id, doc)
    return rec


def imports(mandate_id: str, user: Any) -> List[Dict[str, Any]]:
    """Every finance import of the mandate, each saying it is not reviewed by a professional until a person records
    a review (reconcile.py); reached as the crosswalk's reach allows."""
    from agentic_core.migration import crosswalk as XW
    from agentic_core.migration import reconcile as RC
    XW.reach(mandate_id, user, "read", kind="migration_finance")
    out = []
    for rec in _read(mandate_id)["imports"].values():
        out.append(dict(rec, review=RC.review_state(mandate_id, rec["import_id"])))
    return out


def get(mandate_id: str, import_id: str) -> Dict[str, Any]:
    rec = _read(mandate_id)["imports"].get(import_id)
    if not isinstance(rec, dict):
        raise Refused("no such finance import", 404)
    return rec


def export_csv(mandate_id: str, import_id: str, user: Any) -> str:
    """The import's journal lines as CSV, every cell neutralised by its column's declared type (G16's screens): a
    memo a spreadsheet could read as a formula is written with an apostrophe before it."""
    from agentic_core.migration import crosswalk as XW
    from agentic_core.migration import screens as SC
    XW.reach(mandate_id, user, "read", kind="migration_finance")
    rec = get(mandate_id, import_id)
    rows = [(j["date"], j["journal_ref"], ln["account"], ln["debit_minor"], ln["credit_minor"], ln["currency"],
             ln.get("memo", ""), ln["source_ref"]) for j in rec["journals"] + rec.get("historical", [])
            for ln in j["lines"]]
    return SC.export_csv(("date", "journal", "account", "debit_minor", "credit_minor", "currency", "memo", "source_ref"),
                         rows, ("text", "text", "text", "integer", "integer", "text", "text", "text"))


# ── reading a finance export from the raw zone (G16's screens first) ─────────────────────────────────────────────

def _cell(values: Dict[str, Any], names: Tuple[str, ...]) -> Optional[str]:
    from agentic_core.statement_text import head
    heads = {head(str(k)): k for k in values}
    for n in names:
        if n in heads:
            v = values[heads[n]]
            return "" if v is None else str(v)
    return None


def raw_rows(mandate_id: str, item_id: str) -> List[Dict[str, Any]]:
    """The raw zone's records of one upload, in the file's order. An upload still in quarantine (held by the screens
    and not released by a person) is refused: it is not read."""
    from agentic_core.migration import staging as ST
    it = ST.item_view(mandate_id, item_id)
    if not it:
        raise Refused("no such upload", 404)
    if it.get("zone") != "raw" or it.get("erased"):
        raise Refused("this upload is held in quarantine (or erased): it is read only once the screens passed it or a "
                      "person released it", 409)
    rows = [r for r in ST.zone_records(mandate_id, "raw") if str(r.get("source_ref", "")).startswith(item_id + ":")]

    def order(r: Dict[str, Any]) -> Tuple[str, int]:
        a, _, b = str(r["source_ref"]).rpartition(":")
        return (a, int(b) if b.isdigit() else 0)
    return sorted(rows, key=order)


def journals_from_upload(mandate_id: str, item_id: str, profile: str, currency: str) -> List[Dict[str, Any]]:
    """A product's journal report (PROFILES[profile]["journal"]) read from one upload's raw records into journals:
    each line keeps its row's source_ref; amounts read exactly in `currency` (the source's base currency, as stated,
    when the report carries no currency column)."""
    prof = profile_of(profile, "journal")
    cur = currency_of(currency)
    out: Dict[str, Dict[str, Any]] = {}
    for r in raw_rows(mandate_id, item_id):
        v = r.get("values") or {}
        ref = str(r["source_ref"])
        jno = _cell(v, prof["journal"])
        if not jno:
            raise Refused(f"row {ref}: no journal number under the profile's columns")
        row_cur = _cell(v, prof.get("currency", ())) or cur
        dr = minor_of_text(_cell(v, prof["debit"]) or "", row_cur.upper(), field=f"row {ref} debit")
        cr = minor_of_text(_cell(v, prof["credit"]) or "", row_cur.upper(), field=f"row {ref} credit")
        jkey = f"{item_id}:journal:{jno}"
        j = out.setdefault(jkey, {"source_ref": jkey, "journal_ref": jno,
                                  "date": iso_of(_cell(v, prof["date"]) or "", ref), "lines": []})
        j["lines"].append({"account": _cell(v, prof["account"]) or "", "debit_minor": dr, "credit_minor": cr,
                           "currency": row_cur.upper(), "source_ref": f"{jkey}:{ref}",
                           "memo": _cell(v, prof.get("memo", ())) or ""})
    return list(out.values())


def trial_balance_from_upload(mandate_id: str, item_id: str, profile: str, currency: str) -> Dict[str, Any]:
    """A product's trial balance report read from one upload's raw records: {source_ref, rows}, each row's amounts
    exact in `currency`; a totals row is refused as a line (it is the report's own total, compared, never kept)."""
    prof = profile_of(profile, "trial_balance")
    cur = currency_of(currency)
    rows, total = [], None
    for r in raw_rows(mandate_id, item_id):
        v = r.get("values") or {}
        ref = str(r["source_ref"])
        acct = (_cell(v, prof["account"]) or "").strip()
        dr = minor_of_text(_cell(v, prof["debit"]) or "", cur, field=f"row {ref} debit")
        cr = minor_of_text(_cell(v, prof["credit"]) or "", cur, field=f"row {ref} credit")
        if acct.lower() in ("total", "totals", "grand total") or (_cell(v, prof.get("name", ())) or "").strip().lower() in ("total", "totals"):
            total = {"debit_minor": dr, "credit_minor": cr, "source_ref": ref}
            continue
        if not acct:
            continue
        line = {"account": acct, "currency": cur, "source_ref": f"{item_id}:tb:{ref}"}
        if dr - cr > 0:
            line.update(debit_minor=dr - cr, credit_minor=0)
        elif cr - dr > 0:
            line.update(debit_minor=0, credit_minor=cr - dr)
        else:
            continue
        rows.append(line)
    return {"source_ref": f"{item_id}:tb", "rows": rows, "report_total": total}


_DATE_FORMS = ("%Y-%m-%d", "%d/%m/%Y", "%d %b %Y", "%d-%b-%Y", "%d %B %Y", "%d.%m.%Y")


def iso_of(cell: str, ref: str = "") -> str:
    """A report's date as year-month-day (day first, never month first: a US-ordered report states its profile)."""
    s = (cell or "").strip()
    for f in _DATE_FORMS:
        try:
            return datetime.datetime.strptime(s, f).date().isoformat()
        except ValueError:
            continue
    raise Refused(f"row {ref}: the date '{s[:24]}' is not one this import reads")


#  THE PROFILES (BM-13, W3114): the column names of Xero's, QuickBooks Online's and Sage's CSV exports of each report,
#  as head() makes them comparable. Shaped after each product's report as recalled and exercised only on synthetic
#  fixtures (integration_tests/fixtures/migration/finance/); NOT verified against the products' current exports, which
#  the Owner's sitting checks before a real customer's file (P16.26). A profile is a reading of headers only: nothing
#  here connects to a product.
PROFILES: Dict[str, Dict[str, Dict[str, Tuple[str, ...]]]] = {
    "xero": {
        "trial_balance": {"account": ("account code", "code"), "name": ("account",), "debit": ("debit",),
                          "credit": ("credit",)},
        "journal": {"date": ("date",), "journal": ("journal number", "journal no"), "account": ("account code",),
                    "debit": ("debit",), "credit": ("credit",), "memo": ("description",)},
        "aged": {"party": ("contact",), "current": ("current",), "1_30": ("1 month", "1 30 days", "< 1 month"),
                 "31_60": ("2 months", "31 60 days"), "61_90": ("3 months", "61 90 days"),
                 "over_90": ("older", "over 90 days", "4 months and older"), "total": ("total",)},
    },
    "qbo": {
        "trial_balance": {"account": ("account",), "debit": ("debit",), "credit": ("credit",)},
        "journal": {"date": ("date",), "journal": ("num", "no", "journal no"), "account": ("account",),
                    "debit": ("debit",), "credit": ("credit",), "memo": ("memo description", "memo", "description")},
        "aged": {"party": ("customer", "vendor", "name"), "current": ("current",), "1_30": ("1 30",),
                 "31_60": ("31 60",), "61_90": ("61 90",), "over_90": ("91 and over", "over 90"),
                 "total": ("total",)},
    },
    "sage": {
        "trial_balance": {"account": ("n c", "nominal code", "account reference"), "name": ("name",),
                          "debit": ("debit",), "credit": ("credit",)},
        "journal": {"date": ("date",), "journal": ("tran no", "transaction no", "no"),
                    "account": ("n c", "nominal code"), "debit": ("debit",), "credit": ("credit",),
                    "memo": ("details", "description")},
        "aged": {"party": ("a c", "account", "name"), "current": ("current",), "1_30": ("period 1", "30 days"),
                 "31_60": ("period 2", "60 days"), "61_90": ("period 3", "90 days"),
                 "over_90": ("older", "period 4"), "total": ("balance", "total")},
    },
}
PROFILES_SAID = ("each profile is a reading of a product's CSV export headers, exercised on synthetic fixtures only and "
                 "not verified against the product's current export")


def profile_of(profile: str, report: str) -> Dict[str, Tuple[str, ...]]:
    p = PROFILES.get(profile, {}).get(report)
    if p is None:
        raise Refused(f"no profile {str(profile)[:20]!r} for the {str(report)[:20]} report "
                      f"(profiles: {', '.join(sorted(PROFILES))})")
    return p


# ── erasure: a row of the one erasure journal's table ────────────────────────────────────────────────────────────

def _theirs(refs: Iterable[Any]):
    """Whether a kept reference is one of these source references, or is under one of them."""
    refs = [str(r) for r in refs]

    def theirs(ref: Any) -> bool:
        s = str(ref or "")
        return any(s == r or s.endswith(":" + r) or (":" + r + ":") in s or s.startswith(r + ":") for r in refs)
    return theirs


def erase_hook(mandate_id: str, source_refs: Optional[List[str]], who: Dict[str, Any], reason: str) -> int:
    """The whole mandate's erasure (source_refs None): its finance folder's records removed, and their count. One
    subject's: every line, statement line and match proposal whose source_ref is one of theirs (or is under one of
    theirs) has its memo and description given the erased marker, and the import keeps its amounts (the books still
    balance); journalled by erase_person.erase_subject."""
    import shutil
    if not M.valid_id(mandate_id):
        return 0
    folder = M.zone_path(mandate_id, "finance")
    if source_refs is None:
        n = sum(1 for p in folder.rglob("*") if p.is_file()) if folder.is_dir() else 0
        if folder.is_dir():
            shutil.rmtree(folder, ignore_errors=True)
        return n
    refs = [str(r) for r in source_refs]
    n = 0
    if _path(mandate_id).is_file():
        with _lock(mandate_id):
            doc = _read(mandate_id)
            n = tombstone_doc(doc, refs, reason)
            if n:
                _write(mandate_id, doc)
    from agentic_core.migration import reconcile as RC, staging as ST
    return n + RC.erase_subject_lines(mandate_id, _theirs(refs), ST.tombstone(who, reason))


def tombstone_doc(doc: Dict[str, Any], refs: Iterable[Any], reason: str) -> int:
    """One data subject's memos in a finance document in hand given the erased marker, and their count: the live
    store's (erase_hook), or a bundle's row a restore replays (G159, migration/restore.py)."""
    theirs = _theirs(refs)
    n = 0
    for rec in (doc.get("imports") or {}).values():
        for j in list(rec.get("journals") or []) + list(rec.get("historical") or []):
            for ln in j.get("lines") or []:
                if theirs(ln.get("source_ref")) and ln.get("memo") not in (None, ERASED):
                    ln["memo"] = ERASED
                    n += 1
    if n:
        doc.setdefault("erasures", []).append({"at": _now(), "extent": "subject", "count": n,
                                               "reason": str(reason)[:200]})
    return n
