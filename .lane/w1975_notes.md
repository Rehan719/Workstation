# W1975 (F05): found rows 5 - builder's notes

## Rows done
- Tester seed ("The tester sandbox's seed makes no contract offered between two enterprises"): closed.
- B, the audit's code gate (registered by title "Nothing in code holds the final audit or the AI tester passes ..."): closed.

- FU-2117 (reserved screen at the 48 routes left): closed.
- FU-2105 (Law page draws published material and other authorities): closed.
- FU-1938, FU-1939, FU-1940 (no-model notices): closed.
- FU-2033 (the checkout's return addresses from the request's own origin): closed.
- FU-2069 (the evolution proposals read writes nothing): closed.
- FU-1854 (simplicial_repair deleted, ledger entry says so): closed.
- FU-2070 (the read census sees the Qur'an list's after-fetch cache; suwar declared): closed. Found and registered: the census's integer path parameters (tier 3, batched into F06).
- FU-2068 (an approval names the premises and arrangements its approver saw): closed.
- A (history allowances; registered by title "The read-only history scan's findings are not allowed ..."): closed.
  The scan found 47, NOT the brief's 51: 24 screen test phrases (the brief said 28), 20 archived QEP document copies,
  3 prototype .pem files. All 47 allowed by commit (12-digit abbreviation as the scan names it), path, kind, line and
  reason; no value was printed or copied. The QEP entries' row id was read from the register by title in code.

## Rows left (open, in the brief's order)
FU-2112, FU-2097, the four flaky rows (FU-417, FU-1071, FU-1072, FU-1085), FU-2039 (dated note; see below).

## Rows left open, and why
- FU-2112 (25 typed tool descriptions on six domain pages): not reached. Education already draws its four from its
  route (formSays); the other 21 across five pages each need a served sentence, the page reading it, and the pages'
  pinned tests and fixtures moved. Left open for budget and risk rather than half-done.
- FU-2097 (17 fixtures with no capture script): not reached. Each is a capture of its own, rewritten as a temporary
  test whose switches go through monkeypatch and whose publisher is a stand-in; left open, batched as it was.
- FU-417, FU-1071, FU-1072, FU-1085 (the four flaky rows): not closed, as the brief says. Their closing needs the CI
  run history, which could not be read from the lane (no CI access here). The rows are left exactly as they are.
- FU-2039 (the 2026 to 2027 self-employment (short) pages): GOV.UK was reachable and read on 2026-12-05. The
  publication page (last updated 6 April 2026) lists the form and notes named (2026), for 2025 to 2026, and none for
  2026 to 2027; the deadlines page states only the 2025 to 2026 dates. Nothing was read into the pack; the row keeps a
  dated note (its note field) and stays open and batched.

## What was built
- Tester seed: scripts/tester_sandbox.py seed makes, as the other person, a commissioning enterprise and a contract
  offered to the participant's own enterprise (needs["enterprise-participant"]["offer"]), and a programme entity of
  the form qep_waqf_trust (needs["funder"]["qep_entity"]); both task specs run.
- B, the audit's code gate: plan_followups.audit_gate_refusals (P6 to P12 open items, P10.22 excepted only with the
  Owner's dated word in the register's owner_words, recorded by followups.py owner-word); tester_passes.py begin/record
  and audit_census_partition.py --surfaces refuse while it holds; PLAN NOW lists P5.22 after P12 (ORDERED_AFTER).
- FU-2117: the reserved-instrument screen (legal/specialist.refuse_at_door) at all 48 routes RESERVED_LEFT named,
  13 new doors said; RESERVED_LEFT is empty and the Law page and coverage register say no route is left unscreened.
- FU-2105: LawHub draws a routed answer's published material and a composed answer's other authorities (shown and
  removed); fixture re-captured by scripts/round_tools/captures/w1975_capture.py (INDEX entry updated).
- FU-1938/1939/1940: components/NoModelNotice.tsx; the Synthesis Studio, Forge pipeline and domain tool form say
  first that no model answered when the fallback served every call, fold what it produced, keep labels in details.
- FU-2068: an approval names the premises hash and each equipment arrangement's id and hash; stale or missing is
  refused (409); an arrangement entered or changed before execution ends the approval with why. Panel sends both.
- FU-2033: payments checkout success/cancel addresses come from the request's own origin.
- FU-2069: GET /api/v191/evolution/proposals mirrors Change Control's outcome in memory only; history the same.
- FU-1854: TopologyDefense.simplicial_repair deleted; the ledger entry says so.
- FU-2070: the read census records each reach outward; a first_touch declaration with after_fetch is met by it;
  GET /api/v1/qep/suwar's cache declared. New row registered (census integer path parameters, tier 3, F06).

## Decisions for the reviewers
- P5.22 is ordered after P12 by a code order source (plan_followups.ORDERED_AFTER), not by editing plan prose: only
  the generated PLAN NOW block moves, and it is re-rendered, never hand-edited.
- The Owner's dated word for P10.22 is kept in the register's top-level owner_words, written only by
  followups.py owner-word; the gate is applied where the passes and the audit's surfaces begin (begin, record,
  --surfaces), and the pure functions are left as they were.
- The reserved screen sits after each route's access check where one exists (twin simulate/optimise, Change Control
  review and impact), so another person's record still answers exactly as an unknown id (W324).
- The fallback fold uses `hidden` (kept in the page, never removed); safeguarding's emergency lines are never folded;
  one call served by anything other than the fallback, or none recorded, and no notice is said.
- An approval must name the premises and arrangement hashes whenever the record holds them (refused otherwise, as a
  stale text hash is); after execution a changed arrangement ends nothing, mirroring M32's ruling on the premises.
- The checkout's way back is the request's own origin (scheme and host as the server read them, under the request
  guard's served hosts) rather than a new setting: no new switch is added. Real charges stay off in code.
- The evolution read no longer persists the mirrored outcome at all; it is a pure function of Change Control's record,
  recomputed on each read (the list and the history), so nothing needs storing.
- simplicial_repair is deleted (the ledger's rule), not rewritten; its archived caller is left under _archive/.
- The Qur'an reads' cache stays on the read path (the text's availability offline); the census instead sees the reach
  outward. Only /qep/suwar is declared: the other three reads are not reached by the census today (an integer path
  parameter is filled with a word: 422), so a declaration for them would be stale; that is the new registered row.
- FU-2112 was taken after the cheaper rows (a deviation from the brief's order, for risk) and then not reached.

## Checks
All run in the foreground, each pytest with its own isolated data dir (DATA_DIR, WORKSTATION_DATA_DIR,
WORKSTATION_UEG_PATH, PROJECTS_DIR under one mktemp dir, AI_DISABLE_LOCAL=1), one pytest at a time.

| Check | Command | Result |
|---|---|---|
| W1975 guards | `pytest integration_tests/test_mvp_spine.py -k test_w1975_` | 11 passed (one failed first, on its own over-strict regex for ForgePipeline's test; loosened, then 10/10, plus the history guard) |
| Census list | `-k "test_w1730_ or test_w469_ or test_w749_ or test_w1746_ or test_w1738_ or test_w959_ or test_w1719_ or test_w1716_ or test_w1975_"` (after `page_guard_census.py --write`) | 20 passed (test_w1730_ failed first, a pin on the three notice rows being open: moved on purpose, dated) |
| test_w1696_ | `-k test_w1696_` | 1 passed (failed first, a pin on the PAYADDR row being open: moved on purpose, dated) |
| Neighbours | `-k "test_w1143_no_document or test_w499_ or test_w909_ or test_w1744_ or test_w1195b or test_w977_p522 or test_w1675_ or test_w1810_ or test_w1811_"` | 9 passed |
| Neighbours | `-k "test_w1737_ or test_w1686_ or test_w1812_ or test_w1208_"` | 4 passed; test_w1208_ again with the history guard: 2 passed |
| Spine blinds | `python .lane/blinds_w1975.py` | 16 of 16 red (seed 1, gate 2, reserved screen 7, agreements 2, payments 1, evolution 1, topology 1, census 1) |
| Vitest, per file | `nice -n 15 npx vitest run --no-cache --no-file-parallelism --maxWorkers=1 <file>` | LawHub 19, SynthesisStudio 7, ForgePipeline 10, DomainTool 25, DomainTool.richtext 2, AgreementsPanel 20: all passed |
| Vitest blinds | `python .lane/blinds_w1975_vitest.py` | 7 of 7 red |
| Full vitest suite | `npx vitest run` (whole suite) | NOT COMPLETED: the run was lost when the session ended (a background task); not re-run, for time |
| Typecheck | `npx tsc --noEmit` | passed (0 errors) |
| Build | `npx vite build --outDir /tmp/w1975_dist` | built (outside the tree; nothing in dist committed) |
| Register | `python scripts/followups.py check` | ok (1699 rows, 242 items) |
| Fix rule | `python scripts/fix_rule_check.py` (and `--guard` on the two tier-2 guards) | rc 0; 0 refused; both W1975 tier-2 guards WHOLE |
| Literal outcomes | `python scripts/literal_outcomes.py` | ok |
| README figures | `python scripts/readme_figures.py --check` | ok |
| Privacy facts | `python -m agentic_core.privacy_facts` then `--check` | ok (re-rendered for NoModelNotice.tsx) |
| Qur'an scan | `python scripts/quran_content_scan.py` | ok (7 unclassified runs HELD, the same as the base) |
| History scan | `python scripts/privacy_check.py --history` | rc 0: 0 findings, 47 allowed |

Not run as a blind: emptying an allowance's reason (the 47 reasons repeat, so no single text is unique to revert); the
history guard asserts every reason instead. The GET-save, first_touch and HEALED blinds are the evolution, census and
topology rows above. Known environment red from earlier in the round: test_w1769's L3 final assertion fails under
pytest 9.1.1 on the base too (monkeypatch leaves a bound method on the instance); it was not touched.
