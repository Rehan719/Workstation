# G133 lane notes (P18.21, the archive classified)

Base: 657b1b55 (origin/int-base). The base has no Phase 18: P18.21 is chartered by G106, which lands first.

## Built

| row | what |
|---|---|
| FU-4300 | `scripts/archive_classify.py` (`--write`, `--check`, `--manifest`), `docs/ARCHIVE_CLASSIFICATION.json` and `.md`: one class for each of the 2,648 tracked files, its live references, its copies, its SHA-256; the dry-run manifest is the `dry_run_manifest` part of the JSON |
| FU-4301 | `scripts/recovery_audit.py`: its archived part answers from the set of the live text's words |
| FU-4302 | new, the Owner's: decision 9, the move |
| FU-4303 | new, the Owner's: a look at the 31 files flagged by path |

FU-4300 and FU-4301 are BUILT and stay open, to close at the landing under the round id. No new hold.

## What the archive holds

personal-or-confidential 31; active-and-required 186; historical-but-referenced 530; duplicate 83; broken-or-misleading
73; potentially-recoverable 802; superseded-and-unused 943. The move would hold the last-named class, the duplicates and
the broken: 1,099 files.

## Time, on this machine (Linux, Python 3.12, 4 processors)

- A full run (the index, each distinct blob once, the history once): 11.8 seconds, the figure in the report. The first
  version took 30: the suite's one 14 MB file was parsed whole, and now only the pieces that matter are. The report was
  the same, row for row.
- `--write`: about 17 seconds, the recovery audit's count included.
- `recovery_audit.py --only archived`: about 3.5 seconds; the re-plan stopped it after 170. It gives 1,011, the re-plan's
  own figure.

## Decisions the brief left open, and departures

1. The script may write two files only, so the manifest is a part of the JSON and not a third file.
2. The order of the classes is a rule: personal first, then what something live reads, then what something live names,
   then duplicate, broken, recoverable, superseded. What else is true of a file stays in its `facts`.
3. The move would hold three classes: superseded-and-unused, duplicate, broken-or-misleading. Never a personal file.
4. It reads git's index, not the working copy. A file git does not track is counted, never named.
5. A personal row holds its path, class, SHA-256 and live references; no size, no facts, and not what flagged it.
6. The path rules flag folders of drafts and profiles, and data stores. The content rules are the privacy screen's
   shapes, a webmail address and a home folder that names a person. The private marker list is NOT read.
7. "active-and-required" errs on the safe side: a test that asserts that an archived path exists counts as a reader.
   Every one of the 186 has a reader in the spine.
8. The two built rows sit on P5.10 because P18.21 is not in this base's plan. RESLOT both to P18.21 at the landing.
9. `scripts/` was read-only to shell commands in this run's sandbox, so the two scripts were written with the file tools.
10. The lane runner refused a command whose text held a local copy-by-git in a test. The guard marks its made-up
    repository shallow instead, which needs no copy.
11. test_w749_ in the spine CHANGED ON PURPOSE: the new script joins its census of instruments that refuse an empty set.

## For the coordinator

- `--check` goes stale when a round adds, moves or removes a live reference to an archived path, or changes an archived
  file. Stage the changes, then run `python scripts/archive_classify.py --write`. Run it once at this landing, after G106.
- docs/CAPABILITY_CENSUS.json does not list scripts; its check was green and it is unchanged. Protected paths, holds, the
  attack census and the privacy facts: nothing here touches them.

## Red on the base, left as found

integration_tests/test_g64b_records.py::test_g64b_records_every_cited_guard_is_held_each_recorded_item_is_marked_and_the_open_gates_carry_rows:
`assert 'done' == 'open'` for FU-3043. The test (G64B_OPEN) expects FU-3043 open on P16.27; the base's register already has
it done, closed by W3446 (G99's landing). Neither the row nor the test is touched here. It was not run on the base itself:
both files were read there.
