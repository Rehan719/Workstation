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
