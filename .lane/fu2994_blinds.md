# fu2994 blinds

Each defect was put into a scratch copy of the tree (never the worktree), the whole of integration_tests/test_fu2994_plan_read.py
run there, and the file put back from the build before the next. The clean file: 18 passed. All 17 red.
Defects are in agentic_core/api/living_plan.py except 17.

| # | Defect put back | Red in (test_fu2994_...) |
| --- | --- | --- |
| 1 | every caller computes for itself | four_callers (both routes), waiter_holds_no_worker_thread, failure (both), and others |
| 2 | the priority weights left out of the key | change_to_any_file_read (both) |
| 3 | the living plan left out of the key | change_to_any_file_read (both) |
| 4 | an answer kept though its files changed under it | an_answer_its_files_changed_under |
| 5 | only the digest compared before and after, not the files' stat | an_answer_its_files_changed_under (L2) |
| 6 | a named file leaving the tree not looked for | a_named_file_leaving_the_tree |
| 7 | the waiters never told of a failure | failure (both): "3 caller(s) hang" |
| 8 | a failure handed on as an empty answer | failure (both) |
| 9 | the computation on the event loop | four_callers (both) and eight more |
| 10 | a waiter holds a worker thread | waiter_holds_no_worker_thread |
| 11 | a waiter's cancel cancels the computation | caller_that_leaves [a waiter] (both) |
| 12 | the look and the work are two thread calls | caller_gone_before_its_work_began |
| 13 | a body over the bound kept | what_is_kept_is_bounded |
| 14 | a body kept for every digest | what_is_kept_is_bounded |
| 15 | the kept bytes written with other separators | same_bytes [followups] |
| 16 | the digest ignored | change_to_any_file_read (both), bounded |
| 17 | a figure in docs/DEPLOYMENT.md not the record's | the_record_of_the_run |

10 was VACUOUS on its first run (the guard asked before the callers were waiting), and 7 and 9 did not finish within the
170 s they were given. The guard was changed (it waits for the eight callers; a stand-in never let go is waited out once,
for 10 s; hanging callers are let go so the guard fails and does not hang) and the three run again with 500 s: red.
1 to 6, 8 and 11 to 17 were run before that last change to the guard file, which loosened no assertion.
