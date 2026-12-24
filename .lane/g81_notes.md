# G81 (QEP 3) - lane notes

Base: 864555ce (origin/int-base; includes G77). No push, no fetch, no network.

## Built, by row
- FU-2154: every decision at /decide, in decide() and in lessons.decide carries the fingerprint of the text shown; missing or another text's is refused and nothing is written; a learner is shown a text only where the approval's fingerprint is its text's.
- FU-2997: the scholar review panel lists the kept AI answers for a rostered scholar and sends a review with the fingerprint shown.
- FU-3004: a hadith collection with a reference and a surah by its name are flagged by screen_religious_content (so why_kept and between_post).
- FU-2936: a result the learner chose to keep, by their consent, and the circle teacher's one optional look (circle_extras/spot_checks.py).
- FU-2939: the entrant's practice recorder on the event row, and the prize recorded by the organiser as the named judges' decision.
- FU-2126: reviews and trouble spots offline, sealed, sent once under the same sign-in, each answer shown; H27's open answer kept a day; the uid and opt-in sealed with the record.
- FU-2926: SELF_DELETE_HOOKS "qep_learner".
- FU-2967: /api/v1/review-checklist, adult review accounts only.
- FU-2966: HoldMark in each held section; the preview walk reads and reports the marks.
New row: FU-3880 (surahs named as a person is; screen_subject not widened). No new hold was needed (H113 to H115 unused). Nothing released, un-held or approved.

## Departures and choices for the coordinator
1. FU-2154: approvals recorded before this round that carry no fingerprint are now WITHHELD (APPROVED_UNSEEN) until decided again. That is what the row asks; any such approval in a live store must be decided again.
2. FU-3004 asks both that a surah's name alone is flagged and that no person's name is. A surah named as a person is (Yusuf, Maryam, Ibrahim, ...) is flagged only with "surah", its article or its own number: FU-3880. A bare "Fatiha" (a given name) is not flagged; "Al-Fatiha" is. The spellings are this round's, read by no scholar.
3. FU-2926: the circle is one shared file, and its records hold days, not times. So the file keeps a random word per delete it has had, and when it began; no person and no time of day. An older build refuses a circle file holding the two new parts (its strict reader). An unreadable learner file at a replay stops the replay and holds, as the journal's other rows do.
4. FU-2936: what is kept is the findings only (verse, day, each finding), sealed (HMAC under the sign-in secret) to the account when scored; a new secret makes an unsent offer unkeepable, never a kept one unreadable. The teacher needs hold H21 open too, as well as the circle's.
5. FU-2939: the award is the organiser's record of the judges' decision; it is never compared with the marks. Recorded again, it replaces the earlier one (no history kept). Other entrants see only that one was recorded.
6. FU-2126: a queue made under another sign-in is refused in words and removed (G58's ruling "dropped", now said); signed out, it waits. A change sent whose answer was lost is not sent again and the learner is told to look.
7. FU-2967: everyone else gets 404. A child's sign-in is stopped earlier by child mode (403). The checklist is drawn in the review band, not on a page of its own.
8. FU-2966: marks are hidden elements. Sections behind a tab or a click are said "not marked as the page opened". HearYourself writes the mark out (it may import nothing of the app: test_w1775_). PREVIEW_CHECKLIST's H22 said "not built yet"; it now names /qep, and test_g57's example moved to H04.
9. scripts/ is read-only to this run's shell; scripts/demo_autopilot.py was edited with the file editor.

## Tests changed on purpose (each says so beside it)
- spine: the /decide decisions send the shown fingerprint (helper _shown_hash2154); test_w1776_, test_w852_ (the offline record's uid sealed; the kept uid after an unread whoami); test_w1778_ (the export's new part); test_w1814_ (began_at); test_w1719_ (recipe kept_id); test_w3101_review2_ (two erasure sweeps by the removed name).
- test_g58_ (QUEUED_KINDS, the replay's refusal in words, the hook set); test_g57_ (H04 instead of H22).
- OfflinePack.test.tsx (row keys).

## Not run here
- The rendered tests (vitest): node_modules is empty in this worktree. Written or changed: AIAnswersForReview.test.tsx, OfflinePack.test.tsx. Instead: the components type-checked with stub declarations, and lib/offlinePack.ts was compiled and driven in node on a stand-in IndexedDB, sign-in and network (11 checks: sealed, only own facts, signed out waits, each sent once with its answer, the network going keeps the untried, another sign-in refused in words, the open answer kept and lapsing after a day, forgotten when closed, another account reads nothing, two reconnects at once send once). THE LANE SHOULD RUN VITEST. SpotChecks, PracticeTake, the award form and ReviewChecklist have no rendered test of their own (source pins only: test_g81_the_pages_...).
- The whole spine: the lane runs it in quarters.

## Red on the base before this round
- test_g77_cleanup.py::test_fu3023_a_planted_outbound_call_from_a_drivers_child_is_refused_inside_the_box: "outcome: failed, the server stopped reading" instead of "called". Same failure on an untouched copy of 864555ce in this sandbox.
