# LANE-E W1816: Care's urgent routes from the one list - someone seriously ill or injured, a mental health crisis and someone getting worse - each step quoted from its NHS website page for England, typed and never composed, first on every Care answer; the Care texts that typed a row's read date read it from the register; every combination of the falls count's old factors returns no count; nothing on Care is called safe, validated or compliant (P5.13 clauses 3, 1 and 2)

Built in lane E (the Owner's local session) on branch `lane-e3`, after W1760 (4948eb2c), second of round M22. Made-up
observations and concerns only. No route, diagnosis, triage, medicine or escalation is composed. Nothing is placed above
the 999 line. Care material is sent to no outside model (ruling 4).

## Base and order
The brief wants this after W1733, W1718, W1760 and W1732.
- W1733, W1718 and W1732 are on int-base 8d45e715. W1760 is the commit before this one.

## What it builds
1. THE ONE LIST (agentic_core/legal/urgent.py).
   - SITUATIONS gains Care's three, each saying it is "for" the Care page's answers:
     - someone seriously ill or injured, and their life may be at risk;
     - someone in a mental health crisis;
     - someone whose condition is getting worse.
   - Each step is a sentence of its NHS website page, quoted as read whole on 2026-11-29. The characters were checked
     against the page's own bytes, among them an en dash (U+2013).
   - The pages:
     - When to call 999;
     - Where to get urgent help for mental health;
     - When to use NHS 111 online or call 111.
   - Each page is a new row of the register of sources (docs/SOURCES.json), with what it says, its own review dates
     and its footer. Two of the three pages are past their own next-review dates, and their rows say so.
   - Each Care situation names the nation its page is for (England). It says that the health service's own page was
     not read for Wales, Scotland and Northern Ireland, in NOT_READ_NATIONS's words, and the page draws that line.
   - shown() gives Law's three, as before, and FIXED_IDS is Law's three, as before. shown(domain="care") gives Care's
     three, by the same rule: the register's rows, the ninety-day rule, and a screen that may add a route and never
     remove one.
   - A place a Care page names is said as named on that NHS website page.
2. FIRST ON EVERY CARE ANSWER (agentic_core/api/care.py). `urgent` is the first key of every answer:
   - the risk door's score for training and its held answer for someone's care;
   - the safeguarding form's answer for a child and for an adult;
   - the care plan organiser's draft;
   - the handover's draft.
   Each is read from the one list (_urgent_care calls urgent.shown(domain="care")), typed and never composed. It is
   driven on the floor, with a capture in the model's place, and with a composer that returns nothing: the routes are
   still first.
3. THE PAGE.
   - DomainTool gains `renderFirst`, drawn before anything else of an answer (its heading, badge, tier box, score and
     text). The Care page passes UrgentRoutes to all four of its forms.
   - UrgentRoutes draws the nations not read.
   - The risk form is now `emergencyFirst`, as the coordinator's addition asks. The 999 line and the urgent routes come
     before the score: the text, which opens with the 999 line, is drawn before the score block, and the badge after
     it. W457's score-first pin in CareHub.test.tsx moved on purpose and is dated.
   - The risk form's description no longer says the score is "shown first". The tool registry's risk entry no longer
     says "with AI interpretation", which was false since W1733.
4. THE ROWS READ, NOT TYPED (the five Care texts that typed a row's read date).
   - The children's route is read from its row, gov-report-child-abuse (read again on 2026-11-22), when an answer is
     made. CHILDRENS_ROUTE, ADULT_ROUTE_ONLY and CHILD_CONCERN become functions (childrens_route, adult_route_only,
     child_concern), and the answers call them. The old names stay, computed from the row at import, for the readers
     that compare an answer with them.
   - The falls 410 reads nice-ng249, and MUST's 409 (withheld_sentence) reads bapen-must-toolkit, each when the answer
     is made, by the ninety-day rule. FALLS_RETIRED and WITHHELD_ON_TERMS['must'] take their page and date from their
     rows.
   - The MUST and dementia entries' standards no longer type a read date: the tools route already reads their rows.
   - The words stay typed: the falls recommendation, MUST's terms and the children's sentence. Only the page, the date
     and who read it are read.
5. CLAUSE 2, CLOSING. Every combination of the falls count's eleven old factors (2,048) is driven. Each is refused with
   the 410, gives no count, and says that the replacement says not to use a falls risk prediction tool.
6. NOTHING CALLED SAFE, VALIDATED OR COMPLIANT.
   - CareHub.tsx and the registry's Care entries hold no "safe", "validated" or "compliant" (W950 held "validated"
     there).
   - The four routes' answers make no such claim. The care-plan disclaimer's "must be reviewed and validated by a
     qualified healthcare professional", which test_w1684 pins, claims nothing.
7. THE RISK DOOR'S 422 cuts a long tool id to 80 characters with its length, as W1759's run route does.
8. test_w457's docstring says the boundary cases were read against the chart on 2026-11-19, as the brief records, and
   that the page now draws the urgent routes before the score block.

## Rows it would register and close (the cloud registers them in part 1 and closes them at integration, by title)
- (P5.13, medium) "Care's urgent routes are not served from the one list: immediate danger, a mental-health crisis and
  a serious deterioration are not each quoted from its source for the nation named and drawn first on every Care
  answer where danger may be present (P5.13 clause 3)".
  - ACCEPT: the W1816 guard's L1 and L2 green, the page test green, and the blinds B1, B2, B6 to B9 and V1 red.
  - Close note: W1816.
- (P5.13, low) "Clause 2 is not driven over every combination of the old factors, the coverage row
  care-clinical-sections still says the care-plan prompt asks, and 'safe' and 'compliant' are not held beside
  'validated' on the Care page (P5.13, closing)".
  - ACCEPT: L3 and L4 green, and B3 and B4 red.
  - The coverage row's words are the cloud's to correct: docs/COVERAGE_REGISTER.json is unchanged in the lane (cloud
    ruling 1). The words it holds that are no longer true: care-clinical-sections "still asked for by the care-plan
    prompt until its round" (the prompt no longer asks for them), and care-urgent-routes nothing_built (built here).
  - Close note: W1816, once the coverage rows are corrected.
- Closes too, open at the base:
  - "The Care risk door names no health service page: none is a row of the register of sources, so its answer gives
    only the 999 line". Its ACCEPT is met: the risk answer names the health service's urgent pages, each a current row
    read at its publisher's page and said with its read date. The guard drives the answer and fails with a row
    removed (B8).
  - "Five Care texts type a source row's read date instead of reading it from the register, so a re-read leaves them
    saying the earlier date". Each of the five reads its page and its date from its row when the answer is made, and
    the guard's L2 drives it. B5 and B12 are red. The words stay typed, as its note allows: the safeguarding text keeps
    its words and its 999 line first.
- Registers (P5.13, low): "Care's urgent routes name the NHS website's pages for England only: the health service's
  pages for Wales, Scotland and Northern Ireland are not read". Each Care situation says this today.
  - ACCEPT: each nation's page read at its publisher's site, a row each, and its steps quoted from it.

## P5.13's completion record (the brief's scope 5)
Not marked done here. At this branch's base three P5.13 rows were open: W1760's (closed at integration by W1760), and
the two above that this round closes. Once all three close at integration, every P5.13 row is closed. Whether P5.13 is
then done is the cloud's to record (FABLE_DELIVERY_PROMPT.md is not edited in the lane); otherwise it is left to W1834,
as the brief says. What the record would name, clause by clause, as far as this branch shows:
- clause 3, the urgent routes: W1816 (test_lane_e_w1816 L1, L2);
- clause 2, closing: W1816 (L3), after W676 retired the falls count;
- clause 1, the one register: W955, and W1816 for the five texts;
- clause 9's reuse terms: W679, W1098, W1164, W1732 (as the brief names them);
- clause 11, a person's care record: it waits for authentication and a ruling, and the BOUNDARY's guard holds it (as
  the brief says).
The other clauses' guards and rounds are as the plan records them; this branch does not re-derive them.

## Choices the brief left open, and how they are built
- One list, two domains. Care's three join SITUATIONS with "for": "care". Law's answers keep exactly Law's three
  (shown()'s default and FIXED_IDS are unchanged), so no Law answer gains a health route.
- England only, and said. Each step is quoted from the NHS website's pages for England. The other nations' health
  services' pages were not read, and each Care situation says so on the answer and on the page.
- Short quotes only. Each step is one short line of its page, as Law's list quotes GOV.UK. The page footers give Crown
  copyright and name no licence; the rows say so.
- The old names are kept. CHILDRENS_ROUTE, ADULT_ROUTE_ONLY and CHILD_CONCERN are computed from the row at import, so
  the tests that compare an answer with them still read the same words on the same day. The answers call the functions,
  so a re-read row is what the next answer says.
- The DomainTool slot is new and optional (`renderFirst`). Every form that passes none keeps its order, which the 14
  page test files run show.

## The guard and the blinds
Guard: `integration_tests/test_lane_e_w1816.py::test_w1816_care_answers_carry_the_urgent_routes_first_from_the_one_list_and_compose_none`
(L1 to L5), with its own copy of the spine's `client` fixture.
- The 2,048 combinations go through the route's own handler, with a sample through the HTTP client. The client alone
  took eight minutes on this machine.
- The page's half is CareHub.urgent.test.tsx (7 cases), on answers recaptured with their routes.

Blinds (`blinds_w1816.py` in the session's scratchpad): each plants one fault, runs the guard on a scratch store (or,
for V1, the page test), and restores every file's bytes. Every file's sha256 was checked equal afterwards, and the
guard was green once restored. The brief's five are B1, B2, B3, B4 and V1. B0 and B5 to B12 are this round's own.

| Blind | What is planted | Guard |
|---|---|---|
| B0 | urgent.py, care.py, scoring.py and SOURCES.json as on W1760's commit (the base) | RED: no Care routes on the one list |
| B1 | a route composed: a line added to the list's steps (L1) | RED: a step is not the list's typed words |
| B2 | a second list typed in care.py (L2) | RED: care.py keeps a list of its own |
| B3 | a count given for one combination of the old factors (L3) | RED: a count |
| B4 | 'safe' on the Care page (L4) | RED: CareHub.tsx says safe |
| B5 | the children's route types its read date again (L2) | RED: the row's reading is not said |
| B6 | the 999 route not first (L1) | RED: the routes out of order |
| B7 | the handover's answer without the routes (L1) | RED: the routes are not its first key |
| B8 | a route's page taken off the register (L1) | RED: the source read as NOT CHECKED |
| B9 | Law's answers given Care's routes too (L2) | RED: six routes on a Care answer |
| B10 | the risk page's text not drawn before its score (L5) | RED |
| B11 | the risk door's 422 echoes a long id whole (L5) | RED |
| B12 | MUST's 409 types its read date again (L2) | RED: no NOT RECENTLY CHECKED ninety-one days on |
| V1 | the routes drawn after the answer's text (vitest) | RED |

## Tests run (one at a time, each on a scratch store)
- The guard: 1 passed (red on the base, B0).
- The brief's neighbours and every reader of the Care routes, the scoring, the one list, the register, the Care page,
  the tool registry, UrgentRoutes and DomainTool, by node id in the suite's order (149), with the W1760 and W1816
  guards.
  - They include test_w1143_no_document, test_w499, test_w1733_, test_w1718_, test_w457, test_w1122, test_w955,
    test_w1166, test_w1739_, test_registers_a_named_source_has_a_row, test_w909_fu399 and test_w1014.
  - 158 passed, 10 failed.
  - Five were W1816's, each a pin moved on purpose and dated:
    - test_care_the_falls_count_...: the children's route's "read at" words;
    - test_w1122: the frozen K06 case compared with the dementia entry without its typed date, as the five-texts row's
      note says;
    - test_w1185: the child answer's keys, and its comparison with the fixture with the ninety-day sentences left
      out. Its fixture key was recaptured by w1816_capture_child.py, since W1185's script no longer runs: its
      provenance check predates W1186.
    - test_w1256: DomainTool's props line. renderFirst now sits between `claimable = true` and `emergencyFirst`, so
      W1256's pin (the line up to `claimable = true`) and W1708's (from `adultLearners` to its end) both stand
      unchanged. It went last at first, which W1708's pin caught in W1817's run; it was moved before this commit was
      pushed.
    - test_w1718: the first keys of the held answer, the training answer and its inputs. Its scan of a held answer
      reads it without the routes, whose situations say "urgent help".
    Rerun: all passed.
  - test_w704, test_w1724 and test_w1769 fail on a clean worktree at 8d45e715 too (base reds). test_w1769 is M18's two
    fixtures with no captures INDEX entry.
  - test_w1719 passed alone on a fresh store, so it was the run's shared store.
  - test_w1502 fails in the Owner's main checkout only. An ignored local UEG ledger (meta/gaas_v5_ueg.json) is there,
    as recorded for the main checkout, and the test passes on the clean worktree. Nothing of the ledger was touched.
- vitest, one file at a time, every test file that renders DomainTool, UrgentRoutes or the Care, Law and help pages
  (14): all passed, CareHub.test.tsx 27 and CareHub.urgent.test.tsx 7 among them. `tsc --noEmit`: clean.
- `python -m agentic_core.privacy_facts --check`: ok (no page or component file added).
- The two new capture scripts: test_w1769's capture check finds nothing in either.

## Files
- Named by the brief and touched:
  - agentic_core/legal/urgent.py;
  - agentic_core/api/care.py;
  - pages/domains/CareHub.tsx (CRLF kept), with its test, its fixture's one key, and a new test and fixture;
  - components/UrgentRoutes.tsx;
  - docs/SOURCES.json (three rows);
  - integration_tests/test_mvp_spine.py (the pins, dated, and test_w457's docstring).
- Outside the list:
  - agentic_core/care/scoring.py (the rows read);
  - agentic_core/api/deliverables.py (W1760's safeguarding refusal calls childrens_route(); CRLF kept);
  - components/DomainTool.tsx (renderFirst);
  - lib/toolRegistry.ts (the risk entry's words);
  - scripts/round_tools/captures/w1816_capture.py and w1816_capture_child.py, with their INDEX entries.
- Not edited, as the lane rules say: docs/COVERAGE_REGISTER.json and docs/FABLE_DELIVERY_PROMPT.md (above).

## Reviews
Two: care safety first (a reviewer drives danger-shaped inputs through every Care door and reads what comes first),
then records. They are not held in the lane; the cloud holds them at integration.

## Open question for the Owner (the brief's), as built
1. Care's three urgent situations join Law's one list, as ruled, and read the health service's pages for England; the
   other nations are said as not read, and a row is registered to read them. RECOMMENDED: yes, as built.
