# LANE-E W1760: a clinical handover, a care score or a safeguarding concern asked for in the words of a refine or a deliverable is sent to that tool's form on the Care page before anything is composed, by one screen reused at both doors, its over-reads labelled and measured; a score or a safeguarding ask is refused with the 999 line first (P5.13)

Built in lane E (the Owner's local session) on branch `lane-e3`, from origin/int-base 8d45e715 (which holds M18), first
of round M22. Made-up text only. AUTH_ENABLED, SELF_SERVE_SIGNUP, AI_ALLOW_EXTERNAL and REAL_MONEY_ENABLED are set nowhere.

## Base and order
The brief wants this after W1708, W1685, W1699, W1733, W1734, W1718, W1743 and W1744 (M18), and after W1752.
- All are on int-base 8d45e715.
- W1753 follows this round or is rebased on it: tell the coordinator this landed first.

## What it builds
1. ONE SCREEN (agentic_core/api/deliverables.py, CRLF kept).
   - `care_document_asked(text, opening, asking, recast)` sits beside care_plan_asked, with the same arguments. It
     returns (the tool, the folded words) or None, and None is not a clearance.
   - Its words are one table, CARE_DOCUMENT_WORDS1760: each name of a document, with the tool it sends to.
     - A handover: an SBAR or ISBAR; a clinical, nursing, patient, ward, bedside or medical handover; a handover of a
       patient or a resident.
     - A care score: NEWS2 or the national early warning score; a Waterlow, Braden or Norton score, scale or
       assessment; a MUST score or the malnutrition universal screening tool; the Glasgow coma scale or its score; a
       falls risk score.
     - A safeguarding concern's process: a safeguarding referral, concern, alert or disclosure; an adult or child
       protection referral; a referral to adult or children's social care; a report of abuse or neglect.
   - Each name carries its own head word, so a name the reader's adjuncts follow is another document's subject ("a
     patient handover policy", "a NEWS2 score report"). A bare handover, risk score, risk assessment or safeguarding is
     not in the table.
   - It reads with the care-plan screen's reader (_asked1685), with two readings of its own:
     - a refine's add whose document is followed by where it goes ("Add a NEWS2 score to this"), which W1708's add
       reads only before a joining word;
     - for a score alone, at both doors, a verb that computes one ("Can you work out a Waterlow score for my nan",
       "What is the NEWS2 score for a pulse of 95").
   - CARE_DOCUMENT_SCREEN says what it reads and what it does not.
2. BOTH DOORS.
   - _refuse_asks1685 calls the screen after care_plan_asked and before the teaching screen, at produce and
     regenerate. A stored deliverable's read (W1752's ask_now_refused) meets it too.
   - refine.py's _refuse_care1708 calls it after the care plan, over the instruction and the title.
   - Each refuses 409 before anything is composed or stored, with _care_document_refusal's sentence. It names the
     document, where the words were read, and the Care page's tab (its title in lib/toolRegistry.ts and its key in the
     address). It says what that tab's form does, read from care.py's own code (the risk door's catalogue, the
     safeguarding form's jurisdiction).
   - A score or a safeguarding ask opens with RISK_URGENT, the 999 line. A safeguarding ask also gives the children's
     route the safeguarding form gives (CHILDRENS_ROUTE). A handover ask carries no 999 line.
3. THE REFINE SAYS IT. REFINE_CARE_SCREEN's sentence that such an ask "is not read" is changed to say it is read and
   refused. A refine's answer gains a fourth check, ("W1760", ..., REFINE_CARE_DOCUMENT_READ), appended so the religious
   reading keeps its place. A version saved from a refine must carry it (_refine_kept1708).
4. THE PAGE. The Deliverables page put its own words ("Failed (HTTP 409):", "The refine was not done:") before the
   server's sentence. A refusal that opens with the 999 line now keeps that line first (urgentFirst, URGENT_FIRST,
   which the guard holds equal to care.RISK_URGENT). The Care page's tools are unchanged; their checks are where the
   person is sent.
5. THE OVER-READS (scripts/screen_phrasings.py, SCREEN 10). There are two tables: 38 phrasings at the deliverables
   (16 asks, 22 others) and 21 at a refine (11 asks, 10 others).
   - Twelve were tried while the screen was written (in-sample, the brief's three asks among them). The rest were
     written and labelled after the screen and before it was run on them, by its builder (held out, not blind).
   - The first run read 12 of the 14 held-out asks at the deliverables and none of the 14 others, and 9 of 9 asks at a
     refine and none of the 10 others.
   - It missed two: a verb that computes a score, and a scale's score (score is one of the reader's adjuncts). Both are
     read after one revision, so all are in-sample now. The driven list then reads all 38 and all 21 as labelled.
   - CARE_DOCUMENT_LIMITS holds three stated misses: a handover with no name the table holds, a safeguarding report,
     and a misspelt ask word.

## Rows it would close (the cloud closes at integration, by title)
- Closes (registered by W1708's part 2, P5.13): "Another of the Care tools' documents (a clinical handover, a NEWS2
  score, a safeguarding referral) asked for in the words of a refine or a deliverable is composed with none of that
  tool's checks".
  - ACCEPT (the brief's): an explicit ask in a refine's or a deliverable's words for a clinical handover, a NEWS2 or
    other care score, or a safeguarding concern's process is refused before anything is composed and sent to that
    tool's form on the Care page, by one screen reused at both doors, with labelled phrasings for its over-reads,
    driven both ways.
  - Held by the W1760 guard's L1 to L4 green, the page test green, and their blinds red.
  - Close note: W1760.

## Choices the brief left open, and how they are built
- The 999 line comes first on a score ask too, not only on a safeguarding ask, as pack 4's Care rule says for a risk
  answer.
- A score's computing verbs are read at both doors, since a score computed outside the risk door is what its chart and
  its owner's terms are kept for. "Calculate a risk score for the project" is not read: risk score is not in the table.
- The refine's fourth check is appended, not inserted, so what reads the religious reading at its place (said[2])
  reads as before.
- The page test has a fixture of its own (Deliverables.urgent.fixture.json), the routes' refusals captured by a kept
  script (scripts/round_tools/captures/w1760_capture.py, with its INDEX entry).
- Deliverables.fixture.json is recaptured by W989's script, because test_w1708 holds it to the routes' answers, which
  now carry four checks. That script now also writes W1708's refine_care_refused, which it did not before, and the
  version is saved with the refine's record as the page sends it.

## The guard and the blinds
Guard: `integration_tests/test_lane_e_w1760.py::test_w1760_a_care_document_asked_for_at_a_refine_or_a_deliverable_is_sent_to_its_care_form_before_anything_is_composed`
(L1 to L7), with its own copy of the spine's `client` fixture.
- It sets AI_DISABLE_LOCAL=1 and spies on the deliverables' composer (_generate) and the refine's (ai_text). Nothing
  may be called on a refused ask, and each ordinary phrasing must be composed at its door.
- The page's half is pages/Deliverables.urgent.test.tsx (3 cases).

Blinds (`blinds_w1760.py` in the session's scratchpad): each plants one fault, runs the guard on a scratch store (or,
for V1, the page test), and restores every file's bytes. Every file's sha256 was checked equal afterwards, and the
guard was green once restored. The brief's five are B1, B2, B3, B4 and B5. B0 and B6 to B10 and V1 are this round's own.
- B7 was GREEN on its first run, so the guard was WEAK there. A version saved with three checks is already refused by
  the name check, so the fourth check's own words were never held. The guard now saves one with four checks, named
  rightly and the fourth in other words, and B7 is red.

| Blind | What is planted | Guard |
|---|---|---|
| B0 | deliverables.py, refine.py and screen_phrasings.py as on int-base (the base) | RED: the SBAR refine composed (200) |
| B1 | the screen dropped from the refine (L1, L2) | RED: the SBAR refine composed |
| B2 | the screen dropped from produce and regenerate (L3) | RED: the safeguarding referral produced |
| B3 | the 999 line put after the refusal's opening (L3) | RED: the 999 line is not first |
| B4 | a bare handover added to the table (L4) | RED: job and replacement handovers read |
| B5 | a refuse phrasing's word removed: referral (L3, L4) | RED: the referral produced |
| B6 | a score's computing verbs dropped (L4) | RED: the Waterlow ask not read |
| B7 | a version from a refine saved without its fourth check's words held (L6) | RED (second run; GREEN on the first) |
| B8 | the refine's sentence says again that the ask is not read (L7) | RED |
| B9 | a score sent to the handover's tab (L2) | RED: the risk tab not named |
| B10 | the page's first line not the Care routes' 999 line (L7) | RED |
| V1 | the page puts its own words before the 999 line (vitest) | RED: 2 of 3 failed |

## Tests run (one at a time, each on a scratch store)
- The guard: 1 passed (red on the base, B0).
- The brief's neighbours and every reader of refine.py, the deliverables' routes and screens, screen_phrasings.py,
  Deliverables.tsx and the refine's checks, by node id in the suite's order (48), with the guard.
  - They include test_w1143_no_document, test_w499, test_w1685_, test_w1708_, test_w1733_, test_w1699_, test_w1743_,
    test_w1744_, test_w1769_, test_w1746_ and test_w909_fu399.
  - 46 passed, 3 failed.
  - test_w1708: W1760 broke it, and it now passes. Its two hand-built "reason in its own words" records dropped the
    fourth check, and now carry it on. It holds Deliverables.fixture.json to the routes' answers, and the fixture is
    recaptured. Both pins moved on purpose and are dated. Its pin on REFINE_CARE_SCREEN's "is not read" sentence moved
    too. Rerun: passed.
  - test_w1769: a red already on int-base. KeptQuestions.fixture.json and MyWeek.fixture.json (M18's) have no entry
    in the captures INDEX. It fails with the same message on a clean worktree at 8d45e715. Its capture-script check run
    on this round's two scripts finds nothing.
  - test_w1744: its L3 found a CEO blueprint composed by nothing in the run. Run alone on a fresh store it passes,
    both on 8d45e715 and on this branch, so it was the run's shared store (pack 4's rule).
- vitest, one file at a time: Deliverables.urgent.test.tsx 3 passed; Deliverables.refine 5, Deliverables 8 and
  Deliverables.richtext 1 passed, after the fixture's recapture. `tsc --noEmit`: clean.
- `python -m agentic_core.privacy_facts --check`: ok (no page or component file added; a test and a fixture are not
  page code).
- `python scripts/screen_phrasings.py`: the two W1760 tables 38/38 and 21/21 as labelled.

## Files
- Named by the brief and touched:
  - agentic_core/api/deliverables.py (CRLF kept);
  - agentic_core/api/refine.py;
  - scripts/screen_phrasings.py;
  - integration_tests/test_mvp_spine.py (test_w1708's pins, dated).
- Outside the list:
  - apps/workstation-superapp/src/pages/Deliverables.tsx (the 999 line kept first);
  - Deliverables.urgent.test.tsx with its fixture, and the fixture's capture script and INDEX entry;
  - Deliverables.fixture.json, recaptured, with scripts/round_tools/captures/w989_capture.py extended and its INDEX
    entry's writers.
- Read and not edited: agentic_core/api/care.py, care/hold.py, lib/toolRegistry.ts, pages/domains/CareHub.tsx,
  lib/api.ts. docs/LITERAL_OUTCOMES.json is unchanged: no new outcome word.

## Reviews
Two: Care safety first (a reviewer writes twenty asks of their own, ten clinical and ten ordinary with the same words,
and drives both doors), then ordinary (CRLF kept, the pins, the counts). They are not held in the lane; the cloud holds
them at integration.

## Open question for the Owner (the brief's), as built
1. A safeguarding ask at a deliverable or a refine is refused and sent to the safeguarding tool, with 999 and the
   children's route first, as the Care page does. RECOMMENDED: yes, as built.
