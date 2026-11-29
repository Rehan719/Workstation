# LANE-L W1804: invoices and bills as records in virtual WST, raised by one registered entity on another, a draft until a person approves it, the payer's bill from then on, never edited once approved, settled only through the transfer between the two entities held for a person at any amount, and read "settled" only when that transfer's posting is found; the books' reconciliation names the three ways they can disagree (P5.9 clause 2)

Built in lane L (the Owner's local session) on branch `lane-l2`, after W1803 (d8877d5b), last of round L-M28.
Virtual WST only. REAL_MONEY_ENABLED is not set; no tax or VAT is computed; no payment rail is reached; no amount is
computed that a person did not enter.

## Base and order
The brief wants this after W1803 (here) and W1751 (transfers.py: isolation between entities).
- W1751 is on int-base (M17).
- Nothing here changes transfers.py. record_transfer, debit_posted and the posting test are used as they stand.

## What it builds
1. INVOICES (agentic_core/economy/invoices.py, the store economy_invoices.json, read strictly, written whole under its
   lock).
   - An invoice names its issuer and payer. Both must be on the roster of living entities, read now. Any other party
     is refused with why: until sign-in is on, an invoice names only the Owner's own registered entities.
   - It also names its number, its lines (each a description and an amount_wst entered), its total_wst (entered too,
     and refused when it is not the sum of the lines), the currency "WST (virtual)" and VAT "not_determined".
   - The states are draft, approved, settlement_held and settled.
   - The same invoice sent twice is the one invoice (`already_raised`). The same issuer, payer and number with other
     lines is refused (409), and so is a second invoice for one contract. All three are decided under the store's lock.
   - An approved invoice is never edited (409, nothing written).
2. SETTLEMENT (api/economy.py's settle route, in the shape of the contract settlement, W465).
   - The invoice's claim keeps the transfer id. A settlement asked again asks the payer's ledger first, completes the
     same transfer, and never makes a second.
   - It goes through `_transfer_core` with gate source `invoice:<id>`: a governed class of its own in governance.py,
     with no threshold, a hold title naming the invoice, its own description sentence, and its identity read from
     the filer.
   - The transfer's memo carries the invoice's number and id.
   - It reads "settled" only when `transfers.debit_posted` finds the debit in the payer's ledger. A stored "settled"
     with no such debit reads "not settled" and says why.
   - The hold title is reserved at Change Control.
3. RECONCILIATION. GET /api/v1/economy/reconciliation (administrators) gains `invoices`, which names:
   - (a) an invoice marked settled whose transfer's debit is absent;
   - (b) a settlement debit in any ledger whose memo names an invoice no invoice holds (or one held for another number
     or payer);
   - (c) an invoice whose amount differs from its debit.
   It also gains `capital_fund` (capital_fund.set_aside_reconciliation): the fund's set-asides, in the same read. It is
   read only; the guard holds that the store's and the ledger's bytes are unchanged by it.
4. ROUTES under /api/v1/economy/invoices:
   - raise: the issuer's owner or an administrator;
   - list: by vsb_id, or everything to an administrator or with sign-in off;
   - read, edit and approve: the issuer's side;
   - settle: the payer's side.
   A second person is answered as for no invoice (404). Raising, approving and settling are money acts a reviewer is
   refused (REVIEWER_REFUSED). With sign-in off, every answer carries the sentence that the approver is whoever sends
   the decision.
5. THE PAGE. components/enterprise/InvoicesPanel.tsx, one mount line on the Cockpit:
   - the entity's invoices, each reading its state in the server's words;
   - "Approve" on the issuer's drafts, and "Settle" on the payer's approved or held bills;
   - a "Raise a draft" form, sending the amount typed as both the line and the total;
   - the sign-in-off sentence.
   It is rendered from captures.

## Rows it would register (the cloud registers them at integration, then closes them)
- (P5.9, medium) "No invoice or bill exists between two registered entities: nothing is raised as a draft, approved,
  held and settled through the transfer between them, read as settled only from the payer's posting (P5.9 clause 2)".
  - Files: agentic_core/economy/invoices.py, agentic_core/economy/governance.py, agentic_core/api/economy.py,
    components/enterprise/InvoicesPanel.tsx.
  - ACCEPT: the W1804 guard's L1 to L3 and L5 green, the invoices page test green, their blinds red.
  - Close note: W1804.
- (P5.9, low) "The books' reconciliation does not name an invoice marked settled with no posting, a posting naming an
  invoice no invoice holds, or an amount that differs (P5.9 clause 2)".
  - Files: agentic_core/economy/invoices.py (reconcile), agentic_core/api/economy.py (the reconciliation read).
  - ACCEPT: the W1804 guard's L4 green and its blind B4 red.
  - Close note: W1804.

## Choices the brief left open, and how they are built
- Who approves: the issuer's owner (or an administrator). The approval makes the draft the payer's bill, and with
  sign-in off it is whoever sends the decision, said on every answer.
- Who settles: the payer's owner (or an administrator), as only a contract's client settles a contract.
- A reviewer is refused raising, editing, approving and settling an invoice. The edit was added after the spine's
  census of write routes (test_w1672) named it.
- With sign-in on, the payer may be another account's registered entity (the open question's test process drives
  two). With it off, both parties are on the roster, so both are the Owner's own.
- L4's three cases are made to happen in one store, each on its own invoice or posting, and the guard holds that each
  is named and that the real settlement is not.

## Coverage rows (cloud ruling 1: docs/COVERAGE_REGISTER.json and scripts/coverage_register.py unchanged here)
- economy-invoices (new). Driven by
  `test_lane_l_w1804.py::test_w1804_an_invoice_between_two_registered_entities_is_settled_once_through_their_transfer_and_read_settled_only_from_the_posting`
  and InvoicesPanel.test.tsx. Today's words: "an invoice between two registered entities is a draft until approved,
  never edited after, held at Change Control at any amount, settled once through their transfer, and read settled
  only from the payer's posting".
- economy-reconciliation (its words grow): "and the invoices against the payers' ledgers, three ways named, with the
  capital fund's set-asides".

## The guard and the blinds
Guard: `integration_tests/test_lane_l_w1804.py::test_w1804_an_invoice_between_two_registered_entities_is_settled_once_through_their_transfer_and_read_settled_only_from_the_posting`
(L1 to L5), with its own copy of the spine's `client` fixture.
- Sign-in is set on by monkeypatch for four made-up accounts.
- Two made-up entities of one account are registered on the roster for the test and taken off it after (a third is
  never registered).
- Change Control decides by the administrator's review.
The page test is InvoicesPanel.test.tsx (4 cases), rendered from captures.

Blinds (`blinds_w1804.py` in the session's scratchpad): each plants one fault, runs the guard (or, for V1, the
invoices page test), and restores every file's bytes. Every file's sha256 was checked equal afterwards, and the guard
was green once restored. The brief's five are B1, B2, B3, B4 and B5. B6 to B10 and V1 are this round's own.

| Blind | What is planted | Guard |
|---|---|---|
| B0 | the files as on W1803's commit, invoices.py taken away (the base) | RED: no invoices |
| B1 | marked settled on the request's word, whatever the ledger holds (L1) | RED: settled while held |
| B2 | a duplicate number allowed (L2) | RED: a second invoice for one request |
| B3 | a settled invoice settled again, under a fresh transfer id (L3) | RED: a repeat named another transfer |
| B4 | case (b) dropped from the reconciliation (L4) | RED: the stray settlement not named |
| B5 | an unregistered payer allowed (L2) | RED: a party off the roster raised |
| B6 | the settlement given no class of its own, so held only above the threshold (L1) | RED: settled on the first ask |
| B7 | read settled from the stored state (L3) | RED: settled with no posting found |
| B8 | an approved invoice edited (L2) | RED: the edit was kept |
| B9 | a reviewer's refusal to settle taken off (L2, L5) | RED: 404, not 403 |
| B10 | the settlement's hold title not reserved (L5) | RED: a submitted change took the title |
| V1 | the settle button offered on any invoice, drafts included (vitest) | RED |

## Tests run (one at a time)
- The guard: 1 passed (red on the base, B0).
- The spine's readers by node id in the suite's order (128), with the W1803 and W1804 guards, on a scratch store.
  - They read the reconciliation, _source_class, the reserved titles, REVIEWER_REFUSED, the retention register, the id
    census, VSBCockpit, record_transfer, debit_posted, the transfer and contract routes, and invoices. The brief's
    names are among them: test_w1143_no_document, test_w499, test_w465, test_w1751_, test_w861, test_w1801_,
    test_w868, test_w909_fu399, test_w1014, test_w1716_, test_w1719_ and test_w1672_.
  - 126 passed, 4 failed.
  - test_w909_fu399: W1803's page tests queried four test ids the app builds from a template. They were fixed to
    query by role and label, and the W1803 commit was amended (now d8877d5b) before anything was pushed. Rerun: passed.
  - test_w1672: its count of the reviewer's refused acts moved on purpose, 41 to 45 (raise, edit, approve, settle).
    The edit was added when its census of write routes named the PUT. Rerun: the count and the census pass; it fails
    only on the `care/hold.py` check, a red already on int-base (LANE-L_W1803.md).
  - test_w1673 and test_w1675: the reds already on int-base (LANE-L_W1803.md).
- `npx vitest run --no-file-parallelism`: InvoicesPanel.test.tsx 4 passed; the Cockpit's own twelve page files
  (VSBCockpit.*.test.tsx, 34 cases) all passed with the panel mounted. `tsc --noEmit`: clean.
- README.md: 724 operations over 678 paths, measured (`scripts/readme_figures.py --check` ok).

## Files
- Named by the brief and touched:
  - agentic_core/economy/invoices.py (new);
  - agentic_core/economy/governance.py (the invoice class);
  - agentic_core/api/economy.py (six routes at the end of the router; the reconciliation read);
  - components/enterprise/InvoicesPanel.tsx with its test and fixture;
  - pages/enterprise/VSBCockpit.tsx (one mount line and its import);
  - integration_tests/test_mvp_spine.py (test_w1672's pin, dated).
- Outside the list:
  - agentic_core/api/change_control.py (the reserved title);
  - agentic_core/auth/core.py (REVIEWER_REFUSED, as pack 3 asks; CRLF kept);
  - agentic_core/route_inventory.py (the id census: `invoice_id` and the raise route, "not driven yet" with the
    dated reason, as pack 3 asks);
  - docs/RETENTION_REGISTER.json (the invoice store's entry, as pack 3 asks);
  - README.md (the figures).

## Reviews
Two (money first: double sends, partial failures, both ledgers' trial balances; records second). They are not held in
the lane; the cloud holds them at integration.

## Open question for the Owner (the brief's)
Invoices only between your own registered entities until sign-in is on (as ruled); a test process drives two
accounts' entities with sign-in on. RECOMMENDED: yes, as built.
