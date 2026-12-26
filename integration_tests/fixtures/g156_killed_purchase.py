"""G156 (FU-3453): the driver of test_g156_a_purchase_killed_..., run as its own process on a data folder of its own.

For each listing kind it buys once, and ends the process at the Kth line run after the purchase takes its lock (in the
marketplace, the wallet store and the entities' books), for every K until a purchase runs to its end. The process ended
is a real one (a fork, ended by os._exit: nothing is caught, nothing is cleaned up); where there is no fork (Windows) the
line raises a BaseException, which the purchase's own handlers do not catch either. After each, the recovery is itself
ended at one of its lines, then run to its end, then run again; what the buyer, the listing and the books hold is
printed as one JSON line per case."""
import asyncio
import json
import linecache
import os
import sys

from agentic_core.api import marketplace as M
from agentic_core.commercial.token_ledger import TokenLedger
from agentic_core.config import data_path
from agentic_core.economy import revenue

FILES = ("marketplace.py", "token_ledger.py", "revenue.py")
WATCHED = ("purchase", "consume_tokens", "_save_snapshot", "_save", "_recognise", "_record_sale_1787", "record_event",
           "record_sale", "close_sale", "recover_sales", "settle_sales", "_settle", "credit_tokens", "credit_now",
           "_on_the_books")
PRICE = 40.0


class Killed(BaseException):
    pass


def ended_at(k, make):
    """Run make() to its end or to its Kth watched line. True when it was ended there."""
    def go():
        seen = [0]

        def line(frame, event, _arg):
            if event == "line":
                seen[0] += 1
                if seen[0] == k and hasattr(os, "fork"):
                    os._exit(9)
                #  raised, not ended: on a `with` or `try:` line CPython would skip the lock's release (a real end
                #  releases it), so it is raised at the next line instead
                if seen[0] >= k and not linecache.getline(frame.f_code.co_filename, frame.f_lineno).lstrip().startswith(
                        ("with ", "try:")):
                    raise Killed()
            return line

        def call(frame, event, _arg):
            c = frame.f_code
            return line if c.co_name in WATCHED and os.path.basename(c.co_filename) in FILES else None
        sys.settrace(call)
        try:
            asyncio.run(make())
        finally:
            sys.settrace(None)
    if hasattr(os, "fork"):
        pid = os.fork()
        if not pid:
            try:
                go()
            except BaseException as exc:                       # noqa: BLE001 - said by the exit code
                print(repr(exc), file=sys.stderr)
                os._exit(3)
            os._exit(0)
        code = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
        assert code in (0, 9), code
        return code == 9
    try:
        go()
        return False
    except Killed:
        return True


def state(buyer, lid, vsb):
    folder = data_path("marketplace/receipts")
    recs = [json.loads(p.read_text(encoding="utf-8")) for p in folder.glob("*.json")] if folder.is_dir() else []
    recs = [r for r in recs if r["user_id"] == buyer]
    led = TokenLedger()
    try:
        count = M._load(lid).sales_count
    except Exception:                                          # noqa: BLE001 - the listing is gone in one leg
        count = None
    rows = [e for e in revenue._read_rows() if e.get("vsb_id") == vsb] if vsb else []
    return {"charged": round(1100 - led.ledgers.get(buyer, {}).get("balance", 1100), 2), "receipts": len(recs),
            "named": sorted(k for r in recs for k in r if k == "revenue_event"), "sold": count, "open": len(led.open_sales),
            "revenue": sum(1 for e in rows if e["kind"] == "revenue"), "cost": sum(1 for e in rows if e["kind"] == "cost")}


def entity_sale():
    """A listing made from an entity's deliverable, its price and its holds stood in (they are not what is driven)."""
    M._from_entity = lambda listing: bool(getattr(listing, "source_deliverable_id", ""))
    M._held_1787 = lambda user: None
    M._own_sale_1787 = lambda listing, uid: False
    M._entity_price = lambda listing: {"priced": True, "price_wst": PRICE, "price_says": "",
                                       "price_read": {"declared_cost": {"cost_wst": 10.0}}}


def bought(kind, tag):
    """One case's own wallet store and books: each runs a line per row it holds, and the lines are what is counted."""
    data_path("token_ledger_snapshot.json").unlink(missing_ok=True)
    revenue._STORE.unlink(missing_ok=True)
    vsb = f"vsb-{tag}" if kind in ("attributed", "entity") else ""
    M._save(M.Listing(id=tag, name=f"g156 {tag}", price_wst=PRICE, vsb_id=vsb,
                      source_deliverable_id=f"d-{tag}" if kind == "entity" else ""))
    TokenLedger().initialize_user(f"buyer-{tag}")
    return vsb, lambda: M.purchase(tag, M.PurchaseRequest(user_id=f"buyer-{tag}"), None)


def case(kind, k, rk, part=""):
    """The purchase ended at its line k, the recovery ended at its line rk, then the recovery twice; the case, said."""
    tag = f"{kind}{part}-{k}-{rk}"
    vsb, buy = bought(kind, tag)
    cut = ended_at(k, buy)
    before = state(f"buyer-{tag}", tag, vsb)
    if kind == "gone":
        M._listing_path(tag).unlink()
    recovery_cut = ended_at(rk, M.recover_sales)
    first = asyncio.run(M.recover_sales())
    after = state(f"buyer-{tag}", tag, vsb)
    again = asyncio.run(M.recover_sales())
    print(json.dumps({"kind": kind, "k": k, "rk": rk, "cut": cut, "recovery_cut": recovery_cut, "before": before,
                      "first": first, "after": after, "again": again, "last": state(f"buyer-{tag}", tag, vsb)}), flush=True)
    return cut, recovery_cut, before


def main():
    entity_sale()
    for kind in ("plain", "attributed", "entity", "gone"):
        k, stranded = 0, None
        while True:
            k += 1
            cut, _r, before = case(kind, k, k % 60 + 1)
            if stranded is None and before["charged"] and not before["receipts"]:
                stranded = k                                 # the first line after the debit
            if not cut:
                break
        #  and, for a buyer left charged with no receipt, the recovery ended at every one of its own lines
        rk = 0
        while stranded and case(kind, stranded, (rk := rk + 1), "-again")[1]:
            pass


main()
