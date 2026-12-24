# G94's blinds

Each defect was put back in the tree, the named guard of integration_tests/test_g94_private_mesh.py run, and the file's
bytes restored and compared. 42 of 42 go red. Two were green on the first drive and their guards were strengthened:

- B07: nothing proved that the pre-shared key's mark is of its own request; test_fu2780_a_wrong_key_ now puts one request's
  mark on another and sees it refused.
- B32: nothing read a key pasted onto a revoked peer's record; test_g94_a_revoked_key_ now does.

| blind | file | guard that went red |
|---|---|---|
| B01 the sender does not sign a mesh request | agentic_core/science/egress.py | test_fu2876_a_mesh_request_leaves_signed_with_the_instance_key_and_the_shared_key_over_t |
| B02 the signed body is not the admitted body | agentic_core/science/egress.py | test_fu2876_a_mesh_request_leaves_signed_with_the_instance_key_and_the_shared_key_over_t |
| B03 a request that cannot be signed leaves unsigned | agentic_core/science/egress.py | test_fu2876_an_unsigned_or_changed_request_to_a_mesh_peer_is_refused_by_both_sides |
| B04 a caller's own signature headers are kept | agentic_core/science/egress.py | test_fu2876_a_mesh_request_leaves_signed_with_the_instance_key_and_the_shared_key_over_t |
| B05 the listener does not ask for the pre-shared key | agentic_core/interop/peer_auth.py | test_fu2876_an_unsigned_or_changed_request_to_a_mesh_peer_is_refused_by_both_sides |
| B06 any pre-shared key passes | agentic_core/interop/mesh_private.py | test_fu2780_a_wrong_key_is_refused_the_instance_key_or_the_shared_key |
| B07 the pre-shared key's mark does not cover the request | agentic_core/interop/mesh_private.py | test_fu2780_a_wrong_key_is_refused_the_instance_key_or_the_shared_key |
| B08 the Ed25519 signature is not verified | agentic_core/interop/peer_auth.py | test_fu2780_a_wrong_key_is_refused_the_instance_key_or_the_shared_key |
| B09 an unlisted URL goes to the first configured peer | agentic_core/interop/mesh_private.py | test_fu2780_an_unlisted_url_is_refused_before_anything_is_resolved_or_sent |
| B10 a URL's port is not compared | agentic_core/interop/mesh_private.py | test_fu2780_an_unlisted_url_is_refused_before_anything_is_resolved_or_sent |
| B11 a URL with a query or fragment is taken | agentic_core/interop/mesh_private.py | test_fu2780_an_unlisted_url_is_refused_before_anything_is_resolved_or_sent |
| B12 a discovery call on the mesh's path | agentic_core/interop/mesh_private.py | test_fu2780_no_discovery_call_exists |
| B13 a card's well-known path on the mesh's path | agentic_core/interop/mesh_private.py | test_fu2780_no_discovery_call_exists |
| B14 a loopback instance counts as a real peer | agentic_core/interop/mesh_private.py | test_fu2780_the_mesh_status_stays_simulated_while_no_real_peer_is_configured |
| B15 the status reads real peers with the switch off | agentic_core/interop/mesh_private.py | test_fu2780_the_mesh_status_stays_simulated_while_no_real_peer_is_configured |
| B16 the status says real for a peer not operational | agentic_core/interop/mesh_private.py | test_fu2780_the_mesh_status_stays_simulated_while_no_real_peer_is_configured |
| B17 the switch is not read | agentic_core/interop/mesh_private.py | test_fu3034_a_mesh_call_is_refused_while_the_switch_is_off_or_no_second_instance_is_conf |
| B18 any truthy word switches it on | agentic_core/interop/mesh_private.py | test_fu3034_a_mesh_call_is_refused_while_the_switch_is_off_or_no_second_instance_is_conf |
| B19 the switch alone is enough | agentic_core/interop/mesh_private.py | test_fu3034_a_mesh_call_is_refused_while_the_switch_is_off_or_no_second_instance_is_conf |
| B20 a peer with no URL counts as configured | agentic_core/interop/mesh_private.py | test_fu3034_a_mesh_call_is_refused_while_the_switch_is_off_or_no_second_instance_is_conf |
| B21 the admission does not read the gate | agentic_core/interop/peers.py | test_fu3034_the_gate_holds_at_admission_and_before_every_side_effect_in_both_directions |
| B22 the gate is read after the read-only return | agentic_core/interop/peers.py | test_fu3034_the_gate_holds_at_admission_and_before_every_side_effect_in_both_directions |
| B23 a contained process has the mesh on | agentic_core/interop/mesh_private.py | test_fu3034_a_mesh_call_is_refused_while_the_switch_is_off_or_no_second_instance_is_conf |
| B24 code sets the switch | agentic_core/interop/mesh_private.py | test_fu3034_nothing_switches_the_private_mesh_on |
| B25 the switch reaches a contained process | agentic_core/sandbox/contain.py | test_fu3034_nothing_switches_the_private_mesh_on |
| B26 the switch is not protected | docs/PROTECTED_PATHS.json | test_fu3034_nothing_switches_the_private_mesh_on |
| B27 the list is read without the durable marks | agentic_core/interop/peers.py | test_g94_a_revoked_peer_stays_revoked_when_the_peer_file_is_edited_back |
| B28 the writers do not see the durable marks | agentic_core/interop/peers.py | test_g94_a_revoked_peer_stays_revoked_when_the_peer_file_is_edited_back |
| B29 a revocation is not recorded | agentic_core/interop/peers.py | test_g94_a_revoked_peer_stays_revoked_when_the_peer_file_is_edited_back |
| B30 the ledger is written before the record | agentic_core/interop/peers.py | test_g94_the_record_is_append_only_written_first_and_fails_closed |
| B31 a revoked key is matched by its id only | agentic_core/interop/revocations.py | test_g94_a_revoked_key_stays_revoked_under_any_id_and_an_erasure_is_kept_too |
| B32 a peer's revocation does not reach its keys | agentic_core/interop/revocations.py | test_g94_a_revoked_key_stays_revoked_under_any_id_and_an_erasure_is_kept_too |
| B33 the erasure's revocation is not recorded | agentic_core/mcp/grants.py | test_g94_a_revoked_key_stays_revoked_under_any_id_and_an_erasure_is_kept_too |
| B34 the chain is not checked | agentic_core/interop/revocations.py | test_g94_the_record_is_append_only_written_first_and_fails_closed |
| B35 a line's own digest is not checked | agentic_core/interop/revocations.py | test_g94_the_record_is_append_only_written_first_and_fails_closed |
| B36 an unfinished last line is passed over | agentic_core/interop/revocations.py | test_g94_the_record_is_append_only_written_first_and_fails_closed |
| B37 a restore may put an older record back | agentic_core/ops/snapshots.py | test_g94_the_record_is_append_only_written_first_and_fails_closed |
| B38 a revoked key may be listed again | agentic_core/interop/peers.py | test_fu2780_a_wrong_key_is_refused_the_instance_key_or_the_shared_key |
| B39 this instance's own key may be listed | agentic_core/interop/mesh_private.py | test_fu2780_a_wrong_key_is_refused_the_instance_key_or_the_shared_key |
| B40 the instance's key file is readable by others | agentic_core/interop/mesh_private.py | test_g94_the_mesh_is_configured_at_the_terminal_only_and_no_key_is_shown_or_kept_open |
| B41 the pre-shared key is kept unsealed | agentic_core/interop/mesh_private.py | test_g94_the_mesh_is_configured_at_the_terminal_only_and_no_key_is_shown_or_kept_open |
| B42 a mesh peer is issued a key here | agentic_core/interop/peers.py | test_fu2780_a_wrong_key_is_refused_the_instance_key_or_the_shared_key |
