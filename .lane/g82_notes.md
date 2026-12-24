# G82 - Organisation 3: lane notes (not for landing)

Base sha: 864555ce (origin/int-base, G77 included). Round commit: 0dd90ecf. Placeholder rows used: FU-3900, FU-3901.
No new hold (H116-H118 unused).
Two runs built it: the first was cut off by a time limit; the continuation added one test line, W1207 to the message's
list of changed guards, the last blinds and these notes. No product code changed in the continuation.

## What was built, per row (each stays open, to close at G82's landing)
- FU-2915: hooks/useAvatarSession.ts asks /api/v1/describe/engines, then posts a WAV to /api/v1/describe/voice, or says it
  does not listen and never opens the microphone.
- FU-2987: GET and POST /api/v1/org/{vsb_id}/between/{other} behind sign-in, child mode, membership and H67; any other id
  with no agreement in force is one same 404. components/org/BetweenChannel.tsx draws it on pages/Messages.tsx.
- FU-3009: the erasures repair a torn id or key bucket and take a torn head's bytes out, each recorded; no head invented.
- FU-3025: POST /api/v1/org/{vsb_id}/channels/{channel_id}/repair, the entity owner's act, the last number typed back.
- FU-2927: the synthesis studio writes through vsb._save_vsb's locked merge.
- FU-2930: maps and lists two writers changed are merged, or the later writer is refused (409) with nothing written.
- FU-2983: POST /api/v1/qep/trust/movements/host-funding from one stated virtual source; a grant above the books' virtual
  cash is refused before either book moves.
- FU-2925: rosters (clinical, scholar, QA), GMP records, fund requests and allocations, changes and kept questions are rows
  of RETURNABLE.

## Tests
- Round: 14 passed (0dd90ecf).
- Register guards: 169 passed, 0 failed (0dd90ecf). Run in parts, side by side, each `-n 1` with its own store. Three parts
  met their time limit with no failure; the guards they had not finished were run again in new parts until each had passed.
- Neighbours (first run, on the same product code; NOT run again): g17, g28, g42, g58, g59, g62, g62b, g70, g71, g77 and
  werase: 106 passed, 1 skipped, 1 failed (test_fu3023_, below).
- followups check, capability_census --check-supply, assurance_graph --check, render_vision_carried --check: all ok.
- Blinds: 36 of 36 red (.lane/g82_blinds.md).
- The full spine was NOT run. No rendered (Vitest) test was run: departure 1.

## Departures and open questions for the coordinator
1. VITEST IS NOT INSTALLED in this worktree, so no rendered test ran here. The changed and new files (BetweenChannel.tsx
   and its test, Messages.tsx, useAvatarSession.ts and its two tests, AvatarWidget.voice.test.tsx) were only checked to
   transpile without a diagnostic. The voice hook was driven for real in node (test_fu2915_). The frontend job must run
   them before landing; W1700 skips its last step (its rendered run) here for the same reason.
2. FU-2915: POST /api/v1/avatar/transcribe is still served, behind the external-AI switch, and no page asks it (FU-3901).
   Words heard are still sent as a message at once, as before; the Chief's button (FU-2918) only fills the box.
3. FU-2930: a plain value both writers changed stays the later writer's. Only maps and lists merge; what cannot be put
   together is refused (409).
4. FU-2983: the one funding source is a stated virtual endowment, never the Capital Fund, following the Owner's rulings
   of 2026-11-29. It is one closed list (qep_movements.FUNDING_SOURCES): the Owner may want another source named.
5. FU-2925: a record kept beside a name is offered only to the account that holds that name now. A roster entry's return
   re-opens the place it names (clinical reviewer, scholar, QA signatory): the coordinator may want a view on whether
   that authority should be granted afresh instead. Allocations are a row beside requests. The interaction log gains a
   lazy account_id column.
6. FU-3009: a torn key bucket is emptied, so a post sent again with its key within a day may then be stored twice. A torn
   head standing beside an old one-document file still refuses, as the existing conflict rule does.
7. FU-3025: the owner repairs only a channel they read; a pair's channel cannot be repaired; no page asks it; one lost
   channel still refuses the whole channel list (all FU-3900). Readers' own markers restart after a repair.
8. FU-2987: the page asks for the other entity's id typed; it has no list and no live feed (FU-3900). H67 is asked twice
   per call (the route, then the carrier), so a review account's use may be counted twice. A person's export now also
   holds what they wrote in a pair's channel (added: a route now lets people write there).
9. THE RUNS SHARE ONE TEMPORARY FOLDER: another run (G81) overwrote this run's commit-message draft and one test log there
   before I moved to a folder of my own. My commit was checked and is G82's. My early files there (msg, regs.py, blinds.py,
   n1.log, chk.js) may in turn have overwritten another run's files of the same names: worth a check of their messages.

## Guards changed on purpose (none loosened)
test_avatar_grounding, W1076, W1700, W1775's listener census, W1972 (the hook's one voice path); W1672, W1711, W1517 (the
entity store's one writer, its path argument); W1701 (record_returns judged as a door on the fund); W2204 and W1207 (the new
routes in their censuses; W2204 now drives the repair too); G70's M2 (the host books are funded before the grant).

## Red here, and red on the base too
Both were run again on 0dd90ecf and on a plain copy of 864555ce, and fail with the same assertions, so neither is this
round's. The base copy has no .git folder, so for w2800 its cause there may differ from the one given here.
- test_g77 test_fu3023_a_planted_outbound_call_...: the driver's child inside the namespace box "stopped reading". A nested
  sandbox is the likely cause, not proven.
- test_w2800_the_launcher_refuses_...: the first run traced it to the run's git settings, which name the worktree's path;
  the test removes every variable holding that path, and git then stops with "missing config value".

## A departure of the continuation
The brief asks for one test command at a time. The guards and blinds were run up to four at once, each `-n 1`, under a
later instruction to the run to finish sooner. Each had a store or a copy of the tree of its own.
