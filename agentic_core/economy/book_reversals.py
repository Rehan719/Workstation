"""G193 (W3545, FU-3554) - A WRONG ENTRY IN EACH OF THE OTHER BOOKS IS ANSWERED BY ONE OPPOSITE ENTRY.

A posting has had its reversal since W1803 and an allocation of the Capital Fund since W861. The other books had none:

  payout    an owner payment (economy_owner_payments.json): the paid total goes down again
  accrual   the Owner's share: taken back there, and its posting reversed in the entity's books, by the id both keep
  event     a recognised event (revenue_events.json): an event of the other kind
  return    a venture's return (economy_ventures_portfolio.json): off what waits; what a cycle took is a cost for the next one
  sale      a marketplace sale (token_ledger_snapshot.json): the buyer's wallet credited, and the seller's event answered
  pay run   WHY NONE IS NEEDED: a released run's money is its postings, one for each line, and each is reversed in the entity's books
            (POST /api/v1/economy/{entity}/postings/{posting}/reverse). The run keeps what was released; listed() says which are reversed.
QEP's trust keeps its own books and its own decision: a spend that `reverses` a posting (economy/qep_trust.py _to_reverse).

Each: held at Change Control for an administrator, whatever its amount; applied once; the entry answered is never changed. An act cut
off between two books is finished when it is asked again, under the approval it had. Accruals, returns and sales made before they had an
id of their own are never guessed at: listed() counts and names them, and they stay as they are. Virtual WST only."""
from __future__ import annotations

from typing import Any, Dict, List, Tuple

from agentic_core.config import data_path, read_json_strict, store_lock
from agentic_core.economy import owner_payments as _op, revenue as _rev, ventures as _ven
from agentic_core.economy.ledger import VirtualLedger

BOOKS = ("payout", "accrual", "event", "return", "sale")
#  sales by a seller that is no entity: an administrator's, under the platform's own id
PLATFORM = "workstation-idbo"
SHOWN = 50
OLD = {
    "accrual": "{n} accrual(s) of the Owner's share ({names}) were made before a share kept the id of its posting. Which posting each belongs to is "
               "not guessed: they stay as they are, and none can be reversed here.",
    "return": "Returns on {n} holding(s) ({names}) were recorded before a return had an id: {amount} WST, kept as totals only. They stay as "
              "they are, and none can be reversed here.",
    "sale": "{n} sale(s) ({names}) were made before a receipt said which wallet was charged. The wallet is not guessed: they stay as they "
            "are, and none can be reversed here.",
}


class Refused(ValueError):
    def __init__(self, status: int, why: str):
        super().__init__(why)
        self.status = status


def _receipt(rid: str) -> Dict[str, Any]:
    if not (rid.isalnum() and rid.isascii()):
        raise Refused(404, "No sale has that receipt. Nothing was changed.")
    r = read_json_strict(data_path("marketplace/receipts") / f"{rid}.json", dict, expect=dict)
    if not r:
        raise Refused(404, "No sale has that receipt. Nothing was changed.")
    return r


def _wallets():
    from agentic_core.commercial.token_ledger import TokenLedger
    t = TokenLedger()
    if t.load_error:
        raise Refused(503, f"The wallet store could not be read whole. {t.repair_note()}.")
    return t


def _posting_reversed(vsb_id: str, pid: str) -> Any:
    led = VirtualLedger(vsb_id)
    led.require_readable()
    return next((p.get("posting_id") for p in led._data.get("postings") or [] if p.get("reverses") == pid), None)


def find(vsb_id: str, book: str, eid: str) -> Tuple[float, str]:
    """What a reversal of this entry would answer: (its amount, the approval an unfinished reversal of it had, or ""). Refused with the
    reason when there is nothing to reverse."""
    if book not in BOOKS:
        raise Refused(404, f"A book is one of: {', '.join(BOOKS)}. Nothing was changed.")
    already = f"The {book} {eid[:40]} was already reversed. Nothing was changed."
    if book in ("payout", "accrual"):
        e = _op.entry_of(vsb_id, eid, book)
        if book == "payout":
            if e["reversed_by"]:
                raise Refused(409, already)
            return e["amount_wst"], ""
        pid = e.get("posting_id")
        if not pid:
            raise Refused(409, "This share was accrued before a share kept the id of its posting, and which posting it belongs to is not "
                               "guessed. It stays as it is. Nothing was changed.")
        in_books = _posting_reversed(vsb_id, pid)
        if e["reversed_by"]:
            if in_books:
                raise Refused(409, already)
            contra = _op._read()[vsb_id]["entries"]
            return e["amount_wst"], next(x["cca_id"] for x in contra if x.get("id") == e["reversed_by"])
        if e["amount_wst"] > e["balance_wst"]:
            raise Refused(409, _op.SHARE_PAID.format(amount=e["amount_wst"], balance=e["balance_wst"]))
        return e["amount_wst"], ""
    if book == "event":
        e = next((x for x in _rev.events_of(vsb_id) if x["id"] == eid), None)
        if e is None:
            raise Refused(404, f"This entity's events hold no '{eid[:40]}'. Nothing was changed.")
        if e["reversed_by"]:
            raise Refused(409, already)
        if e.get("source") in _rev.OTHER_SIDE:
            raise Refused(409, f"This event is not reversed by itself: {_rev.OTHER_SIDE[e['source']]}. Nothing was changed.")
        return e["amount_wst"], ""
    if book == "return":
        r = next((x for x in _ven.returns_of(vsb_id)["rows"] if x["id"] == eid), None)
        if r is None:
            raise Refused(404, f"This entity's portfolio holds no return '{eid[:40]}'. Nothing was changed.")
        if r["reversed_by"]:
            if r["carried"]:
                raise Refused(409, already)
            return r["amount_wst"], r["cca_id"]
        return r["amount_wst"], ""
    return _sale(vsb_id, eid)


def _sale(vsb_id: str, rid: str) -> Tuple[float, str]:
    r = _receipt(rid)
    seller = r.get("seller_vsb")
    named = seller is not None and r.get("wallet_id")
    if (seller or PLATFORM) != vsb_id and not (not named and any(
            e.get("ref") == rid and e.get("source") == "marketplace_sale" for e in _rev.events_of(vsb_id))):
        raise Refused(404, "No sale has that receipt. Nothing was changed.")
    if not float(r.get("total_cost_wst") or 0.0) > 0:
        raise Refused(409, "Nothing was charged for this sale, so there is nothing to reverse.")
    if not named:
        raise Refused(409, "This sale was made before a receipt said which wallet was charged, and the wallet is not guessed. It stays as "
                           "it is. Nothing was changed.")
    if r.get("reference"):
        raise Refused(409, "This was bought through an Agentic Commerce checkout: a refund of that order is its reversal. Nothing was "
                           "changed.")
    t = _wallets()
    if rid in t.open_sales:
        raise Refused(409, "This sale is not finished yet. Ask again once it is. Nothing was changed.")
    amount = float(r["total_cost_wst"])                     # what was charged, to the last figure: that is what goes back
    done = t.reversed_sales.get(rid)
    if done:
        if done["books"]:
            raise Refused(409, f"The sale {rid} was already reversed. Nothing was changed.")
        return amount, done["cca_id"]
    if not any(v.get("wallet_id") == r["wallet_id"] for v in t.ledgers.values()):
        raise Refused(409, "The wallet that was charged is not there now, so there is nowhere to give the charge back to. Nothing was "
                           "changed.")
    if seller and not _sale_event(seller, rid):
        raise Refused(409, "The seller's events hold no entry for this sale, so its other side cannot be answered. Nothing was changed.")
    return amount, ""


def _sale_event(seller: str, rid: str) -> Any:
    return next((e for e in _rev.events_of(seller) if e.get("ref") == rid and e.get("source") == "marketplace_sale"), None)


def act(vsb_id: str, book: str, eid: str, why: str, who: str, cca_id: str) -> str:
    """The reversal, against the approval named; each half is made once, whether or not the other was made before. Answers the new
    entry's id."""
    if book == "payout":
        return _op.reverse_entry(vsb_id, eid, book, cca_id)
    if book == "accrual":
        e = _op.entry_of(vsb_id, eid, book)
        rid = e["reversed_by"] or _op.reverse_entry(vsb_id, eid, book, cca_id)
        if not _posting_reversed(vsb_id, e["posting_id"]):
            VirtualLedger(vsb_id).reverse(e["posting_id"], why, who)
        return rid
    if book == "event":
        return _rev.reverse_event(vsb_id, eid, cca_id)["id"]
    if book == "return":
        return _ven.reverse_return(vsb_id, eid, cca_id)["id"]
    r = _receipt(eid)
    with store_lock(data_path("token_ledger_snapshot.json")):
        t = _wallets()
        ev = _sale_event(r["seller_vsb"], eid) if r["seller_vsb"] else None
        if r["seller_vsb"] and ev is None:
            raise Refused(409, "The seller's events hold no entry for this sale now, so its other side cannot be answered.")
        t.reverse_sale(eid, r["wallet_id"], float(r["total_cost_wst"]), cca_id)
        rid = (ev["reversed_by"] or _rev.reverse_event(r["seller_vsb"], ev["id"], cca_id, whole=True)["id"]) if ev else eid
        t.reversed_sales[eid]["books"] = True
        t._save_snapshot()
    return rid


def _receipts(vsb_id: str) -> List[Dict[str, Any]]:
    """The charged sales of the seller: by the id the receipt keeps, or, before it kept one, by the event that names the receipt."""
    sold = {e.get("ref") for e in _rev.events_of(vsb_id) if e.get("source") == "marketplace_sale"}
    folder = data_path("marketplace/receipts")
    out = []
    for p in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        r = read_json_strict(p, dict, expect=dict)
        if float(r.get("total_cost_wst") or 0.0) > 0 and ((r["seller_vsb"] or PLATFORM) == vsb_id if "seller_vsb" in r
                                                          else r.get("receipt_id") in sold):
            out.append(r)
    return out


def listed(vsb_id: str) -> Dict[str, Any]:
    """Each book's newest entries, which are reversed, and which can be; and what has no id of its own, counted and named."""
    from agentic_core.api.people import _read as _people, _runs_path
    rows: List[Dict[str, Any]] = []
    old: List[Dict[str, Any]] = []

    def add(book, eid, at, amount, what, by=None, why=None, begun=False):
        #  review 1 - `unfinished`: one book holds the opposite entry and the other does not yet, so it can be asked again
        rows.append({"book": book, "entry_id": eid, "at": at, "amount_wst": amount, "what": what, "reversed_by": by,
                     "reversible": (begun or not by) and not why, **({"unfinished": True} if by and begun else {}),
                     **({"why_not": why} if why else {})})
    led = VirtualLedger(vsb_id)
    led.require_readable()
    contra = {p["reverses"]: p.get("posting_id") for p in led._data.get("postings") or [] if p.get("reverses")}

    def unnamed(book, names, amount=None):
        if names:
            said = ", ".join(names[:10]) + (f" and {len(names) - 10} more" if len(names) > 10 else "")
            old.append({"book": book, "count": len(names), "said": OLD[book].format(n=len(names), names=said, amount=amount)})
    acct = _op._read().get(vsb_id) or {"entries": []}
    by = _op._answered(acct)
    unnamed("accrual", [e["id"] for e in acct["entries"] if e.get("type") == "accrual" and not e.get("posting_id")])
    for e in acct["entries"]:
        book = _op.ENTRY_TYPES.get(e.get("type"))
        if book and (book == "payout" or e.get("posting_id")):
            add(book, e["id"], e.get("at"), e["amount_wst"], "paid to the owner" if book == "payout" else "the Owner's share of a cycle",
                by.get(e["id"]), begun=book == "accrual" and e["posting_id"] not in contra)
    for e in _rev.events_of(vsb_id):
        if not e.get("reverses") and e.get("source") != "marketplace_sale":
            why = _rev.OTHER_SIDE.get(e.get("source"))
            add("event", e["id"], e.get("at"), e["amount_wst"], f"{e['kind']}: {e.get('source')}", e["reversed_by"], why)
    ret = _ven.returns_of(vsb_id)
    for r in ret["rows"]:
        add("return", r["id"], r["at"], r["amount_wst"], f"a return on {r['holding_id']}", r["reversed_by"], begun=not r["carried"])
    unnamed("return", sorted(ret["old_holdings"]), round(sum(ret["old_holdings"].values()), 2))
    receipts = _receipts(vsb_id)
    unnamed("sale", [r["receipt_id"] for r in receipts if not r.get("wallet_id")])
    back = _wallets().reversed_sales if receipts else {}
    for r in receipts:
        if r.get("wallet_id"):
            import time
            add("sale", r["receipt_id"], time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(float(r.get("purchased_at") or 0))),
                r["total_cost_wst"], f"a sale of {r.get('listing_name')}", "its approval " + back[r["receipt_id"]]["cca_id"]
                if r["receipt_id"] in back else None, "refund its order instead" if r.get("reference") else None,
                begun=not (back.get(r["receipt_id"]) or {}).get("books"))
    runs = [{"run_id": r["run_id"], "lines": len(r["postings"]), "reversed": [p for p in r["postings"] if p in contra],
             "said": "Each line of a released run is a posting: reverse it under the postings above."}
            for r in (_people(_runs_path()).get(vsb_id) or {}).values() if isinstance(r, dict) and r.get("status") == "released"]
    rows.sort(key=lambda r: str(r["at"] or ""), reverse=True)
    return {"vsb_id": vsb_id, "entries": rows[:SHOWN], "count": len(rows), "without_id": old, "pay_runs": runs, "virtual_only": True}
