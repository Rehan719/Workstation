"""W1692 (P5.9) - the Owner's in-house sole-trader pack, part 1 of 2: a ledger read from a bank's CSV export, and a
Self Assessment self-employment summary for a chosen tax year. Prepared and checked here; not advice; the Owner is
responsible, and nothing is filed by the platform.

THE GATE (the Owner's ruling of 2026-11-28, decision 11): the pack runs on the Owner's own local install, its records on
the Owner's machine, and it is off on the public server unless the Owner turns it on. Every route answers only when
- the machine runs with sign-in off and is not a production deployment (the Owner's own single-person install: the
  one person is the Owner), or
- the machine runs with sign-in on and its own setting SOLE_TRADER_PACK_ENABLED is "true" (default off; never set in
  the tree), and then only to an administrator's account, which is the Owner's.
Otherwise a route answers 404 (sign-in on and the setting off, or sign-in off on a production deployment, whatever the
setting says: the pack is not served here, to anyone) or 403 (the setting on and a caller who is not the
administrator), each with a sentence. review 2: every image the tree builds runs with ENVIRONMENT production (the
Dockerfile, both compose files, render.yaml), and render.yaml and the local compose file run it with sign-in off, where
every caller would be taken for the Owner, so a production machine with sign-in off never serves the pack. With sign-in
on, a caller who is not signed in is refused first, 401, by the platform's sign-in layer, as every route that asks who
is calling refuses one (W683's perimeter); the setting is read after that. Every answer,
a refusal's too, carries the pack's sentence (SAID): prepared, checked, not advice; the Owner is responsible; nothing
is filed by the platform.

THE LEDGER: an upload reads a bank's CSV export in the common shapes (a date, a description and a signed amount, or a
date, a description, a paid-in and a paid-out column), finding the header row and its columns by their names; a file
it cannot read whole is refused in a sentence and nothing is written. Each line waits until the Owner confirms its
category: income, one of the allowable-expense categories, personal, or a transfer between the Owner's own accounts;
nothing is guessed, and nothing unconfirmed is counted. The ledger is APPEND-ONLY: a line and an entry, once written,
are never edited or deleted; a wrong entry is answered by a reversal entry, which carries the opposite amount, after
which the line waits again. Amounts are integer pence throughout (no float is ever used). Receipts are not stored: an
entry carries a note only, where the Owner says where the receipt is kept. A bank export's other columns (a balance,
a sort code, an account number, a type) are never read into the store: a line keeps its date, its description and its
amount, and a sort code and account number written together in a description, or a UK IBAN, are masked (review 2).
review 2: what the reading says and refuses, further - a figure split by a comma outside quotes in a row of the
header's own width, a line not yet settled (a pending block, or a status column's pending, declined or reverted), a
currency other than GBP, a fee in a column of its own, a time given in a zone, and a space inside a figure other than
between groups of three digits are refused; the import's answer says the date order read with the earliest and the
latest date, and which sign was read as paid in; a confirmation names the line's date and amount, as shown, and its
answer says them again with what the entry does to the summary.

THE SUMMARY: for a tax year (6 April to 5 April), the totals of the confirmed entries per category, the trading
allowance compared with the actual expenses (both profits shown, and the lower named), the thresholds compared with
the totals, and every rate, threshold and deadline with the GOV.UK page it was read from and the date it was read
(agentic_core/api/sole_trader_pages.py). The totals tie back to the ledger exactly: they are summed twice, once over
the entries and once over the lines' live confirmations, and a ledger whose two sums differ is refused, not shown. It
computes no tax.

THE RECORDS live under the data root, in a folder of their own (sole_trader_pack/), written whole by the tree's atomic
write helper under the store's lock and read strictly; the folder is ignored by git.

W1693 (P5.9, part 2 of 2): THE SHORT PAGES' BOXES - for the tax year 2025 to 2026, whose form the Owner's local session
read on 2026-11-28, the summary names each category's box by the pack's mapping (read against the form's labels as
reported; the notes, read the same day, explain no box beyond its label) and gives the boxes' figures on each basis,
with the actual expenses and with the trading allowance, with what the notes say beside a box; boxes a category spans
together are given together; any other year stays NOT READ. And three
read-only routes, behind the same gate: THE CHECKLIST the Owner works through (the ICO fee, the business-name
disclosure, registering for Self Assessment, the Owner's own check before any trading income), THE DEADLINES CALENDAR
(the dates the pages read gave, each with its page, what passed and what is to come on the machine's date, no reminder
sent), and THE COMPANY PACK, drafted and held behind the four triggers of the Owner's ruling R4 and never acted on by
the platform. Each says what is due from what the Owner entered (the ledger's confirmed income) and the pages read;
none writes, files, pays or sends anything."""
import datetime as _dt
import hashlib
import json
import io
import csv
import os
import re
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.routing import APIRoute

from agentic_core.api import sole_trader_pages as pages
from agentic_core.auth import core
from agentic_core.config import StoreUnavailable, atomic_write_json, data_path, read_json_strict, store_lock

SETTING = "SOLE_TRADER_PACK_ENABLED"
FOLDER = "sole_trader_pack"
LEDGER = "ledger.json"

SAID = ("Prepared, checked, not advice: the Owner is responsible for every figure entered with HMRC, and nothing is "
        "filed by the platform.")
OFF = (f"The sole-trader pack is off on this machine: it runs on the Owner's own install, with sign-in off on a machine "
       f"that is not a production deployment, or with sign-in on where the machine's own setting {SETTING} turns it "
       f"on, and then for the administrator alone, so nothing of it is served here.")
NOT_OWNER = "The sole-trader pack is the Owner's alone: only the platform's administrator reaches it here."
NO_RECEIPTS = "Receipts are not stored by the platform: a note says where the Owner keeps each one."

INCOME, PERSONAL, TRANSFER = "income", "personal", "transfer"
EXPENSE = "expense:"
CATEGORIES = ([{"category": INCOME, "label": "Income from the trade"}]
              + [{"category": EXPENSE + slug, "label": title, "page": f"{pages.PAGES['expenses-guide']['url']}/{slug}",
                  "read_on": pages.READ_ON} for slug, title in pages.EXPENSE_CATEGORIES]
              + [{"category": PERSONAL, "label": "Personal: not the business's"},
                 {"category": TRANSFER, "label": "A transfer between the Owner's own accounts"}])
CATEGORY_IDS = tuple(c["category"] for c in CATEGORIES)
LABELS = {c["category"]: c["label"] for c in CATEGORIES}

MAX_TEXT = 2_000_000
MAX_ROWS = 20_000
MAX_NOTE = 500
MAX_POUND_DIGITS = 9


def pack_on() -> bool:
    """The machine's own setting: read at each call, off unless it is the word true."""
    return os.getenv(SETTING, "false").strip().lower() == "true"


def on_a_production_machine() -> bool:
    """review 2 - a production deployment (ENVIRONMENT production, as config.py's is_production reads it, at each call):
    every image the tree builds is one, and some run with sign-in off, where every caller is taken for the Owner."""
    return os.getenv("ENVIRONMENT", "development").strip().lower() in ("production", "prod")


def _refused(code: int, why: str) -> HTTPException:
    """A refusal says why; the pack's route class adds the pack's sentence."""
    return HTTPException(status_code=code, detail=why)


def with_said(detail) -> str:
    text = detail if isinstance(detail, str) else "The request was refused."
    return text if text.endswith(SAID) else f"{text} {SAID}"


class SaidRoute(APIRoute):
    """Every refusal of the pack's routes, the sign-in layer's among them (a 401 is raised while the caller is asked
    for), ends with the pack's sentence: an answer that refuses says it too."""

    def get_route_handler(self):
        handler = super().get_route_handler()

        async def said(request: Request):
            try:
                return await handler(request)
            except HTTPException as e:
                raise HTTPException(status_code=e.status_code, detail=with_said(e.detail), headers=e.headers) from None
        return said


def pack_gate(user: dict | None = Depends(core.get_current_user)) -> None:
    """With sign-in on and the setting off the pack is not served here, to anyone signed in; a caller who is not signed
    in has been refused already, while who is calling was asked (401). review 2: with sign-in off on a production
    deployment it is not served either, the setting whatever it says, since there every caller is taken for the
    Owner; the Owner's own install (sign-in off, not a production deployment) does not read the setting."""
    if core.auth_enabled():
        if not pack_on():
            raise _refused(404, OFF)
    elif on_a_production_machine():
        raise _refused(404, OFF)


async def pack_owner(user: dict | None = Depends(core.get_current_user)) -> dict:
    """The Owner: the one person of a sign-in-off install, or the administrator's account."""
    if not core.auth_enabled():
        return {"username": "the Owner", "role": "admin"}
    if not user or user.get("role") != "admin":
        raise _refused(403, NOT_OWNER)
    return user


router = APIRouter(prefix="/api/v1/sole-trader", tags=["sole-trader"], route_class=SaidRoute,
                   dependencies=[Depends(pack_gate), Depends(pack_owner)])


# ── the store ───────────────────────────────────────────────────────────────────────────────────────────────────────

def store_path():
    return data_path(FOLDER, LEDGER)


def _new() -> dict:
    return {"schema": 1, "lines": [], "entries": []}


def _read() -> dict:
    try:
        held = read_json_strict(store_path(), _new, expect=dict)
    except StoreUnavailable as e:
        raise _refused(503, f"The ledger could not be read whole ({e.problem}), so nothing is shown and nothing was "
                            f"written.") from None
    if not isinstance(held.get("lines"), list) or not isinstance(held.get("entries"), list) or not _shaped(held):
        raise _refused(503, "The ledger is not in the pack's shape (a list of lines and a list of entries, each with "
                            "its id, its date and its amount in whole pence), so nothing is shown and nothing was "
                            "written.")
    return held


def _iso(v) -> bool:
    try:
        return isinstance(v, str) and len(v) == 10 and _dt.date.fromisoformat(v).isoformat() == v
    except ValueError:
        return False


def _shaped(held: dict) -> bool:
    """review 1 - each line and entry as the pack writes it: a store edited by hand into another shape (a float, a
    missing id, a category the pack has not) is refused in a sentence, never answered with an error of its own."""
    whole = lambda v: type(v) is int  # noqa: E731
    return (all(isinstance(ln, dict) and isinstance(ln.get("line_id"), str) and isinstance(ln.get("fingerprint"), str)
                and _iso(ln.get("date")) and whole(ln.get("amount_pence")) for ln in held["lines"])
            and all(isinstance(e, dict) and isinstance(e.get("entry_id"), str) and isinstance(e.get("line_id"), str)
                    and e.get("kind") in ("confirm", "reversal") and e.get("category") in CATEGORY_IDS
                    and _iso(e.get("date")) and whole(e.get("amount_pence")) for e in held["entries"]))


def _write(held: dict) -> None:
    try:
        atomic_write_json(store_path(), held)
    except OSError as e:
        raise _refused(503, f"The ledger could not be written ({e.__class__.__name__}), so nothing was changed.") from None


class _Locked:
    def __enter__(self):
        self._lock = store_lock(store_path())
        try:
            self._lock.__enter__()
        except TimeoutError:
            raise _refused(503, "The ledger is busy with another write: nothing was changed; try again.") from None
        return self

    def __exit__(self, *exc):
        return self._lock.__exit__(*exc)


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


async def _body(request: Request) -> dict:
    """The body read by hand, so a malformed request is refused in a sentence and never echoed."""
    #  W3100 - read bounded: the body is cut at the route's cap before it is parsed (agentic_core/body_cap.py), and
    #  counted again here, so request.json() never reads more than the route takes
    from agentic_core.body_cap import cap_for as _cap_for3100
    most, raw = _cap_for3100(request.method, request.url.path), bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > most:
            raise _refused(413, f"The request's body is larger than {most:,} bytes, so nothing was written.")
    try:
        body = json.loads(raw.decode("utf-8"))
    except Exception:
        raise _refused(422, "The request's body is not JSON, so nothing was written.") from None
    if not isinstance(body, dict):
        raise _refused(422, "The request's body is not a JSON object, so nothing was written.")
    return body


# ── reading a bank's CSV export ─────────────────────────────────────────────────────────────────────────────────────

DATE_HEADS = ("date", "transaction date", "posting date", "posted date", "date posted", "completed date", "value date")
DESC_HEADS = ("description", "transaction description", "details", "transaction details", "narrative", "memo",
              "reference", "name", "payee", "counter party", "counterparty", "merchant")
AMOUNT_HEADS = ("amount", "transaction amount", "value", "net amount")
IN_HEADS = ("paid in", "money in", "credit", "credit amount", "credits", "amount in", "in", "receipts", "deposits")
OUT_HEADS = ("paid out", "money out", "debit", "debit amount", "debits", "amount out", "out", "payments", "withdrawals")
#  review 1 - A DEBIT/CREDIT COLUMN beside an unsigned amount gives the money's direction: read from it (DR paid out,
#  CR paid in), never taken as paid in. Found by its name, or as the one column whose every mark is DR or CR.
SIGN_HEADS = ("dr cr", "cr dr", "debit credit", "credit debit", "dr cr indicator", "cr dr indicator",
              "debit credit indicator", "credit debit indicator", "debit or credit", "credit or debit", "d c", "c d")
PAID_OUT_MARKS, PAID_IN_MARKS = ("dr", "d", "debit"), ("cr", "c", "credit")
#  review 2 - a column found by its marks alone: DR/CR or Debit/Credit in any case, or the letters D and C both (one
#  letter alone may be another flag, such as a cleared mark); "Debit" and "Credit" under a column named Type were
#  missed, and every unsigned amount was read as paid in
_SIGN_MARKS = {"dr", "cr", "debit", "credit"}
#  review 1 - A TOTALS OR BALANCE ROW is not a bank line, and the ledger keeps every line it is given (append-only):
#  a row whose date or description is one of these is refused, not imported as a line
TOTAL_ROWS = ("total", "totals", "grand total", "sub total", "subtotal", "balance", "opening balance", "closing balance",
              "balance brought forward", "balance carried forward", "brought forward", "carried forward", "balance b f",
              "balance c f", "b f", "c f", "start balance", "end balance", "starting balance", "ending balance")
#  review 2 - A LINE NOT YET SETTLED (pending, declined, reverted) may post later with another date, description or
#  amount, or never, and the ledger keeps every line it is given, so a file holding one is refused: a block's heading
#  row, or a status column's mark
PENDING_ROWS = ("pending", "pending transactions", "pending payments", "pending debits", "pending credits",
                "pending card transactions", "transactions pending", "authorised transactions", "uncleared",
                "uncleared transactions", "not yet cleared", "upcoming payments", "scheduled payments")
STATUS_HEADS = ("status", "state", "transaction status", "transaction state", "payment status")
UNSETTLED = ("pending", "declined", "reverted", "failed", "cancelled", "canceled", "rejected", "refused", "authorised",
             "authorized", "on hold", "held", "uncleared", "not cleared", "processing", "in progress", "scheduled")
#  review 2 - A CURRENCY OR A FEE COLUMN: the pack reads pounds and pence, and an amount whose fee stands in a cell of
#  its own is not all the money that moved, so a currency that is not GBP, or a fee that is not nought, is refused
CURRENCY_HEADS = ("currency", "ccy", "currency code", "transaction currency")
FEE_HEADS = ("fee", "fees", "fee amount", "charge", "charges", "commission")
#  review 1 - a figure such as 1,234.56 written without quotes splits into "1" and "234.56"
_SPLIT_HEAD = re.compile(r"^[+\-\u2212]?£?[+\-\u2212]?\(?\d{1,3}$")
_SPLIT_TAIL = re.compile(r"^\d{3}(?:\.\d{1,2})?\)?$")
_WHAT = {"amount": "amount", "paid_in": "paid in", "paid_out": "paid out"}
#  review 2 - a sort code and an account number written together in a description (a transfer's, often a third
#  party's), or a UK IBAN, are masked before a line is kept or a cell is quoted; the account's last four digits stay
_SC = r"(?<!\d)(?:\d{2}-\d{2}-\d{2}|\d{2} \d{2} \d{2}|\d{6})(?!\d)"
_AC = r"(?<!\d)\d{8}(?!\d)"
_BANK_PAIR = re.compile(f"(?P<s1>{_SC})[^\\n\\d]{{0,40}}?(?P<a1>{_AC})|(?P<a2>{_AC})[^\\n\\d]{{0,40}}?(?P<s2>{_SC})")
_IBAN = re.compile(r"(?<![A-Za-z0-9])GB ?\d{2} ?[A-Za-z]{4}(?: ?\d){10}(?P<last>(?: ?\d){4})(?![A-Za-z0-9])", re.I)
#  review 2 - a no-break, figure, thin or narrow space (a spreadsheet's) is a space
_ODD_SPACES = re.compile("[\u00a0\u2007\u2009\u202f]")
SHAPES = ("a date, a description and an amount (paid in above nought, paid out below)",
          "a date, a description, a paid-in and a paid-out column")
NO_HEADER = ("No row near the top of this file names a date column, a description column and either an amount column "
             "or a paid-in and a paid-out column, so it cannot be read: the pack reads a bank's CSV export whose header "
             "row names, for example, Date, Description and Amount, or Date, Description, Paid in and Paid out. "
             "Nothing was imported.")
_MONTHS = {m: i + 1 for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov",
                                           "dec"))}
_MONTH_NAMES = set(_MONTHS) | {"january", "february", "march", "april", "june", "july", "august", "september",
                                "sept", "october", "november", "december"}
_MONEY = re.compile(r"^(?P<sign>[+-])?£?(?P<sign2>[+-])?(?P<pounds>\d{1,3}(?:,\d{3})+|\d+)(?:\.(?P<pence>\d{1,2}))?$")


def _masked(text: str) -> str:
    """review 2 - a sort code and account number pair, or a UK IBAN, masked; the account's last four digits stay."""
    def pair(m):
        out = m.group(0)
        for g in ("s1", "s2"):
            if m.group(g):
                out = out.replace(m.group(g), "**-**-**", 1)
        for g in ("a1", "a2"):
            if m.group(g):
                out = out.replace(m.group(g), "****" + m.group(g)[-4:], 1)
        return out
    text = _IBAN.sub(lambda m: "GB** **** " + re.sub(r"\D", "", m.group("last")), text)
    return _BANK_PAIR.sub(pair, text)


def _quote(cell: str, n: int = 24) -> str:
    """A cell quoted in a refusal: the Owner's own data to the Owner, cut short, and never a bank detail whole."""
    return _masked(cell.strip())[:n]


def _head(cell: str) -> str:
    h = re.sub(r"[^a-z0-9]+", " ", cell.lower().replace("£", " ")).strip()
    return re.sub(r"\s+(gbp|gbp amount)$", "", h).strip()


def _pick(heads: list, names: tuple):
    for name in names:
        if name in heads:
            return heads.index(name)
    return None


def _columns(row: list):
    heads = [_head(c) for c in row]
    date, desc = _pick(heads, DATE_HEADS), _pick(heads, DESC_HEADS)
    amount, paid_in, paid_out = _pick(heads, AMOUNT_HEADS), _pick(heads, IN_HEADS), _pick(heads, OUT_HEADS)
    if date is None or desc is None:
        return None
    if amount is not None and (paid_in is not None or paid_out is not None):
        return "both"
    if amount is not None:
        return {"date": date, "description": desc, "amount": amount}
    if paid_in is not None and paid_out is not None:
        return {"date": date, "description": desc, "paid_in": paid_in, "paid_out": paid_out}
    return None


def pence(cell: str, *, row: int, what: str) -> int:
    """A money cell as integer pence, read as text: never through a float."""
    #  review 2 - a space is read only beside a sign, a pound sign or a bracket, or between groups of three digits
    #  (1 234.56); any other space is refused, never dropped ("12 50" was read as £1,250.00), and a no-break space is a
    #  space (it was refused)
    raw = _ODD_SPACES.sub(" ", cell).strip()
    raw = re.sub(r"(?<=[+\-\u2212£(]) +| +(?=[£)])", "", raw)
    raw = re.sub(r"(?<=\d) (?=\d{3}(?!\d))", ",", raw)
    neg = False
    if raw.startswith("(") and raw.endswith(")"):
        neg, raw = True, raw[1:-1]
    m = _MONEY.match(raw.replace("\u2212", "-"))
    #  review 1 - a sign inside brackets, "(-12.00)" or "(+12.00)", says the money's direction twice: refused, not
    #  guessed (both were read as paid out)
    if not m or (m.group("sign") and m.group("sign2")) or (neg and (m.group("sign") or m.group("sign2"))):
        raise _refused(422, f"Row {row}'s {what} '{_quote(cell)}' is not an amount in pounds and pence this reads "
                            f"(for example 1,234.56 or -12.30), so nothing was imported.")
    digits = m.group("pounds").replace(",", "")
    if len(digits.lstrip("0")) > MAX_POUND_DIGITS:
        #  review 1 - a bound, so every total stays exact where the page says it (a browser's number is exact to 2^53)
        raise _refused(422, f"Row {row}'s {what} '{_quote(cell)}' is \u00a31,000,000,000 or more, which this does not "
                            f"read, so nothing was imported.")
    whole = int(digits)
    part = int((m.group("pence") or "0").ljust(2, "0"))
    value = whole * 100 + part
    if neg or "-" in (m.group("sign") or "") + (m.group("sign2") or ""):
        value = -value
    return value


def _year(text: str) -> int:
    y = int(text)
    return y + 2000 if y < 100 else y


DAY_FIRST, ISO, MONTH_NAMED = "day/month/year", "year-month-day", "day month-name year"


def _date(cell: str, *, row: int, seen: dict | None = None) -> str:
    """A bank's date as year-month-day: day/month/year (a UK bank's order), year-month-day, or day month-name year.
    review 2: `seen` gathers how each date was read, for the import's answer (the order read, whether every
    day/month/year date would read month first too, and a two-digit year), so the Owner sees what was read."""
    seen = {} if seen is None else seen
    parts = re.split(r"[ T](?=\d{1,2}:\d{2})", cell.strip(), maxsplit=1)
    raw = parts[0].strip()
    if len(parts) > 1 and re.search(r"(?:Z|[+-]\d{2}:?\d{2})\s*$", parts[1].strip(), re.I):
        #  review 2 - a time given in a zone (Z, or an offset) may fall on another day in the UK, which can move a line
        #  across 5 April into another tax year: refused, not read as the zone's day
        raise _refused(422, f"Row {row}'s date '{_quote(cell)}' carries a time zone, so the UK day it falls on cannot "
                            f"be told here: nothing was imported. Export the file with its dates as the bank gives "
                            f"them, without a zone.")
    ymd = None
    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", raw)
    if m:
        ymd = (int(m.group(1)), int(m.group(2)), int(m.group(3)))
        form, two_digit = ISO, False
    m = None if ymd else re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d{2})", raw)
    if m:
        ymd = (_year(m.group(3)), int(m.group(2)), int(m.group(1)))
        form, two_digit = DAY_FIRST, len(m.group(3)) == 2
    m = None if ymd else re.fullmatch(r"(\d{1,2})[ -]([A-Za-z]{3,9})[ -](\d{4}|\d{2})", raw)
    if m and m.group(2).lower() in _MONTH_NAMES:
        ymd = (_year(m.group(3)), _MONTHS[m.group(2)[:3].lower()], int(m.group(1)))
        form, two_digit = MONTH_NAMED, len(m.group(3)) == 2
    try:
        if ymd is None:
            raise ValueError
        iso = _dt.date(*ymd).isoformat()
    except ValueError:
        raise _refused(422, f"Row {row}'s date '{_quote(cell)}' is not a date this reads (day/month/year, "
                            f"year-month-day, or day month-name year), so nothing was imported.") from None
    seen.setdefault("forms", set()).add(form)
    if form == DAY_FIRST:
        day, month = ymd[2], ymd[1]
        seen["over_twelve"] = seen.get("over_twelve", False) or day > 12
        seen["differ"] = seen.get("differ", False) or day != month
    if two_digit:
        seen["two_digit"] = True
    return iso


def _dates_said(lines: list, seen: dict) -> dict:
    """review 2 - (b) the order the dates were read in, the earliest and the latest, and whether every day/month/year
    date would read month first too (no day above 12), so a month-first export read day first is seen by the Owner."""
    isos = [ln["date"] for ln in lines]
    forms = [f for f in (DAY_FIRST, ISO, MONTH_NAMED) if f in seen.get("forms", ())]
    either = DAY_FIRST in forms and not seen.get("over_twelve") and bool(seen.get("differ"))
    said = (f"Dates read as {' and '.join(forms)}: the earliest {min(isos)}, the latest {max(isos)}."
            + (" No day/month/year date in this file has a day above 12, so each would read month first too: check "
               "those two against the bank's statement, since a file written month first is read wrongly here."
               if either else "")
            + (" A two-digit year is read in the 2000s (26 as 2026)." if seen.get("two_digit") else ""))
    return {"read_as": forms, "earliest": min(isos), "latest": max(isos), "either_way": either,
            "two_digit_year": bool(seen.get("two_digit")), "said": said}


def _direction(p: int) -> str:
    return "paid in" if p > 0 else "paid out" if p < 0 else "nought"


def _signs_said(lines: list, cols: dict, header: list) -> dict:
    """review 2 - (c) which sign was read as paid in, and how many lines and how much each way, so a card's export
    that writes a purchase above nought (read here as paid in) is seen by the Owner before any line is confirmed."""
    ins = [ln["amount_pence"] for ln in lines if ln["amount_pence"] > 0]
    outs = [ln["amount_pence"] for ln in lines if ln["amount_pence"] < 0]
    if "sign" in cols:
        rule = (f"the {header[cols['sign']].strip()} column's DR or Debit is read as paid out and its CR or Credit as "
                f"paid in")
    elif "amount" in cols:
        rule = "an amount above nought is read as paid in and one below nought as paid out, as a bank's account writes it"
    else:
        rule = (f"the {header[cols['paid_in']].strip()} column is read as paid in and the "
                f"{header[cols['paid_out']].strip()} column as paid out")
    said = (f"Signs: {rule}; {len(ins)} line(s) paid in, {_money(sum(ins))}, and {len(outs)} paid out, "
            f"{_money(-sum(outs))}."
            + (" A card's export that writes a purchase above nought is read the account's way here, so each such "
               "purchase shows as paid in: check each line's direction before confirming it."
               if "sign" not in cols and "amount" in cols else "")
            + (" Every line of this file was read as paid in." if ins and not outs else ""))
    return {"rule": rule, "paid_in": {"count": len(ins), "total_pence": sum(ins)},
            "paid_out": {"count": len(outs), "total_pence": sum(outs)},
            "nought": len(lines) - len(ins) - len(outs), "said": said}


def read_export(text: str) -> dict:
    """The lines of a bank's CSV export, whole, or a refusal in a sentence: {shape, columns, lines}."""
    if not isinstance(text, str):
        raise _refused(422, "The request carries no CSV text, so nothing was imported.")
    if not text.strip():
        raise _refused(422, "The file is empty, so nothing was imported.")
    if len(text) > MAX_TEXT:
        raise _refused(422, f"The file is longer than {MAX_TEXT:,} characters, so nothing was imported: export a "
                            f"shorter period.")
    if "\ufffd" in text or "\x00" in text:
        raise _refused(422, "The file holds characters that are not UTF-8 text (often a '£' saved by a spreadsheet in "
                            "another encoding), so nothing was imported: save it from the bank's site as CSV again, or "
                            "as CSV UTF-8, and upload that.")
    text = text.lstrip("\ufeff")
    found = None
    for delim in (",", ";", "\t"):
        try:
            rows = list(csv.reader(io.StringIO(text), delimiter=delim))
        except csv.Error:
            continue
        for at, row in enumerate(rows[:15]):
            cols = _columns(row)
            if cols == "both":
                raise _refused(422, "The header row names an amount column and a paid-in or paid-out column too, so "
                                    "which one holds the money cannot be told: nothing was imported.")
            if cols:
                found = (rows, at, cols, row)
                break
        if found:
            break
    if not found:
        raise _refused(422, NO_HEADER)
    rows, at, cols, header = found
    if len(rows) - at - 1 > MAX_ROWS:
        raise _refused(422, f"The file holds more than {MAX_ROWS:,} rows, so nothing was imported: export a shorter "
                            f"period.")
    if "amount" in cols:
        sign = _pick([_head(c) for c in header], SIGN_HEADS)
        if sign is None:
            body = [r for r in rows[at + 1:] if any(c.strip() for c in r)]
            for i in range(len(header)):
                marks = {r[i].strip().lower() for r in body if i < len(r) and r[i].strip()}
                if i not in cols.values() and marks and (marks <= _SIGN_MARKS or marks == {"d", "c"}):
                    sign = i
                    break
        if sign is not None:
            cols = dict(cols, sign=sign)
    heads = [_head(c) for c in header]
    other = lambda names: next((i for i, h in enumerate(heads) if h in names and i not in cols.values()), None)  # noqa: E731
    status, currency, fee = other(STATUS_HEADS), other(CURRENCY_HEADS), other(FEE_HEADS)
    lines, seen = [], {}
    for n, row in enumerate(rows[at + 1:], start=at + 2):
        if not any(c.strip() for c in row):
            continue
        cell = lambda k: row[cols[k]] if cols[k] < len(row) else ""  # noqa: E731
        at_ = lambda i: row[i].strip() if i is not None and i < len(row) else ""  # noqa: E731
        #  review 2 - (a) a figure such as 1,234.56 written without quotes, in a row of any width (a bank that leaves
        #  off an empty last cell keeps the row as wide as the header): a money cell of one to three whole digits and,
        #  after it, a cell of exactly three digits (pence or none) may be one figure or two, which cannot be told
        for k in ("amount", "paid_in", "paid_out"):
            i = cols.get(k)
            if i is not None and _SPLIT_HEAD.match(at_(i)) and _SPLIT_TAIL.match(at_(i + 1)):
                raise _refused(422, f"Row {n}'s cells do not line up with the header row's for certain: its {_WHAT[k]} "
                                    f"'{at_(i)[:8]}' and the cell after it '{at_(i + 1)[:12]}' may be one figure split by "
                                    f"a comma written without quotes (such as 1,234.56), so its amount cannot be told: "
                                    f"nothing was imported. Export the file again with its amounts in quotes, or "
                                    f"without the balance column.")
        #  review 1 - a row wider than the header row is refused where a cell past the header holds anything
        if len(row) > len(header) and any(c.strip() for c in row[len(header):]):
            raise _refused(422, f"Row {n}'s cells do not line up with the header row's (a figure such as 1,234.56 "
                                f"written without quotes splits into two cells), so its amount cannot be told: nothing "
                                f"was imported.")
        for k in ("date", "description"):
            if _head(cell(k)) in TOTAL_ROWS:
                raise _refused(422, f"Row {n} reads as a totals or balance row ('{_quote(cell(k))}'), not a bank "
                                    f"line, and the ledger keeps every line it is given, so nothing was imported: "
                                    f"remove that row and upload the file again.")
            if _head(cell(k)) in PENDING_ROWS:
                raise _refused(422, f"Row {n} heads a block of transactions not yet settled ('{_quote(cell(k))}'), "
                                    f"which may post later with another date, description or amount, or never, and the "
                                    f"ledger keeps every line it is given, so nothing was imported: export settled "
                                    f"transactions only, or remove that block, and upload the file again.")
        if _head(at_(status)) in UNSETTLED:
            raise _refused(422, f"Row {n} is marked '{_quote(at_(status))}' in its {header[status].strip()[:24]} column, "
                                f"not settled: it may post later with another date, description or amount, or never, "
                                f"and the ledger keeps every line it is given, so nothing was imported. Export settled "
                                f"transactions only, or remove that row, and upload the file again.")
        if currency is not None and at_(currency).lower() not in ("gbp", "\u00a3"):
            raise _refused(422, f"Row {n}'s currency is '{_quote(at_(currency), 12)}', not GBP: the pack reads pounds and "
                                f"pence only, so nothing was imported.")
        if at_(fee) and pence(at_(fee), row=n, what="fee") != 0:
            raise _refused(422, f"Row {n} carries a fee of '{_quote(at_(fee), 12)}' in a column of its own, which its "
                                f"amount leaves out, so the money that moved cannot be told from one cell: nothing was "
                                f"imported.")
        if "amount" in cols:
            money = cell("amount").strip()
            if not money:
                raise _refused(422, f"Row {n} has no amount, so nothing was imported.")
            amount = pence(money, row=n, what="amount")
            if "sign" in cols:
                mark = cell("sign").strip().lower()
                if mark not in PAID_OUT_MARKS + PAID_IN_MARKS:
                    raise _refused(422, f"Row {n}'s debit/credit mark '{_quote(cell('sign'))}' is not DR or CR, so "
                                        f"which way the money went cannot be told: nothing was imported.")
                out = mark in PAID_OUT_MARKS
                if not re.search(r"[+\-\u2212()]", money):
                    amount = -amount if out else amount
                elif (amount < 0) != out:
                    raise _refused(422, f"Row {n}'s amount '{_quote(money)}' carries a sign that its debit/credit mark "
                                        f"'{_quote(cell('sign'))}' contradicts, so which way the money went cannot "
                                        f"be told: nothing was imported.")
        else:
            got_in, got_out = cell("paid_in").strip(), cell("paid_out").strip()
            if not got_in and not got_out:
                raise _refused(422, f"Row {n} has neither a paid-in nor a paid-out figure, so nothing was imported.")
            p_in = pence(got_in, row=n, what="paid in") if got_in else 0
            p_out = pence(got_out, row=n, what="paid out") if got_out else 0
            if p_in and p_out:
                raise _refused(422, f"Row {n} has both a paid-in and a paid-out figure, so which it is cannot be told: "
                                    f"nothing was imported.")
            if p_in < 0 or p_out < 0:
                raise _refused(422, f"Row {n} has a paid-in or paid-out figure below nought, which this shape does not "
                                    f"use, so nothing was imported.")
            amount = p_in - p_out
        lines.append({"row": n, "date": _date(cell("date"), row=n, seen=seen),
                      "description": _masked(cell("description").strip())[:300], "amount_pence": amount})
    if not lines:
        raise _refused(422, "The file names its columns but holds no transaction under them, so nothing was imported.")
    shape = SHAPES[0] if "amount" in cols else SHAPES[1]
    return {"shape": shape, "columns": {k: header[i].strip() for k, i in cols.items()}, "lines": lines,
            "dates": _dates_said(lines, seen), "signs": _signs_said(lines, cols, header)}


def _fingerprint(line: dict, seen: dict) -> str:
    """The same date, description and amount, counted in the file's order: an export read twice adds nothing."""
    key = (line["date"], line["description"], line["amount_pence"])
    seen[key] = seen.get(key, 0) + 1
    raw = f"{key[0]}|{key[1]}|{key[2]}|{seen[key]}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


# ── the ledger, append-only ─────────────────────────────────────────────────────────────────────────────────────────

def _live(held: dict) -> dict:
    """Each line's live confirmation: the confirm entry no reversal answers, by line id."""
    reversed_ids = {e.get("reverses") for e in held["entries"] if e.get("kind") == "reversal"}
    return {e["line_id"]: e for e in held["entries"] if e.get("kind") == "confirm" and e["entry_id"] not in reversed_ids}


def _view(held: dict) -> dict:
    live = _live(held)
    lines = []
    for ln in held["lines"]:
        e = live.get(ln["line_id"])
        lines.append(dict(ln, state="confirmed" if e else "waiting", category=e["category"] if e else None,
                          entry_id=e["entry_id"] if e else None))
    waiting = [ln for ln in lines if ln["state"] == "waiting"]
    held_years = {tax_year_of(ln["date"]) for ln in held["lines"]}
    years = sorted(held_years | set(pages.TAX_YEARS))
    return {"lines": lines, "entries": held["entries"], "categories": CATEGORIES,
            "counts": {"lines": len(lines), "waiting": len(waiting), "confirmed": len(lines) - len(waiting),
                       "entries": len(held["entries"])},
            "tax_years": years, "tax_year_shown": max(held_years) if held_years else pages.TAX_YEARS[-1], "records": f"under the data root, in {FOLDER}/{LEDGER}, on this machine",
            "receipts": NO_RECEIPTS, "said": SAID}


@router.get("/ledger")
async def ledger():
    """Every imported line, waiting or confirmed, and every entry, in the order they were written."""
    return _view(_read())


@router.post("/ledger/import")
async def import_export(request: Request, owner: dict = Depends(pack_owner)):
    body = await _body(request)
    got = read_export(body.get("csv"))
    with _Locked():
        held = _read()
        held_prints = {ln["fingerprint"] for ln in held["lines"]}
        seen, added, already = {}, [], 0
        import_id = f"I{1 + len({ln['import_id'] for ln in held['lines']}):04d}"
        at = _now()
        for ln in got["lines"]:
            fp = _fingerprint(ln, seen)
            if fp in held_prints:
                already += 1
                continue
            added.append({"line_id": "L" + fp[:12], "date": ln["date"], "description": ln["description"],
                          "amount_pence": ln["amount_pence"], "row": ln["row"], "import_id": import_id,
                          "fingerprint": fp, "imported_at": at, "imported_by": (owner.get("username") if isinstance(owner, dict) else None)})
        if added:
            held["lines"].extend(added)
            _write(held)
    #  review 2 - the answer says how the dates were read (the order, the earliest and the latest) and which sign was
    #  read as paid in, so a month-first export or a card's purchases written above nought are seen before any confirm
    return {"import_id": import_id if added else None, "shape": got["shape"], "columns": got["columns"],
            "read": len(got["lines"]), "added": len(added), "already_held": already,
            "dates": got["dates"], "signs": got["signs"],
            "waiting": "Each line added waits until the Owner confirms its category; nothing is counted before.",
            "said": SAID}


def _text(body: dict, key: str, *, need: bool) -> str:
    v = body.get(key, "")
    if v is None:
        v = ""
    if not isinstance(v, str):
        raise _refused(422, f"The {key} must be text, so nothing was written.")
    v = v.strip()
    if need and not v:
        raise _refused(422, f"A {key} is needed, so nothing was written.")
    if len(v) > MAX_NOTE:
        raise _refused(422, f"The {key} is longer than {MAX_NOTE} characters, so nothing was written.")
    return v


def _shown(p: int) -> str:
    """An amount as the page shows it with its direction: '£4.35 paid out'."""
    return f"{_money(abs(p))} {_direction(p)}" if p else f"{_money(0)}"


def _effect(category: str, p: int) -> str:
    """review 2 - what a confirmation does to the summary, said with the amount, so a purchase read as paid in (a card's
    export) and confirmed as an expense is seen to take money off that expense."""
    if not p or category in (PERSONAL, TRANSFER):
        return "it is on no page of the summary" if category in (PERSONAL, TRANSFER) else "it adds nothing"
    if category == INCOME:
        return f"it {'adds' if p > 0 else 'takes'} {_money(abs(p))} {'to' if p > 0 else 'off'} the income from the trade"
    return f"it {'adds' if p < 0 else 'takes'} {_money(abs(p))} {'to' if p < 0 else 'off'} {LABELS[category]}"


@router.post("/ledger/confirm")
async def confirm(request: Request, owner: dict = Depends(pack_owner)):
    """The Owner confirms a waiting line's category: one entry appended. review 2: the confirmation names the line's
    date and its amount in pence as the page showed them, and they must be the line's own, so the Owner confirms the
    figures seen; the answer says them again, with the direction and what the entry does to the summary."""
    body = await _body(request)
    line_id, category = body.get("line_id"), body.get("category")
    if category not in CATEGORY_IDS:
        raise _refused(422, f"'{str(category)[:40]}' is not a category of the pack ({', '.join(CATEGORY_IDS)}), so "
                            f"nothing was written.")
    seen_pence, seen_date = body.get("amount_pence"), body.get("date")
    if type(seen_pence) is not int or not isinstance(seen_date, str):
        raise _refused(422, "A confirmation names the line's date and its amount in whole pence (date and amount_pence), "
                            "as the page shows them, so nothing was written.")
    note = _text(body, "note", need=False)
    with _Locked():
        held = _read()
        line = next((ln for ln in held["lines"] if ln["line_id"] == line_id), None)
        if line is None:
            raise _refused(404, "No line of the ledger has that id, so nothing was written.")
        if (line["date"], line["amount_pence"]) != (seen_date, seen_pence):
            raise _refused(409, f"That line is {line['date']}, {_shown(line['amount_pence'])}, not the "
                                f"{seen_date[:10]}, {_shown(seen_pence)} confirmed, so nothing was written: read the "
                                f"ledger again.")
        live = _live(held).get(line_id)
        if live:
            raise _refused(409, f"That line is already confirmed as {live['category']} ({live['entry_id']}): reverse "
                                f"that entry first, then confirm the line again. Nothing was written.")
        entry = {"entry_id": f"E{len(held['entries']) + 1:05d}", "kind": "confirm", "line_id": line_id,
                 "category": category, "amount_pence": line["amount_pence"], "date": line["date"], "note": note,
                 "by": (owner.get("username") if isinstance(owner, dict) else None), "at": _now()}
        held["entries"].append(entry)
        _write(held)
    confirmed = (f"{entry['date']}, {_shown(entry['amount_pence'])}, confirmed as {LABELS[category]} "
                 f"({entry['entry_id']}): {_effect(category, entry['amount_pence'])}.")
    return {"entry": entry, "confirmed": confirmed, "receipts": NO_RECEIPTS, "said": SAID}


@router.post("/ledger/reverse")
async def reverse(request: Request, owner: dict = Depends(pack_owner)):
    """A wrong entry is answered by a reversal entry carrying the opposite amount; nothing is edited or deleted."""
    body = await _body(request)
    entry_id = body.get("entry_id")
    reason = _text(body, "reason", need=True)
    with _Locked():
        held = _read()
        first = next((e for e in held["entries"] if e.get("entry_id") == entry_id), None)
        if first is None:
            raise _refused(404, "No entry of the ledger has that id, so nothing was written.")
        if first.get("kind") != "confirm":
            raise _refused(409, "A reversal is not reversed: confirm the line again instead. Nothing was written.")
        if any(e.get("reverses") == entry_id for e in held["entries"]):
            raise _refused(409, "That entry is already reversed, so nothing was written.")
        entry = {"entry_id": f"E{len(held['entries']) + 1:05d}", "kind": "reversal", "line_id": first["line_id"],
                 "category": first["category"], "amount_pence": -first["amount_pence"], "date": first["date"],
                 "reverses": entry_id, "reason": reason, "by": (owner.get("username") if isinstance(owner, dict) else None), "at": _now()}
        held["entries"].append(entry)
        _write(held)
    reversed_ = (f"{first['date']}, {_shown(first['amount_pence'])}, confirmed as {LABELS[first['category']]} "
                 f"({entry_id}), is answered by {entry['entry_id']}, which carries the opposite amount.")
    return {"entry": entry, "line_waits": first["line_id"], "reversed": reversed_,
            "after": "The line waits again for the Owner's category; both entries stay in the ledger.", "said": SAID}


# ── the Self Assessment self-employment summary ─────────────────────────────────────────────────────────────────────

def tax_year_of(iso: str) -> str:
    d = _dt.date.fromisoformat(iso)
    start = d.year if (d.month, d.day) >= (4, 6) else d.year - 1
    return f"{start}-{(start + 1) % 100:02d}"


def _window(tax_year: str):
    m = re.fullmatch(r"(\d{4})-(\d{2})", tax_year or "")
    if not m or (int(m.group(1)) + 1) % 100 != int(m.group(2)):
        raise _refused(422, "A tax year is written like 2025-26 (6 April 2025 to 5 April 2026), so nothing is shown.")
    y = int(m.group(1))
    return _dt.date(y, 4, 6).isoformat(), _dt.date(y + 1, 4, 5).isoformat()


def _page(pid: str) -> dict:
    """The page a figure was read from: its address, its title and the date it was read, or why it was not read.
    W1693: part 2's pages too (pages.DUE_PAGES), and who read a page another session read (read_by)."""
    p = pages.PAGES[pid] if pid in pages.PAGES else pages.DUE_PAGES[pid]
    out = {"page": p["url"], "page_title": p["title"], "page_status": p["status"]}
    out.update({"read_on": p["read_on"]} if p["status"] == "READ" else {"tried_on": p["tried_on"], "page_why": p["why"]})
    if p.get("read_by"):
        out["read_by"] = p["read_by"]
    for k in ("plain_title", "plain_read_by"):           # W2704 - the page's plain words, beside the record
        if p.get(k):
            out[k] = p[k]
    return out


def _figure(tax_year: str, key: str) -> dict:
    f = pages.FIGURES.get((tax_year, key))
    if f is None:
        #  review 1 - said as what is true: the pack records each figure for its tax years only (the pages read do
        #  give some figures for other years, which the pack does not carry)
        what = next((g["what"] for (_y, k), g in pages.FIGURES.items() if k == key), key)
        return {"what": what, "status": "NOT READ",
                "why": (f"the pack records this figure for the tax years {' and '.join(pages.TAX_YEARS)} only, from "
                        f"the pages read on {pages.READ_ON}; none is recorded for {tax_year}")}
    return dict(f, **_page(f["page"]))


def _sum(entries) -> int:
    total = 0
    for e in entries:
        total += e["amount_pence"]
    return total


def _money(p: int) -> str:
    sign, p = ("-" if p < 0 else ""), abs(p)
    return f"{sign}£{p // 100:,}.{p % 100:02d}"


@router.get("/summary")
async def summary(tax_year: str = ""):
    tax_year = tax_year or tax_year_of(_dt.date.today().isoformat())
    start, end = _window(tax_year)
    held = _read()
    inside = lambda iso: start <= iso <= end  # noqa: E731
    lines = [ln for ln in held["lines"] if inside(ln["date"])]
    by_line = {ln["line_id"]: ln for ln in held["lines"]}
    live = _live(held)
    #  the two sums: over every entry of the year (a reversal carries the opposite amount), and over the lines' live
    #  confirmations; a ledger whose two sums differ, or whose entry differs from its line, is not shown
    entries = [e for e in held["entries"] if inside(e["date"])]
    per_entries = {c: _sum(e for e in entries if e["category"] == c) for c in CATEGORY_IDS}
    per_lines = {c: 0 for c in CATEGORY_IDS}
    for ln in lines:
        e = live.get(ln["line_id"])
        if e:
            per_lines[e["category"]] += ln["amount_pence"]
    mismatched = [e["entry_id"] for e in held["entries"] if e.get("line_id") not in by_line
                  or e["amount_pence"] != (1 if e.get("kind") == "confirm" else -1) * by_line[e["line_id"]]["amount_pence"]
                  or e["date"] != by_line[e["line_id"]]["date"]]
    if per_entries != per_lines or mismatched:
        raise _refused(409, "The ledger does not tie: its entries and its lines give different totals"
                            + (f" (entries {', '.join(mismatched[:5])} differ from their lines)" if mismatched else "")
                            + ", so no summary is shown. Nothing was changed.")
    confirmed = [ln for ln in lines if ln["line_id"] in live]
    waiting = [ln for ln in lines if ln["line_id"] not in live]
    income = per_entries[INCOME]
    expense_rows = []
    box = pages.SHORT_PAGES.get(tax_year, {"status": "NOT READ", "why": f"no form for {tax_year} was read"})
    box_said = {"status": box["status"], "why": box["why"]}
    for c in CATEGORIES:
        if c["category"].startswith(EXPENSE):
            expense_rows.append({"category": c["category"], "label": c["label"], "page": c["page"],
                                 "read_on": c["read_on"], "total_pence": -per_entries[c["category"]],
                                 "short_pages_box": _box_of(box, c["category"])})
    expenses = sum(r["total_pence"] for r in expense_rows)
    allowance = _figure(tax_year, "trading-allowance")
    profit_expenses = income - expenses
    compared = {"profit_with_expenses_pence": profit_expenses, "expenses_pence": expenses}
    if "pence" in allowance:
        deducted = min(allowance["pence"], max(income, 0))
        profit_allowance = income - deducted
        lower = ("equal" if profit_allowance == profit_expenses
                 else "allowance" if profit_allowance < profit_expenses else "expenses")
        compared.update({"allowance": allowance, "allowance_deducted_pence": deducted,
                         "profit_with_allowance_pence": profit_allowance, "lower": lower,
                         "rule": list(pages.ALLOWANCE_WORDS[1:]),
                         "sentence": (
                             f"On these figures both give the same profit, {_money(profit_expenses)}." if lower == "equal"
                             else f"On these figures the trading allowance gives the lower profit, "
                                  f"{_money(profit_allowance)}, against {_money(profit_expenses)} with the actual "
                                  f"expenses." if lower == "allowance"
                             else f"On these figures the actual expenses give the lower profit, {_money(profit_expenses)}, "
                                  f"against {_money(profit_allowance)} with the trading allowance.")
                         + " The page says no other expense or allowance is deducted when the allowance is claimed; "
                           "which to use is the Owner's choice."})
    else:
        compared.update({"allowance": allowance, "lower": None,
                         "sentence": "The pack records no trading allowance for this tax year, so nothing is compared."})
    rates = [_figure(tax_year, k) for k in ("class2-spt", "class2-week", "class4-lpl", "class4-upl", "class4-main",
                                            "class4-upper")]
    checks = []

    #  review 1 - EACH CHECK MAKES ITS PAGE'S OWN TEST: "more than" (registering, Class 4) or "at or above" (Class 2:
    #  the guide says "£7,105 or more"), so a figure equal to a threshold is said as the page says it; a rule read from
    #  another page than the figure's carries that page and its date
    def check(key: str, figure_pence: int, figure: str, rule: str, *, at_least: bool = False, rule_page: str = ""):
        f = _figure(tax_year, key)
        if "pence" not in f:
            checks.append(dict(f, against=figure))
            return
        meets = figure_pence >= f["pence"] if at_least else figure_pence > f["pence"]
        position = (("at or above it" if meets else "below it") if at_least
                    else ("above it" if meets else "not above it"))
        out = dict(f, against=figure, figure_pence=figure_pence, test="at or above" if at_least else "more than",
                   meets=meets, position=position, rule=rule)
        if rule_page:
            out["rule_source"] = dict(_page(rule_page), words=list(pages.NI_GUIDE_WORDS[:2]))
        checks.append(out)
    check("register-threshold", income, "gross income from the trade, confirmed",
          "more than it, the page says to register for Self Assessment")
    for basis, profit in (("with the actual expenses", profit_expenses),
                          ("with the trading allowance", compared.get("profit_with_allowance_pence"))):
        if profit is None:
            continue
        check("class4-lpl", profit, f"profit {basis}",
              "more than it, the page says Class 4 is paid on the profit above it")
        check("class2-spt", profit, f"profit {basis}",
              "at or above it, the guide says Class 2 contributions are treated as having been paid (the guide's rule, "
              "read for the tax year 2026 to 2027)", at_least=True, rule_page="ni-guide")
    deadlines = []
    for d in pages.DEADLINES.get(tax_year, ({"what": "Every Self Assessment deadline", "date": None,
                                             "status": "NOT READ", "page": "deadlines",
                                             "why": f"no page read on {pages.READ_ON} states them for {tax_year}"},)):
        deadlines.append(dict(d, **_page(d["page"])))
    shown = {"income": income, "personal": per_entries[PERSONAL], "transfer": per_entries[TRANSFER]}
    return {
        "tax_year": tax_year, "from": start, "to": end,
        "counted": "confirmed entries only; a line waiting for the Owner's category is not counted",
        "income": {"category": INCOME, "label": "Income from the trade", "total_pence": income,
                   "short_pages_box": _box_of(box, INCOME)},
        "expenses": expense_rows, "expenses_total_pence": expenses,
        "not_on_the_pages": {"personal_pence": shown["personal"], "transfer_pence": shown["transfer"]},
        "allowance_compared": compared,
        "checks": checks, "rates": rates, "deadlines": deadlines,
        "short_pages": dict(_page("short-pages"), words=pages.SHORT_PAGES_WORDS, box=box_said),
        "boxes": _boxes(box, income, expense_rows, compared),
        "tie_out": {
            "lines": {"count": len(lines), "total_pence": _sum(lines)},
            "confirmed": {"count": len(confirmed), "total_pence": _sum(confirmed)},
            "waiting": {"count": len(waiting), "total_pence": _sum(waiting)},
            "entries": {"count": len(entries), "total_pence": _sum(entries)},
            "by_category_pence": per_entries,
            "ties": (_sum(confirmed) + _sum(waiting) == _sum(lines)
                     and sum(per_entries.values()) == _sum(confirmed) == _sum(entries)),
        },
        "waiting": (f"{len(waiting)} line(s) of this tax year wait for the Owner's category and are not counted."
                    if waiting else "No line of this tax year waits for the Owner's category."),
        "pages": [dict(_page(pid), id=pid) for pid in pages.PAGES],
        "computes": "No tax is computed: the totals, the thresholds and the deadlines are shown as the pages give them.",
        "said": SAID,
    }


# ── W1693 (part 2): the short pages' boxes, the checklist, the deadlines calendar and the company pack ─────────────

def _slug(category: str) -> str:
    return category[len(EXPENSE):] if category.startswith(EXPENSE) else category


def _box_of(box: dict, category: str) -> dict:
    """W1693 - the box of the short pages a category's total goes in: for a tax year whose form was read, its boxes by
    the pack's mapping, their labels as reported and why; for one whose form was not read, NOT READ with why."""
    said = {"status": box["status"], "why": box["why"]}
    if box["status"] != "READ":
        return said
    boxes = list(box["map"][_slug(category)])
    said.update(boxes=boxes, labels=[box["labels"][b] for b in boxes], reason=box["reasons"][_slug(category)],
                mapping=box["mapping"])
    if len(boxes) > 1:
        said["split"] = box["split"]
    return said


_BOX_ORDER = [b for b, _label in pages.SA103S_BOXES_2025_26]
_EXPENSE_BOXES = _BOX_ORDER[_BOX_ORDER.index("11"):_BOX_ORDER.index("20") + 1]


def _row(box: dict, number: str, pence, said: str, sources=()) -> dict:
    """A box with its figure; review 1: with what the notes say of it, where they say more than its label."""
    row = {"box": number, "label": box["labels"][number], "pence": pence, "from": list(sources), "said": said}
    if box.get("notes_say", {}).get(number):
        row["notes"] = box["notes_say"][number]
    return row


def _net(box: dict, profit: int, basis: str) -> list:
    """Boxes 21 and 22: the profit on a basis as the summary gives it (the income less what the basis deducts), in box
    21 when above nought and box 22 when below; nought in neither."""
    if profit > 0:
        return [_row(box, "21", profit, f"{_money(profit)}: the profit {basis}, above nought"),
                _row(box, "22", None, f"nothing: the profit {basis} is above nought")]
    if profit < 0:
        return [_row(box, "21", None, f"nothing: the profit {basis} is below nought"),
                _row(box, "22", -profit, f"{_money(-profit)}: the profit {basis}, below nought, as a loss")]
    return [_row(box, n, None, f"nothing: the profit {basis} is nought") for n in ("21", "22")]


def _boxes(box: dict, income: int, expense_rows: list, compared: dict) -> dict:
    """W1693 - the short pages' boxes with their figures, for a tax year whose form was read; for any other, NOT READ
    and no box. On the two bases the summary compares: with the actual expenses (boxes 9, 11 to 20, and 21 or 22) and
    with the trading allowance (boxes 9, 10.1, and 21 or 22: the allowance page says no other expense or allowance is
    deducted when it is claimed). An expense box is given its own figure where the categories mapped to it are its
    alone; boxes a category spans are given their categories' total together. Review 2: box 9 (the turnover) gets
    no figure in a year whose confirmed income is below nought. Integer pence; no tax is computed."""
    if box["status"] != "READ":
        return {"status": box["status"], "why": box["why"]}
    by = {_slug(r["category"]): r["total_pence"] for r in expense_rows}
    expenses = sum(by.values())
    #  review 2 - box 9 is the turnover, the takings: a year whose confirmed income is below nought (refunds of sales
    #  above the year's takings) gives it no figure, since no page read says how such a year is entered; the income is
    #  said, and boxes 21 and 22 stay the summary's profit
    nine = (_row(box, "9", income, f"{_money(income)}: the income from the trade, confirmed", [INCOME]) if income >= 0
            else _row(box, "9", None, f"nothing: the income from the trade confirmed for this year is {_money(income)}, "
                                      f"below nought (refunds above the takings), and box 9 is the turnover; no page "
                                      f"read says how such a year is entered, so the pack gives box 9 no figure and "
                                      f"the Owner checks it with HMRC", [INCOME]))
    head = [nine, _row(box, "10", None, "nothing: the pack keeps no category for any other business income")]
    rows, groups = [], []
    for numbers, slugs in pages.BOX_GROUPS:
        cats = [EXPENSE + s for s in slugs]
        total = sum(by[s] for s in slugs)
        named = ", ".join(LABELS[c] for c in cats)
        if len(numbers) == 1:
            rows.append(_row(box, numbers[0], total, f"{_money(total)}: {named}", cats))
            continue
        together = f"boxes {', '.join(numbers[:-1])} and {numbers[-1]} together"
        #  review 2 - a group of several categories is said as theirs, with the boxes they share
        shared = [n for n in numbers if sum(n in box["map"][s] for s in slugs) > 1]
        why = (box["group"]["several"].format(shared=f"box {shared[0]}" if len(shared) == 1 else
                                              f"boxes {', '.join(shared[:-1])} and {shared[-1]}")
               if len(slugs) > 1 else box["group"]["one"])
        groups.append({"boxes": list(numbers), "pence": total, "from": cats,
                       "said": f"{_money(total)} for {together}: {named}. {why}"})
        rows += [_row(box, n, None, f"with {together}: {_money(total)}", cats) for n in numbers]
    rows.sort(key=lambda r: _BOX_ORDER.index(r["box"]))
    actual = (head + [_row(box, "10.1", None, "nothing on this basis: the actual expenses are deducted instead")]
              + rows + [_row(box, "20", expenses, f"{_money(expenses)}: every allowable expense, confirmed",
                             [r["category"] for r in expense_rows])]
              + _net(box, compared["profit_with_expenses_pence"], "with the actual expenses"))
    bases = [{"basis": "with the actual expenses", "rows": actual}]
    if "profit_with_allowance_pence" in compared:
        deducted = compared["allowance_deducted_pence"]
        bases.append({"basis": "with the trading allowance", "rows": (
            head + [_row(box, "10.1", deducted, f"{_money(deducted)}: the trading allowance deducted, if the Owner "
                                                f"claims it")]
            + [_row(box, n, None, "nothing on this basis: no other expense or allowance is deducted when the allowance "
                                  "is claimed, the allowance page says") for n in _EXPENSE_BOXES]
            + _net(box, compared["profit_with_allowance_pence"], "with the trading allowance"))})
    rule = pages.SA103S_BOX20_ONLY
    below = income < rule["pence"]
    #  review 1 - not below the edge, the form's rule as reported does not apply, and the pack does not split a
    #  category, so the boxes it gives together are said as given together, for the Owner to divide
    together = " and ".join(f"boxes {', '.join(g['boxes'][:-1])} and {g['boxes'][-1]}" for g in groups)
    box20 = dict(rule, **_page(rule["page"]), against="income from the trade, confirmed", figure_pence=income,
                 test="below", meets=below, position="below it" if below else "not below it",
                 said=(f"Income from the trade {_money(income)} is {'below' if below else 'not below'} "
                       f"{_money(rule['pence'])}: " + (f"the notes say “{rule['words']}” (as the Owner's local "
                                                       f"session read them)." if below else
                                                       "the notes' rule lets box 20 alone stand only below it, so it "
                                                       "does not apply at this income: the pack gives each "
                                                       "expense box its own figure"
                                                       + (f" but {together}, which it gives together, for the Owner to "
                                                          f"divide by the lines' descriptions, since it does not split a "
                                                          f"category" if together else "") + ".")))
    return {"status": box["status"], "why": box["why"], "form": _page(box["form"]), "notes": _page(box["notes"]),
            "mapping": box["mapping"], "bases": bases, "groups": groups, "box20_only": box20,
            "notes_general": box.get("notes_general"),
            "computes": "No tax is computed: each box is given the pack's totals, as the summary shows them."}


def _today() -> str:
    """The machine's date, read at each call."""
    return _dt.date.today().isoformat()


def _ruled(rid: str) -> dict:
    return dict(pages.RULINGS[rid], id=rid)


def _sourced(rec: dict) -> dict:
    """W1693 - one of part 2's records with its source said: its page (the address, the title and the date it was
    read), the Owner's ruling it rests on, or NOT READ with why."""
    out = {k: v for k, v in rec.items() if k not in ("page", "ruling", "figures", "rules", "not_read")}
    if rec.get("page"):
        out.update(_page(rec["page"]))
    if rec.get("ruling"):
        out["ruling"] = _ruled(rec["ruling"])
    for k in ("figures", "rules"):
        if k in rec:
            out[k] = [_sourced(x) for x in rec[k]]
    if "not_read" in rec:
        out["not_read"] = ([_page(pid) for pid in rec["not_read"]] if isinstance(rec["not_read"], tuple)
                           else rec["not_read"])
    return out


def _untied(held: dict) -> None:
    """W1693 - as the summary refuses a ledger that does not tie, so does part 2, before anything is said: an entry that
    differs from its line, or (review 1) a tax year whose entries and whose lines' live confirmations give any category
    different totals, the summary's own test, made for every tax year the ledger holds (a duplicated confirmation, or a
    reversal that answers no entry, ties entry by entry and not in sum)."""
    by_line = {ln["line_id"]: ln for ln in held["lines"]}
    bad = [e["entry_id"] for e in held["entries"] if e.get("line_id") not in by_line
           or e["amount_pence"] != (1 if e.get("kind") == "confirm" else -1) * by_line[e["line_id"]]["amount_pence"]
           or e["date"] != by_line[e["line_id"]]["date"]]
    if bad:
        raise _refused(409, f"The ledger does not tie (entries {', '.join(bad[:5])} differ from their lines), so "
                            f"nothing is said of what is due. Nothing was changed.")
    live = _live(held)
    by_entries, by_lines = {}, {}
    for e in held["entries"]:
        key = (tax_year_of(e["date"]), e["category"])
        by_entries[key] = by_entries.get(key, 0) + e["amount_pence"]
    for ln in held["lines"]:
        e = live.get(ln["line_id"])
        if e:
            key = (tax_year_of(ln["date"]), e["category"])
            by_lines[key] = by_lines.get(key, 0) + ln["amount_pence"]
    differ = {key for key in set(by_entries) | set(by_lines) if by_entries.get(key, 0) != by_lines.get(key, 0)}
    years = sorted({y for y, _c in differ})
    if years:
        raise _refused(409, f"The ledger does not tie: its entries and its lines give different totals for "
                            f"{', '.join(years)}, so nothing is said of what is due. Nothing was changed.")


def _year_income(held: dict, tax_year: str) -> dict:
    """W1693 - a tax year's confirmed income from the trade, from what the Owner entered, summed twice (over the
    year's entries and over its lines' live confirmations); a ledger whose two sums differ is refused."""
    start, end = _window(tax_year)
    live = _live(held)
    by_entries = _sum(e for e in held["entries"] if start <= e["date"] <= end and e["category"] == INCOME)
    by_lines, waiting = 0, 0
    for ln in held["lines"]:
        if not start <= ln["date"] <= end:
            continue
        e = live.get(ln["line_id"])
        if e is None:
            waiting += 1
        elif e["category"] == INCOME:
            by_lines += ln["amount_pence"]
    if by_entries != by_lines:
        raise _refused(409, f"The ledger does not tie: the income of {tax_year} is {_money(by_entries)} over its "
                            f"entries and {_money(by_lines)} over its lines, so nothing is said of what is due. "
                            f"Nothing was changed.")
    return {"income_pence": by_entries, "waiting": waiting}


_REGISTER_WHAT = "Tell HMRC you need to complete a return (register for Self Assessment)"


def _register(held: dict, tax_year: str) -> dict:
    """W1693 - whether, on the ledger's confirmed income, the year's gross trading income is more than the threshold
    the allowance page gives (its own test), and by when the page says to register."""
    got = _year_income(held, tax_year)
    income, f = got["income_pence"], _figure(tax_year, "register-threshold")
    out = {"tax_year": tax_year, "income_pence": income, "waiting": got["waiting"], "threshold": f}
    wait = (f" {got['waiting']} line(s) of the year wait for the Owner's category and are not counted."
            if got["waiting"] else "")
    if "pence" not in f:
        out["said"] = (f"Confirmed income from the trade for {tax_year}: {_money(income)}; the pack records no "
                       f"threshold for {tax_year}, so nothing is said of registering.{wait}")
        return out
    meets = income > f["pence"]
    by = [d for d in pages.DEADLINES.get(tax_year, ()) if d["what"].startswith(_REGISTER_WHAT) and d.get("date")]
    reg = dict(by[0], **_page(by[0]["page"])) if by else None
    out.update(test="more than", meets=meets, position="above it" if meets else "not above it", register_by=reg)
    out["said"] = (f"Confirmed income from the trade for {tax_year}: {_money(income)}, {out['position']} "
                   f"({_money(f['pence'])}): "
                   + ((f"more than it, the page says to register for Self Assessment, by {reg['date']}." if reg else
                       "more than it, the page says to register for Self Assessment.") if meets else
                      "the threshold is not passed on these figures, and the Owner's ruling takes no action until the "
                      "year's trading income nears it.") + wait)
    return out


def _years(held: dict) -> list:
    return sorted(set(pages.TAX_YEARS) | {tax_year_of(ln["date"]) for ln in held["lines"]})


def _income_seen(held: dict) -> dict:
    """W1693 - whether the Owner has confirmed any income from the trade, in any year: the lines paid in that are
    confirmed as income, and the earliest date among them."""
    live = _live(held)
    got = sorted(ln["date"] for ln in held["lines"] if ln["amount_pence"] > 0
                 and (live.get(ln["line_id"]) or {}).get("category") == INCOME)
    return {"count": len(got), "earliest": got[0] if got else None}


def _seen_said(seen: dict, then: str) -> str:
    if not seen["count"]:
        return "No line of the ledger is confirmed as income from the trade yet."
    return (f"{seen['count']} line(s) paid in are confirmed as income from the trade, the earliest dated "
            f"{seen['earliest']}: {then}")


@router.get("/checklist")
async def checklist():
    """W1693 - the checklist the Owner works through: each item with when and how, its pages and the dates they were
    read (or NOT READ), the ruling it rests on, and what the ledger says of it. Nothing on it is done by the platform,
    and it keeps no tick."""
    held = _read()
    _untied(held)
    seen = _income_seen(held)
    items = []
    for it in pages.CHECKLIST:
        item = _sourced(it)
        if it["id"] == "self-assessment":
            item["from_the_ledger"] = [_register(held, y) for y in _years(held)]
        elif it["id"] == "own-check":
            item["from_the_ledger"] = dict(seen, said=_seen_said(
                seen, "the ruling puts this check before any trading income, so it is due now if it has not been made."))
        items.append(item)
    return {"items": items, "kept": pages.CHECKLIST_KEPT, "said": SAID}


@router.get("/calendar")
async def calendar():
    """W1693 - the deadlines calendar for the Owner's own install: every date the pages read gave, each with its page
    and the date it was read, in date order, said as passed or to come on the machine's date; what the pages give no
    date for, and the ruling's events, undated; what was not read, NOT READ; and, from the ledger, whether each year's
    threshold for registering is passed. Read here only: no reminder is sent."""
    held = _read()
    _untied(held)
    today = _today()
    dated, undated, not_read = [], [], []
    for y in pages.TAX_YEARS:
        for d in pages.DEADLINES[y]:
            rec = dict(d, tax_year=y, **_page(d["page"]))
            if d.get("date"):
                rec["when"] = "passed" if d["date"] < today else ("today" if d["date"] == today else "to come")
                dated.append(rec)
            elif d.get("status") == "NOT READ":
                not_read.append(rec)
            else:
                undated.append(rec)
    dated.sort(key=lambda r: (r["date"], r["tax_year"]))
    undated += [_sourced(u) for u in pages.UNDATED]
    not_read.append(dict(pages.CALENDAR_NOT_READ))
    return {"on": today, "dated": dated, "undated": undated, "not_read": not_read,
            "registering": [_register(held, y) for y in pages.TAX_YEARS], "reminders": pages.REMINDERS, "said": SAID}


@router.get("/company-pack")
async def company_pack():
    """W1693 - the company pack, drafted and held: what incorporating would take (docs/business/FORMATION_WORKPACK.md),
    each cost with its page and the date it was read, behind the four triggers of the Owner's ruling R4, with the
    trigger check the Owner reads. The platform acts on none of it."""
    held = _read()
    _untied(held)
    seen = _income_seen(held)
    triggers = []
    for t in pages.COMPANY_TRIGGERS:
        rec = _sourced(t)
        reads = pages.TRIGGER_READS[t["n"]]
        rec["reads"] = (_seen_said(seen, "a customer's first payment is this trigger, so the Owner reads it now.")
                        if reads == "ledger" else reads)
        triggers.append(rec)
    recorded = pages.TRIGGERS_RECORDED
    check = (f"As recorded on {recorded['on']} ({recorded['by']}): {recorded['recorded']}. "
             + ("The ledger now holds income from the trade confirmed by the Owner, so the first trigger is the "
                "Owner's to read again." if seen["count"] else "The ledger holds no income from the trade confirmed by "
                                                                "the Owner."))
    return {"held": pages.COMPANY_HELD, "ruling": _ruled("R4"), "source": pages.WORKPACK,
            "source_plain": pages.WORKPACK_PLAIN, "triggers": triggers,         # W2704 - the page's words for it
            "recorded": recorded, "trigger_check": check, "takes": [_sourced(x) for x in pages.COMPANY_TAKES],
            "steps": [_sourced(s) for s in pages.COMPANY_STEPS],
            "contents": [{"what": w, "held": h} for w, h in pages.COMPANY_CONTENTS],
            "deadlines": _page("company-deadlines"), "said": SAID}
