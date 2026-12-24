# Wave 4 / 4b re-evaluation and re-plan

Planning only. Not for landing as is: the coordinator adopts it into the plan. Nothing here is built, sent, switched on
or approved.

Read on int-base (8c12326b) and compared with main (1eb93598). "FDP" below is `docs/FABLE_DELIVERY_PROMPT.md`.
Builder-days are the plan's own sizing unit. They are judgements made against the earlier sizes, not measurements.

## Baseline, recalculated from the tree

| What | Result | How |
|---|---|---|
| Plan and register | `ok`: 2,383 rows (182 open, 2,180 done, 21 dropped); 388 plan items, 310 done, 78 open | `followups.py check`; FDP:1981 for the item split |
| Open rows | 1 high, 84 medium, 97 low; 61 of them wait on the Owner | `docs/FOLLOWUPS.json` |
| Main, for comparison | 2,362 rows, 199 open; 69 holds | `git show` of main |
| Assurance graph | current, no orphan | `assurance_graph.py --check` |
| Reach | 791 of 1,297 operations reached by a page; 506 not (447 genuine, 59 legacy) | `reach_audit.py` |
| Recovery audit | 0 orphans, 0 deleted, 0 unfilled, 5 optional imports off, 36 "unwired" candidates | `recovery_audit.py`, run one part at a time |
| Recovery audit, archived part | 1,011 of 1,436 archived Python modules are named by nothing live | See the note below |
| Holds | 69 rows: 66 built, 3 unbuilt (H04, H05, H06); none released | `docs/HOLDS_REGISTER.json` |
| Before public release | 69 items, all open: 47 match a hold, 17 regulatory, 3 supply chain, 2 activation | `docs/BEFORE_PUBLIC_RELEASE.json` |
| Scholar list | 24 items, all awaiting a scholar | `docs/SCHOLAR_REVIEW_LIST.json` |
| Regulatory rows | 17, all unresolved; the register's own check is `ok` | `regulatory_register.py --check` |
| Dependencies | audited 24 Dec: 1 open (low), 35 fixed; the Python side is not recorded | `dependency_audit.py --check` (offline, against the kept record) |
| README figures | match the tree (the script does not read the test count) | `readme_figures.py` |

Notes on the instruments:

- **The archived part.** The script's own version did not finish in 170 seconds. The figure comes from a scratch script
  that applies the same rule to a set of words. It is a count of names, not proof that a module is dead.
- **The 36 "unwired" routers are candidates, not findings.** The list includes `api/org.py`, which other instruments show
  is served.
- **The history secrets scan** (`privacy_check.py --history`) was stopped after 150 seconds. It gave no result, and a
  partial run is never a pass.

## 1. Verification of the two outside texts

Verdicts: TRUE, PARTLY, REFUTED, OUTDATED, UNVERIFIABLE (from this tree), OVERRIDDEN (an Owner ruling decides it).

### Wave 4 text

| # | Claim or request | Verdict | Evidence |
|---|---|---|---|
| 1 | There is no CBDO and no Business Development CoE | TRUE | No code names a CBDO. BD exists only as an eight-stage text engine: `agentic_core/api/intelligence.py:13` |
| 2 | The C-suite needs one catalogue | TRUE, and worse than stated | Several lists disagree: 16 agents (`api/swarm.py:62`), a default five (`api/swarm.py:622`), six CoEs (`facts.py:34`), another CoE map (`api/transformation_orchestration.py:304`), a four-officer blueprint (`catalog/bto.py`, `_build_component`) |
| 3 | 23 CoEs are needed | UNVERIFIABLE as a number | The tree has six. The catalogue should follow functions, not a target count |
| 4 | The Chief is a charter, not a trained twin | TRUE, already said | `api/board.py:6`, `api/board.py:69` |
| 5 | VSB generation uses a substantially fixed four-stage template | TRUE | `api/resource_fabric.py:4393`, used at `api/genesis.py:1649`; the spawn door says so itself (`api/vsb.py:4662`) |
| 6 | BTO tasks need a requirement, an owner, a budget and acceptance, with AI output a draft | PARTLY, mostly built | Objective, seat, expected output, criterion and human reviewer: `org/assignments.py:230`. Drafts: `org/assignments.py:48`. No budget on an assignment; a commission has an optional exposure limit (`api/commissions.py:235`) |
| 7 | The Agent Hub does not execute | TRUE | `api/agent_hub.py:12`. The execution path is elsewhere: commissions and the one job queue (`api/commissions.py:713`, `organism/jobs.py:538`) |
| 8 | Website, application and installable PWA per entity | PARTLY | Generators exist (`api/vsb.py:1331`, `:1843`), and a phone manifest. The web app shows the entity's plan; it is not the business's own application |
| 9 | Never claim native store apps | TRUE, kept | The generator's own words: `api/vsb.py:988` |
| 10 | Independent deployability | PARTLY | The handover is done (P5.4, FDP:8243). Tests in the box and reproducible bytes are G116's |
| 11 | Optional human resources | PARTLY | A seat holds a label and an account id only, by ruling (`api/people.py:24-25`). No kind of engagement (employee, contractor, adviser, volunteer) exists |
| 12 | Optional physical assets | PARTLY, mostly built | Records with six separate facts, insurance and maintenance evidence among them (`api/assets.py:40-50`). No premises or inventory kind, no lease or depreciation cost in the virtual books |
| 13 | Biomimetic labels overstate what runs | OUTDATED | Each layer now states what it is: `vbs/quality.py:44-95`. One of seven contributes a value to a quality record |
| 14 | A controlled learning cycle, with no autonomous production change | PARTLY, mostly built | Phase 7 is done (FDP:10631-10954). The organisation's own learning is still counts and proposals (`org/observations.py`) |
| 15 | Instrument Cell capability contracts are missing | REFUTED in the main | 88 contracts, all 88 stating their needs: `docs/FABRIC_CONTRACTS.json`, `api/instrument_cell.py:642`. Availability `:424`, smallest set `:729`, assessment `:931`. Residual: a role's permission and budget |
| 16 | 16 named source profiles, each verified independently | PARTLY | All 16 exist (`agentic_core/migration/profiles/`). All 16 say "not verified against the live service". Known mismatches: FU-3010, FU-3011 |
| 17 | The migration lifecycle, synthetic data only | TRUE, built | Phase 16; a real customer waits for the Owner's word (P16.26, FDP:15231) |
| 18 | The Owner's five interviews are recorded | REFUTED for this tree | "No interview is recorded in this tree": `docs/business/COST_MODEL.md:80`. FU-1818 is open |
| 19 | Teacher lesson planning is a hypothesis | TRUE | `docs/business/FIRST_OFFER_CANDIDATES.md:41` |
| 20 | Competitor benchmarks with sources and dates | Absent, may be done | No competitor figure is stated (`COST_MODEL.md:63`). The price catalogue records that price pages may be read |
| 21 | Preserve Model C and five preconditions | TRUE | `COST_MODEL.md:61-62`. The first billable month is the fourth |
| 22 | Real money stays off | TRUE | `economy/owner_payments.py:35` |
| 23 | Commercial measures never invent figures | TRUE for today's measures | `docs/business/METRICS_MEASURED.md`. BD has no records to measure yet |
| 24 | Security programme (SBOM, supply chain, drills, incidents) | PARTLY, mostly built | SBOM export `scripts/capability_census.py:1449`; threat model and drills exist. Encryption at rest was not checked here |
| 25 | Classify and clean `_archive/` | A real gap | 2,648 tracked files, 66 MB. No per-file class exists. 33 files outside it name its paths |
| 26 | A history-wide secrets review must be built | REFUTED | The tool exists: `agentic_core/privacy_exposure.py:392`. What is missing is a full run on a mirror clone, the Owner's act |
| 27 | Claude never certifies its own work | TRUE, a standing rule | "An AI role may only narrow": FDP:13321 |
| 28 | Valuation, investor material, outside pound figures | OVERRIDDEN | Excluded: the Owner's ruling of 22 Nov |

### Wave 4b text

| # | Claim or request | Verdict | Evidence |
|---|---|---|---|
| 29 | IVVA is needed as a new programme | PARTLY | Phase 13 has 15 of 22 items done (FDP plan block). What is new is the agency: a standing body, its queue work and its reporting line |
| 30 | 25 acceptance tests and 12 cases | TRUE, both exist | `docs/IVVA_ACCEPTANCE.json` (25), `docs/ASSURANCE_CASES.json` (12) |
| 31 | Re-verification on change, by schedule | PARTLY, and OVERRIDDEN in part | Staleness marks exist (`scripts/assurance_stale.py`). A scheduled assurance job was ruled "not built" on 11 Dec: `docs/IVVA_ACCEPTANCE.json:285` |
| 32 | A signed, version-specific manifest | TRUE, built | `holds.py`, the release manifest, signed by the Owner's key. The key itself waits on FU-2453 |
| 33 | Read-only verifier, immutable commit, calibration first | PARTLY | The audit's instruments do this. The counted run has not happened (FU-1086) |
| 34 | 69 release items to reconcile | TRUE | Counted above. The 69 holds are a different list of the same length |
| 35 | H25, H39, H40 and H69 stay restricted | PARTLY | H39, H40 and H69 read "never to the public". H25 never opens for review accounts (`holds.py:30`) |
| 36 | 24 scholar items as review packs | TRUE as a count | All 24 await a scholar. No AI approves one |
| 37 | 17 regulatory assessments to prepare | TRUE | All unresolved. Nine name no primary source (FU-2754) |
| 38 | The Online Safety row covers the features it should | REFUTED | It names H11, H12, H14, H28, H32, H44 (`docs/REGULATORY_APPLICABILITY.json:23`). It misses H55, H58, H59, H64, H65 and H67; H15 also needs a decision |
| 39 | The release gate covers public opening | REFUTED | `release_gate()` is read by one route (`api/release_lists.py:34`) and by `holds.py`. Sign-up reads only its own switch (`auth/core.py:1754`, `:1775`). Genesis, Law and Care pages ask no hold |
| 40 | The release list still names tinypool and vitest as open | TRUE, a stale register | `docs/BEFORE_PUBLIC_RELEASE.json:515`, `:531` against "fixed" at `docs/DEPENDENCY_AUDIT.md:27` |
| 41 | The README's test count is dated 22 Nov | TRUE | `README.md:223` says 1,330. The tree now defines 2,796 test functions; that is not a pass count |
| 42 | Plan reads are slow and refused at four callers | TRUE | FU-2994, open; `docs/DEPLOYMENT.md:1243-1255`: a median of 72 seconds. An upper bound, says the row |
| 43 | Licence history: Apache 2.0 before 28 Nov, reserved since | TRUE | `LICENSE:1-5` |
| 44 | Outside penetration and load tools | OVERRIDDEN | "None added", ruled 11 Dec: `docs/IVVA_ACCEPTANCE.json:305` |
| 45 | UK legal list (consumer law, VAT, ICO, payments and the rest) | UNVERIFIABLE here | No network. Each is a question for the professional, prepared from the 17 rows |

**Two findings neither text saw**

1. **Wave 4 makes the audit's evidence stale.** Any product edit after the audit marks slices to be re-assessed before
   public release (`scripts/assurance_stale.py:9-12`). I mapped likely Wave 4 files. `organism/jobs.py`, `holds.py`,
   `facts.py` and `org/assignments.py` each mark **every** one of the 29 slices. So Wave 4 must end with a re-assessment.
2. **22 of the 69 release items name no hold, and an item that names no hold gates every hold** (`holds.py:41-48`). The 17
   regulatory rows are among them. Until G121 scopes them, an EU-only row holds back a UK feature.

## 2. The existing rounds, G106-G131

One rule changes many sizes. A round with two reviews is at most 4 to 5 builder-days, by the Owner's ruling of 28 Nov
(FDP:9568). **G108, G109, G110, G112, G115, G119 and G124 all broke it.** The same ruling gives one review to records,
documents, pages and tests.

| Round | Verdict | Days, was → now | Reviews | Reason, and what it absorbs |
|---|---|---|---|---|
| G106 Charter, Phase 18 | Keep, merge G118 in | 2.0 → 2.5 | 1 | One charter for both halves. **Drop the audit gate key**: the audit comes first, so P18 is listed after it and never holds it |
| G107 Catalogue and coverage | Keep, resize | 4.75 → 5.0 | 1 | Absorbs the C-suite list, the CMO/CBDO/CPO/CFO/COO/CLO split, CoE-to-sponsor-to-BTO ties and duties that may not be combined. Replaces the disagreeing lists with one. Places IVVA as an arm's-length seat |
| G108 Business Development | Split | 6.5 → 4.5 + 4.0 | 2 + 2 | G108a: the CBDO, the CoE, Board oversight, the 17 steps as states on existing commissions, no outbound act. G108b: BD records and measures (section 3) |
| G109 The designer | Keep, resize | 5.25 → 4.75 | 2 | Now also replaces the fixed four delivery stages with stages composed for the entity. Growth re-reads move to G112 |
| G110 Every role runs | Split | 6.5 → 4.5 + 3.0 | 2 + 2 | G110a: seat → assignment → commission → job, with a permission and budget (the Instrument Cell residual). G110b: standing duties and the hub feeding that one path |
| G111 Service identity | Keep, **move before G110** | 3.75 | 2 | Otherwise jobs run without an identity first and are refitted later |
| G112 The organisation learns | Resize | 5.25 → 4.25 | 2 | Phase 7 already has shadow runs, replay, review and stop. Keep only outcomes, role observations, growth re-reads and lessons |
| G113 The hierarchy seen | Keep | 3.75 → 3.5 | 1 | A page round |
| G114 End to end, records | Keep | 3.5 | 2 | Absorbs the text's A-L demonstration as its script. Runs last in Wave 4 |
| G115 The business's own application | Split | 7.25 → 4.5 + 3.75 | 2 + 1 | G115a: archetypes, two kits, coverage measured. G115b: three kits and the real offer. Client-side; an installable web app, never a store app |
| G116 Repository complete | Keep | 3.25 → 3.0 | 1 | The handover is already done (P5.4) |
| G117 Vital signs | Resize | 4.0 → 3.0 | 1 | Layer labels are already honest. Keep the entity's own readings, setpoints and the unused regulators' archive |
| G118 Charter 4b | Merge into G106 | 1.75 → 0 | - | One charter is enough |
| G119 IVVA running | Split | 6.0 → 4.5 + 4.0 | 2 + 2 | G119a: agency record, job kinds on the one queue, findings to rows and QMS, started by a person. G119b: triggers, re-verification, session requests, G120's ingestion |
| G120 Riders in G44/G45 | Drop as riders, merge into G119b | 3.25 → 0 | - | Those rounds will have run already. Only reading their records afterwards remains |
| G121 Touch census | Keep, **first of 4b** | 4.0 | 2 | Confirmed by finding 38. Also gives the 22 unscoped items their holds |
| G122 Hold-release preparation | Keep, merge G125 in | 4.0 → 4.75 | 2 | Adds the manifest draft for an exact commit |
| G123 The gate reads the matrix | Keep, second of 4b | 4.5 | 2 | Confirmed by finding 39. It can only refuse |
| G124 Outside-review minimiser | Resize | 5.5 → 3.5 | 1 | The dossier generator is already chartered as P13.18 and unbuilt. Build that; do not add a second. The solicitor is the only professional before launch (FDP:314) |
| G125 Release scopes A/B | Drop the scopes, merge the draft | 2.75 → 0 | - | Release is already per hold, with a manifest that names the holds and the audience |
| G126 Supply chain | Resize | 3.25 → 2.0 | 1 | SBOM, licence census and audit exist (P13.22). Keep image contents, the IVVA wiring, the stale register items and the README test count |
| G127 Capacity | Merge G129 in | 2.75 → 3.0 | 1 | FU-2994 already exists on P4.5. See decision 3: it may be wanted sooner |
| G128 IP and licence history | Keep, resize | 2.5 → 2.0 | 1 | The licence change is one dated fact. The pack feeds the solicitor's review |
| G129 Cost and fair use | Merge into G127 | 2.75 → 0 | - | The usage tally is built (`economy/usage.py`) |
| G130 Each entity's own IVVA | Keep | 5.0 → 4.75 | 2 | The entity's evidence store (E0-E3) exists (`assurance/entity.py`). Adds its jobs and requests |
| G131 Dossier and records pass | Resize | 2.25 → 1.5 | 1 | The dossier goes to G124. Keep the records pass and the re-assessment's worklist |

## 3. New rounds, only for genuine gaps

| Candidate | Answer | Where |
|---|---|---|
| Optional human resources and physical assets | **New round G132** | Below |
| Archive classification and the Owner's move | **New round G133** | Below |
| Commercial-evidence measures | A real gap, but part of BD | G108b: every figure marked actual, forecast, assumed or simulated; benchmarks with source and date |
| Instrument Cell contracts | No round; 88 contracts exist | The permission and budget residual is in G110a |
| Migration profiles checked live | No round | Rows FU-2846, FU-3010, FU-3011 and FU-2750 hold it. It needs the Owner's own exports, and no outside account may be made yet |
| History-wide secrets review | No round; an Owner act | One full run on a mirror clone. A round only if it finds something |
| Dependency-register reconciliation | No round | G126. The sign-off stays the Owner's |
| README re-baseline | No round | G126 |

| Round | What it builds | Rows | Days | Reviews | Item | Lane | Owner decision |
|---|---|---|---|---|---|---|---|
| G132 People and things, optional | Default stays zero employees. A person's seat may state a kind of engagement; an AI is never shown as employed. Premises, equipment and inventory kinds. Lease and depreciation as virtual cost lines a person enters. No tax, payroll or statutory figure | 5 | 4.0 | 2 | P18.20 | A | Decision 8 |
| G133 The archive classified | A read-only script giving every archived file one class, its live references, duplicates and SHA-256. A personal file is flagged by path, never quoted. It moves nothing | 3 | 2.0 | 1 | P18.21 | C | Decision 9 |

## 4. Order, dependencies and total

**Before any of this, unchanged:** the audit (G44/G45) → its fix round → the AI tester passes → the live pass → the demo
refresh (G104). Then G106.

**Lanes.** A: the organisation. B: the entity's product. C: IVVA and release. Two rounds that edit the
same one of `genesis.py`, `vsb.py` or `jobs.py` never run side by side.

| Step | Lane A | Lane B | Lane C |
|---|---|---|---|
| 1 | G106 charter (alone) | | |
| 2 | G107 | | G121 |
| 3 | G111 | | G123 |
| 4 | G109 | | G128 |
| 5 | G110a | G115a | G126 |
| 6 | G110b | G115b | G133 |
| 7 | G108a | G116 | G119a |
| 8 | G108b | G117 | G119b |
| 9 | G112 | | G122 |
| 10 | G132 | | G124 |
| 11 | G113 | | G127 |
| 12 | G114 | | G130 |
| 13 | | | G131, then the closing runs |

| Round | Needs | Rows | Days | Reviews | Item |
|---|---|---|---|---|---|
| G106 | the live pass | 14 | 2.5 | 1 | charters P18.1-P18.21 |
| G107 | G106 | 7 | 5.0 | 1 | P18.1 |
| G111 | G107 | 6 | 3.75 | 2 | P18.5 |
| G109 | G107 | 7 | 4.75 | 2 | P18.3 |
| G110a | G109, G111 | 5 | 4.5 | 2 | P18.4 |
| G110b | G110a | 3 | 3.0 | 2 | P18.4 |
| G108a | G107, G110a | 5 | 4.5 | 2 | P18.2 |
| G108b | G108a | 5 | 4.0 | 2 | P18.2 |
| G112 | G110b | 5 | 4.25 | 2 | P18.6 |
| G132 | G107, decision 8 | 5 | 4.0 | 2 | P18.20 |
| G113 | G112, G132 | 4 | 3.5 | 1 | P18.7 |
| G115a | G109 | 5 | 4.5 | 2 | P18.9 |
| G115b | G115a | 5 | 3.75 | 1 | P18.9 |
| G116 | G115b | 5 | 3.0 | 1 | P18.10 |
| G117 | G110b | 4 | 3.0 | 1 | P18.11 |
| G114 | every round above | 5 | 3.5 | 2 | P18.8 |
| **Wave 4** | **16 rounds** | **90** | **61.5** | | |
| G121 | G106 | 7 | 4.0 | 2 | P18.14 |
| G123 | G121 | 6 | 4.5 | 2 | P18.14 |
| G119a | G107, G110b | 5 | 4.5 | 2 | P18.12 |
| G119b | G119a, decision 5 | 6 | 4.0 | 2 | P18.12, P18.13 |
| G122 | G121, G119a | 8 | 4.75 | 2 | P18.15 |
| G124 | G121, G122 | 6 | 3.5 | 1 | P18.16, P13.18 |
| G126 | G106 | 5 | 2.0 | 1 | P18.17 |
| G127 | G119a | 6 | 3.0 | 1 | P18.17, P5.2 |
| G128 | G106 | 4 | 2.0 | 1 | P18.16 |
| G130 | G111, G119b | 7 | 4.75 | 2 | P18.18 |
| G133 | G106 | 3 | 2.0 | 1 | P18.21 |
| G131 | every round above | 4 | 1.5 | 1 | P18.19 |
| **Wave 4b** | **12 rounds** | **67** | **40.5** | | |
| **Total** | **28 rounds** | **157** | **102.0** | | |

**The honest total is 102.0 builder-days, against 106.0 before.** Read it with these limits:

- **It is not a big saving.** The cuts paid for two new rounds (6.0 days) and for BD done properly.
- **It leaves out the closing runs.** These are the re-assessment of stale slices, a tester pass and a live pass. They are
  runs, not build. Size them from the first audit's measured cost once it exists.
- **It leaves out found work.** The plan has run over before: Phase 1 was estimated at about 14 rounds and took 48
  (FDP:2249).
- **It leaves out the 78 plan items still open today.** Most of them come before the audit or belong to it.

## 5. Decisions for the Owner

D-W4-0 (the split) is **replaced by the Owner's order of 24 Dec**: audit and fixes, tester passes, live pass, then build.

### May be needed earlier (recommendations only; nothing has been moved)

| # | Decision | Recommendation | Why |
|---|---|---|---|
| 1 | Should G121 and G123 land before the first real invitation (FU-1998)? | **Yes.** Straight after the live pass, and no invitation until they land | Making an account or turning on sign-up does not read the release gate today. The live pass itself does not need them |
| 2 | Does "build complete" now include Wave 4? The solicitor's one fixed-fee review is sent at build complete | **Yes, send it once, after Wave 4b.** If you want it sooner, G121, G124 and G128 must come first | A review before Wave 4 would read terms and pages that then change |
| 3 | May the slow plan read (FU-2994) join the audit's fix round? | **Yes.** It is an existing row, about 2 days, and then leaves G127 | One person opening the plan page can hold the live machine's only worker for over a minute. That could spoil the live pass |

### About Wave 4 and 4b

| # | Decision | Recommendation |
|---|---|---|
| 4 | Must the re-assessment after Wave 4 pass before public opening? | **Yes.** The rule already says stale evidence does not qualify. Your ruling of 11 Dec also puts everything built before public release |
| 5 | IVVA on a schedule (was D-W4b-4). You ruled on 11 Dec that the scheduled assurance job is not built (C18). Your priority of 24 Dec asks IVVA to do all verification in-house | **Allow it, with its switch off until you turn it on.** On-change and on-fix triggers first. Without your word, G119b builds only runs a person starts |
| 6 | IVVA's standing (was D-W4b-0) | **An arm's-length agency reporting to you and the Board.** It finds, registers, holds and prepares. It never approves, releases or signs off. The AI CEO cannot instruct it |
| 7 | IVVA asks for a separate verification session (was D-W4b-5) | **Yes, as a request you start.** Never by itself, and never in the session that built the work |
| 8 | A person's seat may state a kind of engagement. Today it holds a label and an account id only, by your ruling | **Yes, one word from a fixed list, and nothing else about the person.** Until you say so, G132 builds the assets half only |
| 9 | Moving obsolete archive files to your sibling folder "Workstation archived" | **Decide after G133's list.** The move is your act, with the SHA-256 manifest. History is not rewritten, so the repository's past does not shrink |
| 10 | The generated application (was D-W4-1) | **Client-side only.** A web app that can be installed; no server, no store app |
| 11 | New seats, the CBDO among them (was D-W4-2) | **AI seats that a person may fill.** One AI may hold several seats early, except where duties must stay apart |
| 12 | Each entity's service identity (was D-W4-3) | **An account in the one users store, made by the owner's act.** No password, no sign-in, never counted as a person |
| 13 | The gate reads the matrix, and the un-held core comes under it (was D-W4b-1, -2) | **Yes.** It can only refuse. Your review accounts and local preview are unaffected |
| 14 | Release scopes A and B (was D-W4b-3) | **Withdraw.** Release per hold already does this |
| 15 | The outside-review minimiser (was D-W4b-6) | **Yes, as preparation only.** You send. Before product complete, nothing leaves |
| 16 | BD contact with anyone outside | **None is built.** BD drafts; a person authorises and acts. Customers stay made-up until you rule on FU-2922 |
| 17 | The demo refresh G104 | **As ordered, after the live pass.** Expect a second, small refresh after Wave 4, because the pages will change |

**Acts only you can do:** the interviews (FU-1818); the signing key (FU-2453); one full history secrets run on a mirror
clone; the Python dependency record; sign-off of the two fixed npm items after G126; a real export for any migration
profile you want checked.

**Excluded: the Owner's ruling of 22 Nov** (`docs/business/COST_MODEL.md:83`).

## 6. What changed and why

- **Everything now follows the live pass.** The audit gate key and the G44/G45 riders are gone, because those rounds come
  first.
- **28 rounds instead of 26.** Seven rounds were over your own limit: four were split and three trimmed. Four were
  merged away (G118, G120, G125, G129). Two are new.
- **Order corrected.** Identity comes before running jobs. The touch census comes before any scoping, gate or review pack.
- **Less rebuilding.** The Instrument Cell contracts, the layer labels, the history scan, the SBOM and per-hold release
  already exist. The outside texts asked for them again.
- **Three conflicts with your rulings are now open questions,** not quiet reversals: scheduled assurance (5), what a
  person's seat may hold (8) and when the solicitor's review goes out (2).
- **A cost nobody had counted is now visible.** Wave 4 makes the audit's evidence stale, so it ends with a re-assessment.
- **Your priorities, and where they land:** BD in the cascade, G107 and G108a/b. A fully AI-resourced organisation, G107,
  G109, G110a/b and G111. IVVA in-house, G119a/b, G122 and G124. IVVA at arm's length, G107 and G119a.
