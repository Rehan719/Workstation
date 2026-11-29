# LANE-E W1759: the Care reviewer reviews a Care tool's answers through an administrator's route and writes one whole clause-2 record, naming the composing model beside the reviewing one; the review page sends the build and shows each agent's rates (P5.15; FU-1819, FU-1898, FU-1899)

Built in lane E (the Owner's local session) on branch `lane-e`, on top of W1732 (31638d6e) and W1733 (7ea905e6), the
last of round M16.
- The brief orders it after the security wave's W1718 too (care.py, the clinical-score hold). This lane's base does
  not hold W1718.
- This round does not touch care.py. It calls the risk and handover routes in process, so W1718's hold, once merged,
  is what the run reviews.

Nothing it writes counts until the reviewer is calibrated (FU-1831, the Owner's second run, before 2027-01-10).

## What it builds
1. THE ROUTE (FU-1819). `POST /api/v1/review/care/run`, administrator only (`require_admin`: 403 for anyone else with
   sign-in on). The body is `{tool}` and nothing else (extra fields refused). For each input of the tool in
   `docs/CARE_REVIEW_INPUTS.json` (new, tracked, every input made up), it:
   - calls the tool's own route function in process: `care_risk_assess` (3 inputs) or `care_handover` (2);
   - takes the answer with its `ai_provenance`;
   - runs `care_reviewer.review` over it with the register rows the input relies on (no prompt change).

   It writes ONE record through `_write_record`, the one writer, which `record_review` now calls too (its body moved
   there unchanged). Every field comes from the run:
   - `tool_version`: the route module's sha256 as it ran;
   - `checklist`: the calibration set's, with its version;
   - `sources_read`: each row the reviewer was shown, with the page and read date the register holds;
   - `could_not_check`: a fixed sentence, plus the inputs whose replies were out of the form;
   - the reviewing model and build, from the review's served identity;
   - `composed_by`: per input, the answer's composing model and build from its `ai_provenance.served_identity`, or
     none when nothing composed it (FU-1898);
   - `reviews`: per input, `in_form` and whether it is a review;
   - the input set's file, version and digest;
   - the runtime context it was checked against.

   It is refused, with nothing written:
   - with 409 before any model is asked, when the context `model_resource.context_given` reports for the reviewer's
     model is shorter than `care_reviewer.longest_prompt`, as the agent's door checks it;
   - with 409 and the floor's own sentence, when the floor serves the reviewer;
   - when two models reviewed;
   - when no reply is in the one form;
   - when no register row was shown.

   A reply out of the form is listed as "no review", and the rest are kept.
2. THE SAME-MODEL SENTENCE (FU-1898). The record says whether the model and build that reviewed are those that
   composed the answers it reviewed: the same, a different one, some of each, or "nothing composed the answers it
   reviewed" (the risk door's answers, after W1733).
   - The sentence adds that clause 4 bars only an unaided same-model review and that the reviewer is aided by
     construction (a different checklist over the sources), so counting does not change.
   - `/tier/{tool}` says each such record's sentence in its basis, so every answer of the tool carries it.
3. THE PAGE (FU-1899). The agent form asks for the build ("The build of that model, as its runtime reports it") and
   sends it. `GET /api/v1/review/records` gives each agent review:
   - `agent_calibration`, from `calibration_statement` (its label, basis and reason);
   - `agent_rates`: the two rates with their counts once the agent has a run of its own, `null` before.

   The Review tab draws the calibration, the rates and the same-model sentence beside each record, in the server's
   words only.

## Rows it would register
None.

## Rows it closes (the cloud closes them at integration)
- "Workstation's Care reviewer reviews no Care tool: nothing runs it over a tool's answers and writes the clause-2
  record, so the reviews its rates stand beside exist only if an administrator types one" (FU-1819). Close note: W1759's
  `POST /api/v1/review/care/run`, an administrator's route over the made-up inputs in docs/CARE_REVIEW_INPUTS.json.
  It writes one whole clause-2 record from what the run holds, through record_review's own writer, and is refused when
  the floor serves, when the context is short, or when no reply is in the form. Its records do not count while the
  reviewer is uncalibrated.
- "A review record does not say whether the model that reviewed is the model that composed the answer it reviewed"
  (FU-1898). Close note: the run's record carries `composed_by` from each answer's served identity beside the
  reviewing model and build, and its sentence says whether they are the same; `/tier` says it too. Counting is
  unchanged.
- "The review records page cannot send a review's build, and shows no reviewing agent's rates beside its reviews"
  (FU-1899). Close note: the agent form sends `build`; `/records` gives each agent review its agent's calibration
  statement and, once it has a run of its own, its two rates with their counts; the Review tab draws them. test_w690's
  and test_w921's field lists were changed on purpose, dated 2026-11-29.

## The Owner's question in the brief
"The route runs only for an administrator, on fixed made-up inputs kept in the tree." Built as recommended. The
Owner's second Care run can also exercise it on the Owner's machine, after the calibration run, by signing in as
the administrator and calling `POST /api/v1/review/care/run` with `{"tool": "care_handover"}` or
`{"tool": "care_risk_assess"}`. That is not added to step 5 of the local notes here: W1732 wrote that step, and the
cloud may fold this in when it closes FU-1831.

## Coverage rows
None. The lane leaves scripts/coverage_register.py unchanged (cloud ruling 1).

## The guard and the blinds
Guard: `integration_tests/test_lane_e_w1759.py::test_w1759_the_care_reviewer_reviews_a_care_tools_answers_and_writes_one_whole_record_naming_both_models`
(legs L1 to L6 and W), with its own copy of the spine's `client` fixture. Sign-in is on by monkeypatch, with an
administrator and an ordinary account, both made up. Stand-ins are made up for the model that composes the handover
and for the reviewer; they are named differently for one leg and alike for another, with made-up builds. The review
records and runs are kept in the test's own tmp store.

Page half: `apps/workstation-superapp/src/pages/governance/ReviewRecords.test.tsx`, 6 tests:
- one changed to send the build;
- two new, the calibration and the rates, before and after the agent's run of its own.

The fixture ReviewRecords.fixture.json was recaptured by the lane's capture script on a scratch store:
- `records`: the four records it held, judged now and carrying the new fields (test_w922 holds four);
- `records_after_run`: those four, the administrator's run over the handover with stand-ins, and a stand-in
  run of the agent through its own door.

Each blind was planted by hand, run, and the file's bytes restored (all restored byte for byte, checked by hash;
the guard and the page test green after):
| Blind | Planted | Caught at |
|---|---|---|
| B0 | the base: review_cell.py and _review_tier.py as on W1733's commit | L1, the route is not there (404) |
| B1 | an ordinary account may run it: the route's `require_admin` AND the mount's (app_mvp.py) both removed | L1, the ordinary account's run is recorded |
| B1a | the route's own `require_admin` alone removed | stays GREEN, by design: app_mvp.py mounts the whole review cell router behind `require_admin`, so the route is guarded twice and either holds alone. It is recorded so the cloud does not read B1 as vacuous. |
| B2 | a record written when the floor served the reviewer | L2, the run went on past the floor's answer |
| B3 | the context check skipped | L3, a record was written though the context was short |
| B4 | a reply out of the form counted as a review | L4, the reply is listed as a review |
| B5 | the composing model dropped (`composed_by` emptied) | L5. This was first GREEN: `all()` over an emptied list holds. The guard now checks that `composed_by` names every input reviewed, and the blind is red. |
| B6 | counts() made true for this route's record | L1, the run's record counts |
| B7 | the rates dropped from the records' answer | L6 |
| B8 | the same-model sentence not said where the tier is read | L5, /tier's basis |
| B9 | a source's page typed instead of read from the register | L1, sources_read is not the register's |
| V1 | the build dropped from the agent form | ReviewRecords.test.tsx, the form test |
| V2 | the rates not drawn | ReviewRecords.test.tsx, the after-run test |
| V3 | the calibration drawn in the page's own words | ReviewRecords.test.tsx, the calibration test |

## Tests run (one at a time)
- `python -m pytest integration_tests/test_lane_e_w1759.py -q`: 1 passed.
- vitest, one file at a time: ReviewRecords.test.tsx 6 passed. TypeScript: `tsc --noEmit` clean, run as the
  repository's own node_modules/typescript/bin/tsc.
- Neighbours, run by node id in one run: the spine tests that drive or read review/record, review/calibration,
  review/tier, review_cell, _review_tier, ReviewRecords or review_tier_records, plus test_w1143_no_document,
  test_w499, test_w868, test_w909_fu399, test_w1014, test_w692, test_w1195c, test_w1188, test_w1183 and test_w1100;
  27 tests with the three lane guards.
  - First run: 29 passed and 1 failed. test_w922 holds the captured `records` listing to the four records its round
    made (4 recorded, 2 counted).
  - The fixture was recaptured with `records` as those four, now carrying the new fields, and the administrator's
    run kept for `records_after_run` only. test_w922 then passed unchanged, and the page test again.

## Files
- Named by the brief and touched: agentic_core/api/review_cell.py; agentic_core/api/_review_tier.py (the sentence);
  docs/CARE_REVIEW_INPUTS.json (new); apps/workstation-superapp/src/pages/governance/ReviewRecords.tsx,
  ReviewRecords.test.tsx, ReviewRecords.fixture.json; integration_tests/test_mvp_spine.py (test_w690 and test_w921
  moved on purpose, dated; the guard is in its own file).
- Named by the brief and NOT touched: agentic_core/api/care_reviewer.py (reused, no prompt change);
  docs/LITERAL_OUTCOMES.json (no new outcome word).
- Outside the brief: README.md, its figures line (668 to 669 API operations, 629 to 630 distinct paths, held by
  test_w499). At integration it is set to the merged tree's measure.

## Reviews
The brief asks for two reviews (Care safety, then records). They are not held in the lane; the cloud holds them at
integration. The lane's own read before committing:
- every input is made up;
- nothing this route writes counts before calibration;
- there is a refusal at every edge (role, floor, context, form, sources, models);
- the record is whole;
- the two pins moved on purpose;
- the fixture was recaptured.
