# LANE-E W1817: a review that missed something is answered - a miss found later is recorded against the agent that reviewed, enters the method through its own door, and a miss repeated becomes a check put to a person; and the money discipline's ceiling is stated (P5.15 clauses 8 and 7)

Built in lane E (the Owner's local session) on branch `lane-e3`, after W1816 (41ecef22), last of round M22. Every
record, model and person is made up. No miss is recorded against a person. No past review is changed. No agent is
called a professional. No payment path is touched.

## Base and order
The brief wants this after W1759 and W1795, and before W1818 and W1827.
- W1759 and W1795 are on int-base 8d45e715.
- So are W1818 and W1827 (E-M41): the integration copy took them before this round was built. They are the Law and
  Education reviewers. A miss reads the checklist of the review's own discipline (care, law or education), so it
  serves them too.

## What it builds
1. THE MISS (agentic_core/api/_review_misses.py, new; review_cell.py's routes, an administrator's).
   - POST /api/v1/review/misses records a miss against a review record. It must be a reviewer agent's review.
   - Its tool, the tool's version, the agent, the model and the build are copied from that record. The request cannot
     send them: the model forbids other fields.
   - It names:
     - the checklist item it falls under, in the discipline's own words (the item must be one of the set's);
     - what was missed;
     - where it was found (a register row, an audit finding, or a person's report);
     - when it was found (on or before today);
     - the closed register row it rests on, where there is one.
   - A qualified person's signed review, or a rule's check, is refused in NO_PERSON's words, and nothing is written.
   - GET /api/v1/review/misses lists them, with each check a repeat asks.
   - The store is review_misses.json, in the retention register as the review records' store is.
2. BESIDE THE RATES.
   - GET /api/v1/review/calibration/{agent} gains `misses`: the count, each miss and a sentence. Its rates and the rest
     of its answer are unchanged.
   - The records listing gives each agent's review `agent_misses`, and the governance Review page says it beside the
     rates.
   - The review a miss is against is never written, as the guard checks byte for byte.
3. THE METHOD'S DOOR (agentic_core/api/method.py).
   - POST /api/v1/method/derive takes an optional `miss_id`. The candidate lesson then names the miss (`from_miss`).
   - It is refused when the miss names no register row, or a row other than the one given. The row must be closed, as
     /derive already requires.
   - No other door of the method reads a miss: the amendment door takes none.
4. A REPEAT ASKS A PERSON.
   - The second miss of the same kind (the same checklist item on the same tool) asks a person's check, in CHECK_SAID's
     words.
   - It is one item on the one list of what waits on a person (GET /api/v1/waiting, kind "check"), for an
     administrator.
   - Every later review of that tool by an agent carries `persons_check_asked`, written by the one record writer,
     _write_record.
   - The tool's review statement carries it too, and so does every answer of that tool, through review_said.
5. MONEY READINESS (review_options.MONEY_RUNGS). There are three rungs: virtual; on paper (P5.9); and a payment
   provider's test mode, which waits behind the real-money boundary (P4.6). Its reviews stop at the second rung.
   - It is said by the review cell's records listing (and the governance Review page) and by the method's own read
     (GET /api/v1/method).
   - The plan's P5.15 line is the cloud's to add (FABLE_DELIVERY_PROMPT.md is not edited in the lane).
   - Nothing here imports a payment module.

## Rows it would register and close (the cloud registers them in part 1 and closes them at integration, by title)
- (P5.15, low) "A miss found later is not recorded against the agent that reviewed, does not enter the method through
  its own door, and a repeated miss does not become a check put to a person (P5.15 clause 8)".
  - ACCEPT: the W1817 guard's L1 to L3 green, the page test green, and the blinds B1 to B3, B5 to B9 and V1 red.
  - Close note: W1817.
- (P5.15, low) "The money discipline's three rungs are not stated: nothing says its reviews stop at 'on paper' while a
  payment provider's test mode stays behind the real-money boundary (P5.15 clause 7)".
  - ACCEPT: L4 green, and B4 red.
  - The plan's P5.15 line is the cloud's to add.
  - Close note: W1817.

## Choices the brief left open, and how they are built
- Where a miss is kept: a store of its own (review_misses.json), so the record of reviews is never written by a miss.
  The agent, its model and its build are the record's, copied when the miss is made.
- What counts as "the same kind": the same checklist item on the same tool, by the item's own words. The check is
  asked at the second, as the brief says.
- Who is asked: an administrator, on the one list. With sign-in off, that is the one person using this machine, as
  for Change Control's decisions.
- Where the money rungs are said: the review cell's records listing (the governance Review page) and the method's own
  read. review_options holds the one sentence.
- The fixtures. Two existing fixtures carried answers whose fields W1817 changes:
  - the Review records listing gains money_readiness;
  - the one list's reads gains a line.
  Each field is re-read from its live route by a kept script (w1817_capture_money.py, w1817_capture_reads.py), and
  every other field is kept as captured. WaitingPanel.fixture.json's first capture script is not kept, since it gives
  a switch a value; this one gives none.

## The guard and the blinds
Guard: `integration_tests/test_lane_e_w1817.py::test_w1817_a_miss_is_recorded_against_the_reviewing_agent_and_a_repeat_asks_a_person`
(L1 to L4), with its own copy of the spine's `client` fixture, over a store of review records and a store of misses of
the test's own. The page's half is ReviewRecords.misses.test.tsx (2 cases), on a listing captured by
scripts/round_tools/captures/w1817_capture.py.
- First draft found WEAK (before any blind ran): its retention check looked for the store's name anywhere in the
  register, so an entry under another key would still have passed (blind B10). It now reads the entry by its store key
  and writer.

Blinds (`blinds_w1817.py` in the session's scratchpad): each plants one fault, runs the guard on a scratch store (or,
for V1, the page test), and restores every file's bytes. Every file's sha256 was checked equal afterwards, and the
guard was green once restored. The brief's four are B1, B2, B3 and B4. B0 and B5 to B10 and V1 are this round's own.

| Blind | What is planted | Guard |
|---|---|---|
| B0 | the review cell, the tier, the options, the method and the waiting list as on W1816's commit, no misses module (the base) | RED: no misses module |
| B1 | the past review edited when a miss is recorded (L1) | RED: a miss changed the review |
| B2 | the method entered by another door: the amendment takes a miss (L2) | RED |
| B3 | no waiting item on the repeat (L3) | RED: the list holds no check |
| B4 | the rung sentence dropped (L4) | RED |
| B5 | a miss recorded against a person's signed review (L1) | RED: recorded |
| B6 | a miss with no row let into the method (L2) | RED: refused for the wrong reason |
| B7 | the agent's next review of the tool not saying the check (L3) | RED |
| B8 | the tool's statement not saying the check (L3) | RED |
| B9 | a person's check asked only at the third miss (L3) | RED |
| B10 | the misses' store taken off the retention register (L4) | RED |
| V1 | the page does not say the agent's misses (vitest) | RED |

## Tests run (one at a time, each on a scratch store)
- The guard: 1 passed (red on the base, B0).
- The brief's neighbours and every reader of the review cell, the tier, the review options, the method, the waiting
  list, the Review page and the retention register, by node id in the suite's order (36), with the three lane guards
  of the round.
  - They include test_w1143_no_document, test_w499, test_w1759_, test_w921, test_w1795_, test_w689, test_w690,
    test_w1183, test_w1101, test_w1087, test_w909_fu399, test_w1716_ and test_w1719_.
  - 32 passed, 7 failed.
  - test_w499: README's figures, with W1817's two routes. `scripts/readme_figures.py --fix` gives 732 operations over
    684 paths. Rerun: passed.
  - test_w922 and test_w1087: the Review records fixture and the one list's fixture, each field re-read (above).
    Rerun: passed.
  - test_w1708: W1816's DomainTool props line, which this run caught. renderFirst went last there, past W1708's pin.
    It was moved between `claimable = true` and `emergencyFirst`, and the W1816 commit was amended before anything was
    pushed. Rerun with test_w1256: both passed.
  - test_w1795 and test_w1769 fail on a clean worktree at 8d45e715 too (base reds). test_w1795 is VSBCockpit.tsx's
    `seconds_spent`; test_w1769 is M18's two fixtures.
  - test_w1502: the main checkout's local UEG ledger, as in W1816's run.
- vitest, one file at a time: ReviewRecords.misses 2, ReviewRecords 6, WaitingPanel 6, DashboardNew 7 and
  GovernanceCenter 8 passed. `tsc --noEmit`: clean.
- The three new capture scripts: test_w1769's capture check finds nothing in them.

## Files
- Named by the brief and touched:
  - agentic_core/api/review_cell.py;
  - agentic_core/api/method.py (read, and its derive door);
  - agentic_core/api/waiting.py;
  - pages/governance/ReviewRecords.tsx, with a new test and fixture.
- Outside the list:
  - agentic_core/api/_review_misses.py (new);
  - agentic_core/api/_review_tier.py (the tool's statement);
  - agentic_core/api/review_options.py (MONEY_RUNGS);
  - docs/RETENTION_REGISTER.json (the store's entry);
  - README.md (the figures);
  - the two fixtures' fields, with their kept scripts and the INDEX's entries.
- Not edited, as the lane rules say: docs/FABLE_DELIVERY_PROMPT.md (P5.15's line is the cloud's).

## Reviews
Two: method and records first, then ordinary. They are not held in the lane; the cloud holds them at integration.

## Open question for the Owner (the brief's), as built
1. Money readiness reviews stop at "on paper", and the test-mode rung waits behind the real-money boundary.
   RECOMMENDED: yes, as built: it touches no payment path before the compliance review.
