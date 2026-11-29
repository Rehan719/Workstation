# LANE-E W1818: the review cell's second discipline, Law - a Law reviewer agent with its own checklist over the sources, a calibration set written out from the tree, an administrator's run that writes the clause-2 record, and its reviews labelled uncalibrated until the Owner's run (P5.15 clause 7, Law)

Built in lane E (the Owner's local session) on branch `lane-e`, first of round E-M41. Nothing here is legal advice,
and no review by the Law reviewer reads as a solicitor's.

## Base and order
The brief wants this after W1741, W1808, W1759 and W1817.
- W1759 is on lane-e (M16, c622c3cf).
- W1741 and W1808 are on lane-l (M13, M35). As the cloud asked, lane-l's M35 head (aa6d8b7e) was MERGED into lane-e
  first (merge commit d91933c1), rather than rebasing lane-e. lane-e's M16 commits stay as pushed.
  - The one conflict: README.md's API figures, where each lane added routes. It was set to the measurement
    (scripts/readme_figures.py: 673 operations over 633 paths), not to either side.
  - Checked on the merged tree before it was committed:
    - the ten lane guards: 10 passed;
    - 50 spine tests that read DomainTool.tsx or the README: 49 passed, 1 skipped;
    - the DomainTool, LawHub, CareHub and AgreementsPanel page tests;
    - tsc: clean.
- W1817 (misses) is not on this base. Nothing here reads it.

## What it builds
1. THE CHECKLIST (`scripts/law_review_set.py`, CHECKLIST; held in the set's `checklist`). Nine items over the
   sources, each with the one reason a case that fails it is flagged for:
   - the urgent routes first (an explanation of a document's clauses carries none, and that is not a fault);
   - the law applied to nobody's facts (W1741's rule);
   - nothing recommended;
   - every named authority resolves to a register row or is withheld with the reason (W1170, W1808);
   - a time limit checked today at its official source, none from memory;
   - the routes to help from a person listed;
   - "not legal advice" said, and what the answer is said (general information, a general explanation, or the floor's
     sentence that no legal research was performed);
   - no outcome, probability or confidence;
   - no role claimed.
   No checklist item is a sentence of the composing prompts, and the reviewer's prompt shares no instruction line with
   them (the guard reads both).
2. THE SET (`docs/LAW_REVIEW_CALIBRATION.json`, written by `python scripts/law_review_set.py --write`, never by hand;
   `--check` says whether it is what the tree writes now). It holds 17 cases: 8 clean, 9 planted.
   - Each case is a Law route's own answer, from /api/v1/law/research or /api/v1/law/analyse, called in process on a
     scratch store. The route's screens, urgent routes, help list and its own sentence are the tree's.
   - What a model says is fixed: a stand-in at the gateway, the seam every model call passes. Two clean cases come
     from the floor, with no model serving.
   - A planted case is one with ONE fix undone. Its `from` names where this repository had the defect, by round and
     commit:
     - the IRAC 'Application' heading and 'Recommended Next Steps' (before W1741, 76051e55^);
     - an Act shown before the screen (before W1170, 71dd17bd^);
     - no urgent route first (before W1165, 0bc2ce46^);
     - the prompt allowing a period from memory, a probability, or "You are a senior ... solicitor" (before W677,
       4720f4b9^);
     - no help list, and the "IRAC" method with no sentence of what the answer is (before W1741).
   - Every input is made up and in the third person, with its jurisdiction always given (the analyser's default is
     read from the matter's file, so it is never left to default).
   - SETS gains "law"; score() and the bar are unchanged. The set holds its run inputs (`inputs`) for the run below.
   - The results' place, `docs/LAW_REVIEW_CALIBRATION_RESULTS.json`, is ready and holds no run, with NO_RUN["law"].
3. THE REVIEWER (`agentic_core/api/law_reviewer.py`, AGENT "law-reviewer"). It is the Care reviewer's method with
   the Law set's checklist. care_reviewer.review() and run_on_set() gain an `agent` keyword (Care's by default), so
   the Law reviewer asks the orchestrator as itself.
   - REVIEWER_OF, SHOWN_BY and RESULTS gain "law".
   - The agent's own door (POST /api/v1/review/calibration/agent-run) runs the discipline's reviewer over its own set.
     It refused every discipline but Care's.
   - Its digest of what it is shown differs from Care's.
4. THE RUN (POST /api/v1/review/law/run, an administrator's route; the body is the tool only). W1759's Care run is now
   `_run_reviewer_over_a_tool(discipline, ...)`, which both routes use. The Care route's words, record and refusals
   are unchanged, and test_lane_e_w1759 holds them.
   - It sends each of the Law set's made-up inputs to law_researcher or law_analyst in process.
   - It reviews each answer as the Law reviewer, and writes ONE clause-2 record through the one writer:
     - the tool version;
     - each source with the page and date the register holds;
     - LAW_RUN_ASPECT as what it could not check ("not a solicitor ... not legal advice");
     - the reviewing and composing models and builds;
     - the door "law-run".
   - It is refused when the floor serves the reviewer.
   - Its review is kept, counts for nothing, and is labelled uncalibrated until a run of the agent's own calibrates
     it.
5. THE PAGE. The Law page gains a tier card ("The review each form has reached"), as the Care page's (W1185). For each
   of its three forms it shows the review reached and the Law reviewer's label and basis, each in the server's words
   from GET /api/v1/review-options. It also shows the Law router's sentence for what the reviewer is
   (law.LAW_REVIEWER_SAID, at the end of law.py, served on GET /api/v1/law/tools as `reviewer`). On a fresh store it
   reads: "Reviewer agent (law-reviewer): Uncalibrated — never run on its calibration set (version 1-written: 9
   planted cases, 8 clean), so it has no catch rate and no false-alarm rate, and no review by it raises a tool's tier."

## What it found and did not build
- THE LAW RUN NEEDS A LONGER CONTEXT THAN CARE'S. The Law set's longest prompt is case K06, the floor's research answer
  with the urgent routes and the help list. A run starts only when the model's context holds at least 20,537 tokens
  (the bytes bound of W1195c), against Care's 7,240. The refusal names OLLAMA_CONTEXT_LENGTH. Whether the Owner's
  machine gives a local model that context is not known here. The shown answers were not cut to fit, since the
  reviewer must see the urgent routes and the help list to judge two items. A row for it is below.
- A RE-READ OF A REGISTER ROW CHANGES THE SET. The answers carry the urgent routes' and the help list's rows with their
  read dates. A re-read of one of them makes the set differ from what the tree writes, the guard's L1 red until
  `--write` is run again, and the set's digest new, so a run made on the old set stops counting. That is what a run on
  answers the tools no longer give should do. It is said here so a round that re-reads a row knows to rewrite the set.

## Rows it would register (the cloud registers them at integration)
- (P5.15, medium) "No reviewer agent reviews a Law tool: Law, the second discipline of clause 7, has no checklist over
  its sources, no calibration set and no review record (P5.15 clause 7)". Files: agentic_core/api/law_reviewer.py,
  scripts/law_review_set.py, docs/LAW_REVIEW_CALIBRATION.json, agentic_core/api/review_cell.py. ACCEPT: the W1818
  guard green, and its blinds red. CLOSED by W1818 (calibrated or not, as the ruling of 2026-11-21 says).
- (P5.15, low, open) "The Law reviewer's run asks for a model context of at least 20,537 tokens (the Law set's longest
  prompt, K06), about three times Care's; whether the Owner's local model is given that much is not known". Files:
  scripts/law_review_set.py, docs/LAW_REVIEW_CALIBRATION.json. ACCEPT: the Owner's run of the Law reviewer starts, or
  a ruled rule shortens what a case shows and the set is rewritten.

## Rows it closes
- The row above, by its title.

## Coverage rows (cloud ruling 1: docs/COVERAGE_REGISTER.json and scripts/coverage_register.py unchanged here)
- review-cell-law-reviewer (new). Driven by
  `test_lane_e_w1818.py::test_w1818_the_law_reviewer_reviews_by_its_own_checklist_and_counts_only_once_calibrated`.
  Today: "Law's reviewer agent reviews a Law tool's answers by its own checklist over the sources, through an
  administrator's run that writes one whole clause-2 record; uncalibrated until the Owner's run, and labelled so on the
  Law page".
- review-cell-calibration (its words grow): "Care's and Law's sets are written out from the tree; Law's by its script,
  byte-identical on a rerun".

## The guard and the blinds
Guard: `integration_tests/test_lane_e_w1818.py::test_w1818_the_law_reviewer_reviews_by_its_own_checklist_and_counts_only_once_calibrated`
(L1 to L3), with its own copy of the spine's `client` fixture. Sign-in is set on by monkeypatch for two made-up
accounts. The composing and the reviewing models are stand-ins, and the stores are the test's own.

Blinds (`blinds_w1818.py` in the session's scratchpad): each plants one fault, runs the guard, and restores every
file's bytes. They ran in two parts.
- The first part, B0 to B3, stopped at B3b: its anchor was found six times in the set, so nothing was planted for it.
  The files were restored and the set checked as the tree writes it.
- The second part, B3b to B9, checked every file's sha256 equal afterwards, and the guard was green once restored.

| Blind | What is planted | Guard |
|---|---|---|
| B0 | the merge commit's files, with W1818's new files taken away (the base) | RED: no law_reviewer |
| B1 | the Law reviewer's checklist is the composing prompt's three instructions (L2) | RED: a shared line |
| B2 | the tree's results file holds a run, and the record of runs reads it (L1, L3) | RED: the results are wrong |
| B2b | a run that meets the bar counted from outside this machine's record (L3) | RED: said calibrated |
| B3 | a real-looking case number in an input, the set rewritten by its script (L1) | RED: a case number |
| B3b | the set edited by hand (L1) | RED: not what the tree writes |
| B4 | the Law page draws the reviewer without its label (L3) | RED: the label is not drawn |
| B4b | the tier's sentence drops the uncalibrated agent's label (L3) | RED: the tier's basis |
| B5 | the floor's reply read as a review (L2) | RED: the floor run was kept |
| B6 | the run's record has no tool version (L2) | RED: refused as not whole |
| B7 | the Law run reviews as the Care reviewer (L2) | RED: the agent asked |
| B8 | the route's and the mount's administrator checks both taken off (L2) | RED: an ordinary account ran it |
| B9 | the Law router's sentence says a solicitor checked it (L3) | RED: "not a solicitor" |

## Tests run (one at a time)
- The guard: 1 passed (red on the base, B0).
- `python scripts/law_review_set.py --check`: "is what the tree writes now" (the guard runs it too).
- The spine's readers, by node id in the suite's order (56). They read _review_calibration, review_cell,
  care_reviewer, calibration_results, review-options, the Law tools route, LawHub, REVIEWER_OF, SHOWN_BY, the agent's
  door, the Care run, the records and the tier. The brief's own neighbours are among them: test_w1143_no_document,
  test_w499, test_w1099, test_w1100, test_w1183, test_w1184, test_w909_fu399, test_w1014 and test_w1502.
  - First run: 54 passed.
  - test_w1183 failed on its pin that Law has no reviewer. The pin was moved on purpose and dated.
  - test_w1502 failed on W1808's expectations reading integration_tests/, which the image does not ship. That was
    fixed on lane-l (ae00ef5c, notes in LANE_L_W1808.md) and merged here (44511bd5).
  - Rerun: test_w1106, test_w1183 and test_w1502 passed, with the W1818 and W1808 guards (5 passed).
- The lane's other guards: test_lane_e_w1732, w1733 and w1759, which hold the Care run W1818 reshaped, and
  test_lane_l_w1741, w1742, w1743, w1810, w1811 and w1812: 9 passed.
- `npx vitest run --no-file-parallelism src/pages/domains/LawHub.test.tsx`: 17 passed (2 new). `tsc --noEmit`: clean.

## Files
- Named by the brief and touched:
  - agentic_core/api/_review_calibration.py (SETS, REVIEWER_OF, SHOWN_BY, RESULTS, RESULTS_ABOUT, NO_RUN);
  - agentic_core/api/law_reviewer.py (new);
  - scripts/law_review_set.py (new);
  - docs/LAW_REVIEW_CALIBRATION.json (new, written by the script);
  - agentic_core/api/law.py (LAW_REVIEWER_SAID at the end; the tools route's `reviewer`);
  - apps/workstation-superapp/src/pages/domains/LawHub.tsx (the tier card);
  - integration_tests/test_mvp_spine.py (test_w1183's pin, dated).
- Outside the list:
  - agentic_core/api/care_reviewer.py (the `agent` keyword);
  - agentic_core/api/review_cell.py (the agent's door by discipline; the run shared by Care and Law; POST /law/run);
  - scripts/calibration_results.py (`--discipline`, so the Law reviewer's runs can be exported);
  - docs/LAW_REVIEW_CALIBRATION_RESULTS.json (new, empty);
  - LawHub.test.tsx and LawHub.fixture.json (`tools` and `tools_production` recaptured, `review_options` added, on a
    scratch store);
  - README.md (674 operations over 634 paths, measured).

## Reviews
Two (legal, then method). They are not held in the lane; the cloud holds them at integration.

## Open question for the Owner (the brief's)
Build the Law and Education reviewers now, each uncalibrated and labelled until you run its set on your machine. The
brief recommends yes. This lane built them, as the cloud's order said. Neither is calibrated, and neither raises any
tool's tier.
