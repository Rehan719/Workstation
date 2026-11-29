# LANE-L W1810: premises, the right to occupy as the document states it (P5.18 clause 5)

Built in lane L (the Owner's local session) on branch `lane-l`, cut from `origin/main-l1fsqo` at 2cfaca8a (the cloud's
held batch, seen pushed at 01:02 UTC on 29 Nov 2026). Nothing here is legal advice.

## Base and order
- The brief asks for this round after W1751 and W1757 (agreements.py) and W1745 (LawHub.tsx). None of the three is on
  2cfaca8a. agreements.py and LawHub.tsx are unchanged from d367f466 to 2cfaca8a, so this round is built on the
  file as it stands there; the cloud's integration merges it after those three, and the premises code sits in its own
  block (after `enter_notice`) so that merge is expected to be mechanical. LawHub.tsx is not touched: the panel is
  drawn inside the agreements panel's open record.

## What it builds
1. THE RECORD. `POST /api/v1/agreements/{aid}/premises` enters a premises record; `PUT` changes it from its hash.
   - Terms: `kind`, `term`, `break`, `repair`, `insurance`, `consent_for_use`, `consent_for_alteration`. Each is
     `{as_stated, clause}` in the request and is kept as `{as_stated, clause, entered_by, entered_at}`.
   - A term with no clause is refused. `kind` is `licence`, `lease` or `not stated` (case folded) as the document
     states it; anything else is refused with "This platform does not decide which it is". A kind the document does
     not state is still entered against where it was looked for (a clause is required for every term).
   - Nothing is inferred: only the terms entered appear (`terms`); the others are listed by name in `not_entered`
     with the route's sentence "Not entered from the document."; no date is computed (a term is the person's words).
   - A field not part of the record is refused by name; a term sent as anything but `{as_stated, clause}` is refused.
   - `PUT` replaces the terms it gives (each with new who and when), keeps the terms it does not give, refuses a change
     from an old hash (409), a change that changes nothing (400) and a change with no record yet (409). The record it
     replaces is kept in `premises_history`.
   - After the agreement's end is recorded, nothing is entered or changed (409, the agreements' own rule).
2. BOUND BY HASH. An approval now names `premises_hash` beside the text's hash when a premises record exists. A
   premises write whose hash is not the one approved ends the approval, with why: "the premises record changed: its
   version n (hash) replaced the version approved (hash)", or, for a first record entered after an approval, "a
   premises record was entered (version 1, hash) after version n of the text was approved".
3. THE SOURCE. A new row of the register of sources, `lta-1954-part-2` (statute, England and Wales, current), read at
   the publisher; the record shows it beside `lawcom-business-tenancies-renewal` (the review under way), each as the
   register holds it (read date, page, who read it, what it says, what was not read, `stands`, recently checked), read
   from docs/SOURCES.json when the record is answered, never typed into code. The route says "This platform states no
   renewal right for anyone, and does not decide whether the statute applies to this agreement." The Act's name is not
   typed anywhere in code.
4. KEPT AFTER SIGN-IN. The agreements' rule exactly: with sign-in off every premises write is refused with `NOT_KEPT`
   (403) and nothing is kept; signed in, the agreement's maker (or an administrator) only; a second person is answered
   "No agreement record {aid} was found." (404), as for no agreement. Open question 1 is built as recommended.
5. THE PAGE. `components/law/PremisesPanel.tsx`, drawn once inside the agreements panel's open record (after the
   notice period). It draws each term with its words and clause, a term not entered by the route's sentence, the two
   rows and the route's renewal sentence, enters the record, sends a change from the hash with only the terms typed,
   and says each failure under its button. An answer with no `premises` (a server before this round) draws nothing.

## The source read (the cloud's ruling 4)
- Page: https://www.legislation.gov.uk/ukpga/Eliz2/2-3/56/part/II, read in a browser on 2026-11-28 between 23:43 and
  23:46 UTC. The page said it was up to date with all changes known to be in force on or before 27 November 2026, and
  that there are changes that may be brought into force at a future date.
- Read in the text: s.23(1), (1A), (2), (3) and (4); s.24(1) to (2C) and the start of s.24(3)(a); s.30(1)(a) to (f);
  s.33; s.38A(1) to (4); s.43(1)(a) to (d) and s.43(3).
- Read by heading: sections 24A to 24D, 25 to 29B, 31 to 37A, 38 and 39 to 46, and the parts of the sections above not
  listed as read. The publisher's annotations were set aside; the 2003 Order s.38A names was not read. The row's
  `not_read` says this, with the words "read by heading".

## Rows it would register (the cloud registers them at integration)
- Title: "An agreement record cannot hold a right to occupy as the document states it (licence or lease, term, break,
  repair, insurance, consents), and the statutory position on renewal is no register row (P5.18 clause 5)"
  - Why: P5.18 clause (5) (the Owner's ruling of 2026-10-13, assessment section 31): the right to occupy is recorded as
    the document states it, each term against its clause, and the statutory position on renewal is a row in the
    register of sources naming the reform under way. Before this round agreements.py had no premises fields and the
    register had no row for the 1954 Act's Part II.
  - Slot: P5.18. Severity: medium.
  - Files: agentic_core/api/agreements.py, docs/SOURCES.json,
    apps/workstation-superapp/src/components/AgreementsPanel.tsx,
    apps/workstation-superapp/src/components/law/PremisesPanel.tsx (+ .test.tsx, .fixture.json),
    integration_tests/test_lane_l_w1810.py.
  - ACCEPT: test_w1810_a_right_to_occupy_is_recorded_as_the_document_states_it_each_term_against_its_clause passes and
    fails with any of the blinds below planted; PremisesPanel.test.tsx passes; the premises record keeps each term with
    its words, clause, who and when, refuses a term with no clause, shows no term the person did not enter, shows the
    statute's row with its read date beside the review's row and states no right, and a change to it ends an approval.

## Rows it closes
- The row above (registered and closed in this round): "An agreement record cannot hold a right to occupy as the
  document states it (licence or lease, term, break, repair, insurance, consents), and the statutory position on
  renewal is no register row (P5.18 clause 5)".

## Coverage row (the cloud's ruling 1: scripts/coverage_register.py and docs/COVERAGE_REGISTER.json unchanged here)
Add at integration, once the guard is in the spine:
```json
{"id": "law-premises", "domain": "Law",
 "subject": "Recording the right to occupy premises as the document states it",
 "nation": "Any: the record states no rule of law; the statute's row shown is England and Wales",
 "state": "journey",
 "driven_by": "test_w1810_a_right_to_occupy_is_recorded_as_the_document_states_it_each_term_against_its_clause",
 "today": "on the Law page, inside an agreement record, a signed-in person enters the right to occupy as the document states it (licence, lease or not stated, the term, a break, repair, insurance, consent for use and for alteration), each against the clause it was read from with who and when; a term not entered is said as not entered and nothing is inferred; a change is made from the record's hash and ends an approval of the agreement; the statute's row and the review's row are shown as read, and no renewal right is stated for anyone; nothing is kept before sign-in, and nothing here is legal advice (built in lane L, W1810)"}
```

## The guard and the blinds
Guard: `integration_tests/test_lane_l_w1810.py::test_w1810_a_right_to_occupy_is_recorded_as_the_document_states_it_each_term_against_its_clause`
(legs L0, L1, L2, L3 and W), with its own copy of the spine's `client` fixture.
Rendered test: `apps/workstation-superapp/src/components/law/PremisesPanel.test.tsx` (8 tests, the last one mounts the
agreements panel and opens a record). Fixture captured from the routes on a scratch store with made-up parties.

Each blind was planted by hand, run, and the file's bytes restored (all restored byte for byte, guard green after):
| Blind | Planted | Caught at |
|---|---|---|
| B0 | the base: agreements.py, SOURCES.json and AgreementsPanel.tsx as on 2cfaca8a | L0, the route is not there (404) |
| B1 | infer the kind from the term: a term entered alone gets kind "lease" | L1, "the kind was inferred from the term" |
| B2 | drop the clause: the clause made optional | L1, a term with no clause was kept (200) |
| B3 | state a renewal right: the route's sentence says an occupier under a lease has a right to renew | L2, a right stated outside the register's rows |
| B4 | keep the approval after a change to the premises | L3, "left the approval of the earlier ones standing" |
| B5 | the approval names no premises hash | L3, no `premises_hash` on the approval |
| B6 | the agreements panel does not draw the premises panel | W, the import and the render are missing |
| V1 | a term drawn without its clause | PremisesPanel.test.tsx, the terms test and the "not stated" test |
| V2 | a term not entered drawn as nothing | PremisesPanel.test.tsx, the terms test |
| V3 | the panel not drawn in the agreements area | PremisesPanel.test.tsx, the agreements-area test |

## Tests run (one at a time)
- `python -m pytest integration_tests/test_lane_l_w1810.py -q`: 1 passed.
- `npx vitest run --no-file-parallelism src/components/law/PremisesPanel.test.tsx`: 8 passed.
- `npx vitest run --no-file-parallelism src/components/AgreementsPanel.test.tsx`: 19 passed (its fixture predates
  this round, has no `premises`, and the panel draws nothing for it).
- `npx tsc --noEmit`: clean.
- `python scripts/sources_check.py`: passes (107 rows; no name without a row).
- Neighbours, by name in the spine (`-k`): test_w1143_no_document, test_w499_the_plan_projects_only_the_work_a_round_closes,
  test_w1080, test_w1081, test_registers_a_named_source_has_a_row: 5 passed. test_w1751_ is not on this base.
  test_w499 was red first, by its README leg: the two new operations made the measured figures 670 operations and 630
  paths against the README's 668 and 629, so README.md's figures line was moved to the measure (see Files).

## Files
- Named by the brief and touched: agentic_core/api/agreements.py; components/law/PremisesPanel.tsx (+ test, fixture);
  the agreements panel (AgreementsPanel.tsx: one import, one render, the `premises` field on its type);
  docs/SOURCES.json (one row).
- Named by the brief and NOT touched, by the lane's rules: docs/COVERAGE_REGISTER.json (the row is above);
  integration_tests/test_mvp_spine.py (the guard is in its own file).
- Outside the brief: README.md, its one figures line (668 to 670 API operations, 629 to 630 distinct paths), which
  test_w499 holds to the measure; the cloud's parallel rounds move the same line, so at integration it is set to the
  measure of the merged tree (scripts/readme_figures.py), not to either branch's figure. agreements.py now imports `_sources_register` from agentic_core/api/assets.py,
  lazily, inside the function (assets.py imports agreements.py at load, so a top-level import would be circular);
  assets.py itself is unchanged by this round.

## Reviews
The brief asks for two reviews (legal first, ordinary second). They are not held in the lane; the cloud holds them at
integration. The lane's own read before committing: no term is inferred, no right is stated, every statement of the
statute is the register row's, which names what was read by heading only.
