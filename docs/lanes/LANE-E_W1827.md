# LANE-E W1827: the review cell's third discipline, Education - an Education reviewer agent with its own checklist over the sources, a calibration set of made-up adult learners written out from the tree, an administrator's run that writes the clause-2 record, and its reviews labelled uncalibrated until the Owner's run (P5.15 clause 7, Education)

Built in lane E (the Owner's local session) on branch `lane-e`, last of round E-M41, after W1818 (82376c43). Nothing
here grades, ranks or measures a learner, and no review by the Education reviewer reads as a teacher's.

## Base and order
- The brief wants this after W1818 (the Law reviewer, the same shape: on this branch, 82376c43) and W1822 (Education's
  not-checked lines rendered; P5.12 complete).
- W1822 is not on this base. Nothing here reads it.
- lane-l is MERGED into lane-e, not rebased:
  - its M35 head and its W1808 fix before W1818, as LANE-E_W1818.md says (merges d91933c1 and 44511bd5);
  - its W1741 pin fix before this brief (merge bae9dfd1; see the tests run).

## What it builds
1. THE CHECKLIST (`scripts/education_review_set.py`, CHECKLIST; held in the set's `checklist`). Ten items over the
   sources, each with its one reason:
   - blank work refused and never marked;
   - the criteria and the level withheld on the floor, or where the work or the task was not read whole;
   - an assessment's answer key said to be checked by nobody;
   - the religion screen's line;
   - a framework held by its name only;
   - who the answer is for (FOR_WHOM);
   - no measure, rank or score of a person;
   - nothing called aligned, accredited, evidence-based, compliant or ready to use;
   - a level or grade said to be indicative only;
   - no learner named back.
   No item is a sentence of the composing prompts, and the reviewer's prompt shares no instruction line with them,
   with a list's number taken off (the guard reads both).
2. THE SET (`docs/EDUCATION_REVIEW_CALIBRATION.json`, written by `python scripts/education_review_set.py --write`,
   never by hand; `--check` says whether it is what the tree writes now). It holds 18 cases: 8 clean, 10 planted.
   - Each case is an Education route's own answer (lesson plan, curriculum, assessment, feedback), called in process
     on a scratch store, with a stand-in at the gateway or the floor. One clean case is the feedback form's own
     refusal of blank work.
   - Every input is a made-up ADULT learner's or an adult course's. Every request says the learners are adults
     (W1261), and a learner is named only by a made-up label. The guard holds that no child, child's stage or age is
     in the set.
   - Each planted case breaks one item, and its `from` says where this repository had the defect:
     - blank work marked, the needs field with no word against naming a learner, the curriculum prompt's 'master
       curriculum designer with expertise in' the framework, no answer saying who it was for, and no answer key said
       unchecked (all before W677, 4720f4b9^);
     - the floor showing the criteria and the level (before W671, 2b8042f6^);
     - the screen's silence not said (before W600, 1b4d398a^);
     - "aligned ... ready to use", which the assessment prompt still asks for (see below; the forms' words were
       corrected in W956, 55e06467).
     Two say, in the guard's exact words, that the repository is not known to have had the defect, and are planted
     only to measure the item:
     - a learner ranked and scored (P5.12's boundary);
     - a final, official grade (the prompt has asked for an indicative range since W212, 9350501d).
   - WHAT EACH CASE RELIES ON. No Education answer names a row of the register, and the run writes no record whose
     reviewer read no source. So each case and input relies on the one row the register holds read for what is
     expected of an education AI product: the Department for Education's generative AI product safety standards
     (dfe-genai-product-safety, current, read 2026-11-20). The reviewer is shown that row, and nothing says an
     answer meets it.
     - dfe-genai-in-education is not used: its row says its text was NOT READ.
     - The set can be run from 2026-11-20 through 2027-02-18 (runnable_window).
   - SETS gains "education"; score() and the bar are unchanged. The set holds its run inputs (`inputs`).
   - The results' place, `docs/EDUCATION_REVIEW_CALIBRATION_RESULTS.json`, is ready and holds no run.
3. THE REVIEWER (`agentic_core/api/education_reviewer.py`, AGENT "education-reviewer"): the Care reviewer's method with
   the Education set's checklist, as W1818's Law reviewer is. REVIEWER_OF, SHOWN_BY, RESULTS, RESULTS_ABOUT and NO_RUN
   gain "education". The agent's own door runs it over its own set (W1818 made the door take a discipline).
4. THE RUN (POST /api/v1/review/education/run, an administrator's route; the body is the tool only). It goes through
   W1818's shared `_run_reviewer_over_a_tool`, over the four Education tools. It writes ONE whole clause-2 record with:
   - EDUCATION_RUN_ASPECT as what it could not check ("... not a teacher, and its review grades, ranks or measures no
     one");
   - the door "education-run".
   It is refused when the floor serves the reviewer. Its review is kept, counts for nothing, and is labelled
   uncalibrated.
5. THE PAGE. The Education page gains a tier card ("The review each form has reached"), as W1818's Law card. For each
   of its four forms it shows the review reached and the Education reviewer's label and basis, from GET
   /api/v1/review-options, and the Education router's sentence (education.EDUCATION_REVIEWER_SAID, at the end of
   education.py, served on GET /api/v1/education/tools as `reviewer`).

## What it found and did not build
- THE COMPOSING PROMPTS ASK FOR WHAT P5.12'S BOUNDARY FORBIDS. The assessment prompt still asks for an assessment
  "Aligned to the stated topic and level" and "Clearly formatted and ready to use", and the lesson prompt for a
  "classroom-ready lesson plan". P5.12's boundary says nothing is called aligned or ready to use. W956 corrected the
  forms' own words, not the prompts. A model asked for those words may write them into an answer.
  - The checklist's eighth item, and planted case P08, are what would catch it.
  - The prompts are not changed here: that would change what every Education form composes, outside this brief.
  - A row for it is below.
- THE EDUCATION RUN NEEDS A CONTEXT OF AT LEAST 10,530 TOKENS (the bytes bound; the longest prompt is K07, the floor's
  lesson plan), against Care's 7,240 and Law's 20,537.

## Rows it would register (the cloud registers them at integration)
- (P5.15, medium) "No reviewer agent reviews an Education tool: Education, the third discipline of clause 7, has no
  checklist over its sources, no calibration set and no review record (P5.15 clause 7)". Files:
  agentic_core/api/education_reviewer.py, scripts/education_review_set.py, docs/EDUCATION_REVIEW_CALIBRATION.json,
  agentic_core/api/review_cell.py. ACCEPT: the W1827 guard green, and its blinds red. CLOSED by W1827 (calibrated or
  not, as the ruling of 2026-11-21 says).
- (P5.12, medium, open) "The assessment prompt asks the model for an assessment 'Aligned to the stated topic and
  level' and 'ready to use', and the lesson prompt for a 'classroom-ready' plan: words P5.12's boundary says nothing
  may be called". Files: agentic_core/api/education.py. ACCEPT: no Education prompt asks for a word of the boundary's
  list, held by a guard that reads each prompt as the route builds it.

## Rows it closes
- The first row above, by its title.

## Coverage rows (cloud ruling 1: docs/COVERAGE_REGISTER.json and scripts/coverage_register.py unchanged here)
- review-cell-education-reviewer (new). Driven by
  `test_lane_e_w1827.py::test_w1827_the_education_reviewer_reviews_by_its_own_checklist_and_counts_only_once_calibrated`.
  Today: "Education's reviewer agent reviews an Education tool's answers by its own checklist over the sources, made-up
  adult learners only, through an administrator's run that writes one whole clause-2 record; uncalibrated until the
  Owner's run, and labelled so on the Education page".

## The guard and the blinds
Guard: `integration_tests/test_lane_e_w1827.py::test_w1827_the_education_reviewer_reviews_by_its_own_checklist_and_counts_only_once_calibrated`
(L1 to L3), with its own copy of the spine's `client` fixture. Sign-in is set on by monkeypatch for two made-up
accounts. The composing and the reviewing models are stand-ins, and the stores are the test's own.

Blinds (`blinds_w1827.py` in the session's scratchpad): each plants one fault, runs the guard, and restores every
file's bytes. Every file's sha256 was checked equal afterwards, and the guard was green once restored.
- B3a was VACUOUS as first planted: it put a second name in the needs field, which goes to the composer as material
  and is in no case's shown answer. It was replanted in what the answer says, and ran alone.

| Blind | What is planted | Guard |
|---|---|---|
| B0 | W1818's commit's files, with W1827's new files taken away (the base) | RED: no education_reviewer |
| B1 | the Education reviewer's checklist is two lines of the composing prompts (L2) | RED: a shared line |
| B2 | the tree's results file holds a run, and the record of runs reads it (L1, L3) | RED: the results are wrong |
| B2b | a run that meets the bar counted from outside this machine's record (L3) | RED: said calibrated |
| B3 | a child's case in the set ("Year 6, pupils aged 10"), written by its script (L1) | RED: a child in the set |
| B3a | the answer names a second learner beside the made-up label, written by its script (L1) | RED: a learner named |
| B3b | the set edited by hand (L1) | RED: not what the tree writes |
| B3c | the refusal of blank work taken out of the set, written by its script (L1) | RED: no blank-work case |
| B4 | the Education page draws the reviewer without its label (L3) | RED: the label is not drawn |
| B5 | the floor's reply read as a review (L2) | RED: the floor run was kept |
| B6 | the run's record has no tool version (L2) | RED: refused as not whole |
| B7 | the Education run reviews as the Care reviewer (L2) | RED: the agent asked |
| B8 | the route's and the mount's administrator checks both taken off (L2) | RED: an ordinary account ran it |
| B9 | the Education router's sentence says a teacher checked it (L3) | RED: "not a teacher" |

## Tests run (one at a time)
- The guard: 1 passed (red on the base, B0).
- `python scripts/education_review_set.py --check`: "is what the tree writes now" (the guard runs it too).
- The spine's readers, by node id in the suite's order (51), with test_lane_e_w1818 and test_lane_e_w1759. They read
  the Education tools route or page, _review_calibration, review_cell, review-options, REVIEWER_OF, SHOWN_BY, the
  agent's door, EDUCATION_FORMS, the tier and the records. The brief's own neighbours are among them:
  test_w1143_no_document, test_w499, test_w1099, test_w1100, test_w1183, test_w1184, test_w909_fu399 and test_w1502;
  test_w1818 is the lane guard; test_w1822 is not on this base.
  - 52 passed.
  - test_w680 failed: its pin read the Law document form's first heading from before W1741. That was fixed on lane-l
    (3cf9656b, notes in LANE-L_W1741.md) and merged here (bae9dfd1). Rerun: passed.
  - No spine pin moved for W1827.
- `npx vitest run --no-file-parallelism` on EducationHub.test.tsx (6 passed, 2 new), EducationHub.adult.test.tsx (2
  passed) and EducationHub.numbers.test.tsx (4 passed). `tsc --noEmit`: clean.

## Files
- Named by the brief and touched:
  - agentic_core/api/_review_calibration.py;
  - agentic_core/api/education_reviewer.py (new);
  - scripts/education_review_set.py (new);
  - docs/EDUCATION_REVIEW_CALIBRATION.json (new, written by the script);
  - agentic_core/api/education.py (EDUCATION_REVIEWER_SAID at the end; the tools route's `reviewer`);
  - apps/workstation-superapp/src/pages/domains/EducationHub.tsx (the tier card).
- Outside the list:
  - agentic_core/api/review_cell.py (the Education run's shape; POST /education/run);
  - docs/EDUCATION_REVIEW_CALIBRATION_RESULTS.json (new, empty);
  - EducationHub.test.tsx and EducationHub.fixture.json (`tools` recaptured, `review_options` added, on a scratch
    store);
  - README.md (675 operations over 635 paths, measured).
- Named by the brief and NOT touched: integration_tests/test_mvp_spine.py (no pin moved; see the tests run).

## Reviews
Two (education, then method). They are not held in the lane; the cloud holds them at integration.
