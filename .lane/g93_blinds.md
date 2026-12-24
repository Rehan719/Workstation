# G93 (W3425) - blinds

Each defect was put back in a throwaway copy of the round's commit (never in this tree), the guards named were run, and
the file was restored. 21 planted, 21 red.

- B1 references not registered (no registry) - RED: test_g93_a2a_every_shape_reads_whole_on_the_vendored_schema_and_an_empty_one_is_refused, test_g93_a2a_a_nested_fault_is_refused_where_it_is_and_the_input_is_never_quoted, test_g93_a2a_a_reference_that_does_not_resolve_is_a_refusal_never_an_error_or_a_fetch, test_g93_a2a_our_own_stream_events_and_push_answer_are_the_vendored_shapes | 4 failed, 8 warnings in 9.39s
- B2 required members not enforced - RED: test_g93_a2a_every_shape_reads_whole_on_the_vendored_schema_and_an_empty_one_is_refused, test_g93_a2a_a_nested_fault_is_refused_where_it_is_and_the_input_is_never_quoted | 2 failed, 2 passed, 8 warnings in 9.53s
- B3 definitions looked up by joined names only - RED: test_g93_a2a_every_shape_reads_whole_on_the_vendored_schema_and_an_empty_one_is_refused, test_g93_a2a_a_nested_fault_is_refused_where_it_is_and_the_input_is_never_quoted, test_g93_a2a_our_own_stream_events_and_push_answer_are_the_vendored_shapes | 3 failed, 1 passed, 8 warnings in 8.90s
- B4 an outside reference not refused when the bundle is read - RED: test_g93_a2a_a_reference_that_does_not_resolve_is_a_refusal_never_an_error_or_a_fetch | 1 failed, 8 warnings in 8.80s
- B5 Unresolvable not caught - RED: test_g93_a2a_a_reference_that_does_not_resolve_is_a_refusal_never_an_error_or_a_fetch | 1 failed, 8 warnings in 9.19s
- B6 a role as a number accepted - RED: test_g93_a2a_a_nested_fault_is_refused_where_it_is_and_the_input_is_never_quoted | 1 failed, 8 warnings in 9.17s
- B7 final back on a status update - RED: test_g93_a2a_our_own_stream_events_and_push_answer_are_the_vendored_shapes | 1 failed, 8 warnings in 8.37s
- B8 the push answer nested again - RED: test_w3309_a_push_url_off_the_row_or_off_the_loopback_is_refused_and_push_is_off_by_default | 1 failed, 8 warnings in 9.22s
- B9 the pin compares the release file's sha256 - RED: test_g93_pins_the_programs_own_checksum_passes_and_the_release_files_never_does | 1 failed, 8 warnings in 8.85s
- B10 a pin without the program's falls back to the release's - RED: test_g93_pins_the_programs_own_checksum_passes_and_the_release_files_never_does | 1 failed, 8 warnings in 9.65s
- B11 the coupon's code upper-case - RED: test_g93_commerce_a_coupon_or_an_adjustment_never_carries_an_upper_case_code | 1 failed, 8 warnings in 8.64s
- B12 a coupon made in WST mode - RED: test_g93_commerce_a_coupon_or_an_adjustment_never_carries_an_upper_case_code | 1 failed, 8 warnings in 8.49s
- B13 check_currency does not look inside - RED: test_g93_commerce_a_coupon_or_an_adjustment_never_carries_an_upper_case_code | 1 failed, 8 warnings in 8.46s
- B14 the command takes source-fetch rows only - RED: test_g93_admission_a_scholarly_source_is_admitted_by_the_same_rules[retrieval_crossref], test_g93_admission_a_scholarly_source_is_admitted_by_the_same_rules[retrieval_europe_pmc] | 2 failed, 1 passed, 8 warnings in 8.43s
- B15 the command takes a row with no operating row - RED: test_g93_admission_other_rows_are_still_refused_and_no_admission_is_recorded_here | 1 failed, 2 passed, 8 warnings in 8.43s
- B16 an unknown lane read as scholarly - RED: test_g93_admission_other_rows_are_still_refused_and_no_admission_is_recorded_here | 1 failed, 2 passed, 8 warnings in 9.59s
- B17 the A2A SDK's state says pending - RED: test_g93_register_each_sdk_state_is_its_locks_own_and_the_sittings_facts_are_recorded | 1 failed, 8 warnings in 8.64s
- B18 one byte of the A2A schema changed - RED: test_g93_a2a_every_shape_reads_whole_on_the_vendored_schema_and_an_empty_one_is_refused, test_g93_a2a_our_own_stream_events_and_push_answer_are_the_vendored_shapes, test_g93_vendored_the_three_protocols_files_are_byte_for_byte_the_owners, test_w3301_versions_are_negotiated_with_no_downgrade_and_the_register_is_whole, test_w3301_a_schema_is_handed_out_only_when_vendored_with_its_sha256_and_everything_pending_refuses, test_w3301_the_sdks_live_only_in_their_own_pending_environments_and_the_product_imports_none | 6 failed, 1 passed, 8 warnings in 11.73s
- B19 a pinned A2UI file's sha256 wrong - RED: test_g22_review2_a_verdict_never_reads_as_schema_checked_while_the_schema_leg_is_not_built, test_g22_the_register_carries_a_release_of_several_files_without_weakening_a_check | 2 failed, 8 warnings in 8.69s
- B20 the ISO 3166 row gone - RED: test_fu2111_the_tree_names_each_instrument_with_its_row | 1 failed, 1 passed, 8 warnings in 10.60s
- B21 OpenCode's program checksum wrong - RED: test_w3010_every_agent_is_off_a_protected_setting_pinned_by_the_owner_and_a_lead_never_promoted | 1 failed, 8 warnings in 8.30s
