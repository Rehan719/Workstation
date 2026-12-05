# W1976 (F06) builder's notes

Parts 1 and 2 are already in int-base (commits "W1976 (found-row round F06, part 1)" and "part 2"). Their notes were
not in this checkout, so this file covers part 3 only.

## Part 3

### What was built
- The census at the base said scan_only_no_open_clause was 142 and scan_only_open_item was 18 (as the coordinator
  said). After part 3 the census says **127**: 15 scan-only claims are now held beside their scans, and nothing was
  re-classed.
- Order: the smallest pages first, meaning the scans with the fewest data-testids left that no render held. I skipped
  the 59 scans that name no data-testid. I rendered nothing on VSBCockpit, VSBEconomy, GenesisJourney or ResourceFabric.
  No page source changed.
- The 14 claims, each with the rendered file and the test that holds it (scripts/page_guard_census.py, the
  `W1976 part 3` block after W1976_HELD; 29 entries):
  | Scan | Rendered file (test added or extended) |
  |---|---|
  | test_w1971_a_lesson_awaiting_a_scholar_... | ScholarReviewPanel.lessons.test.tsx (extended: the lessons list drawn, holding the lesson) |
  | test_t2_the_profile_notice_needs_a_profile_... | avatar/ConversationPanel.test.tsx (extended: profile-not-usable queried present) |
  | test_w1076_fu1264_... | avatar/ConversationPanel.test.tsx (new: a chat refused -> "No reply came: ..." beside the input) |
  | test_w1071_fu1258_... | HifzPractice.test.tsx (new: a refused comparison said in the similar card) + its existing tests |
  | test_w1072_fu1259_... | qep/QEPIntelligence.test.tsx (new: a refused blueprint said beside its button) + existing tests |
  | test_w509_the_method_holds_diagnosing_... | governance/DeliveryMethod.test.tsx (extended: the pace section opened and drawn) + existing |
  | test_dec_p331_every_registration_... | InstrumentCellPanel.test.tsx (extended: "Show all" opens the listing; each narrowed need said) |
  | test_t2_a_stub_finding_stands_... | Deliverables.qms.test.tsx (new; FIXTURE EDITED: the row's stub_marker_found set true) |
  | test_w1166_fu1808_... | WhereHelpIs.test.tsx (extended: the urgent-routes section and its aria-label) + LawHub, StatutePanel, CareHub renders |
  | test_w1826_no_arabic_script_... | children/TeachingAids.arabic.test.tsx (extended: one arabic-label per verse) + HearYourself's render |
  | test_w1971_the_childrens_pages_... | children/TeachingAids.arabic.test.tsx (extended, same) |
  | test_w576_p218a_an_absence_reaches_the_reader | coe/KnowledgeHub.centres.test.tsx (new; FIXTURE EDITED: insights emptied, total_projects null, error given) |
  | test_w578_p218_the_third_surface_... | coe/KnowledgeHub.centres.test.tsx (extended + the new case above) |
  | test_w597_p310_no_curriculum_without_a_named_scholar | LearnTeachModule.test.tsx (extended: the withheld plan's own box holds the gate's reason) |
| test_w1813_the_childrens_pack_... | children/ChildrenToolScreen.held.test.tsx (NEW FILE: the shared tool screen on the gate's captured 423) + ChildrenApprovalPack renders |
- Rows (by title, in docs/FOLLOWUPS.json, re-rendered with followups.py render): FU-2171's title count is now 127. It
  stays open with W1976's dated note (192 held, 7 re-classed, 127 remain, the pages with the most remaining; 192 + 7 + 127 = 326). FU-399 stays
  open (scan_only_open_item is 18 on this base). Its W1976 note now says "the leftover row carries the 127 others".
- Pins moved on purpose with dated comments ("moved on purpose 2026-12-05: W1976 part 3 ..."): test_w1071_'s and
  test_w1727_'s case counts for HifzPractice.test.tsx (7 -> 8), test_w1072_'s for QEPIntelligence.test.tsx (6 -> 7), and
  test_w1771_'s L2 cases for Deliverables.qms.test.tsx (3 -> 4) and KnowledgeHub.centres.test.tsx (2 -> 3).
- No new fixture. Every render reads a fixture that is already in the captures INDEX with a kept script. The new test
  file reads ChildrenScreens.fixture.json (w1728_capture.py). docs/PRIVACY_FACTS.json does not change (`--check` ok): a
  test file is not a page file.

### Claims left (127)
Most are on VSBCockpit.tsx 22, GenesisJourney.tsx 20, VSBEconomy.tsx 16, NativeAI.tsx 15, ResourceFabric.tsx 14, DomainTool.tsx 11, SwarmIntelligence.tsx 11, BusinessPlan.tsx 8, OrganismAnatomy.tsx 8 and BoardOfDirectors.tsx 7. A
scan can name several pages, so these counts overlap. Single-page scans I looked at and left, because no capture holds
the state they need:
- review-record-said: no captured successful POST.
- qep-translation-withheld: no captured translate answer.
- refine-withheld: no captured refine answer.
- config-store-unreadable and ops-before-isolation: the page draws only the server's string, so an edited fixture
  would assert a fixture string.
- wallet-allocation-request-state: no listed request is captured.
- project-waiting-not-known: the same reason as config-store-unreadable.
- cell-needs-not-declared and cell-needs-per-run: no selection in that state.
- listen-loop and avatar-voice-off: their rendered files read no fixture.
Each needs a new capture (a kept script) and could land as its own round.

### Decisions for the reviewers
1. **The bar.** A scan counts as held only when every data-testid it names in quotes is queried PRESENT, after the
   page settles, by some render of a page the scan names. That render must read a fixture. Part 1's review standard
   applies. The guard only needs a subset; I kept the stricter bar.
2. **Refusals no capture holds.** For HifzPractice, QEPIntelligence and ConversationPanel, the page first settles on its
   captured answers. Then the test's own server refuses one call, with a reason the test writes (for example "a made-up
   refusal of this file"). The test asserts the page's own words around that reason ("No blueprint: Failed (HTTP 503):
   ...", "No reply came: ...", "Failed (HTTP 404): ..."). Each test's comment says this. A reviewer may want those
   refusals captured instead.
3. **Edited fixtures.** Two tests edit the fixture, and each says so in a comment:
   - Deliverables.qms: stub_marker_found set true. The assertion is the page's own "stub marker found" (lib/api's
     qmsStubFlag).
   - KnowledgeHub.centres: the insights answer emptied, total_projects null, error set. The assertions are the page's own
     sentences ("Portfolio insights could not be computed, so nothing was counted", "this is not a statement that you
     have no projects.", "nothing was counted — the portfolio could not be read").
   Neither assertion is a string copied from the fixture.
4. **test_w1826 names VSBCockpit among its pages.** It is held by renders of TeachingAids and HearYourself, because the
   ids it names (arabic-label, hear-yourself) are not declared on VSBCockpit. No VSBCockpit render was added.
5. **test_w1166's CareHub entry** names an `it.each` case by its template title ("%s: the three routes ..."). The
   guard's block reader keys it that way.
6. **Dependencies.** `npm ci` failed twice in this checkout (npm "Exit handler never called!", the second time with
   --prefer-offline). To run vitest and tsc I linked the root node_modules to the part-2 lane's install (the same
   package-lock.json, checked with cmp). The link is excluded in .git/info/exclude and is removed before the end.
   Nothing was installed into the tree.

### Checks (part 3, on this tree)
| Command | Result |
|---|---|
| pytest -k test_w1976_ (with test_w1738_, test_w1770_, test_w1771_, test_w909_fu399, test_w1014) | passed |
| pytest -k census list (final tree, with test_w597_ and test_w1813_): test_w1730_, test_w469_, test_w749_, test_w1746_, test_w1738_ (after --write), test_w1696_, test_w959_, test_w1719_, test_w1716_, test_w1143_no_document, test_w499_, test_w909_, + the guard set | 22 passed |
| pytest -k the 14 held scans' own tests + readers of the touched files (w1071, w1072, w1076, w1971, w509, t2_profile, dec_p331, t2_a_stub, w1166, w1826, w576, w578, w1813, w1727, w1146, w974; also w1061, w1062, w1116, w1163, w1167b, w1172, w953, w1257) | all passed |
| pytest -k test_w1769_ | FAILED on the base too (checked with git stash): its last leg says pytest 9.1.1's monkeypatch leaves query_meta on the gateway instance. Not this round's. |
| python .lane/blinds_w1976.py | 5 of 5 red (L1 entry removed, L1 total not re-written, L3 row count, L4 INDEX, L2 absence-only) |
| w1686 runner on .lane/blinds_w1976_vitest.py | 13 of 13 red (the LearnTeachModule blind run on its own after it was added) |
| vitest --no-cache --maxWorkers=1, one file at a time: the 12 touched files | all passed (8, 11, 8, 6, 7, 2, 4, 2, 3, 13, 1, 6 tests) |
| tsc --noEmit | ok (rc 0) |
| scripts/page_guard_census.py (--write, then check) | ok; scan_only_no_open_clause 127 |
| scripts/followups.py render / check | ok (1728 rows, 242 items) |
| scripts/literal_outcomes.py | ok |
| scripts/readme_figures.py --check | ok |
| python -m agentic_core.privacy_facts --check (scripts/privacy_facts.py does not exist) | ok |
| scripts/quran_content_scan.py | ok |
| full vitest suite | not run (the lane runs it, per the coordinator) |
