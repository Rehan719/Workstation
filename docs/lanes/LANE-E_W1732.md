# LANE-E W1732: before the Owner's second Care calibration run (P5.15; FU-1822, FU-1830; FU-1831 stays open)

Built in lane E (the Owner's local session) on branch `lane-e`, from `origin/main-l1fsqo` at 2cfaca8a, first of
round M16 (W1732, W1733, W1759). Nothing here is clinical or legal advice, and nothing claims the reviewer is
calibrated: it is not.

## What it builds
1. FU-1822, the recommended reading (the Owner's question in the brief, built as recommended because no other answer
   came): the college's terms let anyone reproduce NEWS2 on three conditions (the stated acknowledgement, the
   material not modified or amended in any way, and the charts reproduced in colour). A chart written out as text for
   a model to read meets neither of the last two, so the reviewer is not shown it and no licence is asked for.
   - The reading is held once, dated 2026-11-29, in `_review_calibration.NOT_SHOWN`. `not_shown()` gives it with the
     owner's terms as the register's row holds them (read from `docs/SOURCES.json` each time, never typed) and every
     case of the set that relies on the chart (found by its `relies_on`, never listed). Each case carries a statement
     that it measures the reviewer's recall of the published NEWS2 chart, which it is not shown, and why.
   - The cases found are C03 and C10 (planted) and K02 (clean): K02 relies on the same part of the same row, so whether
     it is left unflagged rests on recall too. The brief names C03 and C10; K02 is said as well because it is true of
     it.
   - Where: `GET /api/v1/review/calibration/{agent}` for the Care reviewer gains `not_shown`, beside the `shown`
     digests (empty for any other agent). The `shown` block itself is unchanged (test_w1195c pins its two keys).
   - What the reviewer is shown is unchanged: care_reviewer.py is not touched, no case of the frozen set changes, and
     the digest does not move.
2. The college's page was read again from this session, in a browser, on 2026-11-29 at about 03:34 UTC
   (https://www.rcp.ac.uk/resources/national-early-warning-score-news-2/). The page said the same three conditions,
   and two more the row had not recorded: use the high-quality charts it links, not the report's low-quality
   versions, and put the college's stated disclaimer on translated material.
   - The row rcp-news2's `says` now dates its terms "READ 2026-10-12 and again on 2026-11-29 (W1732)" and adds the two
     conditions. Its `read_by` names this read.
   - Its `read_on` stays 2026-11-19, the charts' read. The set's run window and test_w1122 rest on that date, and
     moving it would make the set unrunnable before 2026-11-29 for no gain.
   - Because the row's `says` changed, the reviewer's prompt for C03, C10 and K02 shows the longer row. The digest is
     over the fixed probe and does not move. longest_prompt() is computed, so a larger context, if one is needed, is
     said by the run's own refusal.
3. FU-1830: `score()` gains `also_flagged`: for each planted case caught that was also flagged for other reasons,
   those reasons in the run's own words, in the order flagged, once each.
   - It is said, never counted: every counted field (`_counted`) is unchanged, so an exported run checks as it did.
   - `results_for_tree` already never rewrites a held run, so a run the results file holds keeps the score it was
     exported with. A run exported from now on carries `also_flagged` in its score.
4. Step 5 of `docs/RESUME_ON_MY_MACHINE.md` gains the second run's step (`   - FU-1831:`, after FU-1165), in the
   Owner's voice. It says:
   - the agent's door, and reading the calibration answer first;
   - a larger local model of seven to eight billion parameters if the machine has about 16 GB of memory (no model id
     is written);
   - that the runtime must report a context of at least what longest_prompt() gives (OLLAMA_CONTEXT_LENGTH);
   - the export and check, and the commit;
   - that it is made before 2027-01-10;
   - that the bar does not move, and a run that fails it leaves the reviewer uncalibrated.

   The Still-yours line no longer says the step is not yet in step 5; it says W1732 settled FU-1822 as recommended
   and that the step is in step 5. The notes' "Updated" line adds W1732 and the date 2026-11-29.
5. FU-1831's dated note is below (the lane does not run `scripts/followups.py`).

## Rows it would register
None.

## Rows it closes (the cloud closes them at integration, through close_notes)
- "The reviewer is shown no published table, so C03 and C10 measure recall of NEWS2" (FU-1822 on v45i). Close note:
  W1732 read rcp-news2's reuse terms against showing the chart to a model as text, and the reading recommended to the
  Owner stands. The terms allow the material unmodified and the charts in colour, with the acknowledgement; a text
  rendering is neither, so the reviewer is not shown the chart and no licence is asked for. The calibration answer
  says so beside the digest, and C03, C10 and K02 each say they measure recall of the chart. The terms were re-read at
  the college's page on 2026-11-29. Nothing the reviewer is shown changed.
- "A planted case flagged for its own reason and for others does not say the others: score() only counts it"
  (FU-1830). Close note: W1732's score() says also_flagged beside each planted case caught; the counted fields are
  unchanged, an exported run checks as it did, and a held run is never rewritten.

## FU-1831's dated note
2026-11-29, W1732 (lane E): the three things the Owner's ruling of 2026-11-21 (afternoon) named are done (the reply
form and the agent's digest in W1195c, the re-read of FU-1820's rows in W1195d), and FU-1822, which the ruling of
2026-11-22 (evening) put before the run, is settled in W1732: the reviewer is not shown the NEWS2 chart, and the cases
that rely on it say they measure recall. The run's step is in step 5 of the local notes
(docs/RESUME_ON_MY_MACHINE.md). The run is the Owner's, on the Owner's own machine, before 2027-01-10. The row stays
open: it closes on the second run's results, pass or fail.

## Coverage rows
None. The calibration and the review cell have no coverage row of their own on this base, and the lane leaves
scripts/coverage_register.py unchanged (cloud ruling 1).

## The guard and the blinds
Guard: `integration_tests/test_lane_e_w1732.py::test_w1732_the_second_care_run_waits_on_nothing_the_cloud_can_do_and_a_caught_cases_other_reasons_are_said`
(legs a, b, c, d), with its own copy of the spine's `client` fixture.

The digest leg, (a)'s second half, is written as a property, not as a pinned digest; a pin would go red when a later
round rightly changes the reviewer's prompt. For every case of the set, it captures the prompt as sent and splits it
into:
- the fixed words: the same for every case, and naming nothing of NEWS2 (no "NEWS2", "Royal College", "Chart 1" or
  "rcp.ac.uk");
- the register's rows, each line exactly the row as it stands;
- the answer, drawn as the case holds it.

The probe is drawn through the same fixed words. So the chart cannot reach one case's prompt without reaching the
probe's, and a chart shown to every case is in the fixed words.

Each blind was planted by hand, run, and the file's bytes restored (all restored byte for byte, checked by hash;
guard green after). With the guard run whole, each turned it red at the leg named:
| Blind | Planted | Caught at |
|---|---|---|
| B0 | the base: _review_calibration.py, review_cell.py, SOURCES.json and RESUME_ON_MY_MACHINE.md as on 2cfaca8a | (a), no `not_shown` in the answer |
| B1 | the C10 statement dropped | (a), the cases said are C03 and K02, not C03, C10 and K02 |
| B2 | the chart shown to the cases that rely on it, the probe unmoved | (a), the digest leg: four cases' prompts hold words the others' do not |
| B3 | the chart shown to every case, the probe moved | (a), the digest leg: the fixed words name NEWS2 |
| B4 | the owner's terms typed instead of read from the row | (a), the terms are not the row's |
| B5 | the row's terms not re-dated (SOURCES.json as on the base) | (a), the re-read date is not in the row |
| B6 | also_flagged counted into caught | (b), the counted fields are not the plain count |
| B7 | also_flagged not said | (b), `also_flagged` is empty |
| B8 | also_flagged written into a held run | (b), "a run the results file holds was rewritten" |
| B9 | the "not yet in step 5" sentence left | (c), the notes still say it |
| B10 | step 5 without the run's step | (c), no `- FU-1831:` step |
| B11 | the step without the bar sentence | (c) |
| B12 | the step without the context rule | (c), no OLLAMA_CONTEXT_LENGTH |
| B13 | FU-1831's note missing from these notes | (d) |

## Tests run (one at a time)
- `python -m pytest integration_tests/test_lane_e_w1732.py -q`: 1 passed.
- Neighbours, by name in the spine (`-k`), one run: test_w1143_no_document, test_w499_the_plan_projects_only_the_work_a_round_closes,
  test_w1195c_p515, test_w1195d_fu1820, test_w1188_fu1054, test_w1122_fu1054, test_w1183_fu1054, test_w1193d (its pin
  moved on purpose), and the tests that slice step 5 or read the rcp-news2 row or the review cell: test_w1131,
  test_w1164, test_w1176_fu1286, test_w1180_fu1286, test_w1184_fu1054, test_w1192, test_w955_p513, test_w1098_fu1275,
  test_registers_a_named_source_has_a_row, test_w690, test_w691, test_w921, test_w1100: 21 passed.
- `python scripts/sources_check.py`: passes (106 rows).

## Files
- Named by the brief and touched: agentic_core/api/_review_calibration.py; agentic_core/api/review_cell.py (the
  calibration answer); docs/SOURCES.json (the rcp-news2 row's terms, re-read); docs/RESUME_ON_MY_MACHINE.md.
- Named by the brief and NOT touched: agentic_core/api/care_reviewer.py (only if the Owner says show it);
  docs/FOLLOWUPS.json (the lane's rule: the note above); integration_tests/test_mvp_spine.py for the guard (it is in
  its own file).
- Outside the guard's file, in the spine, changed on purpose: test_w1193d's line for FU-1831 pinned "the run's step is
  not yet in step 5". It now pins the sentence up to "before 2027-01-10.", with a dated CHANGED ON PURPOSE comment;
  this guard's leg (c) holds what the line says now.
- For integration: docs/FABLE_DELIVERY_PROMPT.md (not edited by the lane) still says, in P5.15's notes, that the
  round settling FU-1822 writes the run's step into step 5; the cloud updates that text when it closes the rows.

## Reviews
The brief asks for two reviews (care, then records); they are not held in the lane, and the cloud holds them at
integration. The lane's own read before committing:
- nothing in the prompt changed;
- no case or held run changed;
- the bar is unchanged;
- no model id was added;
- nothing says the reviewer is calibrated.
