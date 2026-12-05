# Round W2100 (merged round A01: W2100 then W2101) — builder's notes

## What was built

### W2100 (P8.1): a support ticket has states, a scope and a way back; support says no team stands behind it
- `agentic_core/support/tickets.py`
  - `state` is one of `STATES` (open, answered, awaiting_confirmation, confirmed_resolved, confirmed_unresolved,
    reopened, escalated, closed_unconfirmed). Each move is kept in `history` as `{state, at, by}`.
  - `transition(ticket_id, to, by, expect)` is the one door for every move. It runs under `store_lock` and does a
    compare-and-set on the state the caller read: a stale caller gets `StaleTransition` naming the current state, and a
    move the current state does not allow gets `RefusedTransition`.
  - `record_answer`, `confirm` and the new `reopen` all go through `transition()`.
  - `transition()` refuses to enter a confirmation state unless it is handed confirm()'s own writer
    (`_write_confirmation`). So `confirm()` is still the only path that writes a verdict.
  - `closed_unconfirmed` is never written by a timer. The read path (`state_of`) reads an answered ticket that nobody
    confirmed for `close_days()` as closed. The next move records that close in the history, marked derived.
  - A row written before W2100 is read as derived from its answer and confirmation. It gets its derived history at its
    next move. There is no migration script and no old row is rewritten.
  - `rate()` keeps its meaning and gains `by_state` (plus `by_state_basis`). `closed_unconfirmed` is on neither side of
    the rate.
  - New fields: `owner_id` (the same value as `user_id`, which the eraser keys on), `vsb_id` and `messages`.
- `agentic_core/config.py` (CRLF kept): new setting `support_unconfirmed_close_days`, read from
  `SUPPORT_UNCONFIRMED_CLOSE_DAYS`, 30 by default. A bad value reads 30 and never stops the boot.
- `agentic_core/api/support.py`
  - `SUPPORT_STAFFING = "none"`. `NO_SUPPORT_TEAM` / `_ESCALATION` = "This is recorded for the platform's operator to
    read. There is no support team: nobody is notified."
  - `/ask` takes an optional `vsb_id`, checked through `entity_for_caller`. Another person's or an unknown id gets the
    same 404 `VSB {id} not found.` before anything is written. The answer now carries `state`, `state_words`, `vsb_id`,
    `staffing` and `staffing_sentence`.
  - `/confirm` takes an optional `expect` (409 with the current state when stale). Its answer keys are unchanged
    (test_w1698 pins them).
  - New `GET /api/v1/support/tickets`: the caller's own tickets, newest first, at most 50 ("N more not shown"); writes
    nothing. Each move's actor is shown as "you", "the platform" or "an administrator", never by another account's name.
  - New `POST /api/v1/support/reopen {ticket_id, words, expect?}`: the caller's own ticket only. With sign-in on,
    another person's id answers 404 byte for byte as an unknown id.
- `agentic_core/api/waiting.py`: one condition changed. A ticket waits on its asker only while
  `state_of(t) in WAITING_ON_ASKER`.
- `Support.tsx`
  - The staffing sentence appears under the ask box and beside every escalated ticket.
  - New "Your tickets" section: state words, dates in UTC, the provenance line, the history, the reopening words, and a
    reopen box per ticket.
  - Every refusal is said with the server's reason. Tailwind palette names only (docs/DESIGN_TOKENS.json is absent at
    this base).
  - `Support.test.tsx` gained 6 rendered tests.
  - `Support.fixture.json` gained the keys `tickets`, `tickets_none`, `reopen`, `reopen_refused` and `ask_escalated`,
    captured by the new `scripts/round_tools/captures/w2100_capture.py` (listed in captures/INDEX.json). W995's keys are
    left as captured.

### W2101 (P8.2): one stop with no approval, OBSERVE by default, a raise only through Change Control, and a fence
- New package `agentic_core/ops/`.
  - `mode.py`
    - Modes, lowest first: `MODES = ("OFF", "OBSERVE", "PROPOSE", "ACT_LOW")`.
    - `read_mode()` reads `organism_suspension.json` (scopes `ats` and `loop`; `loop` unused) strictly: no record, or no
      `ats` scope yet, reads OBSERVE; an unreadable record or an unknown mode reads OFF with the reason.
    - `stop()` writes OFF with who, when and why. It never reads Change Control, and it never writes over an unreadable
      record (that record already reads OFF, and the stop says so).
    - `log_stop()` appends to the UEG and reports a failed append without undoing the stop.
    - `require()` / `Suspended`, and `run_guarded()` (the test double of an ATS action).
    - `check_submission()` and `apply_change()`: the one applier Change Control calls. It re-checks the change type,
      title and value, the submitter, the Board's ratification and the latest stop.
  - `fence.py`: an ast walk with `FENCED` and `breaches(root)`.
  - `__main__.py`: `python -m agentic_core.ops stop [--reason]` and `status`. Each prints the record's absolute POSIX
    path.
- `agentic_core/api/ops.py`, mounted in `app_mvp.py` with `require_admin`.
  - `POST /api/v1/ops/ats/stop`: its body model is strict (`reason` only), so a body naming a mode gets 422. The stop is
    never held.
  - `GET /api/v1/ops/ats/mode`: hold H39 (423 with sign-in on unless `holds.is_open("H39", …)`).
- `agentic_core/api/change_control.py`
  - At submit: a change carrying `config_change {"section":"ops","key":"ats_mode","value":X}` must be of type
    `security_change` and titled "ATS mode → X". An ATS principal ("ats" or "ats:…") gets 403. A title "ATS mode →"
    with no payload gets 422. Any other key in an `ops` section is refused as before (unknown section, 422).
  - `sets_governed_lever` counts the mode, so implementing it is admin-only and needs a health check.
  - `awaiting_board_ratification` holds an ATS-mode change for the Board whatever approved it.
  - `implement_change` applies the change through `ops.mode.apply_change`.
- Both Reconfigulators' docstrings gained the brief's paragraph. The genetic one also says, truthfully, that its
  `test_patch` passes every patch and that nothing imports it.
- Docs:
  - `docs/NATIVE_PRIMITIVE_DEFECT_LEDGER.md`: one row on the interceptor's call, for the Owner. No behaviour change.
  - `docs/HOLDS_REGISTER.json`: row H39.
  - `docs/RETENTION_REGISTER.json`: a new entry for `organism_suspension.json` ("no person's data"). The
    `support_tickets.json` entry gained a `holds` text naming the states, history and messages, plus the fields
    `$[*].messages[*].words` and `$[*].owner_id`.
  - `docs/AUDIT_SLICES.json`: `agentic_core.api.ops` is in the support slice.
  - `README.md` figures re-rendered by its script (818/755 → 822/759: four new operations).
  - `docs/PAGE_GUARD_CENSUS.json` re-written by its script.

### Follow-up rows (scripts/followups.py, found by title, ids read back)
- One row registered and closed per brief: P8.1, closed by W2100 and naming test_w2100; P8.2, closed by W2101 and naming
  test_w2101. Both closed as built. `followups.py check` passes.
- The P8.2 row's `--files` names only tracked files. followups.py refuses untracked paths, and this lane must not
  `git add`. The new files are named in the row's why and close note instead.

### Guards (appended to integration_tests/test_mvp_spine.py)
- `test_w2100_a_ticket_has_states_and_a_way_back_and_support_says_no_team_stands_behind_it`: L1–L7 as in the brief,
  plus:
  - an administrator's confirmation is shown to the asker as "an administrator", never by name;
  - an administrator cannot reopen another person's ticket on this route;
  - a legacy row (confirmed True, no state) reads `confirmed_resolved` and keeps its derived history through a reopen;
  - a confirm and a reopen racing on the same expected state: one lands, the other is refused.
- `test_w2101_ats_stops_without_approval_starts_only_through_change_control_and_never_reaches_the_simulated_repair`:
  L1–L6 as in the brief, plus:
  - the real `python -m agentic_core.ops stop` in a child process on its own data folder;
  - a UEG append failure is reported and the stop stands;
  - a replay of the implement is refused;
  - a change decided before a stop is refused at implement;
  - with sign-in on: a person's stop gets 403, the administrator's mode read gets 423 until the hold opens, and the
    administrator's stop is stamped with their account.

### Pins moved on purpose (dated comments "moved on purpose 2026-12-05: W2100/W2101 …")
- test_w1950: H01–H39, and the ops.py 423 gate is allowed.
- test_w1698 and test_w1701: `/api/v1/support/tickets` is added to the support GET census, so it is swept as the
  second person.
- test_w1705: `agentic_core/ops/mode.py` is a UEG writer.
- test_w1711: `agentic_core/api/ops.py` is in the `request_owner_id` census.

## Decisions for the reviewers
1. **History counts moves after opening.** "History 3 entries" in L1 means answered, confirmed_unresolved, reopened. A
   new ticket is born `open` with an empty history (its `created_at` records the birth).
2. **awaiting_confirmation is in the vocabulary but written by nothing yet.** The brief names it and no flow in this
   round writes it (the answer moves open → answered). `_FROM` admits answered → awaiting_confirmation, and the waiting
   list and the close treat it like answered.
3. **closed_unconfirmed is computed on read, never written.** GET /tickets and /sla write nothing. The close is recorded
   in the history (`derived: True`, `at` = the end of the period) at the ticket's next move. Only answered and
   awaiting_confirmation close. A reopened or escalated ticket waits on the platform's operator, not the asker, so it
   does not close.
4. **A confirmation is admitted from any state, as before W2100.** That includes a re-confirmation, with the earlier one
   kept in the history. The route's `expect` is optional, so callers written before this round keep working. Reopen is
   admitted from every state but `open`.
5. **List and reopen are strictly the caller's own, administrators included.** P8.1 says the administrator's view
   belongs to P8.7's incident views. Confirm keeps W1698's rule (the asker or an administrator).
6. **With sign-in off, every ticket is the one person's** ("single-user, as today"). The listing says so in
   `listed_basis`.
7. **The store is still read whole on each list.** It is one JSON list, as before. The answer is bounded (50 tickets,
   20 moves and 10 messages per ticket, each with its "not shown" count).
8. **The confirm answer's key set is unchanged** (no `state` added) to keep test_w1698's "with sign-in off every answer,
   key set and record is as before".
9. **The staffing sentence is read from the server.** The page shows `staffing_sentence` and holds a copy only for when
   the list cannot be read. The guard holds that copy equal to the server's sentence.
10. **The ATS mode rides config_change.** The mode is carried as `config_change {"section":"ops","key":"ats_mode",
    "value":X}` (the levers' pattern) and is never passed to the reconfiguration engine. The record keeps the payload,
    and the applier is one function in ops/mode.py.
11. **Every ATS-mode change waits for the Board**, the Owner's own acknowledged override included. This follows ATS Q5
    ("resume needs a Board-ratified change") and the P8.2 clause "HIGH: Board ratification". The applier re-checks the
    ratification itself.
12. **A stop beats an older decision.** apply_change refuses a change whose latest decision (review or ratification) is
    not later than the latest stop. A stop in the same second as the decision counts as after it (fail closed), because
    change records keep seconds. To resume after a stop, file a new change. The guard waits 1.1 s between its stop and
    the decision it files.
13. **A stop never writes over an unreadable record.** That record already reads OFF, and the stop keeps it byte for
    byte for the Owner (W472's rule). To recover, the Owner repairs or moves the file on the machine.
14. **H39 holds the mode read only.** With sign-in on, the read opens for review accounts only, the Owner's plain
    administrator included in the hold, as every gate in the register does. The stop is never held. The Owner can always
    run `python -m agentic_core.ops status` on the machine.
15. **Who counts as an ATS principal:** "ats", or a name starting "ats:" or "ops:ats". These are refused only for
    changes to the mode, so W2110's runner can still file proposals in PROPOSE.
16. **The suspension record is created with `loop: {}`** (unused), as the brief says for landing before N04 (W2007).
17. **The fence's list lives in the product** (agentic_core/ops/fence.py `FENCED`) rather than the test, so the blind
    can remove an entry. The walk finds:
    - absolute and relative imports;
    - `import_module` / `__import__` by name;
    - attribute chains through a fenced module;
    - the names Reconfigulator, ConstitutionalReconfigulator and Regulator.
18. **The ops slice:** `agentic_core.api.ops` is in the "support" audit slice (P8 is technical support).
19. **The brief's line numbers re-derived on this base:** tickets.py 40–55 / 95–114 / 160–168, support.py :39 and
    _ESCALATION, waiting.py :465–480, and both Reconfigulators all matched the brief's reading. H39 was the next free
    hold id.
20. **Frontend install needed two environment settings** (not committed): `NODE_EXTRA_CA_CERTS` pointing at the system
    CA bundle, because of this sandbox's TLS proxy, and `ONNXRUNTIME_NODE_INSTALL_CUDA=skip`, because onnxruntime-node's
    GPU binary download 404s. The vite build's `dist/` was deleted afterwards: its catch-all route turns test_w1719 red.

## Checks

| command | result |
|---|---|
| `pytest -k test_w2100_` (isolated data dir) | 1 passed |
| `pytest -k test_w2101_` | 1 passed |
| neighbours, one run: w2100, w2101, w541, w542, w1698, w1091, w1744, w1752, w1716, w1717, w1737, w506_p27 (engages its own defence), w882, w752, w438, w1950, w1143_no_document, w499, w909, w995, w1701, w1705, w1711, w1738, w1771, w611_p221, w970, w977, w1719, w1763 | 33 passed |
| full spine in 9 contiguous chunks (all 1574 tests) | all pass except 5 that also fail on an untouched copy of the base: test_career_generate, test_twin_model_generate, test_intelligence_solve, test_w889_a_run_says_what_the_gateway_rate_limiter_cost_it, test_w1769_ (the monkeypatch-seam leg under pytest 9.1.1). The first four come from this environment's external AI key. Every red found on the way (w1698, w1701, w1705, w1711, w1716, w970, w977, w995, w542, w499, w611, w1738, w1771) was fixed and re-run green. |
| `python .lane/blinds_w2100.py` (10 Python blinds, both briefs) | 10 × BLIND(red), vacuous + bad 0; each red at its intended leg |
| `python .lane/blinds_w2100_vitest.py` (5 vitest blinds) | 5 × BLIND(red), bad 0 |
| `npm ci` (apps/workstation-superapp) | ok (with the two environment settings in Decision 20) |
| `npx vitest run src/pages/support/Support.test.tsx --no-cache --no-file-parallelism` | 12 passed |
| `npx vitest run src/pages/support/Support.richtext.test.tsx --no-cache --no-file-parallelism` | 1 passed |
| `npx vitest run --no-cache` (whole frontend suite, once) | 260 files, 1350 tests passed |
| `npx tsc --noEmit` | ok |
| `npx vite build` | built (dist/ removed afterwards) |
| `python scripts/followups.py check` | ok (1686 rows, 242 plan items) |
| `python scripts/literal_outcomes.py` | ok (822 handlers) |
| `python scripts/readme_figures.py --check` | ok (after `--fix`: 822 / 759) |
| `python scripts/privacy_facts.py --check` | not present at this base |
| `python scripts/quran_content_scan.py` | ok |
| `python scripts/page_guard_census.py --check` | ok (after `--write`) |
| `python scripts/auth_perimeter.py` | 0 undecided routes |

## Left undone
- Nothing in either brief's scope. Out of scope and left for the rounds named:
  - the interceptor's behaviour (the Owner's decision; a ledger row records it);
  - W2104's operator inbox, which replaces the interim sentence;
  - W2007's readers of the `loop` scope;
  - W2110's runner, which will call `require()`.
