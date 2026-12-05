# W1976 (F06) - builder's notes

STATUS: partial round, kept consistent at every step (census, row count, guard green). scan_only_no_open_clause
325 -> 138 (180 held by 290 W1976 renders, 7 re-classed); FU-2171 stays OPEN at 138. See "Left" below.

## What was built
- `scripts/page_guard_census.py`: `W1976_HELD` (each scan-only seen claim already held by a rendered test in the
  tree: the scan, the rendered file, the test in it by title, the data-testids that test queries) expanded into
  `RENDERS` entries carrying a `"test"` key; seven `OVERRIDES` (reason prefixed "W1976:") for scans whose page claim
  is the page's code and whose seen marker is not a page's (a Python keyword argument, index.html, a slice anchor).
- Rendered tests extended (no page source changed): assertions added after the page settles (waitFor) for the
  data-testids a scan names that no render queried (LawHub, EducationHub, CapitalDashboard, ResourceFabric,
  CharityDirectives, SoleTrader, HeartbeatMonitor, DomainTool, QEPStudio, VSBCockpit (.lifecycle, .actions, .fee, the main file), VSBEconomy.fee,
  ScholarReviewPanel.lessons, TransformationDashboard.held, DigitalTwins, ChangeControlAgency, BTOCatalog,
  ChildrenApprovalPack.sections, CareHub, Deliverables, QEPReligionHub, Introspection, OperationalExcellence,
  DomainTool.education, SwarmIntelligence, ResourceFabric.engine); and reads of a found
  element's text made to wait (ScienceHub, GenesisJourney, BoardOfDirectors, Wallet, CareHub, DeliveryMethod,
  HorizonCompanion, Settings, DashboardNew, SoleTrader, Sidebar.reviewer, Contribute, ResourceFabric) so that each
  render named in W1976_HELD reads what the page says after it settles (test_w1014's rule).
- `docs/PAGE_GUARD_CENSUS.json` re-written by the script; FU-2171's title count follows the census
  (`.lane/w1976_rows.py`, which finds both rows by title pattern and writes their dated W1976 notes); plan blocks
  re-rendered by `followups.py render`.
- Guard `test_w1976_every_scan_only_seen_claim_is_rendered_beside_its_scan_or_re_classed_with_its_reason` (L1-L4).
- Pins moved on purpose (dated 2026-12-05 comments): test_w1738_ (its four gates renders are the entries naming no
  test), test_w1770_ (QEP disclosures: W1770's three are those naming no test), test_w1771_ L3 (the row's count is
  the census over the whole spine; W1771's own note keeps its day's count).

## Decisions for the reviewers
- Held by an existing render, not a new one: most claims were already rendered by FU-399's parts (W9xx-W10xx
  "guarded by a render" rounds) but never entered in RENDERS (RENDERS came later, at W1738). An entry is written only
  when EVERY data-testid the scan names (literally, or as a quoted id the scan loops over) that a page it names
  declares is queried by a rendered test of that page; the test named is found in the file by its title; the guard
  checks each id is queried in that test (directly or through a one-line helper of the file the test calls) after a
  wait (waitFor, a find query or an awaited step).
- Renders with no captured fixture are not counted (KnowledgeHub.test (W579's, inline answers), AvatarWidget.voice,
  ReferencePlayer.loop, KnowledgeHub.studio): their scans stay listed.
- Renders that read a found element's text once were made to wait rather than counted as they were.
- A scan naming several pages counts as held when every id it names on those pages is rendered; text-only claims on
  a page with no id are not separately checked (the reviewer's sample should read a few multi-page scans).
- FU-2171 stays OPEN (count lowered to the census's, dated note) as the brief allows; it stays batched into F06
  (the brief: "the last pages land as their own round"). FU-399 stays open: scan_only_open_item is 18 on this base.
- The base's count was 325, not the brief's 320 (rounds after 4 Dec added five scans without moving the title;
  test_w1771_ counted only up to itself). The row now carries the whole-spine census.
- Renders that mount a component synchronously on props (PresentationPlayer W1023, BusinessModelDashboard W511) and
  renders whose it is not async (QEP disclosures W630) are not counted: nothing there settles on a captured answer.
- Ids found for an entry by probing which data-testids an existing test's final DOM already holds (a temporary probe
  in vitest.setup.ts, restored byte-for-byte); an assertion was then written from the page's own sentence or the
  fixture's value, after a waitFor, and each touched file run on its own.
- test_w1769_ is red in this environment on its last leg (pytest's MonkeyPatch.undo leaves query_meta/stream_meta on
  the gateway instance); neither that test nor agentic_core is touched by this round, so it is recorded, not moved.
- No new fixture was added, so the captures INDEX is unchanged; L4 checks every fixture a W1976 render reads is
  in the INDEX.

## Left (FU-2171 carries them)
See docs/PAGE_GUARD_CENSUS.json scan_only_no_open_clause. Mostly: claims whose page state needs a capture not yet
taken (a refused or empty answer), scans with no data-testid at all (markup-only claims), and the Genesis journey's
(left for last, per the coordinator, because of M45).

## Checks
| command | result |
|---|---|
| `python scripts/page_guard_census.py --write` | scan_only_no_open_clause 138, scan_only_open_item 18 |
| pytest -k "test_w1976_ or test_w1738_ or test_w1770_ or test_w1771_ or test_w909_ or test_w1014 or test_w1746_ or test_w1143_no_document or test_w499_" | 9 passed |
| pytest -k "test_w1730_ or test_w469_ or test_w749_ or test_w1738_ or test_w1696_ or test_w959_ or test_w1719_ or test_w1716_ or test_w909_ or test_w1770_" (after --write) | 11 passed |
| pytest -k test_w1769_ | 1 failed: monkeypatch seam on the gateway instance (untouched test; environment) |
| `python scripts/round_tools/blinds.py .lane/blinds_w1976.py -k test_w1976` | 7 of 7 BLIND(red), bad 0 |
| w1686 vblinds runner on `.lane/blinds_w1976_vitest.py` | 5 of 5 BLIND(red), bad 0 |
| `python scripts/followups.py check` | ok - 1705 rows, 242 plan items |
| `python scripts/literal_outcomes.py` | ok |
| `python scripts/readme_figures.py --check` | ok |
| `python -m agentic_core.privacy_facts --check` | ok - 7 facts |
| `python scripts/quran_content_scan.py` | ok |
| vitest, each of the 42 touched files alone (--no-cache, one worker) | all passed |
| vitest full suite (once) | 263 files, 1379 tests passed |
| `npx tsc --noEmit` | 0 errors |
| `npx vite build` | built |
