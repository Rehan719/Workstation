# LANE-E W1733: the Care risk door composes nothing only a clinician may say, the 999 line comes first under a safeguarding answer, and the handover's own text says it is unreviewed (P5.13; FU-1886, FU-1824; FU-1900 left open)

Built in lane E (the Owner's local session) on branch `lane-e`, on top of W1732 (f442bf0d), second of round M16.
W1733 carries V45's W1582 (FU-1886), W1581 (FU-1824) and W1583 (FU-1900, left open: see below). Nothing here is
clinical advice.

## Order with the security wave
The security wave's W1718 (FU-1887, P4.2: "the score is held for a named person until it is reviewed", the Owner's
decision 14 of 2026-11-27) changes the same route, CareHub.tsx and DomainTool.tsx's field config. This round lands
first, as the brief orders: it removes the composition W1718 would otherwise have to withhold, and W1718 rebases on it.
W1718's builder should be told that the risk door now composes nothing and refuses every entry that is not a score.

## What it builds
1. THE RISK DOOR COMPOSES NOTHING (FU-1886). `POST /api/v1/care/risk-assess` no longer calls `ai_text`. The prompt
   that asked for "## Clinical Interpretation", "## Recommended Actions (prioritised, with urgency ...)", "##
   Escalation Triggers" and "Reference current clinical guidelines" is removed, not reworded. For NEWS2 the answer
   keeps its fields' shape and holds:
   - the computed score, its band, the chart's clinical response wording as `scoring.py` holds it from Chart 4, and
     the missing and implausible readings, as before;
   - the acknowledgement, on the score as before (W1098) and now in the text too;
   - a text of typed lines only, each a constant in care.py: the response wording, the acknowledgement, that nothing
     interprets the score ("no diagnosis, triage, escalation or care action is composed"), the emergency line
     ("If anyone is in immediate danger, call 999 now."), and NOT_REVIEWED last (clause 6);
   - provenance `served_by "none"`, `composed False`, `no_reply_evidence()` and the tool's tier through
     `review_said()`, as the child-concern answer has (W1185, W1186);
   - `composed: false` with its basis.

   A clinical context sent is not read: the answer says so in one typed sentence and does not echo it, and the page
   no longer asks for one. The disclaimer keeps W642's rule: the score's claim follows whether a score was computed.
2. EACH ENTRY TO ITS OWN DOOR. An entry that is not a score is refused at the risk door with 409 and the route to its
   own form:
   - the three frames (dementia_care, mental_health, discharge) to `POST /api/v1/care/care-plan`, the organiser;
   - the safeguarding entry to `POST /api/v1/care/safeguarding`, which asks who the concern is about and the
     jurisdiction, with the 999 line.

   The catalogue (`GET /api/v1/care/tools`) gives each entry `door` and `door_said`; a withheld or retired entry has
   no door. The unknown-tool refusal names the risk door's tools. On the Care page the risk tab offers only what the
   catalogue says is used through the risk door (NEWS2), and its description says nothing is composed.
3. THE HANDOVER'S TEXT ENDS WITH NOT_REVIEWED (clause 6), as the risk and safeguarding texts do. The text is what is
   copied, saved and downloaded (DomainTool's `withDisclosures` builds those from it).
4. THE 999 LINE FIRST (FU-1824). DomainTool gains `emergencyFirst`. With it, the answer's text is drawn first, and
   the provenance badge, the tier box and the notes (renderExtra, the compliance chip, served identity, floor note,
   external-AI line, profile note) after it, in `domain-after-text`. CareHub sets it on the safeguarding form only;
   every other form keeps today's order.
   - The badge is built once (`provBadge`) and drawn either in the header or after the text.
   - The rest stays where it was in the source, inside one block that returns the order. The pins on its literals
     (W488's `{resultIsJson && refinedText === null ? (`, W1003's renderExtra-before-text order, W439's
     `provenanceBadge(effectiveProv.served_by, provExternal)`) hold unchanged.
5. FU-1900 LEFT OPEN. The brief puts it last, "only once the two above are green", and leaves it open if the day runs
   out; see "Left open" below.

## The one list's urgent routes
The brief's scope 1 asks for "the route to the health service's own pages (the urgent routes the one list already
carries)". The one list (agentic_core/legal/urgent.py) carries three situations: danger from a person, no safe place
tonight, and a hearing or deadline within days. None is a health service route, and no health service page is a row
of the register of sources. So the risk answer gives only the emergency line Care already types elsewhere ("call 999"),
and names no health service page it has not read. The row below asks for those pages to be read first.

## Rows it would register (the cloud registers them at integration)
- Title: "The Care risk door names no health service page: none is a row of the register of sources, so its answer
  gives only the 999 line"
  - Why: W1733 removed the composition from the risk door. The brief's scope 1 asks for the route to the health
    service's own pages, which the one list of urgent routes does not carry (it holds three legal situations). A
    page is named only once it is read at its publisher's page and is a row of the register.
  - Slot: P5.13. Severity: low.
  - Files: agentic_core/api/care.py, docs/SOURCES.json.
  - ACCEPT: the risk answer names the health service's urgent pages (for example its 111 and 999 guidance), each a
    current row of the register read at its publisher's page, said with its read date as the rows are; a guard drives
    the answer and fails with a row removed.

## Rows it closes (the cloud closes them at integration)
- "The Care risk door asks a model for a clinical interpretation, prioritised actions with urgency, escalation
  triggers and current clinical guidelines, and composes the catalogue's safeguarding entry with none of the
  safeguarding form's checks" (FU-1886). Close note: W1733 removed the prompt. The risk door computes NEWS2 and
  composes nothing, its text typed lines only with NOT_REVIEWED. The frames and the safeguarding entry are refused
  there with 409 and their own form's route, and the catalogue says each entry's door.
- "Under a safeguarding answer the tier box and the provenance badge are drawn above the emergency line, the first
  thing a person reporting a concern is to read" (FU-1824). Close note: W1733's DomainTool `emergencyFirst`, set on
  the safeguarding form. The text, which opens with the 999 line, is drawn before the badge and the tier box. This is
  pinned by document order in CareHub.test.tsx from a captured adult answer, and every other form keeps its order
  (pinned under the handover).

## Left open, with a dated note
- FU-1900 ("Five Care texts type a source row's read date instead of reading it from the register, so a re-read
  leaves them saying the earlier date") stays open. Dated note for the register, 2026-11-29, W1733 (lane E): not
  built; the brief places it last and lets it stay open when the day runs out. What is left:
  - The five texts are care.py's MUST standard (2026-10-12), the dementia entry's standard (2026-11-19) and
    CHILDRENS_ROUTE (2026-10-12), and scoring.py's FALLS_RETIRED and WITHHELD_ON_TERMS['must'] (2026-10-12).
  - Each is to read its page, date and words from its row when the answer is made, as `_sources_now` does.
  - CHILDRENS_ROUTE, ADULT_ROUTE_ONLY and CHILD_CONCERN are module constants that several spine tests read by name,
    so they become functions with their callers moved on purpose. The safeguarding text keeps its words and its 999
    line first.
  - test_w1122's comparison of K06 with the live entry is changed on purpose to leave out the read date. The frozen
    calibration set's cases stay as they are.

## Coverage rows
None new. The Care tools' coverage rows are not on this base's lane scope, and the lane leaves
scripts/coverage_register.py unchanged (cloud ruling 1).

## The guard and the blinds
Guard: `integration_tests/test_lane_e_w1733.py::test_w1733_the_care_risk_door_composes_nothing_only_a_clinician_may_say_and_the_999_line_comes_first`
(legs a, b, c, d), with its own copy of the spine's `client` fixture. The stand-in model answers whatever it is asked;
its canary marks its words, and every call to it is counted.
- Leg (d) calls the spine's own checker,
  `test_care_the_early_warning_score_matches_its_chart_at_every_boundary` (the 47 cases), and does not copy it.
- Page half: `apps/workstation-superapp/src/pages/domains/CareHub.test.tsx`, 24 tests. Three are new:
  - the 999 line before the tier box and the badge, from a captured adult safeguarding answer;
  - the score block first, with the text the typed lines only;
  - the handover keeping its order, and its text ending with NOT_REVIEWED.

  One is changed on purpose: the risk select offers only the risk door's entries.
- Fixture: CareHub.fixture.json, recaptured by the lane's capture script on a scratch store with made-up inputs.
  - `tools`, `news2` and `news2_partial` were replaced; `safeguarding_adult` and `handover` were added.
  - Every other key is as it was captured. `handover_uncalibrated` is W1102's capture under an uncalibrated review
    record and predates the handover's NOT_REVIEWED line; it is used only for the tier lines.

Each blind was planted by hand, run, and the file's bytes restored (all restored byte for byte, checked by hash;
the guard and the page test green after):
| Blind | Planted | Caught at |
|---|---|---|
| B0 | the base: care.py as on W1732's commit | (a), the stand-in was called |
| B1 | the prompt restored: the risk door asks a model again | (a), the stand-in was called |
| B2 | a composed section heading in the risk text | (a), "Clinical Interpretation" is in the answer |
| B3 | NOT_REVIEWED dropped from the risk text | (a), the text does not end with it |
| B4 | the risk answer's provenance says the floor served it | (a), served_by is not "none" |
| B5 | the safeguarding entry let through the risk door | (b), a 200 for the safeguarding entry |
| B6 | the catalogue's door sentence dropped | (b), no `door_said` |
| B7 | NOT_REVIEWED dropped from the handover | (c) |
| B8 | a NEWS2 boundary moved (respiration 21 scores 1) | (d), the spine's 47-case checker |
| V1 | the tier box and the badge drawn first under a safeguarding answer | CareHub.test.tsx, the 999-line order test |
| V2 | the safeguarding form drawn without the text first | CareHub.test.tsx, the 999-line order test |
| V3 | the risk select offering the frames again | CareHub.test.tsx, the risk select test |
| V4 | every answer's text drawn before its notes | CareHub.test.tsx, the NEWS2 and handover order tests |

## Tests run (one at a time)
- `python -m pytest integration_tests/test_lane_e_w1733.py -q`: 1 passed.
- vitest, one file at a time: CareHub.test.tsx 24 passed; DomainTool.test.tsx 21 passed.
- TypeScript: `tsc --noEmit` clean. It was run as the repository's own `node_modules/typescript/bin/tsc`, since
  `npx tsc` in the lane's worktree reached a package of that name that is not the compiler.
- Neighbours: the spine tests that drive /risk-assess or /handover, read CareHub.tsx, CareHub.test.tsx,
  CareHub.fixture.json or DomainTool.tsx, or name care_risk_assess, care_handover or /care/tools, with
  test_w1143_no_document, test_w499, test_w909_fu399, test_w1014 and test_w868: 95 collected, run by node id in
  one run.
  - First run: 15 failed. Fourteen were the pins below; the fifteenth was W1732's guard, which spelled the
    pronouns in a regex that test_w1143 reads as pronouns. That was fixed in W1732's commit, which was amended
    before any push.
  - After the moves, the 15 passed, and the whole set again: 97 collected with the two lane guards: 95 passed, 1 skipped and 1 failed, test_w789, which caught that the risk tab's description had lost the true sentence "MUST and Waterlow are withheld on their owners' terms". The sentence is back, and test_w789 and CareHub.test.tsx pass again.

## Files
- Named by the brief and touched: agentic_core/api/care.py; apps/workstation-superapp/src/components/DomainTool.tsx;
  apps/workstation-superapp/src/pages/domains/CareHub.tsx (CRLF kept), CareHub.test.tsx, CareHub.fixture.json.
- Named by the brief and NOT touched: agentic_core/care/scoring.py (FU-1900 not built);
  integration_tests/test_mvp_spine.py for the guard (it is in its own file).
- Spine tests changed on purpose: fourteen pins, each with a dated "CHANGED ON PURPOSE by W1733" comment saying what it holds now:
  test_care_the_falls_count_is_retired_and_the_safeguarding_form_is_the_adult_route_for_england (the risk door sends
  no prompt); test_domain_tools_reachable_in_house (an answer nothing composed states no posture: served_by "none");
  test_p3a_r1_a_refusal_or_a_count_says_what_happened (nothing a person typed reaches a call at the risk door);
  test_w1098 (the frames are refused with their own form's route); test_w1100 (three Care routes compose, not four);
  test_w1171 (care.py has three composing calls, each naming the person's words); test_w457 (no prompt; a frame is
  refused); test_w642 (an answer nothing composed makes no AI claim, a model serving or not); test_w825 (the risk
  select equals the catalogue's risk-door entries); test_w859 (two places: the risk door sends no instruction and no
  material); test_w925 (a route that composes nothing declares its tool when it says the tier through review_said);
  test_w952 (two places: no call is logged for the risk door, and what it was sent is still searched for in every
  store). test_w656 and test_w679 hold unchanged: the select's label keeps its "news2 computes a score" form, and the
  unknown-tool refusal keeps "The tools are:".

## Reviews
The brief asks for two reviews (care, then ordinary); they are not held in the lane, and the cloud holds them at
integration. The lane's own read before committing:
- nothing in the risk door composes;
- no NEWS2 boundary moved;
- no case of the frozen set or held run changed;
- the 999 line is never folded;
- no child's concern reaches a model.
