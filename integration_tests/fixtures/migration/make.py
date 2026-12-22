"""THE FIXTURE MAKER for the named products and the separate services (merged round G39: BM-16 W3117, P16.19;
OS-07a/c/d W3016, W3018, W3019, P15.18).

    python integration_tests/fixtures/migration/make.py write    # (re)writes every fixture below and the manifest
    python integration_tests/fixtures/migration/make.py check    # makes them again in memory; exit 1 on a difference,
                                                                 # exit 2 when it examined nothing (not a pass)

Every record is INVENTED here, from the one fixture name list (agentic_core/adapters/recorded.py FIRST_NAMES,
LAST_NAMES, COMPANIES): addresses at example.com, example.org, example.net or a reserved top-level name, phone numbers
in the ranges reserved for drama, towns that are made-up words. No record is copied from any product, account or
person; nothing is fetched. Each product's files are written under products/<product>/; the separate services'
recordings under ../services/ (the recorded-fixture kit's own shape, the marker inside). products/MANIFEST.json carries
the synthetic marker and every product file's sha256, so a file the maker did not make, or one changed by hand, is
found (a CSV has no place of its own for the marker). The made-up records the loader writes into each separate service
at the Owner's live run are made here too, under ../services/load/ (merged round G68), every address at example.invalid
and every company's domain an https URL under example.com (G69);
a recording's basis is "from memory" unless the Owner's live run kept a run record that read whole against it
(agentic_core/adapters/shapes.py), so it is never changed by hand. Every shape is from memory, unverified against the live product
or service, as each profile and recording says. Bytes are written with LF line ends on every machine, and read
back (compared and digested) in their LF form, so a Windows checkout that wrote CRLF compares as made."""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

from agentic_core.adapters import erpnext as ERP  # noqa: E402
from agentic_core.adapters import recorded as R  # noqa: E402
from agentic_core.adapters import shapes as SH  # noqa: E402

PRODUCTS = HERE / "products"
SERVICES = HERE.parent / "services"
MANIFEST = "MANIFEST.json"
NOTHING = "examined nothing"
TOWNS = ("Exampletown", "Sampleford", "Mockbury", "Fixton", "Placeham")


def person(i: int) -> dict:
    f = R.FIRST_NAMES[i % len(R.FIRST_NAMES)]
    last = R.LAST_NAMES[(i * 5 + 1) % len(R.LAST_NAMES)]
    dom = R.RESERVED_DOMAINS[i % len(R.RESERVED_DOMAINS)]
    return {"first": f, "last": last, "full": f"{f} {last}", "email": f"{f}.{last}@{dom}".lower(),
            "phone": f"07700 900{(120 + i * 7) % 1000:03d}", "company": R.COMPANIES[i % len(R.COMPANIES)],
            "town": TOWNS[i % len(TOWNS)], "handle": f"{f}.{last}".lower()}


def csv_text(header, rows) -> bytes:
    import csv
    import io
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    for r in rows:
        w.writerow(r)
    return buf.getvalue().encode("utf-8")


def js(v) -> bytes:
    return (json.dumps(v, indent=1, ensure_ascii=False) + "\n").encode("utf-8")


def lines(*ls) -> bytes:
    return ("\n".join(ls) + "\n").encode("utf-8")


def lf(data: bytes) -> bytes:
    """The LF form: a Windows checkout that wrote CRLF compares (and digests) as the maker made it."""
    return data.replace(b"\r\n", b"\n")


def vcards(people) -> bytes:
    out = []
    for p in people:
        out += ["BEGIN:VCARD", "VERSION:3.0", f"FN:{p['full']}", f"N:{p['last']};{p['first']};;;",
                f"EMAIL;TYPE=INTERNET:{p['email']}", f"TEL;TYPE=CELL:{p['phone']}", f"ORG:{p['company']}",
                "NOTE:" + R.MARKER.replace(";", ","), "END:VCARD"]
    return lines(*out)


def calendar(people, prefix) -> bytes:
    out = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:-//{prefix} made up by the fixture maker//EN",
           "X-WS-SYNTHETIC:" + R.MARKER.replace(";", ",")]
    for i, p in enumerate(people):
        out += ["BEGIN:VEVENT", f"UID:{prefix}-event-{i + 1}@fixtures.example",
                f"DTSTART:202611{10 + i:02d}T090000Z", f"DTEND:202611{10 + i:02d}T093000Z",
                f"SUMMARY:Planning call {i + 1}", f"ORGANIZER;CN={p['full']}:mailto:{p['email']}",
                f"LOCATION:{p['town']}", "END:VEVENT"]
    out.append("END:VCALENDAR")
    return lines(*out)


def message(p, q, i, prefix) -> str:
    return "\n".join([f"From: {p['full']} <{p['email']}>", f"To: {q['full']} <{q['email']}>",
                      f"Subject: Delivery schedule {i + 1}", f"Date: Mon, {2 + i:02d} Nov 2026 09:00:00 +0000",
                      f"Message-ID: <{prefix}-{i + 1}@fixtures.example>", "X-WS-Synthetic: " + R.MARKER,
                      "MIME-Version: 1.0", "Content-Type: text/plain; charset=utf-8", "",
                      f"Hello {q['first']}, the order for {p['company']} is ready on day {i + 2}.", ""])


def products() -> dict:
    P = [person(i) for i in range(16)]
    out = {}
    out["xero/contacts.csv"] = csv_text(
        ["ContactName", "EmailAddress", "FirstName", "LastName", "PhoneNumber", "POCity", "AccountNumber"],
        [[p["company"], p["email"], p["first"], p["last"], p["phone"], p["town"], f"C-{100 + i}"]
         for i, p in enumerate(P[:5])])
    out["quickbooks_online/customers.csv"] = csv_text(
        ["Customer", "Company", "Email", "Phone", "Billing City", "Open Balance"],
        [[p["full"], p["company"], p["email"], p["phone"], p["town"], f"{120 + i * 37}.{i * 11 % 100:02d}"]
         for i, p in enumerate(P[1:6])])
    out["sage/customers.csv"] = csv_text(
        ["Account Reference", "Account Name", "Contact Name", "Telephone", "Email", "Balance"],
        [[f"CUST{i + 1:03d}", p["company"], p["full"], p["phone"], p["email"], f"{(i + 1) * 250}.00"]
         for i, p in enumerate(P[2:7])])
    out["hubspot/contacts.csv"] = csv_text(
        ["Record ID", "First Name", "Last Name", "Email", "Phone Number", "Company Name", "Lifecycle Stage",
         "Create Date"],
        [[str(5100 + i), p["first"], p["last"], p["email"], p["phone"], p["company"],
          ("lead", "customer", "opportunity")[i % 3], f"2026-10-{10 + i:02d} 09:30"] for i, p in enumerate(P[3:9])])
    out["salesforce/Contact.csv"] = csv_text(
        ["Id", "AccountId", "FirstName", "LastName", "Email", "Phone", "Title", "CreatedDate"],
        [[f"003FIXTURE{i:05d}", f"001FIXTURE{i % 3:05d}", p["first"], p["last"], p["email"], p["phone"],
          ("Buyer", "Office manager", "Director")[i % 3], f"2026-09-{12 + i:02d}T10:00:00.000Z"]
         for i, p in enumerate(P[4:9])])
    out["shopify/customers_export.csv"] = csv_text(
        ["Customer ID", "First Name", "Last Name", "Email", "Accepts Email Marketing", "Default Address Company",
         "Default Address City", "Phone", "Total Spent", "Total Orders", "Tags"],
        [[str(7700100 + i), p["first"], p["last"], p["email"], ("yes", "no")[i % 2], p["company"], p["town"],
          p["phone"], f"{45 + i * 12}.50", str(1 + i), "made-up"] for i, p in enumerate(P[5:10])])
    out["woocommerce/orders.csv"] = csv_text(
        ["Order ID", "Order Date", "Order Status", "Billing First Name", "Billing Last Name", "Billing Email",
         "Billing Phone", "Order Total", "Currency"],
        [[str(3001 + i), f"2026-11-{3 + i:02d} 14:05:00", ("completed", "processing")[i % 2], p["first"], p["last"],
          p["email"], p["phone"], f"{19 + i * 4}.99", "GBP"] for i, p in enumerate(P[6:11])])
    out["google_workspace/contacts.vcf"] = vcards(P[7:11])
    out["google_workspace/calendar.ics"] = calendar(P[7:10], "gw")
    out["google_workspace/mail.mbox"] = "".join(
        f"From {P[7 + i]['email']} Mon Nov {2 + i:2d} 09:00:00 2026\n" + message(P[7 + i], P[8 + i], i, "gw") + "\n"
        for i in range(3)).encode("utf-8")
    out["microsoft_365/message.eml"] = message(P[8], P[9], 0, "m365").encode("utf-8")
    out["microsoft_365/calendar.ics"] = calendar(P[8:11], "m365")
    out["microsoft_365/contacts.vcf"] = vcards(P[9:12])
    out["microsoft_365/contacts.csv"] = csv_text(
        ["First Name", "Last Name", "E-mail Address", "Company", "Business Phone"],
        [[p["first"], p["last"], p["email"], p["company"], p["phone"]] for p in P[9:13]])
    out["slack/users.json"] = js([{"id": f"UFIX{i:04d}", "name": p["handle"], "real_name": p["full"],
                                   "deleted": False, "is_bot": False,
                                   "profile": {"email": p["email"], "display_name": p["first"]}}
                                  for i, p in enumerate(P[10:14])])
    out["slack/channels.json"] = js([{"id": "CFIX0001", "name": "general", "created": 1793000000,
                                      "creator": "UFIX0000", "members": [f"UFIX{i:04d}" for i in range(4)],
                                      "purpose": {"value": "made-up channel for a fixture"}},
                                     {"id": "CFIX0002", "name": "deliveries", "created": 1793000600,
                                      "creator": "UFIX0001", "members": ["UFIX0001", "UFIX0002"],
                                      "purpose": {"value": "made-up channel for a fixture"}}])
    out["slack/general/2026-11-02.json"] = js([{"type": "message", "user": f"UFIX{i:04d}",
                                                "text": f"Made-up message {i + 1} about the delivery rota",
                                                "ts": f"{1793001000 + i * 60}.000100"} for i in range(4)])
    out["jira/issues.csv"] = csv_text(
        ["Issue key", "Issue id", "Summary", "Issue Type", "Status", "Priority", "Assignee", "Reporter", "Created",
         "Updated"],
        [[f"FIX-{i + 1}", str(10000 + i), s, ("Task", "Bug", "Story")[i % 3], ("To Do", "In Progress", "Done")[i % 3],
          ("Medium", "High", "Low")[i % 3], P[11 + i % 3]["full"], P[12 - i % 2]["full"],
          f"02/Nov/26 {9 + i}:00 AM", f"05/Nov/26 {9 + i}:30 AM"]
         for i, s in enumerate(("Order the timber", "=SUM(1,2) fix the invoice layout", "Plan the stock count",
                                "Book the van service"))])
    pages = "".join(f'  <page id="{98000 + i}"><title>{t}</title><creator>{P[12 + i % 3]["full"]}</creator>'
                    f'<created>2026-10-{20 + i:02d}T08:00:00Z</created><space>OPS</space>'
                    f'<body>Made-up page {i + 1}.</body></page>\n'
                    for i, t in enumerate(("Opening checklist", "Supplier list", "Holiday rota")))
    out["confluence/entities.xml"] = (f'<?xml version="1.0" encoding="UTF-8"?>\n<!-- {R.MARKER} -->\n'
                                      f'<confluence-export>\n{pages}</confluence-export>\n').encode("utf-8")
    out["notion/tasks.csv"] = csv_text(
        ["Name", "Status", "Assignee", "Created time", "Tags"],
        [[t, ("Not started", "In progress", "Done")[i % 3], P[13 + i % 3]["full"],
          f"November {3 + i}, 2026 10:00 AM", "made-up"]
         for i, t in enumerate(("Price list review", "Window display", "Order labels", "Staff rota"))])
    out["github/issues.json"] = js([{"number": i + 1, "title": t, "state": ("open", "closed")[i % 2],
                                     "user": {"login": P[14 + i % 2]["handle"].replace(".", "-")},
                                     "created_at": f"2026-11-{4 + i:02d}T12:00:00Z",
                                     "labels": [{"name": "made-up"}], "body": f"Made-up issue {i + 1}."}
                                    for i, t in enumerate(("Fix the stock export", "Add a delivery note",
                                                           "Tidy the price table"))])
    return out


def _recording(service: str, exchanges: list) -> dict:
    """A recording; its basis "from memory" unless the Owner's live run kept a run record that read whole against
    exactly these shapes (agentic_core/adapters/shapes.py: the basis changes only through a recorded live run)."""
    rec = {"kit": R.KIT, "service": service, "marker": R.MARKER, "basis": R.FROM_MEMORY,
           "verified": R.NOT_VERIFIED,
           "licence_boundary": "the service's code and licence are not in this tree; this file holds only invented "
                               "answers in the shape its adapter reads", "exchanges": exchanges}
    rec["basis"] = SH.basis_for(service, rec) or R.FROM_MEMORY
    return rec


#  G68 (FU-2845): THE MADE-UP RECORDS THE LOADER WRITES into each separate service at the Owner's live run
#  (agentic_core/adapters/service_load.py; docs/OWNER_SITTINGS.md act 8), in the shapes of the services' own write
#  APIs, from memory. Every value is invented here from the fixture lists; every address is at example.invalid. G69 (the
#  Owner's sitting of 2026-12-21: 400 to POST /rest/companies, likely a domain with no scheme and a .invalid name): each
#  company's domain is an https URL under example.com, reserved for examples (RFC 2606), so still made up.
#  G75 (the Owner's sitting D of 2026-12-22, Twenty v2.74.0: 400 to POST /rest/companies): the release's company has no
#  "employees" field and its person no "city" field (unknown fields are refused), and a phone's country is the ISO code
#  "GB" with the calling code "+44" apart ("+44" as the country is refused); the load and the recording follow.
LOAD_KIT = "made-up-load/1"


def _load(service: str, about: str, writes: list, **expect) -> dict:
    return {"kit": LOAD_KIT, "service": service, "marker": R.MARKER, "basis": R.FROM_MEMORY,
            "verified": R.NOT_VERIFIED, "about": about, "tag": LOAD_TAG, "expect": expect, "writes": writes}


LOAD_TAG = "G68-MADE-UP-LOAD"


def _invalid(p: dict) -> str:
    return f"{p['first']}.{p['last']}@example.invalid".lower()


def twenty_load() -> dict:
    P = [person(i) for i in range(16)]
    writes = []
    for i in range(3):
        writes.append({"method": "POST", "path": "/rest/companies", "ref": f"c{i + 1}",
                       "body": {"name": R.COMPANIES[i],
                                "domainName": {"primaryLinkUrl": "https://" + R.COMPANIES[i].split()[0].lower()
                                               + ".example.com"},
                                "address": {"addressCity": TOWNS[i]}}})
    for i, p in enumerate(P[:6]):
        writes.append({"method": "POST", "path": "/rest/people",
                       "body": {"name": {"firstName": p["first"], "lastName": p["last"]},
                                "emails": {"primaryEmail": _invalid(p), "additionalEmails": []},
                                "phones": {"primaryPhoneNumber": p["phone"].replace(" ", "")[1:],
                                           "primaryPhoneCountryCode": "GB", "primaryPhoneCallingCode": "+44"},
                                "jobTitle": ("Buyer", "Planner", "Director")[i % 3],
                                "companyId": {"$ref": f"c{(i % 3) + 1}"}}})
    return _load("twenty", "three made-up companies, then six made-up people, each at one of them (POST /rest/...)",
                 writes, companies=[R.COMPANIES[i] for i in range(3)], people=[_invalid(p) for p in P[:6]])


def erpnext_load() -> dict:
    co, ab = R.COMPANIES[2], "FFL"
    writes = [{"method": "POST", "path": "/api/resource/Customer",
               "body": {"customer_name": R.COMPANIES[i], "customer_type": "Company", "customer_group": "Commercial",
                        "territory": "United Kingdom"}} for i in (0, 1, 3, 4)]

    def je(date, lines):
        return {"method": "POST", "path": "/api/resource/Journal Entry",
                "body": {"voucher_type": "Journal Entry", "company": co, "posting_date": date, "user_remark": LOAD_TAG,
                         "docstatus": 1, "accounts": [dict({"account": f"{a} - {ab}",
                                                            "debit_in_account_currency": d,
                                                            "credit_in_account_currency": c}, **party)
                                                       for a, d, c, party in lines]}}
    cust = {"party_type": "Customer", "party": R.COMPANIES[0]}
    writes += [je("2026-10-01", [("Cash", 5000, 0, {}), ("Capital Stock", 0, 5000, {})]),
               je("2026-10-05", [("Debtors", 1250, 0, cust), ("Sales", 0, 1250, {})]),
               je("2026-10-08", [("Cost of Goods Sold", 400.5, 0, {}), ("Cash", 0, 400.5, {})]),
               je("2026-10-20", [("Cash", 1250, 0, {}), ("Debtors", 0, 1250, cust)])]
    accounts = sorted({ln["account"] for w in writes if "accounts" in w["body"] for ln in w["body"]["accounts"]})
    return _load("erpnext", "four made-up customers, then four journal entries of the made-up company, submitted "
                 "(POST /api/resource/...); the company and its chart are the setup wizard's (act 8)", writes,
                 company=co, accounts=accounts, customers=[R.COMPANIES[i] for i in (0, 1, 3, 4)],
                 journal_entries=4)


def twenty() -> dict:
    P = [person(i) for i in range(16)]
    cos = [{"id": f"c0000000-0000-4000-8000-00000000000{i + 1}", "name": R.COMPANIES[i],
            "domainName": {"primaryLinkUrl": R.COMPANIES[i].split()[0].lower() + ".example"},
            "address": {"addressCity": TOWNS[i]},
            "createdAt": f"2026-09-0{i + 1}T08:00:00.000Z"} for i in range(3)]
    people = []
    for i, p in enumerate(P[:6]):
        people.append({"id": f"p0000000-0000-4000-8000-00000000000{i + 1}",
                       "name": {"firstName": p["first"], "lastName": p["last"]},
                       "emails": {"primaryEmail": p["email"], "additionalEmails": []},
                       "phones": {"primaryPhoneNumber": p["phone"].replace(" ", "")[1:],
                                  "primaryPhoneCountryCode": "GB", "primaryPhoneCallingCode": "+44"},
                       "jobTitle": ("Buyer", "=SUM(1,2) planner", "Director")[i % 3],
                       "companyId": cos[i % 3]["id"], "createdAt": f"2026-09-1{i}T09:00:00.000Z"})
    page = lambda key, rows: {"data": {key: rows}, "pageInfo": {"hasNextPage": False, "startCursor": None,
                                                                 "endCursor": None}, "totalCount": len(rows)}
    return _recording("twenty", [
        {"method": "GET", "path": "/rest/people", "query": [["limit", "60"]], "status": 200,
         "body": page("people", people)},
        {"method": "GET", "path": "/rest/companies", "query": [["limit", "60"]], "status": 200,
         "body": page("companies", cos)}])


def erpnext() -> dict:
    co = R.COMPANIES[2]
    ab = "FFL"
    company = {"name": co, "company_name": co, "default_currency": "GBP", "country": "United Kingdom"}
    acct = lambda n, root, typ, grp=0: {"name": f"{n} - {ab}", "account_name": n, "root_type": root,
                                        "account_type": typ, "is_group": grp, "company": co}
    accounts = [acct("Application of Funds (Assets)", "Asset", "", 1), acct("Bank", "Asset", "Bank"),
                acct("Debtors", "Asset", "Receivable"), acct("Creditors", "Liability", "Payable"),
                acct("Capital Stock", "Equity", "Equity"), acct("Sales", "Income", "Income Account"),
                acct("Cost of Goods Sold", "Expense", "Cost of Goods Sold")]
    P = [person(i) for i in range(16)]
    customers = [{"name": R.COMPANIES[i], "customer_name": R.COMPANIES[i], "customer_type": "Company",
                  "email_id": "accounts@" + R.COMPANIES[i].split()[0].lower() + ".example",
                  "mobile_no": P[i]["phone"], "territory": "United Kingdom"} for i in (0, 1, 3, 4)]
    gl = []

    def v(vtype, vno, date, dr, cr, amt, cancelled=0):
        for k, (a, d, c) in enumerate(((dr, amt, 0.0), (cr, 0.0, amt))):
            gl.append({"name": f"GLE-{vno}-{k + 1}", "posting_date": date, "account": f"{a} - {ab}", "debit": d,
                       "credit": c, "voucher_type": vtype, "voucher_no": vno, "company": co,
                       "is_cancelled": cancelled})
    v("Journal Entry", "JV-0001", "2026-10-01", "Bank", "Capital Stock", 5000.0)
    v("Sales Invoice", "SINV-0001", "2026-10-05", "Debtors", "Sales", 1250.0)
    v("Purchase Invoice", "PINV-0001", "2026-10-08", "Cost of Goods Sold", "Creditors", 400.5)
    v("Payment Entry", "PE-0001", "2026-10-20", "Bank", "Debtors", 1250.0)
    v("Sales Invoice", "SINV-0002", "2026-10-22", "Debtors", "Sales", 99.0, cancelled=1)
    tb = {}
    for e in gl:
        if e["is_cancelled"]:
            continue
        t = tb.setdefault(e["account"], [0.0, 0.0])
        t[0] += e["debit"]
        t[1] += e["credit"]
    report = {"message": {"result": [{"account": a, "debit": round(d, 2), "credit": round(c, 2)}
                                     for a, (d, c) in sorted(tb.items())]}}

    def res(doctype, fields, rows, filters=None):
        q = [["fields", json.dumps(list(fields))], ["limit_page_length", str(ERP.PAGE)], ["limit_start", "0"]]
        if filters:
            q.append(["filters", json.dumps(filters)])
        return {"method": "GET", "path": f"/api/resource/{doctype}", "query": q, "status": 200, "body": {"data": rows}}
    flt = [["company", "=", co]]
    return _recording("erpnext", [
        res("Company", ERP.COMPANY_FIELDS, [company]), res("Account", ERP.ACCOUNT_FIELDS, accounts, flt),
        res("Customer", ERP.CUSTOMER_FIELDS, customers), res("GL Entry", ERP.GL_FIELDS, gl, flt),
        {"method": "GET", "path": "/api/method/frappe.desk.query_report.run",
         "query": [["report_name", "Trial Balance"], ["filters", json.dumps({"company": co})]], "status": 200,
         "body": report}])


def everything() -> dict:
    """{path relative to integration_tests/fixtures: bytes} for every file the maker makes."""
    out = {f"migration/products/{k}": v for k, v in products().items()}
    man = {"marker": R.MARKER, "made_by": "integration_tests/fixtures/migration/make.py",
           "basis": R.FROM_MEMORY, "verified": R.NOT_VERIFIED,
           "files": {k.split("migration/products/", 1)[1]: "sha256:" + hashlib.sha256(lf(v)).hexdigest()
                     for k, v in sorted(out.items())}}
    out[f"migration/products/{MANIFEST}"] = js(man)
    out["services/twenty.json"] = js(twenty())
    out["services/erpnext.json"] = js(erpnext())
    out["services/load/twenty.json"] = js(twenty_load())
    out["services/load/erpnext.json"] = js(erpnext_load())
    return out


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] not in (["write"], ["check"]):
        print(__doc__.split("\n\n")[1])
        return 2
    made = everything()
    base = HERE.parent
    if not made:
        print(f"fixture maker: REFUSED - {NOTHING}: no fixture was made, so nothing is written or compared")
        return 2
    if args[0] == "write":
        for rel, data in sorted(made.items()):
            p = base / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        print(f"fixture maker: wrote {len(made)} file(s)")
        return 0
    diff = [rel for rel, data in sorted(made.items())
            if not (base / rel).is_file() or lf((base / rel).read_bytes()) != lf(data)]
    extra = sorted(str(p.relative_to(base)).replace("\\", "/") for p in PRODUCTS.rglob("*")
                   if p.is_file() and str(p.relative_to(base)).replace("\\", "/") not in made)
    if diff or extra:
        print("fixture maker: DIFFERS - " + ", ".join((diff + [f"not the maker's: {e}" for e in extra])[:8]))
        return 1
    print(f"fixture maker: ok, {len(made)} file(s) as the maker makes them")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
