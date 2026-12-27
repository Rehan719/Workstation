"""G152 - what the Owner's reading sitting of 26 Dec 2026 lets the tree say and do (docs/SOURCES.json's rows of that day).

(1) FU-3431, FU-3137, FU-2754: every row the sitting read names the applicability rows it was read for, each names it back
and stays unresolved; the two subscription-contract questions stand word for word in the solicitor's list and pack.
(2) FU-3013 (P10.5, P10.6): the permits no wider than the providers' own quoted words. An abstract in an answer is dropped at
the one gate; Europe PMC's records are shown with credit and written nowhere; no full text is asked for; the setting is off,
so nothing is sent.
(3) Tanzil: commercial use "not settled", both quotations kept, the free tools' permits as they were; the sourced text reaches
no price, sale, shop, contract, bill or paid export. Every Arabic word here is built from code points and says nothing.
Nothing here connects outward: a MockTransport stands for each provider and the socket layer refuses."""
from __future__ import annotations

import ast
import datetime
import json
import re
import socket
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ON = "2026-12-26"
#  a made-up five-word "verse" of single repeated letters, and the same words with a vowel mark after each letter
_L = [chr(0x628), chr(0x62A), chr(0x62B), chr(0x62C), chr(0x62F), chr(0x631)]
BARE = " ".join(ch * 3 for ch in _L)
MARKED = " ".join((ch + chr(0x64E)) * 3 for ch in _L)


def _doc(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _sources():
    return {r["id"]: r for r in _doc("docs/SOURCES.json")["rows"]}


def _reg():
    return {r["id"]: r for r in _doc("docs/REGULATORY_APPLICABILITY.json")["rows"]}


# ═══ (1) the applicability register (P13.16) ═══════════════════════════════════════════════════════════════════════════
NINE = ("uk-dp-fee", "uk-care-intended-purpose", "uk-money-simulated-wst", "uk-money-subscription", "uk-money-marketplace",
        "uk-money-custody", "uk-money-tokenisation", "uk-money-swf", "eu-cyber-resilience")
SUBSCRIPTION = ("uksi-2026-1365-dmcca-commencement-4", "dmcca-2024-part-4-chapter-2",
                "uksi-2026-1275-subscription-contracts")


def test_g152_p1316_every_row_read_for_an_applicability_row_is_named_on_it_dated_and_every_row_stays_unresolved():
    src, reg = _sources(), _reg()
    linked = [(s, a) for s in src.values() for a in s.get("read_for") or []]
    #  CHANGED ON PURPOSE (G174, FU-3440, 2026-12-26): the forming of a company, read at sitting I, is the thirteenth
    ids = {s["id"] for s, _ in linked}
    assert len(ids) == 13 and "companies-act-2006-forming-a-company" in ids, sorted(ids)
    for s, a in linked:
        assert s["id"] in reg[a]["sources"], (s["id"], a, "read for the row and not named on it")
        assert s["read_on"] == ON and s["status"] == "current" and s["page"].startswith("https://") and s["not_read"], s["id"]
    for rid in SUBSCRIPTION:
        assert {"uk-money-subscription", "uk-consumer-terms"} == set(src[rid]["read_for"]), rid
    for rid in NINE:
        dated = [i for i in reg[rid]["sources"] if src[i]["status"] == "current" and src[i].get("read_on")]
        assert dated, (rid, "names no dated primary source (FU-2754)")
        assert "No primary source" not in reg[rid]["note"], (rid, "still says none is read")
    for r in reg.values():
        assert r["status"] == "unresolved" and "owner_record" not in r, r["id"]
    #  facts only: nothing says a law does or does not apply to this product
    for s in {s["id"]: s for s, _ in linked}.values():
        said = " ".join([s["says"], json.dumps(s.get("duties") or {})])
        assert not re.search(r"(?i)\b(applies|apply|does not apply|not required) to (this|the) (platform|product)", said), s["id"]
    for rid in ("uk-money-simulated-wst", "uk-money-subscription", "uk-money-custody", "uk-money-investment",
                "uk-money-tokenisation", "uk-money-swf", "uk-consumer-terms", "uk-money-marketplace",
                "uk-care-intended-purpose"):
        assert "not decided here" in reg[rid]["note"], rid


def test_g152_fu3431_the_two_questions_stand_word_for_word_in_the_solicitors_list_and_pack_and_none_is_answered():
    from agentic_core.ivva import outside_review as O
    src = _sources()
    asked = src["dmcca-2024-part-4-chapter-2"]["questions_for_the_solicitor"]
    assert len(asked) == 2 and "section 254" in asked[0] and "1 January 2027" in asked[1]
    draft = (ROOT / "docs/compliance/CONSUMER_INFORMATION_QUESTIONS_DRAFT.md").read_text(encoding="utf-8")
    pack = (ROOT / "docs/assurance/outside_review/pack-solicitor.md").read_text(encoding="utf-8")
    kept = {q["id"]: q for q in _doc("docs/assurance/REVIEW_REQUESTS.json")["questions"]}
    fresh = {q["id"]: q for q in O.questions(O.read_inputs())[0]}
    holding = [s for s in src.values() if s.get("questions_for_the_solicitor")]
    assert {s["id"] for s in holding} >= {"dmcca-2024-part-4-chapter-2", "tanzil-text-licence",
                                          "europe-pmc-web-services-terms"}
    for s in holding:
        for n, words in enumerate(s["questions_for_the_solicitor"], 1):
            q = kept[f"Q-SRC-{s['id']}-{n}"]
            assert q == fresh[q["id"]] and q["question_as_written"] == words and q["role"] == "a solicitor", q["id"]
            assert f"> {words}\n" in pack and q["state"] == "prepared" and not set(q) & set(O.ANSWER_KEYS), q["id"]
    for words in asked:
        assert f"> {words}\n" in draft
    assert kept["Q-SRC-dmcca-2024-part-4-chapter-2-1"]["unblocks"]["rows"] == ["uk-money-subscription", "uk-consumer-terms"]
    assert O.draft_problems("docs/compliance/CONSUMER_INFORMATION_QUESTIONS_DRAFT.md") == []


def test_g152_review2_no_register_or_draft_still_says_what_the_sitting_changed():
    """Review 2 (2026-12-26): words the sitting made untrue, left beside the new ones."""
    from agentic_core.ivva import outside_review as O
    src, reg = _sources(), _reg()
    for rid in ("crossref-rest-api-terms", "europe-pmc-web-services-terms"):
        says = src[rid]["says"]
        assert "CORRECTED 2026-12-26" in says.split("Permits stays empty")[-1], (rid, "says its permits are empty")
    for rel in ("docs/PERMITTED_USE.json", "docs/PROVIDER_FEATURES.json"):
        for r in _doc(rel)["rows"]:
            if r["id"] in ("retrieval_crossref", "retrieval_europe_pmc"):
                said = json.dumps(r)
                assert "admission is false" not in said and "not read: FU-SCI-m" not in said, (rel, r["id"])
                assert "2026-12-25" in said, (rel, r["id"], "the Owner's dated decision is not named")
    drafts = {n: " ".join((ROOT / f"docs/compliance/{n}_DRAFT.md").read_text(encoding="utf-8").split()) for n in
              ("CARE_INTENDED_PURPOSE", "CONSUMER_INFORMATION_QUESTIONS", "PROCESSORS_AND_DPO_QUESTIONS", "DPIA_CORE")}
    for n, text in drafts.items():
        for stale in ("names no source read", "names no primary source", "laptop list", "on FU-2754's list",
                      "own words not quoted", "others still not read", "own rule on such terms is not read"):
            assert stale not in text, (n, stale)
        assert O.draft_problems(f"docs/compliance/{n}_DRAFT.md") == [], n
    for sid in reg["uk-care-intended-purpose"]["sources"]:
        assert f"[row: {sid}]" in drafts["CARE_INTENDED_PURPOSE"], sid
    assert "s.65" in src["cra-2015-part-2"]["says"]                 # the rule the consumer draft states, from the row it cites
    assert "professional, G128's IP" in (ROOT / "docs/assurance/REVIEW_REQUESTS.md").read_text(encoding="utf-8")


# ═══ (2) the two scholarly providers (P10.5, P10.6) ═══════════════════════════════════════════════════════════════════
CR, EP = "crossref-rest-api-terms", "europe-pmc-web-services-terms"


def test_g152_fu3013_the_permits_are_no_wider_than_the_words_quoted_beside_them():
    from agentic_core.science import egress
    src = _sources()
    c, e = src[CR], src[EP]
    assert c["permits"] == ["query the REST API for metadata, within its stated rate and concurrency limits",
                            "use and keep the metadata, for any purpose, other than abstracts"]
    assert e["permits"] == ["query the RESTful web service for metadata, through its own interface and without crowding "
                            "out other users", "show a bibliographic result to the person who asked, with credit to Europe "
                            "PMC, other than abstracts"]
    assert c["permits_keeping"] == ["metadata"] and e["permits_keeping"] == []
    for r in (c, e):
        assert egress.PERMIT_ABSTRACT not in r["permits"] and egress.PERMIT_FULL_TEXT not in r["permits"]
        quoted = {q["on"] for q in r["words"]["quoted"]}
        assert {"querying", "keeping metadata", "keeping abstracts"} <= quoted, r["id"]
        assert "NOT permitted" in r["permits_basis"] and "is off, so nothing is sent" in r["permits_basis"]
        #  each quotation the basis leans on is one of the row's own
        for words in re.findall(r"(?<=[ (])'([^']{15,})'(?=[);,. ])", r["permits_basis"]):
            assert any(words.rstrip(".") in q["words"] for q in r["words"]["quoted"]), (r["id"], words)
    assert "do not name Europe PMC" in e["permits_basis"] and "Privacy Notice" in e["permits_basis"]
    assert e["questions_for_the_solicitor"] and "may this platform keep" in e["questions_for_the_solicitor"][0].lower()
    assert egress.metadata_may_be_kept("retrieval_crossref") is True
    assert egress.metadata_may_be_kept("retrieval_europe_pmc") is False
    for p in ("retrieval_crossref", "retrieval_europe_pmc"):
        assert not egress.may_keep(p, "abstract") and not egress.may_keep(p, "full_text"), p


@pytest.fixture()
def gate(tmp_path, monkeypatch):
    """The tree's own registers (only each terms row's read_on moved to today, so this never goes stale), the counts and the
    evidence store in tmp_path, the made-up fixtures behind a MockTransport, and no socket."""
    import httpx
    from agentic_core.science import egress, evidence
    d = _doc("docs/SOURCES.json")
    for r in d["rows"]:
        if r["id"] in (CR, EP):
            r["read_on"] = datetime.date.today().isoformat()
    p = tmp_path / "SOURCES.json"
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(egress, "SOURCES", p)
    monkeypatch.setattr(egress, "_BUCKETS", {})
    monkeypatch.setattr(egress, "_CIRCUITS", {})
    monkeypatch.setattr(egress, "counts_path", lambda: tmp_path / "counts" / "egress_counts.json")
    clock = {"t": 1000.0}
    monkeypatch.setattr(egress, "_clock", lambda: clock["t"])
    monkeypatch.setattr(egress, "_wall", lambda: 1.7e9 + clock["t"])
    monkeypatch.setattr(egress, "_sleep", lambda s: clock.__setitem__("t", clock["t"] + s))
    store = tmp_path / "evidence"
    monkeypatch.setattr(evidence, "_path", lambda key: store / f"{key}.json")
    monkeypatch.setenv("AUTH_ENABLED", "false")
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.delenv("SCHOLARLY_RETRIEVAL", raising=False)
    tried = []

    def refuse(*a, **k):
        tried.append(a[1:2])
        raise AssertionError("G152: a socket was asked to connect")
    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    fx, seen = ROOT / "integration_tests/fixtures", []

    def answer(r):
        seen.append((r.url.host, r.url.path))
        q = dict(r.url.params)
        if "crossref" in r.url.host:
            name = "scholarly_crossref_works_search" + ("" if q.get("cursor") in (None, "*") else "_page2")
        else:
            name = "scholarly_europepmc_search" + ("" if q.get("cursorMark") in (None, "*") else "_page2")
        return httpx.Response(200, content=(fx / f"{name}.json").read_bytes())
    monkeypatch.setattr(egress, "_TRANSPORT", httpx.MockTransport(answer))
    yield {"seen": seen, "tried": tried, "store": store, "on": lambda: monkeypatch.setenv("SCHOLARLY_RETRIEVAL", "true")}
    assert tried == []


def _abstracts():
    """Every made-up abstract of the fixtures, as plain words long enough to look for."""
    from agentic_core.science.providers import plain
    out = []

    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k in ("abstract", "abstractText") and isinstance(v, str):
                    out.append(plain(v))
                else:
                    walk(v)
        elif isinstance(x, list):
            [walk(v) for v in x]
    for f in (ROOT / "integration_tests/fixtures").glob("scholarly_*_search*.json"):
        walk(json.loads(f.read_text(encoding="utf-8")))
    out = [a for a in out if a and len(a) > 15]
    assert len(out) >= 5, "the fixtures hold no abstract, so nothing would be tested"
    return out


def test_g152_p105_the_setting_is_off_so_nothing_is_sent_though_both_providers_are_admitted(gate, monkeypatch):
    from agentic_core.science import egress, search
    from agentic_core.science.providers import crossref, europepmc
    assert egress.retrieval_on() is False and egress.admitted("retrieval_crossref") == (False, egress.OFF)
    with monkeypatch.context() as mp:                       # the setting is all that stands between: both are admitted
        mp.setenv("SCHOLARLY_RETRIEVAL", "true")
        for p in ("retrieval_crossref", "retrieval_europe_pmc"):
            assert egress.admitted(p) == (True, "admitted"), p
    plan = {"query": "made-up sediment", "rows": 20, "data_class": "person_entered"}
    for ad in (crossref, europepmc):
        got = ad.search(plan)
        assert got["said"] == "not searched: " + egress.OFF and got["records"] == [], got
    m = search.run(None, None, search.plan("How does made-up sediment move?", ["made-up sediment"]))
    assert m["kept"] == 0 and m["shown_records"] == [] and gate["seen"] == [], gate["seen"]
    #  the words a zero result and a refused provider are said in (P10.6), typed here and not read from the code
    from agentic_core.science.providers import not_searched, searched
    assert searched([], 0, 1, False)["said"] == "searched; nothing matched"
    assert not_searched({"kind": "refused", "said": "why"})["said"] == "not searched: why"
    #  no tracked file turns it on
    import subprocess
    files = subprocess.run(["git", "grep", "-lE", r"^[^#]*SCHOLARLY_RETRIEVAL['\"]?\s*[=:]\s*['\"]?true", "--", ".",
                            ":!integration_tests", ":!docs/*.md"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    assert files == [], files


def test_g152_fu3013_an_abstract_in_an_answer_is_dropped_before_anything_is_stored_or_shown(gate):
    from agentic_core.science import egress, enquiry
    from agentic_core.science.providers import crossref, europepmc
    gate["on"]()
    words = _abstracts()
    for prov, op, params in (("retrieval_crossref", "works_search", {"query": "made-up sediment", "rows": 20}),
                             ("retrieval_europe_pmc", "search", {"query": "made-up sediment", "pageSize": 20})):
        a = egress.request(prov, op, params, data_class="person_entered")
        flat = json.dumps(a, ensure_ascii=False, default=str)
        assert a["ok"] and a["raw"] is None and '"dropped"' in flat, (prov, "the raw answer, or no abstract dropped")
        assert not [w for w in words if w[:25] in flat], (prov, "an abstract left the gate")
    #  an adapter handed one another way drops it too, and still says the provider has one
    for ad, raw in ((crossref, {"DOI": "10.5555/made-up.g152", "abstract": "<jats:p>Made-up words here.</jats:p>"}),
                    (europepmc, {"id": "1", "source": "MED", "pmid": "91520001", "abstractText": "Made-up words here."})):
        r = ad.record(raw)
        assert r["abstract"] is None and r["source"]["rights"]["abstract_available"] is True, r
        assert "Made-up words" not in json.dumps(r)
    got = enquiry.run(None, None, "How does made-up sediment move?", "standard", terms=["made-up sediment"],
                      lookup=lambda ref: {"state": "searched", "said": "made up", "records": []})
    shown = json.dumps(got, ensure_ascii=False)
    kept = "".join(p.read_text(encoding="utf-8") for p in gate["store"].glob("*.json"))
    assert got["state"] == "answered" and got["answer"]["verified"] and got["answer"]["shown_not_kept"], got.get("said")
    for w in words:
        assert w[:25] not in shown, "an abstract was shown"
        assert w[:25] not in kept, "an abstract was stored"


def test_g152_fu3013_europe_pmcs_records_are_shown_with_credit_and_written_nowhere(gate):
    from agentic_core.science import enquiry, evidence, library, search
    from agentic_core.science.providers import NotKept, europepmc, keep
    gate["on"]()
    m = search.run(None, None, search.plan("How does made-up sediment move?", ["made-up sediment"]))
    by = {e["provider"]: e for e in m["providers"]}
    assert m["state"] == "searched" and by["crossref"]["kept"] == m["kept"] == 16, m["said"]
    assert by["europepmc"]["kept"] == 0 and by["europepmc"]["source_ids"] == [] and by["europepmc"]["not_kept"] == 16
    assert m["shown_not_kept"] == len(m["shown_records"]) == 16 and "16 shown and not kept" in m["said"]
    for r in m["shown_records"]:
        assert r["credit"] == "from Europe PMC" and r["kept"] is False and "no permission to keep" in r["said"], r
    kept = "".join(p.read_text(encoding="utf-8") for p in gate["store"].glob("*.json"))
    doc = evidence.read(None)
    assert {s["provider"] for s in doc["sources"].values()} == {"crossref"}, "a record of another provider was stored"
    only_epmc = [r for r in m["shown_records"] if not r["ids"].get("doi")]
    assert only_epmc, "the fixture holds no record only Europe PMC gives"
    for r in m["shown_records"]:
        assert not (r["ids"].get("pmid") and f'"{r["ids"]["pmid"]}"' in kept), (r["ids"], "its id was stored")
    for r in only_epmc:
        assert r["title"] not in kept, r["title"]
    assert "shown_records" not in kept
    #  asked again: Crossref's answer may be read from the cache; Europe PMC's is asked for, never read from a store
    c = search.run(None, None, search.plan("How does made-up sediment move?", ["made-up sediment"]))
    used = {e["provider"]: e["cache"]["used"] for e in c["providers"]}
    assert used == {"crossref": True, "europepmc": False}, used
    #  the last line: keep refuses such a record, whole or joined to another provider's, before anything is written
    rec = europepmc.record({"id": "91520002", "source": "MED", "pmid": "91520002", "title": "A made-up record"})
    n = len(evidence.read(None)["sources"])
    with pytest.raises(NotKept, match="Europe PMC"):
        keep(None, None, rec)
    assert len(evidence.read(None)["sources"]) == n
    #  the library: a PMID resolved at Europe PMC is shown once with its credit; what is kept is what the person typed
    lib = library.add_by_id(None, None, pmid="91520002", lookup=lambda ref: {"state": "searched", "said": "made up",
                                                                             "records": [rec]})
    assert lib["shown_record"]["title"] == "A made-up record" and lib["shown_record"]["credit"] == "from Europe PMC"
    assert "A made-up record" not in "".join(p.read_text(encoding="utf-8") for p in gate["store"].glob("*.json"))
    #  a retraction only Europe PMC states is said beside the kept record of the same work, and is not stored on it
    shown = [{"ids": {"doi": "10.5555/made-up.g152"}, "credit": "from Europe PMC", "status": {"state": "retracted"}}]
    assert enquiry._also_said({"doi": "10.5555/made-up.g152"}, shown) == ["from Europe PMC: this work is retracted"]
    assert enquiry._also_said({"doi": "10.5555/made-up.other"}, shown) == []


def test_g152_fu3013_a_watched_topic_keeps_nothing_of_europe_pmcs_and_says_how_many_it_did_not_compare(gate, monkeypatch):
    from agentic_core.science import observatory as Ob
    gate["on"]()
    monkeypatch.setattr(Ob, "_due_put", lambda *a, **k: None)
    made = Ob.create_topic(None, None, question="How does made-up sediment move?", terms=["made-up sediment"],
                           providers=["crossref", "europepmc"])
    rep = Ob.run_topic(None, None, None, made["id"])
    assert rep["not_compared"] == 16 and "a retraction among them" in rep["said"] and len(rep["shown_records"]) == 16, rep
    kept = "".join(p.read_text(encoding="utf-8") for p in gate["store"].glob("*.json"))
    assert "90000002" not in kept and "europepmc:" not in kept.lower().replace('"europepmc"', "")


def test_g152_fu3013_no_full_text_is_asked_for_while_the_terms_row_does_not_permit_it(gate):
    from agentic_core.science import egress
    gate["on"]()
    a = egress.request("retrieval_europe_pmc", "full_text", {"pmcid": "PMC9000001"}, full_text=True,
                       data_class="person_entered")
    assert a["ok"] is False and "terms row does not permit it" in a["said"] and gate["seen"] == [], a


# ═══ (3) the Tanzil Project's text ═════════════════════════════════════════════════════════════════════════════════════
def test_g152_tanzil_commercial_use_is_not_settled_both_quotations_stand_and_the_free_tools_permits_are_unchanged():
    from agentic_core.economy import not_for_sale as N
    from agentic_core.religious_domain import api as Q
    t = _sources()["tanzil-text-licence"]
    assert t["licence_check"]["commercial_use"] == "not settled" == N.commercial_use()
    assert "before Tanzil's FAQ was read" in t["licence_check"]["commercial_use_basis"]
    w = t["commercial_words"]
    assert "This Quran text can be used in any website or application" in w["licence_page"]["words"]
    assert w["faq"]["words"].endswith("They are available for non-commercial purposes.")
    #  the page the FAQ points to lists the text, so the FAQ's words reach it on their face; which governs is not settled
    res = w["resources_page"]
    assert res["read_on"] == ON and "Quran Text, Quran Translations and Quran Metadata" in res["says"] and res["read_by"]
    assert "resources page" not in t["not_read"]
    for said in (w["said"], t["licence_check"]["commercial_use_basis"]):
        assert "the FAQ's words reach the text on their face, the licence page does not carry the limit, and which governs " \
               "is not settled" in said, said
    assert t["permits"] == ["show the text verbatim, unchanged, crediting the Tanzil Project with a link to tanzil.net and "
                            "keeping its copyright notice", "bundle verbatim copies in an application on those conditions"]
    assert Q.device_storable_editions() == ["quran-simple", "quran-simple-enhanced", "quran-uthmani"]
    #  CHANGED ON PURPOSE (merged round G187, FU-2164): the Owner's file is pinned, one file and no other, which settles
    #  nothing about commercial use
    assert t["dataset_pins"] == {"docs/quran/tanzil-uthmani-v1.1.txt":
                                 "7f30c647331a61100ebf24a80507dc0fcdd9f2df97f1312b5b2dfcb982a7f326"}
    #  asked on 26 Dec 2026, as the laptop session reports: until an answer is recorded nothing here moves
    fus = _doc("docs/FOLLOWUPS.json")["items"]
    ask = [r for r in fus if r["title"].startswith("OWNER: the Tanzil Project was asked on 2026-12-26")]
    assert len(ask) == 1 and ask[0]["slot"] == "OWNER" and "as the Owner's laptop session reports" in ask[0]["why"]
    assert t["asked"]["on"] == ON and len(t["asked"]["asked"]) == 4 and "laptop session" in t["asked"]["reported_by"]
    assert t["asked"]["answer"] is None and ask[0]["status"] == "open", "an answer moves the row, its permits and this guard"
    landed = next(r for r in fus if r["id"] == "FU-2164")
    assert (landed["status"], landed["closed_by"]) == ("done", "W3527") and "nothing that is sold" in landed["note"]


#  THE CENSUS: every module that reads the sourced text (its fetch, its cache, its dataset, or its routes), and nothing else
READS = re.compile(r"\bfetch_ayah_arabic\b|\b_?_?QURAN_CACHE\b|\b_cache_read\(|quran_quotes_api|\b_qag\.dataset\(|"
                   r"\bsourced_search\b|\bget_surah\b|\bget_ayah\b|quran_cache|/api/v1/qep/(?:surah|ayah)\b|"
                   r"/api/v1/quran/quotes|_QURAN_API\b")
FREE_TOOLS = ("agentic_core/religious_domain/", "agentic_core/api/quran_quotes.py", "agentic_core/api/religion.py",
              "agentic_core/api/qep_children.py", "agentic_core/ai/quran_arabic_gate.py")
OTHERS = {"agentic_core/app_mvp.py": "mounts the quotes route",
          "agentic_core/auth/testers.py": "names the routes a tester opens",
          "agentic_core/retention.py": "says how long the cache is kept",
          "agentic_core/privacy_facts.py": "says what the cache holds",
          "agentic_core/api/_waiting_census.py": "names each store in a table and opens none (G149; its guard holds that)",
          "agentic_core/api/scholar_review.py": "a scholar's review page of the sourced text",
          "agentic_core/economy/not_for_sale.py": "the refusal itself: it reads the cache to recognise the text"}
MONEY = ("agentic_core/economy/", "agentic_core/commercial/", "agentic_core/interop/commerce/", "agentic_core/interop/ap2/",
         "agentic_core/vbs/", "agentic_core/catalog/", "agentic_core/api/marketplace.py", "agentic_core/api/pricing.py",
         "agentic_core/api/economy.py", "agentic_core/api/deliverables.py", "agentic_core/api/genesis.py",
         "agentic_core/api/vsb.py")


def _readers():
    out = {}
    for f in (ROOT / "agentic_core").rglob("*.py"):
        text = f.read_text(encoding="utf-8", errors="replace")
        #  what the module's code reads: comments and docstrings name the routes too
        try:
            tree = ast.parse(text)
        except SyntaxError:
            continue
        for n in ast.walk(tree):
            if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and ast.get_docstring(n):
                n.body = n.body[1:] or [ast.Pass()]
        hit = READS.search(ast.unparse(tree))
        if hit:
            out[f.relative_to(ROOT).as_posix()] = hit.group(0)
    return out


def test_g152_tanzil_every_reader_of_the_text_is_a_free_tool_and_no_priced_module_reads_it():
    from agentic_core.economy import price_catalogue as pc, qep_pricing as qp
    got = _readers()
    assert len(got) >= 6, got
    strange = {k: v for k, v in got.items() if not k.startswith(FREE_TOOLS) and k not in OTHERS}
    #  G183: G159's bundle names the cache in the table of what it leaves out, and reads it nowhere (driven:
    #  test_g183_the_stores_left_out_are_read_by_no_bundle_). Its name anywhere else in that module is still strange
    from bundle_left_out import only_left_out
    strange = {k: v for k, v in strange.items() if not only_left_out(k, READS.pattern)}
    assert strange == {}, ("a module reads the sourced text and is not in the census: is any use of it paid?", strange)
    paid = [k for k in got if k.startswith(MONEY) and k != "agentic_core/economy/not_for_sale.py"]
    assert paid == [], paid
    #  the pages: only the Qur'an platform's own components read it; the offline copy is that platform's
    src = ROOT / "apps/workstation-superapp/src"
    pages = {f.relative_to(src).as_posix() for f in src.rglob("*.ts*") if not re.search(r"\.test\.|fixture", f.name)
             and re.search(r"/api/v1/qep/(?:surah|ayah)|/api/v1/quran/quotes|/api/v1/religion/quran-tafsir|keepForOffline\(",
                           f.read_text(encoding="utf-8"))}
    assert pages and all(re.match(r"components/(?:qep/|QEPStudio|Hifz|Quran)|lib/offlinePack|pages/domains/(?:QEP)?Religion",
                                  p) for p in pages), pages
    worker = (ROOT / "apps/workstation-superapp/public/sw.js").read_text(encoding="utf-8")
    assert re.search(r"TEXT_ROUTES = \[(.*)\];", worker).group(1).count("qep") == 3
    #  the plans: the Qur'an platform is free always, for a person and an institution, and a catalogue that says otherwise
    #  is refused
    doc = _doc("agentic_core/economy/price_catalogue.json")
    assert doc["free_always"]["qep"] is True and pc.load()
    assert qp.check_individual_price(0.01)[0] is False and qp.check_institutional_price(0.01, 100)[0] is False


def test_g152_tanzil_no_export_of_a_deliverable_is_charged_and_no_export_reads_the_text():
    """Exports are free today, and an export of the Qur'an tools does not exist: a charge added to one, or a reader of the
    text in one, is seen here."""
    seen = 0
    for f in (ROOT / "agentic_core").rglob("*.py"):
        text = f.read_text(encoding="utf-8", errors="replace")
        if "export" not in text:
            continue
        try:
            tree = ast.parse(text)
        except SyntaxError:
            continue
        for n in ast.walk(tree):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and "export" in n.name:
                body = ast.unparse(n)
                seen += 1
                assert not re.search(r"consume_tokens|TokenLedger|record_sale|price_of\(", body), (f.name, n.name, "charged")
                assert not re.search(r"fetch_ayah_arabic|_QURAN_CACHE|quran_cache|/qep/(?:surah|ayah)", body), (f.name, n.name)
    assert seen >= 8, seen


@pytest.fixture()
def fetched_verse(tmp_path, monkeypatch):
    """A made-up "verse" in a cache of its own, as the platform keeps a fetched one."""
    from agentic_core.economy import not_for_sale as N
    from agentic_core.religious_domain import api as Q
    (tmp_path / "quran_cache").mkdir()
    (tmp_path / "quran_cache/ayah_full_1_1_quran-simple.json").write_text(
        json.dumps({"fetched_at": "x", "data": {"data": {"text": MARKED}}}), encoding="utf-8")
    monkeypatch.setattr(Q, "_QURAN_CACHE", tmp_path / "quran_cache")
    yield N


def test_g152_tanzil_the_text_is_recognised_by_its_marks_its_credit_and_its_words_and_ordinary_arabic_is_not(fetched_verse):
    N = fetched_verse
    for t in ("Tanzil Quran Text", "see {{quran:1:1:1-2}}", "from tanzil.net", _L[0] + chr(0x6D6) + _L[1],
              chr(0x671) + _L[0], BARE, "a made-up line: " + MARKED + " and more"):
        assert N.source_text_in(t), ascii(t)
        assert "not settled" in N.source_text_refusal(t)
    four = " ".join(BARE.split()[:4])
    vowelled = " ".join((ch + chr(0x650)) * 2 for ch in _L)                  # ordinary vowelled Arabic, no verse of the cache
    for t in ("A community repair plan", four, vowelled, "", None):
        assert N.source_text_in(t) is None, ascii(t)


def test_g152_tanzil_no_price_sale_shop_contract_or_bill_carries_the_text(fetched_verse, monkeypatch, tmp_path):
    import asyncio
    from fastapi import HTTPException
    from agentic_core.api import economy as E, marketplace as M
    from agentic_core.economy import invoices as I
    from agentic_core.vbs import kits as K
    N = fetched_verse
    monkeypatch.setenv("AUTH_ENABLED", "false")
    monkeypatch.setattr(M, "_listing_path", lambda i: tmp_path / f"listing_{i}.json")
    #  a deliverable: by what it holds, not only by what it is called
    ex = N.named_exclusion({"title": "A made-up booklet", "brief": "for a stall", "content": "Page one\n" + MARKED})
    assert ex and ex["id"] == "faith_content" and ex["named_by"]["field"] == "content", ex
    from agentic_core.api import pricing as P
    with pytest.raises(HTTPException) as r:
        P._refuse_if_not_for_sale({"title": "A made-up booklet", "content": MARKED})
    assert r.value.status_code == 409 and "its content:" in r.value.detail

    def made(**kw):
        return asyncio.run(M.create_listing(M.CreateListingRequest(**{"name": "A made-up poster", **kw}), None))
    #  a person's own listing: made, changed, read, bought
    for bad in ({"description": MARKED}, {"name": "The Quran as a poster"}, {"tags": ["tanzil project"]}):
        with pytest.raises(HTTPException) as r:
            made(price_wst=5, **bad)
        assert r.value.status_code == 409 and "not for sale" in r.value.detail, bad
    free = made(description=MARKED)                                            # with no price it is not a sale
    assert free["priced"] is False
    with pytest.raises(HTTPException) as r:
        asyncio.run(M.update_listing(free["id"], {"price_wst": 5}, None))
    assert r.value.status_code == 409 and M._load(free["id"]).price_wst == 0
    old = made(price_wst=5)
    stored = M._load(old["id"])
    stored.description = MARKED                                                # one priced before the rule
    M._save(stored)
    assert M._shown(stored)["priced"] is False and "NOT PRICED" in M._shown(stored)["price_basis"]
    with pytest.raises(HTTPException) as r:
        asyncio.run(M.purchase(old["id"], M.PurchaseRequest(user_id="a_made_up_buyer"), None))
    assert r.value.status_code == 409 and "not for sale" in r.value.detail
    #  an entity's shop offer
    vsb = {"id": "vsb-made-up", "name": "Made-up Prints", "domain": "retail"}
    item = {"name": "A print", "description": MARKED, "price": "5 pounds", "price_approved": True}
    with pytest.raises(K.Refused, match="not for sale"):
        K.offer_record(vsb, [item], "", "a person", "now")
    assert K.offer_record(vsb, [{**item, "description": "a plain print"}], "", "a person", "now")["items"][0]["price"]
    #  an entity's contract, always priced, and a bill's line
    monkeypatch.setattr(E, "_require_economy_access", lambda *a, **k: None)
    monkeypatch.setattr(E, "_require_known_party", lambda *a, **k: None)
    written = []
    monkeypatch.setattr(E, "_mutate_contracts", lambda fn, **k: written.append(1))
    monkeypatch.setattr(E, "_contract_ueg", lambda *a, **k: None)
    with pytest.raises(HTTPException) as r:
        asyncio.run(E.offer_contract(E.ContractRequest(client_vsb="a", provider_vsb="b", brief="Print " + MARKED), None))
    assert r.value.status_code == 409 and written == []
    asyncio.run(E.offer_contract(E.ContractRequest(client_vsb="a", provider_vsb="b", brief="Print a plain sign"), None))
    assert written == [1]
    with pytest.raises(I.InvoiceRefused, match="not for sale"):
        I._lines([{"description": MARKED, "amount_wst": 5}], 5)
    assert I._lines([{"description": "a plain sign", "amount_wst": 5}], 5)[1] == 5.0


def test_g152_review1_tanzil_the_text_respelled_put_in_another_field_or_in_parts_is_refused_and_ornaments_are_not(
        tmp_path, monkeypatch):
    """Review 1: each of these passed a priced door before it."""
    import asyncio
    from fastapi import HTTPException
    from agentic_core.api import economy as E, marketplace as M
    from agentic_core.economy import invoices as I, not_for_sale as N
    from agentic_core.religious_domain import api as Q
    from agentic_core.vbs import kits as K
    c = "".join
    #  a made-up "verse" of seven words, each of consecutive letters of the alphabet; two alifs, a hamza's carrier, a final ya
    words = [c(map(chr, w)) for w in ((0x628, 0x62A, 0x627, 0x62B, 0x62C), (0x627, 0x62F, 0x631, 0x632, 0x633),
                                      (0x634, 0x635, 0x636, 0x637), (0x623, 0x638, 0x639, 0x63A),
                                      (0x641, 0x642, 0x643, 0x644), (0x645, 0x646, 0x647, 0x648),
                                      (0x628, 0x62F, 0x639, 0x649))]
    verse = " ".join(words)
    (tmp_path / "q").mkdir()
    (tmp_path / "q/ayah_full_1_1_quran-simple.json").write_text(json.dumps({"data": {"text": verse}}), encoding="utf-8")
    monkeypatch.setattr(Q, "_QURAN_CACHE", tmp_path / "q")
    alif, hamza = chr(0x627), chr(0x623)
    for how, t in {"joined": c(words), "split": " ".join(verse.replace(" ", "")), "dotted": ".".join(c(words)),
                   "no alif": verse.replace(alif, ""), "plain alif": verse.replace(hamza, alif),
                   "Persian letters": verse.replace(chr(0x649), chr(0x6CC)).replace(chr(0x643), chr(0x6A9)),
                   "HTML entities": c(f"&#{ord(x)};" for x in verse), "alt text": f'<img src="a.png" alt="{verse}">'}.items():
        assert N.source_text_in(t), how
    assert N.source_text_in(chr(0x6DE) + " A made-up shop " + chr(0x6E9)) is None and N.source_text_in(" ".join(words[:4])) is None
    #  what is not seen is said where a person reads it
    assert N.register()["not_seen"] == N.NOT_SEEN and "fewer than five words" in N.NOT_SEEN and "picture" in N.NOT_SEEN
    page = (ROOT / "apps/workstation-superapp/src/pages/marketplace/LivingMarketplace.tsx").read_text(encoding="utf-8")
    assert "quotation under five words" in page and "picture or a recording" in page
    #  a priced listing's other fields
    monkeypatch.setenv("AUTH_ENABLED", "false")
    monkeypatch.setattr(M, "_listing_path", lambda i: tmp_path / f"listing_{i}.json")
    for f in ("author", "category", "tier"):
        with pytest.raises(HTTPException) as r:
            asyncio.run(M.create_listing(M.CreateListingRequest(name="A poster", price_wst=5, **{f: verse}), None))
        assert r.value.status_code == 409, f
    ok = asyncio.run(M.create_listing(M.CreateListingRequest(name="A poster", price_wst=5), None))
    with pytest.raises(HTTPException):
        asyncio.run(M.update_listing(ok["id"], {"price_basis": verse}, None))
    #  a bill's lines, each too short alone
    parts = (" ".join(words[:4]), " ".join(words[4:]))
    with pytest.raises(I.InvoiceRefused, match="read together"):
        I._lines([{"description": p, "amount_wst": 1} for p in parts], 2)
    #  a contract offered before the rule is not accepted
    held = {"id": "ctr-x", "client_vsb": "a", "provider_vsb": "b", "brief": verse, "status": "offered"}
    for n in ("_require_economy_access", "_require_known_party", "_contract_ueg"):
        monkeypatch.setattr(E, n, lambda *a, **k: None)
    monkeypatch.setattr(E, "_find_contract", lambda rows, cid, user=None: held)
    monkeypatch.setattr(E, "_mutate_contracts", lambda fn, **k: fn([held]))
    with pytest.raises(HTTPException) as r:
        asyncio.run(E.accept_contract("ctr-x", None))
    assert r.value.status_code == 409 and held["status"] == "offered"
    #  a shop: in the offer's terms, across two items, beside a priced item; an offer recorded before the rule; its prose
    vsb = {"id": "vsb-made-up", "name": "Made-up Prints", "domain": "retail"}
    item = {"name": "A print", "description": "plain", "price": "5 pounds", "price_approved": True}
    for items, terms in (([item], verse), ([{**item, "description": parts[0]}, {**item, "name": parts[1]}], ""),
                         ([item, {"name": "A card", "description": verse}], "")):
        with pytest.raises(K.Refused, match="carries a price"):
            K.offer_record(vsb, items, terms, "a person", "now")
    old = {**vsb, "offer": {"by_person": True, "items": [{**item, "description": verse}], "terms": ""}}
    assert [(i["price"], i["price_note"]) for i in K.offer_for(old)["items"]] == [("", K.NOT_SOLD)]
    sells = {**vsb, "offer": {"by_person": True, "items": [item], "terms": ""}}
    assert K.offer_for(sells)["items"][0]["price"] == "5 pounds"
    assert verse not in K.omit_left_out(sells, "We print signs. " + verse + ".") and K.left_out(vsb, verse, K.APPROVED) is None
