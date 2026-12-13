"""THE BANK STATEMENT READER (W3114, BM-13; P16.16; merged round G30).

A business's bank statement, exported as CSV and uploaded as an UNTRUSTED file (G16's screens, quarantine and a
person's release before any reading: from_upload reads the raw zone only), read into a statement record:
  * COLUMNS FOUND BY THEIR NAMES with the sole-trader pack's own header-finding and pence reader, shared through
    agentic_core/statement_text.py (the pack's behaviour is byte-identical): a date, a description, an amount (or a
    paid-in and a paid-out column) and, unlike the pack, A BALANCE COLUMN and A CURRENCY (a column, or the one the
    representative states for the account).
  * AMOUNTS IN INTEGER MINOR UNITS, read as text, never through a float. One statement is one currency: a USD
    statement is read and reconciled in USD, never converted; a statement mixing currencies is refused. The reader
    reads currencies whose minor unit is a hundredth (the pence reader's), and says so when it meets another.
  * THE RUNNING BALANCE IS CHECKED LINE BY LINE: each settled line's balance must equal the one before plus its
    amount (less its fee), exactly; a statement whose running balance disagrees with its lines raises
    RunningBalanceDisagrees naming the row. A stated opening or closing balance row must agree as well.
  * PENDING AND FEE LINES ARE KEPT AS DISPOSITIONS, never refused and never dropped: a line not yet settled is kept
    with the disposition "pending" and is outside the running balance; a fee in a column of its own is kept as a
    line of its own with the disposition "fee".
  * DOMAIN ERRORS (StatementRefused), never an HTTP answer: the caller decides how a refusal is said.
  * A sort code and account number pair, or a UK IBAN, in a description is masked before it is kept; a description a
    spreadsheet could read as a formula is flagged (formula_like) and neutralised on any CSV the platform writes.

Nothing here connects to a bank, calls open banking or any network, pays, instructs or files anything; the
statement is a record of the business's past. Reconciling it to the imported journals is reconcile.bank()."""
from __future__ import annotations

import csv
import io
from typing import Any, Dict, List, Optional, Sequence

from agentic_core import statement_text as T

MAX_TEXT = 2_000_000
MAX_ROWS = 20_000
HEADER_SCAN = 15
OPENING_ROWS = ("opening balance", "balance brought forward", "brought forward", "balance b f", "b f",
                "start balance", "starting balance")
CLOSING_ROWS = ("closing balance", "balance carried forward", "carried forward", "balance c f", "c f", "end balance",
                "ending balance")
SYMBOLS = ("US$", "$", "€", "£")
DISPOSITIONS = ("settled", "pending", "fee", "opening_balance_row", "closing_balance_row")
SAID = ("a bank statement read as a record of the business's past: no bank is connected, nothing is paid or "
        "instructed, and every amount is read exactly, in the statement's own currency")


class StatementRefused(ValueError):
    """A statement this does not read whole, with the sentence that says why; nothing is kept."""


class RunningBalanceDisagrees(StatementRefused):
    """A line's stated balance is not the balance before it plus its amount (exactly)."""

    def __init__(self, row: Any, expected: int, found: int, currency: str):
        self.row, self.expected, self.found, self.currency = row, expected, found, currency
        super().__init__(f"row {row}: the stated balance {found} is not the running balance {expected} "
                         f"({currency} minor units; a difference of {found - expected}): the statement's running "
                         f"balance disagrees with its lines")


def _two_place(currency: str) -> None:
    from agentic_core.migration.finance import currency_of, minor_units
    try:
        c = currency_of(currency)
    except ValueError as e:
        raise StatementRefused(str(e)) from None
    if minor_units()[c] != 2:
        raise StatementRefused(f"{c}'s minor unit is not a hundredth, which this statement reader does not read")


def _money(cell: str, *, row: Any, what: str, currency: str) -> int:
    s = (cell or "").strip()
    for code in (currency, currency.lower()):
        if s.endswith(" " + code):
            s = s[: -len(code) - 1].strip()
        if s.startswith(code + " "):
            s = s[len(code) + 1:].strip()
    for sym in SYMBOLS[:-1]:                             # the pound sign is the pence reader's own
        s = s.replace("-" + sym, "-").replace("(" + sym, "(")
        if s.startswith(sym):
            s = s[len(sym):]
    try:
        return T.pence(s, row=row, what=what)
    except T.TextRefused:
        raise StatementRefused(f"row {row}'s {what} '{T.quote(cell)}' is not an amount this reads exactly") from None


def _columns(header: Sequence[str]) -> Optional[Dict[str, int]]:
    heads = [T.head(str(c)) for c in header]
    date, desc = T.pick(heads, T.DATE_HEADS), T.pick(heads, T.DESC_HEADS)
    amount, paid_in, paid_out = T.pick(heads, T.AMOUNT_HEADS), T.pick(heads, T.IN_HEADS), T.pick(heads, T.OUT_HEADS)
    balance = T.pick(heads, T.BALANCE_HEADS)
    if date is None or desc is None or balance is None:
        return None
    cols: Dict[str, int] = {"date": date, "description": desc, "balance": balance}
    if amount is not None and paid_in is None and paid_out is None:
        cols["amount"] = amount
    elif amount is None and paid_in is not None and paid_out is not None:
        cols.update(paid_in=paid_in, paid_out=paid_out)
    else:
        return None
    for k, names in (("currency", T.CURRENCY_HEADS), ("fee", T.FEE_HEADS), ("status", T.STATUS_HEADS)):
        i = next((i for i, h in enumerate(heads) if h in names and i not in cols.values()), None)
        if i is not None:
            cols[k] = i
    return cols


def _date(cell: str, row: Any) -> str:
    from agentic_core.migration.finance import Refused, iso_of
    try:
        return iso_of(cell, str(row))
    except Refused as e:
        raise StatementRefused(str(e)) from None


def read_rows(header: Sequence[str], rows: Sequence[Sequence[Any]], *, currency: Optional[str] = None,
              refs: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    """A statement from its header and rows (refs: each row's source_ref, in order). The statement record, or
    StatementRefused / RunningBalanceDisagrees."""
    cols = _columns(header)
    if cols is None:
        raise StatementRefused("no header names a date, a description, a balance and either an amount or a paid-in "
                               "and a paid-out column, so this is not read as a bank statement")
    if len(rows) > MAX_ROWS:
        raise StatementRefused(f"a statement holds at most {MAX_ROWS:,} rows")
    at = lambda r, k: (str(r[cols[k]]).strip() if k in cols and cols[k] < len(r) and r[cols[k]] is not None else "")  # noqa: E731
    stated = {at(r, "currency").upper() for r in rows if at(r, "currency")}
    if len(stated) > 1:
        raise StatementRefused(f"the statement holds lines in {', '.join(sorted(stated))}: one statement is one "
                               f"currency, read as it is and never converted")
    cur = (stated.pop() if stated else (currency or "").strip().upper())
    if not cur:
        raise StatementRefused("the statement names no currency and none was stated for the account")
    if currency and currency.strip().upper() != cur:
        raise StatementRefused(f"the statement's currency {cur} is not the account's stated {currency.upper()}")
    _two_place(cur)
    lines: List[Dict[str, Any]] = []
    running: Optional[int] = None
    opening: Optional[int] = None
    stated_open = stated_close = None
    for n, r in enumerate(rows, start=1):
        if not any(str(c or "").strip() for c in r):
            continue
        ref = refs[n - 1] if refs and n - 1 < len(refs) else f"row:{n}"
        desc_raw = at(r, "description")
        kind = T.head(desc_raw) or T.head(at(r, "date"))
        if kind in OPENING_ROWS or kind in CLOSING_ROWS:
            bal = _money(at(r, "balance") or at(r, "amount"), row=n, what="balance", currency=cur)
            if kind in OPENING_ROWS:
                stated_open = (n, bal)
            else:
                stated_close = (n, bal)
            lines.append({"row": n, "source_ref": ref, "disposition": "opening_balance_row" if kind in OPENING_ROWS
                          else "closing_balance_row", "balance_minor": bal})
            continue
        if "amount" in cols:
            amt = _money(at(r, "amount"), row=n, what="amount", currency=cur)
        else:
            p_in = _money(at(r, "paid_in"), row=n, what="paid in", currency=cur) if at(r, "paid_in") else 0
            p_out = _money(at(r, "paid_out"), row=n, what="paid out", currency=cur) if at(r, "paid_out") else 0
            if p_in and p_out:
                raise StatementRefused(f"row {n} has both a paid-in and a paid-out figure")
            amt = p_in - abs(p_out)
        desc = T.masked(desc_raw)[:300]
        from agentic_core.migration.screens import formula_like
        line = {"row": n, "source_ref": ref, "date": _date(at(r, "date"), n), "description": desc,
                "amount_minor": amt, "currency": cur}
        if formula_like(desc):
            line["formula_like"] = True
        status = T.head(at(r, "status"))
        if status in T.UNSETTLED:
            line.update(disposition="pending", balance_minor=None,
                        note="not settled: kept as a disposition, outside the running balance")
            lines.append(line)
            continue
        fee = _money(at(r, "fee"), row=n, what="fee", currency=cur) if at(r, "fee") else 0
        bal = _money(at(r, "balance"), row=n, what="balance", currency=cur)
        effect = amt - abs(fee)
        if running is None:
            opening = bal - effect
            running = opening
        expected = running + effect
        if expected != bal:
            raise RunningBalanceDisagrees(n, expected, bal, cur)
        running = bal
        line.update(disposition="settled", balance_minor=bal)
        lines.append(line)
        if fee:
            lines.append({"row": n, "source_ref": f"{ref}:fee", "date": line["date"], "description": f"fee on row {n}",
                          "amount_minor": -abs(fee), "currency": cur, "disposition": "fee",
                          "note": "a fee in a column of its own, kept as a line of its own"})
    if running is None:
        raise StatementRefused("the statement holds no settled line, so it has no running balance to read")
    if stated_open is not None and stated_open[1] != opening:
        raise RunningBalanceDisagrees(stated_open[0], opening, stated_open[1], cur)
    if stated_close is not None and stated_close[1] != running:
        raise RunningBalanceDisagrees(stated_close[0], running, stated_close[1], cur)
    settled = [ln for ln in lines if ln["disposition"] == "settled"]
    return {"currency": cur, "opening_minor": opening, "closing_minor": running,
            "first_date": min(ln["date"] for ln in settled), "last_date": max(ln["date"] for ln in settled),
            "lines": lines, "dispositions": {d: sum(1 for ln in lines if ln["disposition"] == d) for d in DISPOSITIONS},
            "converted": False, "said": SAID}


def read_statement(text: Any, *, currency: Optional[str] = None) -> Dict[str, Any]:
    """A statement from a CSV export's text: bounded, the header row found among the first rows by its names."""
    if not isinstance(text, str) or not text.strip():
        raise StatementRefused("the file is empty or not text")
    if len(text) > MAX_TEXT:
        raise StatementRefused(f"the file is longer than {MAX_TEXT:,} characters")
    if "�" in text or "\x00" in text:
        raise StatementRefused("the file holds characters that are not UTF-8 text")
    text = text.lstrip("﻿")
    for delim in (",", ";", "\t"):
        try:
            rows = list(csv.reader(io.StringIO(text), delimiter=delim))
        except csv.Error:
            continue
        for at, row in enumerate(rows[:HEADER_SCAN]):
            if _columns(row):
                return read_rows(row, rows[at + 1:], currency=currency)
    raise StatementRefused("no row near the top names a date, a description, a balance and an amount (or a paid-in "
                           "and a paid-out column), so this is not read as a bank statement")


def from_upload(mandate_id: str, item_id: str, *, currency: Optional[str] = None) -> Dict[str, Any]:
    """A statement from one upload's raw records (the screens passed it, or a person released it): each line keeps its
    record's source_ref. An upload in quarantine is refused, unread."""
    from agentic_core.migration import finance as F
    try:
        recs = F.raw_rows(mandate_id, item_id)
    except F.Refused as e:
        raise StatementRefused(str(e)) from None
    if not recs:
        raise StatementRefused("the upload holds no rows")
    header = list((recs[0].get("values") or {}).keys())
    rows = [[(r.get("values") or {}).get(h) for h in header] for r in recs]
    st = read_rows(header, rows, currency=currency, refs=[str(r["source_ref"]) for r in recs])
    st["item_id"] = item_id
    return st
