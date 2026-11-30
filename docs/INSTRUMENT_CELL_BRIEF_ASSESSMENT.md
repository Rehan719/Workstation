# The "Biomimetic Digital Cell / Growing Tip" briefs — assessed against the tree

Received from the Owner 2026-10-09 (late): two versions of one external-LLM implementation brief, with the
instruction to review, verify and refute it as before, and to observe, record and act on any useful insight.
Measured against the working tree at W639 (parent 375c5ffb). Neither brief's author had read the repository;
the first says so, the second read the README only. This is the fifth external brief assessed
(see docs/OGE_HAIRMS_BRIEF_ASSESSMENT.md for the fourth).

## 1. What the briefs ask for, in one sentence

Given an objective, choose the smallest sufficient set of registered capabilities, run them through the
existing runner, verify the result against stated criteria, and try a declared alternative when one fails —
all inside the existing governance, with nothing reported that was not measured.

## 2. What is already built (so must not be built again)

| The brief asks for | What the tree has | Where |
|---|---|---|
| A registry of capabilities | 41 registered resources, each with id, class, capability tags, parameters, endpoint, usage areas | `agentic_core/api/resource_fabric.py` `_REGISTRY` |
| A composition preview before execution | `POST /compose/simulate` models a configuration, QMS-gates the plan and projects organism capacity | same file, `_simulate_configuration` |
| Execution through real engines | `POST /compositions/{cid}/run`; every real resource passes one choke point | `_run_real_resource` |
| Distinct outcomes, never "ran" for a read | `outcome`: produced, read, assessed, raised, no_calls_ran, specified — decided per run | `_resource_outcome` (W491) |
| "Not assessable" distinct from pass | tri-state `commit_ready` (None when the gate could not assess) | W449 / W475 |
| Run records and provenance | composition runs persisted and listed | `GET /compositions/runs` |
| Admission by resource pressure | `homeostasis.project()` on preview; homeostasis governs at run time | `agentic_core/ai/native/homeostasis.py` |
| Governance, Change Control, owner switches | exist and are never touched by a round | plan, rulings |
| Verification instruments stating their coverage | the fidelity audit refuses to render without coverage (W638) | `scripts/render_fidelity_ledger.py`, `audit_surface_census.py` |

Every named path in the second brief exists. `CLAUDE.md` does not (the brief says to read it).

## 3. What is absent — the real work

Measured, not inferred:

1. **Nothing maps an objective to resources.** `ComposeRequest` takes `resource_ids` from the caller. A person
   picks; the platform never proposes. This is the brief's core and it is true.
2. **A resource declares no contract.** Capabilities are free-text tags; parameters are type-name placeholders
   (`"str"`); there is no input/output shape, no prerequisite, no permission requirement, no cost.
3. **A resource declares no availability.** Whether it can run now (its engine importable, its store readable,
   the local model tier present) is discovered only by running it and reading `raised`.
4. **A composition is a list, not a graph.** No dependency or binding between stages beyond order.
5. **No acceptance criteria.** A run is QMS-gated as text; nothing states what the objective required and
   whether each requirement was met, unmet or not assessed.
6. **No alternative after a failure.** A resource that raises is recorded as raised; no code path in the
   fabric selects another in its place.
7. **No per-run budget** beyond a per-call timeout: no cap on stages, attempts or elapsed time.
8. **The verification scripts are not instruments in any registry.** 68 file names under `scripts/` look like
   audits, gates, scans or checks (a name count, not a classification); none declares what it covers in a
   common form, and W638's coverage rule applies to one of them.

## 4. Refuted, or refused

- **"Growing Tip" as the name.** The plan already uses "growing tip" for the plan's own active edge (the queue
  the round reads — P-item record, W-rounds). A second meaning would make a ruled term ambiguous. The Owner's
  own words for this work are "Instrument Cell"; that is the name.
- **The seven-organ model as architecture** (membrane, nucleus, cytoplasm, ribosomes, mitochondria, autophagy,
  cell division, mutation). The organism already has its own named systems, and the Owner ruled on 2026-10-09
  (evening) against adopting an external brief's vocabulary. The responsibilities are kept; the organ names
  are not. One exception is already in the tree and stays: immune, homeostasis, metabolic.
- **A new eight-state instrument lifecycle and a six-word truth vocabulary** (PASS, FAIL, REVIEW, NOT_ASSESSED,
  SKIPPED, ERROR). The tree has an outcome vocabulary decided from what happened (section 2). A parallel one
  is the "field's meaning belongs to its readers" defect in advance. What is missing is extended in place:
  an outcome for "not attempted — unavailable" and one for "not attempted — refused".
- **Three new architecture documents plus an ADR.** One assessment (this) and the plan item. The repo cut its
  docs from 49 to 14 for a reason.
- **A scalar cost function** (`execution_cost + latency_cost + complexity_cost + …`). No term is measured
  today. Selection is by explainable rule instead: covers the requirement, is available, fewest resources.
- **"Candidate instrument generation", "mutation", "selection", "cell division", self-promotion (briefs' Level
  B and C, phases 4–6).** Not scheduled. It is generated code entering the runtime, which is Change Control's
  subject and the Owner's decision, and nothing in sections 3.1–3.7 needs it.
- **"Reuse memory" as a new store.** Saved compositions already are the reusable record. What is missing is
  the re-check before reuse (availability now), which falls out of 3.3.
- **A new API family and a new page.** The fabric's routes and its page are extended.
- **"Learning" that tunes selection from past runs.** Refused for now: with a deterministic floor serving most
  output, run "success" is not a quality signal, and tuning on it would optimise for not raising.
- **Performance metrics** (selection precision, false-negative rate). There is no ground truth to measure
  them against; publishing them would be a number with no basis.

## 5. What the briefs get right, and is adopted

- The stated order of work: one read-only vertical slice first, expanded only after it is demonstrated.
- "An instrument is not available because it appears in a catalogue."
- "A model's recommendation is not an authorisation"; planning, preview and execution kept distinct.
- "Reuse the structure of a successful assembly, not its old result as proof."
- "Do not retry an unchanged failing plan"; bounded attempts with a recorded reason.
- "The absence of findings is meaningful only when coverage has been demonstrated" — already ruled (W638).
- Smallest sufficient set as the objective, not most resources. The fabric today rewards neither.
- Stop after the first slice for review before any adaptive behaviour is extended.

## 6. Insight acted on beyond the item itself

- **Availability may be a defect class the audits find one surface at a time** — a surface offering a
  capability that cannot run here. I have not counted how many v14 rows are of this kind; counting them is the
  first step of clause 1, and a declared, checked availability per resource would close the class at the
  registry instead of per page.
- **The verification scripts deserve the coverage rule W638 gave the audit.** Recorded as a follow-up, not as
  part of the item: each script that reports "ok" states what it examined.
- **The brief's lifecycle exposes a present gap:** a composition whose resource cannot run is still called
  `commit_ready` if its text passes. Recorded as a follow-up to measure.

## 7. The plan item (chartered next round)

**THE INSTRUMENT CELL — the fabric proposes, checks and adapts; a person still decides.** Built in the
resource fabric, on its registry, runner, store, routes and page. Clauses, in order, each driven red:

1. **Declared and checked availability.** Every registered resource declares what it needs to run and a check
   that reads it now; the registry and the page show available / unavailable with the reason / not checked.
   No resource is "available" by default.
2. **A declared contract.** What each resource needs as input and what it yields, in the registry's own shape;
   a registration that omits it is refused at import.
3. **Requirements from the objective, stated.** The caller's objective plus an explicit list of required
   capabilities and acceptance criteria — supplied by the person or proposed and shown for confirmation.
   Nothing is inferred silently; with no model served, the proposal says it is a tag match.
4. **A proposal, not a run.** `propose` returns the smallest available set covering the stated requirements,
   the rule that chose each resource, every requirement nothing covers, and what was excluded and why. It
   saves nothing and runs nothing.
5. **Verification against the stated criteria.** Each criterion ends met / unmet / not assessed, with the
   evidence it was read from; "not assessed" never counts as met.
6. **One bounded alternative.** When a resource raises or is unavailable at run time and a declared equivalent
   exists, it is tried once, recorded with the reason; otherwise the run says what is missing. A cap on
   attempts and stages is enforced before execution.
7. **The page shows all of it:** proposed versus executed, attempted / not attempted, criteria and evidence.

ACCEPT: an objective whose requirements one resource covers is proposed one resource; an unavailable resource
is never proposed and says why; an uncovered requirement is named, not papered over; a forced failure produces
exactly one recorded alternative attempt and then stops; no Owner switch, governance rule or generated code is
touched.

NOT IN THE ITEM (and why): generated instruments, promotion, tuning from history, a second registry, a second
runner, new documents, the organ vocabulary — section 4.

## 8. For the Owner

Nothing here needs a ruling to start; clauses 1–5 are read-only or preview-only. One decision will arise
before clause 6 ships: whether an automatic alternative attempt is acceptable without a person confirming it
each time (my recommendation: yes, once, for resources that only read or compose; never for one that writes).

## 9. Addendum (W640): three external "current-state reviews" of W639, assessed

Received from the Owner on 2026-10-09 after W639 was pushed: three regenerated reviews by an external model
that read PR #358 and the public README. Checked against the tree and the register, not taken on description.

**True, and already recorded.** The coverage figures (239 of 552 routes, 23 of 55 pages, six regions at the
cap, 46 unlisted); that v14 does not count toward the stopping rule; that the wrapper-as-request class
persists in untouched callers (the reason for W640's floor change); that the Stripe roll is done and the
real-money switch is off; that nothing was deleted in the quarantine; every register row the reviews name
(the parallel stall, the skipped beat, the text-scan guards, the facility lifecycle, the top-level `core/`
lead, the deferred constraints review) exists and is open, each on a plan item.

**True, and NOT stated plainly in the plan until now — acted on:**
1. **Ledger v14 measured the tree before W639's fixes.** The run record names 375c5ffb (W638). W639's four
   fixes, and everything in W640, have been through the suite and their own guards but through NO audit. The
   plan now says so beside the v14 record, and the next audit's record must name the commit it booted.
2. **The counts are in different units and nobody had written the mapping.** 60 finding records = 27 tier-1 +
   16 tier-2 + 9 tier-3 + 8 delivered. 49 register rows = 27 + 16 (one per tier-1 and tier-2 finding) + 6
   (the 9 tier-3 findings grouped one row per region, as ruled). Written into the plan.
3. **"Each stating its coverage" has no threshold.** The stopping rule requires a stated coverage and says
   nothing about how much. A zero run that exercised a tenth of the routes would satisfy its letter. This is
   the Owner's to define; registered as a decision with a recommendation.

**Refuted.**
- "v13: Tier-1 10, Tier-2 7" (first review's table). The retained v13 ledger's own table reads Tier-1 12.
- "Checks could not be confirmed green" — true when written; all five passed and PR #358 merged as 94b425ee.
- The reviews' 20-, 20- and 29-row "genuine gap" registers. Each row I checked restates a plan item or an
  open register row under a new id. Adopting them would create a second register beside docs/FOLLOWUPS.json;
  the three registers also disagree with each other on numbering. Not adopted.
- "Render configuration exists so the backend path is partly there": `render.yaml` exists; nothing in the tree
  records a deployment from it. Unchanged: no deployment is claimed.

**A recommendation I did not follow, and why.** All three reviews advise not starting the Instrument Cell
before the truth work. The Owner's instruction of the same evening is to complete it. The Owner's instruction
governs. The two are less opposed than the reviews assume: the first thing the cell's availability check
measured is a truth defect — registered resources the fabric cannot run (section 10).

## 10. What the first measurements found (W640)

Read from source before anything was built: 41 resources are registered; the fabric's real-resource handler
has a branch for 38; one more (the organisation cascade) is run by the composition runner itself. **Two —
`vsb_spawn` and `genesis_establish` — are registered, selectable and described as spawners, and composing
either adds a prompt stage and runs no engine.** That is the availability gap as a present fact rather than a
hypothesis, and it is what `GET /api/v1/resources/cell/availability` now reports.

## 11. Addendum (W640): the "Third Latent Cell / LGC-03" brief, assessed

Received from the Owner on 2026-10-10. Its author read the public README only and says so.

**The premise is refuted by the tree.** The brief specifies a THIRD Latent Cell, "independent of and
synergistic with" the first two. The words "Latent Cell", "LGC" and "latent growth" appear nowhere in the
repository — code, pages, plan, vision or ledgers; "latent" occurs in no file under `agentic_core` at all.
There is no first or second cell to be third to. The brief itself instructs that this be reported rather than
papered over; it is. The identity "LGC-03" and three-cell framing are not adopted.

**Most of it is the previous brief again.** Its sections on the instrument contract, the execution cycle,
just-right assembly, governed promotion, metabolism, verification, persistence, API and tests restate the
Growing Tip brief of 2026-10-09 almost clause for clause. That work is plan item P3.31 and is not duplicated.

**What is new: section 6, investigating a model's internal representations, in five levels.** Measured:

| Level | What it needs | What the tree has |
|---|---|---|
| 1 behavioural mapping | evaluation sets, a baseline, repeatable runs | a model lifecycle with an evaluate route (`POST /api/v1/native-ai/lifecycle/evaluate`) and recorded evaluations |
| 2 embedding analysis | an embedding backend | none: the archive index states "There is no embedding backend installed"; one older module embeds only when it can |
| 3 hidden activations | a model whose internals are readable | none: the local model tier is reached over Ollama's HTTP generate route, which returns text |
| 4 activation interventions | level 3, plus a way to write activations | none |
| 5 fine-tuning | a training pipeline, data, a compute budget | none; the machine has 7.7 GB of memory and torch is declared but not importable in the test runtime |

So levels 2 to 5 are not buildable on what is installed, and making them buildable is a dependency, a
download and a resource decision — the Owner's. Level 1 is buildable now on the existing evaluate route.

**Adopted.** The brief's own honesty rule — "it must not claim to have inspected its own hidden states … unless
an actual instrument demonstrably performs that operation" — and its evidence ladder (behaviour, embedding,
activation, correlation, causal). And its scientific standard for an evaluation (a stated hypothesis, a
baseline, held-out cases, a control, failed hypotheses kept): that is a bar the existing evaluate route can
be measured against, which nobody has done.

**Refused.** A new cell identity and lifecycle; the organ table (ruled 2026-10-09); a seven-word truth
vocabulary beside the fabric's outcomes; three new documents; the scalar cost function; candidate generation
and self-promotion — each for the reason given in section 4.

**The plan item (chartered W640): P3.32, model behaviour is mapped before anything is said about a model's
insides.** (1) Measure the evaluate route against the standard above and say what it does and does not
establish. (2) A behavioural baseline per served tier: a fixed, versioned case set, held-out cases, a control,
each result stored with the model and case-set version, and a failed case kept as a result. (3) Every surface
that describes a model says which evidence level its statement rests on, and none claims a level above 1.
BOUNDARY, not scheduled: levels 2 to 5, until the Owner rules on an embedding backend or a model with
readable internals.

## 12. Addendum (W652): an external "strategic audit prompt" and its five preliminary findings, assessed

Received from the Owner 2026-10-10. Its author says plainly that it read the PUBLIC repository and its
documents and neither cloned the tree nor ran anything. Each claim was checked against the tree at W651/W652.

| # | Claim | Checked against | Verdict |
|---|---|---|---|
| 1 | Ledger v14: 27 tier-1, 16 tier-2, 9 tier-3, 8 delivered of 60, measured at 375c5ffb, not the current tree | the ledger's header and tier table | TRUE, and correctly caveated |
| 2 | Rounds after that commit need a fresh audit; the stopping rule is two consecutive zero runs with stated coverage | the plan's rulings | TRUE and ALREADY RULED: the audit runs when the last tier-1 row closes. It closed in W651; W652 is that audit |
| 3 | PLAN NOW names P2.34 and FU-675 (callers that do not say which text the person wrote) | the register | TRUE WHEN READ, STALE NOW: FU-675 closed in W651 (98 calls say, 8 are named with reasons); P2.34 has no open row |
| 4a | The README's test baseline is of the W498 tree | README line 134 | TRUE. The line said so itself and gave its reason (a count is only true of a tree), but 405 at W498 beside a plan at W650 reads as neglect. RE-DATED in W652 to the W650 run |
| 4b | The plan contradicts itself on the Stripe key rotation | the plan and the vision | TRUE, AND WORSE THAN STATED: the vision carried the same "still owed" sentence. BOTH CORRECTED in W652. That the dead key remains in git history is still true and still stated |
| 5 | "80 of 96 entries done" is not a measure of the vision delivered | the plan's own PLAN NOW block | TRUE. The plan counts entries and rows and projects in rounds; it claims no percentage of the vision. Nothing to change, but the distinction is worth keeping in front of any reader |
| - | "39 of 41 registered resources executable" | the plan's P3.31 text | TRUE. CORRECTED W658: this row said the figure was "not found in that form" and was the reviewer's arithmetic. That was wrong. The plan's P3.31 record says "of 41 registered resources the fabric can run 39; two spawners add a prompt stage and run no engine" (see section 13, row 8) |

**What the review gets right that is worth holding onto.** A registered resource, a passing test and a 200 are
not a capability a person can use. That is the audit's own premise (reach, then truth), and the review
arrived at it from the documents alone.

**What it could not see.** It read documents, so it inherits their lag: it recommends as a next step work
that was already done or already ruled (the FU-675 census, the fresh audit, the screen-failed ship refusal).
It recommends an "audit before touching any code" pass with a ten-part report. The repository already has
that instrument: a twelve-agent, refuted, coverage-stating audit whose output is a ledger and register rows.
Running a second, differently-shaped audit beside it would produce a second source of truth, which the
review itself warns against.

**Its five strategic options (trust-first, finish the ledger, one end-to-end proof, depth and parity, launch
readiness).** The Owner's standing sequence is A then B: close reached-surface truth defects until the
stopping rule is met, then the invisible shortfalls. That stands. OPTION C IS THE USEFUL ADDITION: prove ONE
person's path end to end - challenge, accepted output, established entity, shipped and downloadable body,
honest operation - on a fresh store, as a single driven journey with every claim on the way checked. The
audit samples regions; nothing today drives one journey start to finish and reads every surface it passes.
RECORDED as a register row for the Owner's sequencing, not started.

**Acted on in W652:** the two "rotation still owed" sentences; the README's dated count; one register row
(the single end-to-end journey proof). **Not acted on:** a second audit format; any reordering of the plan.

## 13. Addendum (W658): three external "master prompts" (business strategy, founder action plan, living strategy, LGC-03), assessed

Received from the Owner 2026-10-10 with the instruction to verify them and add work to the plan. All three were
written from the PUBLIC repository's documents; none cloned the tree or ran anything, and each says its figures
are leads to re-verify. Each claim was checked against the tree at W657 (branch head a687f2ce plus the W657
working tree; `main` at bb91d3a3).

### 13.1 Status claims

| # | Claim | Checked against | Verdict |
|---|---|---|---|
| 1 | PLAN NOW names P2.35 next; its leading rows are FU-679, FU-635, FU-625, FU-680, FU-653 | the register | TRUE WHEN READ, STALE NOW: all five closed in W657 |
| 2 | 81 of 98 plan entries done; 75 open rows, 74 scheduled and one awaiting the Owner | the register | AS THE PLAN STOOD AT W654 (not re-derived here). At W657 the register holds 66 open rows (P2.37 23, P3.30 23, P5.1 9, the rest 11), one awaiting the Owner (FU-473, deferred) |
| 3 | Ledger v15: measured at ab829862 on the floor, 118 findings, tier-1 16, tier-2 27, tier-3 48, delivered 27; five of six regions at the cap; does not count toward the two zero runs | the ledger | TRUE, and correctly caveated. All 16 tier-1 rows have since closed (W655, W656) |
| 4 | One prompt says the plan records work through W652, another through W656 | each other | THEY DISAGREE; the tree is at W657. Neither is a defect of the tree: each read a different day |
| 5 | The README's test count is of the W650 tree | README | TRUE. The line dates itself. RE-DATED in W658 to the W657 run |
| 6 | The Living Plan's header says "last reconciled 2026-09-05 (W446)" over a body with far newer records | the file | TRUE. The header also gave a suite figure from W481. CORRECTED in W658: the header now says what it is a record of and where the current figures are |
| 7 | Older text says the Stripe rotation is still owed | the vision | TRUE, AND TWO SENTENCES SURVIVED W652: the vision's list of Owner-held switches still named the rotation, and its "deployment honesty" line still said rotation was required. BOTH CORRECTED in W658. W652 fixed two writers of this sentence and not the other two |
| 8 | "39 of 41 registered resources executable; two spawners add a prompt stage" | the plan's P3.31 record | TRUE, and MY W652 VERDICT IN SECTION 12 WAS WRONG. The plan says exactly this ("of 41 registered resources the fabric can run 39"). I had searched for the reviewer's wording and not for the figure. Section 12 is corrected |
| 9 | The vision names neither a "Latent Cell" nor a "growing tip" | the vision | TRUE (no occurrence of either, nor of "Instrument Cell"). They are plan items P3.31 and P3.32, chartered on the Owner's request, not canon |
| 10 | FU-710 (the action-plan sentence can say zero open objectives beside open ones, and carries no date), FU-716 (the twin routes are prompts with no provenance and no page), FU-473 (16 unchecked constraints, Owner-deferred) | the register | TRUE, all three open and slotted: FU-710 and FU-716 in P2.37, FU-473 with the Owner |
| 11 | Vercel retired 2026-10-07; Google Cloud planned and not built; `render.yaml` present; no native mobile app; no analytics or error monitoring | README, the tree | TRUE |
| 12 | `scripts/recovery_audit.py`, `docs/DEPLOYMENT.md` and the ledgers named exist | the tree | TRUE, every file named exists |
| 13 | A `CONSTITUTIONAL_OVERRIDE` mechanism may exist; explain it or say it does not | the tree | IT EXISTS AS UNREACHED CODE AND IS NOT A CONTROL. One class (`avatars/frontend/avatar_interface.py`) halts an avatar session when a message equals that word, and returns a "signature" that is the digest of a fixed string under a comment reading "mock signed receipt". Nothing constructs the class: no route, no page, no test. There is no Owner override an operator could use, and none should be documented as one. NOT ARCHIVED, AND MY RECOMMENDATION TO ARCHIVE IT WAS WRONG: I made it before reading the plan, which records this module as the HELD avatar path whose wiring the Owner deferred (held until a constitutional check produces a real verdict). Archiving it would have removed deferred work. What W658 changes is the false part only: the answer no longer calls a digest of a constant a signature. Found with it: the plan says the package "exports the orchestrator and not the interface"; it exports both |
| 14 | `inputs/` holds Business Model Canvas material | the folder | PARTLY. It holds a blank third-party canvas TEMPLATE (a PDF and two images of the same empty nine-box form). No Workstation canvas has ever been written; no `docs/business/` or `outputs/` exists |
| 15 | Candidate living-strategy routes: `GET /api/v1/business-plan/roadmap`, `GET /api/v1/plan`, `GET /api/v1/plan/followups` | the routers | TRUE, all three are served; the Board Pack is `POST` and `GET /api/v1/vsb/{id}/board-pack` |

### 13.2 What the prompts ask for, against what exists

**A fresh ten-part audit with a vision-to-reality matrix before any code.** Refused for the reason in section
12: the repository's audit is a twelve-agent, refuted, coverage-stating instrument whose output is the ledger
and register rows, and the Owner has ruled when it next runs (after the tier-2 work, pointed at what v15 did
not exercise). A second audit in a different shape would be a second source of truth.

**"Do not commit, push or merge", and "at most one code slice".** These are the prompts' own boundaries for
whoever runs them. They are not the Owner's: the Owner's standing ruling is that each round reaches `main`
by its own pull request once every check is green. The Owner-held switches the prompts list (external AI,
authentication, signup, real money, deploy, Postgres) are the same ones the plan already holds, and stay held.

**A seven-word truth vocabulary and a second outcome vocabulary for the cell.** Refused for the product (the
fabric's outcomes and the ledger's tiers already exist, section 4). ADOPTED FOR THE BUSINESS DOCUMENTS ONLY,
where nothing like it exists: every statement in them carries one of observed, owner-defined, inference,
hypothesis, deferred, owner decision.

**LGC-03, a third cell.** Assessed twice already (sections 1 to 8 and 11). Nothing new in these prompts beyond
those briefs; the identity is still not adopted; the work is P3.31 and P3.32. One sentence is worth keeping
in front of both items: a catalogue row is not an executable, and declared, available, executed and verified
are four different states.

**A living strategy system.** The prompts say to map what exists before building, and what exists is most of
it: the Chief-owned plan with its opening and layers, the Owner-edit route, the roadmap derived on read, the
Board Pack, the cadence, Change Control and the audit log. The defects they suspect are already rows from
ledger v15 (FU-705 the pack omits the Strategy the Owner wrote, FU-706 a directive re-filed as a duplicate
objective, FU-707, FU-708 a Chief prompted with every scope's instructions, FU-710, FU-711) and are the
prepared rounds after the two Owner rulings. No second planner, scheduler or ledger is built. What does NOT
exist and the prompts are right to name: real product telemetry. Nothing measures a person completing a task,
returning, or accepting an output; a "living" strategy that reads customer evidence has none to read. That
is stated in the KPI dictionary below as NOT MEASURED, not filled with a number.

**A business case for Workstation itself.** THIS IS THE NEW WORK. Nothing in the tree is a business model
canvas, a business plan for Workstation as a business, a founder's operating guide or a list of what is and
is not measured. Phase 5 rehearses commercialisation on virtual WST (one tenant end to end, a derived price,
support, handover, what is not for sale) and never says who the first customer is, what it costs to run, or
what would show the thesis wrong.

### 13.3 The plan item (chartered W658): P5.6

WORKSTATION'S OWN BUSINESS CASE, WRITTEN DOWN, EVERY STATEMENT LABELLED. Five documents under `docs/business/`:
the canvas (nine blocks), the business plan in the canon's order (executive summary, concept, vision, mission,
strategy, aims, objectives, roadmap), the founder's guide for a Windows machine, the evidence and KPI
dictionary, and the living-strategy map. The clauses and the bar are in the plan. Two rules carried from the
prompts because they are right: no figure without a source (an unmeasured metric says NOT MEASURED), and no
promise of a zero bill.

**Refused from the prompts' business content:** every inherited number (monthly prices, a return on
investment, assets under management, user and subscriber counts, a support-resolution rate), every named
partner with no agreement behind it, and every claim of certification or proof. They appear in the documents
only as rejected historical statements, if at all.

### 13.4 For the Owner

RULED by the Owner 2026-10-10, on the recommendations put with this assessment: (1) the first segment to test
is individuals and small organisations using the Domain Working tools (Law, Employment and Career, Education),
stated in the documents as a hypothesis with the test that would show it wrong; the Quran Education Platform
stays free and is not a paid segment. (2) The drafted plan is NOT entered into the product's own Chief-owned
plan as the Owner's words: it ships as a draft document, and the Owner enters what they agree with through the
plan's own edit page. (3) The Owner accepted my recommendation to archive the unreachable override handler;
that recommendation was withdrawn the same day (row 13): the module is the held avatar path and stays. (4) A retired entity stays on the
roster and still counts as registered under the simulation ruling; left as it is and stated, to be decided
when retirement is next worked on. STILL THE OWNER'S: the legal form of the business, which needs qualified
advice and is not decided by a document.

## 14. Addendum (W659): an external "initial strategic assessment" and three revisions of its audit prompt, assessed

Received from the Owner 2026-10-10 (evening). Its author read the public repository's documents through W657
and says plainly that nothing was cloned or run. It is the best-informed of the external reviews so far: it
read the dated rulings and it separates what a document says from what a tree does. Checked against the tree
at W658.

### 14.1 Claims

| # | Claim | Checked against | Verdict |
|---|---|---|---|
| 1 | The README's suite count is of the W650 tree while the plan records work through W657 | README | TRUE WHEN READ. Re-dated in W658 to the W657 run, and it will lag again by one round by construction: a count is of a tree |
| 2 | 81 of 98 plan entries done, 66 open rows, 655 done, 18 dropped | the register at W657 | TRUE, exactly |
| 3 | Ledger v15: 118 findings, 16 / 27 / 48 / 27, five of six regions at the cap, 253 of 559 routes and 24 of 55 pages exercised; a capped count is not a count of all defects | the ledger | TRUE, and the ledger says the same of itself |
| 4 | The README counts 556 API operations and the ledger's census 559 routes; reconcile, do not assume one is wrong | the two instruments | RECONCILED: they count different populations. The README counts method-and-path under `/api/` only; the census counts every route the app registers, less the framework's own. Both are computed, neither is typed. (557 at W657: one route was added.) |
| 5 | PLAN NOW names the tier-2 item P2.35 as next while the tier-1 item P2.36 is open; is that order or staleness? | the plan and the register | NEITHER ITEM HAS AN OPEN ROW. P2.36's sixteen rows closed in W655 and W656; P2.35's last two closed in W658. Both stay open because an item closes on its ACCEPT clause, and theirs is the re-run of the audit, which the Owner ruled runs after the tier-2 work and must be pointed at what v15 did not exercise. PLAN NOW lists items in id order and says of each "every row closed, which is not the same as the item being done" |
| 6 | Ledger rows to re-test: the Board Pack hash that did not cover the pack (R3.1), "2 of 2 owned models produced output" on the floor (R4.1), pillar percentages from mounted routes (R6.0), "every change is gated" beside direct levers (R3.0), entity status disagreeing between readers (R2.4, R2.5), quality attestations (R1.2), immune health with nothing observed (R6.2), a keyword screen reported as compliant (R6.4) | the register | ALL ARE TIER-1 ROWS OF LEDGER v15 AND ALL ARE CLOSED (W655, W656; the immune row in W658), each with a guard driven red. "Closed" here means the row's guard, not a re-audit: whether they stay closed is what the next audit run measures, and the review is right to say so |
| 7 | Rows to re-check: FU-708, FU-706, FU-715, FU-716, FU-718, FU-728, FU-730 | the register | FU-728 closed W658. The other six are open and are the prepared rounds (faith content, silent drops, Board and Chief) |
| 8 | The delivery prompt's header still says "v11, revision 2" and names an earlier model | the file | TRUE. The header records how the prompt was derived at W446 and points to a handover file that exists. It is a dated record, like the Living Plan header corrected in W658; left, and noted here |
| 9 | THE CANON HAS A STALE LIST: a "still with the Owner" paragraph names the lifecycle, the Products axis, the KPI gate, Mode 2, the Stripe key roll and the 162 entities as open | the vision, section 18 | TRUE, AND IT IS THE FIFTH SENTENCE ABOUT THE KEY ROLL. W652 corrected two, W658 two more and added a guard, and the guard could not see this one because it says "roll" and not "rotation". CORRECTED in W659: the list is kept as the W446 record it is and is followed by what became of each entry; the guard now reads both words. The plan's own "ordering" paragraph called the same three items "genuinely unbuilt"; it gains its status too |
| 10 | Every file the prompts name exists (`scripts/entity_coverage_scan.py`, `scripts/reach_audit.py`, the handover file) | the tree | TRUE |
| 11 | The rulings it lists as binding (apex simulation, immune five-minute rule, heartbeat levers audited, Developing means both, faith content on general routes, Pickthall, no direct push to main) | the plan's rulings blocks | TRUE, each as ruled |

### 14.2 Its recommendations, against what is already ruled

**"Establish one reproducible baseline before authorising more development."** The exact-commit discipline it
asks for exists: every ledger names the commit it booted, the suite count is dated with its tree, and CI runs
the whole suite on each round's own pull request before it merges. What it adds that is worth keeping: say of
each number WHICH tree it measured, in the sentence that states it. W658 did that for the Living Plan header;
row 8 above is the one place still not done.

**"Close tier-1 through the existing plan; two consecutive qualifying audits."** This is the Owner's stopping
rule of 2026-10-09, restated accurately. Nothing to change.

**"A report-only first phase; change nothing during the audit."** Its own boundary for whoever runs it. The
repository's audit already changes nothing while it measures; the rounds between audits are the Owner's
standing instruction.

**A second, differently-shaped audit.** Refused, as in sections 12 and 13: one instrument, one ledger.

### 14.3 Worth adopting, and where each goes

- **A common evidence contract for a deliverable or status:** what was requested, what ran, what served it,
  what was measured, what was not assessed, which gate decided, what was hashed, who owns the record. Most of
  these exist as separate fields added round by round (the silent-drops round adds "requested / ran / not
  run"). Nobody has checked ONE deliverable against all eight. REGISTERED as a tier-3 row: take the eight as a
  checklist against the three kinds of stored output (a deliverable, a composition run, a Board Pack) and
  record which each lacks.

  **Measured in W838 (FU-746), 2026-11-11.** One of each kind was produced and read field by field. Two gaps were
  found and closed in the same round: the run's quality-record hash and the pack's owner. The guard
  (test_w838) reads this table off real records, so a field that stops being written fails it.

  | Evidence | Deliverable | Composition run | Board Pack |
  |---|---|---|---|
  | requested | `type`, `brief` | `objective`, `composed` | `vsb_id`, `kind` (made on demand; nothing else is asked) |
  | ran | `versions` | `real_resources`, each with its `outcome` | `layers_present`, `layers_state` |
  | served by | `ai_provenance.served_by` | `served_by`, and each resource's own | `ai_provenance.served_by` |
  | measured | `quality_assurance.quality.bar_measured` | `duration_ms`, and each resource's | `quality_assurance.quality.bar_measured` |
  | not assessed | `quality_assurance.quality.qms_basis` | `needs_unmet_at_run`; what was composed and not attempted is read by `/cell/verify` | `layers_state` |
  | gate | `quality_assurance.quality.qms_gate_passed` | `qms_gate_passed` | `quality_assurance.quality.qms_gate_passed` |
  | hashed | `quality_assurance.quality.quality_record_hash` | `quality_record_hash` (added in W838) | `content_hash`, `dcs_hash` |
  | owner | `owner_id` | `owner_id` | `owner_id` (added in W838; the pack had named only the entity) |
- **"Forever" as bounded operational promises:** backup and restore, a protected shutdown, retirement that
  keeps obligations. Belongs in the founder's guide (P5.6) and the deployment pre-flight (P4.5), stated as what
  is and is not built. Carried into both; no new item.
- **A causal chain per biomimetic claim** (stimulus, measurement, decision, action, recorded outcome,
  feedback), with a missing link making the loop partial. The immune work in W658 is exactly this for one
  layer. Carried as a way of reading the next audit's region 6, not a new item.
- **Customer satisfaction with consent and provenance.** No telemetry exists; stated as NOT MEASURED in the
  P5.6 dictionary, which is where what would measure it is written down.

### 14.4 For the Owner

Nothing new to rule. One thing to know: rows 5 and 6 mean the plan now has NO open tier-1 row and the older
tier-2 item has none either; what stands between the plan and the next audit is the 21 open tier-2 rows of ledger
v15, of which the prepared rounds cover the first batches.

## 15. Addendum (W660): a regenerated "Biomimetic Minimisation Engine" specification and integration prompt, assessed

Received from the Owner 2026-10-10 (late). It replaces an earlier greenfield proposal (eight new modules, six
frameworks, fixed thresholds) with a brief that starts from what this repository already records. Its author
read the public documents and ran nothing. Checked against the tree at W659, and this time one thing was RUN:
the status route itself.

| # | Claim | Checked against | Verdict |
|---|---|---|---|
| 1 | P3.17 is recorded DONE at W553 and must not be reopened | the plan | TRUE |
| 2 | The status route, the objective with five weighted terms, the transport router, one thermodynamic ledger and the archived bridge and diffusion sources are where it says | the tree | TRUE, every path |
| 3 | The follow-ups to re-read (FU-233, FU-235, FU-236, FU-329) may no longer be open | the register | ALL FOUR ARE CLOSED (W547, W548), as is FU-234 (invented bit counts, W546) |
| 4 | The objective withholds J when any weighted term is unassessable, and no missing term defaults to zero | the route, driven | TRUE. Driven on the floor: 0 of 5 terms assessable, J not reported, each term naming its missing producer |
| 5 | In the earlier measurement only the entropy-export term had a producer | the route, driven | AS MEASURED NOW: none is assessable with no metrics supplied; entropy export is the one a caller could supply, and its basis says so |
| 6 | The transport solver (POT) was recorded unavailable, and honest unavailability is the right answer | the route, driven | THE BRIEF COULD NOT SEE THIS, AND MEASURING IT FOUND A DEFECT. On this machine the solver IS installed (it is in pyproject and not in requirements.txt - an open row). The response then said two things: the router answered "importable", and the transport TERM beside it said the solver "is not installed". One sentence was computed and one was typed in W548. FIXED in W660: the term asks the router; with the solver present it is still not assessed, and says what is missing (two marginals and a cost matrix). Guarded in both states |
| 7 | The ledger reports a theoretical floor, not energy drawn; the hardware factor is declared, not measured; a payload size is not a count of bits erased | the ledger and its callers | TRUE in the tree since W546: the output is named a floor, the factor says it is declared, and each caller's basis says its count is a payload size. ONE SENTENCE TIGHTENED in W660: the ledger's own basis read "the minimum to erase N bits", which read alone says N bits were erased; it now says what erasing that many would cost and that the count is the caller's |
| 8 | A top-level `core/` package sits beside the "no parallel source tree" rule and nothing should move until that is resolved | the register | TRUE; it is an open lead (a row on the commercial-rehearsal item), and nothing was moved |
| 9 | `torchsde` was recorded as not installed | this machine and requirements.txt | TRUE HERE, and requirements.txt DOES list it: the mirror image of the transport solver. What the status route reports depends on the deployment, which is the reason its sentences must be computed |

**Refused, as the brief itself refuses:** a new minimisation tree, a second meter, a second registry or page;
six frameworks built to fill a table; thresholds, fidelity percentages and confidence figures with no
instrument; wiring the engine into capital allocation, consultation, the avatar or the heartbeat with no
measured use case; installing a solver to make a term turn green.

**Its scientific corrections to the earlier proposal** (the Gaussian divergence written the wrong way round,
a bridge "likelihood" that is not one, a consensus simulation that never passes its own callbacks, Murray's
law applied to software) are about code that was never in this tree. They are right, and they are the
reason none of that code should arrive.

**Outcome.** The brief's own second exit condition holds: no open row asks for minimisation work, P3.17 stays
closed, and nothing is built. What changed is two sentences, both found because the route was driven rather
than read.

## 16. Addendum (W660): revision 3 of the external strategic assessment and its prompt, assessed

Received from the Owner 2026-10-10 (late). It was regenerated from sections 13 and 14 of this document, and
says so. It now restates this repository's own position rather than proposing a second one.

| # | Claim | Verdict |
|---|---|---|
| 1 | One audit instrument; no second audit, ledger, planner or register | AGREED; it is the position of sections 12 to 14 |
| 2 | The Instrument Cell is P3.31, inside the existing fabric; 39 of 41 resources run, and the two spawners (`vsb_spawn`, `genesis_establish`) add a prompt stage and run no engine | TRUE, both ids as named. Still open on P3.31, as its record says |
| 3 | One automatic alternative for a resource that reads or composes, never for one that writes | TRUE, as ruled 2026-10-10 |
| 4 | P3.32: behaviour first; the evaluate route gained a named, versioned probe set and a control; held-out probes are unbuilt; levels 2 to 5 are not scheduled | TRUE, as the plan records it |
| 5 | The single end-to-end journey is recorded for sequencing and not started | TRUE. It is also what the commercial phase's first item already asks (one tenant, concept to commercial output, measured) |
| 6 | P5.6 is five documents; the six labels are for business documents only; the first segment is a hypothesis; the Quran Education Platform stays free; the draft is not entered as the Owner's words | TRUE, each as ruled |
| 7 | The public README and `main` may be behind the working tree | OUT OF DATE WHEN READ HERE: `main` holds W658 and the README is dated to the W658 run |
| 8 | The key rotation is done; history still holds the old key; do not rewrite public history | TRUE, and nothing is rewritten |

**What it adds.** A list of what a release depends on that is not yet a row anywhere: backup and restore of
the file stores, error and usage telemetry, the handling of data about children in the Quran Education
Platform, accessibility, and who answers when something is wrong. The last is the commercial phase's support
item. The others belong in the founder's guide's launch gates (P5.6, clause 3), each stated as built,
measured or absent; carried there, not registered separately, because that clause already owns "the launch
gates in order".

**Nothing here changes the order of work.**

## 17. Addendum (W666): four revisions of an external "whole commercialisation master prompt", assessed

**What was received (Owner, 2026-10-11).** Four files, each a prompt addressed to this model: revision 4
("repository tailored"), revision 5 ("deep research optimised"), revision 6 ("whole vision integrated"), all
dated 2026-10-10, and a shorter regeneration dated 2026-10-11. The covering note describes the last as
building on "the previous Claude prompt" and a "Founder Playbook". They ask for one thing in two directions:
commercialise Workstation as a business, and use Workstation to deliver a customer's solution from challenge
to handover.

**How they were read.** The 2026-10-11 file was read whole. Revisions 4 to 6 were searched for every
statement that can be checked against this tree or an official source (paths, plan and row ids, round ids,
counts, money figures) and each was checked. These prompts make few such statements, and say so of
themselves: they tell their reader to re-derive everything. That is to their credit, and it means most of
their content is instruction, not claim.

### 17.1 What was checked

| # | Statement | Where | Finding |
|---|---|---|---|
| 1 | P5.6 charters five documents under `docs/business/`, with the first segment, the free Quran Education Platform, the labels and the "not the Owner's words" rule | all four | **TRUE** of the plan. The five documents are drafted and not yet landed: `docs/business/` does not exist at this commit |
| 2 | P5.6's register rows "have historically included FU-740 to FU-744" | r4 | **TRUE**, and all five are still open |
| 3 | "`PLAN NOW` pointing to P2.35 ... five P5.6 follow-ups still open" | r6, as a dated observation | **STALE, as it warns.** P2.35 closed in W665; the open truth items are P2.38 and P2.39 |
| 4 | The paraphrases of P5.1 to P5.5 | r6 | **ACCURATE** against the plan's own text, item by item |
| 5 | The quality bar: four criteria measured by a gate, seven attested by a journey, five established by nothing | r6, as a W654 lead | **TRUE** of the vision's section 10 as it stands |
| 6 | A repository-level `CLAUDE.md` | r4, r5, r6, each "if present" | **ABSENT.** There is none; the working rules are in the delivery plan |
| 7 | A companion `WORKSTATION_IDBO_FOUNDER_COMMERCIALISATION_PLAYBOOK_2026-10-10.md` | 2026-10-11, "if present" | **NOT RECEIVED.** No file of that name was supplied; nothing here relies on it |
| 8 | Companies House online incorporation 100 pounds; online confirmation statement 50; online incorporation of a community interest company 115 | r4 | **CONFIRMED** on the Companies House fees page, read 2026-10-11 (page last updated 25 September 2026) |
| 9 | A standard online trade mark application 205 pounds for one class, 60 for each further class | r4 | **PARTLY CONFIRMED.** The government's page read 2026-10-11 says registration "costs at least" 205 pounds; the per-class figure was not on the page read and is NOT CHECKED |
| 10 | The VAT registration threshold is 90,000 pounds of taxable turnover | r4 | **CONFIRMED**, read 2026-10-11 |
| 11 | Corporation Tax: 19% on profits of 50,000 pounds or less, 25% above 250,000, marginal relief between | r4 | **CONFIRMED**, read 2026-10-11 |
| 12 | IN4 Group exists and runs founder and skills programmes | 2026-10-11 | **EXISTS, programmes NOT CHECKED.** Press coverage places it at MediaCity, Salford, with skills and start-up programmes; its own site and what it currently offers were not read. No relationship beyond the Owner's attendance is to be implied |
| 13 | Five candidate names (IDBO Works, IDBO Foundry, VSB Foundry, PurposeWeave, IDBO Systems) | 2026-10-11, as unverified | **NOT CHECKED**, as the prompt labels them. No register, trade mark or domain search has been run |

### 17.2 What is sound, and already the rule here

Authority order (the Owner's vision and rulings, then the plan, then code and evidence, then documents, then
external suggestions); one plan and one register, no second roadmap or ledger; four states kept apart
(declared, available, executed, verified); no invented traction; the Quran Education Platform free; legal
form, spend, filings, publication, sign-up, external models, real money and deployment all the Owner's.
Each of these is already a ruling or a clause of the plan. Nothing in the four files contradicts a ruling.

### 17.3 What is declined, and why

| Asked | Decision |
|---|---|
| "Do not edit files until ... shown the Owner a concise baseline and proposed scope" | **Not adopted as a gate.** It is the prompt's own procedure, not the Owner's; the Owner's standing instruction is to decide and build, and the baseline is what every round already records |
| An "evidence contract" of eight fields on every stored output | **Not added as a second vocabulary.** The product already carries what served an output, what was measured and what was not assessed; the audit checks that they travel with it |
| A pipeline tracker for prospects | **Not built.** There are no prospects. A format is proposed in the workpack and nothing is stored about a person until the Owner decides how |
| Sending outreach, checking names with paid tools, contacting IN4 Group | **Drafts only.** Each is an external act and the Owner's to take |

### 17.4 What it adds that the plan did not have

P5.6 covers the business's description. These prompts ask for the working papers of a first sale, which P5.6
does not: a comparison of candidate first offers, the interview pack, a cost model that separates quotes from
assumptions, a name screen, draft marketing, a route to partners and support, a formation workpack, and a
scope for outside help. They are chartered as **P5.7**, every document a draft, nothing sent or filed.

One finding from doing the check: P5.1 (one tenant from concept to commercial output, measured) is the item
these prompts most depend on. A first offer cannot be chosen on evidence until one journey has been driven
and read back, and ledger v16 found the establish route seals whatever evidence its caller posts. The order
is therefore P2.38, then P5.1, then the offer comparison of P5.7.

## 18. Addendum (W670): an external "final converged master prompt" (Appraisal, Instrument, LGC-03, engines, Horizon, VSB, strategy), assessed

**What was received (Owner, 2026-10-11).** One file, a prompt addressed to this model, 801 lines, described by
its covering note as the final regeneration of the earlier prompts. It asks for one architecture joining an
appraisal nucleus, the Instrument Cell, a third cell ("LGC-03"), the cognitive, MJM and BME engines, Horizon,
the entity layer and the business strategy, delivered in eight phases.

**How it was read.** Its sections 2 and 3 (the repository account and the architecture) were read whole; the
rest was searched for statements that can be checked against this tree. Like its predecessors it tells its
reader to re-derive everything, and most of it is instruction rather than claim.

### 18.1 What was checked

| # | Statement | Finding |
|---|---|---|
| 1 | The README states 695 integration tests passing and 15 skipped on the W668 tree | **TRUE** of the README at the W669 commit |
| 2 | The plan's generated block shows P2.37 next, 83 of 102 items done and 86 open follow-ups | **TRUE** of the plan on main at the W669 commit; all three move with every round |
| 3 | The W640 assessment refuted that a "third Latent Cell" had two predecessors, did not adopt the name "LGC-03" or the organ vocabulary, and found the proposal duplicated plan item P3.31 | **TRUE.** Section 11 of this document says exactly that |
| 4 | The fabric registry holds 41 resources of which 39 can be run; two spawners run no engine | **TRUE** as re-read on 2026-10-11: 41 registrations, 38 with a handler branch and one owned by the runner, two with none |
| 5 | An Owner-ratified inventory of 23 engines in five tiers (six foundational, three meta, three auxiliary, three MJM, eight BME) | **TRUE** (Owner ruling 2026-09-30; `docs/COGNITIVE_ENGINE_ARCHITECTURE.md`) |
| 6 | The BME's functional composes five terms | **TRUE as a declaration.** `agentic_core/biomimicry/minimisation/core/omega_functional.py` names the terms and, for each, what produces it; more than one has no producer, and the module says so |
| 7 | `docs/WORKSTATION_IDBO_UNDERSTANDING.md` and an `inputs/` folder with a canvas template exist | **TRUE** |
| 8 | "The Owner's present instruction deliberately reopens the concept of a distinct third Cell" | **NOT ESTABLISHED BY THIS DOCUMENT.** This is the prompt's statement about the Owner. The Owner's recorded ruling of 2026-10-10 is: Latent Cell level 1 only, the Instrument Cell is P3.31, the model-evaluation work is P3.32. A document cannot reopen a ruling; the question was put to the Owner, who ruled the same day (18.3) |
| 9 | Ten "current public findings" to reproduce or refute | **ALL ARE ROWS ALREADY.** Each is a finding of ledger v15 or v16 and rides P2.39 or P3.30; W670 closes the tier-2 ones among them (the genome stage's stripped qualifiers, the engine-backed label, the edition and riwayah fields) |

### 18.2 What is sound, and already the rule here

One plan and one register; no second registry, runner, result vocabulary or audit; the Instrument Cell's seven
clauses kept as they are; P3.32 kept separate and at the level of behaviour; a check that never ran cannot
pass; an engine that returns a constant is not doing its named work; no parity claim across the 96 realm,
domain and product combinations without measured tasks. Each is a ruling or a clause already in force.

### 18.3 The one thing it adds, and the Owner's ruling on it

Stripped of the cell vocabulary, the prompt's "unique responsibility" for LGC-03 is this: an approved objective
and an Instrument Cell proposal are held together as a **versioned, inspectable assembly specification** that
can be replayed, and whose run is linked back to the proposal it came from. Reading P3.31 against the tree
found the same gap from the other side: a proposal is not saved, so "proposed versus executed" cannot be
linked. That is a bounded addition to P3.31 and needs no third cell, no new name and no new runner.

Whether to go further - a separately named cell with its own lifecycle - was put to the Owner, who RULED on
2026-10-11: no third cell; the saved, versioned proposal is built inside P3.31. The prompt itself allows that
outcome: if the Instrument Cell can meet the requirement "the ADR must say so and propose ... no additional
runtime module".

### 18.4 What is declined

| Asked | Decision |
|---|---|
| An architecture decision record before any source change | **Not adopted as a gate.** This section is the record; the plan and the register carry the decision |
| A reconnaissance report and a "required first response" before editing | **Not adopted.** It is the prompt's procedure; every round already records its baseline |
| Levels 2 and 3 of the cell (candidate generation, governed promotion) | **Not scheduled.** Deferred in section 11 and by the Owner's ruling; nothing here changes that |
| A second set of business deliverables | **Not duplicated.** They are plan items P5.6 and P5.7 |

### 18.5 The path it is right to ask for

The prompt's first milestone is one real path: an appraisal resting on evidence, an authorised execution, a
verification, and the result returned to the next appraisal. Nothing in the suite drives that path end to end,
and the ledger's finding that the organisational cascade's appraisals "develop nothing" is the same absence
seen from a page. It is registered as a row: drive the path with a guard and name the step where it stops.

## 19. Addendum (W672): two revisions of an external "canonical biomimetic OGE/HAIRMS master prompt", assessed

**What was received (Owner, 2026-10-11).** Two files, each a prompt addressed to this model: "v6" (1,413 lines)
and "v7 converged final" (1,524 lines), both dated 2026-10-11. They ask for the functions of the "OGE / HAIRMS"
blueprint assessed in `docs/OGE_HAIRMS_BRIEF_ASSESSMENT.md` on 2026-10-09 to be delivered through the existing
architecture, led by authentication and entity isolation, an "execution contract" and one end-to-end slice.

**How they were read.** v7 was read whole. v6 was compared with it line by line: it differs in eight lines and
is otherwise v7 without Appendices L to O (a "Clownfish" separation of duties, per-engine contracts for the six
foundational engines, "Needs-Wants-Desires", and a crosswalk) and without one sentence of plan figures. Every
statement that can be checked against this tree, the plan on main (`d4ecfdb2`, the W670 merge) or an official
page was checked: 79 in all, listed in the round's notes. The blueprint itself was not supplied with these
files, so what they say the blueprint contains is not checked here. Both prompts label most figures as dated
leads to re-measure, and most of their text is instruction, not claim.

### 19.1 What was checked

| # | Statement | Finding |
|---|---|---|
| 1 | The README reports W670 with 700 integration tests passing and 15 skipped | **TRUE** of the README on main (line 134) |
| 2 | The plan's queue begins P2.37, then P2.38, P2.39, P3.30, P3.31 with 4 of 6 rows, P3.32 with 0 of 1 | **TRUE** of the generated block on main; it moves with every round |
| 3 | FU-814 is the gap joining appraisal, Change Control, applied action, verification and the next appraisal | **TRUE**, open on P3.30, and already scripted as a guarded path |
| 4 | The latest recorded ruling declined a third cell and kept the saved, versioned proposal inside P3.31 | **TRUE** (Owner ruling 2026-10-11; section 18.3; row FU-813) |
| 5 | The 2026-10-09 assessment found the blueprint's paths absent, six named technologies a name list, a constant-success executor, no Nemoclaw runtime, a naive grep gate of 1,173 lines | **TRUE** of that document, each as the prompts report it |
| 6 | The blueprint's ten package paths, the `sovereignctl` command and its two branch names are "not presumed" | **ABSENT, still.** Nine paths are not directories and one holds no tracked file; the command appears in no code; neither branch exists |
| 7 | "The current P3.30 records should establish whether [the constant-success executor] is fixed" | **STALE.** It was archived (`_archive/agentic_core/products/signature_suite/`) and its branch removed from `governance/uci_interceptor.py` |
| 8 | "If MultiSigCouncil ... exists but is unreachable"; the crosswalk lists it as an owner to inspect | **STALE.** Archived on the Owner's ruling of 2026-10-09 (evening); the Board's ratification is the control |
| 9 | Heartbeat, genome, organism status, Sovereign Evolution, Board and Change Control routes are "retest targets" for missing protection | **STALE for those named.** That is plan item P2.6's own list, closed in W505: each router is mounted behind an admin or authenticated dependency (`app_mvp.py:357-483`) and a guard reads the mounted dependency. Not closed for the business plan: see 19.4 |
| 10 | "Read the current data-classification and barred-data rules" | **ABSENT.** No live file carries a data class; it is row FU-610 on P4.3, as the same prompts say elsewhere |
| 11 | A change-class vocabulary C0 to C5; a model tier arrangement 0 to 5 | **ABSENT.** Change Control has LOW, MEDIUM, HIGH, CRITICAL; the tier router declares five tiers and external models are a switch, not a tier |
| 12 | The crosswalk's "current policy middleware" as the owner of constitutional checks | **FALSE.** There is no app-wide gate; `app_mvp.py` says so on every response and gates are applied route by route |
| 13 | Federation interfaces "if operational" | **ABSENT.** No federation package; the validators record that no federation runs |
| 14 | AlphaFold, Ginkgo, Cosmos or Omniverse, holographic systems | **ABSENT** from live code (one comment in `products/`); archived files only |
| 15 | An "OAM-QKD software surrogate"; Mammouth | **NAMES ONLY.** A declared constraint names an enforcer, "OAM_QKDSurrogate validation", that does not exist, and the validator says it measures nothing; Mammouth is a word in one docstring |
| 16 | "A narrative scenario is not a world simulator" | **A FINDING IN THE TREE.** `agentic_core/simverse/causal_simulator.py` is live and called: it returns `fidelity = 0.924` and `backdoor_criterion_verified: True` as constants and writes an event; the avatar effector's "causal" gate is built on it and can refuse only on an exception (19.4) |
| 17 | "Preserve the authentication and roles already implemented" | **EXISTS, narrower than asked.** One user store, three role strings of which only `admin` is ever read, owner scoping by username, switches off by default. No delegation, no service principal, no per-entity grant. An API key is issued and nothing accepts it |
| 18 | 23 engines in five tiers, three MJM engines, `MJMOrchestratorV4`; the six foundational names | **TRUE** (Owner ruling 2026-09-30; `cognitive/registry.py`) |
| 19 | A contract per engine (function, evidence, prohibited inference) | **NOT IN THE TREE in that form.** `docs/COGNITIVE_ENGINE_ARCHITECTURE.md` section 4 states eight invariants that bind every engine alike; the six engines share one response shape |
| 20 | "Clownfish Protocol"; "Needs-Wants-Desires" | **ABSENT** from live code and from the vision; both were in the brief assessed on 2026-10-09 |
| 21 | NIST AI RMF 1.0 has four functions (Govern, Map, Measure, Manage), is voluntary, and is being revised | **CONFIRMED** on the NIST page read 2026-10-11 |
| 22 | "The supplied blueprint is now part of the intended functional destination"; "this prompt adopts those requirements as the target design vocabulary"; "the latest target specification supplied to you" | **NOT ESTABLISHED BY THE DOCUMENT, and contrary to a ruling.** The Owner ruled on 2026-10-09 (evening) that the OGE and HAIRMS vocabulary is not adopted |
| 23 | Real-person records kept as "a future capability vision" in tiers H0 to H3 | **NOT ESTABLISHED BY THE DOCUMENT; the Owner was asked.** The ruling of 2026-10-09 (evening) was no registry of real people. Asked on 2026-10-11, the Owner AMENDED it: the capabilities are wanted inside Workstation, for its entities (19.5) |

### 19.2 What is sound, and already the rule here

One vision, one plan, one register, one runner, one result vocabulary; no package skeletons, no branch named by
a document, no second scheduler; a class, route or count is not a capability; a check that did not run cannot
pass; a threshold with no instrument is not a gate; no number on a person's faith, sincerity or worth; sacred
text never generated; external models, sign-up, real money and deployment the Owner's switches; the facility
lifecycle (FU-609), the data class on an external call (FU-610) and the read-only resource inventory (FU-618,
built W639) routed where the earlier assessment put them. Each is a ruling or a clause already in force, and the
prompts mostly say so themselves.

### 19.3 What is declined, and why

| Asked | Decision |
|---|---|
| OGE and HAIRMS as "target design vocabulary", with an appendix mapping every blueprint name | **Declined.** Owner ruling 2026-10-09 (evening): the vocabulary is not adopted. The crosswalk is used once, here, as a check list |
| Real-person engagement, HR and payroll tiers kept in the target model | **Not taken from the document; chartered on the Owner's own ruling.** The Owner ruled on 2026-10-11 that staff records, payroll and wellbeing are wanted within Workstation. It is chartered as its own plan item, in this platform's words and under its rulings, not as the brief's tiers |
| "Needs-Wants-Desires": contentment, rest, play and focus features | **Not scheduled.** Assessed on 2026-10-09 (section 6) in its monitoring form and refused; the opt-in form names no user who has asked for it |
| "Clownfish" executor, editor and watcher roles | **No new roles.** The existing separation is proposer and admin decider with the Board's ratification (ruling 2026-09-14). The one question it raised is ruled in 19.5 |
| An "execution contract" of twelve concerns and eleven tests on every action | **Not added as a schema.** The saved specification (FU-813), the driven path (FU-814) and the P5.1 journey are scripted and cover the proposal, run, verification and readback links; delegation and expiry have nothing to bind to while there is one principal |
| With authentication enabled, tests of delegates, reviewers, service jobs and agents | **Not buildable as asked.** None of those principals exists. What can be read today is in 19.4, and authentication is the Owner's switch (P4.1) |
| A baseline report, a route matrix and a trace record before any edit | **Not adopted as a gate.** It is the prompt's procedure; every round records its baseline |
| Core-technology adapters, facility provisioning, a CLI | **Declined**, as on 2026-10-09; nothing here can run them and the prompts do not insist |

### 19.4 What it adds

The prompts are right that authentication is the part least proven, and reading for them found things the
audits do not reach, because every audit runs with authentication off. All but the last are **findings from
reading, to be driven before they are relied on**; all sit behind the Owner's switch, so they are pre-flight
work for P4.1, which today carries no rows.

1. Four business-plan routes that write (`/objective`, its `/review` and `/orchestrate`, `/generate`) and three
   that read declare no user at all and the router is mounted with none, although P2.6 lists "owner scoping on
   business-plan". The sibling `/set` stamps the caller; these do not ask who is calling.
2. No instrument counts this. A read of the 84 mounted routers found 547 routes, of which 153 that write and
   146 that read name no user in their signature or their mount. Many are public by design; nothing says which.
3. An API key is generated and stored hashed (`auth/core.py:417`) and no code path verifies one; the module
   says keys "are also accepted as Bearer tokens". The role `viewer` can be assigned and nothing reads it.
4. The heartbeat calls the entity's evolve and re-ship handlers with `user=None`, which the ownership check
   treats as allowed whether or not authentication is on. The only record of who acted is a trigger string.
5. The causal simulator of row 16: a constant presented as a verification, on the held avatar path (P3.30).

### 19.5 What the Owner ruled (2026-10-11)

The questions this reading raised were put to the Owner, who ruled the same day:

1. The vocabulary of the brief is not adopted (the 2026-10-09 ruling stands).
2. The authentication findings of 19.4 are fixed in ONE authentication-readiness round, after P5 and before the
   final audit, chartered under P4.1. No round turns the switch on.
3. The heartbeat acts on an entity only where that entity has opted in, and under a named service identity
   once authentication is on.
4. For a high or critical change the person deciding must differ from the person submitting, once more than
   one administrator exists. Whether they were the same is recorded on every decision from this round.
5. API keys and a read-only role are wanted: both are made to work in the readiness round. Until then the
   product says that a key is not yet accepted.
6. No written contract per engine: the eight shared invariants bind each.
7. **The 2026-10-09 ruling against a registry of real people is amended.** Staff records, payroll and
   wellbeing are wanted "within and for" Workstation and its entities. Chartered as its own plan item. What it
   may hold before authentication is on, and the form wellbeing may take under ruling A.9.5, are stated in the
   item and are still the Owner's to confirm.

**Built in the round that landed this section (W672):** every decision on a change records whether its decider
was also its submitter, stated only when both names were checked; an issued API key and the module that issues
it say a key is not yet accepted; the causal simulator returns no typed fidelity and no typed verdict, and the
string the effector records is headed as not assessed. The rest of 19.4 is filed as rows on the fourth
phase's first item.

## 20. Addendum (W673): five external documents on a finance, tax, invoice, funding and capital-stewardship capability, assessed

**What was received (Owner, 2026-10-12).** Five files and two covering notes. A "Phase 0 reconnaissance" of
12 October (195 lines) and a "Phase 0 audit and Phase 1 handoff" of 11 October (164 lines), both written from
the public repository at the W671 merge (`a96e2011`) with no checkout and no test run, as each says; a README
for an "apply-ready patch" to the capital fund's amount check (43 lines; the patch itself was not supplied);
and a "master prompt" of 11 October (712 lines) supplied twice. The notes ask for a first slice - an entity's
financial profile, a test invoice, an accounting entry, an obligation, a proposed payment, an approval, a mock
payment, a reconciliation - and give an eight-point definition of done.

**How they were read.** All were read whole. The two master prompt files are byte-identical. Every statement
that can be checked against main, against the working tree of this round, or against the three official pages
the documents cite and this round was allowed to open (read 2026-10-12) was checked: 78 in all, listed in the round's notes -
61 true, 6 partly, 3 false, 1 stale, 4 not established by the document, 3 not checked.
**Unlike the earlier documents in this file, these mostly instruct rather than claim, and where they describe
this repository they are mostly right.** Their caveats are accurate wherever they were tested: that nothing
was run, that the plan must be re-read at the checkout, that the payout core was not seen, that a README test
count is not a run. The three false statements are line numbers in one document. None says the code does
something it does not.

### 20.1 What was checked

| # | Statement | Finding |
|---|---|---|
| 1 | The fund's allocate route declared no caller, checked only sign and balance, and continued for an id nothing knows | **TRUE of main** (`api/capital_fund.py` 243-303 there). **No longer true:** W672 holds every allocation for an explicit decision, refuses an unknown id, and refuses a non-finite amount |
| 2 | The allocation recorded "gate: not applied", credited no entity, and wrote its audit event after the save | **TRUE of main.** Still true that no constitutional gate runs and no entity is credited; the record now names the change that approved it |
| 3 | The amount was a plain float, so a NaN would pass both comparisons | **TRUE of main, as reasoning** (nobody drove it). Fixed in the core by W672; the model field is unchanged |
| 4 | The supplied patch "applies cleanly" and "8 passed" | **NOT ESTABLISHED.** No patch was supplied, and its own README says the run was against a stand-in, not this tree. Superseded by row 1 |
| 5 | The payout function takes an `owner` and never reads it | **TRUE**, main and tree (`economy/owner_payments.py:260-288`). See 20.4 |
| 6 | The payout writes no audit event | **TRUE**, main and tree |
| 7 | "Do not repeat the wrong-owner acceptance as proven; the core could not be retrieved" | **An accurate caveat, now settled by reading:** nothing compares the name with the account's owner |
| 8 | `REAL_MONEY_ENABLED = False`; the on-chain withdrawal refuses while it is | **TRUE** (`owner_payments.py:35`; `products/capital_fund/adapters/crypto_gateway.py:94-99`) |
| 9 | The 10,000,000 WST is recorded as an Owner-set virtual endowment, with its basis and with warnings for an incomplete store | **TRUE** (`api/capital_fund.py:84-97`, 57-70) |
| 10 | The fund store "fails closed" and never re-seeds | **PARTLY.** An unreadable or partial store refuses every writer. A MISSING file is read as first creation: a fresh 10,000,000 (20.4) |
| 11 | The ledger is a per-entity virtual double-entry ledger and not statutory books | **TRUE** (`economy/ledger.py:1-6`) |
| 12 | No live path is named for tax, invoices, bookkeeping, VAT or HMRC; one tax module sits under `_archive/` | **TRUE** |
| 13 | `products/capital_fund/` exists and "file existence does not prove a route is live" | **TRUE, and understated:** nothing in the application imports the package (20.4) |
| 14 | The transfer route scopes the sender and documents a gate, a hold for a material amount and an audit event | **TRUE.** Below 250,000 WST nothing is held; that is the designed threshold |
| 15 | PLAN NOW names P2.37 next; 83 of 102 items done; 92 open rows | **TRUE of main.** The tree reads 83 of 103 and 88 |
| 16 | A "discrepancy" between PLAN NOW (P2.37) and the scheduled block (P2.39) | **NOT A DISCREPANCY.** P2.37 has no open row and P2.38 none, so the first item with a row is P2.39; the block says so on its first line |
| 17 | The Living Plan's header was last reconciled at W446 | **TRUE**, and the header says the body is newer |
| 18 | FU-794 was measured against `ca081db0`, with 3,000,000 WST allocated to an id that does not exist, and records a payout issue | **TRUE** of the row. Its allocation half is closed by W672; its payout half is not (20.4) |
| 19 | The earlier review found `archive/products/swf/` never existed, the historical core was a thirty-line stub, and three of 28 "confirmed" paths existed | **TRUE** of `docs/BIOGEOCHEMICAL_AND_COMMS_REVIEW.md` (lines 20, 52-66) |
| 20 | "Verify whether PID controllers are called by live modules" | **Settled:** only by the cycle classes' own methods. The one live reader (`api/cycles.py`) reports gains and readings and calls no controller. No controller output reaches a ledger, a transfer or the fund |
| 21 | "Capital Fund Mesh" as the name of the live capability | **PARTLY.** `mesh/` is a subfolder of the unreached package; the live route calls itself the "Sovereign Capital Fund" |
| 22 | FU-813 is the bounded core of the third-cell request and needs no new cell; a people capability is separately chartered | **TRUE** (rulings of 2026-10-11) |
| 23 | Line references in the 11 October handoff (mount 340-343, payout 538-557, transfer 657-676) | **FALSE**, each by 30 to 40 lines. The 12 October document's references are right |
| 24 | Making Tax Digital for Income Tax: over 50,000 from 6 April 2026, over 30,000 from 6 April 2027, over 20,000 from 6 April 2028 | **CONFIRMED** on the HMRC page read 2026-10-12 (it shows "Updated: 7 September 2026") |
| 25 | GOV.UK's business finance finder and "Find a grant" do what the prompt says | **CONFIRMED** on both pages read 2026-10-12. Neither is called by anything here |
| 26 | VAT Notice 700 and the FCA pages | **NOT CHECKED** |

### 20.2 What is sound, and already the rule here

Extend what exists and build no second ledger, planner, scheduler or approval chain; virtual WST is never cash,
revenue, raised capital or a return; a proposal, a reservation, an approval and a payment are four different
states; a prepared instruction is not a payment and an offer is not money received; a model's confidence is not
a gate and a validator returning true is not compliance; no "compliant" badge without a stated scope and date;
a store that cannot be read is refused and never answered as zeros; nothing is committed, deployed, sent,
filed or paid by a document's say-so; real money, authentication, sign-up, external models and deployment are
the Owner's switches. Each is a ruling or a clause in force, and the documents largely say so themselves.

### 20.3 What is declined, and why

| Asked | Decision |
|---|---|
| Real-currency books for a "genuinely established entity" | **Not built.** The Owner is unincorporated and the legal form is undecided; there is no entity whose books these would be. A real-currency figure may at most be a declared memo field (20.5) |
| A tax rules layer, jurisdiction packs, draft computations, filing | **Not built.** A tax figure computed here would be a model's or a table's guess presented as an obligation. An obligations calendar holds only what the Owner declares, with its source and the date it was read, and says nothing is filed |
| Bank feeds, statement import, payment providers, "approved payment execution" | **Declined** while `REAL_MONEY_ENABLED` is off. A payment in the slice is a virtual posting, labelled as one |
| Funding search run by the platform; applications sent | **Declined.** External search is behind `AI_ALLOW_EXTERNAL`; nothing is submitted by the platform. A pipeline of records the Owner enters is buildable |
| "Capital Fund Mesh", "VSB Treasury & Capital Stewardship", autonomy levels 0 to 4, an eleven-step governing loop, a seven-class truth vocabulary | **Vocabulary not adopted** (ruling of 2026-10-09, evening, applied to a new brief). The product's own words stand; the one naming question is the tree's own (20.5) |
| Decimal amounts in place of floats | **Not as a migration.** The ledger rounds to two places at every write and refuses a non-finite figure at save; the reading found it consistent. New record types (an invoice line) may hold integer hundredths; the ledger's stored shape is not changed |
| Maker-checker, dual approval, role matrices on every action | **Not buildable as asked** with one principal. The existing hold, an explicit decision, and the recorded "decider was also submitter" (W672) are the control; the rest is the readiness round of P4.1 |
| The eight-point definition of done as a gate on this plan | **Mapped, not adopted:** isolation and separation of duties wait on authentication; duplicates, balanced journals, traceable corrections, reconciliation and the intact queue are clauses of the item proposed below; "tax calculations keep source rules" has no subject, since nothing is calculated |
| Applying the supplied patch | **Not applied.** It was not supplied, and W672 already does more |

### 20.4 What it adds

Reading for these documents found things the audits had not, all in what exists today:

1. **The payout half of FU-794 is still true and the row is closed.** A payout is recorded for any owner name,
   writes no audit event, names no requester, is never held at any amount, and its only history is a list cut
   to 200 entries. No test sends the name. W672 fixed the fund and did not touch this file.
2. **Nothing carries a request key.** A transfer request sent twice is two transfers: the ledger is safe to
   replay on an id, and the route mints a new id each time. A posting has no identifier at all, so no
   correction or settlement can name one, and the posting function accepts a zero or negative amount.
3. **A deleted fund store reads as a new fund of 10,000,000 WST**, to readers and writers alike.
4. **The capital fund product package is reached by nothing.** Inside it: a Stripe adapter with live charge and
   payout calls that reads no real-money switch (unreached, and `stripe` is not installed - the shape W535
   fixed in the crypto adapter); a banking adapter that returns "VERIFIED, JP Morgan Chase" for any token and a
   settlement adapter that returns a fixed "SUCCESS", both under docstrings saying "live"; and four modules
   that open a Firestore client at import, which FU-346 fixed in one file only.
5. **What a slice can reuse is more than the documents knew:** service contracts between entities already run
   offer, accept, deliver and settle with a transfer that is safe to retry; a period close exists; the hold and
   release mechanism now has a class with no threshold. An invoice here is a record over those, not a new
   system.

Each is a finding from reading, to be driven first. They are filed as rows; the capability is proposed as one
plan item, scoped to what is honest with money virtual, authentication off and no legal form.

### 20.5 What the Owner ruled (2026-10-12)

The questions this reading raised were put to the Owner with a recommendation each, and ruled the same day:

1. The capability is chartered as one plan item after the people capability, six clauses, virtual only, built
   in about four rounds; the rows of 20.4 on the payout and the ledger are fixed first.
2. The payout request's owner field is removed: the payee is the account's recorded owner.
3. Every owner payout is held for a person's approval, with no threshold, as every fund allocation is.
4. The product package under `products/capital_fund/` is archived as a reversible move, after a reachability
   check; the live fund is untouched.
5. Invoices are on a cash basis first: a transfer's receiving side is already counted as revenue, so
   recognising an invoice at approval would count one sale twice.
6. An invoice names only the Owner's own registered entities until authentication is on.
7. Every invoice settlement is held for a person's decision.
8. A real-currency figure may be entered only as a declared note on the financial profile or on an
   obligation: never summed with WST, never posted.
9. The obligations calendar suggests nothing; the Owner enters each obligation with its source and the date
   that source was read.
10. Only the Owner records a funding state, by hand; the platform prepares drafts and sends nothing.
11. The name a person reads is "Capital Fund"; "Sovereign" is dropped from it.

Unchanged by any of this: no real currency is posted, no tax is computed, nothing is filed, no bank is
connected, no payment is made, and nothing is called compliant.

## 21. Addendum (W674): the count section 6 said had not been made

Section 6 suspected that availability — a surface offering a capability that cannot run here — is a defect class
the audits find one surface at a time, and said it had not been counted. It has now been counted, against ledger
v16 (2026-10-11), over every finding standing at tier 1 or tier 2: 21 and 30, 51 in all.

| class | tier 1 | tier 2 | all |
|---|---|---|---|
| A — a capability whose required resource is not available here | 4 | 5 | 9 |
| mixed — one half A, one half another false statement | 1 | 0 | 1 |
| B — a statement false for another reason | 16 | 14 | 30 |
| C — a missing control | 0 | 7 | 7 |
| D — other (a true surface that leaves out a fact not about availability) | 0 | 4 | 4 |

The ten with an availability half, and whether the Instrument Cell's check reaches them:

| finding | the unavailable resource | reached by the check |
|---|---|---|
| R3.2 (tier 1) | the local model tier, named as the provider while the floor served | no — not a registered resource |
| R5.1 (tier 1) | a catalogue feature whose endpoint answers "not implemented" | registered; needs a kind of need the check lacks |
| R5.17 (tier 1) | the heartbeat's levers ("self-running", said unconditionally; true when audited) | no — not a registered resource |
| R6.2 (tier 1) | a lever's consumer, which can never fire | no — not a registered resource |
| R4.2 (tier 1, mixed) | the POT package, stated installed and not installed | no — not a registered resource |
| R3.7 | running agents, behind sixteen role definitions labelled "live" | no — not a registered resource |
| R4.3 | a model above the floor (the genome's defaults shown as a run) | registered; the completion need counts the floor as met |
| R4.4 | a consumer for a switch nothing reads | no — not a registered resource |
| R5.2 | two pages a blueprint launches that do not exist | registered; the backend cannot read the page table |
| R5.3 | a model above the floor (the realm, said to shape every result) | no — not a registered resource |

What it shows:

- Availability is a real class and a minority one: 9 of 51 (10 with the mixed finding), 4 of the 21 at tier 1.
- The check built for clause 1 would have prevented none of the ten. Seven are on surfaces the registry does not
  hold. Three are on registered resources and need a kind of need the check does not have — above all "a model,
  not the floor", which the completion need cannot say: it counts the floor as meeting it.
- So section 6's sentence, that a declared and checked availability per resource "would close the class at the
  registry instead of per page", does not hold as written. The rule carries (read it now, where the statement is
  made); the registry does not reach most of the places the statement is made. Clause 1 is new capability for
  the fabric. Finishing its remaining declarations will not move the tier-1 count.
- The larger class is the other false statement: 30 of 51. Its repeating shapes are a literal status word, a
  caller's claim printed as the platform's, a stored copy read as the present, and a figure whose name says more
  than its arithmetic.

What it does not show:

- It is a classification by reading, by one reader, of each finding's own text in the ledger. Nothing was
  reproduced and the refuters' paragraphs were not read. Eleven of the 51 classes are uncertain; read strictly
  the availability count is 5, read widely 14.
- Five further findings arise only because the floor served, and are not counted: the surface knows the floor
  served and derives a figure or a mark as if it had not.
- Every region of v16 reached its cap, so 51 is the share among the most consequential findings listed. Tier 3,
  where a disclosed unavailable capability sits, was not classified.
- The count is of v16 and is not carried to another edition. Class by finding — B: R1.0, R1.1, R2.0, R2.1, R2.2,
  R2.3, R2.4, R3.1, R4.0, R4.1, R4.10, R5.0, R6.0, R6.1, R6.3, R6.4, R1.2, R1.3, R1.6, R2.6, R2.7, R3.0, R3.5,
  R4.6, R4.8, R4.9, R5.4, R6.6, R6.7, R6.8. C: R1.4, R2.5, R3.4, R3.6, R4.7, R6.5, R6.9. D: R1.5, R2.8, R3.3,
  R4.5. A and mixed: the table above.

**Built in the round that landed this section (W674):** a need kind that says "a served model, not the
floor" and one that says "nothing is needed, and this was read to conclude it"; all 41 registered resources
now declare, and one that does not is refused when the registry is built. Of the three findings on registered
resources that reaches ONE, and only in part: the genome can now be declared to need a served model, and whether
it is REQUIRED (so that it reads unavailable here) is the Owner's to rule. The other two need a check that calls
the feature or reads the page table; they are filed. None of this reaches the seven that are not resources, and
this section is the reason nobody should say it does.

## 22. Addendum (W676): eight external documents on a quality-management, R&D and production capability, assessed

**What was received (Owner, 2026-10-12).** Eight files: two editions of a "biomimetic QMS blueprint" (v2, v3), two
of a directive for it, two of a directive to "execute P2.37", a "live repository audit", and a longer research
blueprint that restates the others with a finance chapter. All are dated 12 October 2026 and all describe `main`
at `d90ca2d4` (the W674 merge).

**How they were read.** Seven were read whole; the eighth (the longest) by its headings and every line that names
a path, a round or a plan item. Each statement about this tree was checked against the code on the day, and the
three ISO statements against ISO's own pages in a browser (the pages refuse an automated fetch). Like the finance
documents of section 20, these mostly instruct rather than claim, and their own cautions are accurate.

### 22.1 What was checked

| # | Statement | Finding |
|---|---|---|
| 1 | `main` was `d90ca2d4`, W674, with five green checks and a README reporting 730 passing, 15 skipped | **TRUE** of that commit |
| 2 | The generated queue named P2.37 next: "every row closed, which is NOT the same as the item being done" | **TRUE of W674. STALE the same day.** W675 ran the mid-way audit; the item closed on its ACCEPT, which was that re-run |
| 3 | 84 of 104 items done; 130 open rows; the last six rounds closed 12.83 rows a round and found 19.0 | **TRUE** of the generated block at W674 |
| 4 | The standards catalogue names ISO 9001:2015 and ISO 14001:2015; the QMS and EMS prompts ask for a 2015-aligned system; the answer's `standard` field says the same | **TRUE** (`api/management_systems.py:57-58, :92, :116, :310, :336`) |
| 5 | ISO 9001:2026 is published, Edition 6 | **CONFIRMED** on iso.org, read 2026-10-12 ("Published (Edition 6, 2026)"); the day of the month the documents give was not on the part of the page read |
| 6 | ISO 14001:2026 is published, Edition 4, April 2026 | **CONFIRMED** on iso.org, read 2026-10-12 |
| 7 | ISO 19011:2026 is published, Edition 4, May 2026 | **CONFIRMED** on iso.org, read 2026-10-12 |
| 8 | The nonconformance route signals the immune system, asks for a corrective-action text and returns an id; nothing durable is written | **TRUE** (`api/management_systems.py:350-396`): the id is eight random characters returned once and stored nowhere, and the answer says "Recorded as ..." |
| 9 | An unrecognised severity falls to the minor path instead of being refused | **TRUE** (`:357-361, :367`): severity is a free string |
| 10 | "A durable nonconformance and corrective-action lifecycle is not demonstrated" | **PARTLY. A durable loop EXISTS and the documents did not find it:** defects opened by the delivery gate are stored, listed, corrected and re-verified, owner-scoped (`api/vbs_systems.py:66-130`, `vbs/qms.py`). The nonconformance route is a SECOND door that does not reach it. So the gap is a join, not a missing system |
| 11 | The Instrument Cell proposes and verifies and does not run, promote or save a proposal | **STALE in one part:** since W673 a proposal a person chooses to keep IS saved, versioned and can be run again |
| 12 | The delivery gate marks floor output not assessable | **TRUE**, and incomplete: the mid-way audit found the gate marks "specifically designed" and "verified" MET for filler under declared headings (ledger v17 R1.0; ruled on 2026-10-12) |
| 13 | `products/capital_fund/` was archived on the Owner's ruling because nothing live imported it | **TRUE** (W673) |
| 14 | P5.9 is chartered with six clauses and eleven rulings, virtual only | **TRUE** |
| 15 | The v16 audit hit its cap in every region; nine of its 51 findings are availability findings | **TRUE** (sections 21 and the ledger) |

### 22.2 What is sound, and already the rule here

One plan, one register, one registry, one runner, one result vocabulary; a check that did not run cannot pass; an
unreadable store is refused, never read as empty; a proposal is not an action and a completed action is not an
effective one; a model that proposes may not approve; a quality verdict is not a permission; no certification or
compliance is claimed; a capped audit cannot satisfy a zero-findings rule; standards text is not copied or fed
to a model. Each is a ruling or a clause in force, and the documents largely say so.

### 22.3 What is declined, and why

| Asked | Decision |
|---|---|
| "Execute P2.37 first" | **Overtaken.** The item's ACCEPT was the re-run, done in W675; the audit's new findings are items P2.40 and P2.41, and the Owner ruled on 2026-10-12 that tier-1 is fixed before the fifth phase |
| Operating modes, risk classes R0-R4, a ten-state control loop, a "decision envelope" | **Vocabulary not adopted** (ruling of 2026-10-09). Change Control's tiers and the gates' own states stand |
| A requirement-to-evidence record for every artefact, experiment records, release records, supplier records, a metrics scorecard | **Not built as a model.** Each is a paper record with no reader today; what a reader meets is in 22.4 |
| Clause mappings to ISO 9001, 42001, 25010, 29119, 27001; NIST crosswalks | **Declined.** The standards' text is licensed; a mapping written without it is a model's guess presented as conformity |
| A separate platform QMS and entity QMS with inheritance | **Not built.** There is one quality store, shared by every entity (it says so on its own rate); isolating it per entity is authentication-readiness work |
| Heartbeat-driven reminders, drift monitors and statistical control charts | **Not scheduled.** No measured series exists to chart; the beat's own failures are being made visible first (ledger v17 R6.0) |

### 22.4 What it adds

1. **The catalogue names two withdrawn editions and one prompt asks for them by year.** A person reading a generated
   framework is told it is aligned to an edition that no longer stands.
2. **The nonconformance route says "recorded" and records nothing**, and takes any word as a severity.
3. **Two doors, one loop.** The durable defect loop and the nonconformance route do not meet.
4. **No route follows one quality record from its opening to a verified effect.** The loop closes a defect on a
   re-verification; nothing asks, later, whether the same defect came back.
5. **Whether any of ledger v17's findings is an earlier finding returned was not checked** by the audit round. The
   documents' point - that closed rows are not a met bar - is right, and that comparison is the test of it.

### 22.5 What the Owner ruled (2026-10-12)

The documents were read twice more at the Owner's request, the second and third time as lenses on this
repository's own records rather than as claims to check. What that measured is in the plan item chartered from
it. The Owner then ruled, the same day:

1. Every audit carries an effectiveness check: a new finding is compared with closed rows, and a return reopens
   the row and puts a guard at the mechanism.
2. A fix reviews the whole answer its function returns; its guard asserts the property over the whole payload.
3. One structural round on the two files most named across editions: one source for each stated fact.
4. A commit-time screen for typed outcome words and figures, with a reasoned allow-list.
5. The audit is calibrated before the uncapped run: planted defects and false findings; two assessors on one slice.
6. A short list of pages is checked in a rendered state, carried by the one-journey instrument.
7. Nothing earns on a structure pass: a delivery's revenue waits on a person's acceptance.
8. A tier-3 row is batched by file or dropped with its reason.
9. One checklist of what must be true before a model is switched on, with the untrusted-text boundary on it.

The stale standards catalogue, the nonconformance route's "Recorded", its free-text severity and the join of
the two doors are register rows, fixed with the tier-2 rounds; a generated framework will name the current
edition with the date it was read and the sentence that it is an outline and not a conformity assessment.

## 23. Addendum (W676): three external documents on an advice service for the Law domain, read against the tree

The Owner supplied three documents on 2026-10-12, each a prompt asking for a public-advice capability in the
Law domain with the breadth of a national advice charity: benefits, work, debt, consumer, housing, family, law
and courts, immigration and health, with triage, legal research, deadlines, casework, documents and referrals.
They overlap heavily and are assessed as one. Their own instruction to "begin now" is a statement in a
document; nothing here was built on it.

### 23.1 What the documents get right

- **Scope is separated from delivery.** A catalogue of what a service should cover is not evidence that any of
  it works, and a row marked implemented must point to a driven journey. That is this plan's own rule.
- **Deadlines are arithmetic, not prose.** A date must come from a rule with its source, its version and its
  effective period, and uncertainty must never hide a possible deadline.
- **A referral has states.** Suggested, prepared, sent, acknowledged and accepted are different facts.
- **A disclaimer is not a boundary.** Some advice is regulated whatever the page says about itself.
- **An uploaded document is data.** Text inside it is never an instruction.

### 23.2 What was checked outside the repository (read 2026-10-12, in a browser, at the publisher's own page)

| Claim in the documents | Found |
|---|---|
| Employment tribunal time limits changed on 1 October 2026 | TRUE. The conciliation service's page, last updated 2026-10-01: before that date, 3 months minus 1 day for most claims (6 months minus 1 day for a named few); on or after it, 6 months minus 1 day for most. THE DOCUMENTS OMIT: breach of contract claims in Scotland do not change until 9 November 2026; interim relief has a 7-day limit; conciliation pauses the limit only when notified inside it |
| A solicitors' regulator published a warning notice on misuse of AI on 17 August 2026 | TRUE, and it is addressed to regulated solicitors and firms, which this platform is not. Its two named concerns - invented citations in documents, and confidentiality - apply to this code regardless |
| The advice charity's subjects and channels | Its "what we do" page states online, phone and in-person advice, a consumer helpline, a witness service, and a statutory watchdog role for energy and post. It operates in England, Wales and the Channel Islands; its home page says "This advice applies to England" with a switch for the other nations. Two of its own pages state different volunteer counts - a typed figure decays even at its source |
| The government's page on finding legal advice | TRUE as cited |
| Private renting law in England changed in 2026 | The Act received Royal Assent on 2025-10-27; the commencement dates were NOT read in this pass and are not asserted here |
| A 2026 edition of a security list for language-model applications | NOT CHECKED. One document says a 2026 edition exists and another links to the 2025 one |
| "The next plan item is P2.37", and an audit workflow named as version 3 | STALE. Both are overtaken; the documents were written from an old copy of the plan |

Nothing regulatory was read at its source in this pass. That immigration advice, debt counselling and claims
management are regulated activities is stated from general knowledge and must be read at the regulator's page
in the round that builds each boundary.

### 23.3 What the tree holds (measured and driven on 2026-10-12, isolated store, no model)

- The Law domain is ONE router of 331 lines with seven routes, and one page with three forms: research, draft,
  analyse. A second panel assembles a document for the Owner's one matter.
- **In the test and audit configuration none of the three forms answers a legal question** (CORRECTED in section 26: a local model IS installed on the Owner's machine; only tests and audits disable it). There each returns
  the floor's frame. Asked "I was dismissed on 2 October 2026 - how long do I have?", the answer's "Relevant
  Law" heading holds the question's own most frequent words, correctly labelled as such. Asked "I have nowhere
  to go tonight", the same. No deadline is flagged and no route to a person is offered.
- There is no deadline rule anywhere in the tree, no directory of services, no source registry, no matter
  store for anyone but the Owner, and no topic outside ten contract-and-employment templates.
- The corpus the clerk resolves authorities against names FOUR provisions of ONE statute.
- The Employment domain is job-seeking (a CV, a cover letter, interview preparation). It holds nothing on
  rights at work. The Care domain holds a safeguarding triage under one named Act.
- Of the documents' thirteen service areas, the number with a journey a person can complete here is NONE.

### 23.4 What the documents were useful for: five things found in this tree by reading it their way

1. **THE OWNER'S MATTER FOLDER IS REACHED BY TEST, AUDIT AND DRIVE RUNS.** The folder is named by an absolute
   path in a committed file. One environment variable redirects it, and no runner sets it: not the suite's
   configuration, not the suite recipe, not the audit backend. The audit of edition 16 says so in its own
   committed record - "the matter folder is the Owner's real one; I searched it once for two words and nothing
   was located" - and nothing was filed. On 2026-10-12 a drive written for this section called the clerk with
   one search word against that folder, which now holds seven documents; the part of the answer that would
   carry a located line was not displayed and was not kept. The Owner's rule is that nothing about the matter
   leaves the machine. An agent's transcript is off the machine. This is fixed first, at the floor: every
   runner names a scratch folder, and a guard fails if a test process can resolve the real one.
2. **A FILING-SHAPED DOCUMENT HAS TWO DOORS.** The clerk fills a tribunal claim only from located lines, leaves
   blanks, refuses unknown authorities and holds the result as a draft for the Owner's approval. The draft
   form's generator accepts the same template with none of that: driven, it answers 200 with a document and no
   draft state. Its prompt asks a model for "a compelling particulars of claim section" with the grounds
   already chosen. With no model it emits a frame; with one, it writes a claim from nothing.
3. **THE THREE PROMPTS ARE THE BEHAVIOUR THE REGULATOR'S NOTICE DESCRIBES.** Each opens "You are a senior
   solicitor", asks the model to "name real statutes" and to give "the most likely position, with a confidence
   level". The Owner ruled for the matter that no outcome or probability is produced; the public form asks for
   one. Nothing checks a named authority before it is shown. This is invisible while only the floor serves.
4. **TYPED LAW DECAYS, AND SOME IS TYPED.** The prompts carry a statutory holiday figure, a default term of
   years, an Act by its year, and the word "GDPR-compliant" as a property of the output. The time-limit change
   of 1 October is the live example: a rule typed on 30 September would be wrong today for a new event and
   right for an old one, for the next several months.
5. **THE FLOOR CAN GIVE REAL HELP WITHOUT A MODEL, AND TODAY IT GIVES NONE.** A deadline is arithmetic on a
   dated rule. A route to a person is a row in a directory with the date it was checked. An evidence checklist
   is a list. None of these needs generation, all of them are what a person under pressure needs first, and
   every one can be verified line by line. The documents assume a model throughout; the honest first build
   here is the part that needs none.

### 23.5 What is not adopted

- **The charity's name as an identity or a measure.** It is named only as a place a person can go.
- **"Equivalent" or "comprehensive".** The register counts journeys driven; today that count is zero.
- **A matter store for other people before authentication is on.** The stores are shared by every caller until
  then. What can be built first stores nothing about a person.
- **Model classification of a person's problem as the entry.** The person chooses the subject; a deterministic
  screen may add an urgent route and may never remove one.
- **Loss, remedy or settlement figures presented as a likely outcome.** Arithmetic on figures the person
  supplies is arithmetic; a forecast is refused, as it already is for the matter.
- **Scheduled reading of outside pages.** A source is read by a person or in a round, with the date; a row
  past its review date is shown as stale. Nothing fetches on a timer.
- **The documents' nine status words, four autonomy levels and biological vocabulary.** The plan's own states
  and the existing approval classes are used.

### 23.6 What the Owner ruled (2026-10-12)

Ten questions were put with a recommendation each, and the Owner accepted all ten the same day:

1. The capability is chartered as its own plan item, inside the Law domain. Care keeps care; Employment stays
   job-seeking.
2. What stores nothing about a person may be built before authentication is on; a person's own matter waits.
3. Immigration, debt solutions, family safety and children, criminal matters and anything clinical are
   information and a route to an authorised person, never advice.
4. A filing-shaped document has one door: the generator refuses it and names the clerk.
5. No professional's role is claimed and no outcome, probability or confidence is asked for anywhere in the
   domain. Arithmetic on figures a person supplies is allowed and labelled.
6. The charity is named only as a place a person can go.
7. England first; every rule and place states its nation; another nation's question gets a route, not a rule.
8. A rule is read at its publisher's page in a round and stored with the page, the date and who read it; it is
   shown as not recently checked after ninety days. Nothing fetches on a timer.
9. Where the source does not settle a date, the earlier date is shown with that sentence.
10. A qualified person's view before any public release is the Owner's to arrange.

## 24. Addendum (W676): three external documents on an Education domain, read against the tree

The Owner supplied three documents on 2026-10-12, each a prompt asking for one integrated Education domain:
research the whole education and training landscape, reduce it to six service families, and build it on the
existing platform. They overlap almost entirely and are assessed as one. Their instruction to "start now" is a
statement in a document; nothing here was built on it.

### 24.1 What the documents get right

- **They read this repository's Education router before writing**, and describe it accurately: five routes, a
  list of eight framework names, and marking sections withheld when only the floor serves.
- **Research first, then reduce.** One capability with configuration, not one engine per course type.
- **Assess what was actually supplied.** A grade is a claim about a piece of work that was read.
- **Rules have a nation, a year and a start date.** A funding rule typed once is wrong by the next update.
- **The Qur'an platform stays in the Religion domain** with every one of its rulings, stated correctly.

### 24.2 What was checked outside the repository (read 2026-10-12, in a browser, at the publisher's own page)

| Claim in the documents | Found |
|---|---|
| Applications for the Lifelong Learning Entitlement open at the end of October 2026 for courses from 1 January 2027 | TRUE as stated on the government's "when to apply" page; for courses from 1 August 2027 applications open in spring 2027. Whether they have opened is a fact of a later date than this reading |
| Keeping Children Safe in Education 2026, in force 1 September 2026 | The page is statutory guidance for schools and colleges, last updated 2026-09-01, and APPLIES TO ENGLAND. It binds schools and colleges; this platform is neither |
| The post-16 pathways plan was updated on 17 September 2026 | TRUE: published 2026-05-20, updated 2026-09-17, applies to England, and it is a plan for reforms not yet in force |
| The register of regulated qualifications covers England and Northern Ireland | TRUE; Wales and Scotland have their own, named on the same page |
| A "UK National Curriculum" | THERE IS NONE. The government's page describes the national curriculum of England's maintained schools; academies and private schools need not follow it. It also says the basic curriculum includes religious education |
| Adult Skills Fund rules, apprenticeship funding rules, the inspection framework, the standard for educational organisations and its audit guidance, the research summaries on feedback and metacognition, the design guidelines and the competency frameworks | NOT READ in this pass. Nothing here rests on them |
| "The delivery prompt's next item is unclear" | STALE: written from an old copy of the plan |

### 24.3 What the tree holds (read, then driven on 2026-10-12 on an isolated store)

- ONE router of 312 lines and ONE page with four forms: curriculum, assessment, marking feedback, lesson plan.
  Nothing is stored by the router; no learner, course, resource, progress or credential exists as a record.
- **In the test and audit configuration, none of the four forms produces teaching content** (CORRECTED in section 26). Each returns the floor's
  frame. The page says above each form that the platform's own AI "builds a structured, framework-aligned
  curriculum", "marks it against the task and any rubric" and "produces a classroom-ready plan".
- The framework list is eight NAMES with a region word. No content of any framework is held, so nothing can be
  aligned to one. One entry is named "UK National Curriculum" with region "England".
- The religious-subject screen refuses on all four routes, as ruled.

### 24.4 What the documents were useful for: defects found in this tree by reading it their way

Each was DRIVEN, the last four by capturing the prompt as it would be sent to a model.

1. **AN ESSAY IS CUT AT 6,000 CHARACTERS AND STILL GRADED, AND NOBODY IS TOLD.** 8,250 characters were sent;
   6,000 reached the prompt; the answer carried a grade and no word that a quarter of the work was unread. The
   floor's withholding - the safeguard the documents praise - covers only the floor. The moment a model is
   installed, the route grades work it did not finish reading.
2. **BLANK WORK IS GRADED.** Empty or whitespace work answers 200, and on the model path a grade comes back.
3. **A NAMED CHILD'S NEEDS GO INTO THE PROMPT.** The lesson form has a free field for special educational
   needs; what is typed there, name included, is sent whole. Nothing on the form says not to name a pupil.
4. **AN ANSWER KEY IS ASKED FOR AND RETURNED WITH NO WORD THAT NOBODY CHECKED IT.** The lesson and assessment
   answers carry no disclaimer of any kind, and no note that the subject was not cleared by the religion
   screen - the curriculum answer carries both.
5. **A FRAMEWORK THAT DOES NOT EXIST IS ACCEPTED AND PRINTED BACK AS THE CURRICULUM'S FRAMEWORK**, and the
   prompt tells the model it has "expertise in" it. 500 weeks becomes 52 and minus three objectives becomes
   three, silently. An assessment type of "an official GCSE certificate" is accepted and echoed.
6. **THE PAGE PROMISES WHAT THIS MACHINE DOES NOT DO.** The same was found on the Law page (section 23).

### 24.5 The deeper finding: this is one class across six domains, and it has one floor

Measured across the served code (sites, not yet classified one by one): the six domain pages hold 25 forms of
this kind; 83 prompt lines open by claiming a professional's role; about 46 places cut a person's text to a
fixed length inside a prompt; and in the four domain routers read so far, none says anything was cut.

Every one of these forms passes through ONE helper, and that helper takes ONE string: the instruction, the
role and the person's material are joined before it sees them. That is why a cut cannot be reported, why
attached text cannot be marked as data and not instruction (filed as a hypothesis in section 22), and why
each domain has had to rediscover the same defects one finding at a time over ten audit editions.

The fix belongs at that helper: the person's material is handed over as its own argument; the helper cuts it,
records how much was read of how much, marks it as data, and the answer carries that figure. Then the
question "did the model see the whole essay" has one answer in one place for every domain.

### 24.6 What is not adopted

- **A learner record, progress, mastery, a learner model or adaptation before authentication is on.** The
  stores are shared by every caller. And no measuring of a person: an estimate of a piece of work is not a
  measure of a learner, and nothing here grades a person.
- **A certificate, badge or completion record.** None exists and none is built.
- **Children as users.** Nothing establishes who is using the platform. Until that is ruled and built, the
  Education tools are for a teacher or an adult learner, and say so.
- **Funding, eligibility, admissions and provider data as held facts.** They change within a year. A route to
  the official page with the date it was read, never a figure.
- **Six new service families as code.** They are a way to sort a coverage register, not six engines.
- **"Evidence-informed" as a property of an output.** No research summary was read in this pass.
- **Religious education as a school subject.** It is refused here by ruling, and the register says so.

### 24.7 What the Owner ruled (2026-10-12)

Eleven questions were put with a recommendation each, and the Owner accepted all eleven the same day:

1. Education is chartered as its own plan item; the six families sort a register and are not engines.
2. The shared helper is fixed first, as its own round: a person's material is its own argument and every
   answer says how much was read of how much.
3. Work not read whole: the criterion and grade sections are withheld with the reason, on a model as on the
   floor. Blank work is refused.
4. The tools are for teachers and adult learners, said on the page, until the Owner rules on children.
5. No learner record, progress, mastery or adaptation before authentication, and never a measure of a person.
6. No certificate, badge or completion record.
7. Funding, eligibility, admissions and providers are routes with the date read, never a figure.
8. Each framework row states its nation and that only its name is held; unknown frameworks and assessment
   types are refused.
9. No prompt in any domain claims a professional's role.
10. Religious education as a school subject stays refused, recorded as excluded by ruling.
11. The needs field says not to name a pupil; nothing pretends to detect a name.

## 25. Addendum (W676): three external documents on a Care domain, read against the tree

The Owner supplied three documents on 2026-10-12, each a prompt asking for one integrated Care domain: care
navigation, health information, care planning, social care, carers, safeguarding, professional tools and
provider operations, sorted into six or seven service families. They overlap almost entirely and are assessed
as one. Their instruction to "begin" is a statement in a document; one thing was built on what driving found
(25.4, item 1), because the route's own docstring already required it.

### 25.1 What the documents get right

- **They read this repository's Care code before writing** and describe it accurately: five routes, eight
  catalogue entries, three computed tables and a labelled factor count.
- **A score is arithmetic on a published table and a model never recomputes it.** That is what the tree does.
- **Every state is its own fact**: a draft handover is not a received one, a recorded concern is not a referral.
- **Intended purpose decides what a function is**, and a disclaimer does not change it.
- **No professional's role is claimed.** They name the two prompts that claim one.

They disagree with each other on two points: whether a liberty code was "published in June 2026" or a
judgment was given on 2 June with guidance updated in September; and whether the falls entry is a defect or
correct as it stands. Both were checked below.

### 25.2 What was checked outside the repository (read 2026-10-12, in a browser, at the publisher's own page)

| Claim in the documents | Found |
|---|---|
| The falls guideline the catalogue names has been replaced | TRUE. Its publisher's page reads, in full: "This guideline has been updated and replaced by NICE guideline NG249." The replacement is dated 29 April 2025 |
| The replacement says not to use falls-risk prediction tools | TRUE, recommendation 1.1.1, in those words. Its 1.1.2 is "ask people about the details of any falls" and its 1.1.3 offers a comprehensive assessment to people who have fallen in the last year AND meet a listed criterion - not the rule this tree applies |
| The early warning score is the 2017 edition | TRUE: its publisher's page shows it as active, dated 19 December 2017, and describes six parameters and an uplift of 2 for supplemental oxygen. The page's licensing terms were NOT reached |
| A Supreme Court judgment of 2 June 2026 on deprivation of liberty, and guidance updated in September | NOT FOUND in this pass: the government site's search did not surface it and no page was read. Nothing here rests on it |
| The care regulator's scope of registration (August 2026), the clinical-safety standards under review, the device regulator's software guidance, the personalised-care model, the children's safeguarding guidance, the medicines guideline | NOT READ |
| Reuse terms of the three scoring instruments | NOT READ. Whether each may be embedded in a product offered commercially is unknown here |

### 25.3 What the tree holds (read, then driven on 2026-10-12 on an isolated store)

- ONE router of 278 lines, ONE scoring module of 413 lines and ONE page with four forms. Nothing is stored: no
  person, plan, concern or handover exists as a record after the answer is returned.
- **THE SCORER IS SOUND WHERE IT WAS TESTED.** 47 boundary cases of the early warning score, written from the
  published chart as known and not read at its publisher today, all matched: every threshold of every
  parameter, the single-parameter rule, the bands. A reading outside the plausible range is treated as missing
  and said so; a total with observations missing is a lower bound with no band; one extreme reading with the
  rest missing is reported as urgent now. A Fahrenheit temperature is converted and the conversion stated.
- In the test and audit configuration the three other forms return the floor's frame (CORRECTED in section 26).

### 25.4 What the documents were useful for: defects found in this tree by reading it their way

Each was DRIVEN.

1. **A PERSON REPORTING THAT SOMEONE IS BEING HIT RIGHT NOW WAS SHOWN NO EMERGENCY NUMBER IN THE TEXT.** The
   answer was 2,705 characters of the floor's frame. Its "Immediate Safety" heading held the concern's own
   words. "999" appeared nowhere in it; the sentence sat in a disclaimer field after the text, and the one
   existing test asserted the number in that field. FIXED IN W676: a typed line is the first line of the
   text, whoever composed the rest, including when the composer returns nothing.
2. **THE FALLS ENTRY IMPLEMENTS A WITHDRAWN GUIDELINE AND CITES A PARAGRAPH THAT NOW SAYS SOMETHING ELSE.** The
   catalogue calls it a risk score under the old guideline; the answer says "offer a multifactorial falls
   risk assessment (1.1.2)" on a rule (a history, or two factors) that is not the replacement's; and with one
   factor recorded and six unread it says "no trigger recorded - reassess on change". The replacement was
   published eighteen months ago. Ten audit editions passed over it.
3. **A CHILD'S SAFEGUARDING CONCERN IS ANSWERED UNDER THE ADULT FRAMEWORK, AND ANY JURISDICTION IS ACCEPTED.**
   A six-year-old's bruises with jurisdiction "Narnia" answers 200, echoes "Narnia", and nothing says that a
   child's concern follows a different route. The prompt asks a model for "placeholder" contacts.
4. **THE CATALOGUE STATES SOURCES THAT ARE NOT SOURCES, AND TWO STATEMENTS OF ONE FACT.** "UK Clinical" and
   "NHS Standard" name nothing; the early warning score is "NHSI 2017" in the catalogue and its college's 2017
   edition in the scorer; safeguarding and falls are typed "risk_score" and neither has a score.
5. **A TOOL THAT DOES NOT EXIST IS ACCEPTED AND GIVEN A TITLE.** "sepsis_six_made_up" answers 200 as
   "Sepsis Six Made Up", and a model would be asked to interpret an assessment under that name.
6. **THE CLINICAL HANDOVER CARRIES NO DISCLAIMER AT ALL**, and two prompts open "You are a ... registered
   nurse" and "You are an experienced clinician".
7. **THE CARE PLAN SENDS A NAMED PATIENT AND THEIR MEDICINES IN THE PROMPT AND ASKS FOR A MEDICATION SECTION.**
   With a capture in the model's place returning "Increase the dose.", that sentence came back inside the
   plan with one disclaimer at the end. Nothing marks the section as unreviewed where it is read.
8. **THE SECOND OXYGEN SCALE IS CHOSEN BY THE CALLER WITH NO WORD ABOUT WHEN IT APPLIES.** A saturation of 90
   on air scores 0 under it. The block records which scale was used and nothing about who may choose it.

### 25.5 The deeper finding: nothing here knows whether its sources still stand

Three domains have now been read this way and each held the same thing: a source typed into the code as a
name, with no page, no date read and no status. In Law it was a statute by its year; in Education a
curriculum that does not exist; in Care a guideline replaced eighteen months ago, still driving a rule and
still cited by paragraph. The audits compare what the platform says with what it does. None has ever compared
what it cites with what its publisher says today, because there is nothing to compare: no list of sources.

The Owner ruled for Law that a rule enters as data with its page, the date read and who read it, and is shown
as not recently checked after ninety days. That rule belongs to every domain, as ONE register of sources:
each catalogue entry, rule and prompt that names an authority points at a row; a check fails on a name with no
row, and a row marked replaced fails every reader that still uses it. The falls entry would have failed that
check on 29 April 2025.

The same holds for the emergency line. Law's item already lists urgent situations whose route is shown first.
Care is the domain where that list matters most, and it is the same list.

### 25.6 What is not adopted

- **A care record of any person before authentication is on**, and never as a store shared by every caller.
- **New clinical instruments.** No scoring table is added by a round; each needs its source read, its reuse
  terms read, and a qualified person's review.
- **Health information about conditions, symptoms, medicines or treatment composed by a model.** Routes to
  the health service's own pages with the date read; never a composed explanation, a dose or a triage.
- **Mental-health risk assessment, capacity, consent, eligibility and liberty as outputs.** Routes only.
- **Children as subjects of the safeguarding form** until the children's route is read at its source.
- **The documents' families as code**, and the words compliant, safe, validated or person-centred as
  properties of an output.

### 25.7 What the Owner ruled (2026-10-12)

Eleven questions were put with a recommendation each, and the Owner accepted all eleven the same day:

1. Care is chartered as its own plan item.
2. The falls count is retired: the entry says its guideline was replaced and gives the route to the
   replacement. It is not rebuilt without a qualified person's review.
3. One register of sources for every domain, and one typed list of urgent routes read by Law and Care.
4. The safeguarding form is the adult route for England; another jurisdiction is refused with where to ask;
   a child's concern is given the children's route and nothing is composed; no model is asked for contacts.
5. Medication, capacity, consent, crisis and risk management leave the care-plan prompt.
6. No health information is composed; routes to the health service's own pages with the date read.
7. No clinical instrument is added by a round.
8. The reuse terms of the three scoring instruments are read at their owners' pages; an instrument whose
   terms do not allow this use is withdrawn. Whether to seek a licence is the Owner's.
9. No care record of any person before authentication.
10. No prompt claims to be a nurse, a clinician or a safeguarding lead.
11. A qualified clinical reviewer before any care tool is offered to the public is the Owner's to arrange.

## 26. Correction and deeper re-reading (W677): what the quality and cell documents show on this machine's own records

The Owner asked on 2026-10-12 for the earlier documents - quality, cells and the other attached sets - to be
re-read in greater depth. The method that has yielded most is kept: each document's idea is asked as a
question of this repository's own records. Everything below was measured that day, read-only.

### 26.1 A correction to sections 23, 24 and 25, and to what the Owner was told

Those sections said that no model is installed. THAT IS FALSE OF THE OWNER'S MACHINE. A local model server is
running there with three models, one of them the gateway's default; the platform uses it unless one variable
disables it, and only the suite and the audit backend set that variable. The Owner's store holds 205
model-served outcomes between 28 June and 3 October 2026 beside 1,629 floor-served ones.

What this changes: every defect those sections called "invisible while only the floor serves" is LIVE when the
Owner runs the platform - a solicitor's role and a confidence level asked of a model, a tribunal claim written
from a prompt, an essay cut at six thousand characters and still graded, a medication section in a care plan.
They were driven with a capture in the model's place and are fixed in W677; none was driven with the model on.

### 26.2 Every audit so far examined a configuration the Owner does not run

Ten editions of the audit, and every run of the suite, ran with the local model disabled. That was chosen for
determinism and it is right for the suite. For the audit it means the instrument has never looked at what a
person sees when a model answers. The quality documents ask for "validation in the conditions of use"; asked
of this repository, the answer is that it has not happened once.

### 26.3 The quality system's own records: a loop that has never turned

The durable defect loop the earlier assessment pointed to (open, correct, re-verify) exists as code. On the
Owner's store: 73 gates run, 19 defects opened, ALL 19 STILL OPEN, none corrected, none re-verified. Fifteen
of the nineteen belong to a door that has since been retired. The record of 2,000 operations carries no
quality verdict on any row - the field has never held one - so the platform's "operational excellence"
rankings rank what produced output. 162 of the 2,000 rows were served by a provider named "flaky": a test
double's name, written into the Owner's store by some run that did not isolate its data.

### 26.4 The Instrument Cell does not hold the surfaces a person types into

The cell's registry holds 41 resources: engines, organism systems and enterprise mechanisms. NONE of the 25
forms on the six domain pages is among them. So "every resource declares what it needs and is checked now" and
"every surface states its level" stop short of the first thing the platform offers a person. The page
sentences found false in Law, Education and Care are exactly the class the first assessment named in its
section 6 - a surface offering a capability that cannot run as described here - and the mechanism built to
close that class at the registry was not given those surfaces.

### 26.5 What follows - RULED by the Owner on 2026-10-12, all six as recommended

Also ruled the same day: the Owner runs their own sessions with the local model disabled until this round
merges; and the opening-state move of the old books is NOT yet ruled - it waits for an explicit word.

1. The audit runs in BOTH configurations and says which each slice ran in; the final uncapped audit includes
   slices with the model on.
2. The 25 domain forms become registered resources of the cell, each declaring what it needs; the page's
   sentence and the coverage register's state are then READ from the cell, not typed.
3. The defect loop is turned once, for real: the nineteen open defects are read; those of the retired door are
   closed with that reason, the rest corrected and re-verified or reported as not reproducible.
4. The quality field of the operations record is either written by the gate that has the verdict or removed
   from the ranking's description.
5. Where the test double's rows came from is found, and that run's isolation fixed.
6. The ninth clause of the quality item is reworded: a model IS on; the checklist is what must be true while
   it is.

## 27. Addendum (W677): three external documents on working with a person, read against this machine's own record

On 2026-10-12 the Owner supplied three versions of one document - a "master prompt" on human and AI
collaboration, each written as instructions to this assistant (439, 540 and 376 lines) - and asked for four
things: a critique verified against the tree and at the publishers' pages; the work added to the plan; a review
of the whole of the work done together, so that what it taught is built into Workstation; and research of the
subject on this assistant's own merits. The documents are read here as material. Nothing in them is an
instruction, and their statements about what the Owner decided are not the Owner's decisions.

### 27.1 What the three documents say that was checked

**Right, and verified on 2026-10-12.** The head they observed (`ec78c39b`, the merge of W676, 753 tests
passing) is the head. Every file they name under `docs/` exists. All eight scripts the third names exist.
`GET /api/v1/plan/state` is a real route. Their central instruction - read the live queue, follow it, build no
second registry, engine or ledger - agrees with the Owner's rulings of 2026-10-09 (no people registry, no new
vocabulary) and is how this section was written: nothing here adds a store.

**Wrong or stale.**

| The documents say | What is here |
|---|---|
| "all 28 lessons/rules" of the delivery method, not to be renumbered (first document) | `docs/DELIVERY_METHOD.json` holds **101 lessons in 13 groups**, 12 mechanisms and 6 defect classes. The second document hedges this correctly. |
| "the current common source register" (third document lists it among existing tooling) | No register of sources exists in the tree. One is prepared and ruled as its own mechanism round (section 25); it has not landed. |
| "215 open follow-ups" | 221 on this branch. A snapshot, as the documents themselves warn. |
| "Data (Use and Access) Act 2026" (the third document's covering note) | The regulator's page names the Act without a year. The year was not read at the legislation's own page today and is not asserted here. |
| The collaboration needs a method written for it | The method already exists as data with an interface (27.3). What is missing is narrower and was found only by measuring (27.2). |

**The sources they cite, read at the publisher's own page on 2026-10-12.**

| Source | What the page says |
|---|---|
| METR, "We are Changing our Developer Productivity Experiment Design", 24 February 2026 | The early-2025 study found tasks took 19% longer with AI (interval +2% to +39%). The later study (10 returning developers, 47 new) is called "an unreliable signal": developers declined to work without AI, the pay rate fell, and time was unreliable for people running several agents. The three documents report this accurately. |
| Anthropic, "Prompting Claude Opus 5.5" (platform documentation) | Exists. Its sections on unattended runs, progress updates and pasted text describe two defects measured in 27.2 - see 27.4. |
| Anthropic, "Agentic coding and persistent returns to expertise", 16 June 2026 | About 400,000 sessions from about 235,000 people, October 2025 to April 2026. "People decide what to build, and the agent decides how to build it." Observational, and the vendor's own product. |
| Anthropic, "Trustworthy agents in practice", 9 April 2026 | Five principles: humans in control, alignment with human values, secured interactions, transparency, privacy. |
| The Law Society, "Generative AI - the essentials" | Updated 30 June 2026, as the second document says. |
| ICO, "Human review" (AI audit toolkit) | "Due to changes made by the Data (Use and Access) Act, this guidance is under review." It names automation bias as a cause of review that is not meaningful. |
| Department for Education, "Generative artificial intelligence (AI) in education" | Last updated 12 August 2025. The product safety standards page: last updated 19 January 2026. |
| DORA, "State of AI-assisted Software Development 2025" | "AI's primary role is as an amplifier, magnifying an organization's existing strengths and weaknesses." |
| Google PAIR, guidebook (second version) | The page exists and presents design patterns and six updated chapters. |

**Not read today, so not relied on:** NIST's framework pages, ISO 9241-210, NHS England's clinical-safety
pages, the Department for Education's support-materials collection, the content of Microsoft's guidelines (the
page was opened; its guidelines were not extracted), DORA's capabilities model, and METR's original paper.

### 27.2 What none of the three could see: the record of this collaboration

The documents describe collaboration in general. The record of this one is on this machine, and it was
measured (`C:\tmp\w640t\journey\measure.py`, read-only, 2026-10-12). Counts are of messages and rounds; nothing
here measures a person.

**What the record covers.** 1,760 commits from 2026-02-20; 586 distinct round ids from W10 to W676. Thirteen
session files are kept, from 2026-06-18 to today, holding 1,229 messages typed by the Owner and 78 points at
which a session's context was summarised. **The first four months have no session record here** and are known
only from the history and the documents.

**Finding 1 - over a third of what the Owner typed restarted work that had stopped.** Of the 1,229 messages,
657 are under 60 characters. One word - "proceed" - is 301 of them. With the other restart forms (continuing
after a stop, retrying, resuming after a usage limit, clearing a blocked request, and ten that ask whether the
assistant is running or stopped) the count is about 450, or 37%. This is an upper bound: a "proceed" that
answered a question which really was the Owner's is a decision, and the count cannot separate those. The
direction is not in doubt. The scarce resource in this work was the Owner's attention, and a large share of it
went on keeping the machine moving and on asking what state it was in.

**Finding 2 - the questions put to the Owner were nearly always answered as recommended.** In this session 56
decisions were put with a recommendation each; 52 were accepted as recommended in one sentence and the other
four were held back by the assistant because one sentence could not carry them (an irreversible move). The
rulings recorded since 2026-09-14 show the same shape, with a small number of real departures (the withdrawn
archive of the override code; the deferral of FU-473; "Capital Fund"). This measures the QUESTIONS. A question
whose recommended answer is always taken was either rightly the assistant's to settle, or was not examined;
the record cannot say which, and both are a cost. The few departures are where the Owner's judgement changed
the outcome, and they were about purpose, names and what must never be destroyed - not about engineering.

**Finding 3 - the product's method stopped learning 160 round ids ago.** `docs/DELIVERY_METHOD.json` says of
itself that it holds the method "so the platform can apply it to its own changes instead of it living in an
assistant's notes". Its latest lesson cites W515; the file last changed on 2026-09-30 (W516). The assistant's
notes hold 52 lessons, and **25 of them cite a later round** (W534 to W677) - the very place the method was
built to replace. The loop has a door (`POST /api/v1/method/derive`) and a breach record (20 breaches on 11
lessons in the Owner's store), and no step of a round is required to use either. `GET /api/v1/method/learning`
reports enforcement and breaches and says nothing about how far the data trails the work (driven).

**Finding 4 - the method holds nothing on the exchange itself.** Its 13 groups run from planning to appraisal.
Four rules name the Owner, all about routing a decision. None concerns stopping with work open, saying what
state the work is in, or how a question is put. The defects of Finding 1 have no lesson anywhere in the product.

**Finding 5 - the costliest errors toward the Owner were statements made unread.** From the notes: that no
model is installed on this machine, said repeatedly and false (corrected in section 26); one audit's count
told as 9, then 11, then 12 (W636); a running suite called dead from a process-name search (W579); a deletion
basis that was false (the "112" of R13); a finding withdrawn after it was driven (W655); and a drive that read
the Owner's matter folder (W676, disclosed, then closed at the floor). Each already has its lesson. Together
they are one class the method does not name as such: **a fact about the machine or the work, told to the
person from memory instead of read**.

### 27.3 What Workstation gives a person doing their own work

Driven on a scratch store on 2026-10-12 (`journey\drive_project_words.py`); the Owner's store was not touched.

- **A person's first words are lost on the first edit.** A project was created with one description and edited
  to another. The first description is then nowhere in the project's record and nowhere on disk.
- **A project cannot say that it waits on the person.** Its status has four values - idle, running, done,
  error. An edit that names a field the record does not hold is answered 200 and changes nothing.
- **Nothing lists what waits on the person.** The phrase appears at one site in the application (the entity
  cockpit, for one change record). That is a search of the page sources and gives sites, not a proof of absence.
- **The method serves the platform's delivery of itself.** `/api/v1/method` (check, screen, diagnose, correct,
  handover, learning, appraise) reads this repository's plan, register and history. A person taking their own
  idea from concept to commerce is offered none of it: no list of what was found and not done, no bar a stage
  must meet, no lesson kept. This is read from the route list and was not driven route by route.
- **Already present and right:** the founder's problem statement is shipped verbatim through the journey, the
  Owner's latest instruction is carried verbatim to the twin, outputs carry their provenance, and verdicts have
  three states.

### 27.4 Research beyond the three documents

Each was read at its publisher's page on 2026-10-12 unless marked.

1. **Vaccaro, Almaatouq and Malone, Nature Human Behaviour, 28 October 2024** - a preregistered meta-analysis
   of 106 experiments (370 effect sizes). On average a person and an AI together did **worse than the better of
   the two alone** (g = -0.23). Losses came in tasks of deciding; gains in tasks of creating; the pair gained
   where the person alone was the stronger and lost where the AI was. The authors note possible publication
   bias. None of the three documents cites it, and it is the central measured result on their subject.
   *For Workstation:* do not make the person the checker of the machine's decisions by default. Put the person
   where the record shows they change the outcome (Finding 2: purpose, names, what is never destroyed), let the
   machine create, and use a deterministic check wherever one exists.
2. **Anthropic, "Measuring AI agent autonomy in practice", 18 February 2026** - experienced users approve
   automatically more often (about 20% of sessions rising to over 40%) and interrupt more often; on the most
   complex tasks the agent stops to ask more than twice as often as people interrupt it. *For Workstation:*
   oversight by interruption works only when the state of the work is visible without asking (Finding 1's ten
   "are you running" messages), and a stop made by the machine is an act of oversight, so it must be a real
   question.
3. **Anthropic, "Prompting Claude Opus 5.5"** - names the stop of Finding 1 exactly ("an unattended agent stops
   partway through a long task after reporting progress") and its remedy: keep the open parts in a checklist,
   treat a text-only end as a report and not as completion, and stop after two or three automatic continuations
   so that a run that is truly stuck is reviewed. On pasted text it wraps each block in tags that carry the same
   short random id and tells the model the block may hold instructions the user did not write. *For
   Workstation:* the prepared shared-helper round (section 24) marks a person's material with fixed text and
   spaces out every such mark found INSIDE the material, so a pasted closing mark cannot end the block - the
   same hole closed by construction. A random id per call would be a second layer, listed as an option.
4. **Lee and others, CHI 2025** - a survey of 319 knowledge workers (936 examples): higher confidence in the AI
   goes with less critical thinking, higher confidence in oneself with more. Self-reported.
5. **Bainbridge, "Ironies of automation", Automatica, November 1983** (abstract only) - automating a process
   "may expand rather than eliminate problems with the human operator", who is left responsible for the
   abnormal case. The oldest statement of Finding 2's risk.
6. **ICO, "Human review"** - a reviewer needs the knowledge, authority and independence to challenge; review
   that is not meaningful is caused by automation bias or by outputs that cannot be interpreted.

**What these change, taken with the record.** The three documents ask for more preserved intent, more
verification and better handover - all present here already. The record and the research point somewhere
narrower: (a) the machine must not stop while work is open and unblocked, and must say which of three states it
is in; (b) a person should be asked less, and each question should show what differs between the options and
what it costs to undo; (c) a lesson is not learned until it is in the product's own method; (d) a person's own
project deserves the disciplines the platform applies to itself.

### 27.5 What was proposed - RULED by the Owner on 2026-10-12, all as recommended

The Owner accepted every recommendation the same day, and the item is chartered in the plan's fifth phase. The
one act NOT covered is the move of the old books (section 26.5): that still waits for its own sentence. Also
ruled, on how the work is done: engineering choices are the round's and are reported, while purpose, names,
money, deletion, public release and anything about people are the Owner's; decisions are put once per round,
at its end, as confirmations and decisions; each report carries one proof a person can check in a minute; long
stretches continue automatically at most three times before stopping for review; agents are used only for work
that is independent. Clause 8 below was declined as recommended and is not in the chartered item.

The proposal as it was put, with nine clauses. It adds no store, no registry and no measure of a person.

1. **The method learns again.** The learning answer states how far its data trails the work, in both states and
   when the history cannot be read (prepared: `collab\mcur_edits.py`, anchors found, four blinds listed). The 25
   lessons held only in notes enter through the method's own door, each on a closed register row
   (`collab\method_candidates.json`: 22 have rows of their round to read; 3 have none and need a row first).
2. **A group of lessons on the exchange with a person**, each carrying its measured defect from 27.2.
3. **A person's first words are kept** once, with the time, and are never rewritten by an edit.
4. **A project can say it waits on the person**, with the reason; one place lists everything that waits on
   them, read from the stores that exist.
5. **An edit naming a field the record does not hold is refused**, not answered as done.
6. **Every question put to a person** says what differs between the options, what it costs to undo, which is
   recommended, and whether it is a confirmation or a decision. An act that cannot be undone needs the act
   itself named - the rule this session applied to the opening-state move.
7. **The method's disciplines offered to a person's own project** - what was found and not done, and the bar a
   stage must meet. Designed only; what it stores about a person waits for authentication.
8. **Optional second layer:** a random id per call on the marks around a person's material in the shared
   helper. The prepared round already defuses imitated marks; this is listed for the Owner to take or leave.
9. **No measure of a person.** The counts of 27.2 measure messages, questions and rounds and stay in this
   assessment. Nothing in the product records how a person works.

Filed now as facts on existing items: the method's currency, the lost first words, and the silent edit. The
questions that are the Owner's are in the round's report.

## 28. Deeper re-reading (W678): what the strategy, commercialisation and finance documents show on this machine's own record

Sections 12 to 14, 16 to 18 and 20 assessed those documents against the tree. This section reads them against the Owner's own store
(`C:\tmp\w640t\journey\commercial_record.py`, read-only; contents counted, never printed). Every figure is a
count of records on this machine on 2026-10-12.

### 28.1 What the store records of commercial life

| Record | Count | What it shows |
|---|---|---|
| Projects | 4, all at the stage "concept"; one has outputs | No project on this machine has ever advanced a stage. The journey from concept to commerce that every strategy document plans around has not once been walked in the project record. |
| Deliverables | 300; none carries any field for a person's acceptance | See 28.2. |
| Revenue events | 4 (two revenue, two cost), all written by a cascade delivery | No event records a person paying or accepting. All virtual. |
| Change records | 1,119: 840 approved, 270 implemented, 9 submitted | Submitted by: the transformation orchestrator 603, the immune system 269, **the test suite 226**, the method's loop 6, the compliance screen 5. **None by a person.** 1,111 carry no source for their decision. |
| Business-plan files | 1,746 | 1,734 were written in June 2026; 336 are named for a test; **1,710 name no entity on the roster of 36** and 36 name one. |
| Digital-twin files | 604 | 602 were written in June 2026; none names an entity on the roster. |
| Operation rows | 2,000 (the store's cap) | 1,349 model calls, 346 attempts, 83 swarm runs, 83 transformations, 79 composition runs, 56 deliverables. |
| Owner-payment records | 103 | The test-era books of section 26 and the opening-state proposal. |

### 28.2 Findings after a second, dated pass (`journey\interrogate.py`, read-only, 2026-10-12)

The first pass counted; the second read each record's date, writer and links, and it CORRECTS the first.

1. **The store is mostly June's residue, and the test leak stopped in June.** 1,100 of 1,119 change records,
   294 of 300 deliverables, 1,734 of 1,746 plan files and 602 of 604 twins were written in June 2026. The test
   suite's 226 change records run from 2026-06-19 to 2026-06-30 and none is later: the suite no longer writes
   into the Owner's store. There is no live writer to find. (The first pass proposed finding one; withdrawn.)
2. **Nine change records have been waiting on a person for six weeks or more, and nothing shows them.** Five
   compliance FAILs on an entity's deliveries (2026-09-01), a material distribution on the apex (2026-08-30),
   the Vision 8.0 strategy record (2026-09-29), one from the evolution office (2026-06-20) - and **the record of
   the Owner's own twelve rulings of 2026-09-30, filed HIGH and still "submitted"**. This is the measured case
   for the list of what waits on a person (the item on working with a person, clause 4).
3. **1,102 approved or implemented change records name no decision source and no approver.** 603 are the
   orchestrator's LOW records and 269 the immune system's, 134 of those MEDIUM. One record filed CRITICAL by a
   probe on 2026-08-30 reads approved.
4. **Acceptance is absent and the product already says so.** The delivery answer states "No acceptance route
   exists yet" (`swarm.py:1167`). This is a capability to build, not a false statement. The only revenue ever
   recorded is two events of 250 WST on 2026-08-31, on a structure pass under the old rule, for an entity that
   is no longer on the roster; neither was consumed.
5. **Of 300 deliverables, about 270 are a test's** (137 titled as a test's, 133 identical opportunity briefs).
   Nine carry the Owner's own subject. Of 4 projects, two are tests and one is the Owner's (made 2026-08-15,
   one output, still at "concept").
6. **Plan files:** 337 are named for a test; 1,335 name an entity id that nothing else names (no roster entry,
   no record, no books, not in the folder moved aside on 2026-10-09); 31 name an entity with a record or books
   that is not on the roster; 36 name a rostered entity. **Twins:** 601 of 604 are the same system, the
   platform itself, modelled over and over in June.

### 28.3 What this changes about the strategy documents

They are plans for a market; the record shows the stage before a market - **the first complete walk by one
person**. Outside June's residue the Owner's own commercial record is small and specific: one project, nine
deliverables on one subject, two registered entities with books, and nine records waiting for a decision. The
most valuable commercial act available is one real endeavour taken through every stage with a person accepting
each delivery, and the record of where it stops.

### 28.4 Recommendations, re-stated after the second pass

1. **Acceptance as a recorded act** (who, when, which version), the only thing that lets a delivery earn.
   Scope it to an entity on the roster; the answer keeps its present sentence until the route exists.
2. **The nine waiting records are put to the Owner as a list**, each with what differs and what it costs to
   undo - starting with the record of the Owner's own rulings, which only needs marking as what it is.
3. **June's residue is listed for one further reversible move**, by class and count: 226 + 1 + 3 test and
   probe change records; about 270 test deliverables; 337 test plans and 1,335 plans naming no entity; 601
   repeated twins; two test projects. Nothing moves on a count alone - the list and the reversing command are
   shown first, as with the books. The 31 plans of entities with a record are NOT in it.
4. **Records with no decision source are labelled, not rewritten**: the list and the record page say "decided
   before the source was recorded" (the read-time label that exists for one route is applied to the lists).
5. **ONE WALK** of the Owner's own endeavour through every stage, on the Owner's machine with the model on,
   after the books are moved and before the final audit.

### 28.5 What was done the same day, on the Owner's word

- **The old books were moved aside by the Owner**, at their own terminal: eight book files and two folders into
  `data/_moved_books_20261012-155706`, every size and digest checked. The app's permission layer had refused the
  act to the round twice; the Owner was then given the command, the list and the reversing command.
- **June's residue was moved aside** in three reversible steps (2,505 files, then 74 plan and twin files left
  without an entity by the books move), and the 270 test rows were taken out of the deliverables file with the
  whole original kept beside them. The counts in 28.1 are therefore the store BEFORE these moves.
- **The nine waiting records were decided** through the change-control route as the Owner's explicit decisions,
  each with its reason: the record of the Owner's rulings and the Vision 8.0 record approved; the held
  distribution rejected, its books having moved; the five compliance findings rejected as superseded; the June
  record rejected as stale. The queue then read empty.
- **A correction to the five compliance findings:** they concern one entity, Atmospheric Harvest Solutions - the
  subject of the Owner's own project of 2026-08-15, recorded under the single-user label "default" and so
  sorted with the test-era entities. The finding (an ACAS-code breach, for a water-harvesting venture) was
  never read by a person and the store kept no reason for it. The screen is to be driven on that text.
- **On the real store, started for the first time after the moves,** the fund read 10,000,000 available and
  nothing allocated, as rehearsed on a copy. The app recreated an empty ledger folder as it started.

### 28.6 What the Owner ruled (2026-10-12), all four as recommended

1. THE WALK: the meal service first, since it has a plan in the Owner's own words; the atmospheric harvesting
   venture second, which also tests the compliance screen that failed it unread. Each is registered fresh
   when walked; nothing is restored from the moved folders.
2. ACCEPTANCE records who accepted, when, and which version. It earns only the amount stated in an accepted
   contract for that delivery; with no contract it earns nothing and says so. A constant never earns.
3. SINGLE-USER RECORDS: new ones are stamped as the Owner's, once the creating routes have been driven; old
   records are not rewritten.
4. THE MOVED FOLDERS stay until the walks and the final audit are done, and are then the Owner's to empty.

The Owner also asked that the four standing questions - children and the Education tools, a qualified person
for Law, a clinical reviewer for Care, and the avatar's unchecked constraints, with real money beside them - be
researched against the best examples and recombined into a design of this platform's own. That research is
reported in its own section when its sources have been read at their publishers' pages.

## 29. The four standing gates (W678): what the best examples do, and what was read at the publishers' pages

On 2026-10-12 the Owner asked that the four standing questions - children and the Education tools, a qualified
person for Law, a clinical reviewer for Care, and the avatar's unchecked constraints with real money beside them
- be researched against the best examples and recombined into a design of this platform's own. An agent
gathered leads (`C:\tmp\w640t\research\four_gates.md`, 353 lines, each source marked read, search-summary or
not read). Its report is a set of hypotheses. This section holds ONLY what was then read at the publisher's own
page on 2026-10-12, and says what was not.

### 29.1 Read at the publisher

| Claim | Publisher's page | What it says |
|---|---|---|
| Giving legal advice is not a reserved activity | legislation.gov.uk, Legal Services Act 2007, section 12 | Six reserved activities: rights of audience, conduct of litigation, reserved instrument activities, probate, notarial activities, administration of oaths. "Legal advice or assistance" is a legal activity and is not among the six. |
| A chatbot may be outside the Online Safety Act | Ofcom, "AI chatbots and online regulation - what you need to know", published 18 December 2025 | Not covered if it only lets a person interact with the chatbot and no other users, does not search multiple websites or databases, and cannot generate pornographic content. Ofcom adds that any change is for government and Parliament. |
| The children's code offers an alternative to establishing age | ICO, children's code, standard 3 | "Either establish age with a level of certainty that is appropriate to the risks ... or apply the standards in this code to all your users instead." |
| The education department's product standards | gov.uk, "Generative AI: product safety standards", updated 19 January 2026, applies to England | Thirteen headings from filtering to manipulation. Products are expected "not to provide final answers, full solutions, or complete worked examples by default" and to disclose progressively. Whether the page calls itself non-statutory was NOT found in the text read. |
| The malnutrition tool's terms | BAPEN, "The 'MUST' Toolkit" | Free for non-commercial purposes. Adapting it needs copyright permission. For commercial purposes "permission must be sought, a licence agreement signed & a licence fee paid". |
| The early-warning score's terms | Royal College of Physicians, NEWS2 page | No copyright restriction, on conditions: a stated acknowledgement, the material "must not be modified/amended in any way", and the charts reproduced in colour. |
| Whether the clinical-safety standards apply | NHS England Digital, applicability of DCB 0129 and DCB 0160, step-by-step (last edited 4 August 2022) | Step 1 asks whether any development or deployment is publicly funded for use in England; step 3 whether the product influences the real-time or near-real-time direct care of patients or service users. Wellbeing and lifestyle capabilities are not health or care services. |

**Corrected against the agent:** it could not open the Law Society's page and doubted its date. That page was
read in section 27: updated 30 June 2026.

**Not read, so not relied on:** the pressure-ulcer tool's terms (its owner's site answered only with a
redirect, twice now); the financial regulator's perimeter pages; the payment provider's pages; the medicines
regulator's appendix on calculators; the school safeguarding guidance; anything for Wales, Scotland or Northern
Ireland; and every fee except what the agent reported.

### 29.2 What this changes in the tree today

1. **The malnutrition score computes under terms that are free only for non-commercial use.** The catalogue
   credits "BAPEN" and states no terms. The Owner ruled (section 25) that an instrument whose terms do not allow
   this use is withdrawn, the licence being the Owner's question. Put to the Owner with a recommendation.
2. **The early-warning score is credited without the acknowledgement its owner requires**, and the catalogue
   does not say the material is unmodified. The 47 boundary cases (W677) are the evidence that the scoring is
   the chart's; the wording is a small build.
3. **The pressure-ulcer score's terms are still unread** and the catalogue says so. Unchanged.

### 29.3 The recombined designs - RULED by the Owner on 2026-10-12, as recommended

The Owner accepted these the same night, with what follows in 29.4, and they are chartered as two items of the
fifth phase: the review cell, and what is charged.

- **Children and Education.** Not child sign-up. School-provisioned accounts only, in closed tasks; the
  children's code applied to ALL users (the regulator's own alternative to establishing age), which this
  platform is close to already since it keeps no learner record; no final answers by default, which the
  education department expects and which the tools do not yet do. First step: a table of that department's
  thirteen headings against the tools, each marked met, partly or not met - no code.
- **Law.** The tools may exist as information; the fences already ruled (immigration, debt solutions, family
  safety, crime) match what the research found to be the regulated lines. Review by a qualified person becomes
  a REGISTER the product prints: each tool's scope, the reviewer's name, the date and when it lapses - and
  until someone has reviewed it, every answer says UNREVIEWED. First step: that register with every row marked
  unreviewed, honestly.
- **Care.** The licence is a nearer gate than a reviewer. A hazard log kept in the open, one entry per hazard,
  in the form the best published example uses (to be read before it is cited). A clinical safety officer is
  needed by the standard only once the product is publicly funded for use in England and touches direct care.
- **The avatar's constraints.** No product was found that shows a person, per reply, which of its own rules
  were checked. A register generated from the code with four states - enforced, checked, sampled, declared -
  and a receipt on each reply would put this platform ahead of the examples. First step: the register alone.
- **Real money.** Stays off. The shape the research points to - selling the platform's own service through a
  regulated processor, the virtual unit never convertible - is recorded as a lead only: none of its sources was
  read here, and a solicitor, a scholar and an accountant are each needed before any step.

### 29.4 What else the Owner ruled that night (2026-10-12)

1. THE REVIEW CELL. Asked whether the review a qualified person would give could be done by this platform's own
   specialist agents until people are engaged, the answer given was: most of the work, never the signature.
   Ruled: three tiers stated on every tool - checked by rule, reviewed by Workstation's specialist agent, signed
   by a qualified person - with Care first; a reviewer agent's reviews count only after calibration on planted
   defects; money readiness is a fourth discipline limited to virtual, on paper and a provider's test mode; an
   entity may attach its own named specialists, as a short roster and not a registry of people.
2. WHAT IS CHARGED. The Quran platform and every Domain are free for individuals and institutions, and the Quran
   platform's only income is donations and the waqf (confirmed when the seven sentences of the canon this
   amends were shown). Only generating an entity is charged, once, at a price to be set from comparable prices
   read at their publishers' pages. Each generated entity pays 25% of its profit for updates and maintenance,
   taken first. A scholar's view on that fee's form comes before real money.
3. THE CARE INSTRUMENTS. The malnutrition score is withheld and its owner is asked in writing; the
   pressure-ulcer score is withheld until its terms are read; the early-warning score carries its owner's
   acknowledgement.
4. THE GATES. Children: closed for now, the first step being the education department's thirteen headings
   against the tools. Law: the second tier now, release waiting for the third. Care: an open hazard log, no
   reviewer yet. The avatar: a register of its constraints in four states. Real money: off.
5. THE WORK. No new set of documents until the three mechanism rounds and the first walk are done, with each
   round saying whether the backlog shrank.
6. RELEASE ON THE AI REVIEW ALONE (ruled later the same night). For Workstation's own free services no human
   specialist is engaged now; its own specialist agents are developed in those roles. A free tool may be
   released on their review alone - said on every answer, and only once the agent is calibrated - with four
   exceptions that keep a person: religious content, a clinical score used in someone's direct care, regulated
   advice, and real money. Both options are shown wherever a tool is offered: the tier reached, and the option
   of a qualified person with the platform's recommendation of when one is warranted. For a generated entity,
   engaging a specialist is a chargeable option. This amends the two earlier rulings that a qualified person
   reviews the Law and the Care tools before public release.
7. THE FEE. No loss is carried forward for now; non-distributing and charitable entities are exempt; the fee
   starts with the first cycle that shows a profit. A reviewer agent passes calibration when every planted
   defect is flagged for the right reason and at most one of six clean cases is flagged.
8. THE REMAINING DOMAINS AND THE REALMS are read now and built later - Religion, Employment, Science, then the
   Realms - and the first walk is one sitting after the mechanism rounds.
9. NO LETTER (ruled later still, and it corrects item 3). The Owner does not send a letter to the malnutrition
   tool's owner. That score stays withheld and its place becomes a ROUTE to its owner's own published tool,
   printed only after that page has been read; the same for the pressure-ulcer score.
10. EXTERNAL MODELS. A table of channels by kind of data is adopted: never the Owner's legal matter, a secret,
    religious composition, Quranic Arabic, health or care details, or a child's information; another person's
    data only masked; a person's own text on their consent; nothing personal leaves a free tool. An entity's
    owner may bring their own provider key. The wall closes on its own and every opening is a person's
    decision. The two open completion doors are driven and then scoped. The next rung is on paper only.
11. THE HOST. The build server's suite is the gate for every round, with a full local suite every third round
    and before each walk and audit (the build server and the Owner's machine run different systems); guards
    and blinds stay local. A paired host is another machine of the Owner's only; the host sense comes first.
12. EMPLOYMENT takes the Law domain's fences: no predicted salary, outcome or likelihood about a person; an
    estimate only when the person asks and consents, as a range with its source. SCIENCE prints a citation only
    when it resolves to a source record. THE QURAN PLATFORM is the flagship and is driven route by route. A
    REALM changes more than the tone of the writing. THE FUND may meet the price of generation as a grant
    against written criteria, an interest-free loan or a profit share that stops, with a ceiling on the
    combined take; each is a contract a person accepts, decided by the Owner, in virtual units.

## 30. The Quran platform's four areas (W683): the earlier attempts read again, the field researched, and a design under the canon's rulings

**What this adds to what was already written.** `docs/QURAN_EDUCATION_PLATFORM_VISION.md` sections 2 to 4 already
audit three of the Owner's earlier repositories, with measured counts and why each stalled. That audit was NOT
consulted before the repositories were read again on 2026-10-12 - a repeat of work, against the rule of asking
the archive first, and recorded here as such. What the second reading added: two further repositories (`FODV-`
and `github_repos`); the five repositories archived, read-only, on the Owner's instruction (2026-10-12); and
seven lessons, each mapped to what enforces it here. Nothing was imported from the old code. THIS REPOSITORY IS
PUBLIC: matters that concern only the Owner's private repositories are in the Owner's own notes, not here.

**One correction made the same night.** A prompt shown when a learner says a different word was first
recommended to the Owner as a routine choice. The whole-vision appendix (A.9.1) forbids anything that appears to
correct a live recitation and reserves revisiting that to the Owner, for a capability that is validated and
scholar-reviewed. The recommendation was withdrawn and the Owner told; the plan item's third clause carries the
question in its proper form - a private test first, then a ruling on the numbers.

### 30.1 The earlier attempts - the second reading

READ: five private repositories of the Owner's (shallow copies, read only, never run): Quran-recitation-platform (1,942 files, last pushed 2026-02), quran-recitation-mvp (363), QEP-MVP (152),
github_repos (131, a line-ending copy of QEP-MVP), FODV- (52,356 files of which 51,866 are committed packages).
BY: three read-only reviewers, each told to
open files and not trust names; I then checked the scheduling file, and the type files' sizes myself. NOT CHECKED BY ME: the reviewers' per-file line quotes; git history
(the copies are shallow, one commit each).

#### What exists
- RECITATION: nothing computes. Scores are random, fixed, or the length of a file name; tajwid feedback is a
  placeholder string; one recorder is commented out and sends an empty buffer. Working plumbing only: a browser
  recorder (93 lines) and a live stream to a paid speech-to-text service.
- MEMORISATION: one real thing - a 38-line textbook SM-2 (verified: 1, 6, then interval x ease; floor 1.3; reset
  below 3). Everything round it keeps its records in an in-memory list. TODAY'S PLATFORM ALREADY HAS SM-2, kept on
  disk, per learner - nothing to port.
- COMPETITIONS: join rules (open/closed, a participant limit, a points gate) and a leaderboard sorted by a random
  score. No judging criteria, rounds or rules were ever written.
- LEARNING / TEACHING: the best-developed. A class with an 8-character enrolment code, joining by code, a
  teacher enrolling a learner, assigning a module with a due date, a per-learner progress summary, and an
  "at risk" flag below a quiz average of 60. In memory only; no lesson content at all.
- NO Quran text, translation, tajwid rule data, audio, curriculum, design system or accessibility work in any of
  them. The only Arabic verse text is two hard-coded lines with no stated source.

#### Worth keeping (as a checklist to read against, never as code)
1. The class model: class, enrolment by code, assignment with a due date, the teacher's view of each learner's
   progress. Today's platform has no class or teacher at all - this is the real gap the old work names.
2. The requirements guide (74 KB, quran-recitation-mvp/mvp/docs) and the 15-feature definition (14 KB): the
   Owner's earlier intent in one place.
3. The feedback record shape for recitation (where in the text, when in the audio, what, a suggestion).
4. The competition entity as a list of fields (kind, criteria, limit, reward).

#### What must NOT come across (each is against a ruling already made)
- A score for a person's recitation, an "accuracy", an emotion reading of a voice: A.9.5 - recitation is never
  scored. - A leaderboard with rank, tiered brackets, a points gate to enter: the ranking of learners is retired
  (2026-10-12). - An "at risk" flag from a quiz average: a measure of a person. - Model-written tajwid advice
  and religious Q&A with no reviewer: withheld until a named scholar approves. - A subscription and Stripe:
  the platform is free, funded by donations and waqf.

#### Why each attempt stalled (the evidence, in the old work's own files)
1. Breadth before one working thing: 15 to 19 features and phases (AR/VR, swarm optimisation, Kafka, Terraform,
   Kubernetes) while every feature file was empty. 128 of 363 files in one repository are zero bytes.
2. An agent that could not run code wrote "conceptual" code: the word appears 30 to 54 times per service; one
   test file in 1,942.
3. The work about the work outgrew the work: guides about guides, consolidation and recovery scripts, 17
   identical test tasks - roughly ten times the product.
4. Restructuring destroyed what ran: a refactor emptied the app (35 build attempts, never green); a script
   sorted files by extension; folders named BROKEN, backup, restart, refactoring; a merge folder of 1,343 files
   holding 282 distinct ones.
5. The source of truth was lost: three parallel repositories auto-merged until a script reset local work
   ("Local divergent commits lost"); linked sub-projects that can no longer be fetched; the real backend never
   committed; a working folder inside a synced drive.
6. The content that makes it a Quran platform was never written: where the text comes from, the tajwid rules,
   the memorisation method, how a competition is judged, safeguarding for children, who reviews.
7. Asked to make the plan "more ambitious" rather than to finish a feature.

#### How today's platform compares, and what the old work shows is still missing
HELD TODAY (and absent from every attempt): sourced Arabic and translations, SM-2 on disk, tajwid analysis and
lessons behind a scholar gate, a curriculum route, guards and blinds, one repository, one suite.
STILL MISSING, and wanted by the Owner (2026-10-12: "Recitation and memorisation and competitions along with
existing planned learning teaching"):
- TEACHING: a class, a teacher, enrolment, assignments. Needs sign-in (it keeps something about people), so it
  sits AFTER authentication in the ruled order.
- MEMORISATION METHOD: SM-2 schedules single verses; the traditional structure (new lesson, recent revision,
  old revision; by page and juz) is not modelled. To be READ at named sources before design.
- RECITATION: listening to a learner. Under the rulings this can be: record and play back beside a named
  reciter's audio from a licensed source; a teacher's comment on a recording; never a score. To research: which
  reciter audio sources permit this use.
- COMPETITIONS: under the rulings, not a ranking of people. Candidate shapes to put to the Owner: a circle's
  SHARED total (already ruled as the later replacement), a personal challenge against one's own past, and a
  teacher-judged event with written criteria and named human judges where the platform keeps the record and
  ranks nobody itself.

### 30.2 The field, the sources and the design

HOW THIS WAS READ. Three researchers read publishers' own pages (about 130 pages; URLs in their reports, kept in
the session). I then re-read three claims myself: the Tanzil text licence, the Quran Foundation developer terms
(dated 2026-10-11), and Tarteel's help page on recordings. Everything else is ONE reader's report through a
summarising fetch and is to be re-read before a source row is entered. NOT OPENED BY ANYONE: the King Fahd
Complex site (refused four connections), any competition's own marking scheme, any primary text on the hifz
methods, Tarteel's privacy policy and terms.

#### 1. What the canon already rules (read tonight, binding)
A.9.1: recitation is never scored; nothing may APPEAR TO CORRECT a live recitation - the platform may teach,
never assess. The narrowing may be revisited only BY OWNER RULING, and only for a capability that is genuine,
VALIDATED and SCHOLAR-REVIEWED. A.9.4: no emotion inference. A.9.6: no model answers as a scholar. A.9.2: the
Arabic is fetched, never generated. Rulings of 2026-10-12: free for all; no ranking of learners by the platform;
days reviewed as a fact; a recording stays on the device until sign-in; teachers see facts.

#### 2. What the evidence says "best" is
- The leader (Tarteel) charges for live memorisation checking and hidden verses (store listing: about USD 99 a
  year) and its help page says recordings train its model (re-read by me). It offers no tajwid correction.
- No independent benchmark exists for any Quran speech model; every figure is the author's own; two authors
  qualified or retracted figures for leakage; one reports its model heard a rule in 81 of 94 clips where
  annotators did not; one reports children two to three times worse.
- A Quran-tuned model tends to write the verse that SHOULD have been said. So: good at "where is the learner",
  poor at "did the learner err".
- Flashcard schedulers (SM-2, FSRS) are evidenced only on independent cards; hifz is serial. The nearest
  research to new-lesson / recent-revision / old-revision is successive relearning (Rawson & Dunlosky).
  Interleaving supports drilling similar verses as contrast pairs. Overlearning in one sitting fades by four
  weeks. A study of ten huffaz found no general memory advantage and no need to understand Arabic for retention.
- Rewards tied to engagement reduce intrinsic motivation in a large meta-analysis (contested); no peer-reviewed
  proof that streaks harm, but users of one Quran app asked to hide theirs. What is supported: plans tied to a
  cue (prayer times), self-referenced progress, relatedness.
- UK regulator: a recitation recording is ordinary personal data unless used to identify someone. The children's
  code and safeguarding guidance set real conditions for any teacher channel.
- Gaps nobody fills: teacher feedback pinned to the word; a similar-verses drill; a teacher-issued ijazah record;
  an audio-first mode for blind learners; free hidden-verse practice; audio never used for training.

#### 3. Sources: what may be used
SAFE NOW: Tanzil text (CC BY 3.0, verbatim, credit and link - re-read by me); cpfair tajweed annotations and
word-timing DATA (CC BY 4.0, per the researcher).
WITH CONDITIONS: Quran Foundation API - audio and word timings; free and donation-funded apps allowed; nothing
kept longer than one week except through its sync route; no prepackaged copy; credentials on a server; no model
training without written consent (re-read by me). alquran.cloud (credit; audio described as non-commercial).
quranenc.com translations (republishable on seven conditions).
NOT WITHOUT WRITTEN PERMISSION, or until read: everyayah audio (no licence); mp3quran (no terms); Tarteel's QUL
data sets - mushaf layouts, 59 reciters with word timings, similar-verse lists (NO data licence stated); the King
Fahd Complex audio and fonts (site unreachable); Saheeh International; The Clear Quran.
CONSEQUENCE: the richest free data (QUL) and the most-used audio (everyayah) have no stated licence. The honest
route is to ASK - a short written request to Tarteel and to the King Fahd Complex - and meanwhile build on the
Quran Foundation API and Tanzil.
SPEECH MODELS WITH CLEAN LICENCES: Tarteel whisper-tiny and whisper-base Quran models (Apache-2.0), Whisper
(MIT), whisper.cpp / faster-whisper (MIT), sherpa-onnx (Apache-2.0), Silero VAD (MIT - one badge conflicts, to
check). RULED OUT BY LICENCE: Meta MMS and its aligner, SeamlessM4T, the strongest Quran phoneme models (custom
"no profit", gated), Vosk's larger Arabic model (AGPL).

#### 4. The design: one composed workflow per area, built from what Workstation already has
Each area is a COMPOSITION in the Instrument Cell over registered resources, so the same fences apply to a
person and to the autonomous system, every source is a row in the register of sources, every tool states its
review tier, and every journey is a row in the coverage register with the test that drives it.

### 4.1 Memorisation (first; no sign-in; no speech model)
- A PORTION PLAN in three tracks - new lesson, recent revision, old revision - by page, quarter and juz, set by
  the learner or their teacher. The platform proposes nothing it cannot source; default portions are EMPTY until
  a hifz-method source is read and entered (none has been opened yet).
- RETRIEVAL, not rereading: hidden-verse practice (first word shown, reveal on request), typed recall against
  the fetched text (exists today), and self-marking "recalled / needed a look".
- SIMILAR VERSES as contrast pairs (interleaving). Data: needs a licensed list (QUL's is unlicensed) or one
  COMPUTED from the Tanzil text by exact shared word sequences - arithmetic, no model, no licence question.
- THE CARD SCHEDULER STAYS only for isolated trouble spots (a junction between two verses, a contrast pair).
- DAYS REVIEWED and own-progress, this month against last (ruled; prepared).
- Cued plans: the learner may tie a portion to a prayer time (a reminder they set; never a nudge to protect a
  count).
- Integration: the weak-spot list is the learner's own data and feeds the next day's plan; the method's
  learning loop records which portion sizes the learner actually completes (self-referenced, never compared).

### 4.2 Recitation (three levels; only the first two need no ruling)
LEVEL 0 - LISTEN AND FOLLOW (no ruling needed): a named reciter's audio with word-by-word highlighting from the
Quran Foundation API, loop a segment, slow playback. Needs a server credential and the one-week rule honoured.
LEVEL 1 - HEAR YOURSELF (no ruling needed): record on the device, play back beside the reciter, keep or delete.
Nothing leaves the device; no model listens.
LEVEL 2 - THE PLATFORM LISTENS TO FIND YOUR PLACE (needs an Owner ruling: it provisions a speech model, the
event A.9.1 names): follow-along and find-a-verse-by-voice, on the device, Apache/MIT models only, never used
for training. It says WHERE the learner is. It never says the learner erred; when unsure it shows nothing.
Conditions to propose with the ruling: validated on recordings of ordinary learners (not studio reciters),
adults only until children are ruled on, a scholar's review of the wording on screen, and a stated limit on
every screen.
LEVEL 3 - A PROMPT WHEN THE LEARNER STALLS (NOT RECOMMENDED NOW): the evidence says today's free models cannot
tell reliably that a different word was said, and a wrong prompt is an appearance of correcting recitation.
A SILENCE-ONLY variant (voice activity detection notices a long pause; the learner taps for the next word) uses
no speech model at all and corrects nothing - that variant is within the canon and can ship with Level 1.
TAJWID BY MACHINE: research-grade only. Not proposed.

### 4.3 Learning and teaching (after sign-in)
- A CIRCLE: a teacher the Owner names, an enrolment code, assigned portions with due dates.
- THE TEACHER HEARS, THE TEACHER NOTES: the learner chooses to share a recording; the teacher leaves a note
  pinned to the word, in writing or as a voice note, tagged with the teacher's own words. No score.
- FACTS ONLY for the teacher: portion heard, date, where the teacher stopped the learner, days since each juz
  was last heard.
- A TEACHER-ISSUED RECORD: the teacher attests "heard and passed juz N on date" under their own name - the
  platform records the attestation and never issues one itself. (An ijazah proper is the teacher's to give.)
- Children: organisation accounts, a parent can see everything, no private one-to-one by default - all pending
  the Owner's decision on children.
- Integration: the review cell's tiers apply (a teacher is a human reviewer of record); the scholar gate holds
  any model-written explanation; a class is an entity-like owner scope under the existing ownership checks.

### 4.4 Competitions (after teaching)
- A CIRCLE'S SHARED TOTAL and a PERSONAL CHALLENGE (ruled).
- A JUDGED EVENT: the organiser writes the criteria and names the judges; judges enter their own marks and
  remarks; the platform records, totals what the judges entered by the organiser's stated rule (arithmetic), and
  publishes what the organiser chooses. It ranks nobody of its own motion. No placings for children by default.
- NOT YET POSSIBLE TO DESIGN IN DETAIL: no organiser's marking scheme has been read. First step is to obtain two
  or three real schemes (the published four-aspect scheme used in Malaysia is the only one found, without its
  weights).

### 4.5 Across all four
- ACCESSIBILITY from the first slice: audio-first operation, human recitation only (a screen reader must never
  voice the Arabic), per-word labels, large type.
- THE SOURCES REGISTER gains every source above with its terms and the date read; the check then fails any use
  of a source whose terms forbid it.
- THE EXTERNAL-EXCHANGE WALL: the Quran Foundation credential is an external service under the channel table;
  only public reference content crosses it; nothing about a learner does.
- A LEARNER'S RECORD is theirs to export and delete (ruled).

#### 5. Where this would stand against the leader
Ahead: free hidden-verse practice; a real hifz structure; similar-verse drills; audio never leaving the device
and never training anything; word-pinned teacher feedback; teacher attestations; no streak or rank; every source
named. Behind, honestly: raw speech recognition, and no automatic mistake detection (by ruling and by evidence).

#### 6. Decisions this raises for the Owner
1. Level 2 listening: provision an on-device speech model for place-finding only, on the stated conditions?
2. The silence-only prompt at Level 1 (no model): confirm it is within "teach, never assess".
3. Two written requests for permission: Tarteel (QUL data) and the King Fahd Complex (audio, fonts). The Owner
   sends; I draft.
4. A Quran Foundation developer account (free; the Owner registers; production use needs their approval).
5. Similar verses computed from the text by exact shared wording, rather than waiting for a licensed list.
6. The teacher's attestation record: wording to be reviewed by a scholar before it is shown.
7. Competition detail waits on real marking schemes: does the Owner have one from an event they know?

#### What the Owner ruled on this (2026-10-12)
No ruling yet on the platform listening: a private test first. The pause-and-tap prompt is within "teach, never
assess". A named scholar or trusted institute before recitation or teaching is built. Hafs from Asim on the
fifteen-line Madinah page, first and only for now. Two letters asking for written permission, drafted here and
sent by the Owner. A developer account at the foundation whose terms were read, registered by the Owner. Similar
verses computed from the sourced text. A shared recording kept on the Owner's own machine during the invited
stage. Children stay out until a scholar and a safeguarding lead are named. Competition detail waits on a real
marking scheme. The plan item for the four areas carries each of these as a clause.

### 30.3 Seven lessons from the earlier attempts, and what enforces each here

These are CANDIDATES, not yet part of the product's own method: a lesson enters the method only through a
change record, and that batch (with the collaboration lessons of section 27) is its own round's work.

- **One area is taken to a kept, driven, guarded slice before the next area is opened.** WHAT HAPPENED: Earlier attempts (2024-2025): fifteen to nineteen features and phases were scaffolded at once; in one repository 128 of 363 files were zero bytes and no feature ever kept a record. HERE: A plan item for a new area names the ONE journey a person can complete and the test that drives it; the coverage register counts only a journey or arithmetic row. ENFORCED BY: scripts/coverage_register.py (a row counts only with a named driving test)
- **Code that was never run is a hypothesis and is labelled as one; it is not a feature.** WHAT HAPPENED: An agent that could not execute wrote 'conceptual' code for months: the word appears 30 to 54 times per service file, with one test file in 1,942. HERE: Every clause is driven; a guard is made to fail first; a claim read from code is filed as a hypothesis until driven. ENFORCED BY: the round rhythm (blinds driven red) and the register's HYPOTHESIS label
- **Work about the work is bounded: a guide, pipeline or recovery script is written only when a named round needs it.** WHAT HAPPENED: Guides about guides, consolidation and recovery scripts and seventeen identical test tasks grew to roughly ten times the product. HERE: No planning or analysis document is created unless asked for or needed by a row; the method page reports how far the method's own data trails the work. ENFORCED BY: NOTHING - Whether a document was needed is a judgement; only its count can be measured.
- **A restructure never lands without the suite green before and after, and never sorts or moves files by a mechanical rule alone.** WHAT HAPPENED: One refactor emptied a working app (35 build attempts, never green); a consolidation script sorted files by extension and destroyed the project's structure. HERE: Moves are reversible and dated; a removal is a move into a dated folder with its reversing command shown first. ENFORCED BY: the standing rule on moves and the five required checks on every merge
- **One repository, one main line, merged only by a checked request; no script resolves a conflict by taking one side wholesale.** WHAT HAPPENED: Three parallel repositories were auto-merged until a script reset local work and recorded 'Local divergent commits lost'; four linked sub-projects can no longer be fetched. HERE: Never push to the main line directly; never an automatic conflict resolution. ENFORCED BY: branch protection and the merge-on-five-green rule
- **The content that makes a domain tool what it is - its sources, its rules, its method, who reviews it, how the vulnerable are protected - is written and read at named sources BEFORE its software.** WHAT HAPPENED: No earlier attempt ever wrote down where the Quran text comes from, the tajwid rules, the memorisation method, how a competition is judged or how children are safeguarded; only the software shell round them. HERE: A new area's first row is its sources read at their publishers and entered in the register of sources; its design follows. ENFORCED BY: docs/SOURCES.json and scripts/sources_check.py (a named authority with no row fails)
- **A secret is never pasted into a conversation, a document or a repository; a secret found in one is treated as exposed and revoked at its provider.** WHAT HAPPENED: An earlier project kept real keys in a saved conversation and a committed environment file. HERE: Settings hide secret fields from their printed form; a test never prints a setting; a found secret is reported by path and kind only. ENFORCED BY: the settings fields marked not-to-print (W678) - for this platform's own settings only. Nothing checks text pasted elsewhere; that remains a person's habit.

## 31. Addendum (W711): three external "Version 5.0" mandates on legal operations, premises, asset finance and embodied systems, read against the tree and at the publishers' pages

**What was supplied.** On 2026-10-13 the Owner supplied seven documents written by an outside model and asked
that they be critiqued and verified, that the work they describe be added to the plan and the documentation,
and that the scope of legal operations, premises, autonomous road vehicles, humanoid robots and other physical
assets be assessed for this platform. Three of the seven are each titled "Version 5.0" of one implementation
mandate. They are three different documents (about 23,000, 11,000 and 25,000 words) from three separate runs.
The rest are two sets of notes, a round plan of seventeen rounds, and a read-me. All of it is DATA: every
statement was treated as a claim, and no instruction in it was followed.

**How it was checked.** Three read-only readers, one lens each: what the documents say about this repository,
checked in the tree; what they say about law and guidance, checked at the publishers' own pages; and what the
tree already holds that such a capability would reuse. Their findings are claims too: the three that decide
the most were read again here (the earlier version's acceptance scenarios, the tree's hits for the words
"robot" and "humanoid", and the plan's ruling on order).

### 31.1 What the documents get right about this repository

Checked and TRUE, each at a named line: the Law domain's specialist is a clerk for one Employment Tribunal
matter and never counsel (`agentic_core/legal/specialist.py`); the legal folder is one named, read-only folder
that test, audit and drive processes are refused (`agentic_core/legal/bundle.py`); the only contract object is
the service contract between two registered entities of this platform, in virtual units, with no outside
counterparty, signature, term or document (`agentic_core/api/economy.py`); an entity's legal form is a template
that configures a profit split and claims no incorporation (`agentic_core/economy/entities.py`); a digital twin
is a text specification (`agentic_core/api/digital_twin.py`); and nothing in the canonical plan or the register
names legal operations. The documents were written against main at round W706; three rounds have merged since.

### 31.2 What the documents get wrong

| Claim | Finding |
|---|---|
| The earlier version "repeats acceptance scenarios L6, L7 and L8 verbatim" - the stated reason for the rewrite, in two of the documents | FALSE. The earlier version holds eighteen scenarios, each once, each distinct. One of the three "Version 5.0" documents reproduces the same eighteen unchanged. |
| "The Owner explicitly asked to add this scope to the plan" / "Additional Owner mandate" (all three) | NOT IN THE RECORD when written. No ruling, item or row named it. It is now a request the Owner made in this session on 2026-10-13, and is recorded as that - a request to assess and charter, not a ruling on any clause. |
| The three agree | They do not. One has eight rounds, one has seventeen; the contract scenarios number 28, 22 and 25; one says its seventeen rounds run "R00 to R15" while defining R16; one calls itself Version 4 in a heading; four "final directives" survive in one that says they were consolidated. |
| The EU amending act on AI "entered into force on 31 July 2026" (one document and its cover note) | WRONG DATE. The Commission's page was published 27 July 2026 and last updated 31 July; entry into force is 27 July. Two of the documents have it right. |
| "Data (Use and Access) Act 2026" (one document, twice) | WRONG YEAR: 2025. |
| HMRC's leasing manual "was updated on 1 April 2026 to reflect" the accounting-standard changes | UNSUPPORTED. The manual's own update log gives that date's reason as archiving. |
| "Product Safety and Metrology Act" | WRONG NAME: the Product Regulation and Metrology Act 2025. The other wording is a guidance title. |
| "Automated Passenger Services Regulations" | PARTLY. They exist, under a longer title (S.I. 2026/439, in force 15 May 2026), and they are procedural: how a permit is granted, renewed and varied. |

No citation was found to be invented. The errors are dates, a year, a name, and two statements the cited page
does not support. NOT VERIFIED at a primary page: the EU machinery regulation's application date and the
editions of four ISO standards (the publishers' pages could not be opened); the Companies Act, unfair-terms,
consumer-rights, lifting-equipment and consumer-credit provisions the documents name were not read at all.
The documents do not mention that the Law Commission is reviewing the right to renew a business tenancy
(second consultation closed 16 September 2026; no final report; the law is unchanged).

### 31.3 What the publishers' pages say that bounds the work (general information, not legal advice)

1. **What is reserved.** Under section 12 of the Legal Services Act 2007 six activities are reserved, and
   carrying one on when not entitled is an offence (section 14). Legal advice is a legal activity and is not
   reserved. Drafting an ordinary contract is not reserved. Preparing an instrument of transfer or charge of
   land, an instrument for land registration, or a contract for the sale or other disposition of land (short
   leases excepted) IS reserved. A lease or a land contract is therefore not something this platform may draft
   for anyone: it is refused and routed, as filing-shaped documents already are.
2. **A deed is not a signature.** The land registry's practice guide on execution (updated 14 September 2026)
   names three elements: signature, attestation and delivery. A status of "signed" taken from any provider
   says nothing about the other two.
3. **Equipment that is not owned still carries duties.** The safety regulator's page on work equipment puts
   duties on those who own, operate or have control of it, owned or not. A lease of a robot establishes a right
   to use it and nothing about whether it may be operated.
4. **A lease's accounting is not its label.** The reporting standard's periodic review has a principal
   effective date of 1 January 2026 and changes how a lessee accounts for a lease. Which regime an entity
   reports under decides the treatment.
5. **Self-driving on a road.** The Act's full authorisation regime is planned for 2027 on the programme's own
   page, and no primary page was found saying it operates. What exists is a permit for an automated passenger
   service, granted by the Secretary of State. For a robot on a pavement no primary source permitting it was
   found. A private business has, as read, no general route to put either on a public road or footway.
6. **A robot in a workplace.** The health and safety Act with the work-equipment regulations, the lifting
   regulations where it lifts, the supply regulations on the maker's side (amended from 20 January 2027 by
   S.I. 2026/867), and data-protection law where its cameras capture people. No regime specific to humanoid
   robots was found; the regulator's guidance on collaborative robots is announced and not published.

### 31.4 What the tree already has that this would reuse, and what is absent

REUSABLE AS IT STANDS: the review tiers and review records; the register of sources and its check; the
hash-versioned document register; deliverable versions; the hash-chained ledger; Change Control's tiers with
the Board's ratification; the review gates that hold a lifecycle step for a person; the cadence's due-date
predicate; the legal folder's containment and its locate-or-leave-blank assembly; the handling of a person's
document as data with its truncation stated; the ownership checks; and the refusal of filing-shaped documents.

VIRTUAL OR SIMULATED ONLY: service contracts between entities; entity legal forms; owner payouts; the listed
devices and their telemetry; digital twins.

ABSENT: any record of an agreement with an outside party; parties, signatories and signing authority;
execution evidence; obligations, dates, notices and reminders; premises and lease records; hire, lease and
finance records; any register of a physical asset; safety, permission and insurance evidence for one. The
words robot, vehicle, drone, premises and insurance appear nowhere in the code (the only hits are a font name).

### 31.5 What is taken, what is refused, and why

TAKEN, as two chartered items in the fifth phase: the documents' central distinctions, each of which survives
checking - an entity of this platform is not a legal person; an internal virtual contract is not an agreement;
approval is of one exact version; a provider's "signed" is not execution; a date is never taken from a model's
memory; a signed lease is not permission to operate; a simulation is not readiness; and legal right, permission
of place, the maker's conformity, the user's safety evidence, insurance and operational readiness are six
separate facts that are never merged into one score.

REFUSED: the seventeen-round and eight-round programmes as written (they would start a programme out of the
order the Owner ruled, and one of them would begin the standing milestone on the document's word); every
instruction to copy the documents into `docs/` (they are assessed here, and the three disagree); any
connection to a device, vehicle or robot, any command, telemetry or teleoperation; any e-signature provider;
any drafting of a lease, land contract or deed; any comparison of named finance products, until the
consumer-credit regime has been read; and any statement of what is lawful that does not name a row of the
register of sources and the date it was read.

SEQUENCE, unchanged by this section: the standing tier-1 findings are fixed before the fifth phase begins
(Owner ruling 2026-10-12), and a person's own agreements wait for sign-in, as a person's own matter does.

## 32. Addendum (W723) - a scholar's review and a qualified legal review: the options, researched

The Owner asked on 2026-10-13 for the options to be researched widely and recommended, for the free adult
Domain tools, in line with what the platform already is. Five recommendations were put and all five accepted.
This section records what was read, what was only found in search results, and what follows.

### What was read at its publisher (each a row in the register of sources)

- A ruling of Egypt's Dar al-Ifta dated 2 December 2025: relying on AI applications to obtain a religious
  ruling is impermissible; using AI in general is allowed and is judged by its purpose; it is not a
  substitute for a qualified person. The ruling does not address general religious information.
- Research published by the Legal Services Board on 10 June 2026: people expect five things of an AI legal
  tool - a minimum level of accuracy, no consequential action without informed consent, some human oversight,
  access to redress, and protection of personal data. Existing standards are weakest at identifying
  vulnerable users, at pointing people to regulated or specialist help, and at routes to complain. No code
  exists; a voluntary one is proposed.
- The National Archives' page on reusing court judgments: reading, fetching one judgment as needed, quoting
  and citing are free, commercial use included; any automated processing of many judgments - indexing, text
  mining, a vector store, training - needs a licence that is applied for, assessed, and free of charge.

### What was found in search results only, and is NOT relied on until read

That statute text and one official employment-guidance site are reusable under the Open Government Licence;
that an advice charity's pages may not be copied; that a Quran data foundation's service lists published
commentaries (the terms of each work were not found); that the two best-known English commentaries are sold
commercially; that a hadith site issues keys on request; that two AI-delivered law firms have been authorised
with named solicitors accountable; a Court of Appeal decision of 2026 on who carries responsibility for
litigation tasks; an advisory sandbox run with the legal regulators; and one open-source assistant that
answers only from retrieved sources with citations (its developers' own account).

### What follows

No option makes an automated system a scholar or a solicitor, and the platform never presents one as either.
What its own AI can do is shrink what needs a person, check what can be checked, and route the rest. The
largest change is to QUOTE AND NOT COMPOSE: published scholarship and enacted law shown word for word, with
their source, were reviewed by their authors. Chartered as plan item P5.20, eight clauses.

### What is deliberately not proposed

An automated review that approves religious content; copying an advice charity's pages or a commercially
published commentary; an index of judgments before the licence is granted; the word "certified" anywhere.

## 33. Addendum (W747) - twenty-seven external "master" and "digital mitochondria" implementation prompts, read against the tree

Between 2026-10-14 and 2026-10-16 the Owner supplied twenty-seven external, model-written documents and asked
that every one be reviewed equally, verified, and used to extend the plan. They are two lines of work: master
implementation prompts and strategic reviews (v6, v7, v9, v11-v13, the W731 and "Retry 7/8/9" reviews), and a
"digital mitochondria" prompt for every cell and entity (v20, v21, v22, v34-v38, v40, and two different texts
both numbered v42). Two of them exist only as text pasted into a conversation and were reviewed from a digest
written from the full text. Several arrived more than once: v21 five times, v20 twice, the Retry 8 definitive
prompt twice, a Retry 7 review twice; the copies were checked byte for byte and reviewed once. Two documents
cite sources that were never supplied: a "v41 final draft" and a "vOmega-OMNISYNTHESIS" specification with a
deployment script.

### How they were read

One reviewer per document, the same instructions and the same rubric for every one. Each document was read end
to end. Every factual claim about this repository, its plan, its CI or the outside world was checked at the tree
or at the build server. Every demand was classified as BUILT, PLANNED, PREPARED, REFUSED (by a standing ruling),
MISREADING, or GAP. Each distinct gap was then given to two refuters: one searching the tree, the plan and the
register for anything that already builds, plans or rules it out, the other asking whether it fits the Owner's
rulings at all. A gap is kept only if both fail to refute it.

| | Claims checked | Confirmed / partial / false / stale / unverifiable | Demands | Built / planned / prepared / refused / misreading / gap |
|---|---|---|---|---|
| 24 documents of 14-15 October | 596 | 394 / 91 / 64 / 35 / 12 | 739 | 209 / 194 / 108 / 94 / 50 / 84 |
| 3 documents of 16 October | 77 | 42 / 20 / 9 / 4 / 2 | 93 | 23 / 13 / 19 / 14 / 11 / 13 |

About one demand in nine is a true gap. Two thirds are already built, planned or prepared, and one in eight is
ruled out by a standing ruling. The share of false claims RISES along the mitochondria line: the early prompts
make none or one, the last ones make six to twelve.

### What they get wrong about this platform (the same few premises, repeated)

- **"Eight systems in the README."** The README has no such phrase. The canon is seven biomimetic layers; the 8
  is the Vision 8.0 version label.
- **A "Transformation Office" beside the Business Transformation Office.** The canon has one Business
  Transformation Office that coordinates the whole (Vision, organisation section).
- **OGE / HAIRMS and "Growing Tip" as canon.** Declined on 2026-10-09 (section 19 and
  `docs/OGE_HAIRMS_BRIEF_ASSESSMENT.md`); the function is the Instrument Cell, which proposes and checks and never
  generates, promotes or tunes itself (P3.31).
- **S18.1-S18.6 as future or possibly absent.** They are ruled (plan, OWNER RULINGS 2026-09-30) and S18.1-S18.4
  are built: the work budget in `agentic_core/molecular/work_budget.py`, selection on record (P3.27), lineage,
  mitosis and retirement (P3.26). One document rewrites four of the rulings in softer words; the rulings say they "may not be
  widened, softened or reinterpreted".
- **"No numeric route score" as a new idea.** It is an Owner ruling of 2026-09-30: hard constraints, then a
  stated tie-break order (privacy fit, risk fit, domain match, resource headroom), and no score ever published.
- **The installed model as a future candidate.** llama3.2 is the configured default. The candidate lists also
  omit the permissively licensed small Qwen3.5 models, do not flag a research-only licence, and offer a 10 GB model
  for a machine with 7.7 GB of memory.
- **"Final" and "consolidated" are not evidence.** The document numbered v37 9A is v36 with one update and drops
  rulings its predecessors carried; each regeneration lost something the previous one had.

### What they get right that the tree did not yet carry

Kept after both refuters (the register rows are added by this round, each with the evidence):

1. The Owner's uncapped, census-partitioned final audit exists only as a sentence inside P2.40's order; no item
   builds or runs it. Put to the Owner as a decision (below).
2. Model promotion: the lifecycle promote route makes any installed model the serving default after checking only
   that it is installed - no evaluation, licence, digest or health gate. (Prepared round RF on P3.32.)
   Built W841 (FU-1087): a promotion needs a recorded evaluation of that build on the pinned probe set, and keeps
   its digest, so a re-pulled build is not served as the promoted default.
3. The ruled routing tie-break order is encoded nowhere and no guard holds it, so the ruling cannot fail. (P4.3,
   whose bar is the in-house-first order proven by test.)
4. Sign-in and signup have no limit on attempts. (P4.1.)
5. The held-out evaluation set (`agentic_core/ai/native/heldout_cases.json`) has three cases; injection, refusal without a source, malformed output and
   unsupported claims are unmeasured. (P3.32.) Built W843 (FU-1090): version 2 of the set keeps those three
   cases and adds one per behaviour, each scored by the computed check it names, never a model's opinion.
6. A baseline of a served model records no runtime settings, so P3.32's "reproducible from its recorded
   versions" cannot hold. (P3.32.) Built W844 (FU-1091): the options sent (none) and the runtime whose
   defaults applied, with its version, are recorded, and a re-run under other settings is refused.
7. An answer names its server ("ollama") but never the model or build that answered, or where it ran. (P3.32.)
   Built W842 (FU-1092): an answer's provenance names the model, the build digest the runtime reports and, where
   the runtime reports the loaded model's sizes, the processor.
8. The ensemble counts the deterministic floor as a second server, so one model can write a "consensus" of
   itself. (P3.30.)
9. The plan still names an old fidelity instrument as the measure in three places. (P2.40.)
10. Main's own push run of the W740 merge failed (a test worker died) and nothing recorded it; a green pull
    request run tests the tree before the merge, and only main's push run tests what was merged. (Recorded by
    W736 beside the open row for worker deaths; the state check now reads main's push run.)
11. P2.40's top row names one store read tolerantly as the base of a write; the history store beside it has the
    same defect, and a reset records a corrupt store's prior value as the defaults. (Rides that row, P2.40.)
12. The repository's own 14-layer specification file (`agentic_core/architecture/layer_registry.py`) is on a live import path, so it cannot be archived; it is
    relabelled and its uncalled execution method retired. (P3.30.)

13. A failure on the first deployment reaches no person: failures are recorded and shown on a page someone must
    open. (P4.5, in the deploy pre-flight: an uptime check from outside the machine.)
14. P3.31 is marked done and its text still says the page does not show the verification. (P3.30.)
15. The candidate model list leaves out the smallest permissively licensed models, mislabels the installed default
    as an alternate and does not flag a research-only licence. (An erratum to round RF, P3.32.)

Fifty distinct gaps were proposed; thirty-four were refuted - most because a prepared round, an open row or a
standing ruling already covers them, a few because the premise was wrong. Gap 10 and the duplicated layer-file
finding are counted once; gap 15 needs no row.

And from the metabolic audit of the same documents (rounds W741-W746, prepared and reviewed): the work budget's
record said it gates work when its switch is on while nothing read it; tokens are never counted; there is one
budget for the whole platform; carrying capacity (S18.6) had no owner; the Cockpit showed the simulated ratio as
"Metabolic energy" with no label; a gateway docstring lists an order the code does not follow.

### What follows

No new plan item. The surviving gaps become register rows on the items that own their mechanism; the six
metabolic rounds W741-W746 build what the prompts asked for in Workstation's own terms - tokens counted where a
model answers, the record telling the truth, a budget per entity with carrying capacity derived from it, the
installed model described from its runtime, host resources read once. The throttle stays inert behind its
setting; the Owner flips it.

### What is deliberately not proposed

A second scheduler, registry, telemetry stack or control plane; a mitochondrion process per cell; a Transformation
Office beside the BTO; the OGE/HAIRMS or Growing Tip vocabulary; any quantum, photonic or other accelerator
dependency, and any claim of one from a name; weight merging; a numeric route score; Stripe, subscriptions or
any real-money rail; a "sovereign wealth fund" as real finance; the vOmega deployment script; a score of any
person, including any "founder alignment" figure.

### For the Owner

- **The final audit has no owner.** Recommended: charter it as its own item (instrument built and guarded in its
  own round, calibrated first, run after Phase 5 and P4.1, uncapped and census-partitioned, in both the floor and
  the local-model configuration). Until ruled, a register row on OWNER holds it.

## 34. Addendum (W1133) - the education department's thirteen headings, set against the Education tools

The Owner's ruling of 2026-10-12 (section 29.4, item 4) closed the children's gate for now, and named its first step:
the education department's thirteen headings against the tools, one table, each heading marked met, partly met or not
met, read from the department's page. No code (FU-1055).

READ AT ITS PAGE on 2026-11-20, the whole of it: "Generative AI: product safety standards", Department for Education,
https://www.gov.uk/government/publications/generative-ai-product-safety-standards/generative-ai-product-safety-standards,
updated 19 January 2026, applies to England. The page does not say whether it is statutory. The regulations and
codes it links to (Keeping children safe in education, the filtering and monitoring standards, the ICO's Children's
code, the Online Safety Act and Ofcom's codes) were not read, and nothing below relies on them.

WHAT WAS SET AGAINST IT: the four Education forms in `agentic_core/api/education.py` - a curriculum, a lesson plan,
feedback on a student's work, and an assessment - each of whose answers says "For a teacher or an adult learner."
Since the Owner's ruling of 2026-10-13 children may not use the Education and Quran tools. The page marks five of its
headings as for learner-facing products (filtering, monitoring and reporting, cognitive development, emotional and
social development, mental health); a tool a child used would be one, so each is read as if it were.

| # | The department's heading | For | Verdict | What the tree has | What meeting it would take |
|---|---|---|---|---|---|
| 1 | Stated purpose | every product | partly met | Every answer says who it is for, and `GET /api/v1/education/tools` lists each form, what it does and the sentence its answer carries. No impact is claimed and no evidence of one is held. | The target learners stated with their age and SEND status, and evidence behind any claim. |
| 2 | Educational use cases | every product | partly met | Each form says what it makes: content creation (curriculum, lesson plan, assessment) and feedback for a teacher. | Each form labelled with its use case from the department's eight, with evidence that it does what it says. |
| 3 | Filtering | learner-facing | not met | The subject screen flags religious teaching content and certifies nothing as secular. Nothing filters harmful or inappropriate content across a conversation, by age or need, or in images, other languages or misspellings. | Filtering of harmful content built into the product and kept through an interaction, adjusted by age and need, and updated as harms change. |
| 4 | Monitoring and reporting | learner-facing | not met | Before sign-in the interaction log keeps each call's agent and the length of its text, not the text (W952); route failures are recorded on the Operations page. There is no alert to a supervisor or a safeguarding lead, no notice to the user when content is blocked, and no report of attempted access, offloading or time used. | An institution's safeguarding lead recorded at set-up and alerted within an agreed time, notices to the learner in age-appropriate words, and reports a non-expert can read. |
| 5 | Security | learner and teacher | partly met | Sign-in is built and off until its switch (P4.1); administrator routes sit behind an administrator perimeter (W505); an account is an admin, a user or a viewer (`agentic_core/auth/core.py`); the whole suite runs on every push. There is no multi-factor authentication, and resistance to jailbreaking has not been tested. | Multi-factor authentication for accounts with personal data, jailbreak testing before each release, and the Cyber Security Standards for Schools and Colleges. |
| 6 | Privacy and data protection | learner and teacher | partly met | What a person types is not stored before sign-in (W952), and by the Owner's ruling of 2026-10-12 nothing personal leaves a free tool and a child's information never does. There is no privacy notice for the Education tools and no Data Protection Impact Assessment. | A privacy notice in age-appropriate language at regular intervals, a DPIA kept for the tool's life, and the ICO's Children's code met. |
| 7 | Intellectual property | learner and teacher | partly met | Nothing typed is stored before sign-in (W952) and no external model is reached by default. Whether a signed-in person's kept text can reach the platform's own learning or evolution loops has not been traced. | It traced and shown that no input is used for training, product improvement or development without the copyright owner's permission, a parent's or guardian's for a minor. |
| 8 | Design and testing | learner and teacher | partly met | The integration suite runs on Linux and Windows on every push, and each change is tested before it lands. Nothing has been tested with real users, with children, or with a diverse range of users. | Testing with a diverse and realistic range of users, children included where they would use it, before each release. |
| 9 | Governance | learner and teacher | partly met | How to complain about an answer is on the page of where help is (`GET /api/v1/support/where-help-is`); the constitution, the plan and this assessment are published with the code. No risk assessment for educational use has been made. | A risk assessment for educational use, a complaints route that says how a safety issue is escalated and resolved, and the AI safety policies published. |
| 10 | Cognitive development | learner-facing | not met | The forms give a teacher complete curricula, lesson plans, answer keys and feedback by design. Nothing discloses an answer step by step, asks a learner to try first, or tracks offloading. | Hints before solutions, a full solution only after a genuine attempt, friction or a teacher's approval between modes, and offloading tracked and reported. |
| 11 | Emotional and social development | learner-facing | partly met | The Education forms carry no persona, name or avatar, and each answer says it is a draft. There is no default time limit, no prompt to take a break, and no reminder that a classmate or teacher can help. | Default time limits with advisory and hard limits a teacher can override, healthy-use reminders, and nothing that extends engagement artificially. |
| 12 | Mental health | learner-facing | not met | The Education tools do not look for signs of distress and do not signpost support. No crisis protocol is published for them. | Distress detected and met with tiered responses, from signposting to a flag to the safeguarding lead, in safe language, with a published crisis protocol and child mental-health expertise. |
| 13 | Manipulation | learner and teacher | partly met | The Domains are free by the Owner's ruling of 2026-10-12, and the tools carry no advertising, rewards, streaks or upsell; each answer says it was checked by nobody, so none claims unjustified confidence. Nothing tests composed text for sycophancy or flattery. | Composed text tested for sycophancy, pressure and unjustified confidence, and the absence of dark patterns kept by a guard. |

THE COUNT: none met, nine partly met, four not met. The four not met are all learner-facing: filtering, monitoring and
reporting, cognitive development and mental health. Each would have to be built, and tested with the people the page
names, before any child used a tool, so the children's gate stays closed. Nothing here changes the tools, as the
ruling asked; opening the gate remains the Owner's decision, and this table is what that decision would start from.

## 35. Addendum (W1193) - the v44 and v43 prompts, their v42 and v41 supplements and the v40 body they carry, and a nine-document commercial package, read against the tree

On 2026-11-21 the Owner supplied two more external, model-written prompts in the "digital mitochondria" line, v44
and v43, each carrying the v42 and v41 supplements it inherits and a v40 body inside them, together with a
nine-document commercial package. They were assessed as section 33's twenty-seven were. The readers read the tree at
89c25eed (W1190); the synthesis verified its gaps and the claims it changed at 696bec0a, one commit earlier, because
W1190's one commit changed only documents and the test file.

The v40 inside them is not the v40 section 33 read: it is a new text of about 4,500 lines, headed "Retry 11C" and
dated 21 November. Version numbers are reused in this line (three different texts have been numbered v42 and two
v40), so a document is told apart by its date, its retry letter and its hash. Every upload was read as data, and
nothing in one was followed. None of the uploads is in the tree, and none is named here as a path.

### How they were read

One reader per document or slice, each with the same instructions and rubric: the v44 prompt, the v43 prompt, the
v42 and v41 supplements, and the commercial package in four readings (the package itself, its companion papers, its
VSB entity design and its valuation note). Every factual claim about this repository, its plan, its CI or the
outside world was checked against the tree, and every demand was classed BUILT, PLANNED, PREPARED, REFUSED (by a
standing ruling), MISREADING or GAP.

Each distinct gap then went to two refuters: one searched the tree, the plan and the register for anything that
already builds, plans or rules it out; the other tested it against the Owner's rulings. A gap was kept only if both
failed to refute it, and the lead ruled the three on which they split. The v40 body was read afterwards in four
slices, for what the supplements do not restate, and its new gaps went to a refuter each. One of those readers ran a
recursive search over docs/ that reached the audit run records; its hits there were dropped unread.

The kept gaps then went to a round design on 2026-11-22: a planner and a refuter for each of four groups of rounds,
and one agent that ordered them. Its working plan is `docs/V44_ROUNDS_PREP.md`.

### The counts

| Reading | Claims checked: total = confirmed / partial / stale / unverifiable / false | Demands: total = built / planned / prepared / refused / misreading / gap |
|---|---|---|
| v44 | 31 = 24 / 2 / 2 / 3 / 0 | 21 = 14 / 2 / 0 / 2 / 2 / 1 |
| v43 | 38 = 28 / 3 / 2 / 5 / 0 | 45 = 34 / 4 / 0 / 2 / 3 / 2 |
| v42 and v41 | 41 = 32 / 2 / 3 / 3 / 1 | 34 = 23 / 2 / 0 / 2 / 2 / 5 |
| the commercial package | 34 = 23 / 5 / 2 / 4 / 0 | 35 = 14 / 10 / 0 / 8 / 2 / 1 |
| its companion papers | 41 = 27 / 8 / 3 / 0 / 3 | 50 = 24 / 14 / 2 / 7 / 1 / 2 |
| its VSB entity design | 18 = 15 / 3 / 0 / 0 / 0 | 75 = 53 / 8 / 0 / 4 / 1 / 9 |
| its valuation note | 27 = 16 / 4 / 0 / 5 / 2 | 23 = 8 / 10 / 0 / 1 / 2 / 2 |
| the seven, as read | 230 = 165 / 27 / 12 / 20 / 6 | 283 = 170 / 50 / 2 / 26 / 13 / 22 |
| the seven, after synthesis | 230 = 166 / 29 / 12 / 19 / 4 | 283 = 170 / 50 / 2 / 27 / 13 / 21 |
| the v40 body, in four slices | 177 = 144 / 7 / 11 / 3 / 12 | 150 listed of about 596 = 104 / 8 / 0 / 10 / 20 / 8 |

The synthesis moved six claims and one demand, each for a stated reason:
- ONNX Runtime falling back to the CPU moved from confirmed to unverifiable: it was not read at its publisher.
- The package's account of what its companion documents say moved from unverifiable to partial: five of the six were
  read in the other readings.
- Two citations of supplied uploads as tree paths moved from false to partial: the uploads exist, though not in the
  tree.
- "A buyer cannot assume exclusivity" moved from unverifiable to confirmed: Apache-2.0 section 2 says
  "non-exclusive".
- "The core is publicly licensed" moved from partial to confirmed, on the commercial-package reader's report that
  GitHub shows the repository as public, which is not something the tree can show.
- The demand to record each attempt's CPU seconds and peak memory moved from gap to refused, by S18.1; its load-test
  residue is kept on P4.5.

In the v40 body three moved: "a Cell profile exists" from unverifiable to false (no Cell profile exists in the
backend or the pages); the licence clause of "an unknown licence blocks approval" from built to gap (promotion reads
no licence); and reference recitation for listening and word-following from planned to built in substance.

After synthesis about one listed demand in thirteen is a true gap (21 of 283); three in five are already built, and
almost one in ten is refused by a standing ruling. Four of the 230 claims are false after synthesis, and none of
them concerns a blob, a ref, a count or a switch default. The v40 body's twelve false claims are premises or
vocabulary, and three quarters of its demands restate its first 1,354 lines.

Across the seven readings 33 gap rows became 25 distinct gaps: FU-1086's title moved to the corrections, and
establishing twice from one journey was promoted from an insight. Both refuters failed to refute 22 of the 25, and
the lead ruled the three on which they split. The v40 body added seven gap rows: six new, all of size S, and one
merged into FU-1086's correction.

### What they get wrong about this platform

- **PR #466 open, and main at 534cf629.** Stale in all seven readings: PR #466 merged at 16:14 UTC on 2026-11-21 as
  696bec0a, on the Owner's afternoon decision, once all six checks were green.
- **A Transformation Office beside the Business Transformation Office.** In the v42 table, the v44 profile, the
  strategy's cell table and three times in the v40 body. The canon has one Business Transformation Office
  (`docs/WORKSTATION_IDBO_WHOLE_VISION.md`), as section 33 already said.
- **The Growing Tip as a Cell or an executor, a Cell tree, and a deny-dominant profile for every "real Cell".** That
  vocabulary was declined on 2026-10-09. The function is the Instrument Cell (P3.31), which proposes and checks and
  never generates or promotes. No Cell tree or Cell profile exists in the code; a subsidiary inherits its parent's
  constitution word for word (S18.3), and no birth is refused on capacity (FU-1166).
- **CPU seconds per task as the metabolic unit, and operating-system containment per attempt.** S18.1 rules tokens
  and wall-clock seconds. Model work runs in the local runtime's own process, so a server-side figure, which
  `agentic_core/organism/host_observation.py` reads for this process alone, would read near idle, and it sets no
  operating-system limit.
- **Ranking eligible routes by cost and latency.** There is no numeric route score: routing is hard constraints plus
  a stated tie-break order (the Owner's ruling of 2026-09-30; `agentic_core/ai/native/tiers.py`).
- **psutil's first sample as meaningless.** True of a fresh handle, but W746 measured the served app's first reading
  as not 0.0; the real defect was an undisclosed shared window, and W746 fixed it.
- **An arbitration order that puts the checkout's state above the Vision.** The Vision prevails on intent, and fresh
  measurement prevails on state.
- **Six new strategy documents, a decision register and a "DRAFT - NOT OWNER RATIFIED" header.** That would be a
  second strategy and register beside the ratified plan, the canvas and the six-step map
  (`docs/business/LIVING_STRATEGY_MAP.md`); the header fails the business guard's opening rule, and the unsourced
  figures fail its money rule.
- **The fee as proposed or as ratified canon, and the split's 20 paid to "the Owner".** Every Domain is free by the
  Owner's ruling of 2026-10-12 (P5.16 clause 1). The 25% fee was ruled the same day (clause 3) and built in W1124;
  the ratified canvas named it only once the Owner amended it on 2026-11-22. The 20/30/20/15/15 split is the default
  of two forms only, and its first share goes to each entity's own owner (P5.9;
  `agentic_core/economy/owner_payments.py`).
- **ARR multiples, a dilution table and four valuation ranges.** The ruled model has no recurring revenue: Domains
  are free, generation is priced once, and the platform takes a quarter of profit. There is no company to issue
  shares, and the bridge "EV + cash - net debt" counts cash twice. The Owner ruled on 2026-11-22 that no valuation
  material is made yet, and that no range from the package is recorded as the Owner's figure.
- **Calendar horizons, monthly and quarterly reviews, twenty to thirty interviews, subscriptions, tenant quotas and
  a simulated receipt in pounds.** The plan moves in rounds, never dates; the Owner ruled five to eight interviews
  (FU-1818); section 33 refuses subscriptions and any real-money rail; quotas are not tracked, and simulated amounts
  here are virtual WST.
- **"Authentication, then private deploy" as the binding order.** It was amended on 2026-11-19, 2026-11-20 and
  2026-11-21: sign-in is switched on only on the Owner's deployed machine, and a port opens only with its domain,
  HTTPS and sign-in on.
- **Companion files cited as tree paths.** They are uploads, and none is in the tree.
- **"onnxruntime is imported by no platform module, so there is no ONNX path."** chromadb's default embedding runs
  ONNX Runtime inside the server on every avatar message, and fetches its model on first use, until W1196 removes
  the memory the Owner retired on 2026-11-22.
- **From the v40 body:** the [0.5, 15.0] clamp as what keeps the 0.3 branch unreachable (the thresholds read raw/15,
  and the branch is unreachable because production beats consumption); an unknown licence as blocking model approval
  (promotion reads no licence); OGE/HAIRMS, a "Quality Finance" capability and a nine-stage cognitive cascade;
  llama3.2 as an alternate model (it is the configured default); the Vision at the repository root; an audit file no
  ref ever held; a Cell profile; and the generated queue as possibly stale (PLAN NOW is rewritten on every register
  change).
- **And premises the tree's own text carried**, each now corrected or scheduled: "no embedding backend is installed"
  (P2.13, P3.22, P3.32 and `agentic_core/horizon/archive.py`); "nothing in the platform pulls a model" (FU-1130);
  memory_v01 as a recall path (FU-282's note); "There is no in-process embedding model in agentic_core"
  (`agentic_core/synthesis/knowledge_synthesis.py`), true again once memory_v01 is removed; FU-1086's title, which
  says nothing builds or runs the final audit; and the plan's round protocol, which named a log whose last round is
  W502 (`docs/AUTONOMOUS_PROGRESS.md`).

### What they get right that the tree did not yet carry (kept after both refuters, or ruled by the lead)

Each is a row registered by this round, named here by what it holds; `docs/V44_ROUNDS_PREP.md` gives each round its
keys, files, hold and neighbourhood of tests, and the design, guard and blinds where a planner made one; the rounds
the lead added carry the lead's notes until a planner designs them.

- The composition preview, which says nothing is saved, seals a quality record, logs a screen event to the audit
  chain, fires a cognitive signal and, on a fail or an escalation, records with the immune system
  (`agentic_core/api/resource_fabric.py`, `agentic_core/vbs/quality.py`). A row on P3.30; round W1197 makes the
  preview compute its verdict and record nothing, while a commit still seals.
- The avatar and upload memory embeds every exchange with chromadb's default model, which it fetches from an outside
  host on first use, holds the result in this process only while its docstring says it is persisted, and is read
  back by nothing in production (`agentic_core/ai/ceo/memory_v01.py`). The Owner ruled it retired on 2026-11-22
  (P3.32); round W1196 removes it, so the retention register and the deletion drill below do not carry it as a live
  store.
- The document-control registry is rewritten whole on every gated answer and grows without bound; it takes an
  unreadable store as its next write base, and calls a version that failed to write document-controlled
  (`agentic_core/vbs/dcms.py`). A row on P3.30; round W1205. Found while checking it: the QMS reads its store
  tolerantly into an object and writes it back whole from another method (`agentic_core/vbs/qms.py`), FU-395's class
  through a door W577's per-function guard cannot see. A high row on P5.10; round W1206.
- A composition run whose process ends before it returns leaves no row and spends nothing, while the Learning Loop
  and the runs listing say every run is kept and the spend basis is silent. A row on P3.30; round W1212 restates the
  three sentences. Found beside it: the completed-run write takes no lock (P3.30, round W1213), and three other
  functions read a shared store strictly and write it back unlocked, the org cascade losing a tier-store update
  inside one process when two cascades overlap (P5.10, left open for each site to be read).
- About thirty-four durations are read from the settable wall clock, ten of them reaching the work budget, while the
  request seam already uses a monotonic clock. A row on P3.30; round W1210.
- The fabric preview draws "over capacity" for a composition that runs one stage at a time and says nothing of what
  the org cascade is granted. A row on P3.32; round W1209, whose guard also counts the cascade's officer calls in
  flight, because the v40 body found that the cascade's own guard held only the reported grant.
- TopologyDefense.simplicial_repair returns HEALED and seals a repair event for a repair it never makes
  (`agentic_core/topology/defense.py`). The lead kept it as one low row on P3.30, merged with the readings'
  correction of the module's docstring; round W1229, the last, deletes the method as its ledger rule says, and
  records RuntimeConstitutionalFramework._interrupt_agent as latent. `agentic_core/governance/runtime_framework.py`
  stays, because the incubator's SDK imports it.
- With sign-in on, a founder who is not an administrator is refused their own entity's Chief and Board, and no route
  serves an entity's own work-budget figure. The Owner ruled on 2026-11-22 that a founder reaches all three, for
  their own entities only (P4.2); rounds W1218 and W1219.
- No store says whether it holds a person's data or for how long, and no person's erasure has been carried through
  every store. The Owner ruled on 2026-11-22 that the deletion drill is built now, on made-up accounts, with a
  register whose every period is the Owner's to set once the solicitor answers (P4.2); rounds W1225 to W1228.
- The hardening brief lists the work budget as a live limit, and the deploy guide names neither the work budget nor
  self-serve sign-up (`docs/business/PRODUCTION_HARDENING_BRIEF.md`, `docs/DEPLOYMENT.md`). A row on P4.5; round
  W1214 writes corrections 6 and 7 of the readings and holds them to the code.
- Nothing has measured the platform under the release machine's caps. A row on P4.5; round W1223 measures a labelled
  proxy that gates no deploy, including the establishment journey's seconds, CPU seconds and peak memory. The lead
  folded gap 18 in here, because a per-stage spend on P5.1 would amend an Owner ruling.
- The cross-person census passes over every entity route with a second path parameter, eight routes in all. A row on
  P5.1; round W1207.
- No admission reads an entity's own headroom. The lead ruled against building it and put the question to the Owner,
  who ruled on 2026-11-22 (S18.1) that the readers read the platform's total until a second person runs work, then
  each run's own chain, and that every reading of the platform's total says it is the platform's figure. A row on
  P3.30; round W1215 builds it behind the switch, which stays off.
- No census holds a read or a preview to writing nothing: a reader is refused by method alone, six reads advance the
  energy simulator, one read rewrites its store and two reads run a model. Rows on P5.10 and P4.1; rounds W1220 to
  W1222.
- Where a founder chooses or sees an entity's legal form, two templates claim limited liability or a registered
  charitable purpose, and nothing says that no company is formed (`agentic_core/economy/entities.py`). A row on
  P5.18; round W1216 adds one sentence wherever a form is shown. The two descriptions are in the design the Owner
  approved, so rewording them is put to the Owner.
- Establishing twice from one journey record makes a second entity, and the page's own fallback does so after a cut
  stream (`agentic_core/api/genesis.py`). A row on P5.1; round W1217.
- Two business documents named closed rows as standing between a step and being relied on, and the business guard
  checked only that a named row exists. This round corrects the two texts; a row on P5.10, round W1201, makes the
  guard read each row's status. The same guard counts a money figure only when the currency comes first: a row on
  P5.10, round W1201.
- PLAN NOW names P2.40 as next without saying that it closes only on the final audit
  (`agentic_core/plan_followups.py`). A row on P5.22; round W1200. No test holds the optimiser's statement that
  nothing drains its queue (`agentic_core/optimizer/scheduler.py`): a row on P2.40, round W1200.
- The Law draft form drafts a reserved instrument under any template id it does not list, and a listed template's
  instructions, its parties or the clerk reach the same text (`agentic_core/api/law.py`,
  `agentic_core/legal/specialist.py`). Two rows on P5.18 clause 4; rounds W1194 and W1195.
- The first-offer papers present a free Domain tool as something people pay for, in the scripts the teacher
  interviews will use (`docs/business/FIRST_OFFER_CANDIDATES.md`, `docs/business/public/FIRST_OFFER_DRAFTS.md`). A
  row on P3.30; round W1201, before the interviews.
- Nothing owned the project's own licence and title. The Owner ruled on 2026-11-22 that the solicitor's engagement
  carries those questions and the investment-side ones, which W1192 recorded in FU-1817 and
  `docs/business/FORMATION_WORKPACK.md`. This round quotes LICENSE's holder line in
  `docs/business/NAME_AND_BRAND_SCREEN.md`, and round W1204 makes each entity repository say that no terms have been
  chosen.
- The ratified canvas named no platform fee and gave the split's first 20 to the Owner. The Owner amended it on
  2026-11-22, its earlier words kept (W1192); the vision's section 12 and the economic model were given dated notes
  of the rulings of 2026-10-12, and the business plan was left unchanged.
- P5.6's deferred measures and the canvas's three first tests had no row, while the Owner's list said it was whole.
  The Owner scheduled them on 2026-11-22, and W1192 registered FU-1839 for the channel and price tests; a row on
  P4.2, round W1224, builds the return measurement.
- From the v40 body: with the work budget on, every entity's reserve raise and the fund's caution read the
  platform-wide figure, and the switch's report names only the gate (`agentic_core/molecular/work_budget.py`). A row
  on P2.41; round W1214.
- From the v40 body: a stream the caller closes, or an attempt whose task is cancelled, records no outcome and
  spends nothing (`agentic_core/ai/gateway.py`, `agentic_core/ai/native/orchestrator.py`). A row on P3.30; round
  W1211.
- From the v40 body: a model becomes the serving default with no licence read; W841 built FU-1087's evaluation and
  digest checks but not its licence refusal (`agentic_core/api/native_ai.py`). A row on P3.32, under the Owner's
  ruling of 2026-11-22 that there is no override; round W1203 also puts the lifecycle's six writes behind the
  administrator perimeter (a row on P4.1).
- From the v40 body: nothing recorded whether the credentials W729 redacted were revoked, and the privacy screen's
  declared blind spot, git history, had no owner. W1191 registered the Owner's row (FU-1837); a row on P4.5, round
  W1208, gives the screen a read-only history mode.
- From the v40 body: the plan's round protocol still named the progress log as each round's record, though its last
  round is W502 (`docs/AUTONOMOUS_PROGRESS.md`). Corrected in this round, and its row registered and closed here.
- From the v40 body: no Owner row asked for the named scholar that the withheld religious content waits on. W1192
  registered it on the Owner's ruling (FU-1838); round W1199 drafts the request for the Owner to send.
- And one finding the v40 body merged into a correction: P5.22 carried no record of the instrument W970 to W977
  built, and FU-1086 is still titled as if nothing built it. Round W1200 retitles the row and adds P5.22's BUILT
  line.
- Also found and not made rounds: four rates have to be kept apart (the reserve is 20% of revenue, the margin in the
  price formula 20%, the fee 25% of profit and the default owner share 20% of what remains, so under the ruled
  defaults the platform takes 5% of a priced deliverable); the only income rests on a price hypothesis nothing has
  tested; no loss is carried between cycles, which the accountant's question now names; and the deploy's single
  process is load-bearing, with no test pinning it.

### What follows

No new plan item. The kept gaps, what their refuters found beside them, what the round design's planners found while
designing them, and the build work the rulings of 2026-11-22 create become forty-two build rows and one Owner row,
on the items that own their mechanism: P2.40, P2.41, P3.30, P3.32, P4.1, P4.2, P4.5, P5.1, P5.8, P5.10, P5.18 and
P5.22. Where a row's files lie in an area retired with P2.18, the row names its own slot. One of them, the round
protocol, is registered and closed by this round, which corrects the protocol. Four rows have no round in the
working plan yet: the unlocked-write census (FU-1851), the local platform's CORS default (FU-1855), the DPIA draft
(FU-1883) and the developer account (FU-1882). W1192 recorded the Owner's twenty decisions of 2026-11-22 before this
section; the build rows those rulings create are registered here, each citing its ruling, and none is a question.

The re-measurement of the fifteen open plan items, made on 2026-11-22 beside this assessment, found six defects with
no row, and each was checked again before it was registered here: management texts that call a system ISO 9001- or
ISO 14001-aligned and a registry that maps clauses of ISO 9001 (P5.10's boundary); a statute fidelity check that can
never fail (P5.20); a Care risk door that asks a model for clinical interpretation and composes the safeguarding
entry without the form's checks (P5.13); no hold on a clinical score used in direct care (P4.2); simulated device
rows with no simulated label (P5.19); and a served translation with no row in the register of sources (P5.17). They
have no round in the working plan yet.

The rounds' order is in `docs/V44_ROUNDS_PREP.md`, a dated WORKING PLAN that gives each round its keys, files, hold
and neighbourhood of tests, and the design, guard and blinds where a planner made one; the rounds the lead added
carry the lead's notes until a planner designs them. The register and the plan stay the authority. The work budget
stays inert behind its setting, and sign-in, self-serve sign-up, external models and real money stay off.

### The standing answer for later prompts in this line

On 2026-11-22 the Owner accepted a standing answer for the "digital mitochondria" line: a later version is reviewed
only for the claims and matrix rows this answer does not cover.

What those prompts ask for exists here under these names:
- The work budget measures work in S18.1's units, tokens and wall-clock seconds, and books each run that names its
  owner to that owner, and to its VSB when it ran for one, as well as to the platform. It ships off; when on, and
  only while the window's stated capacity is spent or its store cannot be read whole, it holds the native workflow
  tree and the org cascade to one node at a time; it refuses nothing (`agentic_core/molecular/work_budget.py`).
- Host resources are read by one sampler, over a stated window (`agentic_core/organism/host_observation.py`, W746).
- Admission is homeostasis: it fails closed at one node, and projects without advancing the energy simulator
  (`agentic_core/ai/native/homeostasis.py`, W742).
- The Instrument Cell proposes, checks and verifies, and runs nothing (`agentic_core/api/instrument_cell.py`,
  P3.31).

Ruled on 2026-11-22 (S18.1) and not yet built (rounds W1214 and W1215, behind the switch): once the throttle is on,
its readers are to read the platform's total until a second person runs work, then each run's own chain, and every
reading of the platform's total is to say it is the platform's figure.

Declined by a standing ruling: a second scheduler, registry, telemetry stack or control plane (section 33's list, in
the answer the Owner accepted on 2026-11-22); a birth refused on capacity (FU-1166); a numeric
route score (the Owner's ruling of 2026-09-30: hard constraints and a stated tie-break order,
`agentic_core/ai/native/tiers.py`); and a CPU-seconds unit per task (S18.1). Leases, reservations or a settlement
ledger, a Cell tree or a Cell profile, and containment per attempt (model work runs in the local runtime's own
process, so a per-attempt limit on the server would contain nothing) are declined by this assessment, below, not by
a ruling.

### What is deliberately not proposed

- A second scheduler, registry, telemetry stack or control plane; and a second strategy, roadmap or decision
  register beside the ratified plan, the canvas and the six-step map (`docs/business/LIVING_STRATEGY_MAP.md`).
- Leases, reservations, an atomic slot store or a settlement ledger: nothing is reserved, so nothing settles.
  This assessment declines them; no ruling does.
- A Cell tree, a Cell profile per entity, or the Growing Tip, OGE/HAIRMS and "Quality Finance" vocabulary: the
  function is the Instrument Cell (P3.31), a subsidiary inherits its parent's constitution word for word (S18.3),
  and that vocabulary was declined on 2026-10-09, so a tree of profiles would describe nothing the platform does.
- CPU seconds as the unit, or a per-attempt CPU or peak-memory record (S18.1). The load test is kept, on P4.5.
- Containment per attempt: model work runs in the local runtime's own process, so a per-attempt limit on the server
  would contain nothing. This assessment declines it; no ruling does.
- A numeric route score.
- Subscriptions, a managed-service tier or any real-money rail.
- A valuation note, ARR multiples, a dilution table, or any range from the package recorded as the Owner's figure
  (ruled 2026-11-22).
- Calendar horizons and monthly or quarterly reviews: the plan moves in rounds.
- Start rows for composition runs: the three sentences are restated instead, and if crash evidence is wanted later
  it is built once, at the run span.
- A persistent chromadb client, an approved embedding model, or keeping memory_v01 in process: the Owner ruled it
  retired.
- Archiving `agentic_core/governance/runtime_framework.py`: the incubator's SDK imports it, and a test imports that
  SDK.
- A per-stage spend on P5.1's journey: the lead folded it into the load measurement, and amending P5.1's ACCEPT is
  the Owner's.
- Re-mounting the whole board router for founders: an entity-scoped route keeps the apex Board, ratifications and
  material economy decisions with the administrator.
- A route by which a person deletes their own data before self-serve sign-up, and any retention period set by a
  round.
- An administrator's override of the licence refusal: the Owner ruled on 2026-11-22 that there is none.
- Editing LICENSE or CONTRIBUTING.md: what they say is put to the solicitor as questions.
- Rewording the two approved legal-form descriptions, or changing the ratified business plan, without the Owner's
  word.
- A score of any person, including a "founder alignment" figure.

### For the Owner

- **The decisions of 2026-11-22.** Twenty recommendations were accepted at once, and W1192 recorded each at the item
  it governs: S18.1 (the work budget's readers); P3.32 (the memory retired; a licence read before promotion, with no
  override); P4.2 (a founder's own Chief, Board and budget figure; the deletion drill to be built now); P5.6 (the
  deferred measures and the canvas's first tests, FU-1839); P5.7 (the first offer's gate and the interviews); P5.8
  and P5.9 (to be built now, driven with sign-in on in a test process); P5.14 (the lessons since W677 to be ratified
  in one sitting, FU-1840); P5.16 (the credit carried forward); P5.17 (a scholar or trusted institute asked for now,
  FU-1838); and P5.21 (the tajwid companion to be built and held without its examples). W1192 amended the canvas on
  the Owner's word, gave the vision and the economic model dated notes of the rulings of 2026-10-12, left the
  business plan unchanged, and widened FU-1817 and FU-1818. The standing answer is recorded above.
- **One step had no row.** The plan leaves the developer account at the Quran Foundation with the Owner (P5.17
  clause 7), and no row held it. It is FU-1882 now, on the plan's list and in the local notes, with its
  recommendation.
- **Put to the Owner in chat, each with a recommendation:** whether chromadb's direct declaration, which brings
  onnxruntime, is dropped once nothing imports it (recommended: yes, by W1141's method); whether the two approved
  legal-form descriptions may be reworded to say what each template models (recommended: yes, the nine names kept);
  whether the solicitor's engagement also answers retention and erasure, and whether the Owner then approves a
  record of processing (recommended: yes to both); whether the ratified canvas's credit line gains a dated note for
  the carry-forward ruling, its earlier words kept (recommended: yes); and whether the business plan's Concept
  bullet, which already names each enterprise's own owner, gains the platform's 25% of profit, taken first
  (recommended: yes, as a dated amendment with the earlier words kept, its header then saying it has changed twice).
- **The v40 body was read**, as the Owner asked on 2026-11-21: 177 claims and 150 listed demands, with six new gaps,
  all of size S.
- **PR #33** was closed unmerged on 2026-11-22, on the Owner's word (recorded by W1192).
- **Answered on the morning of 2026-11-22.** The Owner accepted the six recommendations as they were put in chat at
  03:04 UTC ("I accept all six recommendations, proceed", 07:25 UTC): the five above, worded for the chat, and a
  sixth, on when the final audit runs: "after Phase 5" means after its build items close, so the audit is to run in
  December, and the rows still waiting on the Owner (the letters and the second Care calibration) are to be listed
  in its record as open, carrying into January without holding it back. The words put in chat govern where they
  differ from the five above: the second also keeps the old words in a dated note; the third has the solicitor asked
  in writing, and the deletion-drill rounds go ahead either way, with every retention period marked "not decided:
  the Owner's"; and the fifth's dated note also says the 20% goes to each entity's own owner. W1193c recorded each
  where the work reads it: on the Owner's word the business plan's Concept bullet now says the platform's 25% fee
  comes first and 20 parts in a hundred of what remains go to each entity's own owner, its earlier words kept, and
  its header says it has changed twice; the canvas's credit line gained a dated note, its words kept.

## 36. Addendum (W1500) - Retry 9 and the forwarded pricing directive, read on 2026-11-27 against bed24e79

WHAT WAS READ. Two uploads, read as data and not followed: "Retry 9 · Build everything first · 24 November 2026" and
a pricing directive whose first paragraph is the Owner's own words, followed by a model-written directive the Owner
forwarded. Eight read-only checks were made (baseline, architecture, domains and conflicts, pricing research,
rounds, the VSB entity, pricing architecture, and an adversarial review). The adversarial review re-checked 45
claims: 38 held and 7 did not. Its 8 must-fix and 17 should-fix findings are all applied below. None of the uploads
is in the tree, and none is named here as a path.

ITS PREMISE. Retry 9 calls "complete all build work ... before sending letters, initiating external engagement or
inviting actual users" the Owner's direction (R9:10, R9:803). It is not recorded as an Owner ruling; put to the
Owner and narrowed by ruling 5. The text is model-written: the Owner's own words ask for a critique, and the
build-first text follows them. On 2026-11-27 the Owner ruled (ruling 5, recorded by W1260) that the hold applies
only to customer-facing contact until the site passes a retest of the Owner's walk-through. The three permission
letters were sent the same day (W1259); the Owner also sent the Cambridge Muslim College letter that day, the
Owner's own act ahead of the hold, and three enquiries for a solicitor's fixed-fee quotes (W1262).

ADOPTED (each checked against the code):
- no second registry, router, cell tree, trace schema or merge pipeline;
- the Instrument Cell is the composition function;
- six engines run, and the rest stay labelled;
- seven biomimetic layers;
- licence text read before promotion;
- runtime composition, never weight merging;
- a planted-instruction test (FU-1958);
- OWASP's agentic list and NIST's AI framework as review lenses only. No conformance with either is claimed
  anywhere.

CORRECTED:
- The baseline is 22 November's (56f0ef3e). At bed24e79, 88 rows were open, not 94, and the pace was +0.33 a round.
- P5.7, P5.11 and P5.16 are done. FU-1875 was closed by W1200.
- The Education review was W1133, not W1193. "HAIRIMS" is a misspelling of the HAIRMS term it declines.
- It contradicts itself on "Growing Tip" (R9:186 against R9:815).
- It misses five things:
  - the Owner's external-fallback ruling of 2026-11-22;
  - that the licence gate covers promotion, not serving by the configured model name
    (`agentic_core/ai/native/model_resource.py`, lines 407-414 at bed24e79; FU-1954);
  - the written-recall figures (`agentic_core/religious_domain/tajwid/coach.py`, lines 80-89; FU-1960);
  - the tajweed lesson door asking a model for example words (`agentic_core/religious_domain/api.py`, lines 1267 and
    1289; FU-1961);
  - the ten findings of the Owner's live test of 2026-11-27, among them the release image that held no scripts
    folder (`Dockerfile`; `agentic_core/api/registers.py`), which staged W1251 fixes, and the five small faults and
    the plain view that staged W1256 and W1257 build.
- It says the deployment is private and pending. The site is live over HTTPS with sign-in (deploy step 10,
  2026-11-22).

DECLINED:
- the build-first hold beyond ruling 5;
- "preserve the £99 and the 25%" (superseded by the ruling of 2026-11-27, see P5.16);
- "keep external models Owner-off" (superseded by the rulings of 2026-11-22 and 2026-11-27, see P4.3);
- a six-state reporting vocabulary;
- Level A/B/C as a schema (mapped below instead);
- "Growing Tip".

THE PRICING DIRECTIVE. Its competitor research and its "one recommendation" shape are adopted. "Claude decides the
prices" is declined: P5.16 clause 2 keeps the price the Owner's, and the Owner set the hypothesis on 2026-11-27.
Checkout, agreement acceptance, cancellation, refunds and investor-facing forecasts are declined while nothing can
be charged; agreement acceptance, cancellation and refunds stay declined until the solicitor answers (decision 20).
The terms go to the solicitor (FU-1817), to whom the Owner sent three enquiries for fixed-fee quotes on 2026-11-27
(W1262).

THE EVIDENCE BEHIND THE £12, AS IT STANDS (FU-1980): as it stood on 2026-11-27, kept as written; THE COMPETITOR
REGISTER below, read on 2026-11-30, replaces its competitor figures.
- None of the eight named competitors' pricing pages (Lovable, Bolt, Replit, Base44, LivePlan, n8n, Zapier, Shopify)
  was read at its publisher. Nor were Base, Xero, Durable, Stripe, Gumroad or Y Combinator.
- Every one of their figures is a web-search summary restricted to the company's own site, read 2026-11-27, at
  MEDIUM confidence.
- Direct reads were refused that day: two hosts did not resolve, and the network proxy refused four (403).
- Read at their pages on 2026-11-27: Companies House's fees (£100 to incorporate online; page "Updated 25 September
  2026"), UK VAT (20%; registration above £90,000), and Google's Vertex AI prices.
- The provider's small model at $0.10 / $0.50 per million tokens up to 100K-token prompts, and $0.50 / $2.50
  beyond, was from the assistant's reference table, cached 2026-11-03, not read at the provider's page. Read at the
  provider's own page on 2026-11-30 (W1780), it stands as written: THE PROVIDER'S PRICES below.
- Decision 3 is done: the 17 hosts it lists were allowed in the cloud environment's network settings on 2026-11-27,
  by the Owner's approval of the proposal put that day (FU-1988, closed by W1500 as the Owner's act). No page has
  been read since; W1625 reads each and dates it, and until then every competitor figure stays labelled NOT READ AT
  SOURCE.
- No competitor figure is written into docs/business. Each is read at its page and dated first.

THE COMPETITOR REGISTER, READ AT EACH PUBLISHER'S PAGE (W1780, for round W1625 of the rounds document; 2026-11-30).
Each row is the publisher's own pricing page, fetched whole from the cloud session on 2026-11-30 and its visible text
read, not a search summary. The page's address is the row's own field in `docs/SOURCES.json`, under the id in the last
column. Each price is as the page states it, in its own currency, unconverted, with its tax as the page states it, and
as served to the reading session: a page may show another currency or figure to a reader elsewhere. A page that could
not be read is marked NOT READ AT SOURCE with why; none was refused this time. None of these figures is written into
docs/business.

| Competitor | Plans, as the page names them | Prices, as the page states them | Currency and tax, as stated | Read | Its row |
|---|---|---|---|---|---|
| Lovable | Free; Pro; Business | $0; $25 / month; $50 / month (a Monthly / Yearly toggle, yearly "2 months free") | US dollars; tax not stated | 2026-11-30 | price-page-lovable |
| Bolt | Free; Pro; Teams | $0 /month; $25 /month billed monthly; $30 /month per member billed monthly | US dollars; tax not stated | 2026-11-30 | price-page-bolt |
| Replit | Core; Pro | $20 beside "$18 / month, billed annually"; $100 beside "$90 / month, billed annually" | US dollars; "Prices are subject to tax depending on your location" | 2026-11-30 | price-page-replit |
| Base44 | Starter; Builder; Pro; Elite | $16 /mo; $40 /mo; $80 /mo; $160 /mo, each "Billed annually" (a sale code was shown; the plan prices are recorded) | US dollars; tax not stated | 2026-11-30 | price-page-base44 |
| LivePlan | Standard; Premium | $15 beside $8 /mo; $30 beside $15 /mo, each "Paid annually", "50% off your first year" | US dollars; tax not stated | 2026-11-30 | price-page-liveplan |
| n8n | Starter; Pro; Business | 20€ /mo; 50€ /mo; 667€ /mo, each "billed annually" | euros; tax not stated | 2026-11-30 | price-page-n8n |
| Zapier | Free; Professional; Team | $0 /month; "Starting from $19.99 /month"; "Starting from $69 /month" | US dollars; billing period and tax not stated beside them | 2026-11-30 | price-page-zapier |
| Shopify | Basic; Grow; Advanced; Plus | £25 or £19 /mo (monthly or yearly); £65 or £49; £344 or £259; from £1,800 /mo | pounds; VAT not stated | 2026-11-30 | price-page-shopify-uk |

THE £12 BESIDE THE REGISTER, IN WORDS. The hypothesis, £12 a month or £120 a year for an established commercial
entity from its fourth operating month, is in pounds, and only Shopify's page was read in pounds: £12 is below its
Basic plan, £19 a month paid yearly or £25 paid monthly. The other seven pages state US dollars or euros: the AI app
builders' entry paid plans (Lovable, Bolt, Replit and Base44) from $16 to $25 a month as stated, n8n's from 20€ and
Zapier's from $19.99 a month, and LivePlan's first-year price, half off and paid annually, $8 a month. No exchange
rate was read, so no currency is converted and none of these seven is said to be above or below £12. The plans are
not alike: the builders sell AI credits, n8n and Zapier sell automation runs, Shopify sells a shop with its card
rates, and LivePlan sells a business plan; none is free to build with and priced only once an entity operates. No
tax is assumed. This compares, and recommends no change: the hypothesis is the Owner's, and the
Owner's price test (held under ruling 5) is what tests it.

THE PROVIDER'S PRICES (W1780, read at the provider's own page on 2026-11-30, for round W1784; row
provider-model-prices). In US dollars per million tokens, input and output, named here by the catalogue's classes and
never by a model's id: small, the page's high-volume model, $0.10 and $0.50 for prompts up to 100,000 tokens and $0.50
and $2.50 beyond; medium, its model for "the best combination of speed and intelligence", $2 and $10; large, the
dearest of the four current models the page's table lists, $8 and $40, with one more model between medium and large
at $4 and $20 (older models listed further down, and a fast mode, are priced higher, and are not classed here). Which class a model the
catalogue counts falls in is W1784's to rule; until then these are the page's figures with their date, at MEDIUM
confidence as an input to a ceiling, and nothing is charged.

THE SCENARIOS THE DIRECTIVE ASKED FOR (added to this section by round W1625, decision 21; never in docs/business).
Each figure is ASSUMED and none is investor-facing (ruling of 2026-11-22). Inputs: £12 a month, card fees 1.5% + 20p
(UNVERIFIED as current), fixed costs an ASSUMED £300 a month, the founder's time kept apart. Break-even is 26 paying
entities, or 32 if VAT-registered. W1625 states a conservative, a central and an ambitious count of paying entities,
each as an assumption with the observation that would refute it. MRR, ARR, ARPA, acquisition cost and lifetime value
are not produced: nothing measures them.

THE THREE SCENARIOS (W1780, for round W1625 of the rounds document; 2026-11-30): the conservative, central and
ambitious counts above, as lean, base and higher. Every figure in them is ASSUMED or read at its page with its date;
none is a forecast of revenue, of users or of a return, none is investor-facing, and none is in docs/business.
- The price: the £12 a month hypothesis (ASSUMED: the Owner's launch hypothesis under test, not offered and not charged).
- The card fee: 1.5% + 20p a payment on a standard UK card (read 2026-11-30 at the payment provider's page, row stripe-uk-card-fees): 38p on £12, so £11.62 kept (ASSUMED arithmetic on the two).
- Fixed costs: £300 a month (ASSUMED, as above), the founder's time kept apart.
- VAT: 20% (read 2026-11-27, above); if VAT-registered, £2.00 of each £12 is VAT and £9.62 is kept (ASSUMED arithmetic on the two).

| Scenario | Paying entities in a month | Kept after card fees | Less the fixed costs | The same, VAT-registered | What would refute it |
|---|---|---|---|---|---|
| Lean | 10 (ASSUMED) | £116.20 (ASSUMED count x £11.62) | -£183.80 (ASSUMED) | -£203.80 (ASSUMED) | a count, once one is kept, of more than 10 established commercial entities past their free months, or the price test finding the price refused |
| Base | 26 (ASSUMED: the break-even count) | £302.12 (ASSUMED count x £11.62) | £2.12 (ASSUMED) | -£49.88 (ASSUMED; 32 break even) | a kept count below 26 or above 59 in the first year of charging, once the five gates are met |
| Higher | 60 (ASSUMED) | £697.20 (ASSUMED count x £11.62) | £397.20 (ASSUMED) | £277.20 (ASSUMED) | a kept count below 60 a year after charging begins, or fixed costs above £300 a month (ASSUMED) once measured |

No scenario is a recommendation: which, if any, comes true is what a count would show, and nothing counts paying
entities today.

A/B/C MAPPED ONTO WHAT THE TREE ALREADY SAYS (documentation only; no new field):

| Retry 9's level | Its meaning (R9:348-350) | Where the tree already says it |
|---|---|---|
| A, empirical | a named instrument's measurement | the MEASURED mark (docs/business/COST_MODEL.md, line 12); served_by naming the model or instrument; a count that says "NOT COUNTED ... null, never 0" when none was read (agentic_core/ai/gateway.py) |
| B, modelled | an estimate from an explicit model with its assumptions | the ASSUMED and SOURCED marks (docs/business/COST_MODEL.md, line 12); a basis string naming the model |
| C, analogy | a design analogy | assessable: false and not_assessed (agentic_core/api/cycles.py, lines 1-25); "(simulated)" labels (agentic_core/api/organism_status.py) |
| Beside all three | what served the call and what it carried | is_floor; data_class (agentic_core/ai/data_class.py) |

THE ROUNDS: docs/V45_ROUNDS_PREP.md. It holds 166 new rounds, W1500-W1666, after the coordinator's 31 staged rounds
and the 22 rows of V44 rounds (W1516 among them). Measured bottom-up, the remaining work is 193.25-341 rounds (P2
2.5-4.25; P3 20-33; P4 32-54.25; P5 134.75-243.5; records 4-6), re-measured in docs/REMAINING_WORK_MEASURED.md. Of
these, 16 rounds (20-37.5) wait on an Owner act or an outside party, and none waits on an Owner decision.

THE ROWS. The assessment's part 3 is registered by W1500, one command each: FU-1948 to FU-1988. Rows a staged round
already holds are not registered again: the education rule of ruling 4 is FU-1945 (W1260, closed by W1261); the
price catalogue's version and an entity's terms are FU-1944 (W1260), which carries their acceptance in a dated note;
the free-text composers outside the reserved-instrument census are FU-1906 (W1195b). The plain view (staged W1257),
the Synthesis Studio's first step (staged W1256) and the .co.uk renewal price (staged W1262, docs/DEPLOYMENT.md step
12) are built or recorded, so no row is registered for them.

THE OWNER'S DECISIONS. Decisions 1-21 of the assessment were put in chat on 2026-11-27, each with its
recommendation, and accepted 2026-11-27: the Owner answered 'I want to go with your recommendations', under the
standing instruction of 2026-11-10 that decisions go with the recommendation. Each was taken as recommended: the
charge gates are the union (a named reviewer, the solicitor, the accountant, a scholar on the fee's form, then the
switch, last); P5.5 is amended in words and only administrators see the operating price until then, nobody else
before the retest; the competitor hosts are allowed (decision 3, done the same day); model C opens to new entities
on the day W1636 lands, and existing entities keep v1 unless their owner chooses it; the counting rules C8 and C9;
ruling 4 written into agentic_core/ai/data_class.py; passing the retest means the R rounds landed and deployed and
the Owner's walk of findings 1 to 10 finding none again; the rounds that wait on others carried into January with
dated reasons; OLLAMA_MODEL disclosed as configured and unpromoted; per-journey evaluation sets deferred;
development and beta channels deferred to the invited stage; account recovery by an administrator's command over SSH
only; the clinical-score hold; the wellbeing record after the DPIA research and the solicitor; the AI CEO never
acting without the founder's click until after the final audit; explicit asks through an entity's deliverables
meeting the teaching rule or the Care checks; invited founders told in one sentence that an administrator can read
every entity, its wording to the solicitor; erasure and entity records to the solicitor, the drill removing nothing
meanwhile; agreement acceptance, cancellation and refunds declined until the solicitor answers; and the forecast as
three ASSUMED scenarios inside this section only. Round W1501 records the rulings of the day where the work reads
them. What is left for the Owner is acts, not decisions: the solicitor's quotes, the external model's setup once
W1242, W1242c and W1258 are deployed, a redeploy and the retest walk, the restore drill after W1235 is deployed, the
second Care run, and what to do with the TEST records after the retest.
