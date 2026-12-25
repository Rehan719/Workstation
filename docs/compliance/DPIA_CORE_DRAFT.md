# DRAFT - not advice, not a professional's view

> DRAFT — prepared by the platform's AI for a qualified professional's review; not legal advice; not approved; not in force

## The data protection impact assessment's core (FU-3245; one of the six bodies of the solicitor's pack)

Written 2026-12-25 by round G137c on the Owner's ruling of that day ("follow recommendations": the six compliance
drafts written as clearly marked drafts, so the solicitor reviews drafts rather than blank pages). It is one of the
bodies of the solicitor's outside-review pack [file: docs/assurance/outside_review/pack-solicitor.md]. It decides
nothing: every lawful basis, condition, retention period and outcome below is a question for the professional.

How to read it. Every statement about the platform cites, in square brackets after the word file, the file of the
repository it is read from. Every statement about the law cites, after the word row, a row of docs/SOURCES.json read
with a date [file: docs/SOURCES.json]. Where the records are silent the draft says "not stated in the records — for
the professional to answer". The jurisdiction is the UK. Customers are adults only:
the eight holds the children's code row names (H01, H02, H03, H17, H21, H24, H58 and H63) are held at
launch (decision E1), and the launch is adults only (decision E2) [file: docs/REGULATORY_APPLICABILITY.json]
[file: docs/HOLDS_REGISTER.json]; nothing this draft describes opens them.

## Standing notes (the 28 Nov rule, FU-1817 and FU-2752)

- The 28 Nov rule: no further outside letters until the product is complete; the legal review comes after build
  complete [file: docs/FABLE_DELIVERY_PROMPT.md]. Nothing in this draft is sent by the platform; only the Owner sends
  the pack, outside the platform, once [file: agentic_core/ivva/outside_review.py].
- FU-1817: one solicitor's engagement before anyone but the Owner is invited, covering the Law pages and where other
  people's data may be kept [file: docs/FOLLOWUPS.json].
- FU-2752: each regulatory applicability row moves only by the Owner's dated record of the professional's answer,
  with a dated primary source [file: docs/FOLLOWUPS.json]. The row this draft serves, uk-dp-dpia, is unresolved
  [file: docs/REGULATORY_APPLICABILITY.json].

## Step 1: the need for an assessment

- The law as read: an assessment is made before processing likely to result in a high risk, in particular using new
  technologies [row: uk-gdpr-article-35]; the regulator's list of likely high risk includes innovative technology
  including AI and the targeting of children or other vulnerable individuals [row: ico-dpia-when].
- The register's row uk-dp-dpia names the activity as high-risk processing of religious belief, health and children's
  data, touching 44 holds [file: docs/REGULATORY_APPLICABILITY.json].
- The data classes the holds' census records, by count of holds: religious 41, posted words 11, children 8,
  recording 7, money 7, location 2, health 1 [file: docs/HOLDS_REGISTER.json].
- Two narrower drafts already exist and are linked as annexes: the wellbeing assessment
  [file: docs/compliance/DPIA_WELLBEING_DRAFT.md] and the organisational annex
  [file: docs/compliance/DPIA_ORGANISATION_DRAFT.md].

Question 1.1: Which of the processing above needs an assessment before it opens, and may one assessment cover it?

## Step 2: the processing described

- What a request leaves in the platform's logs: one line per request with the client's network cut short (IPv4 to
  /24, IPv6 to /48), the method, the path without its query, the version and the status, kept in up to three files
  of 10m each per container and removed at each machine start [file: docs/PRIVACY_FACTS.json].
- What the platform's own stores keep of an address: the membrane keeps method, path, status and time, no address;
  failed sign-ins are counted in process memory for 15 minutes and never written [file: docs/PRIVACY_FACTS.json].
- No page loads a script, stylesheet or font from another host [file: docs/PRIVACY_FACTS.json].
- What may leave for an outside model: an outside call declares the class of what it carries; religious content,
  care and health material, children's education and the legal-matter folder are barred from leaving by the Owner's
  rulings [file: agentic_core/ai/data_class.py]. The Owner's switch for outside models is off by default
  [file: agentic_core/app_mvp.py]. The threat model's boundary platform-outside-model names the gate, the data
  classes and the Owner's switch as its controls [file: docs/THREAT_MODEL.json].
- Where the release machine runs: a United States region of the hosting provider [file: docs/DEPLOYMENT.md]. Whether
  other people's data may be kept there is FU-1817's question [file: docs/FOLLOWUPS.json].
- The stores: the retention register lists 286 stores; every period reads "not decided: the Owner's", set once
  FU-1817 answers [file: docs/RETENTION_REGISTER.json].

## Step 3: consultation

The regulator's guidance asks that individuals' views are sought and documented unless there is a good reason not to
[row: ico-dpia-how]. Whom to consult, and how: not stated in the records — for the professional to answer.

## Step 4: necessity and proportionality

- Lawful basis for each class of processing: not stated in the records — for the professional to answer.
- The condition for the special categories (religious belief, health): not stated in the records — for the
  professional to answer.
- Minimisation as built: the address is cut short in the log [file: agentic_core/access_log.py]; the barred classes
  never leave the platform [file: agentic_core/ai/data_class.py].
- The Owner's ruling of 2026-11-22 (P4.2): the deletion drill is built on made-up accounts, and every period waits for
  the Owner after FU-1817 [file: docs/RETENTION_REGISTER.json].

## Step 5: risks

The threat model holds 47 trust boundaries, each indexing the attack census [file: docs/THREAT_MODEL.json]
[file: docs/ATTACK_CENSUS.json]. Likelihood and severity for each risk to a person: not stated in the records — for
the professional to answer.

## Step 6: measures

The measures this draft can name are the ones the records name above, each with its file. Whether they are enough:
not stated in the records — for the professional to answer.

## Step 7: sign-off

- Measures and residual risks signed off by: blank, the Owner's, after the professional's review.
- Whether the regulator is consulted first on a remaining high risk [row: ico-dpia-how]: for the professional.
- The data protection officer: see docs/compliance/PROCESSORS_AND_DPO_QUESTIONS_DRAFT.md
  [file: docs/compliance/PROCESSORS_AND_DPO_QUESTIONS_DRAFT.md].
- The regulator's DPIA guidance is under review because of the Data (Use and Access) Act [row: ico-dpia-when]
  [row: ico-dpia-how]; a statement here may need re-reading when the revised guidance is published.

## Source reads still needed

None of the three rows this draft rests on is marked not read [file: docs/SOURCES.json]. FU-2754 named nine rows with
no primary source read; its note records some read since (the data protection fee Regulations, the EU cyber
resilience rules) and others still not read (the medical devices regulator's guidance, the simulated WST and
subscription rows' sources) [file: docs/FOLLOWUPS.json].
