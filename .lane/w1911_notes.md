# W1911 — Quran search and companion (P6.6 cl 1-2): builder's notes

## Status (2026-12-05)
- Clause 1, the non-AI search: DONE. Guard green, blinds red, row closed by W1911.
- Clause 2, the companion: DONE (backend in the same module, page component, vitest). Row closed by W1911.
- Clause 3, spoken navigation: DONE as a capability-checked, commands-only control. "open surah N" and "search ..."
  act. "next ayah" and "play" are parsed, but the studio has no handler for them yet, so they say "this command does
  nothing on this page" (see Decisions).
- Clause 4, the holds: H40 and H41 added. There is one mount line in religious_domain/api.py and one import plus one
  mount line in QEPStudio.tsx.

## What was built
- `agentic_core/religious_domain/sourced_search.py` (new; one router, mounted by one line in religious_domain/api.py):
  - POST /api/v1/qep/sourced-search: an English query is a string match over the named 1930 rendering (en.pickthall)
    as fetched. An Arabic-script query the learner typed is matched over the fetched Arabic (quran-uthmani), with
    both sides read through W483's `_skeleton`. The search reads only the platform's cache of the source
    (`api._QURAN_CACHE`, bounded) and fetches nothing, and it says so (`covers`).
  - Each result carries a passage id (W1725), the source's own text at that id with W483's Basmala separation as the
    surah route shows it, the edition's credit (`api._credit`) and its register-row ids. Results come in (surah,
    ayah) order, at most MOST_RESULTS, with `matched`/`shown`. There is no score, summary or paraphrase, and no model.
  - A ruling question (W1957's `is_ruling` over its `ruling_text`: one detector) returns no passages. It answers
    "This needs a scholar" and says where Ask a Scholar is: H14 or H22, whichever is built, named. Today neither is,
    so it says "Ask a Scholar is not built yet" and sends nothing.
  - GET/POST /api/v1/qep/quran-companion: the companion's fixed sentences, its fixed APPEARANCE, and links to
    approved material, each marked open or held by its own hold's check (H37 tracks, H35 lessons/explanations, H23
    study companion, H40 search). A typed or spoken ruling question gets the same refusal and route. Any other
    question gets COMPANION_POINTS. Nothing is echoed or kept.
  - Holds: H40 (search) and H41 (companion + spoken navigation). They answer 423 with their sentence to every
    account they don't open for (sign-in off included), and 403 to a child's account (adults only, as W1957).
- `components/QuranCompanion.tsx` (new): AvatarFace drawn only with `CALM` constants, the links, the ask box, the
  search box, results drawn as served (with ArabicLabel before the Arabic), and the voice-command control.
- `lib/onDeviceSpeech.ts` (new):
  - `engineCheck()` uses an engine only when a host registered it, it reports `onDevice === true`, and its kind is
    not `browser`. Otherwise the control is disabled and says "voice commands need an on-device speech engine,
    none is available here". The file never touches the browser's engine.
  - `mayListen()` refuses while lib/listening says a recording, a take or a score is on the page, and while any
    `<audio>` plays. The component also stops on either.
  - `parseCommand()` reads a fixed English list only. Arabic is refused, and nothing heard goes into a field.
  - Nothing is voiced.
- Tests:
  - `test_w1911_search_returns_only_verbatim_sourced_passages_and_the_companion_points_and_refuses` (L1-L5,
    server side).
  - `test_w1911_the_page_companion_is_calm_points_and_listens_only_on_device` (page side, read from the tree).
  - `QuranCompanion.test.tsx` (6) and `onDeviceSpeech.test.ts` (5).
- Docs and rows (this round's "part 2"):
  - HOLDS_REGISTER H40, H41.
  - AUDIT_SLICES: the module was added to the slice holding the study companion.
  - religious_domain/roles.py: W1772's role rows for the three routes.
  - Re-rendered by their scripts: CAPABILITY_CENSUS, PAGE_GUARD_CENSUS, PRIVACY_FACTS (new component files), and
    README figures (845 ops / 778 paths).
  - Two rows registered by title with followups.py and closed by W1911 with close notes naming the guards. Plan
    docs were re-rendered by the script.
- Pins moved on purpose (dated comments) in test_w1950: the register now holds H01-H41, and the 423 census allows
  sourced_search.py's H40/H41 gates.

## Decisions for the reviewers
1. **Naming.** The coordinator's template says `test_w1957_` and `.lane/w1957_notes.md`. The brief and the lane
   note name W1911 (guard test_w1911_…, `.lane/w1911_notes.md`), so I used W1911 throughout: blinds in
   `.lane/blinds_w1911.py` and `.lane/blinds_w1911_vitest.py`.
2. **"Fetched text" is the platform's cache of alquran.cloud.** The search never fetches, because a search that
   pulled 6,236 verses per query would be unbounded. No licensed dataset is pinned in this tree, so W1956's
   renderer would withhold everything. The verbatim text is therefore W1725's credited fetched text, as the brief
   allows.
3. **Child accounts get 403**, as W1957 does: adults only in this phase. The child-mode middleware answers first,
   with its own sentence.
4. **The ruling sentence is the round's own.** It reads "This needs a scholar: …", plus W1808's scholar_route,
   which is what `faith_ruling_refusal` carries. `faith_ruling_refusal` itself only fires on a general route when a
   faith term appears. On the Quran pages every question is about the faith, so detection is W1957's `is_ruling`,
   as the coordinator asked. One consequence: a search for a word on W1957's list (for example "forbidden") is
   routed to a scholar, not searched. That errs toward routing.
5. **"Ask a Scholar" routing names H14 or H22 when built.** Neither is built, so the answer is "not built yet" and
   `sent: false`. Nothing is ever forwarded.
6. **hooks/useAvatarSession.ts was not edited.** F03 (W1972) already keeps that hook from listening on the Quran
   pages, and the file is pinned by many guards. The capability check lives in lib/onDeviceSpeech.ts and never
   reaches the browser's engine, which also keeps M29's listener census (test_w1775) unchanged.
7. **The "no on-device engine" message is always the brief's sentence.** I dropped an extra clause about the
   browser's engine because naming that API would add a listener file to test_w1775's census.
8. **"next ayah" and "play" have no handlers yet.** The Quran studio has no current-ayah or play handle to pass, and
   the brief allows no other QEPStudio edit beyond one mount line. The component takes `onNextAyah`/`onPlay`; a
   later round can wire them.
9. **route_inventory.py was not edited.** The new routes have no path parameters, so the id census has nothing new.
10. **No RETENTION_REGISTER entry was added.** Nothing is kept, and no process memory holds a query.
11. **The second row's files list holds only lib/onDeviceSpeech.ts.** `followups.py add --files` takes a
    comma-separated list, and passing the flag twice kept only the last value. The register has no edit command
    and a drop would be untrue, so it is left as recorded. The close note names QuranCompanion.tsx.
12. **Blind `tone_from_words_page` is caught only by the python page guard.** The guard pins the AvatarFace props
    to the CALM constants. Vitest checks only the constant's value.

## Checks
| command | result |
|---|---|
| pytest -k test_w1911_ (both guards) | 2 passed |
| python .lane/blinds_w1911.py (paraphrase, ruling_answered, model_summary, tone_from_words) | all 4 RED |
| python .lane/blinds_w1911_vitest.py (browser_on_device, listen_while_recording, listen_while_recording_page, tone_from_words_page) | all RED (vitest red on 3; the python guard red on all 4) |
| pytest census set: w1730_, w469_, w749_, w1746_, w1738_ (after page_guard_census --write), w1696_, w959_, w1719_, w1716_, w1950_, w2400_, w2401_, w1819_, w909_, w499_, w1143_no_document, w970_, w977_, w967_, w1911_, w1772_, w1775_ | 24 passed |
| pytest neighbours: w1772..w1976 slice (w1776-w1778, w1783-w1790, w1804, w1820, w1826, w1828-29, w1905-08, w1918, w1951, w1956, w1957, w1971-72, w1976, w1673, w868, w692, w1769, w1014) | 39 passed, 1 failed: test_w1769_every_fixture… |
| pytest neighbours: avatar, invariants, t1/t2, w1011-w1775 slice | 68 passed, 3 failed: w1772 and w1775 (fixed, now green), w1146 |
| pytest neighbours: w483-w973 slice (tests that read the round's files) | 69 passed |
| scripts/followups.py check | ok |
| scripts/literal_outcomes.py | ok (no new typed outcome) |
| scripts/readme_figures.py --check | ok (after --fix) |
| python -m agentic_core.privacy_facts --check | ok (re-rendered) |
| scripts/capability_census.py --check | ok (re-written) |
| scripts/quran_content_scan.py | ok, no new unclassified Arabic run |
| scripts/fix_rule_check.py --guard …test_w1911_search… | WHOLE |
| scripts/privacy_check.py | 0 findings |
| npx vitest run QuranCompanion.test.tsx / onDeviceSpeech.test.ts | 6 passed / 5 passed |
| npx vitest run (full suite, once) | 274 files, 1435 tests passed |
| npx tsc --noEmit | clean |
| npx vite build (outDir outside the tree) | built |

Reds not caused by this round:
- **test_w1769_every_fixture…** fails with only itself selected. It checks that pytest's own MonkeyPatch leaves
  nothing on the gateway instance, and this environment's pytest does leave it. This round's guard patches the
  class, not the instance.
- **test_w1146_fu1293…** fails on a string it expects in components/avatar/ConversationPanel.test.tsx, a file this
  round did not touch.

The known base reds (w593_p220_bcdef, w1012_, w703) were not run.

## Environment
npm ci needed the system CA bundle (`--cafile`), and `--ignore-scripts` because one package's postinstall failed
offline. node_modules sits at the repo root and is gitignored. The build went to a directory outside the tree.
