# LANE-L W1741: the three Law forms give general information; the research form never applies the law to a person's facts or recommends a step, the analyser explains what clauses of a kind commonly mean and what to ask a solicitor, and no form's words overstate what composes it (P5.15, P5.18)

Built in lane L (the Owner's local session) on branch `lane-l`, on top of round M32 (W1811, 63a939a0). First of round
M13 (W1741, W1742, W1743). Nothing here is legal advice.

## Base and order
The brief wants W1730 (the records wave: law.py's two routed research branches, FU-1827) beneath this round. This
base (main-l1fsqo at 2cfaca8a plus M32) does not hold W1730, so the round is built on the tree as it is. Untouched,
so W1730 rebases cleanly:
- law.py's two routed branches of `legal_research`: the own-case branch (`if _routed874:` and its return) and the
  regulated-subject branch (`if _bound1167:` and its return);
- the screens' calls above them (`own_case_route(req.question, req.context)`, `boundaries.route(...)`).

The edits begin at the composed branch's prompt. The answer keys added (`context_basis`, `help_from_a_person`) are
in the composed branch only.

## What it builds
1. RESEARCH: GENERAL INFORMATION (row 1). The composed branch's prompt is built from one constant,
   `RESEARCH_HEADINGS`:
   - the question in general terms;
   - the law that may bear on it (a statute or case named only with its exact title, otherwise said to need
     checking);
   - how it generally works;
   - what the general law does not settle;
   - options people in this position commonly have (never which one, never a plan);
   - time limits (one may apply; check today at the official source; never a period from memory);
   - where to get help from a person.

   `RESEARCH_INSTRUCTION`: do not apply the law to anyone's facts, do not say what anyone should do, recommend
   nothing. `FACTS_INSTRUCTION`: if the question describes a particular person's situation, say first that this gives
   general information only, then answer in general terms. No probability, forecast or confidence figure, and never
   what a court or tribunal would decide.
2. THE FACTS FIELD (question 1, as recommended). The page no longer asks for "Context / facts". The route keeps
   `context` in its request model (the fabric's registration and test_w1186 read the fields). The own-case and
   regulated-subject screens still read it, but it is never passed to the composer. The composed answer says so:
   `context_basis` is "read only to decide whether the question is routed to people; not given to the model".
3. EVERY COMPOSED ANSWER CARRIES THE ROUTES TO HELP. The composed research answer and the analyser's answer carry
   `help_from_a_person`: `directory.rows(HELP_FROM_A_PERSON)`, built as `own_case_route` builds its list, each place
   with its nations and the day read. It is under its own key, never `routed_to_people`. LawHub draws it under each
   answer ("Help from a person", with `placeSaid`). The urgent routes stay first in every research answer.
4. THE ANALYSER (row 2; question 2, kept and recast). Its prompt is built from `ANALYSE_HEADINGS`:
   - what kind of document this appears to be (no view on validity, enforceability or fairness);
   - its clauses and what clauses of this kind commonly mean (a table; never whether a clause is good, risky, fair
     or enforceable);
   - questions to take to a solicitor (questions only: no answer, no advice on what to do, no proposed wording; a
     question may ask whether something documents of this kind often contain is absent);
   - where to get help from a person.

   `ANALYSE_INSTRUCTION` says it does not assess the document, its risks or what to do: it does not grade it, does
   not say whether it complies, and proposes no position and no wording. The four focus ids stay, each recast:
   negotiation is now "the kinds of clause commonly discussed before signing, put as questions". The page's default
   focus is 'general', with plain option labels. MATERIAL_SLOT, DOCUMENT_LIMIT, the part-read sentence and the
   authorities screen are unchanged.
5. THE ANSWERS' OWN SENTENCES.
   - With a model: `RESEARCH_SAID` and `ANALYSE_SAID` say general information (or explanation), written by an AI
     model, reviewed by no person; does not apply the law to anyone's situation (or does not assess this document,
     its risks or what to do); not legal advice; take it to a solicitor or the places listed. "On this machine" is not
     said.
   - With the floor: `_floor_said()` builds one sentence per form from that form's headings, each keeping "NO legal
     research or analysis was performed". The research sentence keeps the name `_FLOOR_LAW` (expectations.py's
     accuracy row resolves `agentic_core.api.law:_FLOOR_LAW`). The analyser's is `_FLOOR_ANALYSE` and names no
     'Relevant Law'. /law/tools serves each form's own.
6. THE METHOD WORD. "method" is now `RESEARCH_METHOD`, "general information"; it was "IRAC". Its pins moved on
   purpose (below).
7. THE FORMS' WORDS (row 3; question 3, as recommended).
   - LawHub.tsx's three descriptions say plainly what each form does and does not do, opening alike: "With a model
     serving, an AI model ...". None says "own AI", "composes", "full document", "recommendations", "practical
     steps" or "next actions".
   - toolRegistry.ts titles: "General legal information" (was "Legal Research (IRAC)") and "What a document's clauses
     commonly mean" (was "Legal Document Analyser"); "Legal Document Drafter" stays. The descriptions are plain.
   - The analyser's button reads "Explain the document".
8. THE DRAFTER'S INSTRUCTIONS. "legally sound" and "comprehensive" leave the prompts. Each asks for "a first draft,
   for a solicitor's review", and the generic one for "the usual clauses of a document of its kind"; customisable
   fields stay in [SQUARE BRACKETS]. The closing line is "Write the draft now, in Markdown, with headings and numbered
   clauses." `_DRAFT_CLAIM` is "This draft was written by an AI model as a starting point only."; `_DRAFT_SAFETY` is
   unchanged. No template was added, removed, held or released, and every refusal is unchanged.
9. COVERAGE (scope 9). Per cloud ruling 1, docs/COVERAGE_REGISTER.json is not edited in the lane. The words for its
   rows, to set at integration:
   - law-research: subject "General legal information on a question, never the law applied to a person's facts";
     today: "the research form gives general information (the law that may bear on a question, how it generally
     works, what it does not settle, the options people commonly have, time limits and where to get help); it never
     applies the law to anyone's facts or says what anyone should do; its context field is read only by the routing
     screens; every composed answer carries the help list".
   - law-analyse: subject "What a document's clauses commonly mean, and questions for a solicitor"; today: "the
     analyser explains in general terms what clauses of the kind commonly mean and lists questions to take to a
     solicitor; it does not assess the document, its risks or what to do, and proposes no position or wording".
10. CAPTURES. LawHub.fixture.json was recaptured by the lane's capture script, on a scratch store with the floor
    serving:
    - `tools` was replaced (the analyser's sentence changed);
    - `research_composed` and `analyse_composed` were added;
    - every other key is as it was.

## Rows it would register (the cloud registers them at integration, then closes them)
1. Title: "The Legal Research form asks a model to apply the law to the facts a person gives and to recommend next
   steps, so a question about one's own case written in the third person or another language gets an answer shaped
   like advice".
   - Why: the research prompt asked for "Application (apply the law to the facts; reason through both sides)",
     "Practical Considerations (steps to take, ...)" and "Recommended Next Steps", and passed the form's context to
     the model as "Context:"; the own-case screen recognises first-person questions only.
   - Slot: P5.15 (its RELEASE ruling); slot_source: P5.11, the Law pages' item, is done. Severity: medium.
   - Files: agentic_core/api/law.py, apps/workstation-superapp/src/pages/domains/LawHub.tsx.
   - ACCEPT: test_w1741_... passes and fails with each blind below; the research prompt holds the
     general-information and facts instructions and none of the advice headings, and the context never reaches the
     model.
2. Title: "The Legal Document Analyser asks a model to grade a person's own contract's risks, list its missing
   provisions, recommend changes and suggest counterproposals".
   - Why: the analyse prompt's sections (Legal Risks with severity HIGH/MEDIUM/LOW, Missing Provisions,
     Recommendations, Red Flags) and the negotiation focus ("suggested counterproposals"); its no-model sentence
     named 'Relevant Law' and 'Conclusion' headings it does not have.
   - Slot: P5.15 (as row 1). Severity: medium. Files: agentic_core/api/law.py, LawHub.tsx.
   - ACCEPT: for each focus the prompt holds none of the grading words and asks for questions to take to a solicitor;
     the floor's sentence names only the analyser's headings.
3. Title: "The Law forms' descriptions and the drafter's instructions overstate what composes an answer: 'Workstation's
   own AI composes', 'drafts the full document', 'legally sound', 'comprehensive'".
   - Slot: P5.15 (as row 1). Severity: low.
   - Files: LawHub.tsx, apps/workstation-superapp/src/lib/toolRegistry.ts, agentic_core/api/law.py.
   - ACCEPT: the page and the registry carry none of the phrases; the drafter's prompts ask for a first draft for a
     solicitor's review.

## Rows it closes
The three above (registered and closed in this round).

## The guard and the blinds
Guard: `integration_tests/test_lane_l_w1741.py::test_w1741_the_law_forms_give_general_information_and_never_apply_the_law_to_a_persons_facts`
(legs L1 to L7), with its own copy of the spine's `client` fixture. The model is stood in by a capture of the prompt it
is sent; AI_DISABLE_LOCAL=1 for the floor's legs.

Page half: `apps/workstation-superapp/src/pages/domains/LawHub.test.tsx`, 13 tests, two of them new:
- the composed research answer, with its urgent routes first and the help list under it, and no facts field;
- the analyser defaulting to the general focus with plain labels, its answer carrying the help list, and no "own AI"
  on the page.

Each blind was planted by hand, run, and the file's bytes restored (all restored byte for byte, checked by hash;
the guard and the page test green after):
| Blind | Planted | Caught at |
|---|---|---|
| B0 | the base: law.py, LawHub.tsx and toolRegistry.ts as on W1811's commit | L1, the prompt asks to apply the law to the facts |
| B1 | "## Recommended Next Steps" put back in the research prompt | L1 |
| B2 | the form's context passed to the research prompt again | L1, "the form's context reached the model". The first plant was a syntax error, which proves nothing, and was re-planted as valid code. |
| B3 | "suggested counterproposals" restored in the negotiation focus | L3 |
| B4 | the help list dropped from the analyser's answer | L4 |
| B5 | the analyser's no-model sentence pointed back at _FLOOR_LAW, in its answer and in /law/tools | L5, it names headings the analyser does not have |
| B6 | "legally sound" restored in the NDA's prompt | L6 |
| B7 | "Workstation's own AI composes" restored in the research description | L7 |
| B8 | the facts field restored on the research form | L7 |
| V1 | the research answer's help list not drawn | LawHub.test.tsx, the composed research case |
| V2 | the analyser's focus defaulting to risk | LawHub.test.tsx, the analyser case |
| V3 | "own AI" restored in the analyser's description | LawHub.test.tsx, the analyser case |

## Tests run (one at a time)
- `python -m pytest integration_tests/test_lane_l_w1741.py -q`: 1 passed.
- vitest, one file: LawHub.test.tsx 13 passed. TypeScript: `tsc --noEmit` clean.
- Neighbours, run by node id in one run: the spine tests that drive /law/research, /law/analyse, /law/generate or
  /law/tools, read LawHub or toolRegistry, or name law.py, the three agents, expectations or _DRAFT_CLAIM, with
  test_w1143_no_document, test_w499, test_w909_fu399, test_w1014, test_w967 and test_w966. 50 tests.
  - First run: 11 failed. The pins moved on purpose (below) account for most.
  - Three caught changes of mine, fixed in the change, not in the test:
    - test_w470 parses each `form(...)` of the registry by its quotes, and my analyser title held an escaped
      apostrophe. The title is now "What the clauses of a document commonly mean".
    - test_w1684 reads "It is not legal advice - consult a qualified solicitor." whole in law.py. The floor's
      sentence is now built with it as one literal.
    - test_w1255 holds the analyser's button label "Analyse document", which is kept.
  - test_w1163 holds LawHub.tsx to one `placeSaid(` call. The routed list and the new help list are now one
    component, `HelpFromAPerson`, and its checked line keeps the id `law-routed-checked`.
  - test_w498, a Religion test, failed only by the order of the run: the node ids ran alphabetically, so test_w1195b
    ran first and left a stand-in that test_w498 then saw. In the suite's own order test_w498 runs first. It passes
    on its own, and W1741 touches nothing it reads.
  - After the fixes: the 11, test_law_research_contract and the guard passed. The whole set again, test_w498 apart:
    51 passed (the 49, test_law_research_contract and the guard).

## Files
- Named by the brief and touched: agentic_core/api/law.py; apps/workstation-superapp/src/pages/domains/LawHub.tsx,
  LawHub.test.tsx, LawHub.fixture.json; apps/workstation-superapp/src/lib/toolRegistry.ts;
  integration_tests/test_mvp_spine.py (pins moved on purpose; the guard is in its own file).
- Spine tests changed on purpose, each with a dated "CHANGED ON PURPOSE by W1741" comment:
  - the method word "IRAC" becomes "general information" in test_law_research_contract, test_w874,
    test_w1165, test_w1167 and test_w1170 (five pins);
  - test_w866: the three descriptions' shared opening is now "With a model serving, an AI model" (count 3), and
    "With a model serving, Workstation" is gone;
  - test_law_a_filing_shaped_document_has_one_door_and_no_prompt_claims_a_role_or_a_forecast: a prompt may name a
    solicitor as the person to take questions or a draft to; what stays banned is a role claimed ("you are a", "as a
    solicitor", "experienced solicitor", "barrister");
  - test_w874: the routed people are drawn by the shared `HelpFromAPerson` (`places.map(`), no longer by an inline
    `r.routed_to_people.map(`.
  - test_w642: "written by an AI model" joins the phrases a model-served answer's disclaimer carries (the drafter's
    `_DRAFT_CLAIM` now says what wrote the draft in those words). It was found by W1742's neighbour run and amended
    into this commit before any push; the floor's sentences still carry none of the phrases.
- Named by the brief and NOT touched: docs/COVERAGE_REGISTER.json (cloud ruling 1: the words are above);
  docs/FOLLOWUPS.json (the rows are above).
- Read, not edited: legal/own_case.py, boundaries.py, urgent.py, directory.py, api/where_help.py, _ai_provenance.py,
  ai/native/engine.py, api/resource_fabric.py.

## Reviews
The brief asks for two reviews (legal first, then ordinary). They are not held in the lane; the cloud holds them at
integration. The lane's own read before committing:
- no prompt asks for the law applied to facts, a recommendation, a grade, a proposed wording or a forecast;
- the urgent routes and both routings are unchanged;
- no review is claimed to exist;
- no new statement of what an Act says.

## After M35: a pin found by E-M41's neighbours (29 Nov, a second commit for this brief)
test_w680 ("a person's material travels as marked data through two untouched-looking doors") was not among this
round's neighbours. It failed on lane-e's merged tree for W1827, and on lane-l too.
- It held that the document form's own sections come after the material, by its first heading before W1741:
  '## Executive Summary'.
- W1741 made the form's sections what clauses of its kind commonly mean, so the first is ANALYSE_HEADINGS[0].
- The pin is moved on purpose and dated, to that heading as the prompt says it. Nothing else changed.
- TESTS RUN: the 29 spine tests that drive the Law research or document routes, or read their prompts (test_w449, w554, w557, w558, w618, w619, w627, w637, w640, w662, w680, w794, w842, w866, w873, w874, w1163, w1165, w1167, w1170, w1179, w1181, w1183, w1508 and their neighbours by name), with the W1741 guard: 27 passed, 1 skipped. test_w680 passed with the pin moved. test_w554 and test_w558 failed in this checkout's own test store (data/_test_store), whose observation and consumption records are at their caps from earlier runs, so a new record does not raise the count. On a scratch store (DATA_DIR, WORKSTATION_DATA_DIR and WORKSTATION_UEG_PATH set to it), both passed. Nothing in the repository's data/ was touched.
