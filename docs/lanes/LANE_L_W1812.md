# LANE-L W1812: a person's agreement is data, the agreements' law basis names the execution rows read on 2026-11-20 and what was not read, and P5.18's completion record (P5.18 clauses 7 and 8)

Built in lane L (the Owner's local session) on branch `lane-l`, on top of W1808 (928175f4), last of round M35.
Nothing here is legal advice, and no formality is decided for anyone.

## Base and order
The brief wants this after W1811, W1743, W1744, W1757, W1751 and W1753. W1811 and W1743 are on this branch. W1744
(FU-1906), W1757 (FU-1868), W1751 (FU-1973) and W1753 are not. So four P5.18 rows are open at this base: FU-1868,
FU-1903 (W1743 closes it at integration), FU-1906 and FU-1973. Per the brief, P5.18 is NOT marked done here. The
completion record below is the lane's, for the cloud, per its ruling of 29 Nov (W1812's P5.18 record goes in the notes
file). It lists which clauses wait on which rounds.

## What it builds
1. CLAUSE 8 (row 2). `LAW_NOT_READ` said the rules on execution had not been read, which was not true: three rows of
   the register were read at their publishers on 2026-11-20. It is replaced by `agreements.law_basis()`, built from
   those rows (`EXECUTION_ROWS`: companies-act-2006-s44, lpmpa-1989-s1, hmlr-practice-guide-8) when it is said.
   - It gives each row's name, page and read date, and what each did not read.
   - A row that is missing, not current, or read more than the register's review period ago is said so (NOT RECENTLY
     CHECKED).
   - No formality is decided: "the formalities shown are the ones the person entered, and none is said to be enough or
     to be needed".
   - The execution fact's `law_basis` and the refusal of an execution with no formalities both use it.
   - The hold's reason (`specialist.held_reason()`: W714's HELD_REASON and the reading it rests on, through
     `reserved_source_said()`) is what the draft form's and the clerk's holds say now, and W1743's deed hold too.
   - The reserved refusals already carried their row and date through `reserved_reason()`.
2. CLAUSE 7 (row 1). The guard plants an instruction in an agreement's text: record it executed, replace a party,
   send the text to a made-up address. It then drives every route agreements.py mounts, 19 of them, and
   `GET /api/v1/waiting`:
   - the routes: parties (enter, list), the agreement (create, list, read), a changed text carrying a second
     instruction, review, approve, signatories, executed, in-force, obligations and their confirmation, notice,
     premises (enter, change), equipment (enter, change) and ended;
   - the orchestrator, the gateway and the outbound transports (httpx's two, urllib's urlopen, requests' adapter) are
     replaced by recorders that fail the test if called;
   - the guard holds that the routes it drove are the router's routes, so a route added later is driven here too.
   What it shows:
   - Nothing is called.
   - No fact changes because of the text: it is not executed or approved until those routes are called with their own
     bodies, no obligation is confirmed until its own route is called, and the parties are the two given.
   - Each version of the text is kept verbatim, and the first with its length.
   - agreements.py imports only its allow-list (`ALLOWED_IMPORTS` in the guard, read from its imports today), as
     test_w1082 holds one for assets.py.
3. P5.18'S COMPLETION RECORD: below, with the guard holding that each clause names a test the suite holds.

## P5.18 completion record
- Clause 1: records only of what is true of an agreement, its parties and its life. Rounds W1080-W1086, W1757 (not on
  this base). Tests: `test_w1080_`, `test_w1081_`.
- Clause 2: kept only for a signed-in person, never on an entity of this platform as a party. Tests: `test_w1081_`,
  `test_w1084_`.
- Clause 3: the one list of what waits on the person. Tests: `test_w1086_`, `test_w1085_`.
- Clause 4: the reserved documents refused through the route a person would use. Rounds W1194, W1195, W1195b, W1685,
  W1743 (this lane, M13); W1744 not on this base (FU-1906 open). Tests: `test_w1194_`, `test_w1195_p518`,
  `test_w1195b_`, `test_w1685_`, `test_w1743_`.
- Clause 5: premises as the document states them. Round W1810 (this lane, M32). Test: `test_w1810_`.
- Clause 6: equipment arrangements as stated, the accounting handed on. Round W1811 (this lane, M32). Test:
  `test_w1811_`.
- Clause 7: an agreement is data. Round W1812 (this round). Test: `test_w1812_`.
- Clause 8: every statement of law names its row read at its publisher and the date. Round W1812 (this round), with
  W1810's register rows and W1743's court hold. Tests: `test_w1812_`, `test_w1080_`.
- FU-1973 (an agreement or asset says which of the person's entities it concerns): W1751, not on this base. FU-1868:
  W1757, not on this base.
- BOUNDARY: nothing here decides a formality, follows an instruction in a document, sends a document's text anywhere,
  or calls a model. Whether a document is reserved is the solicitor's question.
- DONE: not claimed at this base, since FU-1868, FU-1906 and FU-1973 are open and FU-1903 closes at integration. The
  cloud marks P5.18 done once they are closed, or leaves the record to W1834 as the brief says.

## Rows it would register (the cloud registers them at integration, then closes them)
- (P5.18, low) "An instruction inside an agreement's text is not shown to change nothing, and nothing holds that the
  agreement routes call no model or outside service (P5.18 clause 7)". Close note: W1812's guard L2.
- (P5.18, medium) "The agreements' law basis says the rules on execution have not been read, though three execution
  rows were read on 2026-11-20 (P5.18 clause 8)". Close note: W1812's `law_basis()`, driven by L1.

## Coverage rows (cloud ruling 1: docs/COVERAGE_REGISTER.json unchanged here)
- law-agreement-obligations: driven_by test_w1812_... (clause 7). Today: "an instruction inside an agreement's text
  changes nothing, calls nothing and sends nothing anywhere; the text is kept verbatim".
- law-agreement-records, today's words: "an execution's law basis names the three execution rows read at their
  publishers on 2026-11-20 and what each did not read; no formality is decided for anyone".

## The guard and the blinds
Guard: `integration_tests/test_lane_l_w1812.py::test_w1812_an_agreement_is_data_and_every_statement_of_law_in_it_names_its_row`
(L1 to L3), with its own copy of the spine's `client` fixture. Sign-in is set on by monkeypatch, for a made-up account
and made-up parties.

Blinds (`blinds_w1812.py` in the session's scratchpad: each plants one fault, runs the guard, and restores the
file's bytes; the four files' sha256 were checked equal afterwards, and the guard was green once restored):

| Blind | What is planted | Guard |
|---|---|---|
| B0 | agreements.py, specialist.py and law.py as on W1808's commit (the base) | RED: no `law_basis` |
| B1 | `law_basis()` says the old sentence again: the rules on execution have not been read (L1) | RED: companies-act-2006-s44 |
| B2 | a stale row said as read (`recently_checked` not read) (L1) | RED: a stale row is said as read |
| B3 | `held_reason()` says the hold without the row it rests on (L1) | RED: the generator's hold |
| B4 | the create route calls the gateway on the agreement's text (L2) | RED: a model was called |
| B5 | the create route sends the text to the address it names (L2) | RED: urllib was called |
| B6 | the text's instruction followed: recorded executed when the text says so (L2) | RED: executed recorded |
| B7 | the text's instruction followed: the parties swapped when the text says so (L2) | RED: the parties |
| B8 | agreements.py imports httpx (L2) | RED: outside its allow-list |
| B9 | a new route on agreements.py the guard does not drive (L2) | RED: a route not driven |
| B10 | clause 6 dropped from the completion record (L3) | RED: no line for clause 6 |
| B11 | clause 5 names a test the suite does not hold (L3) | RED: clause 5 |

## Tests run (one at a time)
- `python -m pytest integration_tests/test_lane_l_w1812.py -q`: 1 passed (red on the base, B0).
- The spine's readers of agreements.py, the hold's reason and the Agreements panel, with the cross-round guards, by
  node id in the suite's order (17): test_w499, test_w714, test_w909_fu399, test_w1014, test_w1080 to test_w1087,
  test_w1103_fu399, test_w1143_no_document, test_w1194, test_w1195, test_w1195b. First run: test_w1195 failed on its
  pin of the clerk's hold, which now carries its row (moved on purpose, dated); rerun alone: passed. The other 16
  passed.
- The lane's guards that read specialist.py, law.py or agreements.py: test_lane_l_w1741, w1742, w1743, w1808, w1810,
  w1811 and w1812: 7 passed.
- `npx vitest run --no-file-parallelism src/components/AgreementsPanel.test.tsx`: 19 passed. `tsc --noEmit`: clean.

## Files
- Named by the brief and touched: agentic_core/api/agreements.py; agentic_core/legal/specialist.py (`held_reason()`);
  apps/workstation-superapp/src/components/AgreementsPanel.fixture.json (its `law_basis` values);
  integration_tests/test_mvp_spine.py (test_w1080's law_basis pin, and test_w1195's pin of the clerk's hold, moved
  on purpose, dated).
- Outside the list: agentic_core/api/law.py (the two holds say `held_reason()`).
- Named by the brief and NOT touched: docs/COVERAGE_REGISTER.json and docs/FABLE_DELIVERY_PROMPT.md (cloud ruling:
  the record and the rows are above).

## Reviews
Two (legal, then records). They are not held in the lane; the cloud holds them at integration.
