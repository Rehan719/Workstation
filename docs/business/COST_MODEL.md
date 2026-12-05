# Cost model — what running the platform would cost, with every value marked by where it came from

**DRAFT until the Owner ratifies it.** Written for plan item P5.7, clause 2 (row FU-807). It sets out what running this
platform would cost in three scenarios, with each cost marked quoted, sourced, assumed or not measured. It gives the
unit economics as formulas on what the Owner has ruled is charged, and keeps the founder's time apart. No cost is
filled in: nothing in this tree measures one, no supplier has quoted, and a money figure in a business document stands
only beside the Owner's ruling. It promises no zero bill.

## How to read this document

- Every statement carries a label: [observed] is read from this tree on 2026-11-13; [owner-defined] is a ruling of the Owner's, with its date; [inference] is reasoned from what was observed; [hypothesis] is a claim something would test; [owner decision] is the Owner's to make. [observed]
- A cost is marked one of four ways. QUOTED: a price a named supplier gave in writing for this platform, with the date. SOURCED: a provider's published price, with its page and the date it was read. ASSUMED: a value chosen only so a calculation can be run, said to be assumed wherever it appears. NOT MEASURED: everything else. [observed]
- No supplier has been asked for a quote [observed]. A provider's published price is stated only as SOURCED, with its page and the date it was read, as the Owner ruled on 2026-11-19 in row FU-1176 [owner-defined, 2026-11-19]. The SOURCED cells below are Google's, read on 2026-11-20 and listed with the deploy steps in `docs/DEPLOYMENT.md` [observed]. Every other cost is NOT MEASURED. An assumed money figure would need the Owner's ruling beside it, as plan item P5.6 holds for every business document [observed: `integration_tests/test_mvp_spine.py`].
- Nothing here is charged: amounts inside the platform are virtual WST, the one price the Owner has set is shown as set and not charged, and the real-money switch stays off (plan item P4.6). [observed]

## The three scenarios

- LEAN is the first deploy the Owner ruled: one small virtual machine on the free tier, private to the Owner, running the floor only, after a dry run has measured that the platform fits its memory (plan item P4.5). [owner-defined, 2026-10-12]
- In LEAN, the machine and its two disks fall inside the provider's free tier as the deploy steps lay them out, and the dry run measured that the platform fits the machine's memory (W1128); the machine's public address does not, and is charged, as the cost lines below say (row FU-603). [observed]
- In LEAN, the bill is not promised to be zero: a free tier has limits, and use beyond them is charged. [inference]
- BASE adds what opening to a first person other than the Owner would need: sign-in on (plan item P4.1), backups kept off the machine (`scripts/backup_stores.py`), the outside uptime check the Owner holds (row FU-1095), and a solicitor's view on where that person's data may be kept, since the free regions are in the United States (plan item P4.5). [inference]
- In BASE, each added part is NOT MEASURED, and the storage for a backup kept off the machine is the part most likely to leave the free tier. [hypothesis]
- HIGHER ASSURANCE adds the outside help scoped in `docs/business/PRODUCTION_HARDENING_BRIEF.md`: its ten separable parts, from an independent review to a handover, each with the evidence that would accept it. [inference]
- In HIGHER ASSURANCE, each part would be QUOTED by whoever is chosen to do it; none has been asked. [observed]
- A model served from outside is in no scenario: external calls stay off until the Owner switches them on (plan item P4.3), and the platform runs on its own floor without them. [observed]

## The cost lines

| Line | LEAN | BASE | HIGHER ASSURANCE | How it would be marked |
|---|---|---|---|---|
| The virtual machine | SOURCED: inside the free tier; its public address $0.005 an hour after one free hour a month, about $3.65 a month; the image's registry at most about $0.16 a month | SOURCED, as LEAN | NOT MEASURED | SOURCED from Google's pages, read on 2026-11-20 and listed in `docs/DEPLOYMENT.md` |
| Disk, and backups kept off the machine | none kept off it | SOURCED: daily snapshots of the data disk at $0.05 per GB a month in us-central1, each after the first holding only what changed | NOT MEASURED | SOURCED |
| Network out of the machine | SOURCED: 1 GB a month free from North America; the rate beyond it not read | SOURCED, as LEAN | NOT MEASURED | SOURCED |
| The outside uptime check | none | NOT MEASURED | NOT MEASURED | SOURCED, or none if the provider's free tier covers it |
| A domain name and certificate | none | NOT MEASURED | NOT MEASURED | QUOTED by the registrar |
| Outside review and hardening | none | none | NOT MEASURED | QUOTED, part by part |
| A solicitor, an accountant and a scholar | none | NOT MEASURED | NOT MEASURED | QUOTED by each adviser |
| The founder's time | kept apart below | kept apart below | kept apart below | the Owner's own rate |

- The table names only SOURCED amounts, each read at Google's pages on 2026-11-20 and listed in `docs/DEPLOYMENT.md`. A line marked "none" is not part of that scenario, and every cell still NOT MEASURED waits for a quote, a dated provider page, or the Owner's ruling. [observed]
- Before real money, a scholar's view on the fee's form, a solicitor's on the regulatory line and an accountant's on the books are each the Owner's to arrange (plan item P5.16); before another person's data is stored in the free regions, where it may be kept is a solicitor's question (plan item P4.5). [owner-defined, 2026-10-12]

## The founder's time, kept apart

- The founder's hours are the largest cost of the first months and are counted in no line above. [hypothesis]
- Founder cost for a period = hours spent in the period × the Owner's own hourly rate. Both are NOT MEASURED; the rate is the Owner's to set. [owner decision]
- Nothing in this tree records the founder's hours, so the formula has no input yet. [observed]

## Unit economics, as formulas

- What is charged is the Owner's ruling (plan item P5.16): the Quran platform and every Domain are free, for individuals and for institutions; generating an entity is charged once; and each generated entity pays a quarter of its profit for updates and maintenance, taken before its own split. [owner-defined, 2026-10-12]
- The once-only price is ninety-nine pounds, waived for a charitable or non-distributing entity. It is shown as set and not charged until a named reviewer's pass, a solicitor's view and the real-money switch all exist (plan item P5.16). The Owner set it on 2026-10-13, credited against the entity's first profit share. [owner-defined, 2026-10-13]
- By the Owner's ruling of 2026-11-22, the price, once charged, is credited against the platform's fees as they fall due, from the first, and carried forward until it is used up, with no conversion while money is virtual (plan item P5.16). [owner-defined, 2026-11-22]
- Contribution per entity generated = the once-only price − the cost of generating one entity. The cost is NOT MEASURED. [inference]
- The platform's share from an entity in a cycle = a quarter × the entity's profit for the cycle, where profit is revenue less declared costs less the prudential reserve, never below zero; once the price has been charged, each share is reduced by what remains of its credit until the credit is used up (the Owner's ruling of 2026-11-22). NOT MEASURED for any entity. [inference]
- Break-even entities generated in a period = (the fixed cost for the period − the platform's share received in the period) ÷ contribution per entity generated. NOT MEASURED. [inference]
- Months to recover what was spent to win a founder = that spend ÷ the platform's share from that founder's entity per month. NOT MEASURED. [inference]
- Gross margin = (revenue − the cost of delivering it) ÷ revenue. NOT MEASURED. [inference]
- A Domain answered for a person costs something to serve and earns nothing by its own price, so its cost belongs in the fixed cost above. [inference]
- The first-offer candidates in `docs/business/FIRST_OFFER_CANDIDATES.md` are Domain workflows, which are free; which comes first, and whether it leads a founder to generate an entity, is left to the Owner after the interviews. [owner decision]
- OWNER RULING 2026-11-27 (the recommendations accepted): model C, "free to build, flat fee to operate", is the launch hypothesis. The Quran platform, every Domain and the whole journey up to establishing an entity stay free; an established commercial entity would pay £12 a month or £120 a year from its 4th operating month, and a charitable, non-distributing or paused entity pays nothing; AI work is included up to a fair-use ceiling, past which the entity runs on the floor, with no overage bills. There is no default profit share and no default generation fee: the once-only price, its credit and the platform's quarter share in the bullets above, with the formulas built on them, are kept as superseded options, not deleted, among them "The once-only price is ninety-nine pounds" and the platform's share of "a quarter × the entity's profit for the cycle", and no formula above is changed by this note. Nothing is charged until four gates are met: a named reviewer's pass on what is generated, a solicitor's view, an accountant's view on VAT, and the Owner's real-money switch, last. The price test compares £8, £12 and £18, in interviews, and waits until the site passes a retest of the Owner's live walk-through (row FU-1839). No retroactive change: virtual platform-fee postings already in the books stay as recorded history. [owner-defined, 2026-11-27]
- OWNER RULING 2026-11-27, in the afternoon (the recommendations accepted): the gates before anything is charged are five, the four in the note above and a scholar's view on the fee's form: a named reviewer's pass on what is generated; a solicitor's view on consumer status, subscription duties and the regulatory line; an accountant's view on VAT and the books; a scholar's view on the fee's form; and then the Owner's real-money switch, last. The terms open to new entities only, on the day round W1636 lands; an entity established before then keeps the superseded terms unless its owner chooses the new ones; the first billable month is the fourth full UTC calendar month after the month of establishment, and a month can be billed if the entity was active at any moment in it. Nothing is charged. [owner-defined, 2026-11-27]
- Under the launch hypothesis (plan item P5.16, the Owner's ruling of 2026-11-27), the platform's income per entity-month would be the operating fee less card fees and the external model's cost for that entity, which the fair-use ceiling caps; the ceiling's level is not set. No competitor's figure is stated in this document. NOT MEASURED. [inference]

## The seven investment gates

- Plan item P5.7 asks for the seven investment gates and which one is evidenced today. The founder playbook the clause was chartered from was not received, so the gates are the ones the Owner ruled. [observed: `docs/INSTRUMENT_CELL_BRIEF_ASSESSMENT.md`]
- OWNER RULING 2026-11-19 (FU-1191): the seven gates are the six switches of plan items P4.1 to P4.6, and a first offer the interviews support. [owner-defined, 2026-11-19]
- OWNER RULING 2026-11-22 (the recommendation accepted): the first offer's gate is evidenced when at least five interviews are recorded in the notes template and the Owner's choice of offer is recorded with its reasons. [owner-defined, 2026-11-22]
- A switch's gate is evidenced when its pre-flight has been measured and the switch reads on where the platform runs; the first offer's is evidenced when interviews recorded in the notes template of `docs/business/FIRST_OFFER_CANDIDATES.md` support it. Each row below is marked from what this tree shows, and none is invented. [owner-defined, 2026-11-19]

| Gate | What this tree shows | Evidenced |
|---|---|---|
| P4.1 sign-in | AUTH_ENABLED reads false unless it is set (`agentic_core/auth/core.py`), and the committed Render file sets it false (`render.yaml`); on the release machine the startup script (`deploy/gcp/startup.sh`) takes it from the machine's own auth-enabled setting, the Owner's switch, and publishes no public port without a domain, HTTPS and sign-in; the readiness round's thirteen rows are closed | no |
| P4.2 self-serve sign-up | SELF_SERVE_SIGNUP_ENABLED reads false unless it is set (`agentic_core/auth/core.py`); the invited stage before it has not been run | no |
| P4.3 external models | AI_ALLOW_EXTERNAL reads false unless it is set, and the image sets it false (`Dockerfile`); no key is held | no |
| P4.4 managed Postgres | deferred by the Owner on 2026-10-12 and recorded as a boundary; the file store is what runs | no |
| P4.5 production deploy | the dry run's rows (FU-603, FU-1156) are done, so its pre-flight is measured; no deploy is recorded, and the first is the Owner's, with its first restore from a snapshot (FU-1288) | no |
| P4.6 real money | REAL_MONEY_ENABLED is False in the code (`agentic_core/economy/owner_payments.py`), and stays so until a compliance and KYC review by qualified people | no |
| A first offer the interviews support | the interview guide and notes template exist; no interview is recorded in this tree | no |

- So no gate is evidenced today. [observed]
- OWNER RULING 2026-11-22 (the recommendation accepted): no valuation or investor-facing material is made until P5.1's measured walk, the interviews, the first deploy, a chosen legal form and the solicitor's answer on the licence and title exist, and no range from the outside commercial package the Owner supplied for assessment is ever recorded as the Owner's own figure. [owner-defined, 2026-11-22]
