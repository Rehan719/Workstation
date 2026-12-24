# G128 (P18.16) lane notes

Base: 657b1b55f751 (origin/int-base). Rows: FU-4320 (the round's, BUILT, closes at the landing), FU-4321, FU-4322. No hold.

## What the pack says (read at the base)
- 3198 commits; an AI assistant is author or co-author on 2441, the Owner on 1963 (a commit can be both).
- LICENSE changed at 30b00b38f19f, 2026-11-28, the day LICENSE itself states. 2510 commits before, 688 from it on, none
  beside. 384 of the earlier ones are not later than any LICENSE file.
- 552 packages: 432 permissive, 1 weak copyleft (admitted by the Owner), 119 unknown (all the Python ones).
- 15 vendored schemas, 28 template files, 14 questions.
- A full run: 0.4 s, 0.2 s of it the history (about 1.1 s as a process). Recorded in the register under `timing`.

## Departures and choices
1. P18.16 is not in docs/FABLE_DELIVERY_PROMPT.md on this base, so no item is marked. FU-4320 rides P13.16, the open item
   whose questions go to the same solicitor's review.
2. The pack cannot count the commit that carries it. It records the commit it was read at (the base), and --check reads the
   history again there. Later commits are printed, not red, or every commit would turn the check red. --check --at-head is
   red on them, for the day of the hand-over. --write keeps the recorded commit unless --as-of moves it.
3. If the landing rebases so that 657b1b55 leaves the branch, --check says so: write again with --as-of.
4. The history is one git command. The run makes a few others of fixed number (the LICENSE commits, their texts, two trees,
   two rev-parse), the same number for 7 commits as for 3198; a guard holds that.
5. 172 commits carry a local build identity on a reserved or local address. They are a group of their own, attributed to
   nobody, and question S3 asks about them.
6. The Owner is found as the one non-assistant author among the commits with no parent; no name is in the script.
7. A row of docs/SOURCES.json has a translator's name as its id, so data and model terms are counts by kind.
8. The census covers the product's two locks only. The pack says so; FU-4322 holds the gap.
9. FU-4321 is the Owner's: the pip record was never made, and no open row held the step.
10. A later change to a lock, the census, the protocol register or the entity generator's files makes the pack stale and
    test_g128_current_ red: run `python scripts/ip_licence_pack.py --write`.
11. CHANGED ON PURPOSE: test_w749_'s list of instruments gains the new script.

## Tests
- Round: 25 passed.
- Neighbours (g04, g11, g13, g43, g57, g64, g64b, g68, g83, g85, g93, g101, g105): 123 passed, 1 skipped, 2 failed (below).
- Spine selection 1 (register and census guards): 24 passed.
- Spine selection 2, with g78 and w3418: 56 passed, 3 failed (w1683, w1696, w1740): this round's own fault. FU-4321 was on
  the Owner's list in docs/RESUME_ON_MY_MACHINE.md and not in the plan's STILL WITH THE OWNER. Added there.
- Final selection, on the committed tree (g128, g63, g92, g101 and every spine test that reads the Owner's list, with
  w462, w469, w732, w749): 87 passed, 1 failed (g92, below); the three above pass.
- The whole spine was not run: the lane runs it in quarters.
Pytest was run with -n 1, one command at a time. WORKSTATION_SPINE_PYC_WARM_CHILD=1 was
set for the runs: it only skips the controller's warm-up of the spine's bytecode (about 80 s, thrown away here because
PYTHONDONTWRITEBYTECODE is set); the same tests run.

Red, and not from this round (left as they are):
- test_g64b_records.py::test_g64b_records_every_cited_guard_is_held_each_recorded_item_is_marked_and_the_open_gates_carry_rows
  `assert row["status"] == "open" and row["slot"] == slot` -> FU-3043 is 'done'. The base already has FU-3043 done by
  W3446 (G99's landing), and the test's G64B_OPEN still names it. This round changes neither.
- test_g85_mcp_register.py::test_g85_fu3021_a_test_importing_a_workspace_package_resolves_in_the_box_to_the_candidates_copy
  `bwrap: Creating new namespace failed: nesting depth or /proc/sys/user/max_*_namespaces exceeded (ENOSPC)`. This run's
  own sandbox cannot make a namespace (`unshare -Ur true` fails the same way).
- test_g92_owner_sitting_f.py::test_g92_f2_the_real_home_leg_is_strict_for_a_read_only_prefix_under_the_home
  The same bwrap message.
None was run on a checkout of the base: the lane runner refused a scratch clone. The first is read from the base's own
register, the other two from their output.

## The run's environment
- scripts/ is read-only to shell commands here; the script was created with the file-writing tool.
- The lane runner refused one command that held `git clone` and `git checkout`; the blinds used a plain copy instead.
- The private marker list is not on this machine, so the privacy check did not look for the Owner's own markers. The pack's
  guard looks for every name and address git's history holds.

## Review
One review, security/privacy and correctness together, of 17572a2a. The fix is one commit on top: efb06976.
(These two files were named G128_*.md; renamed to the lower case the review was told to write to.)

(1) Names, emails, addresses.
- REFUTED: that one stands in an output. The 22 distinct author, committer and co-author identities of git's history were
  read into a scratch file and each value, the address before the @, and each word of three letters or more were looked
  for in both outputs, the script, its printed output (plain and --check), the round's test and its added lines. No
  person's name, handle or address is there. The hits are product and role words and the code host's name. '@' count in
  both outputs and in the printed output: 0. The test's people are made up and their addresses are joined at run time.
- CONFIRMED, FIXED: the guard itself did not know the words of an address before the @. One word that stands only there
  (in no name field) was let through when planted. Guard: test_g128_names_a_surname_held_only_in_an_address_is_refused.
- Limit, left: a local build identity's name is not looked for. All of those in this history are role words.

(2) The licence boundary.
- REFUTED: hard-coded. Git gives the same commit and day (author and committer day agree); neither is in the script.
- Counts by separate git commands: 3198 = 2510 before + 688 from the change on, none beside; 539 merges; 1963 AI
  trailers. The groups hold 3198 distinct commit ids, exactly the history's.
- 384 "not later than any LICENSE file" is right as worded: 369 are ancestors of the commit that added it, 15 beside it.
- CONFIRMED, FIXED: the page said in its own voice "All rights reserved since the commit below", which S4 asks. It now
  gives it as LICENSE's words. Guard: test_g128_questions_are_asked_and_never_answered.

(3) The packages.
- REFUTED: derived differently. 552 and the class counts equal the census's (npm 432 permissive, 1 weak copyleft; pypi
  119 unknown); by scope and by licence word each add up to 552. capability_census.py --check-supply is ok. Unknown is
  stated as unknown. FU-4321 is honest: docs/DEPENDENCY_AUDIT.json has no python side, FU-2504 is dropped as a duplicate
  of FU-2412, which is done, no other open row holds the step, and docs/OWNER_SITTINGS.md does not name it.

(4) The questions, and nothing sent.
- REFUTED: an answer or a leaning in the 14 questions. Two carry a premise, both left: S1 says "at the Owner's
  direction", which no record here shows; S11 says each separate program runs as its own process, which the census records.
- No network module, mail or upload in the script; git is its only child process, and only reads.
- CONFIRMED, FIXED: in a partial clone git itself fetched a missing object from the remote (reproduced over a local file
  address: objects missing 2 before, 1 after). No transport is allowed now: 2 before, 2 after, refused with exit 2.
  Guard: test_g128_history_a_partial_clone_is_refused_and_git_fetches_nothing.

(5) Registers.
- The three protected paths and the FU-1817 note are right: the row stays open and sending is the Owner's act.
- test_w749_ gains one line in the list of instruments that must hold a refusal: a follow, nothing loosened.
- Blinds 5, 8, 11 and 22 put back by the reviewer: all red, restored, green again (g128_blinds.md).

Tests, on efb06976: round 27 passed. Neighbours (g04, g13, g43, g57, g83, g93, g101) 75 passed. Spine selection (w462,
w469, w732, w749, w1262, w1683, w1684, w1696, w1732, w1740) 10 passed; (w594, w712, w890, w1175, w1176, w2702, w2805,
w2822, w2901, w2902, w3000, w3024, w3101) 30 passed. ip_licence_pack --check, followups check, --check-supply,
assurance_graph --check and privacy_check exit 0. The full spine was not run, as told.
Departure: the blinds and the test groups were run side by side (at most four, each -n 1), not one command at a time.
The builder's three red tests (g64b, g85, g92) were not run again.
