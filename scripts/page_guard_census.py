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
    #  W1976 (F06) - scans the rule called "seen" whose page claim is the page's code: the seen marker it found is not a
    #  page's attribute or markup (a Python keyword argument, an HTML string the server writes, a slice's anchor)
    "test_w1502_the_image_holds_every_file_a_route_loads_at_run_time_or_the_route_says_so": (
        "source", "W1976: it names App.tsx only as a file the image must hold (a path in the build's list); its seen "
                  "marker is a Python keyword argument (AmendmentRequest(title=...)), and nothing it asserts is drawn"),
    "test_w1768_the_cockpit_reaches_every_domain_as_free_with_each_tools_tier_and_the_cell_runs_only_on_the_founders_click": (
        "source", "W1976: of the Cockpit it reads the tab table's entry and the panel's mount line, and of "
                  "CockpitDomains.tsx only that no price word is typed in its source (code); its seen marker is a "
                  "Python dict's title= on a planted record; the tab's drawing is VSBCockpit.domains.test"),
    "test_w1263_each_public_name_carries_its_own_canonical_hreflang_sitemap_and_robots_and_no_other_host_is_touched": (
        "source", "W1976: of App.tsx it reads the boot probe's call and the login route's declaration (code); its seen "
                  "markers are the served index.html's head, written by the server, not a page's markup"),
    "test_w639_a_ledger_states_its_coverage_or_is_not_written": (
        "source", "W1976: it parses App.tsx's <Route> declarations as a census's denominator (the route table is code; "
                  "the closing tag it matched is the router's, which draws nothing a person reads)"),
    "test_w2400_one_token_file_draws_every_colour_the_tree_uses_and_the_dark_theme_is_unchanged": (
        "source", "W1976: it reads class strings and docs/DESIGN_TOKENS.json - where each colour is defined - and "
                  "parses App.tsx for the page list; its markup is planted fixture text, and no page is drawn"),
    "test_w2401_one_appearance_state_is_migrated_synced_and_set_before_paint_and_never_resets_work": (
        "source", "W1976: it reads the theme context's migration code, the provider's place in App.tsx and the inline "
                  "script of index.html (code that runs before paint); the tags it matched are index.html's"),
    "test_w1064_fu1251_the_in_house_assistant_drops_an_answer_for_a_conversation_it_cleared": (
        "source", "W1976: it uses the Clear button's title only as an anchor to cut out the clear handler and reads "
                  "that code; what a person sees after a clear is NativeAgentPanel.test's render, which it names"),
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
    #  W1900 (P6.1 clause 1; the sign-out-everywhere rider) - Settings' security panel, rendered against the routes'
    #  answers (review 2, 5 Dec 2026, on W1976: the round's scan is held beside its render, not left scan-only)
    {"claim": "Settings' security panel offers sign out everywhere, says what it ends and keeps, asks once, then says "
              "the route's answer",
     "scan": "test_w1900_settings_offers_sign_out_everywhere_saying_what_it_ends_and_keeps_in_the_routes_own_words",
     "rendered": f"{SRC}/pages/Settings.test.tsx",
     "testids": ["sign-out-everywhere", "sign-out-everywhere-ask", "sign-out-everywhere-yes"]},
)

#  W1976 (F06, the scan-only page claims) - each claim about what a person sees that only a source scan held, now held
#  beside its scan by a rendered test that was already in the tree: (the scan, the rendered test file under src, the test
#  in it, the data-testids that test queries). Read off the tree, not typed: every data-testid the scan names that a page
#  it names declares is queried by a rendered test of that page, and the test named is the one in that file that queries
#  most of them, reading what the page says after it settles (waitFor or a query after the page's own wait, never a found
#  element's text read once: test_w1014). Review (2026-12-05): the test must assert each id PRESENT; a test that only
#  asserts it absent (queryBy...).toBeNull(), .toHaveLength(0), .toEqual([])) would pass with the claim missing and holds
#  nothing, so such entries were re-pointed to the test in the file that draws the claim, or the scan's entries dropped
#  where no rendered test of the page draws it (the scan is then listed again). The claim is that test's own title, said
#  of the page it renders. The scan stays (FU-399's words: a substring scan is not worthless and is not deleted).
W1976_HELD = (
    ("test_rel_a_model_composed_religious_answer_is_withheld_until_a_named_scholar_approves_that_text",
     "components/qep/ScholarReviewPanel.lessons.test.tsx",
     "draws the lesson as stored, the screen with its flag, source and the rule not read, and no decision "
     "of its own",
     ("scholar-item-key",)),
    ("test_t1_r51_an_avatar_reply_that_was_not_cleared_is_marked_as_not_cleared",
     "components/avatar/ConversationPanel.test.tsx",
     "a reply from the floor says the grounding it did not use, that it was not cleared, and the areas it "
     "matched",
     ("avatar-not-cleared",)),
    ("test_t2_the_capital_fund_page_prints_the_seed_split_and_the_health_basis",
     "pages/enterprise/CapitalDashboard.test.tsx",
     "shows the seed split and the health basis the API states, and no chip when the store was read whole",
     ("fund-capital-basis", "fund-contributed", "fund-health-basis")),
    ("test_t2_the_creator_canvas_says_when_its_nodes_are_a_template",
     "pages/create/CreatorStudio.test.tsx",
     "draws the route's blueprint on an empty canvas, asking nothing, and says what composed it",
     ("creator-nodes-template",)),
    ("test_t2_the_implemented_count_says_how_many_implementations_applied_anything",
     "pages/enterprise/ChangeControlAgency.test.tsx",
     "a decision the ledger did not record is a warning of its own, not part of the outcome",
     ("cca-implemented-effect",)),
    ("test_t2_the_overview_says_which_of_its_switches_are_stored_only",
     "pages/organism/OrganismDashboard.test.tsx",
     "the headline, the blend, the mode, the immune reading, the genomes, the work budget and the wiring "
     "are the status's own words",
     ("reconfig-wiring-basis",)),
    ("test_t2_the_simulation_notice_does_not_depend_on_having_just_run_a_cycle",
     "pages/enterprise/VSBEconomy.test.tsx",
     "says the simulation, the payee, the charity label, the P&L's basis and the organism's posture in the"
     " answers' own words",
     ("economy-simulation-notice",)),
    ("test_t2_the_swarm_run_panel_does_not_point_at_a_control_that_cannot_fill_it",
     "components/organism/SwarmIntelligence.test.tsx",
     "says on opening what each read answered: no delegate run, no cascade yet, and the entity to ground "
     "one in",
     ("swarm-runs-panel-empty",)),
    ("test_w1002_fu399_charity_directives_say_a_refused_read_as_one_and_never_offer_a_form_nothing_read",
     "pages/enterprise/CharityDirectives.test.tsx",
     "a fresh store: the defaults are said as defaults, and the pool is listed",
     ("directives-provenance",)),
    ("test_w1002_fu399_charity_directives_say_a_refused_read_as_one_and_never_offer_a_form_nothing_read",
     "pages/enterprise/CharityDirectives.test.tsx",
     "a refused read of the directives is said as that, and the form shows nothing it did not read",
     ("read-failure",)),
    ("test_w1002_fu399_charity_directives_say_a_refused_read_as_one_and_never_offer_a_form_nothing_read",
     "pages/enterprise/CharityDirectives.test.tsx",
     "a save the server refuses is said as a save that did not happen",
     ("directives-save-error",)),
    ("test_w1002_fu399_charity_directives_say_a_refused_read_as_one_and_never_offer_a_form_nothing_read",
     "pages/enterprise/CharityDirectives.test.tsx",
     "a refused read of the pool is said, and the ids typed are said to be unchecked",
     ("directives-ids-unchecked",)),
    ("test_w1007_fu399_each_cognition_action_says_its_own_failure_where_it_is_run",
     "pages/CognitionIntegration.test.tsx",
     "a cascade the server refuses is said as the cascade's, where it is run",
     ("solve-error",)),
    ("test_w1007_fu399_each_cognition_action_says_its_own_failure_where_it_is_run",
     "pages/CognitionIntegration.test.tsx",
     "an alignment the server refuses is said as the alignment's",
     ("align-error",)),
    ("test_w1024_fu399_the_ceo_chat_is_rendered_and_says_a_refusal_by_its_reason",
     "pages/CEOChat.test.tsx",
     "keeps the avatar one colour, whatever words the person uses",
     ("ceo-avatar",)),
    ("test_w1031_fu399_the_management_hub_says_a_failure_as_one_and_keeps_its_tab_in_the_address",
     "pages/enterprise/ManagementSystemsHub.test.tsx",
     "says a refused generation as a failure where the form is, and offers nothing for download",
     ("mgmt-generate-failed",)),
    ("test_w1033_no_control_says_not_implemented_and_the_wallet_requests_an_allocation",
     "pages/Contribute.test.tsx",
     "says there is no forum and no chat server, and opens the repository's discussions",
     ("contribute-no-forum",)),
    ("test_w1033_no_control_says_not_implemented_and_the_wallet_requests_an_allocation",
     "pages/enterprise/CapitalDashboard.test.tsx",
     "shows the seed split and the health basis the API states, and no chip when the store was read whole",
     ("capital-propose-amendment",)),
    ("test_w1037_fu399_design_and_dev_intelligence_says_the_stack_its_run_was_asked",
     "pages/developers/DesignDevEngine.test.tsx",
     "asks what was chosen, and shows the stream stage by stage, the count that ran the stream's own",
     ("ddpie-ran-with",)),
    ("test_w1039_fu399_the_vsb_spawn_studio_says_each_failure_where_it_happened",
     "pages/enterprise/VSBSpawnStudio.test.tsx",
     "an entity whose read failed says so in its own panel, not \"Loading org…\"",
     ("spawn-detail-failed",)),
    ("test_w1039_fu399_the_vsb_spawn_studio_says_each_failure_where_it_happened",
     "pages/enterprise/VSBSpawnStudio.test.tsx",
     "a failed orchestration is said under the entity's own button, once",
     ("spawn-orchestrate-failed",)),
    ("test_w1040_fu399_the_living_marketplace_says_a_failed_read_with_its_reason_and_never_as_none",
     "pages/marketplace/LivingMarketplace.test.tsx",
     "listings that could not be read are said as unread, not as none registered",
     ("listings-unread",)),
    ("test_w1043_fu399_a_change_request_s_outcome_stays_says_the_health_gate_and_the_ledger_apart",
     "pages/enterprise/ChangeControlAgency.test.tsx",
     "a decision the ledger did not record is a warning of its own, not part of the outcome",
     ("cca-ledger",)),
    ("test_w1045_fu399_the_solutions_platform_says_what_composed_a_specification",
     "pages/SolutionsPlatform.test.tsx",
     "asks what the brief says; the specification says what composed it; the plan and the readiness say "
     "what they are",
     ("spec-provenance",)),
    ("test_w1049_fu399_the_cockpit_says_what_a_failed_read_of_its_list_and_its_shipped_body_was",
     "pages/enterprise/VSBCockpit.test.tsx",
     "a failed read of the list says what it was, and that the list is unknown",
     ("cockpit-list-error",)),
    ("test_w1049_fu399_the_cockpit_says_what_a_failed_read_of_its_list_and_its_shipped_body_was",
     "pages/enterprise/VSBCockpit.test.tsx",
     "a shipped body that could not be read is said where its staleness is said",
     ("cockpit-ship-error",)),
    ("test_w1051_fu399_the_cockpit_s_actions_say_their_failure_beside_their_own_button",
     "pages/enterprise/VSBCockpit.actions.test.tsx",
     "the transformation and the build configuration each say their failure beside their button",
     ("cockpit-configuration-error", "cockpit-transformation-error")),
    ("test_w1051_fu399_the_cockpit_s_actions_say_their_failure_beside_their_own_button",
     "pages/enterprise/VSBCockpit.actions.test.tsx",
     "a cycle that was answered with no reason says so beside its button",
     ("cockpit-cycle-error",)),
    ("test_w1051_fu399_the_cockpit_s_actions_say_their_failure_beside_their_own_button",
     "pages/enterprise/VSBCockpit.actions.test.tsx",
     "an objective the Chief could not deliver says so under that objective, and again when pressed again",
     ("cockpit-orchestration-error",)),
    ("test_w1052_fu399_the_cockpit_s_chat_says_a_reply_that_did_not_come_as_that",
     "pages/enterprise/VSBCockpit.chat.test.tsx",
     "a reply that did not come is said beside the input as what it was, never in the avatar's voice",
     ("cockpit-chat-error",)),
    ("test_w1053_fu399_the_cockpit_s_life_cycle_and_restore_say_a_call_that_reached_no_server",
     "pages/enterprise/VSBCockpit.lifecycle.test.tsx",
     "a change that reached no server is said beside the toggle; a refusal there too; an answer moves the "
     "entity",
     ("cockpit-lifecycle-error",)),
    ("test_w1054_no_failure_is_said_in_a_browser_alert_the_two_downloads_say_theirs_under_their_row",
     "pages/enterprise/Downloads.test.tsx",
     "the cockpit says a refused export under its row, never in an alert, and clears it when the row is "
     "exported again",
     ("cockpit-export-error",)),
    ("test_w1054_no_failure_is_said_in_a_browser_alert_the_two_downloads_say_theirs_under_their_row",
     "pages/enterprise/Downloads.test.tsx",
     "the hub says a download that reached no server or was refused under its output, never in an alert, "
     "and clears it when it is downloaded",
     ("project-download-error",)),
    ("test_w1055_fu399_the_cockpit_s_chief_tab_keeps_the_chief_s_answer_with_the_entity_it_was_issued_for",
     "pages/enterprise/VSBCockpit.chief.test.tsx",
     "an instruction that reached no server or was refused says it was not passed, and why",
     ("cockpit-chief-error",)),
    ("test_w1056_fu399_the_cockpit_s_cascade_editor_belongs_to_the_entity_it_was_opened_on",
     "pages/enterprise/VSBCockpit.org.test.tsx",
     "a cascade that could not be read or could not be saved says which, and why",
     ("cascade-edit-error",)),
    ("test_w1061_fu1247_the_instrument_cell_says_each_read_s_failure_in_its_place_and_no_list_as_none_unread",
     "components/InstrumentCellPanel.test.tsx",
     "says a failed availability read in its place, with what was not read, and a proposal asked after it "
     "does not take it away",
     ("cell-availability-error",)),
    ("test_w1061_fu1247_the_instrument_cell_says_each_read_s_failure_in_its_place_and_no_list_as_none_unread",
     "components/InstrumentCellPanel.test.tsx",
     "says a proposal that was not made beside its button, and the one before it is no longer drawn as its"
     " answer",
     ("cell-propose-error",)),
    ("test_w1061_fu1247_the_instrument_cell_says_each_read_s_failure_in_its_place_and_no_list_as_none_unread",
     "components/InstrumentCellPanel.test.tsx",
     "says a list that was not read, never as none, and keeps saying it until a read of it answers",
     ("cell-specs-unlisted",)),
    ("test_w1063_fu1250_the_swarm_hub_draws_its_delivery_whole_and_says_each_failure_in_its_place",
     "components/organism/SwarmIntelligence.test.tsx",
     "never says the cascade history is empty before it has been read",
     ("cascade-runs-empty", "cascade-runs-reading")),
    ("test_w1063_fu1250_the_swarm_hub_draws_its_delivery_whole_and_says_each_failure_in_its_place",
     "components/organism/SwarmIntelligence.test.tsx",
     "says a refused acceptance beside its button, and the history it had read stays on the page",
     ("cascade-run-accept", "cascade-run-accept-error")),
    ("test_w1066_fu1253_the_agent_hub_says_no_list_as_empty_unread_and_who_moved_a_work_order",
     "components/organism/AgentHubPanel.test.tsx",
     "moves a work-order as asked, and says a refused move beside that work-order",
     ("hub-handoff-move-error",)),
    ("test_w1067_fu1254_the_fourth_column_reads_each_list_on_its_own_and_git_s_reason_is_said_whole",
     "components/layout/FourthColumn.test.tsx",
     "says a refused read of the sessions in its place, and the commits it did read",
     ("dock-sessions-unread",)),
    ("test_w1067_fu1254_the_fourth_column_reads_each_list_on_its_own_and_git_s_reason_is_said_whole",
     "components/layout/FourthColumn.test.tsx",
     "reads a list that failed again only when asked, never on its own",
     ("git-history-unread",)),
    ("test_w1068_fu1255_the_learn_and_teach_module_says_a_roster_it_could_not_read_and_a_withheld_plan_once",
     "components/LearnTeachModule.test.tsx",
     "says a roster it could not read with the route's reason",
     ("learnteach-roster-unread",)),
    ("test_w1069_fu1256_the_scholar_review_panel_says_the_roster_and_the_queue_only_once_read",
     "components/qep/ChildrenApprovalPack.test.tsx",
     "says a roster not yet read apart from a roster with nobody on it",
     ("pack-roster-unread",)),
    ("test_w1073_fu1260_the_quran_studio_says_a_verse_only_under_the_reference_asked_for_and_each_failure_in_its_card",
     "components/QEPStudio.test.tsx",
     "says a verse it could not read in the review card, and keeps the reader card's own failure",
     ("qep-review-error",)),
    ("test_w1073_fu1260_the_quran_studio_says_a_verse_only_under_the_reference_asked_for_and_each_failure_in_its_card",
     "components/QEPStudio.test.tsx",
     "reads a surah, and says a surah it could not read in the reader card",
     ("qep-reader-error",)),
    ("test_w1073_fu1260_the_quran_studio_says_a_verse_only_under_the_reference_asked_for_and_each_failure_in_its_card",
     "components/QEPStudio.test.tsx",
     "says a lesson outline that reached no server in the lesson card",
     ("qep-lesson-error",)),
    ("test_w1074_fu1261_the_approval_pack_takes_a_pack_it_could_not_read_off_the_page_and_reads_it_again_when_refused",
     "components/qep/ChildrenApprovalPack.test.tsx",
     "says a roster not yet read apart from a roster with nobody on it",
     ("pack-roster-unread",)),
    ("test_w1079_fu399_every_file_that_calls_a_route_is_reached_by_a_rendered_test",
     "pages/domains/QEPReligionHub.test.tsx",
     "shows the verse its source returned, under the reference, name and source the source returned",
     ("coach-basmala-basis",)),
    ("test_w1125_fu1057_the_economy_page_shows_the_profit_the_platform_fee_and_what_the_split_was_over",
     "pages/enterprise/VSBEconomy.fee.test.tsx",
     "on a registered entity, the cycle says the fee it took first and what the split was over, and the "
     "pack carries it",
     ("cycle-platform-fee", "pack-platform-fee")),
    ("test_w1133m_fu1038_a_defect_a_development_run_opened_leaves_the_loop_saying_so_and_its_failure_stays_counted",
     "components/VBSSystemsPanel.test.tsx",
     "a defect a development run opened leaves the loop saying so, with the evidence, in the route's own "
     "words",
     ("defect-development-run",)),
    ("test_w1139_fu1281_the_cockpits_latest_cycle_says_the_platform_fee_and_what_the_split_was_over",
     "pages/enterprise/VSBCockpit.fee.test.tsx",
     "a cycle run from the cockpit says the fee it took first and what the split was over, in the cycle's "
     "own words",
     ("cockpit-platform-fee",)),
    ("test_w1161_p511_with_no_rule_a_limit_may_still_apply_and_where_to_ask_today_is_said_nation_by_nation",
     "components/TimeLimitPanel.test.tsx",
     "a claim not listed here: a time limit may still apply, the rules there are and where to ask today, "
     "for that nation",
     ("law-time-limit-no-rule", "law-time-limit-rules-here")),
    ("test_w1162_p511_each_rule_says_its_sources_and_a_month_with_no_such_day_shows_the_earlier_day",
     "components/TimeLimitPanel.test.tsx",
     "a source read more than ninety days ago is said as not recently checked",
     ("law-time-limit-sources",)),
    ("test_w1163_p511_each_place_a_person_can_go_says_its_nations_the_page_that_says_so_and_when_it_was_read",
     "components/StatutePanel.test.tsx",
     "where help is: each place by name and link, what the platform is not, how to complain, and the five "
     "expectations",
     ("law-help-checked",)),
    ("test_w1163_p511_each_place_a_person_can_go_says_its_nations_the_page_that_says_so_and_when_it_was_read",
     "components/WhereHelpIs.test.tsx",
     "a place whose page was read more than ninety days ago is said as not recently checked",
     ("where-help-legal-checked",)),
    ("test_w1163_p511_each_place_a_person_can_go_says_its_nations_the_page_that_says_so_and_when_it_was_read",
     "pages/domains/LawHub.test.tsx",
     "a composed research answer shows the urgent routes first and the help from a person under it",
     ("law-routed-checked",)),
    ("test_w1167_p511_a_subject_that_is_regulated_advice_is_its_row_and_a_route_to_an_authorised_person",
     "pages/domains/LawHub.test.tsx",
     "a question on a regulated subject is answered by its row and a route, after the urgent routes",
     ("boundary-place", "boundary-read", "boundary-regulator", "boundary-subject", "boundary-words",
      "law-research-boundary", "law-research-urgent", "law-routed-to-people", "regulated-boundary")),
    ("test_w1167b_the_urgent_box_says_an_answer_without_its_routes_and_the_support_pages_capture_is_the_routes",
     "pages/domains/CareHub.urgent.test.tsx",
     "%s: the three routes first, each step in its page's words, the 999 line first",
     ("urgent-route",)),
    ("test_w1167b_the_urgent_box_says_an_answer_without_its_routes_and_the_support_pages_capture_is_the_routes",
     "pages/domains/CareHub.urgent.test.tsx",
     "an answer that carries no urgent routes is said with the 999 line in their place, first",
     ("urgent-missing",)),
    ("test_w1168_p511_what_to_gather_is_a_list_in_the_words_of_its_page_with_its_source",
     "components/ChecklistsPanel.test.tsx",
     "each list is the page's own words, with the part of the page, its nations and the day it was read",
     ("checklist-item", "checklist-nations", "checklist-read", "law-checklists")),
    ("test_w1169_p511_the_law_forms_keep_nothing_typed_in_the_browser_before_sign_in",
     "components/DomainTool.test.tsx",
     "a Law form, signed out: the sentence is said before the form, and nothing typed and no answer is "
     "kept",
     ("tool-keeps-nothing",)),
    ("test_w1185_fu1823_every_care_tool_says_its_tier_in_one_place_and_the_child_concern_answer_carries_its_tier",
     "pages/domains/CareHub.test.tsx",
     "the page states the tier each of the four Care tools has reached, together, in the server's words",
     ("care-tier", "care-tier-review", "care-tier-reviewer", "care-tier-tool", "care-tiers")),
    ("test_w1185_fu1823_every_care_tool_says_its_tier_in_one_place_and_the_child_concern_answer_carries_its_tier",
     "pages/domains/CareHub.test.tsx",
     "a refused read of the ${tab} tool's tier is said on its own line, and no tier is shown there",
     ("care-tier-refusal",)),
    ("test_w1185_fu1823_every_care_tool_says_its_tier_in_one_place_and_the_child_concern_answer_carries_its_tier",
     "pages/domains/CareHub.test.tsx",
     "once the reviewer has a run of its own, its two rates with their counts are on that tool's line",
     ("care-tier-reviewer-rates",)),
    ("test_w1207_the_archive_index_uses_no_embedding_and_every_entity_route_with_a_second_path_parameter_answers_a_second_person_as_no_entity",
     "pages/governance/HorizonCompanion.test.tsx",
     "a scanned index shows its counts, its recount, that this index uses no embedding, its caps and what "
     "it did not read",
     ("horizon-archive-embeddings", "horizon-archive-embeddings-basis")),
    ("test_w1209_the_fabric_preview_says_how_a_composition_runs_not_that_it_is_over_capacity",
     "pages/synthesis/ResourceFabric.engine.test.tsx",
     "while the work budget holds, the simulation says the platform's budget holds the org cascade, in its"
     " own words",
     ("fabric-work-budget-reason",)),
    ("test_w1209_the_fabric_preview_says_how_a_composition_runs_not_that_it_is_over_capacity",
     "pages/synthesis/ResourceFabric.test.tsx",
     "the capacity chip says the stages run one at a time, and what the org cascade is granted, never over"
     " capacity",
     ("fabric-budget-off", "fabric-capacity", "fabric-cascade-grant")),
    ("test_w1238_the_ceo_reply_is_shown_as_formatted_text_through_one_shared_renderer",
     "pages/CEOChat.test.tsx",
     "says the streamed answer whole, under the badge of what served it",
     ("ceo-message",)),
    ("test_w1242b_genesis_says_first_that_no_model_answered_and_folds_what_the_fallback_produced",
     "pages/synthesis/GenesisJourney.test.tsx",
     "a floor journey says what it produced, what served it, the product it recorded and the gate it "
     "passed",
     ("engines-used-basis", "journey-complete-heading", "journey-engines-basis", "journey-intent-gate")),
    ("test_w1242b_genesis_says_first_that_no_model_answered_and_folds_what_the_fallback_produced",
     "pages/synthesis/GenesisJourney.test.tsx",
     "a journey no model answered says so first, in plain words, and folds what the fallback produced",
     ("floor-fold-text", "genesis-no-model")),
    ("test_w1242b_genesis_says_first_that_no_model_answered_and_folds_what_the_fallback_produced",
     "pages/synthesis/GenesisJourney.test.tsx",
     "a floor journey: each stage says it ran with the journey's own reason, and the rank stage says not "
     "ranked",
     ("rank-not-alternatives",)),
    ("test_w1242c_religious_content_stays_in_under_any_domain_and_the_status_says_what_serves_next",
     "pages/developers/NativeAI.test.tsx",
     "says next to serve by what a call declares, in the route's own words",
     ("native-status-next-declared", "native-status-next-undeclared")),
    ("test_w1255_every_page_that_shows_a_composed_answer_renders_it_through_the_shared_renderer",
     "components/DomainTool.richtext.test.tsx",
     "renders the answer's headings, list items, bold and italics, with no markdown marker left",
     ("tool-result-text",)),
    ("test_w1255_every_page_that_shows_a_composed_answer_renders_it_through_the_shared_renderer",
     "components/DomainTool.richtext.test.tsx",
     "shows an answer that held no text field as the server's JSON, as typed",
     ("tool-result-json",)),
    ("test_w1255_every_page_that_shows_a_composed_answer_renders_it_through_the_shared_renderer",
     "components/employment/ApplicationStudio.test.tsx",
     "shows a document the floor composed whole, titled as the studio names it",
     ("studio-doc-content",)),
    ("test_w1255_every_page_that_shows_a_composed_answer_renders_it_through_the_shared_renderer",
     "pages/SolutionsPlatform.test.tsx",
     "asks what the brief says; the specification says what composed it; the plan and the readiness say "
     "what they are",
     ("spec-text",)),
    ("test_w1255_every_page_that_shows_a_composed_answer_renders_it_through_the_shared_renderer",
     "pages/developers/ForgePipeline.test.tsx",
     "a run shows the framing, what each stage is and what served it, and the whole run's badge as the "
     "whole run's",
     ("forge-integrated-deliverable",)),
    ("test_w1255_every_page_that_shows_a_composed_answer_renders_it_through_the_shared_renderer",
     "pages/developers/Generator.richtext.test.tsx",
     "renders the built-in rules' frame as formatted text, whatever format was asked for",
     ("generator-artefact-text",)),
    ("test_w1255_every_page_that_shows_a_composed_answer_renders_it_through_the_shared_renderer",
     "pages/developers/Generator.richtext.test.tsx",
     "shows code a model wrote as typed, so a \"# comment\" stays a comment",
     ("generator-artefact-code",)),
    ("test_w1255_every_page_that_shows_a_composed_answer_renders_it_through_the_shared_renderer",
     "pages/enterprise/VSBCockpit.richtext.test.tsx",
     "renders the reply's headings and list items with no marker left, and the person's words as typed",
     ("cockpit-chat-reply",)),
    ("test_w1255_every_page_that_shows_a_composed_answer_renders_it_through_the_shared_renderer",
     "pages/synthesis/GenesisJourney.test.tsx",
     "a journey no model answered says so first, in plain words, and folds what the fallback produced",
     ("floor-fold-text",)),
    ("test_w1255_every_page_that_shows_a_composed_answer_renders_it_through_the_shared_renderer",
     "pages/synthesis/ReactorStudio.test.tsx",
     "a series is drawn with the server's title and narrative",
     ("reactor-insight",)),
    ("test_w1504_a_journey_no_model_wrote_is_established_only_on_a_second_confirmation",
     "pages/synthesis/GenesisJourney.floor.test.tsx",
     "says so above the button in plain words, and registers nothing until the person ticks it",
     ("genesis-floor-confirm",)),
    ("test_w1681_a_callers_outcome_rows_score_no_model_and_the_model_health_baseline_is_an_administrators",
     "pages/OperationalExcellence.test.tsx",
     "the model rows a caller wrote are said as counted for no model",
     ("model-caller-reported",)),
    ("test_w1686_real_charges_are_said_off_in_code_pence_are_counted_in_integers_and_a_stale_entry_says_its_document_changed",
     "components/RatifiedPlanEntry.test.tsx",
     "an entry that does not record its version says the page cannot tell whether the document has changed",
     ("ratified-change-unknown",)),
    ("test_w1686_real_charges_are_said_off_in_code_pence_are_counted_in_integers_and_a_stale_entry_says_its_document_changed",
     "components/RatifiedPlanEntry.test.tsx",
     "an entry made from an earlier version says the document has changed, and entering it again clears "
     "that",
     ("ratified-changed-since-entry",)),
    ("test_w1692_the_sole_trader_pack_reads_a_bank_export_counts_only_what_the_owner_confirms_and_ties_to_the_pence",
     "pages/SoleTrader.test.tsx",
     "says the pack's sentence, lists each line waiting for its category, and counts nothing before it is "
     "confirmed",
     ("sole-trader-said",)),
    ("test_w1693_the_sole_trader_pack_names_its_boxes_and_says_what_is_due_and_when_from_its_pages_and_files_nothing",
     "pages/SoleTrader.test.tsx",
     "says the pack's sentence, lists each line waiting for its category, and counts nothing before it is "
     "confirmed",
     ("sole-trader-summary",)),
    ("test_w1693_the_sole_trader_pack_names_its_boxes_and_says_what_is_due_and_when_from_its_pages_and_files_nothing",
     "pages/SoleTraderDue.test.tsx",
     "names each category's boxes for 2025-26, whose form was read, and lists the boxes on each basis",
     ("summary-boxes",)),
    ("test_w1701_the_owners_archive_and_fields_stay_on_the_owners_install_and_each_persons_records_and_positions_are_theirs",
     "pages/governance/HorizonCompanion.test.tsx",
     "an archive the route refuses is said in the route's own sentence, never as an index not reporting, "
     "and offers no search",
     ("horizon-archive-not-served",)),
    ("test_w1701_the_owners_archive_and_fields_stay_on_the_owners_install_and_each_persons_records_and_positions_are_theirs",
     "pages/profile/Wallet.test.tsx",
     "a portfolio narrowed to a person says whose it lists, and none of theirs as none listed for them",
     ("wallet-allocations-listed",)),
    ("test_w1705_with_sign_in_on_the_ledgers_name_the_signed_in_account_as_who_acted_and_list_each_person_their_own",
     "pages/governance/ConstitutionalUI.test.tsx",
     "a person's narrowed answer counts N and M over their own events, says whose, and each event's basis",
     ("ueg-event-basis", "ueg-trail-basis")),
    ("test_w1705_with_sign_in_on_the_ledgers_name_the_signed_in_account_as_who_acted_and_list_each_person_their_own",
     "pages/governance/ConstitutionalUI.test.tsx",
     "a person with none of their own is told the ledger holds events, never that none is logged",
     ("ueg-trail-empty",)),
    ("test_w1705_with_sign_in_on_the_ledgers_name_the_signed_in_account_as_who_acted_and_list_each_person_their_own",
     "pages/governance/GovernanceHub.test.tsx",
     "with sign-in off an event says no basis; in a person's narrowed log each event says its own",
     ("event-basis",)),
    ("test_w1706_pages_say_what_is_withheld_as_withheld_anonymous_is_no_accounts_name_and_the_pack_downloads_with_the_sign_in",
     "components/qep/ChildrenApprovalPack.withheld.test.tsx",
     "says a document refused after the pack was read (the sign-in ended) as refused, in the route's "
     "words, and saves nothing",
     ("pack-download-refused",)),
    ("test_w1706_pages_say_what_is_withheld_as_withheld_anonymous_is_no_accounts_name_and_the_pack_downloads_with_the_sign_in",
     "components/qep/ScholarReviewPanel.withheld.test.tsx",
     "tells a person who is neither a scholar nor an administrator that the store's items are withheld "
     "from them, never that nothing was submitted",
     ("pack-learner-basis", "scholar-queue-empty")),
    ("test_w1706_pages_say_what_is_withheld_as_withheld_anonymous_is_no_accounts_name_and_the_pack_downloads_with_the_sign_in",
     "components/qep/ScholarReviewPanel.withheld.test.tsx",
     "the scholar and the administrator read every item, and are told whose the list is",
     ("scholar-queue-basis",)),
    ("test_w1706_pages_say_what_is_withheld_as_withheld_anonymous_is_no_accounts_name_and_the_pack_downloads_with_the_sign_in",
     "pages/governance/GovernanceHub.withheld.test.tsx",
     "the administrator's log lists every event and says whose it is",
     ("audit-events-listed",)),
    ("test_w1706_pages_say_what_is_withheld_as_withheld_anonymous_is_no_accounts_name_and_the_pack_downloads_with_the_sign_in",
     "pages/governance/GovernanceHub.withheld.test.tsx",
     "says a person's empty log over a ledger that holds events as none listed for them, in the route's "
     "words",
     ("audit-events-none",)),
    ("test_w1706_pages_say_what_is_withheld_as_withheld_anonymous_is_no_accounts_name_and_the_pack_downloads_with_the_sign_in",
     "pages/governance/HorizonCompanion.test.tsx",
     "what a run consumed: measured figures, unmeasured ones never a zero, the owner's fields unfilled",
     ("companion-consumption",)),
    ("test_w1706_pages_say_what_is_withheld_as_withheld_anonymous_is_no_accounts_name_and_the_pack_downloads_with_the_sign_in",
     "pages/governance/HorizonCompanion.withheld.test.tsx",
     "the administrator reads every run: a run with no record is still one nothing recorded, and the "
     "Owner's fields are shown",
     ("consumption-listed",)),
    ("test_w1706_pages_say_what_is_withheld_as_withheld_anonymous_is_no_accounts_name_and_the_pack_downloads_with_the_sign_in",
     "pages/governance/HorizonCompanion.withheld.test.tsx",
     "says a run not listed for a person as not listed for them, in the route's words, never as one "
     "nothing recorded",
     ("consumption-not-listed",)),
    ("test_w1706_pages_say_what_is_withheld_as_withheld_anonymous_is_no_accounts_name_and_the_pack_downloads_with_the_sign_in",
     "pages/governance/HorizonCompanion.withheld.test.tsx",
     "says the Owner's fields on a person's own run as not shown, with the route's reason",
     ("consumption-owner-not-shown",)),
    ("test_w1708_a_care_plan_asked_for_in_a_refine_goes_to_the_care_page_and_a_saved_refine_says_its_tier_and_checks",
     "pages/Deliverables.refine.test.tsx",
     "saves the rewrite with the refine's tier and checks, and the version says them",
     ("deliverable-refine-check", "deliverable-refine-said")),
    ("test_w1708_a_care_plan_asked_for_in_a_refine_goes_to_the_care_page_and_a_saved_refine_says_its_tier_and_checks",
     "pages/domains/CareHub.refine.test.tsx",
     "a NEWS2 assessment is shown with no Refine box, and the card says refine is not offered for it",
     ("refine-not-offered",)),
    ("test_w1715_with_sign_in_on_a_founder_reads_their_entitys_board_and_budget_and_decides_its_tending",
     "pages/enterprise/VSBCockpit.board.test.tsx",
     "the chief tab shows the entity's own Board with the directive issued to it, and its figure with the "
     "note",
     ("cockpit-entity-board-directives", "cockpit-entity-board-name", "cockpit-entity-budget",
      "cockpit-entity-budget-note")),
    ("test_w1715_with_sign_in_on_a_founder_reads_their_entitys_board_and_budget_and_decides_its_tending",
     "pages/enterprise/VSBCockpit.board.test.tsx",
     "the tending control posts the entity's own route, and the flags then say what the route answered",
     ("cockpit-tending-basis", "cockpit-tending-flags", "cockpit-tending-message", "cockpit-tending-toggle")),
    ("test_w1715_with_sign_in_on_a_founder_reads_their_entitys_board_and_budget_and_decides_its_tending",
     "pages/enterprise/VSBCockpit.board.test.tsx",
     "a Board read that was refused is said in its place, and nothing of a Board is drawn",
     ("cockpit-entity-board-error",)),
    ("test_w1736_one_journey_establishes_one_entity_and_a_repeat_is_answered_with_it",
     "pages/synthesis/GenesisJourney.establish.test.tsx",
     "a cut stream, then the fallback answered \"already established\": the entity is named with a link, no "
     "failure",
     ("genesis-already-established",)),
    ("test_w1741_the_law_forms_give_general_information_and_never_apply_the_law_to_a_persons_facts",
     "pages/domains/LawHub.test.tsx",
     "a composed research answer shows the urgent routes first and the help from a person under it",
     ("law-research-help",)),
    ("test_w1741_the_law_forms_give_general_information_and_never_apply_the_law_to_a_persons_facts",
     "pages/domains/LawHub.test.tsx",
     "the analyser defaults to the general focus with plain labels, and its answer carries the help list",
     ("law-analyse-help",)),
    ("test_w1746_the_privacy_facts_are_measured_and_the_cheap_minimisations_hold",
     "components/HifzPractice.listen.test.tsx",
     "offers the player on the hidden card, names the reciter, says the riwayah is not declared, and "
     "reveals nothing",
     ("listen-play-notice",)),
    ("test_w1751_between_entities_one_persons_records_reach_no_one_else_and_an_agreement_may_name_its_own_entity",
     "pages/enterprise/EconomyOperations.demo.test.tsx",
     "says why the demo set stands in, in the route's words, never that the platform has no candidates",
     ("economy-demo-set",)),
    ("test_w1752_a_persons_listings_are_bounded_and_say_what_is_withheld_and_one_accounts_breaker_halts_only_that_account",
     "components/organism/AgentHubPanel.withheld.test.tsx",
     "says each empty list as the reader's own, in the listing's words, never as nothing being there",
     ("hub-handoffs-withheld", "hub-messages-withheld", "hub-registered-withheld")),
    ("test_w1752_a_persons_listings_are_bounded_and_say_what_is_withheld_and_one_accounts_breaker_halts_only_that_account",
     "pages/governance/HorizonCompanion.requests.test.tsx",
     "says an empty list of requests as the reader's own, in the route's words, never as none recorded",
     ("companion-records-withheld",)),
    ("test_w1811_an_equipment_arrangement_is_recorded_as_stated_and_its_accounting_is_handed_on_never_inferred",
     "components/law/EquipmentPanel.test.tsx",
     "is named on the asset's page, whose six facts it does not change",
     ("asset-arrangement",)),
    ("test_w1818_the_law_reviewer_reviews_by_its_own_checklist_and_counts_only_once_calibrated",
     "pages/domains/LawHub.test.tsx",
     "the tier card says each form's review and the Law reviewer's calibration as the server says them",
     ("law-reviewer-said", "law-tier-reviewer", "law-tiers")),
    ("test_w1827_the_education_reviewer_reviews_by_its_own_checklist_and_counts_only_once_calibrated",
     "pages/domains/EducationHub.test.tsx",
     "the tier card says each form's review and the Education reviewer's calibration as the server says "
     "them",
     ("education-reviewer-said", "education-tier-reviewer", "education-tiers")),
    ("test_w2100_a_ticket_has_states_and_a_way_back_and_support_says_no_team_stands_behind_it",
     "pages/support/Support.test.tsx",
     "says under the ask box, in the server's sentence, that no support team stands behind it",
     ("support-staffing",)),
    ("test_w2100_a_ticket_has_states_and_a_way_back_and_support_says_no_team_stands_behind_it",
     "pages/support/Support.test.tsx",
     "lists the person's tickets in their state's words, and says the sentence beside every escalated one",
     ("support-ticket-staffing",)),
    ("test_w2300_every_science_answer_says_it_is_a_draft_and_no_canned_finding_or_listed_name_poses_as_real",
     "pages/domains/ScienceHub.test.tsx",
     "%s draws what it is beneath its text, in the server's words",
     ("science-what-this-is",)),
    ("test_w2300_every_science_answer_says_it_is_a_draft_and_no_canned_finding_or_listed_name_poses_as_real",
     "pages/synthesis/GenesisJourney.test.tsx",
     "the Innovate & Research stage shows its research_basis beside the stage, in the server's words",
     ("genesis-research-basis",)),
    ("test_w457_care_scoring_computes_both_ways",
     "pages/domains/CareHub.test.tsx",
     "a NEWS2 assessment shows the computed score first, its band and response, then the components",
     ("care-score",)),
    ("test_w458_disabled_is_not_failed_and_status_follows_success",
     "pages/developers/NativeAI.test.tsx",
     "with technical details on, shows the floor's label, what serves, the note and the basis beside the "
     "plain words",
     ("native-status-basis",)),
    ("test_w470_catalogue_honesty_one_registry_live_counts_and_no_dead_flagship_tabs",
     "pages/marketplace/LivingMarketplace.test.tsx",
     "says which entries serve nothing, which features are not built, and that no listing is for sale, in "
     "the answers' words",
     ("catalog-legacy", "catalog-source")),
    ("test_w475_second_truth_pass_ledger_v4_tier1_entries",
     "pages/enterprise/BoardOfDirectors.test.tsx",
     "a Chief with nothing of yours is a role, said in the server's words, with the charter's duty and an "
     "empty queue",
     ("chief-standing-header",)),
    ("test_w478_the_schedule_is_prioritised_by_vision_value_and_completion_is_weighted",
     "pages/TransformationDashboard.test.tsx",
     "the delivery plan's pace, completion, next bundle, next item and priority are the register's own "
     "figures",
     ("plan-priority",)),
    ("test_w486_the_plan_says_where_it_is_going_or_says_it_cannot",
     "pages/TransformationDashboard.held.test.tsx",
     "says the next item is HELD UNTIL the item its hold names, and names the first item a round can close",
     ("plan-pace-not-assessable",)),
    ("test_w486_the_plan_says_where_it_is_going_or_says_it_cannot",
     "pages/TransformationDashboard.test.tsx",
     "the delivery plan's pace, completion, next bundle, next item and priority are the register's own "
     "figures",
     ("plan-pace",)),
    ("test_w499_the_plan_projects_only_the_work_a_round_closes",
     "pages/TransformationDashboard.test.tsx",
     "the delivery plan's pace, completion, next bundle, next item and priority are the register's own "
     "figures",
     ("plan-completion-basis", "plan-completion-pace")),
    ("test_w501_a_round_is_proposed_as_a_subsystem_cut_by_item",
     "pages/TransformationDashboard.test.tsx",
     "the delivery plan's pace, completion, next bundle, next item and priority are the register's own "
     "figures",
     ("next-bundle",)),
    ("test_w502b_the_economy_says_whether_a_cycle_is_coming_and_whose_the_priorities_are",
     "pages/enterprise/CharityDirectives.test.tsx",
     "a fresh store: the defaults are said as defaults, and the pool is listed",
     ("directives-note", "directives-provenance")),
    ("test_w509_the_classes_are_rendered_with_what_no_screen_can_find",
     "pages/governance/DeliveryMethod.test.tsx",
     "the classes: one card per class, and those no screen can find are named, never reported clear",
     ("class-exclusions", "classes-basis", "classes-not-screenable", "defect-class")),
    ("test_w509_the_classes_are_rendered_with_what_no_screen_can_find",
     "pages/governance/DeliveryMethod.test.tsx",
     "a refused loop, pace or class read is said in the contents and in its place, and the rest of the "
     "page still stands",
     ("classes-unavailable",)),
    ("test_w554_the_horizon_seam_observes_and_records_and_does_not_gate",
     "pages/governance/HorizonGuardrails.test.tsx",
     "a refused seam read is said with its reason, never as a seam that observed nothing; the guardrails "
     "still stand",
     ("horizon-distress-routes", "horizon-seam")),
    ("test_w557_the_companion_surface_shows_three_states_and_claims_no_alignment_nobody_reached",
     "pages/governance/HorizonCompanion.test.tsx",
     "what a run consumed: measured figures, unmeasured ones never a zero, the owner's fields unfilled",
     ("companion-consumption",)),
    ("test_w566_the_supplied_distress_route_carries_its_reviewer_and_the_matter_has_one_jurisdiction",
     "pages/governance/HorizonGuardrails.test.tsx",
     "a fresh route is shown with its reviewer and check date, and says where it answers",
     ("horizon-routes-coverage",)),
    ("test_w566_the_supplied_distress_route_carries_its_reviewer_and_the_matter_has_one_jurisdiction",
     "pages/governance/HorizonGuardrails.test.tsx",
     "a stale route is shown as stale, beside the fresh one, and a route for named places covers those "
     "only",
     ("horizon-routes-stale",)),
    ("test_w587_p34_the_chief_is_a_modelled_twin_or_says_it_is_a_role",
     "pages/enterprise/BoardOfDirectors.test.tsx",
     "a Chief with nothing of yours is a role, said in the server's words, with the charter's duty and an "
     "empty queue",
     ("chief-model-role",)),
    ("test_w587_p34_the_chief_is_a_modelled_twin_or_says_it_is_a_role",
     "pages/enterprise/BoardOfDirectors.test.tsx",
     "a Chief carrying your record says how many of your instructions and decisions it holds",
     ("chief-model-twin",)),
    ("test_w587_p34_the_chief_is_a_modelled_twin_or_says_it_is_a_role",
     "pages/enterprise/BoardOfDirectors.test.tsx",
     "an instruction filed through the floor shows the Chief's standing beside it and the server's reason",
     ("chief-standing-with-output",)),
    ("test_w595_p36_language_depth_reaches_the_surfaces_and_labels_what_it_cannot_deliver",
     "components/DomainTool.test.tsx",
     "an answer composed in English for a Welsh reader says so, and that the saved profile did not shape "
     "it",
     ("tool-language-note",)),
    ("test_w596_p39_the_memorisation_surface_and_a_leaderboard_over_recorded_xp",
     "components/QEPStudio.test.tsx",
     "opens a due verse with its source, shows its translation when asked, and records a review",
     ("hifz-efactor", "hifz-memorised-basis")),
    ("test_w596_p39_the_memorisation_surface_and_a_leaderboard_over_recorded_xp",
     "components/QEPStudio.test.tsx",
     "reads the surah list, the learner's own progress and the platform's statement on opening",
     ("qep-own-progress",)),
    ("test_w600_p32_autonomy_that_starts_and_says_so",
     "pages/enterprise/VSBCockpit.board.test.tsx",
     "the tending control posts the entity's own route, and the flags then say what the route answered",
     ("cockpit-tending-flags",)),
    ("test_w600_p32_autonomy_that_starts_and_says_so",
     "pages/enterprise/VSBCockpit.lifecycle.test.tsx",
     "a change that reached no server is said beside the toggle; a refusal there too; an answer moves the "
     "entity",
     ("cockpit-cycle-counts-basis", "cockpit-operating-state")),
    ("test_w603_p32_the_living_pillar_is_rescored_only_after_an_applied_evolution",
     "pages/enterprise/VSBCockpit.actions.test.tsx",
     "the transformation and the build configuration each say their failure beside their button",
     ("cockpit-living-pillar",)),
    ("test_w605_p326_dormancy_stops_the_beat_and_p323_nothing_outside_the_folder_is_opened",
     "pages/enterprise/VSBCockpit.lifecycle.test.tsx",
     "a change that reached no server is said beside the toggle; a refusal there too; an answer moves the "
     "entity",
     ("cockpit-lifecycle", "cockpit-lifecycle-toggle", "cockpit-lineage")),
    ("test_w606_fu471_gates_two_and_three_read_records_a_person_made_and_chat_is_cleared_by_the_chain",
     "pages/Settings.test.tsx",
     "a profile never filled in says nothing is saved, with every field empty",
     ("avatar-ratifications",)),
    ("test_w606_fu471_gates_two_and_three_read_records_a_person_made_and_chat_is_cleared_by_the_chain",
     "pages/Settings.test.tsx",
     "approvals: none is said only when they were read, an unread list is said as unread, and a recorded "
     "one is listed",
     ("avatar-ratification-record",)),
    ("test_w606_fu471_gates_two_and_three_read_records_a_person_made_and_chat_is_cleared_by_the_chain",
     "pages/Settings.test.tsx",
     "reply goals: none recorded is said with the record's basis; a failed read is said as not read, never"
     " as none",
     ("avatar-balance-goals",)),
    ("test_w610_p323_the_legal_specialist_assembles_with_provenance_and_never_invents_a_particular",
     "components/MatterAssemblyPanel.test.tsx",
     "from an empty folder, the particular is a BLANK and the authority REFUSED, and the unresolved line "
     "names it",
     ("matter-authorities", "matter-not-legal-advice", "matter-particulars", "matter-unresolved-checks")),
    ("test_w617_p223_a_partial_surface_says_what_it_does_not_do",
     "pages/enterprise/VSBEconomy.fee.test.tsx",
     "on the apex, the cycle says it pays no fee and its split is over the whole profit, in the cycle's "
     "own words",
     ("energy-unmeasured",)),
    ("test_w623_p224_the_surface_names_what_was_produced",
     "pages/enterprise/BoardOfDirectors.test.tsx",
     "a Chief with nothing of yours is a role, said in the server's words, with the charter's duty and an "
     "empty queue",
     ("chief-standing-header",)),
    ("test_w625_p225_partial_surfaces_say_so",
     "components/VBSSystemsPanel.test.tsx",
     "each open defect is listed, and one under a label no live surface uses is marked so",
     ("qms-no-gates",)),
    ("test_w627_p225_material_chief_gates_overclaims_and_surfaces",
     "components/DomainTool.test.tsx",
     "an answer composed in English for a Welsh reader says so, and that the saved profile did not shape "
     "it",
     ("domain-floor-note",)),
    ("test_w627_p225_material_chief_gates_overclaims_and_surfaces",
     "pages/enterprise/VSBCockpit.org.test.tsx",
     "an open editor closes when another entity is opened, so one entity's stages are never saved over "
     "another's",
     ("vsb-swarm-template-note",)),
    ("test_w627_p225_material_chief_gates_overclaims_and_surfaces",
     "pages/organism/HeartbeatMonitor.test.tsx",
     "a real beat that raised nothing shows its row and no failure chip",
     ("heartbeat-immune-quarantine",)),
    ("test_w628_p225_p224_cascade_products_strict_models_and_verdicts",
     "pages/synthesis/GenesisJourney.test.tsx",
     "a floor journey says what it produced, what served it, the product it recorded and the gate it "
     "passed",
     ("genesis-product-record-only",)),
    ("test_w631_p227_the_twelve_v10_tier2_shortfalls_are_said",
     "components/DomainTool.test.tsx",
     "an answer composed in English for a Welsh reader says so, and that the saved profile did not shape "
     "it",
     ("domain-compliance-chip",)),
    ("test_w637_every_writer_stamps_what_it_wrote_and_no_gate_counts_a_placeholder",
     "components/DomainTool.test.tsx",
     "an answer composed in English for a Welsh reader says so, and that the saved profile did not shape "
     "it",
     ("domain-profile-not-usable",)),
    ("test_w637_every_writer_stamps_what_it_wrote_and_no_gate_counts_a_placeholder",
     "pages/organism/OrganismAnatomy.test.tsx",
     "the immune reading, the blend, a key that cannot act and the genomes are said in the answers' own "
     "words",
     ("entity-genomes-basis",)),
    ("test_w643_a_persons_own_mention_is_a_review_and_a_basis_names_the_verdict_it_describes",
     "components/DomainTool.test.tsx",
     "a REVIEW that came only from the person's own words says the server's reason inside the verdict",
     ("domain-compliance-echo",)),
    ("test_w655_eight_sentences_that_said_more_than_happened_now_say_what_did",
     "pages/TransformationDashboard.test.tsx",
     "the picture, the runs and the plan are the routes' own",
     ("pillar-checks",)),
    ("test_w657_a_realm_sets_the_register_and_selects_no_stage",
     "pages/Settings.test.tsx",
     "a profile never filled in says nothing is saved, with every field empty",
     ("realm-means",)),
    ("test_w657_a_tool_says_what_own_ai_delivers_and_a_preview_serves_what_its_own_pages_link",
     "components/DomainTool.test.tsx",
     "where the route declares no tool, no claim is offered",
     ("tool-serving-note",)),
    ("test_w658_a_simulations_funds_enter_nothing_real",
     "pages/enterprise/VSBEconomy.test.tsx",
     "says the simulation, the payee, the charity label, the P&L's basis and the organism's posture in the"
     " answers' own words",
     ("economy-simulation-notice",)),
    ("test_w661_a_pack_carries_what_the_owner_wrote_and_counts_of_now",
     "pages/enterprise/VSBCockpit.chief.test.tsx",
     "instructs the Chief as the tab sends it, and says what composed the answer",
     ("cockpit-ceo-plan-reason", "cockpit-directive-reason", "cockpit-objectives-fallback")),
    ("test_w662_a_control_is_named_for_what_it_opens_and_composed_text_is_not_called_a_simulation",
     "pages/projects/ProjectsHub.realm.test.tsx",
     "a plain New project opens on the first canonical realm, and the picker offers only the canonical "
     "realms",
     ("project-subject",)),
    ("test_w663_a_screen_failed_entity_reads_as_held_a_gate_is_decidable_after_reload_and_the_roadmap_is_whole",
     "pages/enterprise/VSBCockpit.gates.test.tsx",
     "a pending gate: what it holds is the server's list, with its basis, and its status is the server's",
     ("cockpit-review-gates",)),
    ("test_w663_a_screen_failed_entity_reads_as_held_a_gate_is_decidable_after_reload_and_the_roadmap_is_whole",
     "pages/enterprise/VSBCockpit.gates.test.tsx",
     "approving it says the server's answer and draws the gates read again",
     ("cockpit-gate-approve",)),
    ("test_w666_a_start_that_did_not_start_says_so_and_a_route_asserts_only_what_it_read",
     "pages/TransformationDashboard.test.tsx",
     "the picture, the runs and the plan are the routes' own",
     ("plan-lists-basis",)),
    ("test_w669_a_scholar_can_be_added_and_a_decision_says_who_entered_it",
     "components/qep/ScholarReviewPanel.test.tsx",
     "says nothing of the roster or the queue before each is read, then what each read answered",
     ("scholar-footing",)),
    ("test_w669_a_scholar_can_be_added_and_a_decision_says_who_entered_it",
     "pages/organism/HeartbeatMonitor.test.tsx",
     "a real beat that raised nothing shows its row and no failure chip",
     ("evolve-pacing",)),
    ("test_w670_a_record_says_what_was_compared_decided_and_measured",
     "pages/cognitive/Introspection.test.tsx",
     "the work budget's bar draws the work budget, not another figure",
     ("signalling-basis",)),
    ("test_w678_the_method_says_how_far_it_trails_the_work",
     "pages/governance/DeliveryMethod.test.tsx",
     "with no breach recorded, the loop says none is recorded, not that none happened, and what it cannot "
     "see",
     ("learning-currency",)),
    ("test_w688_every_domain_tools_answer_carries_its_review_tier_and_the_page_shows_it",
     "components/DomainTool.education.test.tsx",
     "${key}: My Work's record and the md and txt downloads hold the lines",
     ("domain-review-tier",)),
    ("test_w690_the_review_records_are_on_the_governance_page_and_every_sentence_is_the_servers",
     "pages/governance/ReviewRecords.test.tsx",
     "an agent's review is sent as clause 2 asks, and the door's refusal is shown in its own words",
     ("review-record-refused",)),
    ("test_w690_the_review_records_are_on_the_governance_page_and_every_sentence_is_the_servers",
     "pages/governance/ReviewRecords.test.tsx",
     "a record store that cannot be read is said, and never shown as empty",
     ("review-records-unread",)),
    ("test_w696_a_batch_of_lessons_is_one_change_record_and_a_faulty_batch_files_none",
     "pages/governance/DeliveryMethod.test.tsx",
     "every lesson is a row with its rule; opened, one at a time, it shows the defect that produced it and"
     " why nothing enforces it",
     ("lesson-ratified",)),
    ("test_w701_the_list_says_what_the_single_record_says",
     "pages/enterprise/BoardOfDirectors.test.tsx",
     "a row whose source was read from its shape says so, and a restated directive is not shown as yours",
     ("ratification-source-inferred",)),
    ("test_w712_each_unchecked_constraint_says_what_it_is_to_a_reply_and_children_do_not_use_the_tools",
     "pages/domains/QEPReligionHub.test.tsx",
     "opens the tab its address names, and the donor statement is on every tab",
     ("qep-for-whom",)),
    ("test_w735_an_entitys_founder_text_is_screened_when_saved_and_its_record_says_what_it_is",
     "pages/enterprise/VSBCockpit.test.tsx",
     "opens the entity the list holds, on its organisation",
     ("cockpit-established-through",)),
    ("test_w763_fu899_a_resources_declared_need_is_read_at_preview_and_at_run",
     "pages/synthesis/ResourceFabric.engine.test.tsx",
     "a stored run row says the genome ran on defaults and encoded nothing, and the twin ran no engine",
     ("fabric-history-needs-unmet",)),
    ("test_w775_fu1102_the_work_budget_fraction_says_it_is_seconds_alone",
     "pages/organism/OrganismDashboard.test.tsx",
     "the headline, the blend, the mode, the immune reading, the genomes, the work budget and the wiring "
     "are the status's own words",
     ("organism-work-budget-fraction",)),
    ("test_w776_fu1105_the_token_count_reaches_a_page_and_every_sse_client",
     "pages/developers/NativeAI.test.tsx",
     "a completion that reached no server is said beside its button, and a later one that is answered "
     "clears it",
     ("native-complete-tokens",)),
    ("test_w794_fu984_r5_the_disclosures_r5_found_are_where_a_person_reads_them",
     "pages/synthesis/GenesisJourney.test.tsx",
     "a floor journey says what it produced, what served it, the product it recorded and the gate it "
     "passed",
     ("genesis-product-record-only",)),
    ("test_w796_fu980_r1_3_a_scholar_can_be_retired_and_a_queued_item_says_what_composed_it",
     "components/qep/ScholarReviewPanel.lessons.test.tsx",
     "draws the lesson as stored, the screen with its flag, source and the rule not read, and no decision "
     "of its own",
     ("scholar-item-served-by",)),
    ("test_w810_fu900_fu898_a_composition_holds_no_spawner_and_a_stand_in_runs_with_its_own_configuration",
     "pages/synthesis/ResourceFabric.engine.test.tsx",
     "a resource whose fabric runs no engine says so on its card, with the route's basis; a facility run "
     "does not",
     ("resource-spawner",)),
    ("test_w821_the_matter_panel_says_how_many_provisions_an_authority_is_resolved_against",
     "components/MatterAssemblyPanel.test.tsx",
     "from the made-up letter, the particular comes with its document and line, re-verified, and the "
     "authority is resolved",
     ("matter-authorities-held",)),
    ("test_w822_the_cockpit_plan_tab_shows_the_action_plan_layer",
     "pages/enterprise/VSBCockpit.actions.test.tsx",
     "an objective the Chief could not deliver says so under that objective, and again when pressed again",
     ("cockpit-plan-action-plan", "cockpit-plan-action-plan-absent")),
    ("test_w824_the_science_selects_read_the_methodology_list_and_the_gmp_gate_is_said_absent",
     "pages/domains/ScienceHub.test.tsx",
     "the hypotheses answer carries the novelty sentence the page says",
     ("science-gmp-absent",)),
    ("test_w825_the_law_and_care_selects_read_the_api_lists_and_the_employment_tabs_match_its_services",
     "pages/domains/LawHub.test.tsx",
     "the templates held for a qualified read are said on the draft tab",
     ("law-templates-held",)),
    ("test_w830_the_deliverables_page_says_it_produces_one_text_document_per_deliverable",
     "pages/Deliverables.test.tsx",
     "says the quality bar in plain words, and its technical label only with technical details on",
     ("deliverables-what-is-produced",)),
    ("test_w831_the_digital_twin_page_composes_a_model_a_scenario_and_an_optimisation",
     "pages/developers/DigitalTwins.test.tsx",
     "a scenario that ran, and a model that could not then be read again, is said",
     ("twin-answer-basis",)),
    ("test_w833_a_retired_entity_can_be_restored_through_change_control",
     "pages/enterprise/VSBCockpit.lifecycle.test.tsx",
     "a restore that reached no server says so; a refused one says the route's reason",
     ("cockpit-restore", "cockpit-restore-note")),
    ("test_w847_only_the_outermost_run_of_a_nest_spends_the_work_budget",
     "pages/OperationalExcellence.test.tsx",
     "three runs: the figures and the ranking are the routes' own",
     ("outcome-budget",)),
    ("test_w851_a_person_accepts_a_version_of_an_entitys_delivery_and_acceptance_alone_earns_nothing",
     "components/organism/SwarmIntelligence.test.tsx",
     "says who accepted a delivery, and which version",
     ("cascade-run-accept", "cascade-run-accepted")),
    ("test_w853_a_defect_leaves_the_loop_closed_as_source_retired_or_not_reproducible_and_neither_is_a_gate_pass",
     "components/VBSSystemsPanel.test.tsx",
     "the Owner's loop: the reason typed once closes a retired source, then reports the next not "
     "reproducible",
     ("defect-close-retired", "defect-not-reproducible")),
    ("test_w860_a_payout_is_for_the_owner_the_entitys_record_names_and_the_accounts_name_is_kept_as_history",
     "pages/enterprise/VSBEconomy.fee.test.tsx",
     "on the apex, the cycle says it pays no fee and its split is over the whole profit, in the cycle's "
     "own words",
     ("owner-payout-account-name",)),
    ("test_w861_an_allocation_is_reversed_by_a_recorded_reversal_held_for_a_person",
     "pages/profile/Wallet.test.tsx",
     "a held reversal is listed with its reason; a reversed allocation is shown reversed and offers no "
     "reversal",
     ("wallet-allocation-reverse", "wallet-allocation-reversed", "wallet-reversal-request")),
    ("test_w862_the_books_say_which_book_a_figure_is_from_and_reconcile_the_pots_with_the_book_of_record",
     "pages/enterprise/VSBCockpit.fee.test.tsx",
     "a cycle run from the cockpit says the fee it took first and what the split was over, in the cycle's "
     "own words",
     ("ledger-book-of-record",)),
    ("test_w863_the_care_tools_have_an_open_hazard_log_each_hazard_linked_to_its_guard_or_marked_unguarded",
     "pages/domains/CareHub.test.tsx",
     "the open hazard log lists each hazard with its guard, or says it is unguarded, and what it does not "
     "cover",
     ("care-hazard-log",)),
    ("test_w866_the_law_page_says_what_this_machine_does_before_a_form_and_the_no_model_tools_come_first",
     "pages/domains/LawHub.test.tsx",
     "what runs here is the server's, and the count of forms that need a model is its list's",
     ("law-what-runs-here",)),
    ("test_w866_the_law_page_says_what_this_machine_does_before_a_form_and_the_no_model_tools_come_first",
     "pages/domains/LawHub.test.tsx",
     "a refused read of the tools says the server's reason",
     ("law-tools-note",)),
    ("test_w873_the_quality_field_is_written_from_the_gate_and_the_ranking_says_what_it_ranks",
     "pages/OperationalExcellence.test.tsx",
     "three runs: the figures and the ranking are the routes' own",
     ("rankings-basis",)),
    ("test_w874_a_question_about_ones_own_case_is_routed_to_people_and_the_five_expectations_are_rows",
     "components/StatutePanel.test.tsx",
     "where help is: each place by name and link, what the platform is not, how to complain, and the five "
     "expectations",
     ("law-expectations",)),
    ("test_w874_a_question_about_ones_own_case_is_routed_to_people_and_the_five_expectations_are_rows",
     "pages/domains/LawHub.test.tsx",
     "a question on a regulated subject is answered by its row and a route, after the urgent routes",
     ("law-routed-to-people",)),
    ("test_w876_the_fund_says_where_the_shares_cycles_set_aside_for_it_went",
     "pages/enterprise/CapitalDashboard.test.tsx",
     "shows the seed split and the health basis the API states, and no chip when the store was read whole",
     ("fund-set-aside",)),
    ("test_w880_the_owners_share_is_what_the_book_of_record_distributed_and_the_account_is_read_against_it",
     "pages/enterprise/VSBEconomy.test.tsx",
     "opens on what each read answered, and says no failure",
     ("owner-share-reconciliation",)),
    ("test_w881_every_revenue_figure_says_where_its_value_entered",
     "pages/enterprise/VSBCockpit.fee.test.tsx",
     "a cycle run from the cockpit says the fee it took first and what the split was over, in the cycle's "
     "own words",
     ("ledger-revenue-entered",)),
    ("test_w917_fu609_the_fabric_page_shows_each_compositions_lifecycle_against_the_apis_own_answers",
     "pages/synthesis/ResourceFabric.test.tsx",
     "a runnable composition says when it expires and how many runs are kept, and it can be run",
     ("comp-expiry", "comp-runs-kept")),
    ("test_w917_fu609_the_fabric_page_shows_each_compositions_lifecycle_against_the_apis_own_answers",
     "pages/synthesis/ResourceFabric.test.tsx",
     "an expired composition says when it expired and who recorded it, and it cannot be run",
     ("comp-expiry-recorded",)),
    ("test_w917_fu609_the_fabric_page_shows_each_compositions_lifecycle_against_the_apis_own_answers",
     "pages/synthesis/ResourceFabric.test.tsx",
     "a state the stores cannot settle says why, and claims no count",
     ("comp-not-known", "comp-state")),
    ("test_w924_fu399_a_genesis_journeys_stage_rail_and_rank_stage_are_guarded_by_a_render",
     "pages/synthesis/GenesisJourney.test.tsx",
     "ranked alternatives: the winner is chipped selected and carried into Design, and a verified stage "
     "says so",
     ("rank-selected", "rank-selection-basis")),
    ("test_w924_fu399_a_genesis_journeys_stage_rail_and_rank_stage_are_guarded_by_a_render",
     "pages/synthesis/GenesisJourney.test.tsx",
     "a floor journey: each stage says it ran with the journey's own reason, and the rank stage says not "
     "ranked",
     ("rank-not-alternatives",)),
    ("test_w924_fu399_a_genesis_journeys_stage_rail_and_rank_stage_are_guarded_by_a_render",
     "pages/synthesis/GenesisJourney.test.tsx",
     "a journey the section 11 screen stopped: the stages it never reached say not run, and every "
     "candidate is vetoed",
     ("rank-blocked", "rank-vetoed")),
    ("test_w928_the_pages_a_founder_uses_most_say_when_a_read_fails",
     "pages/DashboardNew.test.tsx",
     "a refused read of this machine's figures is said with the server's reason",
     ("read-failure",)),
    ("test_w930_auth_off_is_said_only_when_the_server_says_sign_in_is_off",
     "components/layout/Sidebar.reviewer.test.tsx",
     "shows no administrator's page while the session is being read",
     ("session-not-known",)),
    ("test_w947_p521_a_check_in_is_the_packs_questions_the_child_answers_on_the_screen_and_nothing_is_received",
     "components/qep/ChildrenApprovalPack.sections.test.tsx",
     "says what each tool receives and retains, and links each tool to its held screen",
     ("pack-tool-questions",)),
    ("test_w975_fu399_the_horizon_guardrails_page_is_guarded_by_a_render_and_a_refusal_keeps_its_reason",
     "pages/governance/HorizonGuardrails.test.tsx",
     "a fresh route is shown with its reviewer and check date, and says where it answers",
     ("horizon-distress-routes", "horizon-routes-coverage")),
    ("test_w975_fu399_the_horizon_guardrails_page_is_guarded_by_a_render_and_a_refusal_keeps_its_reason",
     "pages/governance/HorizonGuardrails.test.tsx",
     "a stale route is shown as stale, beside the fresh one, and a route for named places covers those "
     "only",
     ("horizon-routes-stale",)),
    ("test_w975_fu399_the_horizon_guardrails_page_is_guarded_by_a_render_and_a_refusal_keeps_its_reason",
     "pages/governance/HorizonGuardrails.test.tsx",
     "the seam is said to observe and not gate, in its own sentences, with what it deliberately does not "
     "observe",
     ("horizon-seam",)),
    ("test_w976_fu399_the_care_page_is_guarded_by_a_render_and_a_refused_hazard_log_is_said",
     "pages/domains/CareHub.test.tsx",
     "each tool says where its standard comes from, row by row, and a tool with no row says so",
     ("care-source-row", "care-source-tool", "care-sources")),
    ("test_w976_fu399_the_care_page_is_guarded_by_a_render_and_a_refused_hazard_log_is_said",
     "pages/domains/CareHub.test.tsx",
     "the open hazard log lists each hazard with its guard, or says it is unguarded, and what it does not "
     "cover",
     ("care-hazard", "care-hazard-log")),
    ("test_w976_fu399_the_care_page_is_guarded_by_a_render_and_a_refused_hazard_log_is_said",
     "pages/domains/CareHub.test.tsx",
     "a refused read of the hazard log is said in its place, never as a page with no log",
     ("care-hazard-refusal",)),
    ("test_w976_fu399_the_care_page_is_guarded_by_a_render_and_a_refused_hazard_log_is_said",
     "pages/domains/CareHub.test.tsx",
     "a NEWS2 assessment shows the computed score first, its band and response, then the components",
     ("care-score",)),
    ("test_w976_fu399_the_care_page_is_guarded_by_a_render_and_a_refused_hazard_log_is_said",
     "pages/domains/CareHub.test.tsx",
     "a partial NEWS2 says what is missing, that the total is a lower bound, and which keys it did not "
     "read",
     ("care-keys-not-read",)),
    ("test_w976_fu399_the_care_page_is_guarded_by_a_render_and_a_refused_hazard_log_is_said",
     "pages/domains/CareHub.test.tsx",
     "a refused read of the tools is said in the server's words, and no standard is claimed",
     ("care-sources-refusal",)),
    ("test_w978_fu399_the_companion_reads_the_index_it_is_given_and_says_a_failed_read",
     "pages/governance/HorizonCompanion.test.tsx",
     "a failed read of what runs consumed is said on each card, never as a run nothing recorded",
     ("companion-consumption", "companion-record", "consumption-unread")),
    ("test_w978_fu399_the_companion_reads_the_index_it_is_given_and_says_a_failed_read",
     "pages/governance/HorizonCompanion.test.tsx",
     "a scanned index shows its counts, its recount, that this index uses no embedding, its caps and what "
     "it did not read",
     ("horizon-archive-counts", "horizon-archive-embeddings-basis", "horizon-archive-recount")),
    ("test_w978_fu399_the_companion_reads_the_index_it_is_given_and_says_a_failed_read",
     "pages/governance/HorizonCompanion.test.tsx",
     "an index never scanned says so, and prints no count nobody computed",
     ("horizon-archive-not-scanned",)),
    ("test_w979_fu399_the_forge_page_says_what_served_each_call_and_offers_each_stage_its_own_keys",
     "pages/developers/ForgePipeline.test.tsx",
     "a run shows the framing, what each stage is and what served it, and the whole run's badge as the "
     "whole run's",
     ("forge-ceo-framing", "forge-ceo-served-by", "forge-deliverable-provenance",
      "forge-integration-served-by", "forge-stage-kind", "forge-stage-toggle")),
    ("test_w979_fu399_the_forge_page_says_what_served_each_call_and_offers_each_stage_its_own_keys",
     "pages/developers/ForgePipeline.test.tsx",
     "a failed read of the stages is said, and no stage's keys are claimed",
     ("forge-stage-declared", "read-failure")),
    ("test_w979_fu399_the_forge_page_says_what_served_each_call_and_offers_each_stage_its_own_keys",
     "pages/developers/ForgePipeline.test.tsx",
     "a key its stage does not declare is said to be sent as typed, and a line with no = is said not to be"
     " sent",
     ("forge-config-undeclared",)),
    ("test_w979_fu399_the_forge_page_says_what_served_each_call_and_offers_each_stage_its_own_keys",
     "pages/developers/ForgePipeline.test.tsx",
     "a rerun shows its basis; a refused rerun says its status and reason; one whose body is not JSON says"
     " its status",
     ("forge-rerun-basis",)),
    ("test_w980_fu399_settings_says_an_unread_profile_approvals_and_goals_as_unread_and_each_refusal_once",
     "pages/Settings.test.tsx",
     "approvals: none is said only when they were read, an unread list is said as unread, and a recorded "
     "one is listed",
     ("avatar-clearance-error", "avatar-ratifications-none", "avatar-ratifications-unread")),
    ("test_w980_fu399_settings_says_an_unread_profile_approvals_and_goals_as_unread_and_each_refusal_once",
     "pages/Settings.test.tsx",
     "the protected record is said in the server's words; naming one records and lists it; a refusal is "
     "said once",
     ("protected-entities-error", "protected-entities-saved")),
    ("test_w980_fu399_settings_says_an_unread_profile_approvals_and_goals_as_unread_and_each_refusal_once",
     "pages/Settings.test.tsx",
     "a profile that could not be read is said with the server's reason, never as nothing saved",
     ("profile-unread",)),
    ("test_w980_fu399_settings_says_an_unread_profile_approvals_and_goals_as_unread_and_each_refusal_once",
     "pages/Settings.test.tsx",
     "a stored profile read only in part is said before anything is saved over it",
     ("profile-store-incomplete",)),
    ("test_w980_fu399_settings_says_an_unread_profile_approvals_and_goals_as_unread_and_each_refusal_once",
     "pages/Settings.test.tsx",
     "reply goals: none recorded is said with the record's basis; a failed read is said as not read, never"
     " as none",
     ("avatar-balance-goals",)),
    ("test_w981_fu399_the_wallet_says_a_fund_it_could_not_read_never_as_zeros_or_an_empty_portfolio",
     "pages/profile/Wallet.test.tsx",
     "a held reversal is listed with its reason; a reversed allocation is shown reversed and offers no "
     "reversal",
     ("wallet-allocated", "wallet-allocation-reverse", "wallet-allocation-reversed", "wallet-reversal-request")),
    ("test_w981_fu399_the_wallet_says_a_fund_it_could_not_read_never_as_zeros_or_an_empty_portfolio",
     "pages/profile/Wallet.test.tsx",
     "a portfolio that could not be read is said in both cards, never as nothing allocated or requested",
     ("wallet-allocations-unread",)),
    ("test_w981_fu399_the_wallet_says_a_fund_it_could_not_read_never_as_zeros_or_an_empty_portfolio",
     "pages/profile/Wallet.test.tsx",
     "a fund read whole that holds no allocation says none has been allocated",
     ("wallet-allocations-none",)),
    ("test_w981_fu399_the_wallet_says_a_fund_it_could_not_read_never_as_zeros_or_an_empty_portfolio",
     "pages/profile/Wallet.test.tsx",
     "a refused status read is said, and every figure it would have given is a dash, never a zero",
     ("wallet-status-unread",)),
    ("test_w981_fu399_the_wallet_says_a_fund_it_could_not_read_never_as_zeros_or_an_empty_portfolio",
     "pages/profile/Wallet.test.tsx",
     "a reversal requested is held, and the page says the server's own sentence",
     ("wallet-allocation-reverse-said",)),
    ("test_w983_fu399_the_vbs_panel_names_each_section_it_could_not_read_and_its_chips_carry_their_ids",
     "components/VBSSystemsPanel.test.tsx",
     "the Owner's loop: the reason typed once closes a retired source, then reports the next not "
     "reproducible",
     ("defect-close-retired", "defect-closure", "defect-dispose", "defect-dispose-reason",
      "defect-not-reproducible", "defect-retired-route")),
    ("test_w983_fu399_the_vbs_panel_names_each_section_it_could_not_read_and_its_chips_carry_their_ids",
     "components/VBSSystemsPanel.test.tsx",
     "each open defect is listed, and one under a label no live surface uses is marked so",
     ("qms-no-gates",)),
    ("test_w983_fu399_the_vbs_panel_names_each_section_it_could_not_read_and_its_chips_carry_their_ids",
     "components/VBSSystemsPanel.test.tsx",
     "each section that could not be read is named, with the server's reason",
     ("read-failure",)),
    ("test_w984_fu399_the_home_says_a_refusal_as_a_refusal_never_as_an_unreachable_server",
     "pages/DashboardNew.test.tsx",
     "the levers are the heartbeat's own: none on; one set while the heartbeat is stopped; and unread",
     ("autonomy-levers",)),
    ("test_w984_fu399_the_home_says_a_refusal_as_a_refusal_never_as_an_unreachable_server",
     "pages/DashboardNew.test.tsx",
     "the health shown is the measured part only, and the blend is said as part unmeasured",
     ("home-composite-health-basis",)),
    ("test_w984_fu399_the_home_says_a_refusal_as_a_refusal_never_as_an_unreachable_server",
     "pages/DashboardNew.test.tsx",
     "a refused read of this machine's figures is said with the server's reason",
     ("read-failure",)),
    ("test_w985_fu399_the_constitution_page_never_shows_an_unread_constitution_as_an_empty_one",
     "pages/governance/ConstitutionalUI.test.tsx",
     "an unread constitution is said, never shown as an empty one",
     ("articles-unread", "read-failure")),
    ("test_w985_fu399_the_constitution_page_never_shows_an_unread_constitution_as_an_empty_one",
     "pages/governance/ConstitutionalUI.test.tsx",
     "the ledger's verdict is the route's",
     ("ledger-integrity-verdict",)),
    ("test_w985_fu399_the_constitution_page_never_shows_an_unread_constitution_as_an_empty_one",
     "pages/governance/ConstitutionalUI.test.tsx",
     "the engine's status is the route's, and a refusal of it says the server's reason",
     ("gaas-breaker-badge",)),
    ("test_w986_fu399_the_learning_loop_prints_no_rate_over_no_run_and_says_each_failed_read",
     "pages/OperationalExcellence.test.tsx",
     "a refused read is said by what it was reading, and the other sections are still shown",
     ("outcome-mark", "rankings-basis", "read-failure")),
    ("test_w986_fu399_the_learning_loop_prints_no_rate_over_no_run_and_says_each_failed_read",
     "pages/OperationalExcellence.test.tsx",
     "an empty record: no run, and no rate printed as a zero",
     ("ops-in-house-basis",)),
    ("test_w987_fu399_the_transformation_dashboard_says_each_refusal_and_names_each_run_it_could_not_read",
     "pages/TransformationDashboard.test.tsx",
     "the picture, the runs and the plan are the routes' own",
     ("followups-card", "orchestration-run", "plan-lists-basis", "runs-unreadable")),
    ("test_w987_fu399_the_transformation_dashboard_says_each_refusal_and_names_each_run_it_could_not_read",
     "pages/TransformationDashboard.test.tsx",
     "a refused read of the picture is said by what it was reading, and the runs are still shown",
     ("read-failure",)),
    ("test_w987_fu399_the_transformation_dashboard_says_each_refusal_and_names_each_run_it_could_not_read",
     "pages/TransformationDashboard.test.tsx",
     "a refused tick is said with its reason, and a tick that then succeeds clears it",
     ("action-error",)),
    ("test_w988_fu399_the_business_plan_measures_no_progress_over_no_objective_and_says_each_refusals_reason",
     "pages/enterprise/BusinessPlan.test.tsx",
     "a refused owner edit says the field the server refused",
     ("plan-action-error", "plan-owner-edit-open", "plan-owner-edit-save")),
    ("test_w988_fu399_the_business_plan_measures_no_progress_over_no_objective_and_says_each_refusals_reason",
     "pages/enterprise/BusinessPlan.test.tsx",
     "a plan that cannot be read is said with its file, and nothing written is said once",
     ("plan-unreadable",)),
    ("test_w988_fu399_the_business_plan_measures_no_progress_over_no_objective_and_says_each_refusals_reason",
     "pages/enterprise/BusinessPlan.test.tsx",
     "an empty plan: no objective, and no progress figure over none",
     ("plan-overall",)),
    ("test_w989_fu399_the_deliverables_page_never_shows_an_unread_list_as_empty_and_says_each_refusals_reason",
     "pages/Deliverables.test.tsx",
     "a refused list is not shown as an empty one",
     ("deliverables-unread", "read-failure")),
    ("test_w989_fu399_the_deliverables_page_never_shows_an_unread_list_as_empty_and_says_each_refusals_reason",
     "pages/Deliverables.test.tsx",
     "a refused refine says the step and the server's reason",
     ("deliverables-error",)),
    ("test_w990_fu399_the_governance_audit_tab_says_each_failed_read_and_never_shows_unread_proposals_as_none",
     "pages/governance/GovernanceHub.test.tsx",
     "a refused verification is said by what it was reading, and the event log is still shown",
     ("read-failure",)),
    ("test_w990_fu399_the_governance_audit_tab_says_each_failed_read_and_never_shows_unread_proposals_as_none",
     "pages/governance/GovernanceHub.test.tsx",
     "a refused read of the proposals is not shown as none",
     ("proposals-unread",)),
    ("test_w991_fu399_the_compliance_page_says_a_refusals_reason_and_never_shows_unread_frameworks_as_none",
     "pages/governance/ComplianceChecker.test.tsx",
     "an unread list of frameworks is not an empty card",
     ("frameworks-unread", "read-failure")),
    ("test_w991_fu399_the_compliance_page_says_a_refusals_reason_and_never_shows_unread_frameworks_as_none",
     "pages/governance/ComplianceChecker.test.tsx",
     "the frameworks and a check are the routes' own, and every status has its tone",
     ("compliance-coverage-line",)),
    ("test_w991_fu399_the_compliance_page_says_a_refusals_reason_and_never_shows_unread_frameworks_as_none",
     "pages/governance/ComplianceChecker.test.tsx",
     "a refused check says the server's reason",
     ("compliance-error",)),
    ("test_w992_fu399_sovereign_evolution_says_a_refusals_reason_reads_before_it_says_unread_and_says_no_cycle",
     "pages/evolution/SovereignEvolution.test.tsx",
     "no cycle run is said, and the levers are said as the heartbeat reports them",
     ("evolution-autonomy-basis", "evolution-no-cycle")),
    ("test_w992_fu399_sovereign_evolution_says_a_refusals_reason_reads_before_it_says_unread_and_says_no_cycle",
     "pages/evolution/SovereignEvolution.test.tsx",
     "a refused read of the levers is said with its reason",
     ("read-failure",)),
    ("test_w992_fu399_sovereign_evolution_says_a_refusals_reason_reads_before_it_says_unread_and_says_no_cycle",
     "pages/evolution/SovereignEvolution.test.tsx",
     "a refused cycle says the server's reason",
     ("evolution-error",)),
    ("test_w993_fu399_digital_twins_shows_a_refused_read_and_says_each_refusals_status_and_reason",
     "pages/developers/DigitalTwins.test.tsx",
     "a model opens with the scenarios the route lists",
     ("twin-scenario-row",)),
    ("test_w993_fu399_digital_twins_shows_a_refused_read_and_says_each_refusals_status_and_reason",
     "pages/developers/DigitalTwins.test.tsx",
     "a refused read of a model is shown, with the server's reason",
     ("twin-load-error",)),
    ("test_w993_fu399_digital_twins_shows_a_refused_read_and_says_each_refusals_status_and_reason",
     "pages/developers/DigitalTwins.test.tsx",
     "a refused compose says the server's status and reason",
     ("twin-action-error",)),
    ("test_w995_fu399_support_never_drops_a_refused_confirmation_and_says_each_refusals_reason",
     "pages/support/Support.test.tsx",
     "a refused confirmation is said, with the server's reason",
     ("support-confirm-error",)),
    ("test_w995_fu399_support_never_drops_a_refused_confirmation_and_says_each_refusals_reason",
     "pages/support/Support.test.tsx",
     "a refused rating says the store's own reason",
     ("support-rating-result",)),
    ("test_w996_fu399_the_law_hub_says_each_refusals_reason_and_counts_the_forms_from_the_servers_list",
     "pages/domains/LawHub.test.tsx",
     "what runs here is the server's, and the count of forms that need a model is its list's",
     ("law-forms-need-a-model", "law-no-model-tool")),
    ("test_w996_fu399_the_law_hub_says_each_refusals_reason_and_counts_the_forms_from_the_servers_list",
     "pages/domains/LawHub.test.tsx",
     "a refused read of the tools says the server's reason",
     ("law-tools-note",)),
    ("test_w996_fu399_the_law_hub_says_each_refusals_reason_and_counts_the_forms_from_the_servers_list",
     "pages/domains/LawHub.test.tsx",
     "a refused read of the templates says the server's reason on the draft tab",
     ("law-templates-note",)),
    ("test_w996_fu399_the_law_hub_says_each_refusals_reason_and_counts_the_forms_from_the_servers_list",
     "pages/domains/LawHub.test.tsx",
     "the templates held for a qualified read are said on the draft tab",
     ("law-templates-held",)),
    ("test_w997_fu399_a_contracts_withdrawal_names_the_party_the_server_names_and_an_unread_list_is_not_empty",
     "pages/enterprise/ServiceContracts.test.tsx",
     "a refused read of the list is not shown as an empty one",
     ("contracts-load-error", "contracts-unread")),
    ("test_w997_fu399_a_contracts_withdrawal_names_the_party_the_server_names_and_an_unread_list_is_not_empty",
     "pages/enterprise/ServiceContracts.test.tsx",
     "a refused offer says the server's reason, and an entity is never offered a contract with itself",
     ("contract-action-error",)),
    #  W1976 part 2 - the renders extended so the id is read where the test reads it, after the page settles
    ("test_t2_the_overview_reads_the_cannot_fall_flag_where_the_api_puts_it",
     "pages/organism/OrganismDashboard.test.tsx",
     "shows the work budget left with its basis, and says nothing reads it while the budget is switched off",
     ("organism-work-budget-left",)),
    ("test_w994_fu399_self_vision_draws_the_figure_each_bar_names_and_says_a_refusals_reason",
     "pages/cognitive/Introspection.test.tsx",
     "the work budget's bar draws the work budget, not another figure",
     ("load-visual",)),
    ("test_w828_a_sovereign_evolution_cycle_reads_what_the_previous_one_did",
     "pages/evolution/SovereignEvolution.test.tsx",
     "a cycle recorded before a cycle read its predecessor says it did not record what the previous one did",
     ("evolution-previous-absent",)),
    ("test_w850_the_ruled_routing_tie_break_order_is_encoded_and_each_term_decides_a_case",
     "pages/developers/NativeAI.test.tsx",
     "the router's decision says the tier it chose, each tier it rejected and why, and the ruled tie-break order",
     ("route-decision",)),
    ("test_w1027_fu399_a_pages_tab_is_in_its_address_and_the_religion_hub_says_a_failed_read",
     "pages/domains/ReligionHub.test.tsx",
     "says a failed read by what it was, and a server that answered is not said as unreachable",
     ("religion-schools-failed",)),
    ("test_w1027_fu399_a_pages_tab_is_in_its_address_and_the_religion_hub_says_a_failed_read",
     "pages/domains/ReligionHub.test.tsx",
     "an answer listing no school says no school is listed, and no failure",
     ("religion-schools-none",)),
    ("test_w648_a_record_that_reached_a_prompt_is_not_a_reply_grounded_in_it",
     "components/QEPStudio.test.tsx",
     "reads the surah list, the learner's own progress and the platform's statement on opening",
     ("hifz-identity-basis",)),
    ("test_w648_a_record_that_reached_a_prompt_is_not_a_reply_grounded_in_it",
     "components/avatar/ConversationPanel.test.tsx",
     "a reply from the floor says the grounding it did not use, that it was not cleared, and the areas it matched",
     ("avatar-grounding-unused",)),
    ("test_w633_p229_the_ten_v11_tier2_shortfalls_are_said",
     "pages/organism/HeartbeatMonitor.test.tsx",
     "a real beat that raised nothing shows its row and no failure chip",
     ("heartbeat-survival-note",)),
    ("test_w633_p229_the_ten_v11_tier2_shortfalls_are_said",
     "pages/enterprise/VSBSpawnStudio.test.tsx",
     "lists the entity the route answered, and opens it into its board, economy and deliverables",
     ("spawn-swarm-template-note",)),
    ("test_w697_an_appraisal_recommends_from_what_it_counted_and_a_person_sends_one_to_change_control",
     "pages/governance/MethodAppraisal.test.tsx",
     "a refused appraisal is said, and no reading of an earlier scope is left standing",
     ("appraisal-unavailable",)),
    ("test_w697_an_appraisal_recommends_from_what_it_counted_and_a_person_sends_one_to_change_control",
     "pages/governance/MethodAppraisal.test.tsx",
     "an appraisal recommending nothing says no counted finding calls for an act",
     ("appraisal-no-recommendations",)),
    ("test_w852_with_sign_in_on_a_learner_exports_and_deletes_their_own_record_and_the_studio_signs_in_as_them",
     "components/QEPStudio.consent.test.tsx",
     "shows the opt-in wording and its state, and opts in with the fingerprint shown",
     ("hifz-export", "hifz-delete")),
)
#  W1976 part 3 (F06): the smallest pages first, each claim drawn by a test that asserts its data-testid PRESENT after the
#  page settles on a captured answer (part 1's review standard). Where no capture held the state a claim needs (a refused
#  read), the test's own server refuses it with a reason the test writes, and the test asserts the page's own words around
#  it. No fixture file was changed; two tests (Deliverables.qms, KnowledgeHub.centres) edit a captured answer in memory,
#  each saying so in its comment, and assert the page's own sentences. Every data-testid the scan names that a page it
#  names declares is queried by an entry here.
W1976_HELD = W1976_HELD + (
    ('test_t2_the_profile_notice_needs_a_profile_the_floor_could_not_use',
     'components/avatar/ConversationPanel.test.tsx',
     'a saved profile the floor cannot use is said as not usable, never as no profile',
     ('profile-not-usable',)),
    ('test_w1071_fu1258_the_practice_asks_the_next_word_of_the_verse_it_practises_and_says_each_failure_in_its_card',
     'components/HifzPractice.test.tsx',
     'says a verse it could not fetch in the hidden verse card',
     ('hifz-hidden-error',)),
    ('test_w1071_fu1258_the_practice_asks_the_next_word_of_the_verse_it_practises_and_says_each_failure_in_its_card',
     'components/HifzPractice.test.tsx',
     'says a portion that was not set in the plan card, and keeps saying it when a verse is opened',
     ('hifz-plan-error',)),
    ('test_w1071_fu1258_the_practice_asks_the_next_word_of_the_verse_it_practises_and_says_each_failure_in_its_card',
     'components/HifzPractice.test.tsx',
     'says a comparison it was refused in the similar card, and sets no pair',
     ('hifz-similar-error',)),
    ('test_w1072_fu1259_the_intelligence_layer_says_each_failure_beside_its_button_and_shows_no_record_it_could_not'
     '_read',
     'components/qep/QEPIntelligence.test.tsx',
     'says an explanation it was refused beside its button, and leaves none of other inputs standing',
     ('qep-xai-error',)),
    ('test_w1072_fu1259_the_intelligence_layer_says_each_failure_beside_its_button_and_shows_no_record_it_could_not'
     '_read',
     'components/qep/QEPIntelligence.test.tsx',
     'says weights it was refused beside their button',
     ('qep-weights-error',)),
    ('test_w1072_fu1259_the_intelligence_layer_says_each_failure_beside_its_button_and_shows_no_record_it_could_not'
     '_read',
     'components/qep/QEPIntelligence.test.tsx',
     'says a blueprint it was refused beside its button, and draws none',
     ('qep-adapt-error',)),
    ('test_w1076_fu1264_the_avatar_session_is_one_conversation_for_one_person_answered_one_message_at_a_time',
     'components/avatar/ConversationPanel.test.tsx',
     "a reply that did not come is said beside the input in the page's own words",
     ('avatar-send-error',)),
    ('test_w1971_a_lesson_awaiting_a_scholar_is_screened_beside_the_queue_and_nothing_is_approved_or_stored',
     'components/qep/ScholarReviewPanel.lessons.test.tsx',
     'draws the lesson as stored, the screen with its flag, source and the rule not read, and no decision of its own',
     ('scholar-lessons',)),
    ('test_w509_the_method_holds_diagnosing_and_correcting',
     'pages/governance/DeliveryMethod.test.tsx',
     'opens on the headline and a contents list, every section closed, and one section is open at a time',
     ('method-learning', 'method-pace-discipline')),
    ('test_w509_the_method_holds_diagnosing_and_correcting',
     'pages/governance/DeliveryMethod.test.tsx',
     'a refused loop, pace or class read is said in the contents and in its place, and the rest of the page still '
     'stands',
     ('learning-unavailable', 'pace-unavailable')),
    ('test_dec_p331_every_registration_declares_and_an_unavailable_resource_is_never_proposed',
     'components/InstrumentCellPanel.test.tsx',
     "says what each need was checked against, and what each proposed resource cannot do here, in the routes' own "
     'words',
     ('cell-listed-narrowed', 'cell-needs-narrowed')),
    ('test_t2_a_stub_finding_stands_when_the_coverage_gate_cannot_run',
     'pages/Deliverables.qms.test.tsx',
     'a row whose gate cannot run still says a stub marker it found, beside its QMS mark',
     ('deliv-row-stub-flag',)),
    ('test_w1166_fu1808_the_urgent_routes_are_drawn_before_anything_else_wherever_help_is_said',
     'components/WhereHelpIs.test.tsx',
     'the urgent routes come before anything else, each step in the words of its page',
     ('urgent-place', 'urgent-read', 'urgent-routes', 'urgent-situation', 'urgent-step', 'where-help-scholar', 'where-help-urgent')),
    ('test_w1166_fu1808_the_urgent_routes_are_drawn_before_anything_else_wherever_help_is_said',
     'pages/domains/LawHub.test.tsx',
     'a question on a regulated subject is answered by its row and a route, after the urgent routes',
     ('law-research-urgent', 'law-routed-to-people')),
    ('test_w1166_fu1808_the_urgent_routes_are_drawn_before_anything_else_wherever_help_is_said',
     'components/StatutePanel.test.tsx',
     'where help is: each place by name and link, what the platform is not, how to complain, and the five '
     'expectations',
     ('law-help-urgent',)),
    ('test_w1166_fu1808_the_urgent_routes_are_drawn_before_anything_else_wherever_help_is_said',
     'pages/domains/CareHub.urgent.test.tsx',
     "%s: the three routes first, each step in its page's words, the 999 line first",
     ('urgent-route', 'urgent-situation', 'urgent-step')),
    ('test_w1166_fu1808_the_urgent_routes_are_drawn_before_anything_else_wherever_help_is_said',
     'pages/domains/LawHub.test.tsx',
     "the urgent routes come before anything else on the page, in the route's own words",
     ('law-urgent',)),
    ('test_w1166_fu1808_the_urgent_routes_are_drawn_before_anything_else_wherever_help_is_said',
     'pages/domains/LawHub.test.tsx',
     'a list of urgent routes that could not be read is said in its place, with the line to call 999',
     ('law-urgent-note',)),
    ('test_w1166_fu1808_the_urgent_routes_are_drawn_before_anything_else_wherever_help_is_said',
     'pages/domains/LawHub.test.tsx',
     "what runs here is the server's, and the count of forms that need a model is its list's",
     ('law-what-runs-here',)),
    ('test_w1826_no_arabic_script_reaches_a_synthesised_voice_and_every_arabic_node_points_to_the_human_recitation',
     'pages/children/TeachingAids.arabic.test.tsx',
     'hides each verse, the label naming its passage and saying no recitation is offered',
     ('arabic-label',)),
    ('test_w1971_the_childrens_pages_and_the_religion_hubs_sourced_arabic_are_hidden_from_a_synthesised_voice',
     'pages/children/TeachingAids.arabic.test.tsx',
     'hides each verse, the label naming its passage and saying no recitation is offered',
     ('arabic-label',)),
    ('test_w576_p218a_an_absence_reaches_the_reader',
     'pages/coe/KnowledgeHub.centres.test.tsx',
     'an answer whose computation failed says nothing was counted, never that there are no projects',
     ('insights-error',)),
    ('test_w578_p218_the_third_surface_the_plan_pin_screen_and_a_rendered_meaning',
     'pages/coe/KnowledgeHub.centres.test.tsx',
     "with no project, shows the route's one insight as an insight, under the sentence that no centre exists",
     ('insights-score-meaning',)),
    ('test_w578_p218_the_third_surface_the_plan_pin_screen_and_a_rendered_meaning',
     'pages/coe/KnowledgeHub.centres.test.tsx',
     'an answer whose computation failed says nothing was counted, never that there are no projects',
     ('insights-provenance-unknown',)),
    ('test_w1813_the_childrens_pack_is_decided_whole_and_every_tool_is_held_on_a_screen_that_says_why',
     'components/qep/ChildrenApprovalPack.sections.test.tsx',
     'says what each tool receives and retains, and links each tool to its held screen',
     ('pack-tool-screen',)),
    ('test_w1813_the_childrens_pack_is_decided_whole_and_every_tool_is_held_on_a_screen_that_says_why',
     'components/qep/ChildrenApprovalPack.sections.test.tsx',
     'draws each learner text in the pack, with its key and state, not only their count',
     ('pack-learner-text',)),
    ('test_w1813_the_childrens_pack_is_decided_whole_and_every_tool_is_held_on_a_screen_that_says_why',
     'pages/children/ChildrenToolScreen.held.test.tsx',
     "a held tool is drawn as held, saying the gate's sentence and nothing of the tool",
     ('children-tool-held',)),
    ('test_w597_p310_no_curriculum_without_a_named_scholar',
     'components/LearnTeachModule.test.tsx',
     "asks the gate as the module asks, and says a withheld plan once, with the gate's reason",
     ('learnteach-review-state',)),
)
#  W1976 part 4 (2026-12-05) - smallest pages first: each scan beside a render that reads every data-testid it names
#  present once the page has settled, on a captured answer (two components drawn on their own from the answers their
#  pages' captures already hold; the deck player read again on real timers after it settles)
W1976_HELD = W1976_HELD + (
    ('test_w1181_each_quoted_sentence_of_a_regulated_subject_says_the_page_it_is_from',
     'components/RegulatedBoundary.test.tsx',
     'each quoted sentence of a regulated subject says the page it is from, once the box has settled',
     ('boundary-words', 'boundary-words-from')),
    ('test_w1183_fu1054_the_care_reviewers_calibration_is_said_where_its_reviews_are_read_and_only_its_own_run_counts',
     'components/ReviewOptions.test.tsx',
     "the care reviewer's calibration is said where its reviews are read, with its two rates once it has a run",
     ('review-option-reviewer', 'review-option-reviewer-rates')),
    ('test_w1023_fu399_the_deck_player_is_rendered_and_says_what_composed_the_deck',
     'pages/synthesis/PresentationPlayer.test.tsx',
     'says what composed the deck once the player has settled',
     ('player-provenance',)),
    ('test_w1023_fu399_the_deck_player_is_rendered_and_says_what_composed_the_deck',
     'pages/synthesis/PresentationPlayer.test.tsx',
     'says a deck emptied of its slides has nothing to play once the player has settled',
     ('player-nothing-to-play',)),
    ('test_w511_p22_provenance_travels_on_the_stream_and_on_every_named_surface',
     'pages/BTOCatalog.test.tsx',
     'builds to order and says what was delivered, and what was only composed',
     ('bto-run-provenance',)),
    ('test_w511_p22_provenance_travels_on_the_stream_and_on_every_named_surface',
     'pages/evolution/SovereignEvolution.test.tsx',
     "a cycle's roadmap says when it read, what served it, who curated it, each directive's source and verdict, and the "
     "cycle before",
     ('cycle-provenance',)),
    ('test_w511_p22_provenance_travels_on_the_stream_and_on_every_named_surface',
     'pages/synthesis/BusinessModelDashboard.test.tsx',
     'names what served the simulation once the dashboard has settled',
     ('model-provenance',)),
    ('test_w630_p226_the_four_v10_tier1_statements_are_true',
     'pages/domains/QEPReligionHub.disclosures.test.tsx',
     "the roadmap's chips say what is built: each ratified refusal not offered, never planned, and the live module live",
     ('qep-feature-chip',)),
    ('test_w1256_values_numbers_and_first_steps_are_said_plainly_and_no_rendered_page_shows_an_object_as_text',
     'pages/domains/EducationHub.numbers.test.tsx',
     "the lesson's duration is a number field in the route's range, and a duration outside it is said before anything is sent",
     ('tool-error',)),
    ('test_w1256_values_numbers_and_first_steps_are_said_plainly_and_no_rendered_page_shows_an_object_as_text',
     'pages/organism/OrganismAnatomy.nested.test.tsx',
     'shows each domain\'s setting as a nested list of its values, never as "[object Object]"',
     ('config-nested', 'value-list')),
    ('test_w1256_values_numbers_and_first_steps_are_said_plainly_and_no_rendered_page_shows_an_object_as_text',
     'pages/synthesis/SynthesisStudio.firststep.test.tsx',
     'with nothing to generate from, says to add a file or paste some text, and never says Offline',
     ('studio-first-step', 'studio-generate-why')),
    ('test_w1256_values_numbers_and_first_steps_are_said_plainly_and_no_rendered_page_shows_an_object_as_text',
     'components/DomainTool.test.tsx',
     "an unreviewed Care tool: the tier and the person, in the server's words, before anything can be typed",
     ('tool-needs-input',)),
    ('test_w1256_values_numbers_and_first_steps_are_said_plainly_and_no_rendered_page_shows_an_object_as_text',
     'pages/coe/KnowledgeHub.centres.test.tsx',
     "with no project, shows the route's one insight as an insight, under the sentence that no centre exists",
     ('coe-insights-how',)),
)
#  >>> W1976e
#  W1976 part 5 (W1976e, 2026-12-05) - the remaining scans: each beside a render that reads every data-testid it names
#  present once the page has settled, on a captured answer (new captures: w1976e_anatomy_capture.py, w1976e_nativeai_capture.py
#  w1976e_economy_capture.py, w1976e_cockpit_capture.py, w1976e_journey_capture.py, w1976e_ops_capture.py and, from its review,
#  w1976e_ceo_capture.py); a refusal or an edited answer only where the test says so; where a scan names no
#  data-testid, the element that carries its claim (an id the page already declared, or one this part gave it, with no
#  other change to the page)
W1976_HELD = W1976_HELD + (
    ('test_w998_fu399_organism_anatomy_names_every_failed_read_and_never_shows_an_unread_log_as_empty',
     'pages/organism/OrganismAnatomy.lab.test.tsx',
     'a refused genome read says the list failed and is not empty',
     ('anatomy-genomes-unread',)),
    ('test_w998_fu399_organism_anatomy_names_every_failed_read_and_never_shows_an_unread_log_as_empty',
     'pages/organism/OrganismAnatomy.test.tsx',
     'a refused read of the healing log is not shown as a log of none',
     ('anatomy-heal-log-unread', 'read-failure')),
    ('test_w998_fu399_organism_anatomy_names_every_failed_read_and_never_shows_an_unread_log_as_empty',
     'pages/organism/OrganismAnatomy.test.tsx',
     'a refused signal feed is not shown as an empty feed',
     ('anatomy-signals-unread',)),
    ('test_w761_fu1137_an_unreadable_settings_or_history_store_has_a_way_back',
     'pages/organism/OrganismAnatomy.lab.test.tsx',
     "a settings store that could not be read whole says so, and how it is repaired, in the route's words",
     ('config-store-unreadable',)),
    ('test_w604_p328_the_chain_decides_by_coverage_and_no_engine_reports_a_verdict_it_did_not_compute',
     'pages/organism/OrganismAnatomy.lab.test.tsx',
     "a crossover's offspring, opened from the list, says it is a candidate in the route's words, and the population says what it is made of",
     ('genome-candidate',)),
    ('test_w604_p328_the_chain_decides_by_coverage_and_no_engine_reports_a_verdict_it_did_not_compute',
     'pages/enterprise/VSBCockpit.lifecycle.test.tsx',
     'a change that reached no server is said beside the toggle; a refusal there too; an answer moves the entity',
     ('cockpit-last-governance',)),
    ('test_w1041_fu399_the_synthesis_nexus_says_how_its_engine_was_chosen_in_words_that_read',
     'pages/synthesis/SynthesisNexus.test.tsx',
     'says that no model chose the engine, and why, in words that read as a sentence',
     ('nexus-engine-not-selected',)),
    ('test_w1041_fu399_the_synthesis_nexus_says_how_its_engine_was_chosen_in_words_that_read',
     'pages/synthesis/SynthesisNexus.test.tsx',
     'says the engine a model chose, and its reason, in words that read as a sentence',
     ('nexus-engine-primary',)),
    ('test_t1_r12_the_interval_rationale_follows_the_branch_the_engine_took',
     'components/qep/QEPIntelligence.explain.test.tsx',
     'a reset says the inputs its branch discarded are not used, and shows a weight only for what it read',
     ('xai-explanations',)),
    ('test_w627_p225_ceo_cites_and_studio_provenance',
     'pages/CEOChat.handed.test.tsx',
     'counts the objective it was handed apart from what the answer names, and the recital apart from both',
     ('ceo-grounding-cited',)),
    ('test_w1048_fu399_the_native_ai_page_says_each_failure_beside_the_action_that_met_it',
     'pages/developers/NativeAI.actions.test.tsx',
     "an ensemble that was refused is said beside its button with the route's status and reason",
     ('native-ensemble-error',)),
    ('test_w1048_fu399_the_native_ai_page_says_each_failure_beside_the_action_that_met_it',
     'pages/developers/NativeAI.actions.test.tsx',
     "a cascade the define route refused says the save failed, its status and the route's reason",
     ('cascade-save-error',)),
    ('test_w1048_fu399_the_native_ai_page_says_each_failure_beside_the_action_that_met_it',
     'pages/developers/NativeAI.actions.test.tsx',
     'a saved cascade whose run was refused says so under that cascade',
     ('cascade-run-error',)),
    ('test_w1048_fu399_the_native_ai_page_says_each_failure_beside_the_action_that_met_it',
     'pages/developers/NativeAI.actions.test.tsx',
     'a lifecycle action the route refused is said beside the models, with its status and reason',
     ('lifecycle-action-error',)),
    ('test_w1048_fu399_the_native_ai_page_says_each_failure_beside_the_action_that_met_it',
     'pages/developers/NativeAI.test.tsx',
     'a completion that reached no server is said beside its button, and a later one that is answered clears it',
     ('native-complete-error',)),
    ('test_w1048_fu399_the_native_ai_page_says_each_failure_beside_the_action_that_met_it',
     'pages/developers/NativeAI.test.tsx',
     'the swarm and the tree each say their failure beside their own button',
     ('native-swarm-error', 'native-tree-error')),
    ('test_w845_the_claim_scan_says_what_it_read_and_the_evidence_block_stands_without_the_lifecycle',
     'pages/developers/NativeAI.actions.test.tsx',
     'with the lifecycle refused, what each statement rests on and the behaviour baseline still stand',
     ('lifecycle-error', 'evidence-levels', 'behaviour-baseline')),
    ('test_w844_a_baseline_records_the_settings_it_sent_and_whose_defaults_applied',
     'pages/developers/NativeAI.actions.test.tsx',
     "a baseline run says the settings it ran under, in the record's own words",
     ('baseline-settings',)),
    ('test_w460_compliance_badges_are_evaluated_or_absent',
     'pages/developers/NativeAI.actions.test.tsx',
     'editing a saved cascade says Save updates it',
     ('cascade-edit-mode',)),
    ('test_w804_fu985_r6_the_board_pack_says_charitable_giving_is_an_allocation',
     'pages/enterprise/VSBEconomy.test.tsx',
     "says the simulation, the payee, the charity label, the P&L's basis and the organism's posture in the answers' own words",
     ('pack-charity-label',)),
    ('test_w472_stores_refuse_never_replace_the_class',
     'pages/enterprise/VSBEconomy.stores.test.tsx',
     "a roster that could not be read whole is said as unavailable, with the route's reason, never as no entity",
     ('roster-unavailable',)),
    ('test_w472_stores_refuse_never_replace_the_class',
     'pages/enterprise/VSBEconomy.stores.test.tsx',
     "a compliance history that could not be read whole says each entity's standing is unknown, not clean",
     ('history-unavailable',)),
    ('test_w469_the_plan_carries_every_followup_and_keeps_itself_current',
     'pages/TransformationDashboard.plan.test.tsx',
     'a plan that could not be read says nothing here is next or done, and names no next item',
     ('plan-unreadable', 'plan-now')),
    ('test_w469_the_plan_carries_every_followup_and_keeps_itself_current',
     'pages/TransformationDashboard.plan.test.tsx',
     'a row riding no open plan item is listed as unscheduled, with its slot, never under an item',
     ('plan-unscheduled',)),
    ('test_w469_the_plan_carries_every_followup_and_keeps_itself_current',
     'pages/TransformationDashboard.held.test.tsx',
     'says the next item is HELD UNTIL the item its hold names, and names the first item a round can close',
     ('plan-next',)),
    ('test_w558_every_consumed_figure_names_what_measured_it_and_the_owner_fields_stay_empty',
     'pages/governance/HorizonCompanion.test.tsx',
     "what a run consumed: measured figures, unmeasured ones never a zero, the owner's fields unfilled",
     ('consumption-field', 'consumption-owner-field')),
    ('test_w1172_p511_the_platform_says_what_it_is_not_and_the_law_domain_fetches_nothing_on_a_timer',
     'components/StatutePanel.test.tsx',
     'where help is: each place by name and link, what the platform is not, how to complain, and the five expectations',
     ('law-help',)),
    ('test_w1172_p511_the_platform_says_what_it_is_not_and_the_law_domain_fetches_nothing_on_a_timer',
     'components/WhereHelpIs.test.tsx',
     "says how to complain and what this platform is not, in the server's words",
     ('where-help-not',)),
    ('test_w1144_fu1291_the_plan_opening_says_who_wrote_what_is_on_screen_and_the_chief_only_for_a_model',
     'components/PlanOpening.test.tsx',
     'an opening of templates is headed as one, each field marked a template, under the sentence that says so',
     ('plan-opening-heading', 'plan-opening-written-by')),
    ('test_w1144_fu1291_the_plan_opening_says_who_wrote_what_is_on_screen_and_the_chief_only_for_a_model',
     'components/PlanOpening.test.tsx',
     "an opening holding the Owner's own concept is not headed as the Chief's, and the concept is marked the Owner's words",
     ('plan-opening-heading', 'plan-opening-written-by')),
    ('test_w1144_fu1291_the_plan_opening_says_who_wrote_what_is_on_screen_and_the_chief_only_for_a_model',
     'components/PlanOpening.test.tsx',
     "an opening a model composed is the Chief's, and each field says in words who wrote it",
     ('plan-opening-heading', 'plan-opening-written-by')),
    ('test_w465_owner_payments_are_locked_atomic_and_never_overwrite_an_unreadable_store',
     'pages/enterprise/VSBEconomy.stores.test.tsx',
     "a cycle whose owner share was not recorded says so, the amount, the store's reason and that the ledger has it",
     ('owner-accrual-failed',)),
    ('test_w465_owner_payments_are_locked_atomic_and_never_overwrite_an_unreadable_store',
     'pages/enterprise/VSBEconomy.test.tsx',
     'a read that reached no server says so, and what it leaves empty',
     ('board-pack-error', 'owner-payments-error', 'waterfall-error')),
    ('test_w1257_the_plain_view_hides_each_technical_label_behind_one_remembered_switch_and_says_it_plainly',
     'pages/synthesis/GenesisJourney.quality.test.tsx',
     "a journey says how many of the bar's points the platform itself checked, how many rest on the run's own word, and how many were not checked",
     ('journey-quality-plain',)),
    ('test_w1257_the_plain_view_hides_each_technical_label_behind_one_remembered_switch_and_says_it_plainly',
     'pages/governance/DeliveryMethod.test.tsx',
     'the classes: one card per class, and those no screen can find are named, never reported clear',
     ('defect-class',)),
    ('test_w1257_the_plain_view_hides_each_technical_label_behind_one_remembered_switch_and_says_it_plainly',
     'pages/Deliverables.test.tsx',
     'says the quality bar in plain words, and its technical label only with technical details on',
     ('deliverable-quality-plain',)),
    ('test_w1257_the_plain_view_hides_each_technical_label_behind_one_remembered_switch_and_says_it_plainly',
     'pages/governance/DeliveryMethod.test.tsx',
     'opens on the headline and a contents list, every section closed, and one section is open at a time',
     ('method-contents', 'method-learning', 'method-lesson', 'method-pace-discipline')),
    ('test_w1257_the_plain_view_hides_each_technical_label_behind_one_remembered_switch_and_says_it_plainly',
     'pages/governance/DeliveryMethod.test.tsx',
     'every lesson is a row with its rule; opened, one at a time, it shows the defect that produced it and why nothing enforces it',
     ('method-defect', 'method-lesson-details')),
    ('test_w1257_the_plain_view_hides_each_technical_label_behind_one_remembered_switch_and_says_it_plainly',
     'pages/governance/DeliveryMethod.test.tsx',
     "every group has a label, and choosing one shows that group's lessons and mechanisms only",
     ('method-mechanism',)),
    ('test_w1257_the_plain_view_hides_each_technical_label_behind_one_remembered_switch_and_says_it_plainly',
     'pages/governance/DeliveryMethod.test.tsx',
     'a refused loop, pace or class read is said in the contents and in its place, and the rest of the page still stands',
     ('method-section-unread',)),
    ('test_w1257_the_plain_view_hides_each_technical_label_behind_one_remembered_switch_and_says_it_plainly',
     'pages/developers/NativeAI.test.tsx',
     "with technical details on, shows the floor's label, what serves, the note and the basis beside the plain words",
     ('native-status-basis',)),
    ('test_w1257_the_plain_view_hides_each_technical_label_behind_one_remembered_switch_and_says_it_plainly',
     'pages/developers/NativeAI.test.tsx',
     'opens on what each read answered: no model is connected, said in plain words, and no failure is said',
     ('native-status-next-step', 'native-status-plain')),
    ('test_w503j_a_refusal_does_not_leave_the_last_answer_on_screen',
     'pages/enterprise/VSBCockpit.hold.test.tsx',
     "a held cycle says no cycle ran, the hold and the server's reason, and that nothing was distributed",
     ('cockpit-cycle-hold',)),
    ('test_w1078_fu1265_the_shells_vitals_say_the_routes_own_words_a_figure_never_read_as_not_read_and_a_refusal_with_its_reason',
     'components/BiometricStatus.test.tsx',
     "says a live reading in the route's own words: the headroom with its window, and each basis",
     ('vitals-mesh',)),
    ('test_w1078_fu1265_the_shells_vitals_say_the_routes_own_words_a_figure_never_read_as_not_read_and_a_refusal_with_its_reason',
     'components/BiometricStatus.test.tsx',
     "says a host it could not read on the first reading as not read, with the route's reason, and claims no state",
     ('vitals-mesh',)),
    ('test_w1078_fu1265_the_shells_vitals_say_the_routes_own_words_a_figure_never_read_as_not_read_and_a_refusal_with_its_reason',
     'components/BiometricStatus.test.tsx',
     'says a refused reading after a live one as the last reading, not live now, with the reason',
     ('vitals-mesh',)),
    ('test_w1078_fu1265_the_shells_vitals_say_the_routes_own_words_a_figure_never_read_as_not_read_and_a_refusal_with_its_reason',
     'components/BiometricStatus.test.tsx',
     "says a route it could not reach on the first reading as not read, never as the host's figures",
     ('vitals-mesh',)),
    ('test_w583_p325_what_the_platform_records_when_it_fails',
     'pages/OperationalExcellence.failures.test.tsx',
     'an empty ledger says nothing has been recorded at all, which is not a statement that nothing failed',
     ('ops-failures-nothing-recorded',)),
    ('test_w583_p325_what_the_platform_records_when_it_fails',
     'pages/OperationalExcellence.failures.test.tsx',
     'a ledger with runs and no failure says recording works and nothing reached the handler, from when',
     ('ops-failures-none',)),
    ('test_w583_p325_what_the_platform_records_when_it_fails',
     'pages/OperationalExcellence.failures.test.tsx',
     'a failure a route met is listed with its route, its class and when, and says its cause is not established',
     ('ops-failure-no-cause',)),
    ('test_w1003_fu399_the_appraisal_says_how_every_reading_was_read_and_a_refused_send_by_its_reason',
     'pages/governance/MethodAppraisal.test.tsx',
     'the whole plan: every reading says how it was read',
     ('appraisal-readings',)),
    ('test_w1003_fu399_the_appraisal_says_how_every_reading_was_read_and_a_refused_send_by_its_reason',
     'pages/governance/MethodAppraisal.test.tsx',
     'a phase is appraised as the phase it names',
     ('appraisal-readings', 'appraisal-run')),
    ('test_w1003_fu399_the_appraisal_says_how_every_reading_was_read_and_a_refused_send_by_its_reason',
     'pages/governance/MethodAppraisal.test.tsx',
     'a refused appraisal is said, and no reading of an earlier scope is left standing',
     ('appraisal-readings', 'appraisal-run', 'appraisal-unavailable')),
    ('test_w1003_fu399_the_appraisal_says_how_every_reading_was_read_and_a_refused_send_by_its_reason',
     'pages/governance/MethodAppraisal.test.tsx',
     'an appraisal recommending nothing says no counted finding calls for an act',
     ('appraisal-no-recommendations',)),
    ('test_w1005_fu399_the_sign_in_page_says_each_refusal_s_reason_and_an_unread_setting_as_unread',
     'pages/Login.test.tsx',
     'sign-in off, as shipped: the page says so, and says signup is off as the server says',
     ('signup-state',)),
    ('test_w1005_fu399_the_sign_in_page_says_each_refusal_s_reason_and_an_unread_setting_as_unread',
     'pages/Login.test.tsx',
     'a refused read of the signup setting is said, not shown as signup being off',
     ('signup-state',)),
    ('test_w1005_fu399_the_sign_in_page_says_each_refusal_s_reason_and_an_unread_setting_as_unread',
     'pages/Login.test.tsx',
     'renders the code step and sends nothing until a code is typed',
     ('second-factor-code', 'second-factor-step', 'second-factor-verify')),
    ('test_w926_fu399_the_board_page_is_guarded_by_a_render_and_a_refused_read_is_never_drawn_as_a_standing',
     'pages/enterprise/BoardOfDirectors.test.tsx',
     "a Chief with nothing of yours is a role, said in the server's words, with the charter's duty and an empty queue",
     ('chief-model-role', 'chief-standing-header')),
    ('test_w926_fu399_the_board_page_is_guarded_by_a_render_and_a_refused_read_is_never_drawn_as_a_standing',
     'pages/enterprise/BoardOfDirectors.test.tsx',
     'a Chief carrying your record says how many of your instructions and decisions it holds',
     ('chief-model-twin', 'latest-owner-instruction')),
    ('test_w926_fu399_the_board_page_is_guarded_by_a_render_and_a_refused_read_is_never_drawn_as_a_standing',
     'pages/enterprise/BoardOfDirectors.test.tsx',
     "a refused read is said, and never drawn as the Chief's standing, the charter or the Board",
     ('chief-model-error',)),
    ('test_w926_fu399_the_board_page_is_guarded_by_a_render_and_a_refused_read_is_never_drawn_as_a_standing',
     'pages/enterprise/BoardOfDirectors.test.tsx',
     "a topic the floor framed says so with the server's basis, and the list re-read shows it framed",
     ('board-topic-status', 'board-topic-status-basis', 'deliberation-status')),
    ('test_w926_fu399_the_board_page_is_guarded_by_a_render_and_a_refused_read_is_never_drawn_as_a_standing',
     'pages/enterprise/BoardOfDirectors.test.tsx',
     'a topic the server refuses is said, and nothing is shown as a result',
     ('board-topic-error',)),
    ('test_w926_fu399_the_board_page_is_guarded_by_a_render_and_a_refused_read_is_never_drawn_as_a_standing',
     'pages/enterprise/BoardOfDirectors.test.tsx',
     'a change a review approved waits; ratified on your direction, the decision is said as the server recorded it',
     ('board-ratification-owner-direction', 'board-ratification-result', 'board-ratification-row', 'board-ratify')),
    ('test_w926_fu399_the_board_page_is_guarded_by_a_render_and_a_refused_read_is_never_drawn_as_a_standing',
     'pages/enterprise/BoardOfDirectors.test.tsx',
     'a decision the server refuses is said on the row, which stays waiting',
     ('board-ratification-owner-direction', 'board-ratification-row', 'board-refuse')),
    ('test_w926_fu399_the_board_page_is_guarded_by_a_render_and_a_refused_read_is_never_drawn_as_a_standing',
     'pages/enterprise/BoardOfDirectors.test.tsx',
     'a row whose source was read from its shape says so, and a restated directive is not shown as yours',
     ('board-ratification-row', 'directive-restated-kind', 'directive-unprompted', 'ratification-source-inferred')),
    ('test_w926_fu399_the_board_page_is_guarded_by_a_render_and_a_refused_read_is_never_drawn_as_a_standing',
     'pages/enterprise/BoardOfDirectors.test.tsx',
     "an instruction filed through the floor shows the Chief's standing beside it and the server's reason",
     ('chief-directive-reason', 'chief-model-twin', 'chief-standing-with-output')),
    ('test_w974_fu399_the_delivery_method_page_is_guarded_by_a_render_and_a_refusal_keeps_its_status',
     'pages/governance/DeliveryMethod.test.tsx',
     'the headline is the enforced share the server reports, and the page says it is not a badge',
     ('method-enforcement',)),
    ('test_w974_fu399_the_delivery_method_page_is_guarded_by_a_render_and_a_refusal_keeps_its_status',
     'pages/governance/DeliveryMethod.test.tsx',
     'opens on the headline and a contents list, every section closed, and one section is open at a time',
     ('learning-limit', 'method-contents', 'method-learning', 'method-lesson', 'method-pace-discipline', 'method-section')),
    ('test_w974_fu399_the_delivery_method_page_is_guarded_by_a_render_and_a_refusal_keeps_its_status',
     'pages/governance/DeliveryMethod.test.tsx',
     'every lesson is a row with its rule; opened, one at a time, it shows the defect that produced it and why nothing enforces it',
     ('lesson-ratified', 'method-defect', 'method-lesson', 'method-lesson-details')),
    ('test_w974_fu399_the_delivery_method_page_is_guarded_by_a_render_and_a_refusal_keeps_its_status',
     'pages/governance/DeliveryMethod.test.tsx',
     "a rule's id is a technical label, shown only with technical details on",
     ('method-lesson',)),
    ('test_w974_fu399_the_delivery_method_page_is_guarded_by_a_render_and_a_refusal_keeps_its_status',
     'pages/governance/DeliveryMethod.test.tsx',
     "every group has a label, and choosing one shows that group's lessons and mechanisms only",
     ('method-lesson', 'method-mechanism')),
    ('test_w974_fu399_the_delivery_method_page_is_guarded_by_a_render_and_a_refusal_keeps_its_status',
     'pages/governance/DeliveryMethod.test.tsx',
     'with no breach recorded, the loop says none is recorded, not that none happened, and what it cannot see',
     ('learning-currency', 'learning-none-recorded')),
    ('test_w974_fu399_the_delivery_method_page_is_guarded_by_a_render_and_a_refusal_keeps_its_status',
     'pages/governance/DeliveryMethod.test.tsx',
     'recorded breaches are listed by count, and one at the threshold says a change was raised for a tool',
     ('learning-breach',)),
    ('test_w974_fu399_the_delivery_method_page_is_guarded_by_a_render_and_a_refusal_keeps_its_status',
     'pages/governance/DeliveryMethod.test.tsx',
     'the pace discipline is drawn from the response: the lever, the over-statement, the cost, the ruling and the limits',
     ('pace-lever',)),
    ('test_w974_fu399_the_delivery_method_page_is_guarded_by_a_render_and_a_refusal_keeps_its_status',
     'pages/governance/DeliveryMethod.test.tsx',
     'the classes: one card per class, and those no screen can find are named, never reported clear',
     ('class-exclusions', 'classes-basis', 'classes-not-screenable', 'defect-class')),
    ('test_w974_fu399_the_delivery_method_page_is_guarded_by_a_render_and_a_refusal_keeps_its_status',
     'pages/governance/DeliveryMethod.test.tsx',
     'with every class screenable, no block claims some are not',
     ('defect-class',)),
    ('test_w974_fu399_the_delivery_method_page_is_guarded_by_a_render_and_a_refusal_keeps_its_status',
     'pages/governance/DeliveryMethod.test.tsx',
     "a refused method is said with its status and the server's reason, and never as a platform with no method",
     ('method-unavailable',)),
    ('test_w974_fu399_the_delivery_method_page_is_guarded_by_a_render_and_a_refusal_keeps_its_status',
     'pages/governance/DeliveryMethod.test.tsx',
     'a refusal whose body is not JSON is said by its status, not as a parse error',
     ('method-unavailable',)),
    ('test_w974_fu399_the_delivery_method_page_is_guarded_by_a_render_and_a_refusal_keeps_its_status',
     'pages/governance/DeliveryMethod.test.tsx',
     'a refused loop, pace or class read is said in the contents and in its place, and the rest of the page still stands',
     ('classes-unavailable', 'learning-unavailable', 'method-lesson', 'method-section', 'method-section-unread', 'pace-unavailable')),
    ('test_w1070_fu1257_the_donor_statement_says_no_entity_unread_a_statement_under_its_own_and_untagged_postings',
     'components/QepDonorStatement.test.tsx',
     'says no entity before the roster is read, then offers each QEP entity by its name',
     ('qep-contributions',)),
    ('test_w1070_fu1257_the_donor_statement_says_no_entity_unread_a_statement_under_its_own_and_untagged_postings',
     'components/QepDonorStatement.test.tsx',
     'says a roster it could not read with its reason, and no entity as none',
     ('qep-roster-unread',)),
    ('test_w1070_fu1257_the_donor_statement_says_no_entity_unread_a_statement_under_its_own_and_untagged_postings',
     'components/QepDonorStatement.test.tsx',
     'says what came in by channel, what the waterfall would allocate, and the postings with no channel tag',
     ('qep-contributions', 'qep-untagged', 'qep-would-allocate')),
    ('test_w1070_fu1257_the_donor_statement_says_no_entity_unread_a_statement_under_its_own_and_untagged_postings',
     'components/QepDonorStatement.test.tsx',
     'says a statement only under the entity it was read for',
     ('qep-contributions',)),
    ('test_w1026_fu399_the_application_studio_is_rendered_and_says_each_failure_by_what_it_was',
     'components/employment/ApplicationStudio.test.tsx',
     'shows a document the floor composed whole, titled as the studio names it',
     ('studio-doc-content',)),
    ('test_w1026_fu399_the_application_studio_is_rendered_and_says_each_failure_by_what_it_was',
     'components/employment/ApplicationStudio.test.tsx',
     'says a refused generation by its reason, beside the button, and never in an alert',
     ('studio-generate-failed',)),
    ('test_w1026_fu399_the_application_studio_is_rendered_and_says_each_failure_by_what_it_was',
     'components/employment/ApplicationStudio.test.tsx',
     'says a refused removal by its reason, where the files are',
     ('studio-files-failed',)),
    ('test_w1026_fu399_the_application_studio_is_rendered_and_says_each_failure_by_what_it_was',
     'components/employment/ApplicationStudio.test.tsx',
     "says why the floor's search has no listing, and names no cause it did not measure",
     ('job-search-floor', 'job-search-none-basis')),
    ('test_w1026_fu399_the_application_studio_is_rendered_and_says_each_failure_by_what_it_was',
     'components/employment/ApplicationStudio.test.tsx',
     'says why a reply in prose has no listing, and offers no cause for it',
     ('job-search-none-basis',)),
    ('test_w1026_fu399_the_application_studio_is_rendered_and_says_each_failure_by_what_it_was',
     'components/employment/ApplicationStudio.test.tsx',
     'says a refused attach by its reason, where the listings are',
     ('studio-listing-failed',)),
    ('test_w1026_fu399_the_application_studio_is_rendered_and_says_each_failure_by_what_it_was',
     'components/employment/ApplicationStudio.test.tsx',
     'says a search that reached no server as one, not as a synthesis to try again',
     ('job-search-failed',)),
    ('test_w1785_every_commercial_term_is_the_servers_text_and_the_operating_price_is_an_administrators_only',
     'pages/Pricing.test.tsx',
     'the founder: QEP and every Domain by name in the server words, their own terms, and no operating figure',
     ('pricing-entities-says', 'pricing-entity-means', 'pricing-estimate-price', 'pricing-free-item', 'pricing-gate', 'pricing-nothing-charged', 'pricing-operating-withheld', 'pricing-usage-allowance', 'pricing-usage-said')),
    ('test_w1785_every_commercial_term_is_the_servers_text_and_the_operating_price_is_an_administrators_only',
     'pages/Pricing.test.tsx',
     'the estimator asks again for an entity that distributes nothing, and draws the server waiver',
     ('pricing-estimate-commercial', 'pricing-estimate-distributing', 'pricing-estimate-not-charged', 'pricing-estimate-price', 'pricing-estimate-waived')),
    ('test_w1785_every_commercial_term_is_the_servers_text_and_the_operating_price_is_an_administrators_only',
     'pages/Pricing.test.tsx',
     "an earlier description's estimate that lands after the latest is not drawn over it",
     ('pricing-estimate-commercial', 'pricing-estimate-distributing', 'pricing-estimate-price', 'pricing-estimate-waived')),
    ('test_w1785_every_commercial_term_is_the_servers_text_and_the_operating_price_is_an_administrators_only',
     'pages/Pricing.test.tsx',
     'the administrator: the operating offer as the server labels it, and the would-bill view in its own word',
     ('pricing-operating-quote', 'pricing-operating-shown-as', 'pricing-would-bill-label', 'pricing-would-bill-row', 'pricing-would-bill-says')),
    ('test_w1785_every_commercial_term_is_the_servers_text_and_the_operating_price_is_an_administrators_only',
     'pages/Pricing.test.tsx',
     'terms that are held or cannot be read are said in the server words, and nothing else is drawn',
     ('pricing-terms-error',)),
)
#  <<< W1976e
RENDERS = RENDERS + tuple(
    {"claim": f"{pathlib.PurePosixPath(f).name.split('.')[0]}: {t}", "scan": s, "rendered": f"{SRC}/{f}", "test": t,
     "testids": list(ids)} for s, f, t, ids in W1976_HELD)

#  W1975 (F05) review - F05's two page guards read page source (the Law page's published material and other
#  authorities; the three pages' no-model notice), and each stands beside the rendered tests that draw what it reads, so
#  neither is a claim held only by a scan (W1976's row counts those). Kept apart from W1976_HELD, which its guard counts.
_W1975_LAW = "test_w1975_the_law_page_draws_the_routed_answers_published_material_and_a_composed_answers_other_authorities"
_W1975_NOTICE = "test_w1975_three_pages_say_first_that_no_model_answered_fold_the_fallback_and_keep_the_labels_in_details"
RENDERS = RENDERS + (
    {"claim": "the Law page: a routed answer's published material (each rule's words, each list's items, the rows read "
              "and the day each was read)",
     "scan": _W1975_LAW, "rendered": f"{SRC}/pages/domains/LawHub.test.tsx",
     "testids": ["law-research-published-material"]},
    {"claim": "the Law page: a composed answer's other authorities, each shown or removed",
     "scan": _W1975_LAW, "rendered": f"{SRC}/pages/domains/LawHub.test.tsx",
     "testids": ["law-research-other-authorities"]},
    {"claim": "the Synthesis Studio: no model answered, said first; the fallback folded; the badge in details",
     "scan": _W1975_NOTICE, "rendered": f"{SRC}/pages/synthesis/SynthesisStudio.test.tsx", "testids": ["no-model-notice"]},
    {"claim": "the Forge pipeline: no model answered, said first; the fallback folded; the badge in details",
     "scan": _W1975_NOTICE, "rendered": f"{SRC}/pages/developers/ForgePipeline.test.tsx", "testids": ["no-model-notice"]},
    {"claim": "the domain tool form: no model answered, said first; the fallback folded; the badge in details",
     "scan": _W1975_NOTICE, "rendered": f"{SRC}/components/DomainTool.test.tsx", "testids": ["no-model-notice"]},
)
#  W1957b review 2 - the search guard reads the companion page's two count lines in its source; the companion's
#  rendered test draws both, so the claim stands beside its render (kept apart from W1976_HELD, which its guard counts)
RENDERS = RENDERS + (
    {"claim": "the Quran companion: how much of the text the search holds, said before anything is searched and "
              "above the results (N of 6,236)",
     "scan": "test_w1957b_the_search_says_how_much_it_holds_and_the_rendering_is_fetched_whole_only_on_the_owners_"
             "command",
     "rendered": f"{SRC}/components/QuranCompanion.test.tsx",
     "testids": ["quran-companion-so-far", "quran-companion-found-so-far"]},
)
#  After W2702 (2026-12-06) - W2702's two guards read the delivered line (and the release lists' answer) in page source;
#  each stands beside the rendered tests that draw what it reads, once the page has settled, so neither is a claim held
#  only by a scan (FU-2171's row counts those). Kept apart from W1976_HELD, which its guard counts.
_W2702_DELIVERED = "test_w2702_built_holds_are_delivered_for_review_and_the_lists_before_public_release_gate_the_public"
_W2702_LINES = "test_w2702_review2_religious_items_listed_whole_said_on_the_page_and_safety_kept"
RENDERS = RENDERS + (
    {"claim": "the Quran companion: a delivered feature's one plain line, drawn as the server sends it",
     "scan": _W2702_DELIVERED, "rendered": f"{SRC}/components/QuranCompanion.delivered.test.tsx",
     "testids": ["quran-companion-delivered"]},
    {"claim": "the release lists tab: the gate's sentence, as the server sends it",
     "scan": _W2702_DELIVERED, "rendered": f"{SRC}/pages/governance/ReleaseLists.test.tsx",
     "testids": ["release-lists-said"]},
    {"claim": "the study companion: a delivered feature's one plain line, drawn as the server sends it",
     "scan": _W2702_LINES, "rendered": f"{SRC}/components/qep/StudyCompanion.test.tsx",
     "testids": ["study-companion-delivered"]},
    {"claim": "the track page: a delivered feature's one plain line, drawn as the server sends it",
     "scan": _W2702_LINES, "rendered": f"{SRC}/components/qep/TrackPage.test.tsx", "testids": ["track-page-delivered"]},
    {"claim": "the lessons: a delivered feature's one plain line, drawn as the server sends it",
     "scan": _W2702_LINES, "rendered": f"{SRC}/components/qep/LessonAuthoring.test.tsx",
     "testids": ["authored-lessons-delivered"]},
    {"claim": "the personal challenge: a delivered feature's one plain line, drawn as the server sends it",
     "scan": _W2702_LINES, "rendered": f"{SRC}/components/qep/Competitions.test.tsx",
     "testids": ["qep-compete-delivered"]},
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


#  W2407 (P11.13 and its first-impression pass; review 1, 2026-12-05) - the round's two guards read the navigation
#  registry and the pages' source, and each stands beside the rendered tests that draw what it reads, so neither is a
#  claim held only by a scan (W1976's row counts those). Kept apart from W1976_HELD, which its guard counts.
_W2407_NAV = "test_w2407_one_registry_names_every_route_and_the_main_navigation_shows_only_the_pages_that_open_for_the_account"
_W2407_FI = "test_w2407_first_impression_the_navigation_is_the_page_audits_and_its_ten_faults_are_fixed"
RENDERS = RENDERS + (
    {"claim": "the sidebar: the Owner's sections, only the pages that open for the account, moved by the keyboard, and "
              "Find a page opening the palette",
     "scan": _W2407_NAV, "rendered": f"{SRC}/components/layout/Sidebar.nav.test.tsx", "testids": ["nav-find-page"]},
    {"claim": "the palette: the pages the account may open, the held and the not built apart with their sentences, "
              "searched by label alone",
     "scan": _W2407_NAV, "rendered": f"{SRC}/components/layout/CommandPalette.test.tsx", "testids": []},
    {"claim": "the first visit's faults: an administrator's page, an empty state, a pack that is off or a hold each said "
              "plainly, with no red banner",
     "scan": _W2407_FI, "rendered": f"{SRC}/pages/FirstImpression.w2407.test.tsx",
     "testids": ["plan-none", "economy-no-entity", "board-administrators", "sole-trader-off", "horizon-archive-not-served",
                 "organism-administrators", "children-tool-empty-said", "religion-scholarly-tabs"]},
)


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
