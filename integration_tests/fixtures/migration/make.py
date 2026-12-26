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
or service, as each profile and recording says, except GitHub's top-level fields and file layout, read from the
Owner's own account export of 2026-12-23 (merged round G92, GITHUB_EXPORT_FIELDS; its values are still made up). Bytes are written with LF line ends on every machine, and read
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


#  merged round G92 (FU-2846): the top-level fields of each JSON file of GitHub's account export, in order, as the
#  Owner's own export of 2026-12-23 listed them (only the record kinds that account had: no issues, milestones, teams
#  or organisations file; issue comments and issue events there point to a pull request; nested objects' fields not
#  listed). The schema file is one object; every other file is a list of objects.
GITHUB_EXPORT_FIELDS = {
    "users": ("type", "url", "avatar_url", "login", "name", "bio", "company", "website", "location", "emails",
              "social_accounts", "billing_plan", "created_at"),
    "bots": ("type", "url", "avatar_url", "login", "name", "bio", "company", "website", "location", "emails",
             "social_accounts", "billing_plan", "created_at"),
    "repositories": ("type", "url", "owner", "name", "description", "website", "private", "has_issues", "has_wiki",
                     "has_downloads", "is_archived", "labels", "collaborators", "created_at", "git_url",
                     "default_branch", "webhooks", "page", "public_keys", "repository_topics",
                     "security_and_analysis", "autolinks", "general_settings", "actions_general_settings"),
    "pull_requests": ("type", "url", "user", "repository", "title", "body", "base", "head", "assignee", "assignees",
                      "milestone", "labels", "reactions", "review_requests", "close_issue_references",
                      "work_in_progress", "merged_at", "closed_at", "created_at", "merge_commit_sha"),
    "pull_request_reviews": ("type", "url", "pull_request", "user", "body", "head_sha", "formatter", "state",
                             "reactions", "created_at", "submitted_at"),
    "issue_comments": ("type", "url", "pull_request", "user", "body", "formatter", "reactions", "created_at"),
    "issue_events": ("type", "url", "pull_request", "actor", "event", "commit_id", "created_at", "commit_repository",
                     "ref", "before_commit_oid", "after_commit_oid", "title_was", "title_is"),
    "releases": ("type", "url", "repository", "user", "name", "tag_name", "body", "state", "pending_tag", "prerelease",
                 "target_commitish", "release_assets", "reactions", "published_at", "created_at", "mentions"),
    "repository_files": ("type", "url", "repository", "user", "file_name", "file_content_type", "file_url",
                         "created_at"),
    "schema": ("version", "github_sha"),
}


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
    #  merged round G92 (FU-2846): GitHub's account export, as the Owner's own export of 2026-12-23 laid it out (one
    #  .tar.gz of JSON files, each a list of objects, the schema file one object): a pull request carries exactly the
    #  top-level fields the export listed, in its order (GITHUB_EXPORT_FIELDS). The values are made up; the nested
    #  objects' fields were not listed, so a nested object the profile does not read is null or an empty list, and the
    #  user's login (the one nested field the profile reads) is from memory, as before
    out["github/pull_requests.json"] = js([{
        "type": "pull_request", "url": f"https://example.invalid/made-up-org/made-up-repo/pull/{i + 1}",
        "user": {"login": P[14 + i % 2]["handle"].replace(".", "-")}, "repository": None, "title": t,
        "body": f"Made-up pull request {i + 1}.", "base": None, "head": None, "assignee": None, "assignees": [],
        "milestone": None, "labels": [], "reactions": [], "review_requests": [], "close_issue_references": [],
        "work_in_progress": False, "merged_at": (f"2026-11-{5 + i:02d}T12:00:00Z" if i % 2 == 0 else None),
        "closed_at": (f"2026-11-{5 + i:02d}T12:00:00Z" if i % 2 == 0 else None),
        "created_at": f"2026-11-{4 + i:02d}T12:00:00Z", "merge_commit_sha": None}
        for i, t in enumerate(("Fix the stock export", "Add a delivery note", "Tidy the price table"))])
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


#  G78 (the Owner's sitting E of 2026-12-23, Twenty v2.74.0): the live test read "differs" only by fields the release
#  answers and the recording lacked (listed by name in the Owner's report, by kind in none), pageInfo.hasPreviousPage,
#  and the two cursors (recorded null, live text). The recording now carries each of those fields, every value made up
#  here; the kinds of the fields the report named without a kind (null, text, list, number) are from memory, so the next
#  live run may still name one of them under "kinds differ".
TWENTY_KEY_ID = "k0000000-0000-4000-8000-000000000001"


def _twenty_actor() -> dict:
    return {"source": "API", "workspaceMemberId": None, "name": "Made-up API key",
            "context": {"apiKeyId": TWENTY_KEY_ID}}


def _twenty_link(url: str) -> dict:
    return {"primaryLinkUrl": url, "primaryLinkLabel": "", "secondaryLinks": []}      # G151: an empty list, read live


def twenty() -> dict:
    P = [person(i) for i in range(16)]
    cos = [{"id": f"c0000000-0000-4000-8000-00000000000{i + 1}", "name": R.COMPANIES[i],
            "domainName": _twenty_link(R.COMPANIES[i].split()[0].lower() + ".example"),
            "address": {"addressCity": TOWNS[i], "addressCountry": "", "addressLat": None, "addressLng": None,
                        "addressPostcode": "", "addressState": "", "addressStreet1": "", "addressStreet2": ""},
            "accountOwnerId": None, "annualRevenue": {"amountMicros": None, "currencyCode": None},
            "linkedinLink": _twenty_link(""), "position": i + 1,
            "searchVector": f"'{R.COMPANIES[i].split()[0].lower()}':1",
            "createdAt": f"2026-09-0{i + 1}T08:00:00.000Z", "updatedAt": f"2026-09-0{i + 1}T08:00:00.000Z",
            "deletedAt": None, "createdBy": _twenty_actor(), "updatedBy": _twenty_actor()} for i in range(3)]
    people = []
    for i, p in enumerate(P[:6]):
        people.append({"id": f"p0000000-0000-4000-8000-00000000000{i + 1}",
                       "name": {"firstName": p["first"], "lastName": p["last"]},
                       "emails": {"primaryEmail": p["email"], "additionalEmails": [], "categories": None},
                       "phones": {"primaryPhoneNumber": p["phone"].replace(" ", "")[1:],
                                  "primaryPhoneCountryCode": "GB", "primaryPhoneCallingCode": "+44",
                                  "primaryPhoneCategory": None, "additionalPhones": []},
                       "jobTitle": ("Buyer", "=SUM(1,2) planner", "Director")[i % 3],
                       "avatarUrl": "", "avatarFile": None, "linkedinLink": _twenty_link(""), "position": i + 1,
                       "searchVector": f"'{p['last'].lower()}':2",
                       "companyId": cos[i % 3]["id"], "createdAt": f"2026-09-1{i}T09:00:00.000Z",
                       "updatedAt": f"2026-09-1{i}T09:00:00.000Z", "deletedAt": None,
                       "createdBy": _twenty_actor(), "updatedBy": _twenty_actor()})
    page = lambda key, rows: {"data": {key: rows},
                              "pageInfo": {"hasNextPage": False, "hasPreviousPage": False,
                                           "startCursor": f"made-up-cursor-{key}-first",
                                           "endCursor": f"made-up-cursor-{key}-last"},
                              "totalCount": len(rows)}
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
    #  G151 (read live, 26 Dec 2026): a customer made without a contact has neither an address nor a number (null); the
    #  loader's addresses are all at .invalid, which the release refuses, so none is loaded
    customers = [{"name": R.COMPANIES[i], "customer_name": R.COMPANIES[i], "customer_type": "Company",
                  "email_id": None, "mobile_no": None, "territory": "United Kingdom"} for i in (0, 1, 3, 4)]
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
    #  G151 (read live, 26 Dec 2026): the Trial Balance's answer as v16.63.0 gives it, by field and kind (every value made
    #  up): a row for each account and each group, then an empty row and the grand total, and the report's own columns
    def row(a, d, c, parent, group):
        return {"account": a, "parent_account": parent, "indent": 0 if parent is None else 1, "from_date": "2026-04-01",
                "to_date": "2027-03-31", "currency": "GBP", "is_group_account": group, "acc_name": a.rsplit(" - ", 1)[0],
                "acc_number": "", "account_name": a.rsplit(" - ", 1)[0], "opening_debit": 0.0, "opening_credit": 0.0,
                "debit": round(d, 2), "credit": round(c, 2), "closing_debit": max(round(d - c, 2), 0.0),
                "closing_credit": max(round(c - d, 2), 0.0), "has_value": True, "warn_if_negative": True}
    grand = {"account": "'Total'", "account_name": "'Total'", "warn_if_negative": True, "opening_debit": 0.0,
             "opening_credit": 0.0, "debit": 7900.5, "credit": 7900.5, "closing_debit": 5400.5, "closing_credit": 5400.5,
             "parent_account": None, "indent": 0, "has_value": True, "currency": "GBP"}
    group = f"Application of Funds (Assets) - {ab}"
    report = {"message": {
        "result": [row(group, 6250.0, 1250.0, None, 1)] + [row(a, d, c, group, 0) for a, (d, c) in sorted(tb.items())]
        + [{}, grand],
        "columns": [{"fieldname": "account", "label": "Account", "fieldtype": "Link", "options": "Account", "width": 300},
                    {"fieldname": "currency", "label": "Currency", "fieldtype": "Link", "options": "Currency", "hidden": 1},
                    {"fieldname": "debit", "label": "Debit", "fieldtype": "Currency", "options": "currency", "width": 120}],
        "message": None, "chart": None, "report_summary": None, "skip_total_row": 0, "status": None, "execution_time": 0.05,
        "add_total_row": 0}, "_link_titles": {}}

    def res(doctype, fields, rows, filters=None):
        q = [["fields", json.dumps(list(fields))], ["limit_page_length", str(ERP.PAGE)], ["limit_start", "0"]]
        if filters:
            q.append(["filters", json.dumps(filters)])
        return {"method": "GET", "path": f"/api/resource/{doctype}", "query": q, "status": 200, "body": {"data": rows}}
    flt = [["company", "=", co]]
    return _recording("erpnext", [
        res("Company", ERP.COMPANY_FIELDS, [company]), res("Account", ERP.ACCOUNT_FIELDS, accounts, flt),
        res("Customer", ERP.CUSTOMER_FIELDS, customers), res("GL Entry", ERP.GL_FIELDS, gl, flt),
        res("Fiscal Year", ERP.YEAR_FIELDS, [{"name": "2026-2027", "year_start_date": "2026-04-01",
                                              "year_end_date": "2027-03-31"}]),
        {"method": "GET", "path": "/api/method/frappe.desk.query_report.run",
         "query": [["report_name", "Trial Balance"],
                   ["filters", json.dumps({"company": co, "fiscal_year": "2026-2027"})]], "status": 200,
         "body": report}])


#  G60 (BM-23..BM-25, W3124-W3126; P16.34-P16.36): THE HEAVY SERVICES' RECORDINGS (the change-capture connector and
#  its change log, the text-extraction server, the process-mining service), in the shapes their adapters read, from
#  memory; and the one made-up document the text service is asked about. Sent bodies are keyed by their sha256, exactly
#  as service.Client.send keys them, so the recording answers only that body.
HEAVY = HERE / "heavy"


def _sent_key(body=None, raw=None) -> list:
    data = raw if raw is not None else json.dumps(body, ensure_ascii=False, sort_keys=True,
                                                  separators=(",", ":")).encode("utf-8")
    return [["body_sha256", hashlib.sha256(data).hexdigest()]]


def heavy_document() -> bytes:
    """A one-page made-up PDF (uncompressed, no active content) whose text names a fixture company. Made in memory by
    the guard (the tree ignores *.pdf); the text service's recording is keyed by its sha256."""
    text = f"Delivery note 0042 for {R.COMPANIES[0]}: three made-up crates."
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("latin-1")
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
            b"/Resources << /Font << /F1 5 0 R >> >> >>",
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offs = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offs)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return out


def _change(off, op, i):
    p = person(i)
    return {"offset": off, "table": "customers", "op": op,
            "after": None if op == "d" else {"id": 7000 + i, "first_name": p["first"], "last_name": p["last"],
                                              "email": p["email"], "company_name": p["company"],
                                              "town": p["town"], "updated_at": f"2026-11-0{1 + off % 9}T10:00:00Z"}}


def _order(off, op, i):
    """G151 (FU-2977): a change of the orders table in the reference database's own columns (made up)."""
    return {"offset": off, "table": "orders", "op": op,
            "after": {"id": 9000 + i, "customer_id": 7000 + i, "item": "made-up crate", "quantity": i,
                      "updated_at": f"2026-11-0{1 + off % 9}T12:00:00Z"}}


def cdc() -> dict:
    #  G151 (FU-2977): the settings as the live run's connector held them (26 Dec 2026): Kafka Connect adds "name"
    cfg = {"connector.class": "io.debezium.connector.postgresql.PostgresConnector", "database.hostname": "127.0.0.1",
           "database.port": "5432", "database.user": "reference_reader",
           "database.password": "${file:/run/secrets/reference.properties:password}",
           "database.dbname": "workstation_reference", "read.only": "true", "topic.prefix": "workstation",
           "table.include.list": "public.customers,public.orders", "plugin.name": "pgoutput",
           "publication.name": "dbz_publication", "publication.autocreate.mode": "disabled",
           "slot.name": "workstation_reference", "tasks.max": "1", "name": "workstation-reference"}
    status = {"name": "workstation-reference", "connector": {"state": "RUNNING", "worker_id": "127.0.0.1:8083"},
              "tasks": [{"id": 0, "state": "RUNNING", "worker_id": "127.0.0.1:8083"}], "type": "source"}
    ex = [{"method": "GET", "path": "/connectors/workstation-reference/config", "query": [], "status": 200,
           "body": cfg},
          {"method": "GET", "path": "/connectors/workstation-reference/status", "query": [], "status": 200,
           "body": status},
          {"method": "GET", "path": "/changes", "query": [["after", "-1"], ["table", "customers"]], "status": 200,
           "body": {"changes": [_change(101, "r", 1), _change(102, "c", 2), _change(103, "u", 1),
                                _change(104, "d", 3)]}},
          {"method": "GET", "path": "/changes", "query": [["after", "104"], ["table", "customers"]], "status": 200,
           "body": {"changes": [_change(105, "u", 2)]}},
          {"method": "GET", "path": "/changes", "query": [["after", "105"], ["table", "customers"]], "status": 200,
           "body": {"changes": []}},
          #  a change log whose offset goes backwards: the source pauses for a person
          {"method": "GET", "path": "/changes", "query": [["after", "-1"], ["table", "orders"]], "status": 200,
           "body": {"changes": [_order(11, "c", 4), _order(9, "u", 4)]}}]
    return _recording("cdc", ex)


#  G151 (FU-2977): the fields the Tika server 4.3.0 gave each part in the live run of 26 Dec 2026, by name and kind; every
#  value here is made up
TIKA_TEXT_FIELDS = (
    "Content-Length", "access-permission:assemble-document", "access-permission:can-modify",
    "access-permission:can-print", "access-permission:can-print-faithful", "access-permission:extract-content",
    "access-permission:extract-for-accessibility", "access-permission:fill-in-form",
    "access-permission:modify-annotations", "dc:format", "pdf:chars-per-page", "pdf:contains-damaged-font",
    "pdf:contains-non-embedded-font", "pdf:encrypted", "pdf:eof-offsets", "pdf:has-collection",
    "pdf:has-marked-content", "pdf:has-xfa", "pdf:has-xmp", "pdf:incremental-update-count",
    "pdf:num-3d-annotations", "pdf:ocr-page-count", "pdf:overall-percentage-unmapped-unicode-chars",
    "pdf:pdf-version", "pdf:total-unmapped-unicode-chars", "pdf:unmapped-unicode-chars-per-page",
    "tk:content-handler-type", "tk:content-type-magic-detected", "tk:content-type-parser-override",
    "tk:embedded-depth", "tk:parse-time-millis", "tk:version-count", "xmpTPg:NPages")
TIKA_LIST_FIELDS = ("tk:parsed-by", "tk:parsed-by-full-set")


def _tika_part(text: str) -> dict:
    return {"Content-Type": "application/pdf", "tk:content": text, **{k: "made up" for k in TIKA_TEXT_FIELDS},
            **{k: ["made up"] for k in TIKA_LIST_FIELDS}}


def tika() -> dict:
    ex = [{"method": "GET", "path": "/version", "query": [], "status": 200,
           "body": "Apache Tika (a made-up line)"},          # G151: one line of plain text, as the live run answered
          {"method": "PUT", "path": "/rmeta/text", "query": _sent_key(raw=heavy_document()), "status": 200,
           "body": [_tika_part(f"Delivery note 0042 for {R.COMPANIES[0]}: three made-up crates.")]}]
    return _recording("tika", ex)


def pm4py() -> dict:
    from agentic_core.migration import process_mining as PM
    log = PM.synthetic_log(3)
    by_case: dict = {}
    for e in log["events"]:
        by_case.setdefault(e["case"], []).append(e["activity"])
    edges: dict = {}
    for acts in by_case.values():
        for a, b in zip(acts, acts[1:]):
            edges[(a, b)] = edges.get((a, b), 0) + 1
    acts = sorted({e["activity"] for e in log["events"]})
    ex = [{"method": "GET", "path": "/health", "query": [], "status": 200, "body": {"ok": True}},
          {"method": "POST", "path": "/discover", "query": _sent_key(body=log), "status": 200,
           "body": {"activities": acts, "edges": [[a, b, n] for (a, b), n in sorted(edges.items())]}}]
    return _recording("pm4py", ex)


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
    out["migration/heavy/cdc.json"] = js(cdc())
    out["migration/heavy/tika.json"] = js(tika())
    out["migration/heavy/pm4py.json"] = js(pm4py())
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
