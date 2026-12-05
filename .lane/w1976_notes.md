# W1976 (found-row round F06) - builder's notes

Parts 1-3 are in int-base (their notes were stripped at integration). This file holds part 4.

## Part 4

### State checked (re-read at the base)
| Where | Found |
|---|---|
| `python scripts/page_guard_census.py` | scan_only_no_open_clause 127; held_by_render 356; scan_only_open_item 18 |
| FU-2171 (by title) | "127 claims about what a person sees ..." open, P5.1, low, tier 3, batched into F06 |
| FU-399 (by title) | open while an open item's scan stands (18) |

### What was built
Smallest pages first (VSBCockpit, VSBEconomy, GenesisJourney and ResourceFabric left alone, as part 3's rules say).
A scan counts as held only when every data-testid it names is queried present, after the page settles, by a test that
reads a captured fixture (the guard's L2). Six scans are now held (127 -> 121):

| Scan | Rendered file : test | Ids |
|---|---|---|
| test_w1181_ (RegulatedBoundary) | components/RegulatedBoundary.test.tsx (NEW): the box drawn alone from LawHub.fixture.json's research_boundary, nothing edited | boundary-words, boundary-words-from |
| test_w1183_ (ReviewOptions) | components/ReviewOptions.test.tsx (NEW): the component alone on CareHub.fixture.json's review_risk_made_up_run / review_handover, nothing edited | review-option-reviewer, review-option-reviewer-rates |
| test_w1023_ (PresentationPlayer) | pages/synthesis/PresentationPlayer.test.tsx: two new cases on real timers, waitFor; the empty deck is the captured slide list emptied in the test (said in its comment), asserting the player's own sentence | player-provenance, player-nothing-to-play |
| test_w511_p22_provenance_... | BTOCatalog.test.tsx and SovereignEvolution.test.tsx (existing cases that already pass L2) + BusinessModelDashboard.test.tsx (one new case, waitFor, captured.model) | bto-run-provenance, cycle-provenance, model-provenance |
| test_w630_ | pages/domains/QEPReligionHub.disclosures.test.tsx: one new case reading both chips by waitFor on the captured route table | qep-feature-chip |
| test_w1256_ | five files: EducationHub.numbers, OrganismAnatomy.nested, SynthesisStudio.firststep (existing cases that pass L2); DomainTool.test.tsx and KnowledgeHub.centres.test.tsx (one presence read added inside an existing case, after its wait; no case added, so no case-count pin moves) | tool-error, config-nested, value-list, studio-first-step, studio-generate-why, tool-needs-input, coe-insights-how |

- scripts/page_guard_census.py: one "W1976 part 4" block of 14 W1976_HELD entries. No page source, no fixture file and
  no capture changed; no new fixture (both new test files read fixtures already in the captures INDEX), so no INDEX
  entry and no PRIVACY_FACTS re-render (test files are not page files; test_w1746_ green).
- Pin moved on purpose with a dated comment: test_w1770_ (QEPReligionHub.disclosures.test.tsx cases 4 -> 5).
- docs/PAGE_GUARD_CENSUS.json re-written (scan_only_no_open_clause 127 -> 121, held_by_render 356 -> 369).
- FU-2171 (by title): title count 127 -> 121; its note says 198 held, 7 re-classed, 121 remain (per page); stays open.
  FU-399 (by title): note's leftover count 127 -> 121 (192 -> 198 held); stays open (scan_only_open_item 18).
  Plan blocks re-rendered by `followups.py render`.

### Claims left (121)
VSBCockpit 22, GenesisJourney 20, VSBEconomy 16, NativeAI 15, ResourceFabric 14, SwarmIntelligence 11, DomainTool 10,
BusinessPlan 8, BoardOfDirectors 7, and single claims on many small pages (docs/PAGE_GUARD_CENSUS.json lists each).
Found while choosing (for the next part):
- 59 scans name no data-testid (skipped, a census change).
- Need a fixture-reading test first: test_w1908_ (ReferencePlayer.loop.test.tsx reads no fixture), test_w1972_
  (AvatarWidget.voice.test.tsx reads no fixture), test_w1918_ (the immersive tests read no fixture).
- One id short: test_w671_ (tafsir-withheld: ReligionHub.fixture.json holds no sections_withheld answer, a new capture first),
  test_w820_ (transfer-intake-flagged never queried), test_w505_ (profile-applied never queried).
- test_w583_ (ops-failure-no-cause) and test_w855_ (ops-before-isolation) need a capture with a recorded failure /
  pre-isolation rows: the OperationalExcellence fixtures hold neither state.

### Decisions for the reviewers
- Two components (RegulatedBoundary, ReviewOptions) are rendered on their own, because the census counts a test as
  rendering a page only when it imports it; each reads a captured answer of the page that hosts it, unedited.
- Synchronous renders (PresentationPlayer on fake timers, BusinessModelDashboard, the roadmap) were not re-pointed
  at; each got a case that reads after a waitFor, so the read is after the page settles as L2 asks.
- npm ci was not attempted: the brief records it failing here; node_modules was linked to the W1976b checkout's
  (identical package-lock.json, checked with cmp) and the link removed at the end.

### Blinds
- .lane/blinds_w1976.py (guard): a part-4 RENDERS entry removed (L1), a render's test name changed (L2), the row's
  count not the census's (L3): 3 of 3 red.
- .lane/blinds_w1976_vitest.py (7 claim strings changed in the tests): 7 of 7 red.

### Checks (part 4)
| Command | Result |
|---|---|
| `python scripts/page_guard_census.py --write` | ok, scan_only_no_open_clause 121 |
| pytest -k "test_w1976_ or test_w1738_ or test_w1771_ or test_w1770_ or test_w511_ or test_w630_ or test_w1019_ or test_w1023_ or test_w1181_ or test_w1183_ or test_w909_fu399 or test_w1014" | all passed (after the test_w1770_ pin move) |
| pytest -k test_w1769_ | FAILED, base red: fails identically with this round's changes stashed (the gateway query_meta seam leg, :146190), nothing this part touches |
| pytest -k "test_w1730_ or test_w469_ or test_w749_ or test_w1746_ or test_w1696_ or test_w959_ or test_w1719_ or test_w1716_ or test_w1143_no_document or test_w499_" | 11 passed |
| `python scripts/followups.py check` | ok |
| vitest (one file each, --no-cache, maxWorkers=1): RegulatedBoundary, ReviewOptions, PresentationPlayer, BusinessModelDashboard, QEPReligionHub.disclosures, DomainTool, KnowledgeHub.centres | 1, 2, 6, 5, 5, 25, 3 passed |
| `npx tsc --noEmit` | clean |
| pytest -k the six guards that read DomainTool.test.tsx / KnowledgeHub.centres.test.tsx (w1104, w1169, w1171, w1771, w1975, w965) | 6 passed |
| final pytest -k guard + neighbours + census list (17 tests) | 17 passed |
| .lane/blinds_w1976.py | 3 of 3 red |
| blinds_w1976_vitest.py via the w1686 runner | 7 of 7 red |
| `python scripts/literal_outcomes.py` | ok |
| `python scripts/readme_figures.py --check` | ok |
| `python -m agentic_core.privacy_facts --check` | ok |
| `python scripts/quran_content_scan.py` | ok |
| full vitest suite | not run (the lane runs it, as part 4's brief says) |
