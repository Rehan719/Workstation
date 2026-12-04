# W2400 + W2401 (merged round D01, appearance foundations, no visible change): builder's notes

## What was built

**W2400 (P11.1-P11.3)**
- `scripts/appearance_census.py` (standard library; reads source as text; never imports the app). It gets the page list
  from `scripts/audit_surface_census.py`'s own `parse_pages` and `page_files`, imported from that file. Both were
  already pure functions, so `audit_surface_census.py` is unchanged. The census reads every routed page file, every
  `.tsx` under `src/components` and `packages/ui/src`, and every other file Tailwind's content globs scan
  (`index.html`, `src/**/*.{js,ts,jsx,tsx}`, `packages/ui/src/**/*.ts`) as kind "other". Test files are left out.
  For each file it records: colour names by role group, arbitrary colour values, hex literals, `text-[Npx]` with
  N < 12, uppercase, font-black, animate-*, physical vs logical sides, run-time class sites (listed as UNRESOLVED,
  never skipped), text/background pairs for the contrast census, and PINNED guard lines.
  - `--write` writes `docs/APPEARANCE_CENSUS.json` {about, head, denominator, pages, totals, ratchet, names,
    outside_tokens, unresolved, pinned_unattributed, files[]}, with one line per page and per file.
  - Without `--write` it prints the totals and compares the ratchet with the tracked file (exit 1 on a rise or on a
    name outside the token set).
  - `--app-source` is the SMOKE_APP_SOURCE-style input. `measure(overrides=...)` lets a guard plant a fixture page's
    text without writing the tree.
- `docs/DESIGN_TOKENS.json` {about, version 1, names (81), semantic (18), type {}, motion {}}.
  - Each name has its dark value (Tailwind's own from `tailwindcss/colors`, or the base config's for aura, highlight,
    vital, sovereign and surface), `light: null`, and the role groups it is drawn in.
  - Each semantic entry is a reference to a name per theme, with its utility roles and an optional fixed alpha.
- `scripts/build_tokens.py` renders `src/styles/tokens.css` from the JSON: space-separated rgb channels under
  `:root, [data-appearance="dark"]`, and semantic names as `var(--ws-<name>)` references.
  - `--check` and `--print` check or print the render; `--names` refreshes the names from the census plus
    `tailwindcss/colors` through node.
  - `src/index.css` imports `tokens.css` above the `@tailwind` directives. The built CSS carries the variables (checked
    in `dist/assets/index-*.css`).
- `tailwind.config.js` reads the JSON (`readFileSync(new URL(..., import.meta.url))`; this works under Tailwind's jiti
  loader, native node ESM and the vite build).
  - Every used palette name becomes `rgb(var(--ws-<name>) / <alpha-value>)`. Unused palette names keep Tailwind's
    defaults.
  - Brand names, `white` and `black` get the same mapping. The base's `border` rgba becomes the semantic border-subtle
    (white at 10%).
  - The semantic utilities are added by role: `textColor` (ink, ink-secondary, ink-muted, accent, accent-ink, ok,
    warn, danger, info, unavailable, simulated); `backgroundColor` (canvas, surface-raised, overlay, accent;
    `bg-surface` is the config's own name); `borderColor` (subtle, strong); `ringColor` and `outlineColor` (focus).
  - The `aura-glow` gradient's literal rgba is now the aura variable.
- `index.css`: the component classes keep their `@apply` (their palette names now resolve through the variables).
  - The two arbitrary rgba shadows, the `:focus-visible` ring and the four unread `:root` variables now read
    `--ws-*`. index.css and tailwind.config.js hold no literal colour.
  - **8b:** each high-contrast selector group also names the semantic utilities: text-ink (covering ink-secondary and
    ink-muted), text-unavailable and text-simulated go to dim; text-accent and text-warn to accent; text-info to link;
    text-danger to alert; text-ok to ok; bg-canvas, bg-overlay and bg-accent to surface (bg-surface already covered
    surface-raised); border-subtle and border-strong to border.
- `scripts/contrast_census.py` uses lib/highContrast.ts's formula exactly. It covers every pair the census saw drawn
  plus the semantic pairs. An opacity is composited (a background over the canvas, then the text over that
  background). Floors: 4.5 for text, 3 for large text, focus and border-strong. It writes `docs/CONTRAST_CENSUS.json`
  {about, floors, dark: {failing[], failing_count, passing_count, semantic[], text_uses_under_text_floor_on_canvas},
  light: {computed: false, said}}. It states ratios and floors only.
- Vitest `src/styles/tokens.test.ts`:
  - V1: all 81 dark values equal `tailwindcss/colors` or the base config's five hexes, and every `light` is null.
  - V2: contrastRatio and the Python census agree on five pairs (to 10 digits); 3.07 and 2.36.
  - V3: tokens.css equals `build_tokens.py --print`.
- `Settings.learner.test.tsx` gets one new case in the W1776 L3 (review 2) describe: a semantic-class fixture takes
  the 7:1 colours and text-ink-muted resolves to --hc-text-dim.
- One FOLLOWUPS row (medium, slot P11.5): "The dark theme draws about 1,900 text uses under 4.5:1 ...".
- P11.1, P11.2 and P11.3 are marked done by W2400 (`followups.py done`).

**W2401 (P11.4)**
- `src/theme/appearanceKey.ts` (new) holds the shared constants: key `ws:appearance`, version 1, default `dark`,
  available `['dark']`, the legacy key, the media query, and the mirror's one writer.
- `src/theme/ThemeContext.tsx` (one mirror writer `keepMirror` and one `deviceQuery`, so each silence is named once)
  keeps its exported names (App.tsx is untouched). Its value is {appearance, resolved,
  setAppearance, available, storageSaid}, plus the deprecated `theme`/`setTheme`/`toggleTheme`, which map to dark.
  - Reading order: prefs.appearance, then the `ws:appearance` mirror, then the migrated `workstation-theme` (any value
    becomes dark and the key is removed), then dark.
  - Refused storage gives dark for the visit, with the reason in `storageSaid` and `silenceIsRight`; nothing is thrown.
  - `ws:user-prefs` and `storage` events are read again. `system` follows matchMedia live.
  - The only effect is `document.documentElement.dataset.appearance` and `style.colorScheme`; there is no key and no
    remount.
- `src/lib/userPrefs.ts` gets `appearance?` and exports `USER_PREFS_KEY`.
- `index.html`: a static inline script in `<head>`, before the module entry, sets the attribute and color-scheme
  before the first paint. It carries the same key, version, default and available list (a vitest compares them).
- Vitest `src/theme/ThemeContext.test.tsx`: V1-V6 plus the script/constant comparison (13 cases).
- Two FOLLOWUPS rows (low, slot P4.1): "The SPA is served with no Content-Security-Policy", and the shared-browser
  preference row for W1687's owner. P11.4 is marked done by W2401.

**Guards** (appended to `integration_tests/test_mvp_spine.py`):
- `test_w2400_one_token_file_draws_every_colour_the_tree_uses_and_the_dark_theme_is_unchanged` (legs L1-L8, plus
  V1-V3 through `_m02_vitest` where node_modules exist).
- `test_w2401_one_appearance_state_is_migrated_synced_and_set_before_paint_and_never_resets_work` (legs L1-L4, plus
  V1-V6 through `_m02_vitest`).

**Re-rendered by their own scripts:**
- `docs/PRIVACY_FACTS.json`: the localStorage key `workstation-theme` is no longer written; `ws:appearance` is,
  written by appearanceKey.ts; files_examined went from 231 to 233.
- `docs/PAGE_GUARD_CENSUS.json`: the new rendered test names Login.
- `docs/FOLLOWUPS.json` and both plan docs, through `followups.py`.

**Inline script hash, for a later Content-Security-Policy:** `'sha256-TyPFhX434jHDbFvjvxVJLpzHAyma76DJx2L80Yhk+fQ='`.
This is the SHA-256 of the text between `<script>` and `</script>` in `apps/workstation-superapp/index.html`, as
written (LF). `vite build` copies it unchanged into `dist/index.html`.

## Decisions for the reviewers

1. **The census figures on this base vs the designer's.** The census, with its stated rules, gives on this base:
   - 81 names (the same);
   - 10,329 uses (designer: 10,023);
   - 32 arbitrary values (30);
   - 99 hex literals (93);
   - 3,680 small sizes (3,557);
   - 1,708 uppercase (1,677);
   - 162 physical vs 0 logical sides (112 / 0);
   - 58 pinned guard lines (67).

   Why they differ:
   - The designer read an older head (f23e2e77) and, by every sign, `.tsx` files only. Over `.tsx` alone this parse
     gives exactly 81 names and 30 arbitrary values; the uses, hex and small sizes grew with the rounds landed since.
   - The census also reads `.ts` files (lib/api.ts draws 38 colour classes) and `index.html` (`bg-[#020617]
     text-[#f8fafc]`, the 2 extra arbitrary values), because Tailwind draws from them too.
   - PINNED: the parse counts a one-line string literal holding a colour class or small size, in a test that names
     the file, found in that file's text. This includes the dict-valued pins checked in a loop (test_w460's table,
     which holds the VSBCockpit, GenesisJourney and Header pins). Multi-line concatenated literals are read piece by
     piece; the designer's 67 likely counted those whole. The parser was not bent to hit the designer's numbers. The
     guard pins what this base gives, as recorded in the tracked census, with a comment.
2. **The page denominator.** The 68 routed pages resolve to 65 files (two components serve several routes, and one
   route renders an inline `div`). A page's own non-routed parts and App.tsx are kind "other", not "page", so the page
   count stays the audit's.
3. **Semantic `surface`.** The brief's sample maps it to slate-900. The config already has a `surface` colour
   (#0f172a, which equals slate-900), and Tailwind cannot hold two `surface` keys. So the semantic `surface` IS the
   config's name: it refers to itself, has no separate variable, and the census counts `bg-surface` once, as
   `surface`.
4. **Semantic choices** (dark refs; nothing uses them yet, and P11.5/W2402 may move them):
   - canvas: sovereign; surface: surface; surface-raised: slate-800; overlay: slate-950;
   - ink: white; ink-secondary: slate-300; ink-muted: slate-400;
   - border-subtle: white at 10%; border-strong: slate-500;
   - accent: aura; accent-ink: sovereign; focus: aura at 70%;
   - ok: emerald-400; warn: amber-400; danger: vital; info: sky-300; unavailable: slate-400; simulated: violet-300.

   Every semantic pair meets its floor in dark (listed in CONTRAST_CENSUS.json under `semantic`). `focus` is a
   ring/outline colour only, so there is no `text-focus`.
5. **The default ring colour.** Diffing the built CSS against the base build (Tailwind CLI on both trees; every
   `var(--ws-*)` resolved; every colour normalised to rgba) found one drift. Tailwind's preflight `--tw-ring-color`
   derives from `blue-500`, cannot parse a variable, and fell back to its own blue-300. `ringColor.DEFAULT` is now a
   function over `--ws-blue-500` at 50%. After that, the only differing rules are the seven high-contrast lines that
   gained the semantic selectors; 1,358 rules on each side. The diff script is reviewer-side only and not committed.
6. **No visible change, and one deliberate exception.** No rendered dark colour changes. W2401's scope (3), and
   P11.4 clause (1), set the CSS `color-scheme: dark` on `<html>`. That lets the browser draw its own parts (native
   scrollbars, a form control's default colours) in their dark versions. This is the brief's stated effect, not a
   token change. It is recorded here because "no visible change" is the round's ruling.
7. **The ratchet's tracked file can go stale on purpose.** The guard fails on a rise (above the tracked
   raw_hex / arbitrary_colour / names_outside_tokens), and on a drawn name outside the token set (L2). It does not
   require the per-file data to be fresh: a fall is written by the next `--write`, as the brief says.
   L1 pins the tracked census's totals as written at this base. A later round that re-writes the census moves that pin
   on purpose, with a dated comment, which is the repo's convention.
8. **The contrast census and drift.** L6 requires that every failing pair a fresh computation finds is listed in the
   tracked CONTRAST_CENSUS.json, at the same ratio. A later round that draws a new failing pair must re-run
   `contrast_census.py --write`, so the new failure is seen. Use counts are not compared, so a page edit that only
   adds uses does not turn it red.
9. **The figure in the row's title.** The title is the brief's, verbatim ("about 1,900"). The row's text states what
   this base gives on the canvas: slate-500 (1,298), slate-600 (541) and slate-700 (57), which make 1,896, plus 94 of
   white at 20-45%: 1,990 in all.
10. **Migration and the preference.** A migrated legacy value writes the `ws:appearance` mirror (so the pre-paint
    script draws dark), but not `UserPrefs.appearance`. That field is the person's stated choice, and nobody stated
    one. `setAppearance` with a value not in `available` is ignored (nothing unavailable is offered or stored);
    `light` and `system` therefore resolve to dark in this round. The tests drive `available` through the provider's
    `available` prop (App.tsx passes none).
11. **The pre-paint script reads only the mirror** (and the old key, which maps to the default anyway). The person's
    `UserPrefs.appearance` is in the same browser, but the mirror is written whenever it is. It resolves with the same
    available list, so the script and the module never disagree (no flash).
12. **Slots for the two W2401 rows.** No route owns index.html or lib/outputHistory.ts. W1687's rows rode P4.1, so the
    shared-browser row rides P4.1. The CSP row also rides P4.1, the perimeter closed before sign-in is switched on.
    Each has its `--slot-source` reason.
13. **Items marked done.** P11.1 to P11.3 (by W2400) and P11.4 (by W2401) are marked done through
    `followups.py done`. Nothing rides them, and their ACCEPT clauses are held by the guards above. P11.1's "reproduces
    the counts above" is met within the parse's stated rules, with the differences in decision 1.
14. **A pin moved on purpose: test_w961.** test_w961 counts the frontend's named silences.
    `theme/ThemeContext.tsx` names four:
    - an unreadable mirror, read as no choice (a catch holding only its silence);
    - storage refused, on read and on write (the reason is also said in `storageSaid`);
    - a device that cannot say its colour scheme.

    So the pins moved from 38 to 39 (`in_catch`) and from 40 to 44 (`named`), with a dated comment ("moved on purpose
    2026-12-04: W2401 ..."). The date is the build date. Every reason is a literal string, so the census counts it; a
    shared constant would have hidden three of them from it.
15. **Production CSS vs the base's.**
    - The unminified Tailwind output resolves identically (decision 5).
    - In the minified production bundle the base had its alpha colours quantised by the CSS minifier to 8-digit hex
      (bg-amber-400/10 became `#fbbf241a`, alpha 26/255 = 0.102). The new bundle keeps `rgb(var(--ws-amber-400) / .1)`,
      the authored alpha.
    - 167 rules differ only this way (|delta alpha| < 1/255, under half of one 8-bit level per channel); none differs
      otherwise.
    - The rules that appear only in the new bundle are the semantic utilities (the content globs scan test files, and
      the new tests name them, so Tailwind emits them; no page uses them) and the extended high-contrast lines.
      `.text-slate-950` and `.text-sovereign` are now two rules with the same resolved value, where they used to be one
      merged rule.
16. **Base reds seen** (left as they are; not this round's):
    - The full vitest run has 5 failing cases and 10 unhandled errors, all in
      `src/pages/synthesis/GenesisJourney*.test.tsx`: a TypeError at `components/PendingSections.tsx:69`.
    - A clean `git archive HEAD` export with the same node_modules fails the same 5 cases.
    - The vite build's minifier warning ("Expected identifier but found -") is the base's too.
17. **Line endings.** Every touched file was LF and stays LF. `tokens.css` and the JSON files are written with
    `newline="\n"`, and the staleness checks normalise CRLF so a Windows checkout reads the same.

## Checks

| Command | Result |
|---|---|
| `pytest -k "test_w2400_ or test_w2401_"` (isolated data dir) | 2 passed |
| `pytest -k "test_w2400_ or test_w2401_ or test_w1776_ or test_w1738_ or test_w909_ or test_w1014_ or test_w639_ or test_w808_ or test_w1826_ or test_w1257_ or test_w1750_ or test_w1687_ or test_w1691_ or test_w961_ or test_w1143_no_document or test_w499_"` | 17 passed. The first run had test_w909 red (a test-local data-testid in ThemeContext.test.tsx, removed) and test_w961 red (the silence pins, moved on purpose; decision 14) |
| `python .lane/blinds_w2400.py` | 10 of 10 blinds turned their guard red, with the leg's marker. The three W2401 blinds were re-run after the last ThemeContext edit: 3 of 3 red |
| `python .lane/blinds_w2400_vitest.py` | 9 of 9 red. The five W2401 blinds were re-run after the last ThemeContext edit: 5 of 5 red |
| `npx vitest run src/styles/tokens.test.ts src/theme/ThemeContext.test.tsx src/pages/Settings.learner.test.tsx --no-cache --no-file-parallelism` | 27 passed (4 + 13 + 10) |
| `npx vitest run --no-cache` (full frontend suite, once) | 258 of 261 files and 1,355 of 1,360 cases passed. 5 failed + 10 errors, all GenesisJourney*: base reds, the same on a clean HEAD export (decision 16) |
| `npx tsc --noEmit` | exit 0 |
| `npx vite build` | built; the minifier warning is the base's too |
| `python scripts/followups.py check` | ok (1687 rows, 242 items) |
| `python scripts/literal_outcomes.py` | ok (820 handlers, 88 typed outcomes, all on the allow-list) |
| `python scripts/readme_figures.py --check` | ok |
| `python -m agentic_core.privacy_facts --check` | ok, after a re-write (the ws:appearance key; files_examined 233) |
| `python scripts/quran_content_scan.py` | ok, no new unclassified Arabic run |
| `python scripts/build_tokens.py --check` | ok |
| `python scripts/appearance_census.py` | ok, no ratchet rise and no name outside the tokens |
| `python scripts/page_guard_census.py` | ok, after `--write` |
| Built CSS vs base build, resolved (reviewer-side, not committed) | unminified: identical except the 7 high-contrast lines that gained selectors. Minified: decision 15 |

Environment notes:
- npm needed `NODE_EXTRA_CA_CERTS` (a proxy certificate) and `--ignore-scripts` (onnxruntime-node's postinstall
  downloads a GPU binary, which 404s).
- The Python dependencies are pinned to < 3.13 and this machine has only 3.13. They were installed with the markers
  stripped; camel-tools, camel-kenlm, docopt, pyparsing, pywin32, pyyaml and tokenizers did not install at their pins.
  None of the checks above needed them.

Nothing in the briefs is left undone.
