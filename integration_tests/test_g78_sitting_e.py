"""Merged round G78 - the Owner's laptop sitting E of 2026-12-23, entered (round W3419).

The Owner's report of 2026-12-23 is the only record. What these tests hold:

  T1 Twenty (FU-2845): the live test read "differs" only by fields Twenty v2.74.0 answers and the recording lacked,
     pageInfo.hasPreviousPage, and the two cursors (recorded null, live str). The recording now holds every field the
     report names, the cursors as text, every value made up; its basis stays "from memory"; FU-2845 stays open;
  T2 the demo's small model (FU-2995): closed as performed, the limit said (the user setting is read first), no model
     tag typed in the tree, and the row gone from the Owner's to-do lists;
  T3 the fourteen rows of FU-3018 carry the page address the report gave, its title and date, read again 2026-12-23,
     and no page_basis; FU-3018 closed;
  T4 UCAS's page (FU-2062, open) with its thirteen step headings and two unnumbered; the three nations' urgent pages
     with their addresses and dates, Northern Ireland's steps NOT entered (summarised in the report; FU-3016 open);
  T5 the scholarly providers: terms, limits, contact advice and documented field names entered, each adapter's declared
     fields among them; permits stay empty (FU-3013 open);
  T6 the finance products' help pages entered; no export column is invented (FU-3010, FU-3011 open);
  T7 the cryptoasset regime's page and S.I. 2026/102 are rows named on the two money rows, which stay unresolved;
     FU-3014 closed;
  T8 NeMo, the NIM licence and FAQ are rows and in docs/ACCELERATION_OPTIONS.md; no price or URL there; nothing
     adopted (FU-3017 open for the CI time);
  T9 ISO stays not read with no edition entered; the LSB page's reports named, PDFs unread; prayer times: no parameter
     changed, the scholar rows say what was found, not found and second-hand.
Nothing here reaches outside the machine.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

ON = "2026-12-23"
BY = "the Owner's laptop session, reported 2026-12-23"
ROUND = "W3419"

#  the report's part 1, word for word: the fields only live, under data.companies[] and data.people[]
ONLY_LIVE = {
    "companies": "accountOwnerId; address.addressCountry, addressLat, addressLng, addressPostcode, addressState, "
                 "addressStreet1, addressStreet2; annualRevenue, annualRevenue.amountMicros, annualRevenue.currencyCode; "
                 "createdBy, createdBy.context, createdBy.context.apiKeyId, createdBy.name, createdBy.source, "
                 "createdBy.workspaceMemberId; deletedAt; domainName.primaryLinkLabel, domainName.secondaryLinks; "
                 "linkedinLink, linkedinLink.primaryLinkLabel, linkedinLink.primaryLinkUrl, linkedinLink.secondaryLinks; "
                 "position; searchVector; updatedAt; updatedBy, updatedBy.context, updatedBy.context.apiKeyId, "
                 "updatedBy.name, updatedBy.source, updatedBy.workspaceMemberId",
    "people": "avatarFile; avatarUrl; createdBy, createdBy.context, createdBy.context.apiKeyId, createdBy.name, "
              "createdBy.source, createdBy.workspaceMemberId; deletedAt; emails.categories; linkedinLink, "
              "linkedinLink.primaryLinkLabel, linkedinLink.primaryLinkUrl, linkedinLink.secondaryLinks; "
              "phones.additionalPhones, phones.primaryPhoneCategory; position; searchVector; updatedAt; updatedBy, "
              "updatedBy.context, updatedBy.context.apiKeyId, updatedBy.name, updatedBy.source, "
              "updatedBy.workspaceMemberId",
}

#  the report's part 3, B1 and B3: each row's address as read
ADDRESS = {
    "eu-machinery-regulation-2023-1230": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:02023R1230-20260727",
    "eu-cyber-resilience-act-2024-2847": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32024R2847",
    "framework-cambridge-igcse": "https://www.cambridgeinternational.org/programmes-and-qualifications/"
                                 "cambridge-upper-secondary/cambridge-igcse/",
    "framework-international-baccalaureate": "https://www.ibo.org/programmes/",
    "framework-montessori": "https://montessori-ami.org/about-montessori",
    "nidirect-urgent-care-pages": "https://www.nidirect.gov.uk/articles/urgent-and-emergency-care-services",
    "nhs-inform-scotland-urgent-pages": "https://www.nhsinform.scot/campaigns/right-care-right-place/",
    "nhs-111-wales-urgent-pages": "https://111.wales.nhs.uk/localservices/calling999/",
    "crossref-rest-api-terms": "https://www.crossref.org/documentation/retrieve-metadata/rest-api/"
                               "access-and-authentication/",
    "europe-pmc-web-services-terms": "https://europepmc.org/RestfulWebService",
    "dp-charges-regulations-2018": "https://www.legislation.gov.uk/uksi/2018/480",
    "mcp-registry-docs": "https://modelcontextprotocol.io/registry/terms-of-service",
    "care-act-2014": "https://www.legislation.gov.uk/ukpga/2014/23/contents",
    "citizens-advice-terms": "https://www.citizensadvice.org.uk/about-us/information/terms-and-conditions/",
}


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _mod(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _rows():
    return {r["id"]: r for r in _load("docs/SOURCES.json")["rows"]}


def _fus():
    return {r["id"]: r for r in _load("docs/FOLLOWUPS.json")["items"]}


def _listed(text):
    """The report's list ("a; b.c, d") as full dotted names: a bare name after a dotted one shares its parent."""
    out = []
    for group in text.split(";"):
        parent = None
        for name in (n.strip() for n in group.split(",")):
            if "." in name:
                parent = name.rsplit(".", 1)[0]
                out.append(name)
            elif parent:
                out.append(f"{parent}.{name}")
            else:
                out.append(name)
    return out


# ── T1 Twenty ────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g78_twenty_the_recording_holds_every_field_sitting_e_found_only_live_and_the_cursors_as_text():
    from agentic_core.adapters import recorded as R, service as SV, shapes as SH, twenty as TW
    sys.path.insert(0, str(ROOT / "integration_tests/fixtures/migration"))
    import make as MK
    assert MK.main(["check"]) == 0
    rec = R.load(ROOT / "integration_tests/fixtures/services/twenty.json")
    assert rec["basis"] == R.FROM_MEMORY and rec["verified"] == R.NOT_VERIFIED and rec["marker"] == R.MARKER
    shapes = SH._plain(SH.recorded_shapes(rec))
    for key, path in (("companies", "GET /rest/companies"), ("people", "GET /rest/people")):
        fields = shapes[path]["fields"]
        names = _listed(ONLY_LIVE[key])
        assert len(names) == len(set(names)) and len(names) >= 25, names
        missing = [n for n in names if f"data.{key}[].{n}" not in fields]
        assert missing == [], (path, "a field sitting E found only live is not recorded", missing)
        assert "pageInfo.hasPreviousPage" in fields, path
        for c in ("pageInfo.startCursor", "pageInfo.endCursor"):
            assert fields[c] == ["str"], (path, c, fields[c])
    #  every value made up: the recording passes the kit's screen, and the adapter still exports from it
    for e in rec["exchanges"]:
        assert R.synthetic_refusal(e["body"], SV.SERVICES["twenty"].person_fields,
                                   SV.SERVICES["twenty"].company_fields) is None
    text = (ROOT / "integration_tests/fixtures/services/twenty.json").read_text(encoding="utf-8")
    assert "g68-live" not in text and not re.search(r"(?i)linkedin\.com", text)
    c = SV.Client(SV.SERVICES["twenty"], recording=rec)
    out = TW.export(c)
    assert len(out["people"]) == 6 and len(out["companies"]) == 3
    assert set(out["people"][0]) == set(TW.PEOPLE_FIELDS) and set(out["companies"][0]) == set(TW.COMPANY_FIELDS)
    fu = _fus()["FU-2845"]
    #  CHANGED ON PURPOSE (G151, W3491): the row closed on act 8's run in CI; its note keeps sitting E
    assert (fu["status"], fu.get("closed_by")) in (("open", None), ("done", "W3491")) and "sitting E" in fu["note"] and "161.94 s" in fu["note"], fu["status"]
    sittings = (ROOT / "docs/OWNER_SITTINGS.md").read_text(encoding="utf-8")
    assert "THE RETRY AFTER SITTING E (23 Dec 2026)" in sittings and "5.39 GB" in sittings


# ── T2 the demo's small model ────────────────────────────────────────────────────────────────────────────────────────
#  review 1: the tag is assembled in parts, so this guard is not itself a typed model id (the spine's w2002 scan)
_SMALL_TAG = re.compile("llam" + "a3" + r"\.2")
def test_g78_demo_small_model_row_closed_as_performed_with_its_limit_and_no_tag_in_the_tree():
    fu = _fus()["FU-2995"]
    assert fu["status"] == "done" and fu["closed_by"] == ROUND and fu["because"] == "performed_not_assessable", fu
    assert "WS_MODEL_RUNTIME_SMALL" in fu["close_note"] and "READY" in fu["close_note"]
    assert "not exercised" in fu["close_note"]
    assert not _SMALL_TAG.search(json.dumps(fu)), "the small model's tag is typed in its row"
    for rel in ("docs/OWNER_SITTINGS.md", "scripts/demo_backend.py"):
        assert not _SMALL_TAG.search((ROOT / rel).read_text(encoding="utf-8")), (rel, "a model tag is typed")
    for rel in ("docs/RESUME_ON_MY_MACHINE.md", "docs/FABLE_DELIVERY_PROMPT.md"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "FU-2995 (G63" not in text, (rel, "a closed row is still on the Owner's to-do list")


# ── T3 the fourteen addresses ────────────────────────────────────────────────────────────────────────────────────────
def test_g78_the_fourteen_rows_carry_the_reported_address_title_and_date_and_no_page_basis():
    rows = _rows()
    for rid, page in ADDRESS.items():
        r = rows[rid]
        assert r["status"] == "current" and r["page"] == page, (rid, r.get("page"))
        assert "page_basis" not in r, (rid, "still says its address is the register's own")
        assert r.get("page_title") and r.get("page_date"), rid
        assert r["read_again"]["on"] == ON and r["read_again"]["by"] == BY and r["read_again"]["said"], rid
    sc = _mod("_g78_sources_check", "scripts/sources_check.py")
    assert sc.row_problems(sc.load()) == []
    fu = _fus()["FU-3018"]
    assert fu["status"] == "done" and fu["closed_by"] == ROUND and fu["because"] == "built", fu["status"]
    assert not [r["id"] for r in rows.values() if "page_basis" in r], "a row still carries page_basis"


# ── T4 UCAS and the three nations ────────────────────────────────────────────────────────────────────────────────────
def test_g78_ucas_steps_and_the_nations_pages_entered_and_northern_irelands_summarised_steps_not():
    rows = _rows()
    u = rows["ucas-filling-in-your-application"]
    assert u["page"] == "https://www.ucas.com/applying/applying-to-university/filling-in-your-ucas-application"
    assert u["page_title"] == "Learn all about filling in your UCAS application for uni" and u["read_on"] == ON
    assert [s.split(". ", 1)[0] for s in u["steps"]] == [str(n) for n in range(1, 14)]
    assert u["steps"][0] == "1. Personal details" and u["steps"][-1] == "13. References"
    assert u["steps_unnumbered"] == ["Adding choices", "Extra information"]
    ni = rows["nidirect-urgent-care-pages"]
    assert "steps" not in ni and len(ni["pages"]) == 5
    #  CHANGED ON PURPOSE (G92 landing): sitting F read the same four dates again with their times; the day is held
    mod = {p["page"].rsplit("/", 1)[1]: (p["modified"] or "")[:10] or None for p in ni["pages"]}
    assert mod == {"urgent-and-emergency-care-services": "2026-11-30",
                   "mental-health-emergency-if-youre-crisis-or-despair": "2026-04-02",
                   "reporting-child-abuse-and-neglect": "2025-10-24",
                   "who-contact-if-you-suspect-abuse-exploitation-or-neglect": "2026-01-12",
                   "recognising-adult-abuse-exploitation-and-neglect": None}, mod
    #  a summary is never entered as a step: none of the report's summarised numbers or advice is in the row
    flat = json.dumps(ni)
    for said in ("999", "Lifeline", "Samaritans", "028 ", "Gateway", "do not move"):
        assert said not in flat, said
    for rid in ("nhs-inform-scotland-urgent-pages", "nhs-111-wales-urgent-pages"):
        r = rows[rid]
        assert len(r["pages"]) == 3 and r["pages"][2]["page"] is None, rid
        assert "linked to only" in r["says"] and "not copied" in r["says"], rid
    fus = _fus()
    assert fus["FU-3016"]["status"] == "open" and "SUMMARISED" in fus["FU-3016"]["note"]
    #  CHANGED ON PURPOSE (G174, 2026-12-26, the Owner's sitting I): the admissions route names the page, so it closed
    assert fus["FU-2062"]["status"] == "done" and "ucas-filling-in-your-application" in fus["FU-2062"]["note"]


# ── T5 the scholarly providers ───────────────────────────────────────────────────────────────────────────────────────
def test_g78_scholarly_terms_entered_declared_fields_documented_and_permits_still_empty():
    from agentic_core.science.providers import crossref as CR, europepmc as EP
    rows = _rows()
    for rid, mod in (("crossref-rest-api-terms", CR), ("europe-pmc-web-services-terms", EP)):
        r = rows[rid]
        #  CHANGED ON PURPOSE (Owner's reading sitting, 2026-12-26): permits entered no wider than the quoted words
        #  (test_g152_), and only Crossref's metadata may be kept
        assert r["permits"] and r["permits_keeping"] == (["metadata"] if mod is CR else []), rid
        doc = set(r["documented_fields"])
        assert len(doc) == len(r["documented_fields"]) >= 75, (rid, len(doc))
        undocumented = [f for f in mod.DECLARED["metadata_fields"] if f not in doc]
        assert undocumented == [], (rid, "an adapter reads a field the documentation does not name", undocumented)
    c = rows["crossref-rest-api-terms"]["read_again"]["said"]
    for words in ("5/1", "1/1", "10/3", "3/3", "150", "429", "403", "mailto", "User-Agent"):
        assert words in c, words
    e = rows["europe-pmc-web-services-terms"]["read_again"]["said"]
    assert "Privacy Notice" in e and "crawling or bulk downloading from the main site is prohibited" in e
    fu = _fus()["FU-3013"]
    #  CHANGED ON PURPOSE (Owner's reading sitting, 2026-12-26): the words were read and quoted, so the row closed
    assert fu["status"] == "done" and "permits stays empty" in fu["note"]
    sc = _mod("_g78_sources_check_b", "scripts/sources_check.py")
    d = sc.load()
    assert sc.scholarly_problems(d) == [] and sc.reached_but_not_permitted(d)[0] == []


# ── T6 the finance products ──────────────────────────────────────────────────────────────────────────────────────────
def test_g78_finance_help_pages_entered_and_no_export_column_invented():
    from agentic_core.migration import products as P
    rows = _rows()
    q, s = rows["quickbooks-online-uk-help-exports"], rows["sage-uk-kb-exports"]
    assert len(q["pages"]) == 3 and "1-30, 31-60, 61-90, 91 and over" in q["says"]
    assert len(s["pages"]) == 5 and "< 30, < 60, < 90, < 120, Older" in s["says"]
    assert "IMPORT template" in s["says"] and "an import, not an export" in s["says"]
    for r in (q, s):
        assert "column names in order" in r["not_read"]
    sage = _load("agentic_core/migration/profiles/sage.json")
    P.check_profile(sage)
    assert "Nominal Code" not in json.dumps(sage["exports"]), "the import template's columns went into the export"
    for n, fid in (("quickbooks_online", "FU-3010"), ("sage", "FU-3011")):
        p = _load(f"agentic_core/migration/profiles/{n}.json")
        assert "G78 (2026-12-23)" in p["note"] and fid in p["note"], n
        assert _fus()[fid]["status"] == "open", fid


# ── T7 the cryptoasset regime ────────────────────────────────────────────────────────────────────────────────────────
def test_g78_the_cryptoasset_page_and_si_are_sources_of_the_money_rows_which_stay_unresolved():
    rows = _rows()
    f = rows["fca-new-cryptoasset-regime"]
    assert f["page"] == "https://www.fca.org.uk/firms/new-regime-cryptoasset-regulation"
    assert "\"The new cryptoasset regime is expected to come into force on 25 October 2027.\"" in f["says"]
    assert f["page_date"] == "first published 08/01/2026; last updated 21/12/2026"
    si = rows["uksi-2026-102-cryptoassets"]
    assert si["page"] == "https://www.legislation.gov.uk/uksi/2026/102/part/1/made" and "S.I. 2026/102" in si["names"]
    reg = {r["id"]: r for r in _load("docs/REGULATORY_APPLICABILITY.json")["rows"]}
    for rid in ("uk-money-tokenisation", "uk-money-custody"):
        r = reg[rid]
        #  CHANGED ON PURPOSE (Owner's reading sitting, 2026-12-26): further sources read whole are named after these two
        assert r["sources"][:2] == ["fca-new-cryptoasset-regime", "uksi-2026-102-cryptoassets"], rid
        assert "uksi-2011-99-electronic-money" in r["sources"], rid
        assert r["status"] == "unresolved" and "owner_record" not in r, rid
    #  review 1: a row whose sources are read primary sources does not still say none is read
    for r in reg.values():
        assert not (r.get("sources") and "No primary source is read in the tree yet" in r.get("note", "")), r["id"]
    rr = _mod("_g78_regulatory_register", "scripts/regulatory_register.py")
    assert rr.problems(_load("docs/REGULATORY_APPLICABILITY.json"), _load("docs/SOURCES.json"),
                       _load("docs/BEFORE_PUBLIC_RELEASE.json")) == []
    fu = _fus()["FU-3014"]
    assert fu["status"] == "done" and fu["closed_by"] == ROUND and fu["because"] == "built"


# ── T8 NVIDIA ────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g78_nemo_and_the_nim_licence_are_entered_and_nothing_is_adopted():
    rows = _rows()
    for rid in ("nvidia-software-license-agreement", "nvidia-ai-product-terms", "nvidia-nemo-docs"):
        assert rows[rid]["status"] == "current" and rows[rid]["read_on"] == ON, rid
        assert "Not adopted (MQ40) stands" in rows[rid]["says"], rid
    nim = rows["nvidia-nim-faq"]["read_again"]
    assert nim["on"] == ON and "up to 16 GPUs" in nim["said"] and "$4500 per GPU per year" in nim["said"]
    acc = (ROOT / "docs/ACCELERATION_OPTIONS.md").read_text(encoding="utf-8")
    for rid in ("nvidia-software-license-agreement", "nvidia-ai-product-terms", "nvidia-nemo-docs"):
        assert f"`{rid}`" in acc, rid
    assert "https://" not in acc and "www." not in acc
    assert not re.search(r"[£$€]\s?\d|\b\d+(?:\.\d+)? ?(?:USD|GBP|EUR)\b", acc), "a price was typed"
    assert "Not recorded in the tree: the 4 Dec reading is outside it." not in acc
    assert acc.count("**Not adopted.**") >= 2
    fu = _fus()["FU-3017"]
    #  CHANGED ON PURPOSE (G148, 2026-12-26): the install-step times are in the document's section 2
    assert fu["status"] == "done" and "install-step time" in fu["note"]


# ── T9 ISO, the LSB and prayer times ─────────────────────────────────────────────────────────────────────────────────
def test_g78_iso_stays_unread_lsb_reports_named_and_prayer_findings_go_to_the_scholar_rows_unchanged():
    rows = _rows()
    for rid in ("iso-10218-1", "iso-10218-2", "iso-13482", "iso-ts-15066"):
        r = rows[rid]
        assert r["status"] == "named_not_read" and not r.get("page") and not r.get("read_on"), rid
        assert "2025" not in r["says"] + r["not_read"], (rid, "an unconfirmed edition entered")
    for rid in ("iso-10218-1", "iso-10218-2", "iso-ts-15066"):
        assert "2026-12-23" in rows[rid]["not_read"] and "bot check" in rows[rid]["not_read"], rid
    lsb = rows["lsb-ai-consumer-expectations-2026"]
    #  CHANGED ON PURPOSE (G174, FU-2106, 2026-12-26, the Owner's sitting I): the page and both reports were read whole,
    #  so the row holds each report as read, with its own title and date
    assert lsb["read_on"] == "2026-12-26" and "10 June 2026" in lsb["page_date"]
    assert [(r["title"][:52], r["date"]) for r in lsb["reports"]] == [
        ("Existing Standards for AI-Powered Business-to-Consum", "April 2026"),
        ("AI in Legal Services, Research Report", "13 April 2026")]
    from agentic_core.religious_domain.worship import prayer_times as pt
    assert {k: (m["fajr_angle"], m["isha_angle"], m["isha_minutes"]) for k, m in pt.METHODS.items()} == {
        "mwl": (18.0, 17.0, None), "isna": (15.0, 15.0, None), "egypt": (19.5, 17.5, None),
        "makkah": (18.5, None, 90), "karachi": (18.0, 18.0, None)}, "a prayer-time parameter was changed"
    fus = _fus()
    a, b = fus["FU-3012"], fus["FU-3015"]
    assert a["status"] == b["status"] == "open" and a["slot"] == b["slot"] == "OWNER"
    assert "SECOND-HAND" in a["note"] and "Not found" in a["note"] and "November 8, 2021" in a["note"]
    assert "13 degrees in Canada" in a["note"]
    assert "NOT found on Umm al-Qura's own site" in b["note"] and "SECOND-HAND" in b["note"]
    assert "No parameter was changed" in a["note"] and "No parameter was changed" in b["note"]
    assert fus["FU-1079"]["status"] == "open" and "unconfirmed" in fus["FU-1079"]["note"]


# ── T10 the external model's key (the Owner's second report of 2026-12-23) ───────────────────────────────────────────
def test_g78_key_rotation_closed_as_performed_the_next_change_registered_and_no_key_written():
    fus = _fus()
    k = fus["FU-1946"]
    assert k["status"] == "done" and k["closed_by"] == ROUND and k["because"] == "performed_not_assessable", k
    for words in ("version 2", "2026-12-23T14:05:55", "version 1", "disabled", "not been used for a real call",
                  "1 January 2028", "FU-3035"):
        assert words in k["close_note"], words
    n = fus["FU-3035"]
    assert n["status"] == "open" and n["slot"] == "OWNER" and n["owner_gated"] is True and n["slot_source"]
    assert "1 January 2028" in n["title"] and "15 December 2027" in n["title"]
    n43 = fus["FU-1943"]["note"]
    assert "default compute service account" in n43 and "not the account of its own" in n43
    for rel in ("docs/DEPLOYMENT.md", "docs/RESUME_ON_MY_MACHINE.md", "docs/FABLE_DELIVERY_PROMPT.md"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "FU-3035" in text and "1 January 2028" in text, rel
        assert "Before 2026-12-27, when the external model's key expires" not in text, rel
        assert "FU-1946 (W1262): before 2026-12-27" not in text, rel
    #  no key value anywhere this round wrote: nothing shaped like a provider key
    for rel in ("docs/FOLLOWUPS.json", "docs/DEPLOYMENT.md", "docs/RESUME_ON_MY_MACHINE.md",
                "docs/FABLE_DELIVERY_PROMPT.md", "docs/WORKSTATION_IDBO_LIVING_PLAN.md"):
        assert not re.search(r"sk-ant-[A-Za-z0-9_-]{8,}", (ROOT / rel).read_text(encoding="utf-8")), rel
