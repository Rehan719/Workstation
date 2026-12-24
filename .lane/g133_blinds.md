# G133 blinds

How: a copy of the round's tree (tracked files only) under the run's temp folder; each defect below planted there alone, the round's guards run, the file put back in the copy. The worktree itself was never changed. The unplanted copy: 11 passed. All 25 went red.

Two were green at first (6 and 9: the guard's made-up tree had no docstring that begins with a path, and named no folder one level down). The made-up tree gained both, and they went red.

| # | defect | file | the line as built | the line planted | red |
|---|---|---|---|---|---|
| 0 | the writer takes any path | scripts/archive_classify.py | `if rel not in (OUT_JSON, OUT_MD):` | `if False:` | nothing_in_the_tree_changes_and_only_the_two_outputs_are_opened_for_writing |
| 1 | a third file is written | scripts/archive_classify.py | `put(ROOT, OUT_MD, as_md(report))` | `put(ROOT, OUT_MD, as_md(report)); (ROOT / "docs" / "x.json").write_bytes(b"")` | nothing_in_the_tree_changes_and_only_the_two_outputs_are_opened_for_writing |
| 2 | a git call may refresh the index | scripts/archive_classify.py | `["git", "--no-optional-locks", "-C"` | `["git", "-C"` | nothing_in_the_tree_changes_and_only_the_two_outputs_are_opened_for_writing |
| 3 | a personal row says more than its path | scripts/archive_classify.py | `if p in private: row.update({` | `if p in private: row.update({"bytes": len(data),` | a_personal_file_is_named_by_its_path_only |
| 4 | the bytes of a personal file are not looked for elsewhere | scripts/archive_classify.py | `if personal_by_content(data) or private and not empty:` | `if personal_by_content(data):` | each_rule_gives_its_class_and_every_file_has_one, a_personal_file_is_named_by_its_path_only |
| 5 | a private address is not looked for | scripts/archive_classify.py | `or any(rx.search(data) for rx in PRIVATE_SHAPES)` | (removed) | each_rule_gives_its_class_and_every_file_has_one, a_personal_file_is_named_by_its_path_only |
| 6 | a docstring counts as a read | scripts/archive_classify.py | `if id(n) in docs:` | `if False:` | each_rule_gives_its_class_and_every_file_has_one |
| 7 | a loop over names is not followed | scripts/archive_classify.py | `for t, it in loops: each(t, it)` | `for t, it in []: each(t, it)` | each_rule_gives_its_class_and_every_file_has_one |
| 8 | an absent path credits its folder | scripts/archive_classify.py | `and not re.match(r"/+[\w.-]", more)` | (removed) | each_rule_gives_its_class_and_every_file_has_one |
| 9 | the whole archive credits every file | scripts/archive_classify.py | `if folder.count("/") >= 2` | `if folder.count("/") >= 1` | each_rule_gives_its_class_and_every_file_has_one, a_personal_file_is_named_by_its_path_only |
| 10 | two empty files are copies | scripts/archive_classify.py | `others = [] if empty else sorted` | `others = sorted` | copies_are_found_by_content_within_the_archive_and_against_the_live_tree |
| 11 | a live copy is not kept as the copy | scripts/archive_classify.py | `keep = min(live_blob.get(blob, []), default=None) or min(` | `keep = min(` | each_rule_gives_its_class_and_every_file_has_one |
| 12 | the move would take recoverable work | scripts/archive_classify.py | `MOVABLE = ("superseded-and-unused",` | `MOVABLE = ("potentially-recoverable", "superseded-and-unused",` | the_manifest_is_a_dry_run_of_what_nothing_live_names |
| 13 | a history cut short names a commit | scripts/archive_classify.py | `.strip() != b"true"` | `.strip() != b"never"` | the_manifest_is_a_dry_run_of_what_nothing_live_names |
| 14 | a check walks the history each time | scripts/archive_classify.py | `new = [r for r in rows if (r["path"], r["sha256"]) not in was]` | `new = list(rows)` | a_run_is_bounded_each_blob_is_read_once_and_a_check_walks_no_history |
| 15 | an empty archive passes | scripts/archive_classify.py | `if not archived or not live:` | `if False:` | an_empty_archive_is_refused_not_passed |
| 16 | a stale rendering passes | scripts/archive_classify.py | `if md != as_md(kept):` | `if False:` | the_check_goes_red_when_the_tree_or_an_output_moves |
| 17 | a changed row passes | scripts/archive_classify.py | `if old != f:` | `if old is None:` | the_check_goes_red_when_the_tree_or_an_output_moves |
| 18 | a piece cut inside a string ends the reading | scripts/archive_classify.py | `if trees[0] is None:` | `if True:` | a_long_file_read_in_pieces_is_read_as_a_whole_one_is |
| 19 | a missing import is not broken | scripts/archive_classify.py | `broken += [f"imports` | `broken += [] and [f"imports` | each_rule_gives_its_class_and_every_file_has_one |
| 20 | an empty shell is recoverable | scripts/archive_classify.py | `and not is_test(p) and not seen["hollow"]` | `and not is_test(p)` | each_rule_gives_its_class_and_every_file_has_one, the_manifest_is_a_dry_run_of_what_nothing_live_names |
| 21 | the audit searches for each name | scripts/recovery_audit.py | `if parts == [name]: return name in words` | (removed) | the_recovery_audits_archived_part_searches_once_and_answers_the_same |
| 22 | the audit asks only for the words, in any order | scripts/recovery_audit.py | `and bool(re.search(rf"\b{re.escape(name)}\b", live))` | (removed) | the_recovery_audits_archived_part_searches_once_and_answers_the_same |
| 23 | the finder does not ask the bounded question | scripts/recovery_audit.py | `if not _named(name, words, live):` | `if not re.search(rf"\b{re.escape(name)}\b", live[:9]):` | the_recovery_audits_archived_part_searches_once_and_answers_the_same |
| 24 | a class in the committed report is edited by hand | docs/ARCHIVE_CLASSIFICATION.json | `"class": "duplicate", "why"` | `"class": "superseded-and-unused", "why"` | the_committed_report_is_what_the_tree_gives |
