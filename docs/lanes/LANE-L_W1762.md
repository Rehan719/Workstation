# LANE-L W1762: every run and every model attempt leaves its record: a stream the caller closes and an attempt whose task is cancelled record how they ended, and a run whose process ends before it returns leaves a row that says so (P3.30)

Built in lane L (the Owner's local session) on branch `lane-l4`, first of round L-M25. The branch is cut from int-base
09428331, with lane-l2's four commits picked onto it in order, since M25 needs M21:
- d8877d5b as 674c5359;
- 82270749 as 63fd22a6;
- 65fba53a (W1755) as 39f967df;
- 4895ed3f (W1823) as c0c0e0bf.
The cloud wraps only the two M25 commits from this branch. No switch is set in any file. No gateway caller changed: the
callers M27 is wrapping are as int-base has them. agentic_core/ai/gateway.py stays CRLF.

## The cherry-picks
- README.md's figures conflicted. int-base's lines were kept, then `scripts/readme_figures.py --fix` re-measured them.
- route_inventory.py conflicted. Both sides were kept: M18's KINDS rows (rowid, entry_id, page) beside W1804's
  invoice_id, and both ROUTE_CLASS entries. No other conflict.

## What it builds
1. AN ATTEMPT THAT ENDED (L1, L2). `record_outcome` takes `ended`, which is "cancelled" or "closed by the caller".
   Such a row:
   - carries `ended`;
   - carries `tokens_counted` (the count so far, or null where its server reported none) and a `tokens_basis` that
     says a null is never 0;
   - has a success_basis that begins "ENDED - ...": it is neither a success nor a failure of the model.
   model_health and last_successful_server skip it. Neither the breaker nor the immune report hears of it.
   - The gateway's stream path: stream_meta and stream close the generator under them in a `finally`. Each attempt
     (the local model, the two external accelerants and the floor) records an ended row when it is closed or cancelled
     before its own outcome was recorded, then re-raises.
   - The orchestrator's complete() records an ended attempt for its model on CancelledError or GeneratorExit, then
     re-raises.
   - A stream read to its end keeps its last frame, and records one finished attempt.
2. A RUN CUT SHORT (L3). The fabric's run writes a "started" row (under W1734's lock) before its pipeline runs: its
   run_id, composition, owner, version, objective, started_at, an exact `started_s`, and its bound with the bound's
   basis.
   - The bound is twice the per-stage timeout over every stage and resource. The per-stage timeout is at least 200
     seconds where the local model may serve.
   - When the run returns, its own started row is completed in place (state "finished"), keeping its started_at. No
     other row is rewritten.
   - A started row read within its bound is "started: still running"; after it, "started, not finished: the process
     ended before it returned".
   - The runs listing gives each run `state_said`, and its listing_basis names every run that started, each with its
     state.
   - The operations summary carries `not_finished`: the caller's runs that started and did not finish.
3. WHAT EACH SAYS IT SHOWS (L4).
   - The summary carries `shows`, the server's sentence, and the Learning Loop page draws it instead of its typed
     "outcomes of every run".
   - The page draws the not-finished runs, each with its state.
   - The work budget's spend_basis says how an ended attempt and a run cut short are spent.

## Rows it closes (by title; the cloud closes them at integration)
- "A stream the caller closes, or a model attempt whose task is cancelled, records no outcome and spends nothing".
- "The Learning Loop says it shows the outcomes of every run and the runs listing says every run persists, but a run
  whose process ends before it returns leaves no row and spends nothing".

## Found on the way, fixed in this commit, for the cloud
- docs/LITERAL_OUTCOMES.json lacked four outcome words M28 types in agentic_core/api/economy.py:
  - reverse_posting's state "reversed";
  - settle_invoice's status "replay_of_posted_debit";
  - settle_invoice's outcome "unknown";
  - settle_invoice's outcome "settled".
  So `scripts/literal_outcomes.py` failed on this branch's base. They are appended as M28's. If the cloud added them
  when wrapping M28, drop these four.

## The guard and the blinds
Guard: `integration_tests/test_lane_l_w1762.py::test_w1762_every_run_and_model_attempt_leaves_its_record_even_when_closed_cancelled_or_cut_short`
(L1 to L4), with its own copy of the spine's `client` fixture. AI_DISABLE_LOCAL=1 except where a stand-in owned model
is installed. The outcomes store is the test's own.
The page's half is `pages/OperationalExcellence.notfinished.test.tsx` (vitest). It mounts the page against
OperationalExcellence.notfinished.fixture.json, captured by `scripts/round_tools/captures/w1762_capture.py` on a fresh
store (INDEX.json entry written).

Blinds (`blinds_w1762.py` in the session's scratchpad): each plants one fault, runs the guard (or the page test) on
a scratch store, and restores every file's bytes. Every file's sha256 was checked equal afterwards, and the guard was
green once restored. The brief's four are B1 (the stream path's record removed), B2, B3 and B4. B0 and B5 to B10 and V1
are this round's own.

| Blind | What is planted | Guard |
|---|---|---|
| B0 | the gateway, orchestrator, outcomes, fabric and work budget as on W1823's commit (the base) | RED: no outcome row for a closed stream |
| B1 | the floor stream's record of a close removed (L1) | RED: no outcome row for a closed stream |
| B2 | the orchestrator swallows the CancelledError (L2) | RED: the cancellation did not propagate |
| B3 | the run row written only at the end again (L3) | RED: the store holds no row for the cut-short run |
| B4 | "every run" typed on the page again (L4) | RED: the page types what it shows |
| B5 | an ended attempt judged as the model's failure (L2) | RED: model health judged the model on ended attempts |
| B6 | the stream path's local attempt swallows its close (L1) | RED: the cancellation did not propagate |
| B7 | stream_meta no longer closes the stream under it (L1) | RED: no outcome row for a closed stream |
| B8 | a finished run appended beside its started row (L3) | RED: the run's own started row was not completed in place |
| B9 | a started row read as running for ever (L3) | RED: a row past its bound read as still running |
| B10 | an ended attempt recorded with a count of 0 (L1) | RED: the count is not null |
| V1 | the page types its sentence of what it shows (vitest) | RED: the page's sentence is not the server's |

## Tests run (one at a time, each on a scratch store)
- The guard: 1 passed (red on the base, B0). The page test (vitest, one file): 2 passed; OperationalExcellence.test.tsx:
  7 passed; tsc clean.
- The brief's neighbours and the readers of every file touched, by node id in the suite's order (255): the gateway's
  and orchestrator's tests, the streams (test_w1242_, test_w1253_), the outcomes and the operations routes, the fabric
  and the runs listing (test_w915_, test_w1734_), test_w847, the work budget's tests, test_w966, test_w967,
  test_w1143_no_document, test_w499, test_w1716_, test_w1746_ and test_w1769_. The first pass stopped at its
  90-minute limit after 229 (the machine was short of memory); the failures and the 26 it had not reached were run
  again.
  - Two were this round's, and are fixed in this commit:
    - test_w1716: the retention register's composition runs entry now names the two sites that write the store
      (_start_run_row, _finish_run_row), in the walk's order;
    - test_w1746: docs/PRIVACY_FACTS.json re-rendered (the files examined, 198 to 201, for the new files).
  - test_w1239, test_w1242 and test_w1507 failed in the long pass and passed when run again.
  - Six fail on a clean worktree at c0c0e0bf (this branch's base) too:
    - test_w749: scripts/release_caps_measure.py (W1755, M21's) is in no census bucket. For the cloud: M21's, so it
      is left to M21's wrap and not changed here;
    - test_w1205 and test_w1705: red on the base;
    - test_w1724, test_w1769 (KeptQuestions, PostingReversal and MyWeek have no INDEX entry) and test_w1795: the base
      reds named before.
- `scripts/readme_figures.py --check` ok; `scripts/literal_outcomes.py` ok; `python -m agentic_core.privacy_facts
  --check` ok.

## Files
- Touched:
  - agentic_core/ai/gateway.py (CRLF kept);
  - agentic_core/ai/native/orchestrator.py;
  - agentic_core/api/operational_excellence.py (CRLF kept);
  - agentic_core/api/resource_fabric.py (CRLF kept);
  - agentic_core/molecular/work_budget.py (the spend basis sentence only);
  - apps/workstation-superapp/src/pages/OperationalExcellence.tsx;
  - docs/LITERAL_OUTCOMES.json;
  - docs/RETENTION_REGISTER.json (the composition runs entry's sites);
  - docs/PRIVACY_FACTS.json (re-rendered).
- New:
  - integration_tests/test_lane_l_w1762.py;
  - apps/workstation-superapp/src/pages/OperationalExcellence.notfinished.test.tsx and its fixture;
  - scripts/round_tools/captures/w1762_capture.py and its INDEX.json entry;
  - this note.

## Reviews
Two: records first (a reviewer kills runs at five points and reads the store and the listing), then the AI fabric (the
re-raise kept on every path, the stream's last frame unchanged for a consumer that reads to the end). They are not held
in the lane; the cloud holds them at integration.
