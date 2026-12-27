"""THE ERP ADAPTER: ERPNEXT, A SEPARATE SERVICE, AGAINST THE NATIVE LEDGER (OS-07d, W3019; P15.18; merged round G39).

ERPNext (and the framework it runs on) is GPL-3.0. It is never in this tree: it runs as its own process on the Owner's
machine and this module reaches it only through the separate-service kit (service.Client: recorded by default, live
only on SERVICE_ERPNEXT, which is off, at a loopback address), on read endpoints only (service.SERVICES["erpnext"]
.allowed; a write or a server-side method is refused).

A MADE-UP COMPANY ONLY: the export reads exactly one company, whose name must be on the fixture company list (the
kit's synthetic screen), and every customer and figure under it.

THE NATIVE LEDGER IS THE INCUMBENT. native_reading() reads the ERP's general ledger entries the platform's own way
(agentic_core/migration/finance.py: a chart of accounts map from each account's root type, journals in integer minor
units read from the figures' exact text, each journal balanced per currency, the trial balance zero exactly) and sets
the ERP's own trial balance report beside it, account by account: where they agree it says so, where they differ it
shows both figures and absorbs nothing. Nothing here posts to the ledger (economy/ledger.py refuses a migration's
posting in any case), cuts anything over or decides which figure is right: the authority register stays as a person set
it, and only a person ever cuts over (P16.10). Its basis is "from memory; the export shape is unverified" and it is not
verified against the live service. Nothing here writes to the service, calls a model, sets a switch or deletes."""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from agentic_core.adapters import service as S

SERVICE = S.SERVICES["erpnext"]
PAGE = 100
PAGES_MOST = 500
INCUMBENT = "the native ledger's reading (agentic_core/migration/finance.py): the incumbent; nothing is cut over"
NO_CUTOVER = ("this compares figures only: nothing is posted, cut over or decided here; which system is of record is a "
              "person's decision in the authority register (P16.10)")
ROOT_KINDS = {"Asset": "asset", "Liability": "liability", "Equity": "equity", "Income": "income", "Expense": "expense"}
COMPANY_FIELDS = ("name", "company_name", "default_currency", "country")
ACCOUNT_FIELDS = ("name", "account_name", "root_type", "account_type", "is_group", "company")
CUSTOMER_FIELDS = ("name", "customer_name", "customer_type", "email_id", "mobile_no", "territory")
GL_FIELDS = ("name", "posting_date", "account", "debit", "credit", "voucher_type", "voucher_no", "company",
             "is_cancelled")


#  G151 (FU-2955; read live in CI, 26 Dec 2026, ERPNext v16.63.0): the Trial Balance is refused (417) without a fiscal
#  year, so the year that holds every entry read is read first and named in the report's filters
YEAR_FIELDS = ("name", "year_start_date", "year_end_date")


def _resource(client: S.Client, doctype: str, fields: tuple, filters: Optional[list] = None) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for page in range(PAGES_MOST):
        q = [["fields", json.dumps(list(fields))], ["limit_page_length", str(PAGE)],
             ["limit_start", str(page * PAGE)]]
        if filters:
            q.append(["filters", json.dumps(filters)])
        body = client.get(f"/api/resource/{doctype}", q) or {}
        rows = body.get("data")
        if not isinstance(rows, list):
            raise S.Refused("the service's page is not a list of records", 502)
        out.extend({k: r.get(k) for k in fields} for r in rows if isinstance(r, dict))
        if len(rows) < PAGE:
            return out
    raise S.Refused(f"more than {PAGES_MOST} pages: the adapter stops rather than read without end", 502)


def _fiscal_year(client: S.Client, gl: List[Dict[str, Any]]) -> str:
    """The latest fiscal year whose dates hold every general ledger entry read; refused when none does (the ERP's report is
    of one year, and is never set beside entries of another)."""
    dates = [str(e.get("posting_date")) for e in gl]
    years = [y for y in _resource(client, "Fiscal Year", YEAR_FIELDS)
             if all(str(y.get("year_start_date")) <= d <= str(y.get("year_end_date")) for d in dates)]
    if not years:
        raise S.Refused("no one fiscal year holds every general ledger entry: the ERP's trial balance is not read", 409)
    return str(max(years, key=lambda y: str(y.get("year_start_date")))["name"])


def export(client: S.Client) -> Dict[str, Any]:
    """The one synthetic company, its accounts, customers and general ledger entries, and the ERP's own trial
    balance report. Read only."""
    if client.svc.name != SERVICE.name:
        raise S.Refused("this adapter reads the ERP only")
    companies = _resource(client, "Company", COMPANY_FIELDS)
    if len(companies) != 1:
        raise S.Refused("the adapter reads exactly one synthetic company; the service holds "
                        f"{len(companies)}", 409)
    co = companies[0]["name"]
    flt = [["company", "=", co]]
    accounts = _resource(client, "Account", ACCOUNT_FIELDS, flt)
    customers = _resource(client, "Customer", CUSTOMER_FIELDS)
    gl = _resource(client, "GL Entry", GL_FIELDS, flt)
    rep = client.get("/api/method/frappe.desk.query_report.run",
                     [["report_name", "Trial Balance"],
                      ["filters", json.dumps({"company": co, "fiscal_year": _fiscal_year(client, gl)})]]) or {}
    rows = ((rep.get("message") or {}).get("result")) or []
    #  G151: the report also carries each group's total and a grand total; the entries are posted to ledger accounts only, so
    #  only the accounts read above that are not groups are set beside the native reading
    ledger = {str(a.get("name")) for a in accounts if str(a.get("is_group")) not in ("1", "True", "true")}
    tb = [{"account": r.get("account"), "debit": r.get("debit"), "credit": r.get("credit")}
          for r in rows if isinstance(r, dict) and str(r.get("account")) in ledger]
    return {"company": companies[0], "accounts": accounts, "customers": customers, "gl_entries": gl,
            "trial_balance": tb}


def files(exported: Dict[str, Any]) -> Dict[str, bytes]:
    """The export as the files a migration lands (JSON arrays, keys sorted, LF): what the profile's exports name."""
    out = {}
    for k in ("accounts", "customers", "gl_entries"):
        out[f"{k}.json"] = (json.dumps(exported[k], indent=1, sort_keys=True, ensure_ascii=False) + "\n"
                            ).encode("utf-8")
    return out


def native_reading(exported: Dict[str, Any]) -> Dict[str, Any]:
    """The ERP's figures read the native ledger's way beside the ERP's own trial balance (see the module's words).
    Refused (finance.Refused, Unmapped, Unbalanced) where the native reading refuses: never a plug or a guess."""
    from agentic_core.migration import finance as F
    cur = F.currency_of((exported.get("company") or {}).get("default_currency"))
    chart = {}
    for a in exported.get("accounts") or []:
        if str(a.get("is_group")) in ("1", "True", "true"):
            continue
        kind = ROOT_KINDS.get(str(a.get("root_type")))
        if kind is None:
            raise F.Refused(f"account {str(a.get('name'))[:40]!r}: a root type the native ledger does not read")
        chart[str(a.get("name"))] = kind
    vouchers: Dict[str, List[Dict[str, Any]]] = {}
    cancelled = 0
    for e in exported.get("gl_entries") or []:
        if str(e.get("is_cancelled")) in ("1", "True", "true"):
            cancelled += 1
            continue
        vouchers.setdefault(str(e.get("voucher_no")), []).append(e)
    journals = []
    for vno in sorted(vouchers):
        jref = f"erpnext:{vno}"
        lines = [{"account": e.get("account"), "currency": cur, "source_ref": f"{jref}:{e.get('name')}",
                  "debit_minor": F.minor_of_text(str(e.get("debit") or "0"), cur, field="debit"),
                  "credit_minor": F.minor_of_text(str(e.get("credit") or "0"), cur, field="credit")}
                 for e in vouchers[vno]]
        date = str(vouchers[vno][0].get("posting_date"))
        journals.append(F.check_journal({"source_ref": jref, "journal_ref": vno, "date": date, "lines": lines},
                                        F.check_chart(chart)))
    native = F.trial_balance(journals)
    F.check_trial_balance(native, "the native reading of the ERP's general ledger")
    theirs: Dict[str, int] = {}
    for r in exported.get("trial_balance") or []:
        net = (F.minor_of_text(str(r.get("debit") or "0"), cur, field="debit")
               - F.minor_of_text(str(r.get("credit") or "0"), cur, field="credit"))
        theirs[str(r["account"])] = theirs.get(str(r["account"]), 0) + net
    ours = native.get(cur, {})
    agree, differ = [], []
    for acct in sorted(set(ours) | set(theirs)):
        a, b = ours.get(acct, 0), theirs.get(acct, 0)
        if a == b:
            agree.append(acct)
        else:
            differ.append({"account": acct, "native_minor": a, "erp_minor": b})
    return {"incumbent": INCUMBENT, "currency": cur, "journals": len(journals), "cancelled_entries_left_out": cancelled,
            "native_trial_balance": {cur: dict(sorted(ours.items()))}, "agree": agree, "differ": differ,
            "said": NO_CUTOVER}
