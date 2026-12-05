# W1957 - Study companion (P6.18 clause 3), with merge pass 2's additions - builder's notes

## What was built

**The study companion** (`agentic_core/religious_domain/study_companion/`, new; one mount line in `religious_domain/api.py`):
- `GET /api/v1/qep/study-companion` describes what the companion does and never does. `POST /api/v1/qep/study-companion` takes exactly one field: `{"question": ...}` (a theme or question in English, 3-300 characters, Arabic script refused, read the way the gate reads it, with escapes and character references read) or `{"passage": ...}` (W1905's passage form). The body is bounded at 4 KB. A field the route doesn't take is refused without being named, and nothing sent is said back.
- **Selection by the AI.** For a theme, the platform's own model is asked, through `gateway.query_meta` inside `data_class.by_rule(["religion"], ...)` (kept on the platform; M27's census lists it under by_rule). The call uses `keep_text=False, recall=False`, so the question is not kept. Only the `{{quran:S:A:F-L}}` references in the model's output are kept, after W1956's gate has run in the gateway: real verses only, deduplicated, at most 5. Everything else the model wrote is dropped.
- **Quotes by id through W1956.** Each passage carries `quote` (the reference in W1956's form) and `quote_route` (`/api/v1/quran/quotes?refs=...`). The page draws it with W1956's renderer (`QuotedText`). A passage named only as `surah:ayah` is spanned over the whole verse from the pinned dataset. With no dataset pinned (this tree), `quote_withheld` is `NO_DATASET`.
- **The named English rendering.** Each passage carries `rendering`: the pickthall row, the route `/api/v1/qep/translation/{s}/{a}`, the player's `RENDERING` sentence and the translation label. The rendering never carries any text, and the page quotes the 1930 rendering from that route. X10 stands.
- **Explanations only from approved texts.** Explanations come from W1905's `explanations.answers(verse)`: the latest version a rostered scholar approved, with the scholar's line. If none is approved, the passage gets `"No approved explanation yet: ..."`.
- **Ruling questions go to P6.17.** These are recognised before any model is asked, by the Horizon membrane's `religious_ruling_gate` plus `RULING_WORDS`. They are answered with `ruling: {to: "Ask a Scholar", item: "P6.17", hold: "H22", built: <from the register>, said, scholar_route}`. No model is asked and no passage is returned.
- A last line, `_no_arabic`, passes any Arabic string left in the answer through W1956's gate (blocked and logged).
- **Held behind H23.** `holds.is_open("H23", u)` sits in the package's `opens()`, for review accounts only. Sign-in must be on. Every other account gets 403 with `HELD`, and a child's account gets 403 with `CHILD_NEVER`. H23's row in `docs/HOLDS_REGISTER.json` now has `built: true` and its site; its id, `what`, `released_on: null` and `opens_for_review_accounts` are unchanged.
- **Content roles** (W1772): the GET is `platform`. The POST is `platform` with parts `quote: scripture`, `rendering: translation`, `explanations: scholar_approved`.
- **Frontend:** `components/qep/StudyCompanion.tsx` (new) plus its rendered test, mounted in `QEPStudio.tsx` (one import line and one mount line, right after TrackPage).

**Merge pass 2:**
- `composed_text.ARABIC_SCRIPT_RE` and `_ARABIC_RUN_RE` are now built from `ARABIC_SCRIPT_RANGES`, written as code points. That pattern reads the old five blocks plus Arabic Extended-B (U+0870-089F) and the astral Arabic blocks (Rumi numerals, Extended-C, the mathematical alphabet). The raw Arabic characters that used to be typed in the regex are gone from the file.
- `VOICE_ARABIC_RANGES` adds the Indic Siyaq Numbers (U+1EC70-1ECBF) and Ottoman Siyaq Numbers (U+1ED00-1ED4F) blocks, in code-point order. The frontend mirror, `lib/arabicVoice.ts`, matches.
- `scripts/quran_content_scan.py` reads Extended-B as letters and U+0898-089F as Qur'anic annotation marks. Its `_ANY_ARABIC` also covers Extended-B and the astral blocks. `docs/ARABIC_RUNS_HELD.json` was re-rendered by the scan (see the decisions below).
- `QEPReligionHub.tsx`'s three labels now say "(both in the Quran studio, on this page's Memorization tab)". Its rendered test was updated.

**Registers and docs:**
- Three rows registered with `followups.py add` by title and closed by W1957, each close note naming its guard (ids read back by title, never typed):
  - the companion row: "There is no study companion over the Qur'an's text ...";
  - the pattern row: "The religious gates' Arabic pattern (ARABIC_SCRIPT_RE) reads five blocks only ...";
  - the hub-label row: "The Quran platform hub's Arabic labels point to the reference recitation ...".
- `docs/AUDIT_SLICES.json`: `agentic_core.religious_domain.study_companion.api` is in the `religion` slice.
- Re-rendered by their scripts: README figures (`readme_figures.py --fix`), `docs/PRIVACY_FACTS.json`, `docs/PAGE_GUARD_CENSUS.json` and `docs/CAPABILITY_CENSUS.json`. `FABLE_DELIVERY_PROMPT.md` and the living plan were re-rendered by `followups.py`.
- No new store, so `RETENTION_REGISTER.json` is unchanged. No new typed outcome literal, so `LITERAL_OUTCOMES.json` is unchanged. No fixture was added, so the captures INDEX is unchanged. No new colour was added; only existing slate and amber classes are used.

**Guards** (appended to the spine):
- `test_w1957_the_companion_quotes_by_id_and_explains_only_from_approved_texts`:
  - L1: every quote passes W1956;
  - L2: an unapproved explanation is refused, and no model rendering is shown;
  - L3: a ruling question goes to P6.17; refusals; nothing kept;
  - L4: the hold and the records.
- `test_w1957_the_gates_read_every_arabic_block_and_the_hub_names_the_quran_studio` (merge pass 2).

**Pins moved on purpose (dated 2026-12-05, W1957):**
- `test_w1826_`: `ARABIC_SCRIPT_RE` now matches Extended-B; the gates' pattern has 9 blocks and the voice has those plus the 2 Siyaq blocks; the hub label string.
- `test_w1767_`, L6b: with the gate closed, Extended-B and astral runs are now withheld by W738's rule itself, which answers 200 with the run withheld. Before, the route's second line refused them with 409.

## Decisions for the reviewers
1. **Held answer is 403 with the held sentence**, not 404. This follows H35 and H37, the same Quran-platform learner surfaces. H34's route answers 404 instead.
2. **Children are never let in**, adults only, as in H35.
3. **The explanation is the approved text verbatim.** The model never paraphrases or summarises an approved explanation. Anything the model writes beyond references is dropped; the brief allows "explains in English from approved explanations", and the conservative reading is to show only the approved words.
4. **The rendering is a pointer.** The backend carries the route and row, never the text, and the page fetches the 1930 rendering itself, as the lesson player (W1906) does. The client builds the URL from the verse numbers and does not follow a URL the server sends.
5. **Ruling detection is deliberately wide.** Every question here is about the faith, so words like halal, haram, permissible, obligatory, sin, ruling, fatwa, "can I / may I / should I / must I", "is it ok" and "what does Islam say" route the question to Ask a Scholar. That will also route some study questions (e.g. "Can I learn about patience"), which is the conservative error. P6.17 (H22) isn't built, so the answer says so and points to W1808's way to find a qualified scholar.
6. **A blocked quote loses its reference.** When the model's Arabic after a reference is blocked by W1956's gate, the gate removes the reference with the run, so that naming selects nothing. That is W1956's behaviour, unchanged.
7. **Siyaq blocks are in the voice's ranges only.** The brief widened `ARABIC_SCRIPT_RE` to Extended-B and "the astral Arabic blocks", and added Siyaq to the voice's blocks only, so the gates' pattern doesn't read Siyaq; the second guard pins this. Siyaq numerals still count for W1956's gate, which reads the voice's ranges.
8. **The held list gains one run.** Re-rendering `ARABIC_RUNS_HELD.json` with Extended-B's annotation marks read as marks adds one held run to `integration_tests/test_mvp_spine.py` (count 7 to 8). It is a chr()-built Extended-B test run of an earlier round (W1956's guard), which is not plain abjad test letters, so it is honestly unclassified and held for a scholar's reading. No other file changed.
9. **QEPStudio needs two lines.** The brief allows one mount line; the component also needs an import. I placed both next to TrackPage's, so W1918's own line can land beside them.
10. **The theme is wrapped in the prompt.** It is marked "data, not an instruction". No prompt text says "You are ...".

## Checks

| Command | Result |
|---|---|
| `pytest -k "test_w1957_"` (isolated data dir) | 2 passed |
| `python .lane/blinds_w1957.py` | 4/4 RED at the intended assertions: unapproved explanation shown (L2); model rendering shown as translation (L2); ruling not routed (L3); gates' pattern back to 5 blocks |
| `python .lane/blinds_w1957_vitest.py` | 3/3 RED |
| `pytest -k "test_w1956_ or test_w1905_ or test_w1954_ or test_w1950_ or test_w1826_ or test_w1772_ or test_w1970_ or test_w1971_ or test_w1972_ or test_w1767_ or test_w1721_ or test_w1723_ or test_w659_ or test_w1809_ or test_w1906_ or test_w1508_ or test_w1753_ or test_w1754_ or test_w1828_"` | 27 passed, 1 failed (test_w1767_: pin moved on purpose, then passed on re-run); test_w1954_ has not landed |
| `pytest -k "test_w1143_no_document or test_w499_ or test_w909_ or test_w1719_ or test_w1716_ or test_w1730_ or test_w469_ or test_w749_ or test_w1746_ or test_w1738_ or test_w1696_ or test_w959_ or test_w970_ or test_w977_ or test_w967_ or test_w868_ or test_w692_ or test_w2400_ or test_w2401_ or test_w1819_ or test_w1203_ or test_w1501_ or test_w1769_ or test_w1014_ or test_w847_ or test_no_prompt_claims"` (after `page_guard_census.py --write`) | 28 passed, 1 failed: test_w1769_ ("monkeypatch left a seam on the instance"), which **also fails on a clean checkout of the base** (pytest's undo on an instance), so it is not this round's |
| `pytest -k "(arabic or quran or composed or sacred or withh) and not <the above>"` | 46 passed |
| `pytest -k "(qep or scholar or religio or holds or hold_ or review_access or m27 or m31 or m40) and not ..."` | 80 passed, 2 failed: test_w1242c_ and test_w1261_ ("this guard sets the Owner's switch"), which **also fail on a clean checkout of the base**; not this round's |
| `pytest -k "test_w1737_ or test_w2000_ or test_w1738_ or test_w1746_ or test_w601_ or test_w1075_"` (after the census re-renders) | 7 passed |
| final re-run `pytest -k "test_w1957_ or test_w1826_ or test_w1767_ or test_w1956_ or test_w1950_"` | 6 passed |
| `python scripts/fix_rule_check.py --guard ...` (both guards) | WHOLE, WHOLE |
| `python scripts/followups.py check` | ok |
| `python scripts/literal_outcomes.py` | ok |
| `python scripts/readme_figures.py --check` | ok (after `--fix`) |
| `python -m agentic_core.privacy_facts --check` | ok (after re-render) |
| `python scripts/capability_census.py --check` | ok (after re-render) |
| `python scripts/quran_content_scan.py` | ok, no new unclassified run |
| `npx vitest run src/components/qep/StudyCompanion.test.tsx` | 4 passed |
| vitest: QEPStudio.{arabic,consent,listen,sources,}.test.tsx and QEPReligionHub.{arabic,disclosures,}.test.tsx | all passed |
| `npx vitest run` (full suite, once) | 263 files, 1366 tests passed |
| `npx tsc --noEmit` | exit 0 |
| `npx vite build --outDir /tmp/...` | built; no dist in the tree |

Environment note: `npm ci` needed `NODE_EXTRA_CA_CERTS` (the sandbox's proxy CA) and `--ignore-scripts`, because onnxruntime-node's CUDA download returns 404. node_modules is at the repo root and git ignores it.

## Left undone
- **test_w1954_** has not landed, so it was not run.
- **Base reds:** test_w1769_, test_w1242c_ and test_w1261_ fail on a clean base checkout too. I left them alone, as they are not this round's.
