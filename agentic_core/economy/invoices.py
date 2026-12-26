"""INVOICES AND BILLS BETWEEN REGISTERED ENTITIES (W1804, P5.9 clause 2; OWNER RULING 2026-10-12). Virtual WST only.

An invoice is raised by one registered entity on another. It is a DRAFT until a person approves it, and is the
payer's bill from that moment; an approved invoice is never edited. A second invoice with the same issuer, payer and
number is refused (the same invoice sent twice is one invoice), and so is a second for a contract that already has
one. It is settled only through the existing transfer between the two entities (transfers.record_transfer), whose
memo carries the invoice's number, held at Change Control for a person's decision whatever its size; the transfer's
id is kept on the invoice's claim, so a repeated settlement completes the same transfer and never makes a second. It
reads "settled" only when that transfer's debit is found in the payer's ledger (transfers.debit_posted), never because
a request or a stored field said so.

THE BOUNDARY (ruling 6 of 2026-10-12, kept on 2026-11-22): no party outside the Owner's own registered entities is named
on an invoice until sign-in is on. With sign-in off the approver is whoever sends the decision, and the answer says so.
No tax or VAT is computed (VAT reads "not_determined", the pricing invariant 2); no amount is computed that a person
did not enter (each line's amount and the total are entered, and the total is checked against the lines); nothing
reaches a payment rail; REAL_MONEY_ENABLED is never read as on.

The store (economy_invoices.json under the data root) is read strictly and written whole under its lock.
"""
from __future__ import annotations

import decimal as _decimal
import math
import re
import time
import uuid
from typing import Any, Callable, Dict, List, Optional

from agentic_core.config import StoreUnavailable, atomic_write_json, data_path, read_json_strict, store_lock

STATES = ("draft", "approved", "settlement_held", "settled")
VAT = "not_determined"
CURRENCY = "WST (virtual)"
APPROVER_UNNAMED = "whoever sent the decision (sign-in is off, so no person is named)"
OWN_ONLY = ("Until sign-in is on, an invoice names only the Owner's own registered entities: no party outside them is "
            "named on one.")
SETTLED_FROM = ("an invoice reads settled only when its transfer's debit is found in the payer's ledger, never because "
                "a request or a stored field says so")
_ID = re.compile(r"^inv-[0-9a-f]{10}$")
_NUMBER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9/._-]{0,39}$")
_MEMO = re.compile(r"^invoice (?P<number>\S+) \((?P<id>inv-[0-9a-f]{10})\) settlement$")
LINE_LIMIT = 50
TEXT_LIMIT = 200
AMOUNT_LIMIT = 1e9


class InvoiceRefused(ValueError):
    """An invoice act refused, with the status its route answers; nothing was written."""

    def __init__(self, status: int, why: str):
        super().__init__(why)
        self.status = status


def _path():
    return data_path("economy_invoices.json")


def _read() -> Dict[str, Any]:
    doc = read_json_strict(_path(), {"invoices": {}}, expect=dict)
    if not isinstance(doc.get("invoices"), dict):
        raise StoreUnavailable(_path(), "its 'invoices' is not a map of invoices")
    return doc


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def memo_of(inv: Dict[str, Any]) -> str:
    """The settlement transfer's memo: it carries the invoice's number and id."""
    return f"invoice {inv['number']} ({inv['invoice_id']}) settlement"


def _lines(lines: Any, total: Any) -> tuple:
    """The lines as entered, each a description and an amount in virtual WST, and the total as entered, checked
    against them: nothing here computes an amount a person did not enter."""
    if not isinstance(lines, list) or not 1 <= len(lines) <= LINE_LIMIT:
        raise InvoiceRefused(422, f"An invoice has 1 to {LINE_LIMIT} lines, each a description and an amount_wst. "
                                  f"Nothing was written.")
    out = []
    for i, ln in enumerate(lines, 1):
        if not isinstance(ln, dict) or set(ln) - {"description", "amount_wst"}:
            raise InvoiceRefused(422, f"Line {i} is a description and an amount_wst only. Nothing was written.")
        d = " ".join(str(ln.get("description") or "").split())
        if not d or len(d) > TEXT_LIMIT:
            raise InvoiceRefused(422, f"Line {i} says what it is for, in at most {TEXT_LIMIT} characters. Nothing was "
                                      f"written.")
        a = _entered(ln.get("amount_wst"))
        if a is None or not 0 < a <= AMOUNT_LIMIT:
            raise InvoiceRefused(422, (f"Line {i}'s amount_wst is a positive number of virtual WST with at most two "
                                       f"decimal places, up to {AMOUNT_LIMIT:,.0f}. Nothing was written."))
        from agentic_core.economy.not_for_sale import source_text_refusal      # G152: the Qur'an's text is never billed
        why = source_text_refusal(d)
        if why:
            raise InvoiceRefused(422, f"Line {i} is refused: {why}. Nothing was written.")
        out.append({"description": d, "amount_wst": float(a)})
    from agentic_core.economy.not_for_sale import source_text_refusal as _whole
    why = _whole(" ".join(x["description"] for x in out))                  # review 1 of G152: nor in parts across the lines
    if why:
        raise InvoiceRefused(422, f"The lines are refused read together: {why}. Nothing was written.")
    t = _entered(total)
    if t is None:
        raise InvoiceRefused(422, ("The invoice's total_wst is entered, as each line's amount is: a number of virtual "
                                   "WST with at most two decimal places. Nothing was written."))
    summed = sum((_decimal.Decimal(str(x["amount_wst"])) for x in out), _decimal.Decimal(0))
    if t != summed:
        #  review 1 (M28) - the total is the figure the person typed, and it must BE the lines' sum: no tolerance, so
        #  no figure the person did not type is kept in its place
        raise InvoiceRefused(422, (f"The total entered ({t} WST) is not the sum of the lines entered ({summed} WST). "
                                   f"Nothing was written."))
    return out, float(summed)


def _entered(a: Any):
    """review 1 (M28) - an amount as the person typed it, as a Decimal, or None: a number (never a bool or text),
    finite, with at most two decimal places, never rounded into one. An integer too large for a float (10**400) is
    refused here, before any float is made of it, rather than failing the request."""
    if isinstance(a, bool) or not isinstance(a, (int, float)):
        return None
    if isinstance(a, int) and abs(a) > AMOUNT_LIMIT:
        return None
    if isinstance(a, float) and not math.isfinite(a):
        return None
    d = _decimal.Decimal(str(a))
    if d.as_tuple().exponent < -2:
        return None
    return d


def parties(issuer: str, payer: str) -> Dict[str, Any]:
    """Both entities are on the roster of living entities, read now; any other party is refused with why."""
    if not issuer or not payer:
        raise InvoiceRefused(422, "An invoice names its issuer_vsb and its payer_vsb. Nothing was written.")
    if issuer == payer:
        raise InvoiceRefused(422, "An entity does not invoice itself. Nothing was written.")
    from agentic_core.economy.living_vsbs import _load as _roster
    roster = _roster()                                   # strict: StoreUnavailable when it cannot be read whole
    for role, v in (("issuer", issuer), ("payer", payer)):
        if v not in roster:
            raise InvoiceRefused(409, (f"'{str(v)[:60]}' is not a registered entity on the roster, so it is not named on "
                                       f"an invoice as its {role}. {OWN_ONLY} Nothing was written."))
    return {"issuer_vsb": issuer, "payer_vsb": payer}


def raise_invoice(issuer: str, payer: str, number: Any, lines: Any, total: Any, contract_id: Optional[str],
                  who: str) -> Dict[str, Any]:
    """A draft invoice, kept under the store's lock. The same invoice sent twice is the one invoice; a second with the
    same issuer, payer and number but other lines, or a second for the same contract, is refused."""
    num = str(number or "").strip()
    if not _NUMBER.fullmatch(num):
        raise InvoiceRefused(422, "An invoice's number is 1 to 40 letters, digits or / . _ - . Nothing was written.")
    cid = str(contract_id).strip() if contract_id not in (None, "") else None
    if cid is not None and not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", cid):
        raise InvoiceRefused(422, "A contract id is 1 to 64 letters, digits or _ . - . Nothing was written.")
    ls, summed = _lines(lines, total)
    parties(issuer, payer)
    with store_lock(_path()):
        doc = _read()
        held = doc["invoices"]
        same = [i for i in held.values() if (i.get("issuer_vsb"), i.get("payer_vsb"), i.get("number")) ==
                (issuer, payer, num)]
        if same:
            s = same[0]
            if s.get("lines") == ls and s.get("contract_id") == cid:
                return {**s, "already_raised": True}
            raise InvoiceRefused(409, (f"Invoice number {num} from {issuer} to {payer} already exists ({s['invoice_id']}), "
                                       f"with other lines: a second invoice with the same number is refused. Nothing "
                                       f"was written."))
        if cid is not None:
            other = next((i for i in held.values() if i.get("contract_id") == cid), None)
            if other:
                raise InvoiceRefused(409, (f"Contract {cid} already has an invoice ({other['invoice_id']}, number "
                                           f"{other.get('number')}): a second is refused. Nothing was written."))
        inv = {"invoice_id": f"inv-{uuid.uuid4().hex[:10]}", "issuer_vsb": issuer, "payer_vsb": payer, "number": num,
               "contract_id": cid, "lines": ls, "total_wst": summed, "currency": CURRENCY, "vat": VAT,
               "state": "draft", "raised_by": who, "raised_at": _now()}
        held[inv["invoice_id"]] = inv
        atomic_write_json(_path(), doc)
    return dict(inv)


def get(invoice_id: str) -> Dict[str, Any]:
    if not _ID.fullmatch(str(invoice_id or "")):
        raise InvoiceRefused(404, f"No invoice '{str(invoice_id)[:40]}' is recorded.")
    inv = _read()["invoices"].get(invoice_id)
    if not isinstance(inv, dict):
        raise InvoiceRefused(404, f"No invoice '{invoice_id}' is recorded.")
    return dict(inv)


def _mutate(invoice_id: str, change) -> Dict[str, Any]:
    with store_lock(_path()):
        doc = _read()
        inv = doc["invoices"].get(invoice_id) if _ID.fullmatch(str(invoice_id or "")) else None
        if not isinstance(inv, dict):
            raise InvoiceRefused(404, f"No invoice '{str(invoice_id)[:40]}' is recorded.")
        out = change(inv)
        atomic_write_json(_path(), doc)
        return dict(out if isinstance(out, dict) else inv)


def edit(invoice_id: str, lines: Any, total: Any, who: str) -> Dict[str, Any]:
    """A draft's lines changed; an approved invoice is never edited (409, nothing written)."""
    ls, summed = _lines(lines, total)

    def _f(inv):
        if inv.get("state") != "draft":
            raise InvoiceRefused(409, (f"Invoice {invoice_id} is {inv.get('state')}: an approved invoice is never edited. "
                                       f"Nothing was written."))
        inv.update({"lines": ls, "total_wst": summed, "edited_by": who, "edited_at": _now()})
    return _mutate(invoice_id, _f)


def approve(invoice_id: str, who: str, basis: str) -> Dict[str, Any]:
    """A person's decision: the draft becomes the payer's bill. A second approval changes nothing."""
    def _f(inv):
        if inv.get("state") != "draft":
            raise InvoiceRefused(409, f"Invoice {invoice_id} is {inv.get('state')}, not a draft. Nothing was written.")
        why = held(inv, paying=True)                         # G165 (FU-3441): one drafted before the rule
        if why:
            raise InvoiceRefused(409, f"Not approved. {why['said']}")
        inv.update({"state": "approved", "approved_by": who, "approved_at": _now(), "approved_basis": basis})
    return _mutate(invoice_id, _f)


def claim(invoice_id: str, token: str, stale_after: float = 120.0) -> Dict[str, Any]:
    """The settlement's claim, under the store's lock: the transfer id an earlier attempt kept is REUSED, so a repeat
    completes the same transfer. A live claim of another request is refused (409)."""
    out: Dict[str, Any] = {}

    def _f(inv):
        if inv.get("state") == "settled":
            out["state"] = "settled"
            return inv
        if inv.get("state") not in ("approved", "settlement_held"):
            raise InvoiceRefused(409, (f"Invoice {invoice_id} is {inv.get('state')}: only an approved invoice is "
                                       f"settled. Nothing was paid."))
        cl = inv.get("settling") if isinstance(inv.get("settling"), dict) else {}
        if _reads_as(inv)["reads"] != "settled":             # G165 (FU-3441): not paid, unless an attempt already debited it
            why = held(inv, paying=True)
            if why:
                raise InvoiceRefused(409, f"Nothing was paid. {why['said']}")
        if cl.get("claim") and time.time() - float(cl.get("at_epoch") or 0) < stale_after:
            raise InvoiceRefused(409, (f"A settlement of invoice {invoice_id} is already in progress (since "
                                       f"{cl.get('at')}): this request paid nothing. Settle again when it has finished."))
        xid = cl.get("transfer_id") or f"xfer-{uuid.uuid4().hex[:10]}"
        inv["settling"] = {"claim": token, "transfer_id": xid, "at": _now(), "at_epoch": time.time()}
        out.update({"state": "claimed", "transfer_id": xid})
        return inv
    inv = _mutate(invoice_id, _f)
    return {**out, "invoice": inv}


def release(invoice_id: str, token: str, **put) -> Dict[str, Any]:
    """The claim given up (its transfer id kept, so the next settlement asks the payer's ledger first), with what this
    attempt came to."""
    def _f(inv):
        cl = inv.get("settling")
        if isinstance(cl, dict) and cl.get("claim") == token:
            cl["claim"], cl["at_epoch"] = None, 0
        inv.update(put)
    return _mutate(invoice_id, _f)


def _payer_posting(inv: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The settlement transfer's debit in the payer's ledger, read strictly, or None when there is none."""
    from agentic_core.economy import transfers as _tr
    xid = ((inv.get("settling") or {}).get("transfer_id")) if isinstance(inv.get("settling"), dict) else None
    if not xid:
        return None
    path = _tr._ledger_path(inv["payer_vsb"])
    if not path.exists():
        return None
    return next((p for p in _tr._read_ledger_strict(path).get("postings", []) if _tr._posting_names(p, xid)), None)


def read(invoice_id: str) -> Dict[str, Any]:
    """The invoice as it reads now: settled only when its transfer's debit is in the payer's ledger; a stored state
    of settled with no such posting reads as not settled, and says why."""
    inv = get(invoice_id)
    return {**inv, **reads_as(inv)}


def _contract_of(inv: Dict[str, Any]) -> Any:
    """The contract an invoice bills, or None when it names none that is kept. Raises when the contracts cannot be read."""
    if not inv.get("contract_id"):
        return None
    from agentic_core.api.economy import _read_contracts
    return next((c for c in _read_contracts() if c.get("id") == inv["contract_id"]), None)


def held(inv: Dict[str, Any], paying: bool = False) -> Optional[Dict[str, Any]]:
    """G165 (FU-3441) - why an invoice that carries the Qur'an's sourced text is held, or None. Read whole, whatever field
    holds it; and the contract it bills is read with it (second review: "work as agreed" paid for a held contract). Where
    that contract cannot be read, a payment or an approval waits and a reading says nothing about it."""
    from agentic_core.economy.not_for_sale import held as _held
    #  the lines' own words first and together, so a verse in parts across them is read as one; then every other text
    lines = [x.get("description") for x in inv.get("lines") or [] if isinstance(x, dict)]
    why = _held(lines) or _held(inv)
    if why is not None:
        return why
    try:
        contract = _contract_of(inv)
    except Exception as e:                       # noqa: BLE001 - not known: nothing is paid or approved on it
        if not paying:
            return None
        raise InvoiceRefused(503, (f"The contract this invoice bills could not be read ({type(e).__name__}), so whether it is "
                                   f"held is not known. Nothing was written and nothing was paid.")) from None
    return _held(contract) if contract else None


def reads_as(inv: Dict[str, Any]) -> Dict[str, Any]:
    """How it reads now, and, for one approved before the rule that carries the Qur'an's text, that it is held and why:
    the sentence stands in reads_basis, which every page that shows an invoice draws."""
    out, why = _reads_as(inv), held(inv)
    return out if why is None else {**out, "not_for_sale": why, "reads_basis": f"{out['reads_basis']}. {why['said']}"}


def _reads_as(inv: Dict[str, Any]) -> Dict[str, Any]:
    try:
        posting = _payer_posting(inv)
    except Exception as e:                       # noqa: BLE001 - said, never read as either answer
        return {"reads": "not known", "reads_basis": (f"the payer's ledger could not be read ({type(e).__name__}), so "
                                                      f"whether this invoice is settled is not known")}
    if posting is not None:
        return {"reads": "settled", "settled_by_posting": posting.get("posting_id"),
                "reads_basis": f"its transfer's debit is in the payer's ledger ({SETTLED_FROM})"}
    if inv.get("state") == "settled":
        return {"reads": "not settled", "reads_basis": ("it is marked settled, and no debit of its transfer is in the "
                                                        f"payer's ledger, so it is not settled ({SETTLED_FROM})")}
    return {"reads": inv.get("state"), "reads_basis": SETTLED_FROM}


def listing(vsb_ids: Optional[set] = None) -> List[Dict[str, Any]]:
    """Every invoice (or those naming one of `vsb_ids` as issuer or payer), each as it reads now."""
    rows = []
    for inv in _read()["invoices"].values():
        if vsb_ids is not None and not ({inv.get("issuer_vsb"), inv.get("payer_vsb")} & vsb_ids):
            continue
        rows.append({**inv, **reads_as(inv)})
    return sorted(rows, key=lambda r: str(r.get("raised_at")))


def reconcile(keep: Optional[Callable[[Any], bool]] = None) -> Dict[str, Any]:
    """W1804 (the first of the four rulings, extended to invoices) - the three ways the books and the invoices can
    disagree, each named: (a) an invoice marked settled whose transfer's debit is not in the payer's ledger; (b) a
    settlement debit whose memo names an invoice no invoice holds; (c) an invoice whose amount differs from its debit.
    Read only: nothing is written."""
    from agentic_core.economy import ledger as _led
    from agentic_core.economy import transfers as _tr
    held = _read()["invoices"]
    #  review 2 of G08 (FU-2644) - `keep` (owner_ids.listed): an invoice or a ledger naming a customer business is read,
    #  named and counted only for a caller who reaches it
    if keep is not None:
        held = {k: v for k, v in held.items() if keep(v)}
    marked_settled_no_posting, amount_differs, unreadable = [], [], []
    for inv in held.values():
        try:
            p = _payer_posting(inv)
        except Exception:                         # noqa: BLE001 - named, never skipped silently
            unreadable.append(inv.get("payer_vsb"))
            continue
        if inv.get("state") == "settled" and p is None:
            marked_settled_no_posting.append({"invoice_id": inv["invoice_id"], "number": inv.get("number"),
                                              "payer_vsb": inv.get("payer_vsb")})
        if p is not None and abs(round(float(p.get("amount") or 0), 2) - round(float(inv.get("total_wst") or 0), 2)) > 0.004:
            amount_differs.append({"invoice_id": inv["invoice_id"], "number": inv.get("number"),
                                   "invoice_wst": inv.get("total_wst"), "posting_wst": p.get("amount"),
                                   "posting_id": p.get("posting_id")})
    names_no_invoice = []
    for f in sorted(_led._STORE.glob("*_ledger.json")):
        vsb = f.name[: -len("_ledger.json")]
        if keep is not None and not keep(vsb):
            continue
        try:
            ps = _tr._read_ledger_strict(f).get("postings", [])
        except Exception:                         # noqa: BLE001 - named
            unreadable.append(vsb)
            continue
        for p in ps:
            if not (isinstance(p, dict) and p.get("debit") == "transfer_out"):
                continue
            tail = str(p.get("memo") or "").split(" — ", 1)
            m = _MEMO.match(tail[1].strip()) if len(tail) == 2 else None
            if not m:
                continue
            inv = held.get(m.group("id"))
            if inv is None or inv.get("number") != m.group("number") or inv.get("payer_vsb") != vsb:
                names_no_invoice.append({"vsb_id": vsb, "posting_id": p.get("posting_id"), "memo": p.get("memo"),
                                         "names_invoice": m.group("id"), "names_number": m.group("number")})
    return {"marked_settled_with_no_posting": marked_settled_no_posting,
            "posting_names_no_invoice": names_no_invoice,
            "amount_differs": amount_differs,
            "unreadable": sorted({u for u in unreadable if u}),
            "invoices_read": len(held),
            "basis": ("read only: each invoice against its transfer's debit in the payer's ledger, and every settlement "
                      "debit in every ledger against the invoices; nothing was written"),
            "virtual_only": True}
