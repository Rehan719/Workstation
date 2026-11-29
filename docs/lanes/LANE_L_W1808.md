# LANE-L W1808: what is composed in Law is checked, and what is routed carries its source (P5.20 clauses 4, 5 and 7)

Built in lane L (the Owner's local session) on branch `lane-l`, on top of round M13 (W1743, 41463866), first of
round M35. Nothing here is legal advice.

## Base and order
The brief wants this after W1807 (the guidance and judgment readers) and the Law-readiness wave W1741-W1745.
- W1741, W1742 and W1743 are on this branch.
- W1744, W1745 and W1807 are not.

So clause 4 resolves the new kinds of authority to a row of the register of sources, read at its publisher, as Acts
resolve now. No reader fetches a code's or a judgment's text for an answer on this base. When W1807 lands, its
readers are where `resolve_other` would also fetch the text.

## What it builds
1. CLAUSE 4 (row 1). legal/authorities.py reads, beside Acts:
   - a statutory instrument by its number;
   - regulations, an order or rules by title and year;
   - a code of practice by its title;
   - a neutral citation ([year] court number).

   Each is a shape, never a name. Each is shown only when a register row names it, current and read; otherwise it is
   removed from the text every time it appears, replaced by a sentence naming its kind and that it resolves against no
   source. The answer's `authorities.other` lists what was shown (with its row and read date) and what was removed
   (kind, reason, times), never the removed name.
   - A capitalised word before a title ("Under the ...") is not part of the name: shorter names of the same shape are
     tried, as the Act reader does.
   - What is said of Acts is unchanged; the other kinds are said apart.
2. CLAUSE 5 (row 2; the Owner's question 1, as recommended). The routed own-case answer's `published_material` now
   also quotes, from where the platform already holds it:
   - for a question about work: every time-limit rule, with its periods in the words of the provision that sets it
     and the rows it was read from with their read dates;
   - the claim's checklist (`checklists.rows()`), and the money claim's list for a question about a court or money.

   Nothing is composed or chosen, and none is said to apply. The religious-ruling refusal (faith_ruling_refusal, every
   AI door) now names the where-help page's "How to find a qualified scholar" and carries it as `scholar_route`.
3. CLAUSE 7 (row 3). Each expectation row names the tests that drive it, by pytest id (`DRIVEN_BY`), resolved
   against `integration_tests/` when the rows are read.
   - A test the suite does not hold, or a row no test drives, reads NOT MET with why.
   - Each "partly" row says what no test drives (`NOT_DRIVEN`): accuracy, redress and personal data.

## Left open, with a dated note (2026-11-29, W1808, lane L)
- The regulator's page and its two reports are not re-read in the lane, and no register row is added for the code
  not yet published. The lsb-ai-consumer-expectations-2026 row still records the page as read through a summarising
  fetch. Left for the cloud or a later round with a browser read of the publisher's page and both reports whole.
- The page (LawHub.tsx) does not yet draw the routed answer's new quoted material. The route carries it; drawing it,
  with a rendered case on a captured answer, is a row below.
- The research page lists only the Acts of `authorities` (shown and withheld); the other kinds are in
  `authorities.other` and are not drawn there yet.

## Rows it would register (the cloud registers them at integration)
- Registered and closed here:
  - (P5.20, medium) "A composed Law answer's statutory instruments, regulations, codes of practice and neutral case
    citations are not checked: only Acts resolve against the register (P5.20 clause 4)". Close note: W1808's
    authorities.screen_other, driven by the guard's L1.
  - (P5.20, medium) "The routed own-case answer does not show, word for word with its source and read date, the
    published material held for the subject it names (P5.20 clause 5)". Close note: W1808's held_material, driven by
    L2; the faith refusal's scholar route by L3.
  - (P5.20, low) "The five expectation rows name code, not the tests that drive them, and the regulator's page is not
    re-read (P5.20 clause 7)". Close in part: the tests are named and resolved (L4). The re-read is open: register the
    next row for it, or keep this one open with the note above (the cloud's choice).
- New:
  - Title: "The Law page draws neither the routed own-case answer's quoted material nor a composed answer's other
    authorities (instruments, codes, citations)".
  - Slot: P5.20. Severity: low.
  - Files: apps/workstation-superapp/src/pages/domains/LawHub.tsx (+ test, fixture).
  - ACCEPT: a rendered case on captured answers draws each rule's words with its rows and read dates and each other
    authority shown or removed.

## Coverage rows (cloud ruling 1: docs/COVERAGE_REGISTER.json unchanged here)
- law-authorities-checked: "a composed Law answer's Acts, statutory instruments, regulations, codes of practice and
  neutral citations are shown only when a register row names them, read; others are removed with their kind and why",
  driven by test_w1808_... (L1).
- law-research, today's line: add "the other kinds of authority are checked too (W1808)".
- law-own-case-material: "the routed own-case answer quotes the time-limit rules and checklists held for its subject,
  with their rows and read dates", driven by L2.
- law-expectations: "each of the five rows names the tests that drive it, resolved at read; a missing test reads NOT
  MET", driven by L4.

## The guard and the blinds
Guard: `integration_tests/test_lane_l_w1808.py::test_w1808_law_names_only_what_resolves_the_routed_answer_quotes_its_material_and_each_expectation_names_its_test`
(L1 to L4), with its own copy of the spine's `client` fixture.
- The composer is stood in.
- Two made-up register rows (a code and a judgment, example.com) are added for the test only, by monkeypatch.
- The statutory instrument and the regulations are real rows of the register.

| Blind | Planted | Caught at |
|---|---|---|
| B0 | the base: the four files as on W1743's commit | L1, no `other` in the answer |
| B1 | an unresolved authority shown | L1 |
| B2 | the routed material composed | L2, the rule's periods are not the provision's words |
| B3 | the scholar link dropped from the faith refusal | L3 |
| B4 | a missing test read as met | L4, the planted missing name reads met |

All were restored byte for byte, checked by hash; the guard is green after.

## Tests run (one at a time)
- `python -m pytest integration_tests/test_lane_l_w1808.py -q`: 1 passed.
- Neighbours, run by node id in the suite's order: the spine tests that read authorities, own_case, expectations,
  faith_ruling_refusal or published_material, with test_w1143_no_document, test_w499, test_w866, test_w1165,
  test_w1167, test_w1170, test_w794, test_registers_a_named_source_has_a_row, test_w909_fu399 and test_w1014, plus
  the W1741 and W1808 guards. 26 tests.
  - First run: 24 passed and 2 failed:
    - test_w1170 pinned the screen's answer to three keys; moved on purpose to read `other` apart.
    - test_w1106 holds StatutePanel.fixture.json's help answer to the live route; the expectations rows changed,
      so the answer was recaptured with the day pinned as the test pins it, and only `expectations` changed.
  - Both then passed, and StatutePanel.test.tsx passed (3).

## Files
- Named by the brief and touched: agentic_core/legal/authorities.py, own_case.py, expectations.py.
- Outside the list, needed by clause 5: agentic_core/religious_domain/composed_text.py (the faith refusal's scholar
  route); apps/workstation-superapp/src/components/StatutePanel.fixture.json (its help answer recaptured);
  integration_tests/test_mvp_spine.py (test_w1170's pin moved on purpose, dated).
- Named by the brief and NOT touched: api/law.py (the routed branch carries the new material through
  own_case_route unchanged); docs/SOURCES.json (no re-read here); docs/COVERAGE_REGISTER.json (the words are above);
  LawHub.tsx (above).

## Reviews
Two (legal, then ordinary). They are not held in the lane; the cloud holds them at integration.

## After M35: a fix found by test_w1502 (29 Nov, a second commit for this brief)
test_w1502 ("the image holds every file a route loads at run time, or the route says so") was not among this round's
neighbours. It failed when lane-l was merged into lane-e for E-M41: `expectations._suite_tests` read
`integration_tests/`, which the image does not ship, and nothing said what the route does without it.
- On the deployed server, every expectation row would have read NOT MET. That claims something about tests that were
  never looked for.
- THE FIX:
  - where the installation holds no `integration_tests/` (expectations.SUITE), `_suite_tests()` returns None;
  - each row driven by tests then says SUITE_NOT_HELD ("...whether the tests this row names are in it was not checked
    here..."), with `driven_by_checked: false` and `driven_by_missing: null`;
  - no row is read down to NOT MET for it. A row that names no test still reads NOT MET.
  - `registers.NOT_IN_THE_IMAGE` gains "integration_tests", with the sentence of what the Law help route does.
- THE GUARD: L4 gains a leg. With SUITE pointed at a folder that is not there, every row keeps its state, says
  SUITE_NOT_HELD, and reads `driven_by_checked` false. With the suite, every row reads it true.
- BLINDS (`blinds_w1808b.py`; files restored and checked by sha256; the guard was green once restored):
  - F0: expectations.py and registers.py as on W1812's commit (the base): RED (no SUITE);
  - F1: a missing suite read as a suite that holds no test: RED (accuracy read NOT MET);
  - F2: the rows do not say the tests were not checked: RED;
  - F3: the registers do not name the folder: RED (KeyError).
- TESTS RUN: the 13 spine tests that read the expectations, NOT_IN_THE_IMAGE, not_held_said or the Law help route (test_w499, w723, w724, w874, w953, w1106, w1143, w1163, w1165, w1172, w1194, w1251, w1502) and the W1808 guard. test_w1106 failed on StatutePanel.fixture.json's help answer, where each row now says driven_by_checked: it was recaptured on a scratch store (only that key moved), and test_w1106 then passed, with StatutePanel.test.tsx (3 passed). test_w1502 here names only meta/gaas_v5_ueg.json, a gitignored ledger file this checkout holds from 3 Sep, which the test accepts only when it is absent: that is this machine's state, not the change. It is run again in lane-e's worktree, which does not hold that file, after lane-l is merged there (docs/lanes/LANE-E_W1818.md).
- Files outside the brief's list: agentic_core/api/registers.py (one entry of NOT_IN_THE_IMAGE).
- A row it would register and close at integration: (P5.20, medium) "On an installation that holds no test suite (the
  image), every Law expectation row read NOT MET, as though the tests it names were missing". ACCEPT: test_w1502 green
  and the W1808 guard's L4 leg. Close note: this fix.
