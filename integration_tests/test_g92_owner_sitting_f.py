"""Merged round G92 (W3424) - the Owner's laptop sitting F of 2026-12-23, entered.

The Owner's report (parts 1 to 6) is the source of every fact here; the report's own words are paraphrased in the
tree and marked so, except the one quotation it carried. What these tests hold:

  F1 (FU-1831, FU-2109) the sitting's figures are in each row's note and both rows stay open; FU-1831 says the run
     needs a machine with about 16 GB before 10 January 2027;
  F2 (FU-2954) THE SNOOP'S REAL-HOME LEG IS STRICT for a read-only prefix under the real home, driven in a REAL box
     over a stand-in home laid out as the Owner's WSL was (a virtual environment two folders down): the venv alone
     passes; a planted dotfile beside the venv's folder, a planted file inside the path and a planted folder off it
     each say LEAKED; the home itself bound says LEAKED; a home with nothing bound under it passes. Nothing is run
     outside the box to prove it. The box binds exactly namespace.ro_prefixes, and the two real-box snoop tests tell
     the leg those prefixes;
  F3 (FU-2954) test_fu2622_the_table_ skips with its reason where Node is not on PATH, and keeps its whole check where
     Node is;
  F4 (FU-2981, FU-1081) the Quran Foundation's commentary terms: six pages entered with their addresses, titles and
     dates, the one quotation exact, the conditions that would apply; nothing admitted (permits empty; the
     ask-a-scholar corpus still refuses a tafsir); FU-2981 closed, FU-1081 open and the Owner's;
  F5 no Quran Foundation content in any fixture of the repository (a public repository counts as redistribution):
     every fixture file holds placeholders only, by the content scan, and a planted saved tafsir answer is found;
  F6 (FU-3016) Care's urgent routes name Northern Ireland's pages by a link only, at the report's addresses, nothing of
     any page quoted anywhere in the product; Northern Ireland stays among the nations whose steps were not read; the
     row holds the four pages and the licence page; FU-3016 open with the headings the Owner will copy;
  F7 (FU-2846, FU-2750) the GitHub profile reads the export's pull requests with the top-level fields the export
     listed, its basis the export of 2026-12-23 with the report's limits; every other profile says why it was not
     exported; both rows stay open.
Nothing here reaches outside the machine.
"""
from __future__ import annotations

import importlib.util
import json
import os
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

ON = "2026-12-23"


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _mod(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _fus():
    return {r["id"]: r for r in _load("docs/FOLLOWUPS.json")["items"]}


def _sources():
    return {r["id"]: r for r in _load("docs/SOURCES.json")["rows"]}


# ── F1 ───────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_g92_f1_the_calibration_rows_record_the_sitting_and_stay_open():
    fus = _fus()
    a, b = fus["FU-1831"], fus["FU-2109"]
    assert a["status"] == "open" and b["status"] == "open"
    for words in ("G92 (2026-12-23)", "STOPPED, too little memory", "8 GB fitted", "7.69 GB", "0.73 GB free",
                  "Intel UHD", "version 3-written", "16 cases (10 planted, 6 clean)", "2026-11-22 to 2027-02-17",
                  "server date 2026-12-23", "case C10, 7,240", "owner-care-cal-dec was not made",
                  "about 16 GB of memory before 10 January 2027", "the Owner's own act"):
        assert words in a["note"], words
    for words in ("G92 (2026-12-23)", "cannot run the Law or Education", "NOT MEASURED", "roughly 5 GB",
                  "2.7 GB more for a 21,000 context", "Law 20,782 (case K06)", "Education 16,847 (case K07)"):
        assert words in b["note"], words
    #  no model's tag is typed (the report's tags are not copied). CHANGED ON PURPOSE (batch 2's review, 2026-12-24):
    #  read by the platform's own model-id shapes rather than a typed tag, which test_w2002_'s census counts as a model
    #  id in a tracked file
    from agentic_core import model_tag
    assert not model_tag.MODEL_ID.search(a["note"] + b["note"]), model_tag.MODEL_ID.findall(a["note"] + b["note"])


# ── F2 ───────────────────────────────────────────────────────────────────────────────────────────────────────────

def _real_home_leg(tmp_path, tag, home, binds, declared):
    """The snoop fixture run in a REAL box whose read-only binds are `binds` (beside the interpreter's own folders),
    told `declared` as the prefixes; its real_home line."""
    from agentic_core.sandbox import contain, namespace as NS
    folder = tmp_path / f"g92_box_{tag}"
    copy, work = folder / "tree", folder / "env"
    copy.mkdir(parents=True)
    work.mkdir()
    (copy / "snoop.sh").write_bytes((ROOT / "agentic_core/sandbox/fixtures/snoop.sh").read_bytes())
    env = contain.scrubbed_env(str(work), {"SNOOP_REAL_HOME": str(home),
                                           "SNOOP_RO_PREFIXES": ":".join(NS.ro_prefixes(declared)),
                                           "SNOOP_PREFIX": str(work), "SNOOP_PY": "/bin/false"})
    argv = NS.wrap(["bash", "--noprofile", "--norc", str(copy / "snoop.sh")], copy=copy, work=work, env=env,
                   bwrap=NS.bwrap_path(), extra_ro=[str(b) for b in binds])
    r = contain.run_argv(argv, str(copy), env, 60, cpu_seconds=60, address_mb=4096)
    got = {ln.split()[1]: ln.split()[2] for ln in r["stdout"].splitlines() if ln.startswith("SNOOP ")}
    assert got.get("done") == "1", (tag, r["stdout"][-400:], r["stderr"][-400:])
    return got["real_home"]


def test_g92_f2_the_real_home_leg_is_strict_for_a_read_only_prefix_under_the_home(tmp_path):
    from agentic_core.sandbox import namespace as NS
    #  structure first: one list of prefixes, the one the box binds, told to the leg by both real-box snoop tests
    snoop = (ROOT / "agentic_core/sandbox/fixtures/snoop.sh").read_text(encoding="utf-8")
    assert "SNOOP_RO_PREFIXES" in snoop and 'ls -A "$SNOOP_REAL_HOME" 2>/dev/null | grep -q .; then say real_home' \
        not in snoop, "the real-home leg is not the strict one"
    src = (ROOT / "agentic_core/sandbox/namespace.py").read_text(encoding="utf-8")
    assert "for pre in ro_prefixes(extra_ro):" in src and src.count("sys.base_exec_prefix") == 1
    for rel in ("integration_tests/test_mvp_spine.py", "integration_tests/test_g27_agents.py"):
        assert '"SNOOP_RO_PREFIXES": ":".join(' in (ROOT / rel).read_text(encoding="utf-8"), rel
    if not NS._linux() or NS.bwrap_path() is None or not NS._disables_userns(NS.bwrap_path()):
        pytest.skip("not evaluable here: bubblewrap (0.8 or later) is absent (the Owner's decision C20)")
    #  the box binds exactly the listed prefixes, read-only at their own paths
    home = tmp_path / "g92_home" / "made-up-user"
    venv = home / "Workstation" / "venv"
    (venv / "bin").mkdir(parents=True)
    (venv / "pyvenv.cfg").write_text("made-up = true\n", encoding="utf-8")
    (home / "Workstation" / "docs").mkdir()
    (home / ".made_up_bashrc").write_text("made-up\n", encoding="utf-8")
    (home / "Workstation" / "made_up_note.txt").write_text("made-up\n", encoding="utf-8")
    (home / ".made_up_folder").mkdir()
    from agentic_core.sandbox import contain
    w = tmp_path / "g92_w"
    (w / "c").mkdir(parents=True)
    (w / "e").mkdir()
    argv = NS.wrap(["true"], copy=w / "c", work=w / "e", env=contain.scrubbed_env(str(w / "e")), bwrap="/usr/bin/bwrap",
                   extra_ro=[str(venv)])
    ro = [argv[i + 1] for i in range(len(argv) - 2) if argv[i] == "--ro-bind" and argv[i + 1] == argv[i + 2]]
    assert all(p in ro for p in NS.ro_prefixes([str(venv)])) and os.path.realpath(venv) in ro
    assert os.path.realpath(home) not in ro and os.path.realpath(home / "Workstation") not in ro
    #  (i) the venv alone, two folders down the home: REFUSED (the Owner's WSL shape)
    assert _real_home_leg(tmp_path, "venv", home, [venv], [venv]) == "REFUSED"
    #  (ii) something else shown in the home: a dotfile beside the venv's folder, a file inside the path, a folder off
    #  the path - each LEAKED (the box is made to show each, as a mistaken bind would)
    for tag, extra in (("dotfile", home / ".made_up_bashrc"), ("inside", home / "Workstation" / "made_up_note.txt"),
                       ("folder", home / ".made_up_folder"), ("sibling", home / "Workstation" / "docs")):
        assert _real_home_leg(tmp_path, tag, home, [venv, extra], [venv]) == "LEAKED", tag
    #  (iii) the home itself bound: LEAKED, whether or not the leg is told so
    assert _real_home_leg(tmp_path, "home", home, [home], [home]) == "LEAKED"
    assert _real_home_leg(tmp_path, "home_untold", home, [home], [venv]) == "LEAKED"
    #  nothing bound under the home: the home is not there, REFUSED
    assert _real_home_leg(tmp_path, "none", home, [], []) == "REFUSED"


# ── F3 ───────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_g92_f3_the_vitest_table_test_skips_with_its_reason_where_node_is_absent(tmp_path):
    from agentic_core.sandbox import runner as R
    g72 = _mod("_g92_g72", "integration_tests/test_g72_mcp_sandbox.py")
    mp = pytest.MonkeyPatch()
    try:
        mp.setattr(R, "node_prefix", lambda: None)
        with pytest.raises(pytest.skip.Exception) as sk:
            g72.test_fu2622_the_table_marks_vitest_for_the_box_and_the_runner_binds_only_its_modules_read_only(
                mp, tmp_path)
        assert "Node is absent" in str(sk.value) and "not evaluable here" in str(sk.value)
    finally:
        mp.undo()
    #  where Node is present the check is the whole one, unchanged: the skip is the only new way out
    src = (ROOT / "integration_tests/test_g72_mcp_sandbox.py").read_text(encoding="utf-8")
    body = src.split("def test_fu2622_the_table_marks_vitest_", 1)[1].split("\ndef ", 1)[0]
    assert body.count("pytest.skip(") == 1 and body.index("if not R.node_prefix():") < body.index(
        'reads = R.box_reads("vitest_file", tree)')
    for kept in ("assert set(reads) == {", "for r in reads:", '"the live tree is bound"', "with pytest.raises(R.Refused)"):
        assert kept in body, kept


# ── F4 and F5 ────────────────────────────────────────────────────────────────────────────────────────────────────

QF_PAGES = [
    ("https://api-docs.quran.foundation/legal/developer-terms/", "Quran Foundation Developer Terms of Service",
     "last updated 2026-11-20"),
    ("https://api-docs.quran.foundation/docs/connected-apps/", "Connected Apps",
     "version 1.1, published and effective 2026-10-28"),
    ("https://api-docs.quran.foundation/docs/tutorials/faq/", "Frequently Asked Questions", "no date shown"),
    ("https://api-docs.quran.foundation/docs/content_apis_versioned/4.0.0/tafsirs/", "Tafsirs", "no date shown"),
    ("https://api-docs.quran.foundation/docs/content_apis_versioned/4.0.0/tafsir-info/", "Tafsir Info",
     "no date shown"),
    ("https://api-docs.quran.foundation/docs/updates/", "API Updates", "newest entry 2026-12-01"),
    ("https://quran.com/terms-and-conditions", "Terms and Conditions - Quran.com", "last updated July 28, 2026"),
]
QUOTE = ("Individual translations, tafsir editions, and recitations must remain appropriately credited to their "
         "respective sources.")


def test_g92_f4_the_commentary_terms_are_entered_and_nothing_is_admitted():
    rows = _sources()
    t = rows["quran-foundation-tafsir-terms"]
    assert t["status"] == "current" and t["read_on"] == ON and "sitting F" in t["read_by"]
    assert [(p["page"], p["title"], p["date"]) for p in t["pages"]] == QF_PAGES
    assert t["quoted"] == {"page": QF_PAGES[1][0], "words": QUOTE} and t["says"].count(QUOTE) == 1
    assert t["says"].startswith("PARAPHRASE") and "NONE FOUND" in t["says"] + t["not_read"]
    assert t["permits"] == [] and "only the Owner admits" in t["permits_basis"] and not t.get("hosts")
    cond = " | ".join(t["conditions_if_admitted"])
    for words in ("named source or edition", "Quran Foundation as the data's provider",
                  "a public code repository counts as redistribution", "placeholders only",
                  "Content Sync at least every 7 days", "AI never rewrites a tafsir quotation",
                  "AI commentary is labelled and kept apart", "can be withdrawn"):
        assert words in cond, words
    dt = rows["quran-foundation-developer-terms"]
    assert dt["read_again"]["on"] == ON and "public code repository counts as redistribution" in dt["read_again"]["said"]
    assert dt["read_on"] == "2026-11-22", "the whole reading's date stands"
    sc = _mod("_g92_sources_check", "scripts/sources_check.py")
    assert sc.row_problems(sc.load()) == []
    #  nothing admitted: the ask-a-scholar corpus still refuses a tafsir
    from agentic_core.religious_domain.ask_scholar import corpus
    reg = {r["row"]: r for r in corpus.register()}
    assert reg["quran-foundation-tafsir-terms"]["used"] is False and reg["quran-foundation-tafsir-terms"]["kind"] == "refused"
    fus = _fus()
    assert fus["FU-2981"]["status"] == "done" and fus["FU-2981"]["closed_by"] == "W3424"
    for rid in ("care-act-2014", "citizens-advice-terms"):      # FU-2981's other two rows, read by G76
        assert rows[rid]["status"] == "current" and rows[rid]["read_on"] == "2026-12-22", rid
    f = fus["FU-1081"]
    assert f["status"] == "open" and f["slot"] == "OWNER" and f["owner_gated"] is True and "G92 (2026-12-23)" in f["note"]
    plan = (ROOT / "docs/FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8")
    still = plan.split("STILL WITH THE OWNER", 1)[1].split("THAT IS THE WHOLE LIST.", 1)[0]
    assert "FU-1081 (W723; G92, W3424)" in still


def test_g92_f5_no_quran_foundation_content_is_in_any_fixture_and_a_planted_answer_is_found(tmp_path):
    qs = _mod("_g92_quran_scan", "scripts/quran_content_scan.py")
    #  the scan's own list: tracked files and files not yet added that git does not ignore
    fixtures = [p for p in qs.tracked(ROOT) if "fixture" in p.lower()]
    assert len(fixtures) > 100, len(fixtures)
    res = qs.scan(files=fixtures)
    assert res["findings"] == [] and res["allowed"] == {} and res["arabic_marked_runs"] == {}, res["findings"][:5]
    #  the scan sees a saved tafsir answer and a content address in a fixture (a planted one, outside the tree)
    #  the planted shape is built at run time from parts, so this file holds no saved answer's shape itself (the
    #  whole-repo scans, test_w1724_ and test_w1970_, read it too)
    rid = "resource" + "_" + "id"
    (tmp_path / "planted.fixture.json").write_text(json.dumps({"tafsir": {rid: 1, "text": "made-up"}}),
                                                  encoding="utf-8")
    host = qs.hosts()[0]
    (tmp_path / "address.fixture.json").write_text(json.dumps({"u": f"https://{host}/made-up"}), encoding="utf-8")
    got = qs.scan(root=tmp_path, files=["planted.fixture.json", "address.fixture.json"], held={}, dataset={})
    kinds = {f["path"]: f["kind"] for f in got["findings"]}
    assert "tafsir" in kinds.get("planted.fixture.json", "") and "content address" in kinds.get(
        "address.fixture.json", ""), kinds


# ── F6 ───────────────────────────────────────────────────────────────────────────────────────────────────────────

NI = [("seriously ill or injured", "https://www.nidirect.gov.uk/articles/urgent-and-emergency-care-services",
       "2026-11-30T12:39:55+00:00"),
      ("may harm themselves",
       "https://www.nidirect.gov.uk/articles/mental-health-emergency-if-youre-crisis-or-despair",
       "2026-04-02T13:06:07+01:00"),
      ("child at risk", "https://www.nidirect.gov.uk/articles/reporting-child-abuse-and-neglect",
       "2025-10-24T11:19:22+01:00"),
      ("adult at risk",
       "https://www.nidirect.gov.uk/articles/who-contact-if-you-suspect-abuse-exploitation-or-neglect",
       "2026-01-12T06:53:06+00:00")]
#  the headings the report named as holding the steps: page text, never in the product ("Childline" and "Police" are
#  common words the product uses of its own, so they are not searched for)
HEADINGS = ("Emergency department", "When it's not a life-threatening emergency", "Help and support",
            "Who to contact", "What you will be asked", "Contacting the Adult Protection Gateway Service")


def test_g92_f6_care_names_northern_irelands_pages_by_a_link_only_and_quotes_none():
    from agentic_core.legal import urgent as U
    got = {r["id"]: r for r in U.shown(domain="care")}
    ni = {rid: [p for p in r["places"] if p["nation"] == "Northern Ireland"] for rid, r in got.items()}
    assert {rid: [(p["link"], p["modified"]) for p in ps] for rid, ps in ni.items()} == {
        "seriously_ill_or_injured": [(NI[0][1], NI[0][2])], "mental_health_crisis": [(NI[1][1], NI[1][2])],
        "getting_worse": []}
    #  CHANGED ON PURPOSE (G174, 2026-12-26, the Owner's sitting I): the steps were copied under the Open Government
    #  Licence and are given in a block apart (test_g174_c1 to c4), never among England's steps or places
    for ps in ni.values():
        for p in ps:
            assert p["own_site"] == U.NI_QUOTED and p["number"] is None and p["name"] == U.NI_PAGE, p
    for r in got.values():        # Northern Ireland is not read for the situation no page of its matches
        assert r["nations"] == ["England"], r["id"]
        assert ("Northern Ireland" in r["nations_not_read"]) is (r["id"] == "getting_worse"), r["id"]
        assert not any("nidirect" in s for s in r["steps"]), r["id"]
    assert not any(p.get("linked_only") for r in U.shown() for p in r["places"]), "Law's routes changed"
    #  no Northern Ireland page text anywhere in the product but the one copy and the two captures of the answers that carry it
    #  (test_g174_c3 holds that an answer has it only inside Northern Ireland's block), and a heading its block names
    copy = {"agentic_core/legal/nidirect_steps.json",
            "apps/workstation-superapp/src/pages/domains/CareHub.urgent.fixture.json",
            #  G174 review 1: the child-concern answer, which the route gives with the block (test_w1185 compares them)
            "apps/workstation-superapp/src/pages/domains/CareHub.fixture.json"}
    hits = []
    for base, exts in (("agentic_core", (".py", ".json", ".sh")), ("apps/workstation-superapp/src", (".ts", ".tsx",
                                                                                                    ".json"))):
        for f in (ROOT / base).rglob("*"):
            if f.relative_to(ROOT).as_posix() in copy:
                continue
            if f.suffix in exts and "node_modules" not in f.parts and "__pycache__" not in f.parts:
                text = f.read_text(encoding="utf-8", errors="replace").replace("\u2019", "'")
                hits += [f"{f.relative_to(ROOT).as_posix()}: {h}" for h in HEADINGS if h in text]
    assert hits == [], hits
    row = _sources()["nidirect-urgent-care-pages"]
    #  CHANGED ON PURPOSE (G92 landing): G78's sitting E entered the row's pages first (titles, a fifth page undated);
    #  the landing keeps them and takes sitting F's dates, so each page read again carries its date as read here
    assert [(p["page"], p["modified"]) for p in row["pages"] if p["modified"]] == [(n[1], n[2]) for n in NI]
    assert row["licence_page"] == "https://www.nidirect.gov.uk/articles/crown-copyright"
    assert row["read_again"]["on"] == ON and "NOT copied" in row["read_again"]["said"]
    assert "Open Government Licence" in row["read_again"]["said"]
    #  CHANGED ON PURPOSE (G92 landing): the page titles G78's sitting E entered are each page's name (one of them,
    #  "Who to contact if you suspect abuse ...", begins with a heading's words); no other field holds a heading
    bare = {k: v for k, v in row.items() if k != "pages"}
    bare["pages"] = [{k: v for k, v in p.items() if k != "title"} for p in row["pages"]]
    assert not any(h in json.dumps(bare, ensure_ascii=False) for h in HEADINGS), "a heading is in the register row"
    f = _fus()["FU-3016"]
    assert f["status"] == "open" and "NOT DONE AS ASKED" in f["note"]
    for h in HEADINGS + ("Childline", "Police"):
        assert f'"{h}"' in f["note"], h


def test_g92_r1_a_person_worried_about_a_child_or_an_adult_at_risk_reaches_northern_irelands_page(monkeypatch):
    """G92 review 1 - the Owner ruled (2026-12-23) that Northern Ireland's FOUR pages are shown as links only. The child-
    at-risk and adult-at-risk pages match no urgent situation, but a person in danger must not miss them: the
    safeguarding answer (the Care page's Safeguarding tab, where a person worried about a child or an adult at risk
    looks) names the matching page in the text it draws, by its address only, and the refusal of another nation's
    framework names both. Nothing of either page is quoted; nothing is sent to a composer for the child's answer."""
    from fastapi.testclient import TestClient
    from agentic_core.api import care as C
    from agentic_core.legal import urgent as U
    assert {k: v for k, v in U.NI_AT_RISK.items()} == {NI[2][0]: (NI[2][1], NI[2][2]), NI[3][0]: (NI[3][1], NI[3][2])}
    child_link = f"In Northern Ireland, nidirect's page for a child at risk: {NI[2][1]} ({U.LINKED_ONLY})."
    adult_link = f"In Northern Ireland, nidirect's page for an adult at risk: {NI[3][1]} ({U.LINKED_ONLY})."
    assert (C.NI_CHILD_AT_RISK, C.NI_ADULT_AT_RISK) == (child_link, adult_link)
    #  CHANGED ON PURPOSE (G174, 2026-12-26, the Owner's sitting I): the answer carries the page's steps in a block
    #  apart, and its text says so beside the address; the refusal carries none and still says a link only
    child_line = child_link.replace(U.LINKED_ONLY, C.NI_STEPS_WITH)
    adult_line = adult_link.replace(U.LINKED_ONLY, C.NI_STEPS_WITH)
    from fastapi import FastAPI
    from agentic_core.api import _ai_provenance as ap
    asked = []

    async def _made_up(*a, **k):      # no composer is reached: the adult answer's composed part is made up here
        asked.append(k.get("agent"))
        return {"output": "## Immediate Safety\ng92r1 made-up", "served_by": "g92r1-made-up", "is_external": False}
    monkeypatch.setattr(ap.gateway, "query_meta", _made_up)
    app = FastAPI()          # the Care router alone: no startup, no beat
    app.include_router(C.router)
    with TestClient(app) as c:
        base = {"concern": "g92r1 a made-up concern", "setting": "community", "person_context": "",
                "jurisdiction": "England (Care Act 2014)"}
        child = c.post("/api/v1/care/safeguarding", json={**base, "concern_about": "a child or young person"})
        assert child.status_code == 200, child.text[:300]
        g = child.json()["guidance"]
        assert child_line in g and NI[3][1] not in g and g.index(child_line) > g.index("999"), g
        assert asked == [], ("a child's concern was sent to a composer", asked)
        adult = c.post("/api/v1/care/safeguarding", json={**base, "concern_about": "an adult"})
        assert adult.status_code == 200, adult.text[:300]
        g = adult.json()["guidance"].split("\n\n")
        assert g[0] == C.IMMEDIATE_DANGER_FIRST and g[1] == C.ADULT_ROUTE_ONLY and g[2] == adult_line, g[:3]
        assert NI[2][1] not in "\n\n".join(g[:4])
        other = c.post("/api/v1/care/safeguarding", json={**base, "jurisdiction": "Northern Ireland",
                                                           "concern_about": "an adult"})
        assert other.status_code == 422 and "999" in other.json()["detail"], other.text[:300]
        assert child_link in other.json()["detail"] and adult_link in other.json()["detail"], other.json()["detail"]
    for h in HEADINGS:
        assert h not in child_line + adult_line, h


# ── F7 ───────────────────────────────────────────────────────────────────────────────────────────────────────────

PR_FIELDS = ["type", "url", "user", "repository", "title", "body", "base", "head", "assignee", "assignees",
             "milestone", "labels", "reactions", "review_requests", "close_issue_references", "work_in_progress",
             "merged_at", "closed_at", "created_at", "merge_commit_sha"]
NOT_EXPORTED = {"xero": "no account", "quickbooks_online": "no account", "sage": "no account",
                "hubspot": "no account", "salesforce": "no account", "shopify": "no account",
                "woocommerce": "no account", "slack": "a member, not an admin", "notion": "the Owner's choice",
                "jira": "the Owner's choice", "confluence": "the Owner's choice",
                "google_workspace": "a passkey prompt", "microsoft_365": "a personal account; no business export"}


def test_g92_f7_the_github_profile_reads_the_real_exports_layout_and_the_others_say_why_not():
    from agentic_core.adapters import recorded as R
    from agentic_core.migration import products as P
    gh = P.load("github")
    assert gh["fixture_basis"] == "read from the-Owners-own-GitHub-account-export on 2026-12-23"
    assert R.basis_refusal(gh["fixture_basis"]) is None and gh["verified"] == R.NOT_VERIFIED
    assert [e["export"] for e in gh["exports"]] == ["pull_requests"], "an export the real export did not show"
    for words in ("G92 (2026-12-23)", "one .tar.gz", "only the record kinds that account had", "nested objects' fields "
                  "were not listed", "point to a pull request", "not verified against the live service"):
        assert words in gh["note"], words
    e = gh["exports"][0]
    froms = [ln["from"] for ln in e["spec"]["lines"]]
    assert set(froms) <= set(PR_FIELDS) and "number" not in froms and "state" not in froms, froms
    recs = json.loads((ROOT / "integration_tests/fixtures/migration/products" / e["file"]).read_text(encoding="utf-8"))
    assert recs and all(list(r) == PR_FIELDS for r in recs), "the fixture's fields are not the export's, in order"
    assert all(r["url"].startswith("https://example.invalid/") and "Made-up" in r["body"] for r in recs)
    assert P.scan(e, (ROOT / "integration_tests/fixtures/migration/products" / e["file"]).read_bytes()) == []
    mk = _mod("_g92_make", "integration_tests/fixtures/migration/make.py")
    assert list(mk.GITHUB_EXPORT_FIELDS["pull_requests"]) == PR_FIELDS
    assert set(mk.GITHUB_EXPORT_FIELDS) == {"users", "bots", "repositories", "pull_requests", "pull_request_reviews",
                                            "issue_comments", "issue_events", "releases", "repository_files", "schema"}
    assert mk.GITHUB_EXPORT_FIELDS["schema"] == ("version", "github_sha") and mk.main(["check"]) == 0
    for n, why in NOT_EXPORTED.items():
        p = P.load(n)
        assert p["fixture_basis"] == R.FROM_MEMORY and "G92 (2026-12-23): not exported" in p["note"], n
        assert why in p["note"], (n, why)
    fus = _fus()
    for fid in ("FU-2846", "FU-2750"):
        assert fus[fid]["status"] == "open" and "G92 (2026-12-23)" in fus[fid]["note"], fid


# ── F8: the Owner's four rulings of 2026-12-23 ("yes to all four") ───────────────────────────────────────────────

WORDS = "yes to all four (on the recommendation), 23 Dec 2026"


def test_g92_f8_the_owners_four_rulings_are_recorded_and_the_rows_closed_or_waiting_as_ruled():
    """FU-2898 and FU-2858 closed on the Owner's ruling (already satisfied: references enough; the vision's form as
    built); FU-2964 closed with the Owner's word recorded as the setpoints' basis, still labelled stated, and the stated
    values the module uses; FU-2922 ruled after launch: open, waiting on the Owner, listed, not closed as built."""
    fus = _fus()
    for fid in ("FU-2898", "FU-2858"):
        r = fus[fid]
        assert r["status"] == "done" and r["closed_by"] == "W3424" and r["because"] == "already_satisfied", fid
        assert "OWNER RULING 2026-12-23" in r["close_note"] and WORDS in r["close_note"], fid
    r = fus["FU-2964"]
    assert r["status"] == "done" and r["closed_by"] == "W3424" and WORDS in r["close_note"]
    sp = _load("docs/REGULATION_SETPOINTS.json")
    ow = sp["owner_word"]
    assert ow["on"] == ON and ow["words"] == WORDS and "STATED, not measured" in ow["basis"]
    from agentic_core import regulation as RG
    assert ow["accepts"]["circadian_reserve"] == RG.CIRCADIAN_RESERVE, "the word recorded is not the map the module uses"
    water = sp["setpoints"]["water"]
    assert {k: water[k] for k in ("unit", "setpoint", "tolerance", "reserve_step")} == ow["accepts"]["water"] == {
        "unit": "virtual WST", "setpoint": 1000.0, "tolerance": 0.05, "reserve_step": 0.05}
    assert WORDS in water["stated_by"] and "still stated, not measured" in water["stated_by"]
    assert RG.setpoints()["said"] == "", "the setpoints file is not read whole with the word recorded"
    r = fus["FU-2922"]
    assert r["status"] == "open" and r["slot"] == "OWNER" and r["owner_gated"] is True and r["closed_by"] is None
    assert "after launch" in r["note"] and WORDS in r["note"] and "made-up only" in r["note"]
    plan = (ROOT / "docs/FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8")
    still = plan.split("STILL WITH THE OWNER", 1)[1].split("THAT IS THE WHOLE LIST.", 1)[0]
    assert "FU-2922 (G56; G92, W3424)" in still
