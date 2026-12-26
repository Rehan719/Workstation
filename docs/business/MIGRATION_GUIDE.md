# Bringing an existing business onto Workstation, and taking it out again

**DRAFT until the Owner ratifies it.** For the person who represents a business. Written 2026-12-26 (P16.25). It
describes what is built, and [observed] after a statement means it was read in the product's code on that date, not in a
real customer's move: there has been none. The screens of the Command Centre show the same steps with their state on your
own move.

## Before anything else: what you cannot do yet

- **Only made-up businesses can be moved today.** A real customer's records are refused until the platform's Owner has
  signed-in accounts on, a signed contract with that customer, the solicitor's reading of the data protection draft, a
  professional's review of the finance import, and the Owner's own dated word. `agentic_core/migration/mandate.py`
  [observed]
- **The platform does not connect to your systems.** You bring files. The part that fetches records from a system of
  yours is built and switched off. `agentic_core/adapters/pull.py` [observed]
- **Imported money is a record, never money.** Nothing here pays, files a return or talks to a bank, and an imported
  figure never becomes a WST balance. `agentic_core/migration/finance.py` [observed]

## The ten steps

| Step | What you do | What the platform does | What stays yours to decide |
|---|---|---|---|
| 1. Identity | Say which business, and that you may act for it | Keeps your dated authority: purposes, datasets, expiry | You can change it (a new version) or revoke it at any time |
| 2. Connect | Upload your files | Holds each in quarantine and checks it | Whether to release a held file |
| 3. Discover | - | Says what it could read, and what it could not and why | - |
| 4. Understand | Write or read the mapping | Checks every line and shows each field's name, types and counts. Nothing proposes a line today; a proposer would be given the names and counts, never your records' values | Every line: you accept or change it |
| 5. Plan | Read the blueprint | Lists what will move, stay or be left out | Whether to approve it. Any later change drops your approval |
| 6. Rehearse | Look at the result | Runs the steps while your old system stays the one that counts | - |
| 7. Migrate | Approve each step that writes | Runs it, and stops if your approval or your authority has ended | Each approval |
| 8. Verify | Read the ledger | Gives every record exactly one outcome and shows each difference | What to do about each exception |
| 9. Activate | Move one function at a time | Takes a checked snapshot first; the Board ratifies | Each cutover, and whether to go back |
| 10. Evolve | - | Nothing by itself: this step reads *not run*. What the business does later goes through its own workspace, where every act of consequence waits for a person | Every one |

Each step shows *met*, *not met* or *not run*, with its reason. There is no percentage and no overall score.
`agentic_core/migration/centre.py`

## Files it reads

- Spreadsheets, documents, PDF, comma-separated text, JSON, XML, e-mail, calendar and contact files, ZIP archives and
  SQLite databases, each within a size limit. A file
  past a limit is refused with the limit it passed. `agentic_core/migration/screens.py` [observed]
- Exports of sixteen named products. **Every one of those profiles was written from memory on invented files** and has
  not been checked against a current export (FU-2846). `agentic_core/migration/products.py` [observed]
- Formulas are never run. Macros hold a file for you to look at. A text file whose character set had to be guessed is
  held until you say what it is. [observed]

## What is never taken in

Passwords, password hashes and tokens. A person's pay and performance records. Religious content, into a business.
Each refused record is listed with the reason, never with its value. `agentic_core/migration/assimilate.py`

## Going live, and going back

- Authority moves one business function at a time. Until it moves, your old system is the one that counts. [observed]
- A write that arrives late, from the side that no longer holds authority, is refused rather than overwriting.
  [observed]
- Going back is one approved act. Every record made since the move is kept and listed for you to take back.
  `agentic_core/migration/authority.py` [observed]
- The platform never switches off or deletes anything in your old system. [observed]
- A new business starts **restricted**: it can send, pay and publish nothing until a person's approval is ratified by the
  Board. `agentic_core/migration/execute.py` [observed]

## If a person asks to be forgotten

One erasure takes them out of every stage of the move and out of the business's records. What stays is a marker that
something was removed, and the counts. If an old copy is ever restored, the erasure runs again before anything is
served. Your own old system is yours to clean. `agentic_core/migration/staging.py`

## Leaving

- Ask for your bundle: your records in one documented format, with a list of anything left out and why. [observed]
- A bundle holds no password or key, and nothing of any other customer. `agentic_core/migration/bundle.py` [observed]
- Exit closes the business to new work. It is not deleted, and you can reopen it. [observed]
- A bundle this installation signed can be restored into an empty installation. Any other bundle is treated as a new
  source and checked like any other file. `agentic_core/migration/restore.py` [observed]

## What "finished" means

Five things are verified separately. Each is *verified true*, *verified false* or *not assessed*, with its basis.

1. **Digital transfer**: every record accounted for. [observed]
2. **Semantic assimilation**: the mapping and the identity links hold. [observed]
3. **Organisational reconstruction**: people, channels, agreements and projects are in place. [observed]
4. **Operational transplantation**: each function's authority has moved, or is said to be still at the source.
  [observed]
5. **Autonomous evolution**: only ever verified in one sense: the organisation's roles run, and every act of consequence
   waits for a person. [observed]

## Problems you may meet

| You see | What it means | What to do |
|---|---|---|
| "No such mandate" | The id is wrong, or it belongs to someone else. The answer is the same for both | Check you are signed in as the representative |
| A step says "stopped by authority" | Your authority expired, was revoked or was changed after the step was queued | Renew it and approve the step again |
| A file is held | It passed no limit but needs a person: a macro, a guessed character set, an odd type | Read the reason, then release it or leave it |
| A trial balance is refused | It does not add up to zero in a currency | Correct it at the source. No balancing line is ever made |
| A source is paused | Its records went backwards or its shape changed | Check the source, then resume |

## For whoever runs the platform

Before the first real customer, read the conditions of P16.26 in `docs/FABLE_DELIVERY_PROMPT.md`. Three isolation rows
must be closed in the register: FU-2185, FU-2088 and FU-2644. The release is written by the Owner's own command and by
nothing else. `agentic_core/owner_records.py`

The attacks tried against this part, and the test that holds each, are the partition `MIGRATION_ATTACKS` of
`docs/ATTACK_CENSUS.json`. The draft assessment for the solicitor is `docs/compliance/DPIA_MIGRATION_DRAFT.md`.
