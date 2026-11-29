# LANE-L W1823: the sign-in readiness pieces no round carried: the heartbeat driven with sign-in on over an opted-in entity, an opted-out one and a record from before the flags; the four exceptions to release on the platform's own review, each mapped to the check that holds it and driven to refuse; the invited stage driven with sign-in on and self-serve off; and a CI job that builds the release image and boots it under the release machine's memory cap (P4.1, P4.2, P4.5)

Built in lane L (the Owner's local session) on branch `lane-l2`, after W1755 (65fba53a), last of round L-M21.
Sign-in is switched on only inside the guard's own process (monkeypatch). Self-serve stays off. No real person is
invited: every account and address is made up, on example.com. The payout path is driven and not changed. No
heartbeat lever moves, and the guard checks that none did.

## Base and order
The brief wants this after W1718, W1715, W1710 to W1712 and W1755.
- W1718, W1715 and W1710 to W1712 are on int-base d353613d, this branch's base.
- W1755 is the commit before this one.

## What it builds
1. THE BEAT (L1), with sign-in on, over a roster and a compliance history of the guard's own. One made-up founder
   has three entities:
   - an opted-in one (registered, its flags stated on);
   - an opted-out one (the founder's own switch, `set_tending`; W1715's L3 drives that switch through the founder's
     page, so it is not repeated here);
   - a record from before the flags and the life cycle (FU-849): no `auto_economy`, no `auto_compliance`, no
     `lifecycle_state`.
   Three beats (`operate_one`) visit the opted-in entity and the old record and pass the opted-out one by. A beat that
   took every entity would reach the opted-out one by the third (blind B10). Each visit ran, with
   `driven_by` naming `service:organism-heartbeat`, its kind and both levers. Each cycle's metabolism was built for
   the entity's recorded owner, by name, and not for the configured single-user owner. The old record's absent
   flags and life cycle read as on, and tending it wrote no flag onto it. No heartbeat lever moved.
   FOUND: nothing to fix. With sign-in on, nothing was refused and nothing was booked to no owner for want of a
   person signed in. No product code changed for L1.
2. THE FOUR EXCEPTIONS (L2). The ruling's set is read from the code: the three disciplines' `kept_by_the_ruling`
   sentences in review_options.PERSON, and real money, which is no discipline's. Each maps to the function that holds
   it and to the route function that calls that check (read from its source). Each is driven to refuse:
   - religious content: a stand-in model's text (English, made up) is withheld with no scholar on the roster, and held
     in review once one is. It is shown only after a scholar on the roster approves that exact text. An approval by an
     id not on the roster is refused.
   - a clinical score for someone's care: held with nothing of it shown, with and without `purpose`. Once a made-up
     clinical reviewer is engaged and named, it is kept for that reviewer. A score for training is shown.
   - regulated advice: a question about the person's own case is routed to people, and one on a regulated subject
     (immigration) to an authorised person, each before anything composes. A general question is not routed.
   - real money: a live key (made up, built at run time) and the Stripe switch are set in the guard's process.
     `_mode()` still answers `live_gated`, because REAL_MONEY_ENABLED is False in code. A charge is refused (403,
     REAL_CHARGES_OFF), a payout answers `simulated`, and the Stripe client, a stand-in, is never reached.
   A fifth exception stated in the code with no check fails the map (blind B5). So does the map losing one (B2).
   EACH TOOL'S TIER (P4.2's other condition): 29 POST routes declare a tool. Each states a tier through the review
   cell's route (an administrator's), equal to review_statement's.
3. THE INVITED STAGE (L3), with sign-in on and self-serve off:
   - signup answers 403, and an ordinary account is refused at /auth/register;
   - /auth/config says "Owner-curated (admin creates accounts)";
   - an administrator invites a made-up person through W1671's flow, and the answer carries the link and no email
     sent;
   - the invited account cannot sign in before setting a password. It sets one from the link, signs in, and reads its
     own /auth/me. The link does not work twice.
4. THE CI JOB (L4). spine.yml gains `release-image` ("Release image — built and booted under the 1 GiB cap"):
   - it builds the image from the Dockerfile;
   - it runs the image with the dry run's `--memory=1g --memory-swap=1g -e AI_DISABLE_LOCAL=1` and startup.sh's
     `--log-opt max-size=10m --log-opt max-file=3`;
   - it polls /health for at most 120 seconds;
   - it asks the dry run's five routes (read from DEPLOYMENT.md's dry-run section, not typed in the guard) and
     /api/v1/care/tools, each to answer 200;
   - it shows the container's memory.
   - It runs under no condition, as W1678 rules for every job but Windows, so it runs on every push and pull request
     to `main`. Its limit is 30 minutes; the basis is in "Choices" below.
   - The guard's static leg holds the flags to deploy/drill.sh's run line and to both of startup.sh's platform run
     lines. startup.sh sets no memory flag: the release machine's own memory is its cap.
   - test_w1678 now holds seven jobs, with the seventh's limit computed from W1128's figures. The base jobs' step pins
     are unchanged.
   - docs/DEPLOYMENT.md's dry-run section names the job in one bullet.
   THE JOB HAS NOT RUN ON GITHUB: no runner is reached from the lane. Its first run is at integration.

## Rows it would register and close (the cloud registers them in part 1 and closes them at integration, by title)
- (P4.1, low) "The heartbeat is not driven with sign-in on over an opted-in entity, an opted-out one and a record from
  before the flags (P4.1's readiness)".
  - Files: integration_tests/test_lane_l_w1823.py (L1); agentic_core/economy/living_vsbs.py, read and not changed.
  - ACCEPT: the W1823 guard's L1 green, and its blinds B1, B10 and B11 red.
  - Close note: W1823; the drive found nothing to fix.
- (P4.2, medium) "No guard maps the four exceptions to release on the platform's own review to the check that holds
  each and drives each to refuse, and the invited stage is not driven with sign-in on and self-serve off (P4.2)".
  - Files: integration_tests/test_lane_l_w1823.py (L2, L3).
  - ACCEPT: the W1823 guard's L2 and L3 green, and its blinds B2, B3 and B5 to B9 red.
  - Close note: W1823.
- (P4.5, low) "No CI job builds the release image and boots it under the release machine's memory cap (P4.5)".
  - Files: .github/workflows/spine.yml, docs/DEPLOYMENT.md, integration_tests/test_mvp_spine.py (test_w1678).
  - ACCEPT: the W1823 guard's L4 green and its blinds B0, B4 and B12 to B15 red, test_w1678 green, and the job's first
    run green on GitHub. That run is not seen from the lane; the cloud sees it at integration.
  - Close note: W1823, once that run is read.
- Registers (P4.5, low): "The release image job's time limit (30 minutes) rests on W1128's run on a round's machine,
  not on its own runs: apply W1678's rule to its first runs".
  - Files: .github/workflows/spine.yml (the limit), integration_tests/test_mvp_spine.py (test_w1678's basis).
  - ACCEPT: the limit and test_w1678's basis are recomputed from the job's own measured runs by W1678's rule.

## Choices the brief left open, and how they are built
- Real money is the one exception that no discipline's statement holds. The map keys it by name, and REAL_MONEY_ENABLED
  holds it. The other three are read from review_options.PERSON's `kept_by_the_ruling`, so the code's own sentences
  are the list: a fifth stated there with no check fails the guard.
- The religious drive calls the gate the five research tools pass their model-written text through
  (religion._scholar_gated), with a stand-in model's English text: no model serves in the suite. The scholar's
  roster and review store are the guard's own.
- The money drive builds the live key at run time from parts, so no file holds a key-shaped value. It replaces the
  Stripe client with a stand-in that records being reached, and it asserts `_mode()` before any request. So even
  with the code gate opened (blind B9), nothing is sent to Stripe.
- THE JOB'S LIMIT is 30 minutes, and it is not measured on a runner.
  - W1128 built the image in 206 s, healthy 8.3 s later, on a round's machine with its two base images local.
  - W1678's rule over that run (twice its time on a 2-CPU runner, rounded up to 5) gives 15.
  - A runner also pulls both base images and every wheel, so the limit is twice that until the job's own runs are
    read (the row above).
- THE JOB'S COST. It runs on every push and pull request to `main`, because W1678 allows no condition but Windows'.
  So each run spends a build and a boot of the image in Actions minutes. The brief's question 1 recommended building
  it, and it is built.
- The job runs without a data volume. The image makes /app/data for its user, so it boots on the container's own
  layer, and nothing is kept.

## The guard and the blinds
Guard: `integration_tests/test_lane_l_w1823.py::test_w1823_the_beat_the_four_exceptions_and_the_invited_stage_are_driven_with_sign_in_on_and_the_image_boots_capped`
(L1 to L4), with its own copy of the spine's `client` fixture.
- It uses a users store, a living roster, a compliance history, a scholar roster and review store, and a care roster
  and holds store, all of the test's own.
- Every account is made up, and the one address is example.com's.
- First draft found WEAK (before any blind ran): with two beats the opted-out entity was never due, so a beat that
  took every entity would have passed. It is three beats now, and B10 shows the third reaching it when the filter
  goes.

Blinds (`blinds_w1823.py` in the session's scratchpad): each plants one fault, runs the guard on a scratch store, and
restores every file's bytes. Every file's sha256 was checked equal afterwards, and the guard was green once restored.
The brief's four are B1, B2, B3 and B4. B0 and B5 to B15 are this round's own.

| Blind | What is planted | Guard |
|---|---|---|
| B0 | spine.yml and the guide as on W1755's commit (no image job; the base) | RED: no job builds the release image |
| B1 | the visit booked to no identity (L1) | RED: the visit's driven_by is not the service identity |
| B2 | the clinical hold dropped from the guard's map (L2) | RED: an exception the code states has no check |
| B3 | signup let through with self-serve off (L3) | RED: signup opened (200) |
| B4 | the job's memory flag changed to 2g (L4) | RED: the job's cap is not the dry run's |
| B5 | a fifth exception stated in review_options, with no check (L2) | RED: an exception the code states has no check |
| B6 | the care route stops holding a score for someone's care (L2) | RED: a clinical score for someone's care was shown |
| B7 | the scholar gate shows text no scholar approved (L2) | RED: religious text shown with no scholar |
| B8 | the own-case screen taken off the Law route (L2) | RED: answered as general information, not routed |
| B9 | real money's code gate opened (L2) | RED: `_mode()` answers live, before any request |
| B10 | the beat operates an entity whose own flag is off (L1) | RED: the third beat visited the opted-out entity |
| B11 | a record from before the flags read as off (L1) | RED: its absent flags read as off |
| B12 | the job asks one route fewer (L4) | RED: not the dry run's five and the Care tools |
| B13 | the guide's line naming the job dropped (L4) | RED: the guide does not name the job |
| B14 | the job's log rotation not startup.sh's (L4) | RED: not startup.sh's and the dry run's |
| B15 | the job run under a condition (L4) | RED: the job runs under a condition |

## Tests run (one at a time, each on a scratch store)
- The guard: 1 passed (red on the base, B0).
- test_w1678 with the seventh job: passed.
- The brief's neighbours, the readers of spine.yml and DEPLOYMENT.md, and the two lane guards of the round, by node id
  in the suite's order (57). The named ones are test_w1143_no_document, test_w499, test_w1715_, test_w1718_,
  test_w1191, test_w1671_, test_w1672_, test_w864, test_w865, test_w1128 and test_w868. Among the readers are
  test_the_windows_job_runs_the_same_suite_and_is_required, test_w589, test_w622, test_w905, test_w919, test_w920
  and test_w1678.
  - 53 passed, 4 failed. All four fail on a clean int-base worktree at d353613d too (LANE-L_W1755.md).
  - test_w1130, test_w1501 and test_w1696: register states.
  - test_w1672: its census found a role tested with `in` in `agentic_core/care/hold.py` alone. That is the red already
    on int-base, which its base fix 48037869 (on eb093106) answers.
- Each job step's script parses under `bash -n`. The job itself has not run: no runner is reached from the lane, and
  Docker was not running on this machine, so it was not run locally either.
- No page code changed, so neither vitest nor tsc was run. README.md is unchanged (`scripts/readme_figures.py
  --check` ok).

## Files
- Named by the brief and touched:
  - .github/workflows/spine.yml (the job, after the frontend job; CRLF kept);
  - docs/DEPLOYMENT.md (one bullet in the dry run's section);
  - integration_tests/test_mvp_spine.py (test_w1678: the seventh job, its limit's basis, its name and runner; dated).
- New: integration_tests/test_lane_l_w1823.py and docs/lanes/LANE-L_W1823.md.
- Read and not edited: agentic_core/economy/living_vsbs.py, agentic_core/api/review_options.py,
  agentic_core/api/scholar_review.py, agentic_core/api/religion.py, agentic_core/api/care.py,
  agentic_core/care/hold.py, agentic_core/api/law.py, agentic_core/legal/own_case.py, agentic_core/legal/boundaries.py,
  agentic_core/api/v310/payments.py, agentic_core/economy/owner_payments.py, agentic_core/auth/core.py,
  agentic_core/auth/invite.py, deploy/drill.sh, deploy/gcp/startup.sh and the Dockerfile.

## Reviews
Two: security first (each exception refused; the invited stage as the rulings say), then release and records (the
CI job bounded and honest). They are not held in the lane; the cloud holds them at integration.

## Open question for the Owner (the brief's), as built
1. P4.5's CI image job (optional in the plan): built, as RECOMMENDED. It holds the boot and the memory fit on every
   push and pull request to `main`, not once by hand. It costs a build and a boot of the image per run in Actions
   minutes. If you would rather not spend those, the job is one block in spine.yml and one entry in test_w1678's
   limits and heads.
