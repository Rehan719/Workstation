# Which business and product metrics are measured, and which are not

**DRAFT until the Owner ratifies it.** Written in W878 for plan item P5.6 (row FU-743) on 2026-11-12, from this tree,
and moved here in W1154 beside the other business documents of that item. A metric is MEASURED only when a route
returns it from a store the platform writes as the thing happens; PARTLY when it is returned with a stated limit that
changes what it can be read as; NOT MEASURED when nothing records it, and then the row says what would measure it.
Every amount of money below is virtual WST: no real-money rail is enabled, and the switch is the Owner's.

## How to read this document

- MEASURED: a route returns the metric from a store the platform writes as the thing happens. [observed]
- PARTLY: a route returns it with a stated limit, and the limit changes what it can be read as. [observed]
- NOT MEASURED: nothing records it, and the row says what would measure it. [observed]
- Each MEASURED or PARTLY row names a route this app serves, and each NOT MEASURED row says what would measure it. The guard (test_w878) reads the table, and a row moves from NOT MEASURED only with its source. [observed]
- No figure is copied here: each is read from its route when it is wanted, so nothing in this document goes stale. [observed]

## The metrics

| Metric | State | Definition | Source | Denominator | Freshness | What would measure it |
|---|---|---|---|---|---|---|
| One person's journey, concept to commercial output | MEASURED | one journey's stages (the journey, the entity, its deliverables, the version its founder accepted, the price, the sale, the shipped body, the export, the cycles), each read back from the store it was written to: what it produced and what served it, or that it produced nothing and why (W1825, P5.1) | GET /api/v1/genesis/journey/{journey_id}/summary | one journey, its owner's | computed from the stores on each read; nothing in it is stored (driven for every legal form as two people by test_w1824, read by test_w1825) | - |
| Entities established | MEASURED | registered living entities on the roster | GET /api/v1/economy/living-vsbs | none (a count) | read from the roster on each request | - |
| Revenue recorded per entity | PARTLY | revenue each entity's ledger holds | GET /api/v1/economy/ledger/{vsb_id} | none | per cycle | each figure says where its value entered (W881, FU-1010): a number the caller typed at the cycle, a recorded event, or a return received; it is recorded, not earned from a customer |
| Capital fund contributions and allocations | MEASURED | what cycles paid in, what was allocated, and what was set aside and not received | GET /api/v1/fund/status | the pool, part of it an unfunded seed (said on the route) | read from the fund store on each request | - |
| Real-money revenue | NOT MEASURED | money received from a customer | none | - | - | settled transactions from a live payment provider, which needs the Owner's real-money switch |
| Customers who pay | NOT MEASURED | people or organisations paying for the product | none | - | - | an account with a subscription or a purchase record, which needs billing (the Owner's decision) |
| Projects created, by stage | MEASURED | projects on disk, by lifecycle stage, with their outputs | GET /api/v1/projects/stats/summary | none (counts) | read from the project store on each request | - |
| AI calls and what served them | MEASURED | each recorded run: what served it (the floor, a local model, an external one), how long it took, whether it produced output | GET /api/v1/operations/summary | recorded runs in the store, the rows from before the suite's isolation counted apart (W855) | appended as each run ends | - |
| Output quality pass rate | PARTLY | runs a quality gate passed, of the runs a gate assessed | GET /api/v1/operations/rankings | gate-assessed runs only; floor text is not assessable, so on a floor-only deployment the rate is over few or no runs | appended as each run ends | the basis on the route says how many runs carry a verdict |
| Which model is serving | MEASURED | the resource that served the most recent successful completion, beside the one predicted | GET /api/v1/native-ai/status | one row | history, not a live probe (said on the route) | - |
| Work done: seconds and tokens | PARTLY | the work budget's spend: wall-clock seconds always, tokens only where a serving model reported a count | GET /api/v1/organism/status | the window the budget keeps | as each run spends | tokens stay null until a model counts them; the floor counts none |
| A learner's Quran memorisation progress | MEASURED | the reviews scheduled and done for one learner (SM-2) | GET /api/v1/qep/hifz/progress/{uid} | that learner's items | as each review is recorded | - |
| Learners across the platform | NOT MEASURED | how many learners there are and how many keep going | none | - | - | a count over the learner store by last review date |
| Support satisfaction | PARTLY | satisfaction a person recorded after a support answer | GET /api/v1/support/satisfaction | the answers someone rated, not all answers | as each rating is recorded | - |
| Deliveries a person accepted | MEASURED | an entity's cascade run accepted, version by version, by its owner | GET /api/v1/swarm/cascade/runs | the entity's runs listed | as each acceptance is recorded (W851) | - |
| A person completing a task | NOT MEASURED | someone finishing what they came to do with a tool | none | - | - | an event when a tool's output is saved, exported or accepted, per person and per tool |
| A person returning | PARTLY | people who signed in or renewed a sign-in on two or more distinct days, and who came back within 7 and 30 days of their first (W1710) | GET /api/v1/auth/returns | the accounts with a sign-in day in the window, or with a first day (said on the route) | as each sign-in or renewal happens, one entry an account a day | - sign-in days only, recorded only with sign-in on and only from W1710: a day counts a sign-in, not use; counted across people, never per person |
| An output kept or used | PARTLY | outputs a person saved to their workspace | GET /api/v1/user/workspace | that person's own history only; no count across people or tools | as each save happens | a count over the workspace store per tool would make it a metric |
| Time to a first useful output | NOT MEASURED | how long from arriving to a first output the person keeps | none | - | - | the time between a person's first visit and their first save, per person |

## What is not measured, and what that means

- Nothing records a person completing a task, or keeping an output across people, so this tree supports no statement about use or satisfaction across people. A person returning is counted from sign-in days alone (W1710: one entry an account a day, by its account id, only with sign-in on), which says a sign-in, not use. [observed]
- Real-money revenue and customers who pay are not measured: no real-money rail and no billing exist, and both are the Owner's to switch on (real money is plan item P4.6). [observed]
- Revenue per entity is recorded, not earned: each figure says where its value entered, a number the caller typed at the cycle, a recorded event or a return received (row FU-1010, built in W881). [observed]
- The output quality rate covers only the runs a quality gate assessed. Text the floor composes is not assessable, so on a floor-only deployment the rate is over few runs or none. [observed]
- Tokens are counted only where a serving model reports them; the floor counts none. [observed]
- Building what would measure each missing metric is a later item for the Owner to schedule; this item builds no telemetry. [plan item P5.6]
- On 2026-11-22 the Owner put the measures this document defers on their list (row FU-1839): the return measurement (one sign-in day per person) is built before the invited stage of plan item P4.2; the channel and price tests come after the first deploy, each the Owner's act; learners across the platform, a person completing a task and time to a first useful output are carried by that row, not yet scheduled. [owner-defined, 2026-11-22]

## What this document does not do

- It states no figure, builds no telemetry, and says nothing of how many people use the product. [observed]
