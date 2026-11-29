# DRAFT - FOR THE OWNER'S AND THE SOLICITOR'S REVIEW; NOT A COMPLETED ASSESSMENT

## Data protection impact assessment: health-related wellbeing entries (P5.8, clause 3)

Drafted 2026-11-28 by round W1756 (inside merged round M01), for the Owner and the solicitor of the Owner's engagement
(FU-1817) to review, as the Owner ruled on 2026-11-22 (P5.8, recorded in docs/FABLE_DELIVERY_PROMPT.md) and on
2026-11-27, decision 15 (the wellbeing record waits for this assessment and for the solicitor). It is research
written for a review, not legal advice, and it decides nothing: every lawful basis, condition, retention period and
outcome below is a question. It follows the seven steps of the ICO's guidance, in the ICO's order. Each statement of
law cites the row of docs/SOURCES.json it rests on, in square brackets after the word row; each fact about the platform cites the file it
was read in. Nothing here is built: no health field and no wellbeing record exist in the tree, and this round adds
none.

How it was read: the ICO's DPIA pages (the guidance's overview, when one is needed and how to do one) and
the legislation.gov.uk text of UK GDPR Articles 9 and 35 and of the Data Protection Act 2018, Schedule 1, were read on
2026-11-28 by this round, each entered as a row of docs/SOURCES.json with that date [row: uk-gdpr-article-9]
[row: uk-gdpr-article-35] [row: dpa-2018-schedule-1]. The ICO's page says its DPIA
guidance is under review because of the changes the Data (Use and Access) Act 2025 makes [row: ico-dpia-how]
[row: ico-duaa-2025]; a statement here may need re-reading once the ICO's revised guidance is published (a question
for the solicitor below).

## Step 1: the need for a DPIA

- What the law says: UK GDPR Article 35(1) requires an assessment before processing that is likely to result in a high
  risk to the rights and freedoms of natural persons, in particular using new technologies, taking into account the
  nature, scope, context and purposes of the processing [row: uk-gdpr-article-35]. Article 35(3)(b) names processing
  on a large scale of the special categories of data referred to in Article 9(1) [row: uk-gdpr-article-35]. Article
  9(1) lists data concerning health among those special categories [row: uk-gdpr-article-9].
- What the ICO says: the ICO lists nine criteria from the European guidelines that may indicate high risk, among them
  sensitive data or data of a highly personal nature, data concerning vulnerable data subjects, and innovative use or
  new technological solutions; in most cases two of them together indicate that a DPIA is needed, and where in doubt
  the ICO strongly recommends one [row: ico-dpia-when] [row: ico-dpia-how].
- The platform's position: the Owner has already ruled that a DPIA comes first (P5.8's BOUNDARY: health-related
  entries are special-category personal data and need a data protection impact assessment first; the ruling of
  2026-11-22), so this step records why, and does not decide whether one is legally required. Whether this processing
  is "large scale" is a question for the solicitor; at the start it would hold the Owner's own entries and, later,
  those of invited people (P4.2).

## Step 2: the processing

- Nature: a person writes, in their own words, about their own week and workload, which may mention their health; the
  record is readable by that person and by nobody else unless the person shares an entry; it is never a score, never a
  figure about a named person, and never read by a model to judge anyone (P5.8 clause 3, ruling A.9.5, in
  docs/FABLE_DELIVERY_PROMPT.md). Round W1802 is briefed to build the record without any health field, as a new route
  module (agentic_core/api/wellbeing.py, not yet in the tree) and a page of the person's own.
- Scope: the people are the Owner and, once the invited stage opens, invited people only (P4.2); no record of a real
  person other than the Owner is held until sign-in is on and the readiness work has landed (P5.8's BOUNDARY). With
  sign-in off any caller can read any owner's record, so the clause is built only with sign-in on (P5.8 clause 3).
- Context: the platform runs on the Owner's own machine and, after the deploy, on the Owner's release machine (P4.5);
  a person's records are scoped to their account by the sign-in code (agentic_core/auth/core.py). Children: no real
  child's account exists; child accounts are to be built and, by the Owner's ruling of 2026-11-28, are on for review
  with made-up children only, and the children's tools are held from the public behind their gate (P5.21,
  agentic_core/api/qep_children.py).
- Purpose: to let a person keep a private note of their own week, for their own use; no other purpose is planned.
- Who reads it: the person; another person only if the person shares an entry. An administrator's access to the store
  on the machine is a question below.
- Where it is kept: in the platform's data store on the machine that serves it (the per-person stores under the data
  root, as agentic_core/api/user_workspace.py keeps a person's own workspace); the retention register (docs/
  RETENTION_REGISTER.json, round W1716) is to come and will list it.
- How long: not decided: the Owner's, after the solicitor, as the retention register is to mark every period.
- The facts file the privacy notice reads (docs/PRIVACY_FACTS.json, round W1746) is to come; until it lands, the
  facts here are read from the files named.

## Step 3: consultation

- None yet. The solicitor of the Owner's engagement (FU-1817) is asked to review this draft; the engagement's scope was
  asked on 2026-11-28 to include a short look at a DPIA.
- Whether the people who would write such entries should be asked their views, and how (the ICO says to seek and
  document their views unless there is a good reason not to [row: ico-dpia-how]): a question for the Owner and the
  solicitor.
- No processor is named for this record: it is kept on the machine that serves the platform, and no model reads it.

## Step 4: necessity and proportionality

Each is a QUESTION for the solicitor; nothing is decided here.
- Which lawful basis under UK GDPR would apply to a person's own wellbeing record? (The ICO's step 4 asks a
  DPIA to record it [row: ico-dpia-how].)
- Which condition under Article 9(2) would apply to health-related entries, for example the data subject's explicit
  consent under Article 9(2)(a) [row: uk-gdpr-article-9], and does any condition in the Data Protection Act 2018,
  Schedule 1, bear on it [row: dpa-2018-schedule-1]?
- Is a record with no health field at all (as W1802 builds it) enough for the purpose, so that health-related entries
  are not needed? The ICO asks whether there is another reasonable way to achieve the same result [row: ico-dpia-how].
- How is function creep prevented, data minimised and the person told what is kept (the privacy notice draft, the
  solicitor's)?
- How long is a record kept, and what happens to it when the person deletes their account (the erasure drill, round
  W1717)?

## Step 5: the risks

The ICO asks for both the likelihood and the severity of each possible harm, and shows a structured matrix of the two
[row: ico-dpia-how]; the matrix itself is a picture whose words were not read as text, so the words here (remote,
possible, probable; minimal, significant, severe) are the drafter's, JUDGED BY THE DRAFTER and labelled so; the
solicitor and the Owner judge them again.
- R1 another person reads a person's entry (a fault in the per-person scoping, or a page left open across another
  tab's sign-in): drafter's judgement: possible, severe.
- R2 an entry is read by a model, or sent to an outside AI provider: drafter's judgement: remote while the record is
  never read by a model and the external switch is off; severe if it happened.
- R3 a score or a figure about a named person is derived from entries: drafter's judgement: remote (ruling A.9.5),
  severe.
- R4 an entry outlives the person's wish to delete it: drafter's judgement: possible until the erasure drill covers the
  store, significant.
- R5 a child writes an entry: drafter's judgement: remote while no real child's account exists (child accounts are
  on for review with made-up children only), severe.
- R6 the machine holding the store is lost or reached by someone else: drafter's judgement: possible, severe.

## Step 6: the measures

Each with the file that would hold it; none is built by this round.
- The person-only read, every other caller refused as for a record that does not exist: W1802 (agentic_core/api/
  wellbeing.py, to come), under the sign-in code (agentic_core/auth/core.py), and the isolation census (round W1719).
  For R1; a page left open across another tab's sign-in: round W1750.
- No model reading, and no outside provider: the record is in no model's input; the external switch stays off
  (agentic_core/ai/native/model_resource.py, external_allowed()). For R2.
- No score and no figure about a named person: a guard on W1802's route. For R3.
- Sign-in on before any real person's record: P4.1 and P5.8's BOUNDARY. For R1 and R5.
- Erasure and export: the erasure drill (round W1717, agentic_core/auth/erase_person.py, to come) and the person's
  own export. For R4.
- No health field until the review below: W1802 builds the record without one. For every risk.
- The release machine's daily disk snapshot and its drilled restore (docs/DEPLOYMENT.md): for R6; whether more is
  needed (encryption at rest, who holds the machine's access) is a question for the solicitor.

## Step 7: sign-off and outcomes

- Measures approved by: (blank, the Owner's).
- Residual risks approved by: (blank, the Owner's).
- Whether the ICO must be consulted before the processing (the ICO says a high risk that remains after the measures
  is consulted on first [row: ico-dpia-how]): a question for the solicitor.
- DPO: none appointed; the Owner is a sole trader. Whether one is needed is a question for the solicitor.
- Comments of the solicitor: (blank).
- Next review: when the ICO's revised guidance is published, and before any health-related entry is built.

## The platform's other processing, screened as questions

Each is listed with its facts and its files, and ends with the question the solicitor is asked; no conclusion is
drawn. The ICO's list of processing likely to result in high risk includes innovative technology such as AI, the
targeting of children or other vulnerable people, and tracking [row: ico-dpia-when].
- The optional outside AI provider (agentic_core/ai/native/model_resource.py; the external switch off by the Owner's
  rulings): a request may leave the machine for a provider possibly outside the UK once the switch is on, and religion,
  care and children's material stay on the platform (P4.2). Does sending a request to that provider need a DPIA or a
  transfer assessment, and is it covered by the engagement's fixed scope?
- The religious-data opt-in (round W1729; agentic_core/religious_domain/api.py): religious beliefs are a special
  category under Article 9(1) [row: uk-gdpr-article-9], and a learner's progress is kept only after the opt-in. Does
  the opt-in's record, and a dated consent kept without content after deletion, need its own DPIA?
- The children's tools held behind the gate (P5.21; agentic_core/api/qep_children.py and
  agentic_core/religious_domain/approval_pack.py), now to be built, calibrated and reviewed with made-up children only
  (the Owner's ruling of 2026-11-28): which assessment does a later public release of a child's account need?
- The request log (round W1746; agentic_core/access_log.py, to come): the server's log of each request, its network
  address cut short. Does the log, as measured, need a DPIA?
- The Care tools' answers (agentic_core/api/care.py, agentic_core/care/scoring.py): a clinical score in someone's
  direct care is held for a named person (round W1718). Does any Care answer process data concerning health in a way
  that needs a DPIA?
