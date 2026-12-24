# G98 blinds

Each defect was put back alone, the named guard of `integration_tests/test_g98_harness_lab.py` was run and went red,
and the file was restored byte for byte. 50 defects, 50 red. Four were green on the first pass; the guard was made
stronger for each (never the product code changed to suit), and the defect was put back again and went red.

| # | Defect put back | File | Guard that went red | Note |
|---|---|---|---|---|
| B01 | the lock marked pinned while the library is absent | `locks/worker/inspect_ai.txt` | `test_w3013_the_harness_has_one_way_to_start_and_it_is_ext_runner` |  |
| B02 | the adapter imports the library at module level | `agentic_core/lab/workers/inspect_worker.py` | `test_w3013_the_harness_has_one_way_to_start_and_it_is_ext_runner` | stayed green at first: the guard read top-level imports only; it now reads every import outside a function |
| B03 | the harness starts a process of its own | `agentic_core/lab/harness.py` | `test_w3013_the_harness_has_one_way_to_start_and_it_is_ext_runner` |  |
| B04 | a pending lock allowed at the call | `agentic_core/lab/harness.py` | `test_w3013_the_harness_has_one_way_to_start_and_it_is_ext_runner` |  |
| B05 | the adapter answers outside ext_runner's child | `agentic_core/lab/workers/inspect_worker.py` | `test_w3013_the_harness_has_one_way_to_start_and_it_is_ext_runner` | red because the adapter went on to read its samples |
| B06 | the switch not read | `agentic_core/lab/harness.py` | `test_w3013_off_pending_contained_or_off_a_worker_nothing_is_started` |  |
| B07 | the pending lock not refused by the harness | `agentic_core/lab/harness.py` | `test_w3013_off_pending_contained_or_off_a_worker_nothing_is_started` | red because the call went on past the refusal |
| B08 | a contained process starts it | `agentic_core/lab/harness.py` | `test_w3013_off_pending_contained_or_off_a_worker_nothing_is_started` |  |
| B09 | the release machine starts it | `agentic_core/lab/harness.py` | `test_w3013_off_pending_contained_or_off_a_worker_nothing_is_started` |  |
| B10 | the switch left out of contain.SWITCHES | `agentic_core/sandbox/contain.py` | `test_w3013_off_pending_contained_or_off_a_worker_nothing_is_started` |  |
| B11 | the solver asks the model | `agentic_core/lab/workers/inspect_worker.py` | `test_w3013_it_judges_in_its_own_process_with_no_network_and_asks_no_model` |  |
| B12 | the harness's record of its own kind called an environment run | `agentic_core/lab/harness.py` | `test_w3013_a_result_is_a_leads_evidence_and_promotes_nothing` |  |
| B13 | the standing says nothing of a promotion | `agentic_core/lab/harness.py` | `test_w3013_a_result_is_a_leads_evidence_and_promotes_nothing` |  |
| B14 | an uncalibrated run filed as evidence | `agentic_core/lab/harness.py` | `test_w3013_a_result_is_a_leads_evidence_and_promotes_nothing` |  |
| B15 | a calibrated run not filed | `agentic_core/lab/harness.py` | `test_w3013_a_result_is_a_leads_evidence_and_promotes_nothing` |  |
| B16 | calibration never noticed a misread plant | `agentic_core/lab/harness.py` | `test_w3013_a_result_is_a_leads_evidence_and_promotes_nothing` |  |
| B17 | the harness promotes itself | `agentic_core/lab/harness.py` | `test_w3013_a_result_is_a_leads_evidence_and_promotes_nothing` |  |
| B18 | an answer's other keys let through | `agentic_core/lab/harness.py` | `test_w3013_an_answer_that_is_not_one_verdict_for_each_sample_is_refused` |  |
| B19 | a missing or unsent sample let through | `agentic_core/lab/harness.py` | `test_w3013_an_answer_that_is_not_one_verdict_for_each_sample_is_refused` |  |
| B20 | a verdict answered twice let through | `agentic_core/lab/harness.py` | `test_w3013_an_answer_that_is_not_one_verdict_for_each_sample_is_refused` |  |
| B21 | the end states not handed over | `agentic_core/lab/runner.py` | `test_w3013_it_judges_the_same_end_states_as_the_lab_runner_beside_it` |  |
| B22 | an uncalibrated harness's verdicts kept | `agentic_core/lab/harness.py` | `test_w3013_it_judges_the_same_end_states_as_the_lab_runner_beside_it` |  |
| B23 | a disagreement not named | `agentic_core/lab/harness.py` | `test_w3013_it_judges_the_same_end_states_as_the_lab_runner_beside_it` |  |
| B24 | a typed run judged | `agentic_core/lab/harness.py` | `test_w3013_a_review_cell_set_is_judged_from_the_reviewers_own_kept_run` |  |
| B25 | the floor's run judged | `agentic_core/lab/harness.py` | `test_w3013_a_review_cell_set_is_judged_from_the_reviewers_own_kept_run` |  |
| B26 | a run on another set judged | `agentic_core/lab/harness.py` | `test_w3013_a_review_cell_set_is_judged_from_the_reviewers_own_kept_run` |  |
| B27 | an unanswered case read as a pass | `agentic_core/lab/harness.py` | `test_w3013_a_review_cell_set_is_judged_from_the_reviewers_own_kept_run` |  |
| B28 | a check of the harness taken out | `agentic_core/lab/harness.py` | `test_w3013_the_harnesss_conditions_are_its_own_and_read_every_plant_and_reference` |  |
| B29 | a sample with no check passes | `agentic_core/lab/workers/inspect_worker.py` | `test_w3013_the_harnesss_conditions_are_its_own_and_read_every_plant_and_reference` |  |
| B30 | a trial's data not kept | `agentic_core/lab/runner.py` | `test_w3334_each_experiment_runs_and_keeps_what_it_observed_as_data` |  |
| B31 | the drive observes nothing of its arm | `agentic_core/lab/drives.py` | `test_w3334_each_experiment_runs_and_keeps_what_it_observed_as_data` | red by the register's digest of the drive (nothing was run), before the end state is read |
| B32 | a drive's figures left out of the trial | `agentic_core/lab/runner.py` | `test_w3334_each_experiment_runs_and_keeps_what_it_observed_as_data` |  |
| B33 | the verifier passes a downgrade | `agentic_core/lab/verifiers.py` | `test_w3334_version_drift_is_read_from_the_register_and_a_downgrade_fails` | stayed green at first: no row held a wrong sentence; the guard now gives an older offer another refusal's sentence |
| B34 | the verifier passes an accepted older version | `agentic_core/lab/verifiers.py` | `test_w3334_version_drift_is_read_from_the_register_and_a_downgrade_fails` |  |
| B35 | an accepted version's pin not read | `agentic_core/lab/verifiers.py` | `test_w3334_version_drift_is_read_from_the_register_and_a_downgrade_fails` |  |
| B36 | a newly required property not seen | `agentic_core/interop/protocol_lab.py` | `test_w3334_a_revision_is_read_difference_by_difference_and_adopts_nothing` |  |
| B37 | a change it cannot judge passed over | `agentic_core/interop/protocol_lab.py` | `test_w3334_a_revision_is_read_difference_by_difference_and_adopts_nothing` |  |
| B38 | the revision verifier passes differences not planted | `agentic_core/lab/verifiers.py` | `test_w3334_a_revision_is_read_difference_by_difference_and_adopts_nothing` | stayed green at first: no row held as many differences as planted but others; the guard now does |
| B39 | a pending schema read as none | `agentic_core/interop/protocol_lab.py` | `test_w3334_a_revision_is_read_difference_by_difference_and_adopts_nothing` | stayed green at first: the pending schema was asked for with a file that was not JSON; the guard now gives a good file |
| B40 | a typed figure passes the verifier | `agentic_core/lab/verifiers.py` | `test_w3334_an_overhead_figure_is_its_own_clock_readings_and_never_given_without_them` |  |
| B41 | a figure given with no kept run | `agentic_core/interop/protocol_lab.py` | `test_w3334_an_overhead_figure_is_its_own_clock_readings_and_never_given_without_them` |  |
| B42 | a failed trial's figure in the arm's | `agentic_core/lab/runner.py` | `test_w3334_an_overhead_figure_is_its_own_clock_readings_and_never_given_without_them` |  |
| B43 | a wrong answer timed as a right one | `agentic_core/lab/verifiers.py` | `test_w3334_an_overhead_figure_is_its_own_clock_readings_and_never_given_without_them` |  |
| B44 | a drive's weighted total kept | `agentic_core/lab/runner.py` | `test_w3334_no_weighted_total_is_computed_kept_or_shown` |  |
| B45 | a scored record written | `agentic_core/lab/record.py` | `test_w3334_no_weighted_total_is_computed_kept_or_shown` |  |
| B46 | the overhead given one figure over its rows | `agentic_core/interop/protocol_lab.py` | `test_w3334_no_weighted_total_is_computed_kept_or_shown` |  |
| B47 | the protocol lab opens the network | `agentic_core/interop/protocol_lab.py` | `test_w3334_the_lab_listens_nowhere_and_no_route_runs_it` |  |
| B48 | a route's module reaches the lab | `agentic_core/api/collaboration.py` | `test_w3334_the_lab_listens_nowhere_and_no_route_runs_it` |  |
| B49 | the switch left out of the protected settings | `docs/PROTECTED_PATHS.json` | `test_g98_registers_name_the_harness_its_switch_its_lock_and_the_attacks` |  |
| B50 | an attack row's guard not this file's | `docs/ATTACK_CENSUS.json` | `test_g98_registers_name_the_harness_its_switch_its_lock_and_the_attacks` |  |
