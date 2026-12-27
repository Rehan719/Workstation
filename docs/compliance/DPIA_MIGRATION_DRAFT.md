# DRAFT - not advice, not a professional's view

> DRAFT — prepared by the platform's AI for a qualified professional's review; not legal advice; not approved; not in force

## The data protection impact assessment for bringing a business in, and the processor's record

Written 2026-12-26 by the second half of merged round G44 (P16.25). It is a starting point for a solicitor, so that they
read a draft and not a blank page. It decides nothing. Every lawful basis, role, retention period and risk rating below
is a question for the professional. Nothing here has been sent to anyone.

How to read it. Every statement about the platform cites, in square brackets after the word file, the file of the
repository it is read from. Every statement about the law cites, after the word row, a row of docs/SOURCES.json read
with a date [file: docs/SOURCES.json]. Where the records are silent the draft says "not stated in the records — for
the professional to answer". The jurisdiction is the UK. The launch is adults only
[file: docs/REGULATORY_APPLICABILITY.json].

It is an annex to the core assessment [file: docs/compliance/DPIA_CORE_DRAFT.md] and covers one activity: a customer's
existing business records brought onto the platform, worked on there, and taken out again.

## Where this stands today

- Only made-up records can be brought in. A source that this installation's own fixture maker did not mark is refused
  while sign-in is off, and with it on until the Owner's dated release holds [file: agentic_core/migration/mandate.py].
- That release needs five statements, each answered yes with its day by the Owner's own command: sign-in switched on by
  the Owner; a written contract between controller and processor signed with the customer; this assessment read by the
  solicitor; a professional's review of the finance import; and the Owner's dated word
  [file: agentic_core/migration/mandate.py]. No round and no AI can write it [file: agentic_core/owner_records.py].
- Pulling records from a customer's own system is built and switched off [file: agentic_core/adapters/pull.py].
- So no real person's data has been processed by this activity. The assessment is made before it starts.

## Step 1: the need for an assessment

- The law as read: the controller carries out an assessment before processing that is likely to result in a high risk,
  in particular with new technologies [row: uk-gdpr-article-35]. Three kinds of processing always need one, among them
  large-scale processing of special categories of data [row: ico-dpia-when].
- A business's records hold data about its staff, customers and suppliers. The importer writes people, channels,
  messages, meetings, knowledge, agreements, assets and projects [file: agentic_core/migration/assimilate.py], and
  finance history kept as records [file: agentic_core/migration/finance.py].

Question 1.1: Is an assessment needed for each customer, or may one assessment cover the activity with a short annex for
each customer?

Question 1.2: Special categories may be present in messages and documents whatever the customer says. What screening or
instruction should the contract ask of the customer before anything is uploaded?

## Step 2: the processing described

| What | How the platform does it | Read from |
|---|---|---|
| Who may start it | A signed-in person, the customer's representative, by a dated authority (a mandate) that names the purposes, the datasets, the operations and an expiry | [file: agentic_core/migration/mandate.py] |
| What arrives | A file uploaded by that person, on a ticket for one upload within fifteen minutes | [file: agentic_core/migration/tickets.py] |
| First checks | Every upload lands in quarantine and is screened; a held file moves on only when a person releases it | [file: agentic_core/migration/staging.py] [file: agentic_core/migration/screens.py] |
| Changes | A mapping of named operations that a person accepts line by line; a proposer is not shown the records' values | [file: agentic_core/migration/spec.py] |
| Accounting | Every record has exactly one outcome: used, kept as history, left at the source, quarantined, left out with a person's approval, failed, or unresolved | [file: agentic_core/migration/fidelity.py] |
| Decisions | A person approves each step that writes; the approval and the approver's standing are read again when it runs | [file: agentic_core/migration/execute.py] |
| Artificial intelligence | No imported record is sent to a model, here or outside: its class is barred by rule | [file: agentic_core/ai/data_class.py] [file: agentic_core/migration/execute.py] |
| Taking it out | A bundle in the platform's one format, for the business or for a person, each omission listed with its reason | [file: agentic_core/migration/bundle.py] |
| Ending | An exit keeps the business's record and closes it to new work; no path deletes a business | [file: agentic_core/migration/bundle.py] |

What is refused by field, and written nowhere: passwords, hashes and tokens [file: agentic_core/migration/crosswalk.py];
for a person, pay and performance [file: agentic_core/org/imported_people.py]; and content the religious screen flags,
which never crosses into a business [file: agentic_core/migration/assimilate.py].

Where it is held: the migration's own folder for that mandate, and the business's records in the platform's stores
[file: docs/RETENTION_REGISTER.json]. The release machine runs in a United States region of the hosting provider
[file: docs/DEPLOYMENT.md].

Question 2.1: May a UK customer's records be held in that region, and what must the contract say about the transfer?

Question 2.2: The mandate keeps "controller" and "processor" as the customer stated them
[file: agentic_core/migration/mandate.py]. Is the platform a processor for every part, or a controller for any (its
security logs, its own account records)?

## Step 3: who was consulted

Not stated in the records — for the professional to answer. No customer, and no person whose data would be brought in,
has been asked: there is none yet.

## Step 4: necessity and proportion

- Only what the mandate names is read: a dataset or an operation it does not name is refused at each step
  [file: agentic_core/migration/mandate.py].
- A business may leave a function at its source and use only a reference to it: records can be federated and not copied
  [file: agentic_core/migration/finance.py].
- How long each store keeps a person's data is "not decided: the Owner's" [file: docs/RETENTION_REGISTER.json].

Question 4.1: What period should apply to the quarantine and raw copies once a business has accepted its move? Today they
stay until the mandate or the person is erased [file: agentic_core/migration/staging.py].

## Step 5: the risks, and what is built against each

No risk is rated here: the rating is the professional's. Each line names a harm, what is built, and what is left.

| Harm to a person | What is built | What is left |
|---|---|---|
| Another customer, or a platform administrator, reads the records | Read by the representative's account id only; an administrator needs a grant, which the customer or an emergency gives for a bounded time, and every access is logged and shown to the customer [file: agentic_core/auth/access_grants.py] | The person who runs the server can read its disk |
| A record is lost, doubled or changed unseen | One outcome per record, counted by identity and proved again at each read [file: agentic_core/migration/fidelity.py] | A source that is wrong is copied faithfully |
| A hostile file harms the platform or another customer | Limits counted as the file is read; no formula, macro or entity is run [file: agentic_core/migration/screens.py] | A new kind of file needs its own screen |
| Someone's data stays after they ask for it to go | One erasure leaves a tombstone in every zone, erases whole any upload that held them, and is replayed after a restore [file: agentic_core/migration/staging.py] [file: agentic_core/auth/erase_person.py] | The customer's own source is not touched: the customer erases there |
| Digests are matched back to a person | Digests are keyed by a secret of the mandate, kept out of bundles and snapshots [file: agentic_core/migration/fidelity.py] | Whoever holds the server's key can try every short id; they are never called anonymous |
| A decision about a person is made by a machine | A machine proposes; a person decides [file: agentic_core/migration/execute.py] | - |
| A person is contacted or paid by mistake | An imported business starts restricted and can send, pay or publish nothing until a person's ratified approval [file: agentic_core/migration/execute.py] | - |

The attacks tried against this activity are listed with the test that holds each, in the partition MIGRATION_ATTACKS
[file: docs/ATTACK_CENSUS.json]. They were tried on made-up records by the platform's own tests. No outside tester has
tried them.

Question 5.1: Is an outside penetration test a condition of the first real customer?

## Step 6: measures the Owner would have to take

1. Sign the contract with the customer (Article 28 of the UK GDPR is named in the release's own conditions
   [file: agentic_core/migration/mandate.py]; its text was not read here, see below).
2. Choose the retention periods [file: docs/RETENTION_REGISTER.json].
3. Name who answers a person's request within the time the law gives, on the customer's side and on this one: not stated
   in the records — for the professional to answer.
4. Record, by the Owner's own command, that each condition holds [file: agentic_core/owner_records.py].

## Step 7: the outcome

Not decided. The professional signs it off or says what is missing, and the Owner records the answer. The register's row
for this obligation, uk-dp-dpia, stays unresolved until then [file: docs/REGULATORY_APPLICABILITY.json].

## Annex A: a draft of the processor's record of processing

What Article 30 of the UK GDPR asks a processor to keep was not read here (see below), so this follows the plain
questions such a record answers. The customer is the controller, by the mandate's own words, until the professional says
otherwise.

| Question | Draft answer | Read from |
|---|---|---|
| For whom | Each customer business, named in its mandate | [file: agentic_core/migration/mandate.py] |
| What is done | Receiving, screening, mapping, writing into the business's records, exporting, erasing | [file: agentic_core/migration/staging.py] |
| Whose data | The business's staff, customers and suppliers, as its records hold them | [file: agentic_core/migration/assimilate.py] |
| Who else receives it | Nobody: nothing in this activity sends a record outside the platform. The hosting provider holds the disk | [file: agentic_core/migration/execute.py] [file: docs/DEPLOYMENT.md] |
| Where | A United States region | [file: docs/DEPLOYMENT.md] |
| For how long | Not decided: the Owner's | [file: docs/RETENTION_REGISTER.json] |
| How it is protected | Access by account id; grants logged and shown to the customer; keyed digests; erasure replayed after a restore | [file: agentic_core/auth/access_grants.py] [file: agentic_core/migration/fidelity.py] |
| Who answers for data protection | Not stated in the records — for the professional to answer | [file: docs/compliance/PROCESSORS_AND_DPO_QUESTIONS_DRAFT.md] |

## Standing notes

- No outside letter is sent before the product is complete, and only the Owner sends one
  [file: docs/FABLE_DELIVERY_PROMPT.md].
- FU-1817 asks one solicitor's engagement before anyone but the Owner is invited, covering where other people's data may
  be kept [file: docs/FOLLOWUPS.json].

## Source reads still needed

- The text of Articles 28 and 30 of the UK GDPR, and of the rules on sending data outside the UK: no dated row of
  docs/SOURCES.json holds them [file: docs/SOURCES.json]. The professional reads the current wording.
- The regulator's current pages on controllers and processors: not read.
