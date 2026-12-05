"""W1738 (merged round M23; FU-399 part 112, P5.1) - THE PAGE-GUARD CENSUS: which spine tests read a page's source, what
each claims, which rendered tests render the same page, and which declared data-testids a rendered test exercises.

    python scripts/page_guard_census.py            # ok, or what is stale (docs/PAGE_GUARD_CENSUS.json against the tree)
    python scripts/page_guard_census.py --write    # write docs/PAGE_GUARD_CENSUS.json from the tree (never by hand)

A count of guards read as coverage: FU-399's row still quoted W579's counts. This is the reading that replaces the
count. It is written by this script only; a round that adds or changes a spine test naming a page, a page, or a
rendered test re-runs it with --write (test_w1738_ fails while it is stale).

WHAT IS READ
- integration_tests/test_mvp_spine.py, cut into its top-level test functions (each from its `def test_` line to the
  next line at column 0 that starts a definition, a decorator or a class). A test NAMES A PAGE when its text holds a
  string literal ending in .tsx that is the path, or the end of the path, of a non-test .tsx file under
  apps/workstation-superapp/src (a bare file name naming two files names both). A test that names only rendered test
  files (*.test.tsx) is listed by them and names no page.
- DRIVES A ROUTE: its text calls the test client (`client.get(`, `.post(`, `.put(`, `.patch(`, `.delete(`).
- RENDERED TESTS of a page: the *.test.tsx files under src whose relative imports resolve to that page's file.
- CLAIM KIND, by this rule, on the test's own text (a test may make both kinds; the kind is the first that applies):
    seen    - it reads what a person sees: a page's data-testid, an element's markup (a closing tag `</x>`), an
              aria-label, a placeholder or a title attribute (page text, a chip, an empty state, an order);
    source  - otherwise, it reads the page's code: a call (axios., fetch(), a hook (useState, useEffect), an
              arrow function, a const binding, a `disabled={` binding, an interface (a binding, an import, a gate
              not disabled, a literal absent);
    unclassified - neither marker: counted, never dropped.
  OVERRIDES (below, each with its reason) replace the rule's kind for a named test; nothing else does.
- HELD BY A RENDER: RENDERS names each scan-held claim a rendered test now stands beside (the scan stays): the claim,
  the scan test, the rendered test file and the data-testids it queries.
- TESTIDS: every literal data-testid="x" in a non-test .tsx file. EXERCISED when a rendered test queries it by a
  Testing Library call, `(get|find|query)(All)?ByTestId('x')` (quotes or backticks, no ${...}), as test_w909 reads
  them; a test file that merely mentions the id does not exercise it. An id a page builds (data-testid={`a-${i}`}) is
  counted apart, by its template's fixed prefix, as exercised when a rendered test queries a template or literal that
  starts with that prefix.
- OPEN CLAUSE LEGS (W1771, FU-399 part 115): CLAUSE_LEGS names each claim about what a person sees on a page that an
  open plan item's clause names (P2.40, P2.41 and P3.30 at W1771), each by the RENDERS claim that holds it. A leg whose
  claim no RENDERS entry holds is held only by a scan: totals.open_clause_legs_scan_only counts them and test_w1771_
  fails on any (a new leg is added here with the render that holds it).
- NAMED BY AN OPEN ITEM (W1761 review 1): a seen-kind test held by no render that an open plan item names (its tag in
  the test's name, or its whole name in the item's text: OPEN_ITEM_SCANS, read at W1771; open_items_naming reads it
  live) is listed in scan_only_open_item with the item and marked so on its row (totals.scan_only_open_item). While any
  stands, an open item's clause is held only by a scan, and FU-399 (whose close needs none) stays open.
- NO OPEN ITEM'S CLAUSE: every other seen-kind test held by no render is listed in scan_only_no_open_clause and marked
  so on its row; their count (totals.scan_only_no_open_clause) is the count the one low row registered by W1761
  carries. totals.scan_only_seen_claims counts both.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPINE = "integration_tests/test_mvp_spine.py"
SRC = "apps/workstation-superapp/src"
OUT = "docs/PAGE_GUARD_CENSUS.json"

SEEN = re.compile(r"data-testid=|</[A-Za-z][A-Za-z0-9]*>|aria-label=|placeholder=|\btitle=")
SOURCE = re.compile(r"axios\.|fetch\(|useState|useEffect|=> |\bconst \w+ =|disabled=\{|interface \w+ \{")
DRIVES = re.compile(r"\bclient\.(?:get|post|put|patch|delete)\(")
TSX_LIT = re.compile(r"""["']([\w./@-]*?[\w@-]+\.tsx)["']""")
DECLARED = re.compile(r'data-testid="([^"]+)"')
TEMPLATE = re.compile(r"data-testid=\{`([^`$]*)\$\{")
QUERIED = re.compile(r"(?:get|find|query)(?:All)?ByTestId\(\s*(['\"`])([^'\"`]*?)\1")
IMPORT = re.compile(r"""from\s+['"](\.{1,2}/[^'"]+)['"]""")
TEST_START = re.compile(r"^def (test_\w+)\(", re.M)
TOP = re.compile(r"^(?:def |async def |class |@)", re.M)

#  the rule's kind replaced for a named test, each with why
OVERRIDES = {
    "test_t2_the_memorization_card_names_what_is_not_built": (
        "seen", "it reads a card's own sentences (\"Flashcards, progress heatmaps and audio looping are not built.\"): "
                "page text a person reads, held in an object literal the rule's markup markers do not see"),
}

#  W1738 - the scan-held disclosures P3.30 still needed (REMAINING_WORK_MEASURED, P3.30), each now beside a render
RENDERS = (
    {"claim": "the Genesis gate list (what a pending or rejected gate holds, from the server's list)",
     "scan": "test_p3b_r4_domain_qep_and_genesis_surfaces_say_what_exists",
     "rendered": f"{SRC}/pages/synthesis/GenesisJourney.gates.test.tsx", "testids": ["gates-holds"]},
    {"claim": "the Genesis template notes (the web app's and the phone app's, in the server's words)",
     "scan": "test_p3b_r4_domain_qep_and_genesis_surfaces_say_what_exists",
     "rendered": f"{SRC}/pages/synthesis/GenesisJourney.gates.test.tsx",
     "testids": ["webapp-template-note", "pwa-template-note"]},
    {"claim": "the Genesis attach line (what the attach control does not read)",
     "scan": "test_p3b_r4_domain_qep_and_genesis_surfaces_say_what_exists",
     "rendered": f"{SRC}/pages/synthesis/GenesisJourney.gates.test.tsx", "testids": ["attach-not-read"]},
    {"claim": "the Cockpit's review-gates panel (what a gate holds, each gate's status, decided there)",
     "scan": "test_t2b_eight_statements_say_what_the_code_beside_them_does",
     "rendered": f"{SRC}/pages/enterprise/VSBCockpit.gates.test.tsx",
     "testids": ["cockpit-review-gates", "cockpit-gate-holds", "cockpit-gate-status"]},
    #  W1770 (FU-399 part 113, P3.30) - the Quran platform's three disclosures
    {"claim": "the /qep header's stage and its link to the roadmap on the Religion hub's QEP tab",
     "scan": "test_p3b_r4_domain_qep_and_genesis_surfaces_say_what_exists",
     "rendered": f"{SRC}/pages/domains/QEPReligionHub.disclosures.test.tsx",
     "testids": ["qep-hub-stage", "qep-roadmap-link"]},
    {"claim": "the Recitation (not scored) tab and its panel's ruling that recitation is not scored",
     "scan": "test_p3b_r4_domain_qep_and_genesis_surfaces_say_what_exists",
     "rendered": f"{SRC}/pages/domains/QEPReligionHub.disclosures.test.tsx", "testids": []},
    {"claim": "the roadmap's finance card (recorded by its route, no screen sends one, no real rails) and its chip",
     "scan": "test_p3b_r4_domain_qep_and_genesis_surfaces_say_what_exists",
     "rendered": f"{SRC}/pages/domains/QEPReligionHub.disclosures.test.tsx", "testids": ["qep-feature-chip"]},
    #  W1771 (FU-399 part 114, P2.40)
    {"claim": "the Deliverables QMS chip and its tooltip, through qmsChip",
     "scan": "test_t1_r10_the_gate_reports_what_it_measured_and_marks_nothing_met_from_headings",
     "rendered": f"{SRC}/pages/Deliverables.qms.test.tsx", "testids": []},
    {"claim": "the Genesis QMS chip (a floor answer is not assessable; a structure pass is not drawn as a good result)",
     "scan": "test_t1_r10_the_gate_reports_what_it_measured_and_marks_nothing_met_from_headings",
     "rendered": f"{SRC}/pages/synthesis/GenesisJourney.qms.test.tsx", "testids": ["journey-complete-heading"]},
    {"claim": "the ResourceFabric run row (what served each resource and whether it encoded)",
     "scan": "test_t1_r41_a_stored_run_row_says_what_served_the_resource_and_whether_it_encoded",
     "rendered": f"{SRC}/pages/synthesis/ResourceFabric.engine.test.tsx", "testids": [],
     "templates": ["history-outcome-"]},    # the row's id is built per resource (history-outcome-<resource>)
    {"claim": "the ResourceFabric engine claim (an engine runs only for a facility run; the rest is narrative only)",
     "scan": "test_t1_r42_the_fabric_says_it_runs_an_engine_only_for_a_facility_run",
     "rendered": f"{SRC}/pages/synthesis/ResourceFabric.engine.test.tsx", "testids": ["resource-not-run"]},
    {"claim": "the Centres page's empty state (no centre exists; nothing hard-coded is listed)",
     "scan": "test_t1_r516_the_centres_page_lists_no_centre_that_does_not_exist",
     "rendered": f"{SRC}/pages/coe/KnowledgeHub.centres.test.tsx",
     "testids": ["coe-none", "coe-what-this-is", "coe-score"]},
    {"claim": "the cockpit's energy label (whose energy figure the cycle read, in the server's words)",
     "scan": "test_w1762_every_run_and_model_attempt_leaves_its_record_even_when_closed_cancelled_or_cut_short",
     "rendered": f"{SRC}/pages/enterprise/VSBCockpit.fee.test.tsx", "testids": ["cockpit-energy-scope"]},
    #  W1771 (FU-399 part 115, P2.41)
    {"claim": "the Living Enterprises card and the factory line open the page that lists the entities",
     "scan": "test_w693_four_old_rows_the_home_page_the_public_status_and_the_operations_document",
     "rendered": f"{SRC}/pages/DashboardNew.fu399.test.tsx", "testids": []},
    *({"claim": f"the 'held at 1 by the work budget' chip on {where}",
       "scan": "test_w756_fu1114_admits_one_carries_its_reason_while_the_budget_holds",
       "rendered": f"{SRC}/pages/{test}", "testids": [tid]} for where, test, tid in (
        ("Deliverables", "Deliverables.qms.test.tsx", "deliverable-work-budget-reason"),
        ("the organism page", "organism/OrganismDashboard.held.test.tsx", "organism-work-budget-reason"),
        ("the fabric's model before commit", "synthesis/ResourceFabric.engine.test.tsx", "fabric-work-budget-reason"))),
    *({"claim": f"the host CPU window on {where}",
       "scan": "test_w756_fu1136_the_host_cpu_figure_carries_its_window_on_every_page",
       "rendered": f"{SRC}/pages/{test}", "testids": tids} for where, test, tids in (
        ("the Home vital", "DashboardNew.fu399.test.tsx", []),
        ("the Introspection headroom bar", "cognitive/Introspection.window.test.tsx", ["load-visual"]),
        ("the cycle page's Host CPU metric", "evolution/SovereignEvolution.window.test.tsx", ["evolution-no-cycle"]))),
    {"claim": "the New-project form opens on the first canonical realm",
     "scan": "test_w786_fu969_a_new_project_opens_on_a_canonical_subject",
     "rendered": f"{SRC}/pages/projects/ProjectsHub.realm.test.tsx", "testids": ["project-subject"]},
    #  W2200 (P9.1 clause 1) - the bell's label and its dot, rendered (the scan reads the source where no runner is)
    {"claim": "the header's button says Transparency and draws no unread dot unless a count above 0 is given",
     "scan": "test_w2200_nothing_shows_what_is_not_there_no_person_is_scored_or_watched_and_no_organisational_module_"
             "reaches_qep",
     "rendered": f"{SRC}/components/layout/Header.test.tsx", "testids": ["header-unread-dot"]},
)

#  W1771 (FU-399 part 115) - the claims about what a person sees that an open plan item's clause names, each by the
#  RENDERS claim that holds it (REMAINING_WORK_MEASURED.md's "Still owed" for P2.40 and P2.41, P3.30's seven)
CLAUSE_LEGS = (
    *({"item": "P2.40", "claim": c} for c in (
        "the Deliverables QMS chip and its tooltip, through qmsChip",
        "the Genesis QMS chip (a floor answer is not assessable; a structure pass is not drawn as a good result)",
        "the ResourceFabric run row (what served each resource and whether it encoded)",
        "the ResourceFabric engine claim (an engine runs only for a facility run; the rest is narrative only)",
        "the Centres page's empty state (no centre exists; nothing hard-coded is listed)",
        "the cockpit's energy label (whose energy figure the cycle read, in the server's words)")),
    *({"item": "P2.41", "claim": c} for c in (
        "the Living Enterprises card and the factory line open the page that lists the entities",
        "the 'held at 1 by the work budget' chip on Deliverables",
        "the 'held at 1 by the work budget' chip on the organism page",
        "the 'held at 1 by the work budget' chip on the fabric's model before commit",
        "the host CPU window on the Home vital",
        "the host CPU window on the Introspection headroom bar",
        "the host CPU window on the cycle page's Host CPU metric",
        "the New-project form opens on the first canonical realm")),
    *({"item": "P3.30", "claim": c} for c in (
        "the /qep header's stage and its link to the roadmap on the Religion hub's QEP tab",
        "the Recitation (not scored) tab and its panel's ruling that recitation is not scored",
        "the roadmap's finance card (recorded by its route, no screen sends one, no real rails) and its chip",
        "the Genesis gate list (what a pending or rejected gate holds, from the server's list)",
        "the Genesis template notes (the web app's and the phone app's, in the server's words)",
        "the Genesis attach line (what the attach control does not read)",
        "the Cockpit's review-gates panel (what a gate holds, each gate's status, decided there)")),
)
NO_OPEN_CLAUSE = "no open item's clause"
#  W1761 review 1 (M39) - THE SCAN-ONLY SEEN CLAIMS AN OPEN PLAN ITEM NAMES. Marking every scan-only seen claim "no open
#  item's clause" was not true: some are an open item's own tests. A test is named by an open item when its name carries
#  the item's tag (test_w933_p515_... was built for P5.15) or when the item's block in the delivery plan or its section
#  of docs/REMAINING_WORK_MEASURED.md names the test whole (open_items_naming, below). Read at W1771 over the spine up
#  to test_w1771_; each is listed apart (scan_only_open_item) and marked NAMED_BY_OPEN_ITEM, and FU-399's close (no open
#  item's clause held only by a scan) waits on them. A lower bound: an item that names a page leg without naming its
#  test is not seen by this rule (P3.32's "driven page halves on the Native AI page" are its own work, M46).
NAMED_BY_OPEN_ITEM = "named by an open item"
OPEN_ITEM_SCANS = {
    "test_dec_p332_each_surface_states_its_level_and_reproducibility_says_where_it_was_shown":
        "P3.32",
    "test_p330_r5_the_owners_rulings_of_2026_10_11_are_built":
        "P3.30",
    "test_p330_r6_each_capability_gap_is_stated_where_a_person_meets_it":
        "P3.30",
    "test_p514_a_project_keeps_the_words_a_person_first_wrote":
        "P5.14",
    "test_w1081_p518_on_the_law_page_a_signed_in_person_keeps_the_enterprises_agreement_records":
        "P5.18",
    "test_w1087_p514_the_one_list_reached_from_the_first_screen_reads_the_stores_that_exist":
        "P5.14",
    "test_w1195_p518_an_explicit_ask_for_a_reserved_instrument_is_refused_at_the_draft_form_and_the_clerk":
        "P5.18",
    "test_w1723_no_model_written_arabic_is_queued_for_a_scholar_and_the_recall_figure_is_shown_and_never_stored":
        "P5.17",
    "test_w1725_every_quran_answer_carries_its_sources_credit_register_row_permits_and_a_stable_passage_id":
        "P5.17",
    "test_w1727_recall_is_tried_from_the_hidden_verse_card_the_pair_drill_reveals_on_request_and_the_teacher_label_is_hidden":
        "P5.17",
    "test_w1728_the_childrens_gate_opens_only_on_a_dated_owner_release_record_and_each_tool_says_what_it_receives_and_retains":
        "P5.17",
    "test_w1772_quran_answers_carry_their_role_the_demo_learner_counts_nowhere_and_practice_is_kept_only_as_facts":
        "P5.17",
    "test_w1774_listening_is_offered_beside_practice_with_its_reciter_and_riwayah_and_the_adult_journey_is_driven":
        "P5.17",
    "test_w1775_a_learner_hears_themselves_on_the_device_only_and_nothing_listens_anywhere_else":
        "P5.17",
    "test_w758_p241_cascade_design_is_signposted_and_pickers_use_the_six_domains":
        "P2.41",
    "test_w933_p515_clause6_the_roster_is_on_the_entitys_page_and_a_generated_entity_is_recommended_a_specialist":
        "P5.15",
    "test_w935_p515_clauses5_6_the_review_an_entitys_work_reached_is_on_its_page_with_the_signing":
        "P5.15",
    "test_w955_p513_each_care_tool_points_at_its_rows_of_the_register_read_now":
        "P5.13",
}
OPEN_ITEM_TAG = re.compile(r"(?:^test_|_)p([1-9])(\d{1,2})(?=_)")


def open_items_naming(root: pathlib.Path, names) -> dict:
    """{test name: [open item slots naming it]} for the given spine tests, read from the tree's delivery plan (its open
    items, their blocks) and docs/REMAINING_WORK_MEASURED.md (each open item's section): by the item's tag in the
    test's name, or by the test's whole name in the item's text. Not used to write the census (a plan edit would make it
    stale); test_w1771_ reads it live against OPEN_ITEM_SCANS."""
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from agentic_core import plan_followups as pf
    prompt = (root / "docs" / "FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8")
    open_slots = [it["slot"] for it in pf._open_items(pf.plan_items(prompt))]
    blocks = pf._item_blocks(pf.delivery_plan_body(prompt) or "")
    measured = (root / "docs" / "REMAINING_WORK_MEASURED.md").read_text(encoding="utf-8")
    secs: dict = {}
    for m in re.finditer(r"(?m)^##+ (P\d+\.\d+) \u2014", measured):
        end = measured.find("\n## ", m.end())
        secs[m.group(1)] = secs.get(m.group(1), "") + measured[m.start():end if end > 0 else None]
    out: dict = {}
    for n in names:
        tag = OPEN_ITEM_TAG.search(n)
        for s in open_slots:
            if (tag and f"P{tag.group(1)}.{tag.group(2)}" == s) or n in blocks.get(s, "") + "\n" + secs.get(s, ""):
                out.setdefault(n, []).append(s)
    return out


def spine_tests(text: str) -> dict:
    """{test name: its text}, the top-level test functions of the spine."""
    out = {}
    starts = [m for m in TEST_START.finditer(text)]
    tops = [m.start() for m in TOP.finditer(text)]
    for m in starts:
        end = next((t for t in tops if t > m.start()), len(text))
        out[m.group(1)] = text[m.start():end]
    return out


def _frontend(root: pathlib.Path):
    src = root / SRC
    pages, tests = {}, {}
    #  in the order of the repository-relative POSIX names: a WindowsPath sorts ignoring letter case, which put the pages
    #  in another order on the Owner's Windows install and wrote a census that read as stale there (and the reverse)
    found = {p.relative_to(root).as_posix(): p for p in src.rglob("*.tsx") if "node_modules" not in p.parts}
    for rel in sorted(found):
        p = found[rel]
        (tests if p.name.endswith(".test.tsx") else pages)[rel] = p.read_text(encoding="utf-8", errors="replace")
    return pages, tests


def _resolve(lit: str, pages: dict) -> list:
    lit = lit.lstrip("./")
    return sorted(p for p in pages if p == lit or p.endswith("/" + lit))


def _imports_of(test_rel: str, text: str, pages: dict) -> list:
    here = pathlib.PurePosixPath(test_rel).parent
    out = set()
    for spec in IMPORT.findall(text):
        parts = list(here.parts)
        for seg in spec.split("/"):
            if seg == "..":
                parts = parts[:-1]
            elif seg not in (".", ""):
                parts.append(seg)
        cand = "/".join(parts)
        for c in (cand, cand + ".tsx", cand + "/index.tsx"):
            if c in pages:
                out.add(c)
    return sorted(out)


def census(root: pathlib.Path = ROOT, spine_text: str | None = None) -> dict:
    text = spine_text if spine_text is not None else (root / SPINE).read_text(encoding="utf-8")
    pages, rtests = _frontend(root)
    renders_of = {p: [] for p in pages}
    for t, body in rtests.items():
        for p in _imports_of(t, body, pages):
            renders_of[p].append(t)
    queried = {}
    for t, body in rtests.items():
        for _q, tid in QUERIED.findall(body):
            queried.setdefault(tid, set()).add(t)
    held = {}
    for r in RENDERS:
        held.setdefault(r["scan"], []).append(r["claim"])

    tests = {}
    for name, body in spine_tests(text).items():
        lits = set(TSX_LIT.findall(body))
        named = sorted({p for lit in lits if not lit.endswith(".test.tsx") for p in _resolve(lit, pages)})
        if not named:
            continue
        kind = "seen" if SEEN.search(body) else "source" if SOURCE.search(body) else "unclassified"
        row = {"pages": named, "drives_route": bool(DRIVES.search(body)), "kind": kind,
               "rendered_tests": sorted({t for p in named for t in renders_of[p]})}
        if name in OVERRIDES:
            row["kind"], row["override"] = OVERRIDES[name][0], OVERRIDES[name][1]
        if name in held:
            row["held_by_render"] = held[name]
        elif row["kind"] == "seen":
            row["clause"] = (f"{NAMED_BY_OPEN_ITEM} ({OPEN_ITEM_SCANS[name]})" if name in OPEN_ITEM_SCANS
                             else NO_OPEN_CLAUSE)
        tests[name] = row
    by_claim = {r["claim"]: r for r in RENDERS}
    legs = [{**leg, "held_by_render": leg["claim"] in by_claim,
             "scan": by_claim[leg["claim"]]["scan"] if leg["claim"] in by_claim else None,
             "rendered": by_claim[leg["claim"]]["rendered"] if leg["claim"] in by_claim else None}
            for leg in CLAUSE_LEGS]

    testids = {}
    for p, body in pages.items():
        for tid in DECLARED.findall(body):
            e = testids.setdefault(tid, {"pages": [], "exercised": False, "queried_by": []})
            if p not in e["pages"]:
                e["pages"].append(p)
    for tid, e in testids.items():
        e["queried_by"] = sorted(queried.get(tid, ()))
        e["exercised"] = bool(e["queried_by"])
    templates = {}
    for p, body in pages.items():
        for pre in TEMPLATE.findall(body):
            if not pre:
                continue
            e = templates.setdefault(pre, {"pages": [], "exercised": False})
            if p not in e["pages"]:
                e["pages"].append(p)
    for pre, e in templates.items():
        e["exercised"] = any(q.startswith(pre) for q in queried)

    by_page = {}
    for name, row in tests.items():
        for p in row["pages"]:
            b = by_page.setdefault(p, {"tests": 0, "seen": 0, "source": 0, "unclassified": 0, "driving_a_route": 0,
                                       "rendered_tests": len(renders_of[p]), "testids": 0, "testids_exercised": 0})
            b["tests"] += 1
            b[row["kind"]] += 1
            b["driving_a_route"] += row["drives_route"]
    for tid, e in testids.items():
        for p in e["pages"]:
            b = by_page.setdefault(p, {"tests": 0, "seen": 0, "source": 0, "unclassified": 0, "driving_a_route": 0,
                                       "rendered_tests": len(renders_of[p]), "testids": 0, "testids_exercised": 0})
            b["testids"] += 1
            b["testids_exercised"] += e["exercised"]

    kinds = Counter(r["kind"] for r in tests.values())
    totals = {
        "spine_tests": len(spine_tests(text)),
        "tests_naming_a_page": len(tests),
        "of_them_driving_no_route": sum(1 for r in tests.values() if not r["drives_route"]),
        "seen": kinds.get("seen", 0), "source": kinds.get("source", 0), "unclassified": kinds.get("unclassified", 0),
        "overridden": sum(1 for r in tests.values() if "override" in r),
        "scan_only_seen_claims": sum(1 for r in tests.values() if r["kind"] == "seen" and "held_by_render" not in r),
        "held_by_render": len(RENDERS),
        "open_clause_legs": len(legs),
        "open_clause_legs_scan_only": sum(1 for g in legs if not g["held_by_render"]),
        "scan_only_open_item": sum(1 for r in tests.values() if str(r.get("clause", "")).startswith(NAMED_BY_OPEN_ITEM)),
        "scan_only_no_open_clause": sum(1 for r in tests.values() if r.get("clause") == NO_OPEN_CLAUSE),
        "pages": len(pages), "rendered_test_files": len(rtests),
        "testids_declared": len(testids), "testids_exercised": sum(1 for e in testids.values() if e["exercised"]),
        "testids_not_exercised": sum(1 for e in testids.values() if not e["exercised"]),
        "testid_templates": len(templates),
        "testid_templates_exercised": sum(1 for e in templates.values() if e["exercised"]),
    }
    return {"about": ("W1738 (FU-399 part 112): written by scripts/page_guard_census.py --write, never by hand; the "
                      "rule is the script's docstring"),
            "totals": totals, "overrides": {k: {"kind": v[0], "why": v[1]} for k, v in OVERRIDES.items()},
            "renders": list(RENDERS), "open_clause_legs": legs,
            "scan_only_open_item": {n: OPEN_ITEM_SCANS[n] for n, r in sorted(tests.items())
                                    if str(r.get("clause", "")).startswith(NAMED_BY_OPEN_ITEM)},
            "scan_only_no_open_clause": sorted(n for n, r in tests.items() if r.get("clause") == NO_OPEN_CLAUSE),
            "by_page": dict(sorted(by_page.items())),
            "tests": dict(sorted(tests.items())), "testids": dict(sorted(testids.items())),
            "testid_templates": dict(sorted(templates.items()))}


def dumps(d: dict) -> str:
    """The file's text. W1738 review 1: the spine's total test count is said by the script and not written, since
    every round adds spine tests, and a census gone stale on a test that names no page would fail a round that
    touched no page; what the file holds changes only with a test naming a page, a page or a rendered test."""
    written = {**d, "totals": {k: v for k, v in d["totals"].items() if k != "spine_tests"}}
    return json.dumps(written, indent=1, ensure_ascii=False) + "\n"


def main(argv):
    d = census()
    if not d["totals"]["spine_tests"] or not d["totals"]["pages"]:
        #  W749's rule: an instrument that read nothing says so, and never writes or passes an empty census
        print(f"REFUSED: the census examined nothing - {d['totals']['spine_tests']} spine tests and "
              f"{d['totals']['pages']} pages read under {ROOT}")
        return 2
    out = ROOT / OUT
    if "--write" in argv:
        out.write_bytes(dumps(d).encode("utf-8"))
        print(f"written {OUT}: " + ", ".join(f"{k} {v}" for k, v in d["totals"].items()))
        return 0
    if not out.is_file():
        print(f"{OUT} is missing: run scripts/page_guard_census.py --write")
        return 1
    if out.read_text(encoding="utf-8") != dumps(d):
        old = json.loads(out.read_text(encoding="utf-8"))
        gone = sorted(set(old.get("tests", {})) - set(d["tests"]))
        new = sorted(set(d["tests"]) - set(old.get("tests", {})))
        print(f"{OUT} is stale: re-run scripts/page_guard_census.py --write, in the round's part 2 once its spine "
              f"tests are in (tests added {new[:5]}, gone {gone[:5]})")
        return 1
    print("ok - " + ", ".join(f"{k} {v}" for k, v in d["totals"].items()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
