"""Merged round G76 - the Owner's publisher reads of 2026-12-22 (Owner sitting D), entered.

The Owner's laptop session read the publishers' own pages the G61 list asked for and reported them in chat on
2026-12-22; the text file attached to that report did not reach the building session, so each row says what the report
carried and no more, and says the address is the register's own (page_basis, FU-3018). What these tests hold:

  R1 each row read is current, read on 2026-12-22 by "the Owner's laptop session, reported 2026-12-22", with its page,
     the figures and dates the report quoted, what was not carried (not_read) and its page_basis;
  R2 each row NOT read stays named and not read with the reason (the standards body's bot check; the LSB reports and
     the regulator's guidance, PDF files; the Quran Foundation's commentary terms; Understanding by Design, read in
     part only); no reading leaks into one;
  R3 the dates the report corrected are the ones the tree states: the machinery regulation applies from 20 January
     2027 (never 14 January), the EU cyber rules from 11 December 2027;
  R4 the scholarly providers stay not to be used (permits empty) and their operating row's published rate is the
     public pool's query figure, never below the platform's own rate;
  R5 the regulatory applicability rows name the sources read and stay unresolved; the register's check passes;
  R6 prayer times: no parameter is changed; the two differences go to OWNER/scholar rows;
  R7 the export profiles say what was read (QuickBooks Online differs; Sage probably; Shopify matches) and still load;
  R8 the follow-ups the reads satisfy are closed with their rest carried, and the rows read in part stay open;
  R9 Care's safeguarding entry reads its row now: read, and no section quoted.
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

ON = "2026-12-22"
BY = "the Owner's laptop session, reported 2026-12-22"
#  id -> words the report quoted that the row must say
READ = {
    "eu-machinery-regulation-2023-1230": ("20 January 2027",),
    "framework-cambridge-igcse": ("Cambridge",),
    "framework-international-baccalaureate": ("International Baccalaureate",),
    "framework-montessori": ("Association Montessori Internationale",),
    "nidirect-urgent-care-pages": ("Open Government Licence",),
    "nhs-inform-scotland-urgent-pages": ("linked to only, not copied",),
    "nhs-111-wales-urgent-pages": ("linked to only, not copied",),
    "crossref-rest-api-terms": ("5 requests a second for a single DOI", "1 a second for queries", "10 and 3"),
    "europe-pmc-web-services-terms": ("each article's own licence governs", "only through Europe PMC's own services",
                                      "no rate limit is published"),
    "dp-charges-regulations-2018": ("52, 78 or 3,763 pounds",),
    "eu-cyber-resilience-act-2024-2847": ("11 December 2027",),
    "mcp-registry-docs": ("preview, with no guarantees",),
    "care-act-2014": ("16 December 2026",),
    "citizens-advice-terms": ("personal, non-commercial use only",),
}
UNREAD = {"iso-10218-1": "bot check", "iso-10218-2": "bot check", "iso-13482": "bot check", "iso-ts-15066": "bot check"}
#  CHANGED ON PURPOSE (G174, the Owner's sitting I of 2026-12-26): Understanding by Design and the regulator's reports
#  were read, and nidirect's pages read again whole (test_g174_owner_sitting_i holds each as read)
READ_LATER = {"nidirect-urgent-care-pages": "2026-12-26"}
#  CHANGED ON PURPOSE (G92, W3424): the Quran Foundation's commentary terms were read at the Owner's laptop sitting F
#  (2026-12-23) and their row is current (test_g92_owner_sitting_f holds it)


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _mod(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _rows():
    return {r["id"]: r for r in _load("docs/SOURCES.json")["rows"]}


def test_g76_r1_each_row_read_is_entered_with_its_date_reader_page_and_quoted_figures():
    rows = _rows()
    for rid, said in READ.items():
        r = rows[rid]
        assert r["status"] == "current", (rid, r["status"])
        assert r["read_on"] == READ_LATER.get(rid, ON), (rid, r["read_on"])
        assert rid in READ_LATER or r["read_by"] == BY, (rid, r["read_by"])
        #  G78 CHANGED ON PURPOSE: sitting E (2026-12-23) reported each row's address, so page_basis is gone and the
        #  row says it was read again (test_g78_sitting_e T3)
        assert r["page"].startswith("https://") and "page_basis" not in r and r["read_again"]["on"] == "2026-12-23", rid
        assert str(r.get("not_read") or "").strip(), (rid, "says nothing of what the report did not carry")
        assert "NOT READ" not in r["says"], (rid, "a read row still says it was not read")
        for words in said:
            assert words in r["says"], (rid, words)
        assert "to_read" not in r, (rid, "a row read still lists what it is to read")
    #  the NIM re-read kept beside the first reading, whose first clause section 1 of the options quotes
    nim = rows["nvidia-nim-faq"]
    assert nim["read_on"] == ON and BY in nim["read_by"] and "round W679" in nim["read_by"]
    for words in ("up to 16 GPUs", "14 December 2026", "searched, not read whole", "Not adopted (MQ40) stands"):
        assert words in nim["says"], words
    acc = (ROOT / "docs/ACCELERATION_OPTIONS.md").read_text(encoding="utf-8")
    assert "up to 16 GPUs" in acc and "FU-3017" in acc and "https://" not in acc
    #  a row re-read with no newer update says so, and its first reading's date stands
    for rid in ("gov-uk-sa103s-short-pages", "gov-uk-self-assessment-deadlines"):
        r = rows[rid]
        assert r["read_again"] == {"on": ON, "by": BY, "said": "no newer update than the reading above"}, rid
        assert r["read_on"] == "2026-11-28" and "no newer update" in r["says"], rid
    sc = _mod("_g76_sources_check", "scripts/sources_check.py")
    d = sc.load()
    assert sc.row_problems(d) == []


def test_g76_r2_rows_not_read_stay_named_and_not_read_with_the_reason():
    rows = _rows()
    for rid, why in UNREAD.items():
        r = rows[rid]
        assert r["status"] == "named_not_read", rid
        assert not r.get("page") and not r.get("read_on"), (rid, "a row not read carries a page or a date")
        assert why in r["not_read"], (rid, why)
    for rid in ("iso-10218-1", "iso-10218-2", "iso-13482", "iso-ts-15066"):
        assert rows[rid]["says"].startswith("NOT READ.") and "could not be opened" in rows[rid]["not_read"], rid
    lsb = rows["lsb-ai-consumer-expectations-2026"]
    #  CHANGED ON PURPOSE (G174, 2026-12-26, the Owner's sitting I): the page and both reports were read whole
    assert lsb["read_on"] == "2026-12-26" and "read whole" in lsb["read_by"] and len(lsb["reports"]) == 2


def test_g76_r3_the_corrected_dates_are_the_ones_the_tree_states():
    hits = []
    pat = re.compile(r"14 January 2027|2027-01-14")
    for base, exts in (("agentic_core", (".py", ".json")), ("docs", (".json",)),
                       ("apps/workstation-superapp/src", (".ts", ".tsx", ".json"))):
        for f in (ROOT / base).rglob("*"):
            if f.suffix in exts and not any(p in ("node_modules", "dist", "__pycache__") for p in f.parts):
                if f.name in ("FOLLOWUPS.json", "ASSURANCE_GRAPH.json"):
                    continue
                for n, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                    if pat.search(line) and re.search(r"(?i)machinery|2023/1230", line):
                        hits.append(f"{f.relative_to(ROOT).as_posix()}:{n}")
    assert hits == [], ("the machinery regulation is dated 14 January somewhere", hits)
    rows = _rows()
    assert rows["eu-machinery-regulation-2023-1230"]["says"].startswith("Applies from 20 January 2027")
    reg = {r["id"]: r for r in _load("docs/REGULATORY_APPLICABILITY.json")["rows"]}
    assert "11 December 2027" in reg["eu-cyber-resilience"]["note"]
    for rid in ("uk-money-tokenisation", "uk-money-custody"):
        assert "25 October 2027" in reg[rid]["note"] and "FU-3014" in reg[rid]["note"], rid


def test_g76_r4_the_scholarly_providers_stay_not_to_be_used_and_their_published_rate_is_entered():
    rows = _rows()
    for rid in ("crossref-rest-api-terms", "europe-pmc-web-services-terms"):
        #  CHANGED ON PURPOSE (Owner's reading sitting, 2026-12-26): G152 entered permits no wider than the quoted words;
        #  Europe PMC's metadata may not be kept, and no abstract or full text of either (test_g152_)
        assert rows[rid]["permits"] and rows[rid]["hosts"], rid
        assert rows[rid]["permits_keeping"] == (["metadata"] if rid.startswith("crossref") else []), rid
    ops = {r["id"]: r for r in _load("docs/SCHOLARLY_PROVIDERS.json")["rows"]}
    c, e = ops["retrieval_crossref"]["rate_limit"], ops["retrieval_europe_pmc"]["rate_limit"]
    assert c["published_rps"] == 1 and c["platform_rps"] <= c["published_rps"], c
    assert "5 a second for a single DOI" in c["published_rps_basis"] and "10 and 3" in c["published_rps_basis"]
    assert e["published_rps"] is None and "no rate limit is published" in e["published_rps_basis"], e
    sc = _mod("_g76_sources_check_b", "scripts/sources_check.py")
    d = sc.load()
    assert sc.scholarly_problems(d) == [] and sc.reached_but_not_permitted(d)[0] == []


def test_g76_r5_the_regulatory_rows_name_the_sources_read_and_stay_unresolved():
    reg = {r["id"]: r for r in _load("docs/REGULATORY_APPLICABILITY.json")["rows"]}
    assert reg["uk-dp-fee"]["sources"] == ["dp-charges-regulations-2018"]
    assert reg["eu-cyber-resilience"]["sources"] == ["eu-cyber-resilience-act-2024-2847"]
    for rid in ("uk-dp-fee", "eu-cyber-resilience", "uk-money-tokenisation", "uk-money-custody",
                "uk-care-intended-purpose", "uk-money-simulated-wst", "uk-money-subscription"):
        assert reg[rid]["status"] == "unresolved" and "owner_record" not in reg[rid], rid
    #  CHANGED ON PURPOSE (G148, 2026-12-26): the regulator's two pages on software were read whole and named on Care's
    #  CHANGED ON PURPOSE (Owner's reading sitting, 2026-12-26): both name the sources the sitting read whole
    for rid in ("uk-money-simulated-wst", "uk-money-subscription"):
        assert "uksi-2017-752-payment-services" in reg[rid]["sources"] and "2026-12-22" in reg[rid]["note"], rid
    assert reg["uk-care-intended-purpose"]["sources"] and "2026-12-22" in reg["uk-care-intended-purpose"]["note"]
    rr = _mod("_g76_regulatory_register", "scripts/regulatory_register.py")
    assert rr.problems(_load("docs/REGULATORY_APPLICABILITY.json"), _load("docs/SOURCES.json"),
                       _load("docs/BEFORE_PUBLIC_RELEASE.json")) == []


def test_g76_r6_no_prayer_time_parameter_is_changed_and_the_differences_go_to_a_scholar():
    from agentic_core.religious_domain.worship import prayer_times as pt
    assert {k: (m["fajr_angle"], m["isha_angle"], m["isha_minutes"]) for k, m in pt.METHODS.items()} == {
        "mwl": (18.0, 17.0, None), "isna": (15.0, 15.0, None), "egypt": (19.5, 17.5, None),
        "makkah": (18.5, None, 90), "karachi": (18.0, 18.0, None)}, "a prayer-time parameter was changed"
    fus = {r["id"]: r for r in _load("docs/FOLLOWUPS.json")["items"]}
    for fid, words in (("FU-3012", ("13 and 13", "Canada", "15 and 15")), ("FU-3015", ("120 minutes", "Ramadan", "90"))):
        r = fus[fid]
        assert r["status"] == "open" and r["slot"] == "OWNER" and r["owner_gated"] is True, fid
        assert r["title"].startswith("OWNER/scholar: ") and "H52" in r["why"], fid
        for w in words:
            assert w in r["title"] + r["why"], (fid, w)
    assert fus["FU-2857"]["status"] == "open" and "secondary source" in fus["FU-2857"]["note"]


def test_g76_r7_the_export_profiles_say_what_was_read_and_still_load():
    from agentic_core.adapters import recorded as R
    from agentic_core.migration import products as P
    prof = {n: _load(f"agentic_core/migration/profiles/{n}.json")
            for n in ("quickbooks_online", "sage", "shopify", "xero", "salesforce", "woocommerce")}
    for n, p in prof.items():
        P.check_profile(p)
        assert p["fixture_basis"] == R.FROM_MEMORY and p["verified"] == R.NOT_VERIFIED, n
        assert "G76 (2026-12-22)" in p["note"], n
    assert "Excel" in prof["quickbooks_online"]["note"] and "FU-3010" in prof["quickbooks_online"]["note"]
    assert "probably differs" in prof["sage"]["note"] and "FU-3011" in prof["sage"]["note"]
    assert "match this profile" in prof["shopify"]["note"]
    for n in ("xero", "salesforce", "woocommerce"):
        assert "lists no columns" in prof[n]["note"], n


def test_g76_r8_the_follow_ups_closed_carry_their_rest_and_those_read_in_part_stay_open():
    fus = {r["id"]: r for r in _load("docs/FOLLOWUPS.json")["items"]}
    for done, rest in (("FU-2137", "FU-3016"), ("FU-2298", "FU-3013"), ("FU-2757", "FU-3017")):
        assert fus[done]["status"] == "done" and fus[done]["closed_by"] == "W6176", done
        assert rest in fus[done]["close_note"] + fus[done].get("note", ""), (done, rest)
        #  CHANGED ON PURPOSE (G148, 2026-12-26): FU-3017 closed (the CI install-step times are recorded)
        #  CHANGED ON PURPOSE (Owner's reading sitting, 2026-12-26): FU-3013 closed (the words quoted, the permits entered)
        assert fus[rest]["status"] == ("done" if rest in ("FU-3017", "FU-3013") else "open"), rest
    #  CHANGED ON PURPOSE (G174, 2026-12-26, the Owner's sitting I): FU-2061, FU-2062 and FU-2106 closed
    later = ("FU-2061", "FU-2062", "FU-2106")
    for fid in ("FU-1079", "FU-2039", *later, "FU-2750", "FU-2846", "FU-2857", "FU-2982"):
        assert fus[fid]["status"] == ("done" if fid in later else "open") and "G76 (2026-12-22)" in fus[fid]["note"], fid
    #  G78 CHANGED ON PURPOSE: sitting E (2026-12-23) closed FU-3014 (the crypto page) and FU-3018 (the addresses)
    #  CHANGED ON PURPOSE (G92, W3424): FU-2981's last row (the commentary terms) was read at sitting F, so it closed
    assert fus["FU-2981"]["status"] == "done" and fus["FU-2981"]["closed_by"] == "W3424"
    assert "G76 (2026-12-22)" in fus["FU-2981"]["note"]
    #  CHANGED ON PURPOSE (Owner's reading sitting, 2026-12-26): FU-2754 closed (each row names a dated source)
    assert fus["FU-2754"]["status"] == "done" and "G76 (2026-12-22)" in fus["FU-2754"]["note"]
    assert fus["FU-3016"]["status"] == "open" and fus["FU-3016"]["slot"].startswith("P")
    #  CHANGED ON PURPOSE (G189, 2026-12-26): G159's review moved these two to the Owner: each waits for a real export
    for fid in ("FU-3010", "FU-3011"):
        r = fus[fid]
        assert r["status"] == "open" and r["slot"] == "OWNER" and r["owner_gated"] is True, fid
        assert r["slot_source"].startswith("waits for a real export of each product, the Owner's"), (fid, r["slot_source"])
    for fid in ("FU-3014", "FU-3018"):
        assert fus[fid]["status"] == "done" and fus[fid]["closed_by"] == "W3419", fid


def test_g76_r9_cares_safeguarding_entry_reads_its_row_as_read_and_quotes_no_section():
    import agentic_core.api.care as care
    tools, _review = care._sources_now(care._TOOLS)
    sg = [t for t in tools if t["id"] == "safeguarding"][0]
    src = [s for s in sg["sources"] if s["id"] == "care-act-2014"][0]
    assert src["read"] is True and src["read_on"] == ON and src["page"].startswith("https://"), src
    assert "not read" not in sg["standard"] and "no section of it is quoted" in sg["standard"], sg["standard"]
