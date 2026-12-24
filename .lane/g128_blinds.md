# G128 blinds

Each defect was put into a plain copy of the tracked tree (under the run's own temp folder), the guard named was run with
one pytest command, and the file's bytes were put back and compared by sha256. The clean copy: 25 passed.
Guards are in integration_tests/test_g128_ip_licence_pack.py. The defects are in scripts/ip_licence_pack.py except 22.

| # | Defect put back | Red in |
| --- | --- | --- |
| 1 | no name is looked for in an output | names_a_planted_one, names_the_projects_own_history |
| 2 | no email, IP, model id or credential shape is looked for | names_a_planted_one |
| 3 | a web address is let through | names_a_planted_one |
| 4 | a pound figure is let through | names_a_planted_one |
| 5 | the write does not refuse | names_a_planted_one |
| 6 | the author's name is written into the pack | current_the_tracked_pack |
| 7 | the licence commit is typed | boundary (two guards) |
| 8 | the newest commit touching LICENSE is taken for the change | boundary_a_line_of_work_beside |
| 9 | a commit beside the change is counted before it | boundary_a_line_of_work_beside |
| 10 | the third-party part counts the lock file itself | census (both guards) |
| 11 | the class counts are worked out again, not carried | census_the_third_party_part |
| 12 | the vendored licence is typed | records_the_vendored_part |
| 13 | the templates' terms are typed | records_the_templates_part |
| 14 | --check compares nothing | stale |
| 15 | --check does not read the page | stale |
| 16 | --check does not read LICENSE | stale |
| 17 | --check takes a commit no longer in the branch | stale |
| 18 | one git command per commit | history_is_read_by_one_bounded_command |
| 19 | a shallow clone is read as whole | history_a_shallow_clone |
| 20 | the first of two first people is taken for the Owner | history_a_shallow_clone |
| 21 | a question carries its answer | questions |
| 22 | the script is not a protected path (docs/PROTECTED_PATHS.json) | registered |

13 and 21 were VACUOUS on their first run: each guard read the stored output, not the generator. Both guards were
strengthened and the two blinds run again: red.

A first attempt used a partial copy whose clean run failed at set-up (missing fixtures). None of its results is counted.

## Review
Each in its own copy of the tracked tree; the file put back, compared by sha256, and the same guards green again.

| # | Defect put back | Red in |
| --- | --- | --- |
| R1 | the part of an address before the @ is not looked for | names_a_surname_held_only_in_an_address |
| R2 | git may use a transport | history_a_partial_clone |
| R3 | the page says in its own voice that all rights are reserved (outputs written again) | questions |
| 5 again | the write does not refuse | names_a_planted_one (10 of 10) |
| 8 again | the newest commit touching LICENSE is taken for the change | boundary_a_line_of_work_beside |
| 11 again | the class counts are worked out again, not carried | census_the_third_party_part |
| 22 again | the script is not a protected path | registered |
