# The design system, written down once

W2412 (merged round G14; P11.21). This file says what the design system is, where its parts live and how it is
checked. It is not a roadmap: the status of Phase 11 is kept in docs/WORKSTATION_IDBO_LIVING_PLAN.md and
docs/FABLE_DELIVERY_PROMPT.md, and nowhere else.

## 1. Principles
- **One source for every colour.** Every colour a page draws comes from docs/DESIGN_TOKENS.json. Pages name semantic
  roles (`text-ink`, `bg-surface`, `text-warn`), not palette values.
- **States are the platform's.** Danger, warning, simulated, held, unavailable and permission are always drawn with
  the system tokens. No page and no entity accent may recolour them (P11.20).
- **Words before colour.** A state is said in words as well as shown in colour, so it still reads where colour does
  not (in a screen reader, or for someone with a colour-vision difference).
- **The dock's proportion is a default.** The golden-ratio split of the shell's columns (components/layout/Dock.tsx,
  lib/progressWidth.ts) is a starting layout. It makes no usability claim, and a person can move it.

## 2. The token source and how it is generated
- docs/DESIGN_TOKENS.json holds the names (light and dark values), the semantic roles, type, the role table the page
  codemod reads, and the chart palette.
- scripts/build_tokens.py writes the tailwind theme from it. agentic_core/design_tokens.py reads the same file for
  what an entity generates: one CSS block with both schemes (`prefers-color-scheme`) for its website, web app and
  phone app, and the colours a model prompt names (synthesis/api.py).
- A generated repository's manifest records `design_tokens_version` (the token file's digest). An established
  repository is re-rendered only when its founder next generates it. No migration writes into it.

## 3. The component and state set
- The shell: components/layout/Header.tsx, Shell.tsx, FourthColumn.tsx and Dock.tsx, and packages/ui/src/CommandCenter.tsx
  (G12, P11.11 and P11.12).
- A question put to a person: components/AskPerson.tsx. A decision that is a person's own:
  components/DecisionCard.tsx, which puts it in AskPerson's shape and recommends nothing (P5.14 clause 6).
- A chart: components/ChartFrame.tsx (title, units, source, simulated, entered or measured, and the table behind it).
- An entity's identity: components/EntityChip.tsx, which shows the entity's name, mark and accent on the chip only.
- The states: `ok`, `warn`, `danger`, `info`, `unavailable` and `simulated` (DESIGN_TOKENS.json `semantic`).

## 4. Inheritance
A generated entity inherits the platform's tokens. Its owner may set its own accent (PUT /api/v1/vsb/{id}/design). The
accent is accepted only where it clears 4.5:1 as text and 3:1 as a fill edge against both surfaces of its scheme.
Otherwise the platform's accent is used, and the answer says why, scheme by scheme. The accent never colours a
warning, a permission, a governance state or a "simulated" label. The one entity profile records the token version and
the accent in force (its reserved key `design_tokens`, agentic_core/assurance/entity.py).

## 5. Limits
- There are no pixel baselines. The rendered tests read words, roles and tokens, not screenshots.
- The contrast figures are lab figures: scripts/contrast_census.py computes them from the token values
  (docs/CONTRAST_CENSUS.json). They are not a measurement of any screen.
- The checks that ran are checks that ran, and nothing more. They are not a claim about accessibility.
- The two earlier design conversations the brief names could not be retrieved. They are recorded here as not
  retrievable, and nothing in this file rests on them.

## 6. How it is assessed
- **The census and the smoke tests.** These are scripts/appearance_census.py (docs/APPEARANCE_CENSUS.json),
  scripts/contrast_census.py (docs/CONTRAST_CENSUS.json), scripts/appearance_smoke.mjs and scripts/browser_smoke.mjs.
- **The final audit (P5.22).** docs/AUDIT_SLICES.json has a `rubrics` entry, `design`, whose rubric is dated before
  any finding. The rubric covers the light theme, the dark theme, a 375-pixel width, the keyboard, and screen-reader
  names on the deep routes. Each finding becomes a row of docs/FOLLOWUPS.json. Nothing is given a score.
- **The AI tester passes.** These carry the appearance task list (agentic_core/auth/testers.py `APPEARANCE_TASKS`).
  The task list is run by AI testers, and it is never called a study of people.
- **Screenshots.** Screenshots of the eleven named views, in both themes, are taken once for the slice. They are kept
  outside the tree and outside the Actions storage. The eleven are named in docs/DESIGN_VIEWS.json, with the basis they
  were named on (it is an inference, and says so) and each picture's digest. scripts/design_views.mjs takes them. The
  appearance checks compare each page's headings, colours and tokens with the record. They never compare its pixels.

## 7. Rollback
Every part of this system arrived in a named round (D01-D06, G12, G14). To roll a part back, revert that round's
commit. No store holds design state that a revert would leave behind. An entity's accent is a field on its own record,
and its generated files change only when its founder next generates them.
