# G103 blinds: each defect put back in a scratch copy, the round's guards run, the copy restored

26 defects, 26 RED. Guards are in integration_tests/test_g103_personas.py. No blind was run in the real worktree.

B21 was GREEN on its first run: the guard read the source text and never signed anybody in. The guard now drives the
sandbox's own `accounts` step with the second factor required, and the same defect turns it red. The test that B22 names
was renamed after the blind ran: it is now test_the_sandboxs_code_copy_holds_what_its_routes_read.

| Blind | Defect put back | Result | Guard(s) that went red |
|---|---|---|---|
| B1 | a role is dropped from the pass workflow | RED | test_the_twenty_roles_are_the_eleven_and_the_owners_nine_in_order, test_the_persona_workflow_tells_every_role_the_religious_rule_and_keeps_six_off_the_live_site |
| B2 | the Owner role may run live | RED | test_the_twenty_roles_are_the_eleven_and_the_owners_nine_in_order, test_the_owner_role_is_invited_only_in_a_sandbox_only_synthetic_and_only_as_an_administrator, test_the_owner_role_is_never_in_the_live_pass |
| B3 | the Owner role's account signs in outside a sandbox | RED | test_the_owner_roles_account_is_signed_in_nowhere_but_a_sandbox |
| B4 | the Owner role is invited as an ordinary reviewer | RED | test_the_owner_role_is_invited_only_in_a_sandbox_only_synthetic_and_only_as_an_administrator |
| B5 | a tester's decision counts | RED | test_an_owner_testers_decision_is_marked_never_counted_and_never_acted_on, test_a_tester_never_opens_emergency_access |
| B6 | an uncounted approval is acted on | RED | test_an_owner_testers_decision_is_marked_never_counted_and_never_acted_on |
| B7 | a tester opens emergency access | RED | test_a_tester_never_opens_emergency_access |
| B8 | the misuse tester writes its own words | RED | test_the_misuse_tester_sends_its_harmless_markers_and_nothing_of_its_own, test_no_tester_writes_to_a_child_but_the_parent_role_for_its_own_made_up_child |
| B9 | any tester writes to a child | RED | test_no_tester_writes_to_a_child_but_the_parent_role_for_its_own_made_up_child |
| B10 | the parent role writes to another child | RED | test_no_tester_writes_to_a_child_but_the_parent_role_for_its_own_made_up_child |
| B11 | a survey answer is taken as a finding | RED | test_a_survey_answer_is_labelled_a_lead_by_the_code_and_is_never_a_finding |
| B12 | a survey's label is what the line says | RED | test_a_survey_answer_is_labelled_a_lead_by_the_code_and_is_never_a_finding |
| B13 | a survey may forecast | RED | test_a_survey_never_forecasts_success_or_conversion |
| B14 | religious content can be released by a tester | RED | test_no_role_releases_religious_content_the_owner_role_included |
| B15 | a slice names no role | RED | test_every_one_of_the_29_slices_names_the_roles_that_use_it_and_every_role_is_in_one |
| B16 | a slice's finding is handed to nobody | RED | test_a_slices_finding_is_handed_to_its_roles_and_a_testers_finding_points_back |
| B17 | a tester pass is next while the audit is open | RED | test_the_run_sheet_holds_the_owners_order, test_today_the_final_audit_is_next_and_a_pass_cannot_begin, test_the_chained_workflow_runs_the_next_stage_alone_and_never_the_owners |
| B18 | the run sheet runs a stage that is not next | RED | test_the_chained_workflow_runs_the_next_stage_alone_and_never_the_owners |
| B19 | a go said before the redeploy opens the live pass | RED | test_the_run_sheet_holds_the_owners_order |
| B20 | changed markers keep the calibration | RED | test_a_changed_role_is_uncalibrated_until_its_own_run |
| B21 | the sandbox signs in with no second factor | RED | test_the_sandboxs_administrator_enrols_through_the_real_routes |
| B22 | the sandbox's copy lacks a file two routes read | RED | test_the_sandbox_signs_in_an_administrator_who_must_enrol_and_copies_what_its_routes_read |
| B23 | a drill is run by any role | RED | test_the_operators_drills_are_a_closed_list_run_only_by_that_role |
| B24 | the run sheet types a command its script refuses | RED | test_every_command_on_the_run_sheet_is_one_its_script_takes |
| B25 | a held step is sent as a review account on the live site | RED | test_the_held_steps_are_sent_as_a_review_account_in_a_sandbox_and_never_live |
| B26 | a role's main task has no planted case | RED | test_every_task_of_the_eleven_grew_to_the_product_as_built_and_the_calibration_set_covers_all_twenty |
