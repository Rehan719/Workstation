# LANE-L W1742: the matter clerk serves on the Owner's own install only, and the Law page's heading and hand-off say plainly what the page is (P5.18, P5.15)

Built in lane L (the Owner's local session) on branch `lane-l`, on top of W1741 (76051e55), second of round M13.
Nothing here is legal advice.

## Base and order
The brief wants it after W1741, and after the rounds that edit DomainTool.tsx (W1700, W1708, and the records wave's
W1731 and W1733). None of those is on this base (main-l1fsqo at 2cfaca8a plus M32 and W1741). Lane E's W1733, on
`lane-e`, edits DomainTool.tsx too: its `emergencyFirst` block and the badge.
- This round's DomainTool.tsx change is one condition on the hand-off line (`!endpoint.startsWith(ADVICE_SURFACE) &&`)
  plus a comment above it.
- At integration it rebases onto theirs as a one-line change; the lines do not overlap W1733's.

## The production rule (imported, never copied)
`agentic_core/api/sole_trader.py`'s `on_a_production_machine()` (W1692 review 2), imported and called at each
request inside `law.matter_served_here()`, as W1701 does. law.py's code names no ENVIRONMENT and no getenv; the guard
holds both, and a blind that copies the rule turns it red. sole_trader.py is not edited.

## What it builds
1. THE CLERK'S ROUTES. On a production machine, `POST /api/v1/law/matter/assemble`,
   `POST /matter/artefacts/{id}/approve` and `GET /api/v1/law/bundle` answer 404 with `MATTER_KEPT_ELSEWHERE` to
   everyone: sign-in off, and sign-in on as an administrator or an ordinary account.
   - The check is each route's first dependency (`_matter_here`), so it comes before the route's own checks
     (`require_admin` on approve) and before the folder, the store or the request is read.
   - The dependency itself depends on `get_current_user`, so with sign-in on, a caller not signed in is still
     refused 401 first.
   - The Owner's own install is unchanged, sign-in off or on.
2. THE LISTS. On a production machine:
   - `GET /law/tools` leaves "matter" out of `needs_no_model`, and its basis ends with the sentence;
   - `GET /law/templates` lists neither filing-shaped template, drops `matter_jurisdiction` and its basis, and
     carries `matter` with the sentence;
   - `POST /generate` answers a filing-shaped id as an id it does not list: the unlisted refusal names the templates
     it drafts and the reserved documents, and never the clerk's route.

   The analyser's request model keeps its default jurisdiction (read from matter.json), with a comment saying it is
   that form's default, not a statement about the Owner's matter. On the Owner's own install every list is as before.
3. THE PAGE.
   - LawHub draws the clerk's card only when the server's `/law/tools` lists "matter"; a list not read, or read
     without it, shows no clerk.
   - The literal `<MatterAssemblyPanel />` stays once, between `<StatutePanel />` and the first `<DomainTool`.
   - The typed fallback template list drops 'et1_claim' and 'cease_desist'.
4. THE HEADING AND THE CARD (question 2, as recommended). The h1 is now "Law" (it was "Bastion of Order"). Under it is
   one plain line, "General legal information and document tools. Not legal advice.", and "the tools that need no
   model come first" is kept. The StartProjectCTA card and its import leave the Law page; the header's "Start a law
   project" button stays. No other hub is touched.
5. THE HAND-OFF (question 3, as recommended). DomainTool offers the Genesis hand-off on no Law answer, signed in or
   not: `!endpoint.startsWith(ADVICE_SURFACE) && !keepsNothing(endpoint) && (`. test_w1169's substring
   `!keepsNothing(endpoint) && (` stays where it was. Other hubs' hand-off is unchanged.
6. THE WORDS ABOUT THE CLERK. expectations.py's consent row now says the clerk serves only on the Owner's own install,
   so a production deployment serves it to no one; its `made_true_by` adds `agentic_core.api.law:matter_served_here`
   and still resolves. RESERVED_SCREEN's sentence about the clerk's templates stays (the solicitor's question).
   Coverage row law-matter-clerk, to set at integration (docs/COVERAGE_REGISTER.json is not edited in the lane,
   cloud ruling 1): today "the Owner can assemble a draft with provenance per particular and approve it, on the
   Owner's own install only; a production deployment serves it to no one".

## Rows it would register (the cloud registers them at integration, then closes them)
1. Title: "The matter clerk, built for the Owner's own legal matter (an employment tribunal claim form assembled from
   one folder named on the Owner's machine), is on the public Law page and its routes are served on a production
   machine, where any signed-in account can assemble a filing-shaped draft".
   - Why: LawHub rendered `<MatterAssemblyPanel />` unconditionally; the three clerk routes were served on every
     machine; /law/tools listed "Assemble the matter's papers"; /law/templates listed the ET1 claim and the Cease and
     Desist Letter and served the matter's jurisdiction.
   - Slot: P5.18 (legal operations), slot_source: the clerk is a legal operation. Severity: medium.
   - Files: agentic_core/api/law.py, agentic_core/legal/expectations.py,
     apps/workstation-superapp/src/pages/domains/LawHub.tsx.
   - ACCEPT: test_w1742_... passes and fails with each blind below; on a production machine the three routes answer
     404 to every caller with the sentence and nothing of the clerk runs; the lists leave it out; the own install is
     unchanged.
2. Title: "The Law page's heading ('Bastion of Order'), its project card's line ('Generate a Concept, Prototype, and
   Commercialisation plan using AI') and the hand-off offered under each signed-in Law answer ('Commercialise it
   end-to-end into your own VSB IDBO enterprise') overstate what the page is".
   - Slot: P5.15, slot_source: what a page says it is. Severity: low.
   - Files: LawHub.tsx, apps/workstation-superapp/src/components/DomainTool.tsx.
   - ACCEPT: the heading reads Law with its plain line, no project card is on the page, and no Law answer offers the
     hand-off (DomainTool.test.tsx).

## Rows it closes
The two above (registered and closed in this round).

## The guard and the blinds
Guard: `integration_tests/test_lane_l_w1742.py::test_w1742_the_matter_clerk_serves_on_the_owners_own_install_only_and_the_law_page_says_plainly_what_it_is`
(legs L1 to L5), with its own copy of the spine's `client` fixture.
- ENVIRONMENT=production and sign-in on are set only by monkeypatch.
- The assembler, the approver and the bundle reader are spied, so "nothing of the clerk ran" is counted, not assumed.

Page half:
- LawHub.test.tsx, 15 tests, two new: the heading says Law and the clerk's card is drawn when the list names it; the
  list a production deployment serves draws no element of the clerk. The latter is captured with ENVIRONMENT=production
  set inside the capture process, as `tools_production`.
- DomainTool.test.tsx, 22 tests: the signed-in Law case gains "no Genesis hand-off", and a new signed-in Science case
  still has it.

Each blind was planted by hand, run, and the file's bytes restored (all restored byte for byte, checked by hash; the
guard and both page tests green after):
| Blind | Planted | Caught at |
|---|---|---|
| B0 | the base: law.py, LawHub.tsx and DomainTool.tsx as on W1741's commit | L1, no production sentence exists |
| B1 | the check dropped from /bundle | L1, /bundle served on a production machine |
| B2 | the check made only when sign-in is on | L1, sign-in off on a production machine served the clerk |
| B3 | the rule copied into law.py with os.getenv | L4, "the production rule was copied into law.py". The first run caught it at the stand-in leg instead: the guard's comment stripper, with DOTALL, let `#.*$` swallow the rest of the file, so the code check was vacuous. It was fixed and re-run red at the right leg. |
| B4 | "matter" kept in /law/tools on a production machine | L2 |
| B5 | the clerk's card drawn unconditionally | L5 |
| B6 | matter_jurisdiction kept on a production machine | L2 |
| B7 | "Bastion of Order" restored | L5 |
| V1 | the clerk's card drawn unconditionally | LawHub.test.tsx, the production-list case |
| V2 | ADVICE_SURFACE dropped from the hand-off condition | DomainTool.test.tsx, the signed-in Law case |

## Tests run (one at a time)
- `python -m pytest integration_tests/test_lane_l_w1742.py -q`: 1 passed.
- vitest, one file at a time: LawHub.test.tsx 15 passed; DomainTool.test.tsx 22 passed; StatutePanel.test.tsx 3
  passed. `tsc --noEmit` clean.
- Neighbours, run by node id in one run: the spine tests that drive or read the clerk's routes, the templates, the
  tools, /generate, LawHub, DomainTool.tsx or its test, expectations, matter_jurisdiction, MatterAssemblyPanel,
  StartProjectCTA, the old heading or the production rule, with test_w1143_no_document, test_w499, test_w909_fu399,
  test_w1014, test_w967 and test_w1692. 87 tests plus both lane guards.
  - First run: 95 passed, 1 skipped, 10 failed.
  - Seven of the ten passed when re-run in the suite's own file order. They failed only by the run's alphabetical
    order: test_w1195b leaves a stand-in ("w1195b composed") that later tests saw. The seven are test_w456, test_w485,
    test_w627, test_w631, test_w643, test_w842 and test_w1261.
  - Three were real, and fixed:
    - test_w642 named the phrases a model's disclaimer carries, and W1741's new draft sentence ("written by an AI
      model") was not among them. That pin was moved on purpose in W1741's commit, amended before any push.
    - test_w996 holds every id LawHub.test.tsx reads with ByTestId to one LawHub.tsx renders. The new case now
      finds MatterAssemblyPanel's own id by a selector.
    - test_w1106 holds StatutePanel.fixture.json's help answer to the live route. The consent row changed, so that
      answer was recaptured on a scratch store with the day pinned as the test pins it; only `expectations` changed.
  - After the fixes, test_w642, test_w996, test_w1106 and the guard pass.

## Files
- Named by the brief and touched: agentic_core/api/law.py; agentic_core/legal/expectations.py;
  apps/workstation-superapp/src/pages/domains/LawHub.tsx, LawHub.test.tsx, LawHub.fixture.json (`tools` recaptured,
  `tools_production` added); apps/workstation-superapp/src/components/DomainTool.tsx (one condition),
  DomainTool.test.tsx.
- Outside the brief: apps/workstation-superapp/src/components/StatutePanel.fixture.json, its `help` answer
  recaptured (the consent row is in it; test_w1106 holds it to the live route).
- Named by the brief and NOT touched: docs/COVERAGE_REGISTER.json (the words are above); docs/LITERAL_OUTCOMES.json
  (no new outcome word); integration_tests/test_mvp_spine.py (no pin of this round moved there; W1741's test_w642 pin
  is in W1741's commit).
- Read only: sole_trader.py, specialist.py, bundle.py, waiting.py.

## Reviews
The brief asks for two reviews (legal and security, then ordinary). They are not held in the lane; the cloud holds
them at integration. The lane's own read before committing:
- on a production-shaped app every clerk route answers 404 to every role and with sign-in off;
- the public lists carry no trace of the matter;
- the own install is unchanged;
- the matter, its parties and its folder are named in no file.
