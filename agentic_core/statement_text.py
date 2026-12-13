"""THE STATEMENT TEXT HELPERS (merged round G30, BM-13 W3114; P16.16): header-finding and pence, read as text.

Extracted from agentic_core/api/sole_trader.py so that two readers share them: the sole-trader pack's bank export
reader (read_export, whose behaviour is byte-identical: it calls these and turns a refusal into its own HTTP answer
with the same words) and the migration's bank statement reader (agentic_core/migration/bank.py, which turns a refusal
into a domain error, never an HTTP one). Nothing here knows about HTTP, a route, a store or the network; nothing here
reads money through a float (an amount is read as text into integer minor units: pence for the pack).

What moved, unchanged in every character of its behaviour: the masking of a sort code and account number pair or a
UK IBAN (masked, quote), a header cell made comparable (head) and found among names (pick), and a money cell read
as integer pence (pence), with its bound of nine whole-pound digits. A refusal is TextRefused, carrying the very
sentence the pack said before the extraction."""
from __future__ import annotations

import re
import sys

MAX_POUND_DIGITS = 9

#  review 2 (of W1692) - a sort code and an account number written together in a description (a transfer's, often a
#  third party's), or a UK IBAN, are masked before a line is kept or a cell is quoted; the account's last four digits
#  stay
SC = r"(?<!\d)(?:\d{2}-\d{2}-\d{2}|\d{2} \d{2} \d{2}|\d{6})(?!\d)"
AC = r"(?<!\d)\d{8}(?!\d)"
BANK_PAIR = re.compile(f"(?P<s1>{SC})[^\\n\\d]{{0,40}}?(?P<a1>{AC})|(?P<a2>{AC})[^\\n\\d]{{0,40}}?(?P<s2>{SC})")
IBAN = re.compile(r"(?<![A-Za-z0-9])GB ?\d{2} ?[A-Za-z]{4}(?: ?\d){10}(?P<last>(?: ?\d){4})(?![A-Za-z0-9])", re.I)
#  review 2 (of W1692) - a no-break, figure, thin or narrow space (a spreadsheet's) is a space
ODD_SPACES = re.compile("[    ]")
MONEY = re.compile(r"^(?P<sign>[+-])?£?(?P<sign2>[+-])?(?P<pounds>\d{1,3}(?:,\d{3})+|\d+)(?:\.(?P<pence>\d{1,2}))?$")

#  THE HEADER NAMES the pack's reader finds its columns by (moved here unchanged by merged round G30; the pack's names
#  are these same tuples), and the rows it reads as totals, as pending, or as not settled
DATE_HEADS = ("date", "transaction date", "posting date", "posted date", "date posted", "completed date", "value date")
DESC_HEADS = ("description", "transaction description", "details", "transaction details", "narrative", "memo",
              "reference", "name", "payee", "counter party", "counterparty", "merchant")
AMOUNT_HEADS = ("amount", "transaction amount", "value", "net amount")
IN_HEADS = ("paid in", "money in", "credit", "credit amount", "credits", "amount in", "in", "receipts", "deposits")
OUT_HEADS = ("paid out", "money out", "debit", "debit amount", "debits", "amount out", "out", "payments", "withdrawals")
STATUS_HEADS = ("status", "state", "transaction status", "transaction state", "payment status")
UNSETTLED = ("pending", "declined", "reverted", "failed", "cancelled", "canceled", "rejected", "refused", "authorised",
             "authorized", "on hold", "held", "uncleared", "not cleared", "processing", "in progress", "scheduled")
CURRENCY_HEADS = ("currency", "ccy", "currency code", "transaction currency")
FEE_HEADS = ("fee", "fees", "fee amount", "charge", "charges", "commission")
TOTAL_ROWS = ("total", "totals", "grand total", "sub total", "subtotal", "balance", "opening balance", "closing balance",
              "balance brought forward", "balance carried forward", "brought forward", "carried forward", "balance b f",
              "balance c f", "b f", "c f", "start balance", "end balance", "starting balance", "ending balance")
PENDING_ROWS = ("pending", "pending transactions", "pending payments", "pending debits", "pending credits",
                "pending card transactions", "transactions pending", "authorised transactions", "uncleared",
                "uncleared transactions", "not yet cleared", "upcoming payments", "scheduled payments")
#  merged round G30 (BM-13) - the bank statement reader's own: a balance column (the pack never reads one)
BALANCE_HEADS = ("balance", "running balance", "balance after", "account balance", "ledger balance")


class TextRefused(ValueError):
    """A cell this does not read, with the sentence that says why (the caller decides how it is answered)."""


def masked(text: str) -> str:
    """A sort code and account number pair, or a UK IBAN, masked; the account's last four digits stay."""
    def pair(m):
        out = m.group(0)
        for g in ("s1", "s2"):
            if m.group(g):
                out = out.replace(m.group(g), "**-**-**", 1)
        for g in ("a1", "a2"):
            if m.group(g):
                out = out.replace(m.group(g), "****" + m.group(g)[-4:], 1)
        return out
    text = IBAN.sub(lambda m: "GB** **** " + re.sub(r"\D", "", m.group("last")), text)
    return BANK_PAIR.sub(pair, text)


def quote(cell: str, n: int = 24) -> str:
    """A cell quoted in a refusal: cut short, and never a bank detail whole."""
    return masked(cell.strip())[:n]


def head(cell: str) -> str:
    """A header cell made comparable: lower case, punctuation and the pound sign a space, a trailing GBP dropped."""
    h = re.sub(r"[^a-z0-9]+", " ", cell.lower().replace("£", " ")).strip()
    return re.sub(r"\s+(gbp|gbp amount)$", "", h).strip()


def pick(heads: list, names: tuple):
    """The index of the first of `names` found among `heads` (in the names' order), or None."""
    for name in names:
        if name in heads:
            return heads.index(name)
    return None


def pence(cell: str, *, row: int, what: str) -> int:
    """A money cell as integer pence, read as text: never through a float. TextRefused says why it is not read."""
    #  review 2 (of W1692) - a space is read only beside a sign, a pound sign or a bracket, or between groups of three
    #  digits (1 234.56); any other space is refused, never dropped ("12 50" was read as £1,250.00), and a no-break
    #  space is a space (it was refused)
    raw = ODD_SPACES.sub(" ", cell).strip()
    raw = re.sub(r"(?<=[+\-−£(]) +| +(?=[£)])", "", raw)
    raw = re.sub(r"(?<=\d) (?=\d{3}(?!\d))", ",", raw)
    neg = False
    if raw.startswith("(") and raw.endswith(")"):
        neg, raw = True, raw[1:-1]
    m = MONEY.match(raw.replace("−", "-"))
    #  review 1 (of W1692) - a sign inside brackets, "(-12.00)" or "(+12.00)", says the money's direction twice:
    #  refused, not guessed (both were read as paid out)
    if not m or (m.group("sign") and m.group("sign2")) or (neg and (m.group("sign") or m.group("sign2"))):
        raise TextRefused(f"Row {row}'s {what} '{quote(cell)}' is not an amount in pounds and pence this reads "
                          f"(for example 1,234.56 or -12.30), so nothing was imported.")
    digits = m.group("pounds").replace(",", "")
    if len(digits.lstrip("0")) > MAX_POUND_DIGITS:
        #  review 1 (of W1692) - a bound, so every total stays exact where the page says it (a browser's number is
        #  exact to 2^53)
        raise TextRefused(f"Row {row}'s {what} '{quote(cell)}' is £1,000,000,000 or more, which this does not "
                          f"read, so nothing was imported.")
    whole = int(digits)
    part = int((m.group("pence") or "0").ljust(2, "0"))
    value = whole * 100 + part
    if neg or "-" in (m.group("sign") or "") + (m.group("sign2") or ""):
        value = -value
    return value


#  the module itself, so a reader takes it as one name: from agentic_core.statement_text import TEXT as _stx
TEXT = sys.modules[__name__]
