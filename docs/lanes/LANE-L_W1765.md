# LANE-L W1765: the work budget's energy figure says whose figure it is everywhere it is read, and with the throttle on, admission and every reader read the platform's total until a second person runs work and then each run's own chain, as ruled (P2.41, P3.30)

Built in lane L (the Owner's local session) on branch `lane-l4`, after W1762 (5bb8be56), last of round L-M25. The
throttle (WORKSTATION_WORK_BUDGET) is set only inside the guard's own process, by monkeypatch; it is unset in the tree.
No switch is set in any file. Every person in the guard is made up. No birth or division is refused on any reading.
The ATP figure is printed nowhere. No gateway caller changed.

## The ruling built
OWNER RULING 2026-11-22 (S18.1, the recommendation accepted):
- every reading of the platform's total says it is the platform's figure;
- once the throttle is on, admission and the energy readers read the platform's total until a second person runs
  work, and then each run's own chain (platform, owner, VSB);
- the switch stays off (the Owner's).

## What it builds
1. WHOSE FIGURE (L1). The work budget names two scopes, said in one place:
   - SCOPE_PLATFORM, "the platform's total";
   - SCOPE_CHAIN, "this run's chain: platform, owner, entity".
   energy(), gate() and state() (the switch's report) each carry `scope` and `scope_said`, the server's sentence.
   - state()'s figures are always the platform's. It also says which scope admission reads now (`admission_reads`) and
     how many people it counted (`persons_measured`).
   - Every reader passes the scope through to what it serves:
     - the biobus context's metabolic block, so the organism status and the homeostasis answer carry it;
     - the biometrics status (app_mvp);
     - the economy board pack's organism posture (api/economy.py);
     - the capital fund's posture, and its energy caution names the scope when it reads the budget;
     - the organism status's homeostasis adjustment;
     - the economy cycle (`metabolic_energy_scope`, `metabolic_energy_scope_said`).
   - The six pages test_w902 lists, and the cockpit's latest cycle, draw the server's sentence beside the figure. None
     types it. The fabric's capacity tooltip no longer types "the platform's" before the work budget.
2. EACH RUN'S OWN CHAIN, AS RULED (L2, L3). With the throttle on, the people are counted from the budget's own records
   (the owners its spends were booked to this window; a run that named no owner counts no one).
   - While one person at most has run work, gate() and energy() read the platform's total and say so.
   - Once a second person has, each reads the run's own chain: the most-spent level of the platform, the run's owner
     and its entity. Each level's share is its own spend over the capacity _entity_view derives for it, so no run reads
     more room than a level above it has. The answer names the level that binds (`bound_by`).
   - gate() holds when a level of the run's chain is spent. Its reason names the level.
   - A run's owner is the one its reader names. Otherwise it is the signed-in person whose request it runs in (the
     identity W619 stamps on a run). A run that names neither has the platform level alone, and says so.
   - Admission (homeostasis.assess) takes `owner_id` and `vsb_id` and passes them to the gate. Its callers are not
     changed (several are M27's), so admission reads the signed-in person's chain and no entity level until a caller
     names one.
   - The economy cycle reads its own entity's chain (the cycle's owner and VSB), for both the reserve raise and the
     figure it reports.
   - An entity's figures say what reads them on each read (`_entity_gate_note`).
     - Off, the note is W743's, unchanged, so every fixture captured with the throttle off still reads as it did.
     - On with one person: still "reported, not enforced", and it says when that changes.
     - On with two: "enforced at admission".
     - The entity work-budget route (W1715) serves `enforced` and the note as computed on that read.
3. THROTTLE OFF (L1): nothing is admitted or refused differently, with one person or two. Only the scope sentence is
   added.
4. BIRTHS AND DIVISIONS (L4) read birth_reading(), which refuses nothing. With every level spent and the gate holding
   for every run, an establishment answers 200 and a division is refused only for what it was refused before.

## Rows it closes (by title; the cloud closes them at integration)
- (P2.41) "With the work budget on, every reader of its energy figure reads the platform's total, and neither the
  figure, the switch's report, six pages nor the cockpit say whose figure it is".
- (P3.30) "With the throttle on, admission and every reader of the energy figure keep reading the platform's total
  after a second person runs work, where the Owner ruled each run's own chain".

## Choices the brief left open, and how they are built
- "The least" on a chain is the most-spent share, not the least seconds of headroom. A lower level always has fewer
  seconds than its parent, so by seconds a fresh owner's share would bind before a nearly spent platform. That would
  show a run more room than the platform has. The gate holds on the same condition either way: a level with nothing
  left.
- The people are counted per window, because the budget's records are kept per window.
- With two people counted, a run that names no owner and runs in no signed-in request reads the platform level alone.
  This keeps the platform's total for the case where whose run it is cannot be known.

## Not in this round, for the cloud
- Admission's callers (the orchestrator's tree and cascade, deliverables, the fabric, the swarm) name no run's owner
  or entity to assess(). The gate reads the signed-in person's chain there, with no entity level. Naming the entity
  is a change to the callers, several of which M27 is wrapping. A row for M27 or after: "Admission's callers name no
  run's entity, so with a second person counted the gate reads the signed-in person's owner level and no entity
  level".
- The VSB Economy page's cycle line draws the cycle's scope sentence, but no vitest case drives it. The cockpit's
  cycle line is driven.

## The guard and the blinds
Guard: `integration_tests/test_lane_l_w1765.py::test_w1765_the_energy_figure_says_whose_it_is_and_admission_reads_each_runs_own_chain_once_a_second_person_runs_work`
(L1 to L4), with its own copy of the spine's `client` fixture. The work budget's store is the test's own, with a
stated capacity of 100 seconds.
The pages' half: one case in each page's rendered test.
- NativeAI.test, Introspection.test, OrganismDashboard.test, Deliverables.test, ResourceFabric.test, VSBEconomy.test
  and VSBCockpit.fee.test.
- Each mounts the page against its own captured answers, with the scope as the route answered it.
- That answer is in EnergyScope.fixture.json, captured by `scripts/round_tools/captures/w1765_capture.py` on a fresh
  store with the throttle off (INDEX.json entry written).
- A deliverable and a fabric simulation carry the homeostasis answer's organism block, so their cases use that
  route's.
First draft found WEAK (before any blind ran): L4's birth ran with the gate not holding, since the app's middleware
sets each request's signed-in person. A refusal planted on the gate would have passed. L4 now spends every level
first, so the gate holds for every run (B4).

Blinds (`blinds_w1765.py` in the session's scratchpad): each plants one fault, runs the guard (or one page test) on
a scratch store with the throttle unset, and restores every file's bytes. Every file's sha256 was checked equal
afterwards, and the guard was green once restored. The brief's four are B1, B2, B3 and B4. B0, B5 to B10 and V1 are
this round's own.

| Blind | What is planted | Guard |
|---|---|---|
| B0 | the work budget, biobus, homeostasis and metabolism as on W1762's commit (the base) | RED: energy() names no scope |
| B1 | the scope dropped from energy() (L1) | RED: energy() names no scope |
| B2 | the scope typed in a page (L1) | RED: the page types it |
| B3 | the total read after a second person (L3) | RED: the platform's total read where the chain is ruled |
| B4 | a division refused on the chain (L4) | RED: the division was refused on capacity |
| B5 | a reader (the biobus) drops whose figure it is (L1) | RED: a reader does not pass the scope through |
| B6 | admission does not pass the run's chain to the gate (L3) | RED: the spent entity's run was not held |
| B7 | the economy cycle reads the platform, not its entity's chain (L3) | RED: the cycle does not read its own chain |
| B8 | the signed-in person not read as the run's owner (L3) | RED: the signed-in person's chain not read |
| B9 | the chain read with the throttle off (L1) | RED: with the throttle off the figure read differently |
| B10 | the chain read while one person has run work (L2) | RED: one person's spent entity held |
| V1 | the Organism page types its scope sentence (vitest) | RED: the drawn sentence is not the server's |

## Tests run (one at a time, each on a scratch store)
- The guard: 1 passed (red on the base, B0).
- The pages' cases (vitest, one file at a time):
  - NativeAI.test 8 passed; Introspection.test 5; OrganismDashboard.test 5; Deliverables.test 9;
  - ResourceFabric.test 13; VSBEconomy.test 5; VSBCockpit.fee.test 2.
  - tsc clean.
- The brief's neighbours and the energy figure's readers, by node id in the suite's order (41), with both lane guards:
  - every spine test that reads the work budget, the energy figure or its basis, the entity note, the economy
    cycle's energy, the board pack's organism posture, a birth's capacity reading, or the homeostasis answer;
  - and test_w1143_no_document, test_w499, test_w900_, test_w901_, test_w902_, test_w839_ (the birth and division
    reading), test_w1209_, test_w1715_, test_w1716_, test_w1746_, test_w1769_, test_w966 and test_w967.
  - 41 passed, 2 failed. Both fail on this branch's base too (LANE-L_W1762.md): test_w1769 (KeptQuestions,
    PostingReversal and MyWeek have no INDEX entry; this round's fixture has one) and test_w1795.
  - The smaller set is the Owner's choice of pace for this round: the full suite runs at integration.
- `scripts/readme_figures.py --check` ok; `scripts/literal_outcomes.py` ok; `python -m agentic_core.privacy_facts
  --check` ok.

## Files
- Touched:
  - agentic_core/molecular/work_budget.py;
  - agentic_core/organism/biobus.py;
  - agentic_core/app_mvp.py;
  - agentic_core/api/organism_status.py;
  - agentic_core/api/capital_fund.py;
  - agentic_core/api/economy.py;
  - agentic_core/ai/native/homeostasis.py;
  - agentic_core/economy/metabolism.py;
  - agentic_core/api/vsb.py (CRLF kept);
  - the seven pages: developers/NativeAI.tsx, cognitive/Introspection.tsx, organism/OrganismDashboard.tsx,
    Deliverables.tsx, synthesis/ResourceFabric.tsx, enterprise/VSBEconomy.tsx, enterprise/VSBCockpit.tsx;
  - their seven rendered tests;
  - scripts/round_tools/captures/INDEX.json.
- New:
  - integration_tests/test_lane_l_w1765.py;
  - scripts/round_tools/captures/w1765_capture.py;
  - apps/workstation-superapp/src/pages/EnergyScope.fixture.json;
  - this note.

## Reviews
Two: records first (a reviewer reads every reader's scope with the throttle on and off, with one person and two), then
ordinary (the pages draw the server's words, pins moved on purpose). They are not held in the lane; the cloud holds
them at integration.
