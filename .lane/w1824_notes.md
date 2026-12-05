# W1824 + W1825 (merged round M45) - the one-tenant journey and its summary

## What was built

**W1824 - the one-tenant journey, every stage read back from its store**
- `test_w1824_one_tenant_goes_from_a_problem_to_a_sold_and_exported_output_and_every_stage_reads_back_from_its_store`:
  two made-up founders and a made-up buyer (sign-in by monkeypatch only). Ten journeys pair the ten legal forms with
  the six domains. Each goes from a stated problem through the Genesis journey (floor-served), the entity, a
  deliverable, its price before a cost (none) and after a declared cost (the ruled arithmetic), the founder's
  acceptance of one version, the sale through the marketplace's door (virtual WST, receipt and revenue events), the
  shipped body (zip = manifest, EVIDENCE.md), the export (md and json carry the provenance) and a cycle. Each stage is
  read back from its store: the journey record, the entity store, the living roster, the deliverables store,
  deliverable_costs.json, the revenue events, the receipts, the repo manifest and the ledger postings.
  - L3: the sale is consumed exactly once, and a second cycle takes nothing.
  - L4: nine routes, read and written by the second founder, answer exactly as an unknown id does.
  - The religion domain's deliverable is refused a price and a sale (P5.5). For that pair, the price, sale and cycle
    stages read "produced nothing".
- `POST /api/v1/deliverables/{id}/accept` (deliverables.py) records the owner's acceptance of the version named by
  its sha256. It is refused with nothing written for a version that is not current, one already accepted, or a
  deliverable made for no entity. Another person's deliverable gets the same 404 as an unknown id.
- `POST /api/v1/economy/cycle`: for a registered entity whose request states no figure, the cycle's intake is the
  entity's pending recorded events. They are peeked, gated and consumed once under a token, through
  `governed_cycle_sync`. The answer's `intake` names each event, its receipt and that no real money moved. A request
  that states a figure runs exactly as before.
- The five gates: the Genesis price's statement (`generation_price.statement`), the quote's not-charged sentence and
  the cycle's credit sentence (`metabolism._generation_credit`) now read the five gates the price catalogue quotes
  (`conditions_before_any_charge.gates`, `quote.gates_state()`). Before, they named the three conditions of 2026-10-13.
  New helpers in generation_price.py: `gates_met()` and `gates_said()`.

**W1825 - the journey's summary, and four pages read in the state the journey leaves**
- `GET /api/v1/genesis/journey/{journey_id}/summary` (genesis.py, `journey_summary1825`) has nine stages: journey,
  entity, deliverable, acceptance, price, sale, shipped, export and cycle.
  - Each stage says what it produced and what served it, or "produced nothing: <the server's reason>".
  - The figures (stages produced, empty, verified and floor-served, the price, files shipped, sales, revenue and
    cycles) are computed on each read from the stores, never stored.
  - Reading the summary writes nothing. Another person's journey gets the same 404 as an unknown id.
- `JourneySummary.tsx` draws the summary on the Genesis journey page, with a "Read again" button.
- Deliverables page: the price of an entity's deliverable, or why it has none, in the server's words
  (`deliverable-price`).
- Economy page: a "from recorded events" checkbox (off by default) posts only the entity and its form, and the
  cycle's intake sentence is shown (`cycle-intake-said`).
- `test_w1825_the_journeys_summary_is_computed_from_its_stores_and_four_pages_read_its_state`:
  - L1: the summary midway and final; a planted figure changes it; an emptied stage reads "produced nothing" with
    its reason; a summary read writes nothing; an AST check.
  - L2: the four fixtures, INDEX.json and the rendered tests.
  - L3: the METRICS_MEASURED line, and P5.1 not done while its rows are open.
- Rendered tests on four pages, from fixtures captured by `scripts/round_tools/captures/w1824_capture.py`:
  - GenesisJourney.summary (3 tests): the empty stage's sentence.
  - Deliverables.journey (2 tests): the null price's reason.
  - VSBCockpit.journey (1 test): the floor-served label.
  - VSBEconomy.journey (1 test): the sale's receipt in the cycle's intake.

## Decisions for the reviewers

1. **The pairing, not the product.** 10 journeys pair the 10 forms with the 6 domains, so every form and every
   domain is covered, instead of 60. They run in the suite's own data root, filtered by this test's ids.
2. **The acceptance is recorded but does not gate the sale.** Refusing a sale without an acceptance would change
   W1787's behaviour, and that is the Owner's open question 1. The journey records the acceptance before the sale.
   `earned_wst` is None, and `earns_basis` says nothing is earned by an acceptance yet.
3. **Religion-domain deliverables are not for sale** (P5.5). That pair's price, sale and cycle stages read "produced
   nothing" with the named exclusion.
4. **The cycle takes recorded events only** when no figure is stated, the entity is on the living roster and events
   are pending. Every other request runs as before. The economy page's checkbox defaults off.
5. **The business plan was not edited**, because it is Owner-ratified. The measured line went into
   docs/business/METRICS_MEASURED.md.
6. **P5.1 is not marked done.** Many P5.1 rows remain open; the completion-record text is below, and the close is
   left to W1834.
7. **One tier-3 row batched into M45 was not built** (the Genesis roster leak in genesis.py, batched by W1767). It
   stays open and `followups.py check` passes.
8. **Fixtures recaptured** (`w1824_recapture.py`, a pytest module run under the same before-model-C monkeypatch as
   the spine's `_w1786_before_model_c`). It replaces only the moved answers (the 3-condition statement, the credit
   sentence, the quote's not-charged sentence) in seven fixtures: GenerationPrice, GenesisJourney,
   GenesisJourney.gates, VSBEconomy.fee, VSBCockpit.fee, EnergyScope (CRLF, kept CRLF) and Pricing. The bytes keep
   each file's shape. INDEX.json names the script first for each of those fixtures.
9. **Pins moved on purpose** (each with "moved on purpose 2026-12-05: W1824 ..."):
   - test_w1781's golden cases, through the `_G1781_MOVED_W1824` overlay (credit, fee/*, statement/*);
   - test_price_of_generating_an_entity (5 conditions, "0 of 5", "1 of 5");
   - test_w1204 T4's fee sentence;
   - test_w1787 L6 (that row is now done, closed by W1824; the Cockpit row stays open);
   - test_w1117 and w1117_capture.py (3 → 5 conditions);
   - test_w959's count of bodyOrNull users (19 → 20, + Deliverables).
10. **The retention register names the summary as a site of `marketplace/receipts`.** The summary reads each sale's
    receipt (`data_path("marketplace/receipts") / rid.json`), and the walk counts every data_path site. The ledger
    is read through `VirtualLedger` (its strict read), so no new computed store site appears. An unreadable ledger
    is said, never counted as "no cycle".
11. **The stage rows' testid is a template** (`journey-summary-stage-${s.stage}`). The rendered test reaches it
    through a `stageId()` helper, so test_w909_fu399's literal-testid census holds.
12. **One blind was replaced.** "The sale's revenue doubled in the call" was vacuous, because `governed_cycle_sync`
    takes the revenue from the peeked events, not from the argument. It was replaced by the real double
    consumption: the peek offers already-consumed events to the next cycle. The new blind is red.
13. **deliverables.py is CRLF and was kept CRLF.** An intermediate write had made it LF; it was restored, and its
    diff is 62 added lines only.

## Close notes

- **W1824's journey row** (no guard takes one entity from a stated problem to a delivered, priced, sold and exported
  output), done, closed by W1824: "held by
  test_w1824_one_tenant_goes_from_a_problem_to_a_sold_and_exported_output_and_every_stage_reads_back_from_its_store
  (W1824, merged round M45): one entity per legal form, the six domains among them, from a stated problem to a
  priced, accepted, sold, shipped, exported and cycled output as two made-up founders, every stage read back from its
  own store; POST /api/v1/economy/cycle now takes an entity's recorded events when no figure is stated, and POST
  /api/v1/deliverables/{id}/accept records the founder's acceptance of one version Learned: nothing new was learned"
- **The generation price's statement names three conditions** (named into M45 by review 2 of M38), done, closed by
  W1824: "held by
  test_w1824_one_tenant_goes_from_a_problem_to_a_sold_and_exported_output_and_every_stage_reads_back_from_its_store
  (W1824, merged round M45, named into it by review 2 of M38): the Genesis price's statement and the cycle's credit
  sentence read the five gates from the price catalogue (conditions_before_any_charge.gates), each said met or not
  with how that is known; the guard reads /api/v1/genesis/price whole; test_w1204, test_w1781's snapshot and
  test_price_of_generating_an_entity moved on purpose Learned: nothing new was learned"
- **The one-tenant journey has no summary computed from its stores** (P5.1's ACCEPT), done, closed by W1825: "held by
  test_w1825_the_journeys_summary_is_computed_from_its_stores_and_four_pages_read_its_state (W1825, merged round M45):
  GET /api/v1/genesis/journey/{id}/summary, every figure computed on read from the stores, a planted figure changes
  it, an emptied stage reads produced nothing with its reason, reading it writes nothing; the Genesis journey page
  draws it (JourneySummary); docs/business/METRICS_MEASURED.md names it Learned: nothing new was learned"
- **No page is put in the state the one-tenant journey leaves** (P5.10 clause 6), done, closed by W1825: "held by
  test_w1825_the_journeys_summary_is_computed_from_its_stores_and_four_pages_read_its_state (W1825, merged round M45):
  the Genesis journey, deliverables, Cockpit and economy pages rendered from W1824's captured state
  (w1824_capture.py), each asserting its condition in the server's words, each blind disabling it red Learned:
  nothing new was learned"

fix_rule_check: both guards WHOLE.

## P5.1's completion record (text for W1834; P5.1 is NOT marked done here)

> P5.1 - one tenant, from concept to commercial output. Held by test_w1824_ (the journey: ten forms with the six
> domains, every stage read back from its store, one sale consumed once, nine cross-reads answered as unknown ids),
> test_w1825_ (the summary computed on read from the stores, and four pages read in the state the journey leaves),
> test_w1736_, test_w1767_, test_w1768_, test_w1770_ and test_w1771_ (the P5.1 guards of the earlier rounds), and
> W1739's closes. Measured: docs/business/METRICS_MEASURED.md, "One person's journey, concept to
> commercial output" (GET /api/v1/genesis/journey/{journey_id}/summary). What P5.1 does not yet hold: the rows still
> open under P5.1 at M45's end (listed below); each is either built by its own round or recorded by the Owner as not
> part of P5.1's completion before P5.1 is marked done. Money stays virtual (WST); no real money moves.

P5.1 rows open at M45's end (read from docs/FOLLOWUPS.json): FU-399 (page guards still text scans, testids
unexercised), FU-417 (a skipped beat, cause unrecorded), FU-1071, FU-1072, FU-1085 (build and test-worker
flakes), FU-2088 (a listing names its maker's account), FU-2089 (a Genesis establishment that raises after the
living roster), FU-2097 (seventeen fixtures with no capture script), FU-2139 (admission's callers name no run's
entity), FU-2169 (the Cockpit's terms and usage panel, the Genesis free list), FU-2171 (320 page claims held only by
a source scan).

Rider rows' fate in this round: none of these was closed. The Genesis roster-leak row (tier 3, batched
into M45 by W1767) was not built and stays open. The close of P5.1 is left to W1834.

## Checks

| Command | Result |
|---|---|
| `pytest -k "test_w1824_ or test_w1825_"` (isolated root) | 2 passed |
| `pytest -k` census + related: test_w1730_, w469_, w749_, w1746_, w1738_ (after `page_guard_census.py --write`), w1696_, w959_, w960_, w1719_, w1716_, w909_, w1111, w1190, w1771_, w1155, w1014, w970, w977, w967, w692, w1819, w2400_, w2401_, w1203, w1501, w1787, w1786, w1736_, w1767_, w1768_, w1770_, test_price_of_generating, w1125_, w1139_, w1204_, w1117_, w1765, w1784, w1785, w1824_, w1825_ | 45 passed |
| `pytest -k` retention-register readers: w1716_–w1718_, w1766_, w1778_, w1783_, w1784_, w1802_–w1804_, w1814_, w1817_, w1905_, w1906_, w1908_, w1952_, w1956_, w1974_, w2101_, w2502_, w1824_, w1825_ | 26 passed |
| `pytest -k "test_w1769"` | FAILED only at "monkeypatch left a seam on the instance": base red, reproduced on a clean worktree of int-base; its INDEX.json checks pass |
| `pytest -k "test_w1242"` (w1242_, w1242c_) | 2 FAILED: base red. Their guard reads the spine from `def test_w1242_` to the end for a setter of the external switch, and HEAD's test_w2000 already holds one (HEAD line 162083); not this round's |
| `python scripts/round_tools/blinds.py .lane/blinds_w1824.py -k "test_w1824_ or test_w1825_"` (run in batches) | 10/10 BLIND(red), exit 0; files restored |
| `python .lane/blinds_w1824_vitest.py` | 4/4 BLIND(red), exit 0; files restored |
| `python scripts/followups.py check` | ok - 1714 rows, 242 plan items |
| `python scripts/fix_rule_check.py --guard ...::test_w1824_...` / `...::test_w1825_...` | WHOLE / WHOLE |
| `python scripts/literal_outcomes.py` | ok - 827 handlers, 90 typed outcomes, each allow-listed |
| `python scripts/readme_figures.py --check` | ok |
| `python -m agentic_core.privacy_facts --check` | ok - 7 facts |
| `python scripts/quran_content_scan.py` | ok, no new unclassified Arabic run |
| `python scripts/page_guard_census.py --write` | written (final run after the last test edit) |
| `npx vitest run --no-cache --no-file-parallelism` on the 25 files reading the touched fixtures + the 4 new tests | 25 files, 129 tests passed |
| `npx vitest run --no-cache` (full suite) | 268 files, 1390 tests passed |
| `npx tsc --noEmit` | exit 0 |
| `npx vite build` | built; dist/ removed afterwards (test_w1719 mounts the SPA if it exists) |
| `npm ci` | needed `NODE_EXTRA_CA_CERTS` (sandbox CA) and `--ignore-scripts` (onnxruntime-node postinstall downloads) |
| Known base reds test_w593_p220_bcdef, test_w1012_, test_w703 | not run (ignored per the lane) |
| Full spine | not run in one process (over the 10-minute call limit); the selections above cover every guard this round touched |
