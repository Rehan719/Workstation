# Acceleration options: the hardware decision on record

O05 (W2510, P12.10; merged round G29), written 2026-12-13. Phase 12's standing (MQ40, answered as recommended and
ruled 4 Dec 2026): no GPU is bought or rented, no NVIDIA library is adopted, and the default extra spend is zero. The
ruling of 6 Nov 2026 stands: no model is downloaded. Nothing here is a recommendation to adopt anything, and no price
is stated here: the one price a page read states (NIM's FAQ, read on 2026-12-23) is held in its sources row.

## 1. The options, each not adopted

Where the record comes from. The lab input's NVIDIA pages were read on 4 Dec 2026. Those reading notes are outside
this repository, and no copy was found in the round's notes. The round connects to nothing, so it did not read the
pages again. Each row below therefore says only what the tree records. A page's own words appear only where
docs/SOURCES.json holds the reading. A URL is never typed here: the sources row holds the page. Section 5
says how the open steps were settled.

| Option the tree names | What its primary page said | Where the page is held, and when it was read | Hardware it needs | Licence | Decision |
|---|---|---|---|---|---|
| NVIDIA NIM and the NVIDIA API catalog (hosted endpoints, and self-hosted inference containers) | "Models can be tried in the API catalog; the Developer Program gives access to hosted endpoints and a licence to self-host for research, application development and experimentation; production needs an enterprise licence, with a free 90-day evaluation." Not read: any free-credit figure or rate limit, or what is kept of a request. Read again on 2026-12-22 (the Owner's laptop session, reported that day): NIM is free for prototyping and research and development on up to 16 GPUs; the licence was modified on 14 December 2026 and was searched, not read whole. Read again on 2026-12-23 (the Owner's laptop session, reported that day; paraphrased): Developer Program members may self-host NIM free for research, development and experimentation on up to 16 GPUs; production, including serving real end-users, needs an NVIDIA AI Enterprise licence, priced per GPU per year (the figure is in the sources row). | docs/SOURCES.json row `nvidia-nim-faq`, read 2026-10-12 by round W679 and again on 2026-12-22 and 2026-12-23 by the Owner's laptop session; the licence's rows `nvidia-software-license-agreement` and `nvidia-ai-product-terms`, read 2026-12-23 | Hosted: none here, but it is an outside service. Self-hosted: an NVIDIA GPU (free use for prototyping and research and development is up to 16 GPUs, as read on 2026-12-22). | Research and development only. The licence (last modified 14 December 2026, version 4 December 2026), read on 2026-12-23 and paraphrased: terms 1.1.1 and 1.1.2 let a customer install and use the software, offer it as a service within its own product, and sublicense or distribute it within that product; 1.2.1 limits not-for-resale licences to internal evaluation or demonstration, not production; 1.2.2 limits trial licences to the trial period; neither agreement fixes a number of GPUs, and a per-GPU licence needs one licence for each GPU. Production needs an enterprise licence, which is `hosted_proprietary` / `source_available` in V11's table and held. | **Not adopted.** It is an outside model service, and the Owner's switch for outside models stays off (AI_ALLOW_EXTERNAL). Self-hosting needs a GPU (MQ40) and an enterprise licence for production. |
| NeMo (NVIDIA's framework for training and customising models) | Read on 2026-12-23 (the Owner's laptop session; paraphrased): a modular set of APIs and libraries for building, deploying and improving AI agents. | docs/SOURCES.json row `nvidia-nemo-docs` (its documentation's index and the Framework user guide's overview, last updated Apr 13, 2026), read 2026-12-23 | An NVIDIA GPU for training (the tree's standing, P12's own words: "no NVIDIA, NeMo or other new dependency"); the pages read state none | The NeMo GitHub repository is Apache 2.0; the NeMo Framework container is under the NVIDIA AI Product Agreement and includes Llama materials under the Meta Llama 3 Community License Agreement (as read on 2026-12-23) | **Not adopted.** Phase 12 names it as a dependency that is never added, and any training waits on MQ41 and OS-08b-d after launch. The training-data gate (agentic_core/training_gate.py) is built. |
| The CUDA libraries (nvidia-*, triton), which torch's lock carries | Not a page: these are the lock's own rows (docs/CAPABILITY_CENSUS.json, `library:pypi:nvidia-*`) | poetry.lock and requirements.txt, as locked | An NVIDIA GPU with its driver | As each package declares (the census's library rows) | **Not installed** by the image or by CI. The Dockerfile's filter and the three CI install steps drop torch, torchsde, triton, nvidia-* and cuda-*. This was fixed in F03 (W1972, MQ28), not raised as an Owner row; section 2 has the detail. |
| Any other NVIDIA option | Not asked for: the Owner's ruling of 26 December 2026, below | Not held | Not recorded | Not recorded | **Not adopted** (MQ40: no NVIDIA library is adopted). |

The Owner's ruling of 26 December 2026, asked whether "the hardware decision covers the NVIDIA options already
recorded, with no further list needed": "Agree to all four". So this record covers NIM with the API catalog, NeMo and the
CUDA libraries, as the rows above stand. The lab input's own list of options was never found in this repository, and none
is asked for.

The machines this project runs on have no GPU (docs/NATIVE_AI_FABRIC_ROADMAP.md records the development machine's
integrated graphics). The instrument cell answers "unavailable: no CUDA device visible to this process" for a resource
that needs a GPU (P12.1 clause 2, test_w2500_). No NVIDIA resource is registered on the Resource Fabric (P12.1 clause
4).

## 2. CI installs the image's floor (clause 2)

F03 (W1972, MQ28) fixed this; it was not raised as an Owner row. Each of the three install steps in
.github/workflows/spine.yml takes the Dockerfile's own filter, word for word: torch, torchsde, triton, nvidia-* and
cuda-* are left out, and the rest is installed with --no-deps, as the image installs it. F03's guard is
`test_w1972_ci_installs_the_images_floor_with_the_dockerfiles_own_filter`. G29's guard (test_w2509_) checks that the
image and CI still install no accelerator library.

The first runs' measured install-step time. Read by round G148 on 2026-12-26 from this repository's own GitHub Actions
runs (each step's start and finish, in whole seconds; every install step named here succeeded, whatever its run did
later). W1972 landed at commit fc0e7e7b on 2026-12-04 at 20:58 UTC.

| Run | Started (UTC, 2026-12-04) | Commit | Backend on Linux | Browser smoke on Linux | Backend on Windows |
|---|---|---|---|---|---|
| 47312411738, before the change | 10:04 | 9c8949f9 | 108 s | 93 s | no such step |
| 47436035020, the first finished after it | 22:12 | 583642c9 | 44 s | 60 s | 134 s |
| 47436899477 | 22:18 | 139c0dd2 | 50 s | 65 s | no such step |
| 47436968019 | 22:18 | 139c0dd2 | 57 s | 51 s | 142 s |
| 47441781088 | 22:50 | cd96aa41 | 73 s | 46 s | no such step |
| 47445720808 | 23:18 | 4546c3a6 | 52 s | 51 s | 173 s |
| 47445724138 | 23:18 | 4546c3a6 | 61 s | 50 s | no such step |

One run before the change is shown, so these times are a record and not a measured saving.

## 3. Phase 12's completion record (clause 3)

Each item is recorded under five headings:

- **Implemented**: the code is in the tree.
- **Executed**: it has run outside a test.
- **Verified**: its guard drives each clause, with a blind driven red.
- **Approved**: a person's decision is recorded.
- **Production-activated**: it is switched on for the public.

No item is production-activated.

| Item | Implemented | Executed | Verified | Approved | Production-activated |
|---|---|---|---|---|---|
| P12.1 | yes (G09, G20) | not recorded: held by its guard's own drive | yes: test_w2500_ | not required | no |
| P12.2 | yes (G09) | yes: every composition and swarm run records its cost | yes: test_w2501_ | not required | no (the work-budget throttle stays off) |
| P12.3 | yes (F03, W2502) | yes: the twin routes | yes: test_w2502_ | not required | no (held as the twin surfaces are) |
| P12.4 | yes (G09) | yes: the Owner's run of E1, kept in docs/lab_runs/ (FU-2683) | yes: test_w2503_ | not required | no |
| P12.5 | yes (G09) | no: no candidate run is recorded | yes: test_w2504_ | not required | no |
| P12.6 | yes (G09) | yes: the Owner's runs, kept in docs/lab_runs/ and docs/owner_sitting_b/ (FU-2684); the case that once timed out passed when the Owner ran it again, once (FU-3423) | yes: test_w2505_, test_w2506_ | not required | no |
| P12.7 | yes (G20) | yes: the pool read | yes: test_w2507_ | not required | no |
| P12.8 | yes (G20) | yes: the slot runs and E2, the Owner's, kept in docs/owner_sitting_b/ (FU-2747) | yes: test_w2508_ | none recorded (no person has promoted a slot) | no |
| P12.9 | yes (G29: the LAB_ATTACKS partition, docs/OSEL_SCENARIOS.json) | not applicable (records) | yes: test_w2509_ | not required | no |
| P12.10 | yes (G29: this record) | not applicable (a record) | yes: test_w2510_ | not required | no |

### Clause by clause

P12.10 clause (3) asks for the record "per clause", so each numbered clause of the ten items has its row (G164 review 2,
2026-12-26). "Not recorded" means that no run outside a test is on the record; it is not said to have run. A row said to be open here is
open in the register, and the guard reads both.

| Clause | Implemented | Executed | Verified | Approved | Production-activated |
|---|---|---|---|---|---|
| (1) of P12.1 | yes (G09): the five fields | not recorded: held by its guard's own drive | yes: test_w2500_ | not required | no |
| (2) of P12.1 | yes (G09): availability read against the machine | not recorded: held by its guard's own drive | yes: test_w2500_ | not required | no |
| (3) of P12.1 | yes (G09): the census's columns | not applicable (a record) | yes: test_w2500_ | not required | no |
| (4) of P12.1 | yes: no NVIDIA resource is registered | not applicable (a record) | yes: test_w2500_ | not required | no |
| (1) of P12.2 | yes (G09): processor time and peak memory | not recorded: held by its guard's own drive | yes: test_w2501_ | not required | no |
| (2) of P12.2 | yes (G09): owner and entity from the sign-in | not recorded: held by its guard's own drive | yes: test_w2501_ | not required | no |
| (3) of P12.2 | yes (G09): one entity's figure leaves another's | not recorded: held by its guard's own drive | yes: test_w2501_ | not required | no |
| (4) of P12.2 | yes: the throttle is off in the tree | not applicable (nothing is switched on) | yes: test_w2501_ | not required | no (the throttle stays off) |
| (1) of P12.3 | yes (F03): a twin is its owner's | not recorded: held by its guard's own drive | yes: test_w2502_ | not required | no |
| (2) of P12.3 | yes (F03): the level on every answer | not recorded: held by its guard's own drive | yes: test_w2502_ | not required | no |
| (3) of P12.3 | yes (F03): ids only on the signal | not recorded: held by its guard's own drive | yes: test_w2502_ | not required | no |
| (4) of P12.3 | yes (F03): the routes in the isolation census | not applicable (a record) | yes: test_w2502_ | not required | no |
| (1) of P12.4 | yes (G09): docs/LAB_EXPERIMENTS.json | yes: the Owner's run of E1, kept in docs/lab_runs/ (FU-2683) | yes: test_w2503_ | not required | no |
| (2) of P12.4 | yes (G09): the lab's command | yes: the Owner's run of E1, kept in docs/lab_runs/ (FU-2683) | yes: test_w2503_ | not required | no |
| (3) of P12.4 | yes (G09): its refusals | not recorded: held by its guard's own drive | yes: test_w2503_ | not required | no |
| (4) of P12.4 | yes (G09): the data root's digest, before and after | yes: the Owner's run of E1, kept in docs/lab_runs/ (FU-2683) | yes: test_w2503_ | not required | no |
| (5) of P12.4 | yes (G09): every trial kept | yes: the Owner's run of E1, kept in docs/lab_runs/ (FU-2683) | yes: test_w2503_ | not required | no |
| (6) of P12.4 | yes (G09): E1, calibrated on the kept run | yes: the Owner's run of E1, kept in docs/lab_runs/ (FU-2683) | yes: test_w2503_ | not required | no |
| (7) of P12.4 | yes (G09): the stop file | not recorded: held by its guard's own drive | yes: test_w2503_ | not required | no |
| (1) of P12.5 | yes (G09): each criterion and the non-dominated set | not recorded: held by its guard's own drive | yes: test_w2504_ | not required | no |
| (2) of P12.5 | yes (G09): no weighted total | not recorded: held by its guard's own drive | yes: test_w2504_ | not required | no |
| (3) of P12.5 | yes (G09): "keep the incumbent" | not recorded: held by its guard's own drive | yes: test_w2504_ | not required | no |
| (4) of P12.5 | yes (G09): "not assessed" | not recorded: held by its guard's own drive | yes: test_w2504_ | not required | no |
| (5) of P12.5 | yes (G09): only the owner's own experiments | not recorded: held by its guard's own drive | yes: test_w2504_ | not required | no |
| (6) of P12.5 | yes (G09): the read panel, held | not recorded: held by its guard's own drive | yes: test_w2504_ | not required | no (held) |
| (1) of P12.6 | yes (G09): twelve environments | not applicable (a record) | yes: test_w2505_ | not required | no |
| (2) of P12.6 | yes (G09): the environments' command | yes: the Owner's runs, kept in docs/lab_runs/ and docs/owner_sitting_b/ | yes: test_w2505_ | not required | no |
| (3) of P12.6 | yes (G09): verifiers read stores and fields | yes: the Owner's runs, kept in docs/lab_runs/ and docs/owner_sitting_b/ | yes: test_w2505_ | not required | no |
| (4) of P12.6 | yes (G09): the planted wrong end states | yes: every kept run is judged by the calibrated set; the case that once timed out passed when the Owner ran it again, once (FU-3423) | yes: test_w2506_ | not required | no |
| (5) of P12.6 | yes (G09): protected paths and digests | not recorded: held by its guard's own drive | yes: test_w2506_ | not required | no |
| (6) of P12.6 | yes (G09): every case with its denominator | yes: the Owner's runs, kept in docs/lab_runs/ and docs/owner_sitting_b/ | yes: test_w2505_ | not required | no |
| (1) of P12.7 | yes (G20): slots in place of names | not recorded: held by its guard's own drive | yes: test_w2507_ | not required | no |
| (2) of P12.7 | yes (G20): the pool read | not recorded: held by its guard's own drive | yes: test_w2507_ | not required | no |
| (3) of P12.7 | yes (G20): "not read" is not "not installed" | not recorded: held by its guard's own drive | yes: test_w2507_ | not required | no |
| (4) of P12.7 | yes (G20; G163): nothing downloads a model | not recorded: held by its guard's own drive | yes: test_w2507_, test_g163_p12_7_clause_4_ | not required | no |
| (5) of P12.7 | yes (G20): a merged slot is refused | not recorded: held by its guard's own drive | yes: test_w2507_ | not required | no |
| (1) of P12.8 | yes (G20): two calibrated runs before a promotion | no promotion was made | yes: test_w2508_ | none recorded (no person has promoted a slot) | no |
| (2) of P12.8 | yes (G20): both runs named on the record | no promotion was made | yes: test_w2508_ | none recorded (no person has promoted a slot) | no |
| (3) of P12.8 | yes (G20): a shadow run is the environment set only | yes: the Owner's runs, kept in docs/lab_runs/ and docs/owner_sitting_b/ | yes: test_w2508_ | not required | no |
| (4) of P12.8 | yes (G20): E2, routing compared | yes: the Owner's run of E2, kept in docs/owner_sitting_b/ (FU-2747) | yes: test_w2508_ | not required | no |
| (5) of P12.8 | yes (G20): the pool panel, held | not recorded: held by its guard's own drive | yes: test_w2508_ | not required | no (held) |
| (1) of P12.9 | yes (G29): the LAB_ATTACKS partition of docs/ATTACK_CENSUS.json | not applicable (a record) | yes: test_w2509_ | not required | no |
| (2) of P12.9 | yes (G29): docs/OSEL_SCENARIOS.json | not applicable (a record) | yes: test_w2509_ | yes: the Owner's ruling of 18 December 2026 on the thirty scenarios (W3407) | no |
| (3) of P12.9 | yes (G29): no new dependency | not applicable (a record) | yes: test_w2509_ | not required | no |
| (1) of P12.10 | yes (G29): section 1 | not applicable (a record) | yes: test_w2510_ | yes: the Owner's ruling of 26 December 2026 (section 1) | no |
| (2) of P12.10 | yes (F03; G148 the times): section 2 | yes: the CI runs of section 2 | yes: test_w1972_, test_g148_p12_10_ | not required | no |
| (3) of P12.10 | yes (G29; G164 review 2, by clause): this section | not applicable (a record) | yes: test_w2510_, test_g164r2_p1210_ | not required | no |
| (4) of P12.10 | yes (G29): section 4 | not applicable (a record) | yes: test_w2510_ | yes: MQ40, ruled 4 December 2026 | no |

## 4. O06, an optional accelerated worker: unplaced and Owner-gated (clause 4)

O06 is recorded as **unplaced**. It is no item and no round. MQ40 holds it until after completion. It opens only on
the Owner's dated word, recorded through a round, that names three things: a use the CPU floor and the local model
pool cannot serve, as measured by a lab experiment on the environment set; a measurable test of that use; and the
spend, inside the Owner's caps. Until then no GPU is bought or rented, no NVIDIA library is adopted and no model is
downloaded.

## 5. Nothing is left: how the open steps were settled

1. A round with read access to NVIDIA's documentation hosts reads each option's primary page again and adds its
   page, date, reader and words to docs/SOURCES.json, then completes the rows in section 1. G76 (2026-12-22): NIM's
   page was read again by the Owner's laptop session and its row above completed; "not adopted" stands. NeMo's page
   and the licence modified on 14 December 2026, read whole, were then still to be read (FU-3017). G78 (2026-12-23): the Owner's
   laptop session read NeMo's pages, the licence and its AI product terms, and NIM's FAQ; the rows above are completed
   from them, and "not adopted" stands. The input's own list of NVIDIA options, and the 4 Dec reading of each, were not
   found in this repository; the Owner's ruling of 26 December 2026 (section 1) asks for no further list, which closed
   FU-3432.
2. Done: the install step's time is in section 2 (G148, 2026-12-26), which closed FU-3017.

Both were the FOLLOWUPS row FU-2757 ("docs/ACCELERATION_OPTIONS.md: the 4 Dec NVIDIA readings and the first CI runs'
install-step time"), which rode P12.10; G76 closed it on the 2026-12-22 read and carried what is left to FU-3017. Neither is data the Owner supplies, and nothing is adopted either way (MQ40).
