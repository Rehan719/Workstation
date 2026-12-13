"""ONE READ-ONLY VIEW OF AN ENTITY'S BOOKS (W1806, P5.9 clause 6 and its ACCEPT; merged round G30, absorbing M42).

For one entity, read now from each store's own reader: its financial profile (W1803), its virtual ledger's chart and
trial balance (the book of record, double-entry), its invoices and bills (W1804) with the reconciliation of invoices
against postings, the calendar of what is owed (W1805, obligations.py) and its funding records (W1805, funding.py).

EVERY FIGURE CARRIES ONE LABEL (LABELS): "virtual" (read from the ledger or the invoices now: simulated WST, not
money), "declared" (entered by the Owner, not verified) or "forecast" (declared, about the future). A figure of one
label is NEVER ADDED to a figure of another: the view makes no total across labels (and none of declared figures at
all: the BOUNDARY says no real currency is summed); the only totals shown are the ledger's own, in virtual WST.

WHAT COULD NOT BE READ IS SAID AS NOT READ, with the reason, and never drawn as empty or as nought (not_read).

READ ONLY: building the view writes nothing to any store (opening the ledger to read it writes nothing: W1803's
review of M45). Nothing here computes tax, files, sends or pays anything, and nothing is called compliant."""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

from agentic_core.config import StoreUnavailable

LABELS = {"virtual": "read from the ledger or the invoices now: simulated WST, not money",
          "declared": "entered by the Owner, not verified",
          "forecast": "declared by the Owner, about the future, not verified"}
SAID = ("Every figure is labelled virtual, declared or forecast, and no figure of one label is added to one of "
        "another. Virtual figures are simulated WST, not money. Workstation computes no tax and files nothing, and "
        "this is not advice.")


def _not_read(section: str, e: BaseException) -> Dict[str, Any]:
    return {"section": section, "read": False,
            "why": f"{type(e).__name__}: {str(e)[:200]}; it is not read, and nothing is shown as none or as nought"}


def books(vsb_id: str, *, keep: Optional[Callable[[Any], bool]] = None, today: Optional[str] = None) -> Dict[str, Any]:
    """The entity's books as they read now; `keep` narrows the invoice reconciliation to what the caller reaches."""
    from agentic_core.economy import funding as _fd
    from agentic_core.economy import invoices as _inv
    from agentic_core.economy import obligations as _ob
    from agentic_core.economy import profiles as _pf
    from agentic_core.economy.ledger import LedgerUnavailable, VirtualLedger
    out: Dict[str, Any] = {"vsb_id": vsb_id, "labels": LABELS, "said": SAID, "read_only": True, "figures": [],
                           "not_read": [], "totals_across_labels": None,
                           "totals_said": "no total is made across labels, and none of declared or forecast figures"}
    figures: List[Dict[str, Any]] = out["figures"]

    try:
        out["profile"] = _pf.profile(vsb_id)
    except (StoreUnavailable, _pf.ProfileRefused) as e:
        out["not_read"].append(_not_read("profile", e))

    try:
        led = VirtualLedger(vsb_id)
        led.require_readable()
        tb = led.trial_balance()
        chart = led.chart_balances()
        out["ledger"] = {"trial_balance": tb, "chart": chart, "currency": "WST (virtual)", "label": "virtual",
                         "book_of_record": "double-entry is the book of record; the pots are a derived view"}
        for acct, v in sorted(chart.items()):
            figures.append({"figure": f"ledger account {acct}", "label": "virtual", "value": v, "unit": "WST",
                            "shown": f"{v} WST (virtual)",
                            "from": "the entity's virtual ledger, read now"})
    except (LedgerUnavailable, StoreUnavailable, OSError, ValueError) as e:
        out["not_read"].append(_not_read("ledger", e))

    try:
        rows = _inv.listing({vsb_id})
        out["invoices"] = rows
        for r in rows:
            side = "issued" if r.get("issuer_vsb") == vsb_id else "bill"
            figures.append({"figure": f"invoice {r.get('number')} ({side}; reads {r.get('reads')})",
                            "label": "virtual", "value": r.get("total_wst"), "unit": "WST",
                            "shown": f"{r.get('total_wst')} WST (virtual)",
                            "from": "the invoices store, read now"})
        rec = _inv.reconcile(keep=lambda v: (v == vsb_id or (isinstance(v, dict) and vsb_id in
                                             (v.get("issuer_vsb"), v.get("payer_vsb"))))
                             and (keep is None or keep(v)))
        out["reconciliation"] = rec
    except StoreUnavailable as e:
        out["not_read"].append(_not_read("invoices", e))

    try:
        cal = _ob.calendar(vsb_id, today=today)
        out["obligations"] = cal
        for e in cal["entries"]:
            if e.get("amount") and not e.get("withdrawn"):
                figures.append({"figure": f"owed: {e['what']} to {e['to_whom']} on {e['due_on']}",
                                "label": e["label"], "value": e["amount"]["minor"], "unit": e["amount"]["currency"],
                                "minor_units": True, "shown": _ob.shown(e["amount"]), "from": f"entered by the Owner; source {e['source']} read on "
                                                             f"{e['source_read_on']}"})
        if not cal.get("bills_read", True):
            out["not_read"].append({"section": "bills", "read": False, "why": cal.get("bills_not_read")})
    except (StoreUnavailable, _ob.ObligationRefused) as e:
        out["not_read"].append(_not_read("obligations", e))

    try:
        fl = _fd.listing(vsb_id)
        out["funding"] = fl
        for r in fl["records"]:
            if r.get("amount"):
                figures.append({"figure": f"asked for: {r['need']} from {r['source']['name']} ({r['state']})",
                                "label": "forecast", "value": r["amount"]["minor"], "unit": r["amount"]["currency"],
                                "minor_units": True, "shown": _ob.shown(r["amount"]), "from": "declared by the Owner on the funding record"})
    except (StoreUnavailable, _fd.FundingRefused) as e:
        out["not_read"].append(_not_read("funding", e))

    out["by_label"] = {k: [f for f in figures if f["label"] == k] for k in LABELS}
    return out
