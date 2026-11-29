# LANE-L W1803: a wrong posting is answered by a second posting that names it, its reason and who asked, and nothing posted is changed; and each entity has a financial profile whose every field reads "declared by the Owner, not verified" with its date, or "not declared", beside its status read from the roster (P5.9 clauses 3 and 1)

Built in lane L (the Owner's local session) on branch `lane-l2`, from `origin/int-base` at d353613d (pack 3). First
of round L-M28. Virtual WST only. REAL_MONEY_ENABLED is not set, and nothing computes or converts a real-currency
amount.

## Base and order
- The brief wants this after W1801 (ledger.py's CHART, governance.py), which int-base holds (M11).
- W1757's legal-form sentence (FU-1868) is on int-base (M19): the profile shows the template beside NO_COMPANY_FORMED.
- `lane-l2` was made from int-base, not from the old lane-l, as the Owner said on 29 Nov. The first checkout of
  int-base on this machine (2356a451) met two committed node_modules links, which the cloud removed in d353613d.
  This round starts from d353613d.

## A ruling it reads both ways, and how it is built (the Owner was told, 29 Nov)
The brief makes a reversal the entity owner's (or an administrator's) act, typed back through AskPerson. Pack 3 says
of every M28 round: "nothing posts without an administrator's approval at Change Control". A reversal writes a
posting, so it is built as W1801's pay runs are:
- the owner asks (the posting id typed back, a reason), and a hold is filed at Change Control: no threshold, nothing
  posted;
- an administrator approves or rejects it;
- asked again after approval, ONE contra posting is made.
With sign-in off (the Owner's own install), the asker is whoever sent the request, and the answer says so. If the
Owner would rather the reversal post on the typed-back confirmation alone, the hold is one call in
`reverse_posting` to take out.

## What it builds
1. REVERSAL (economy/ledger.py).
   - `VirtualLedger.reverse(posting_id, reason, requested_by)` makes ONE contra posting under the books' lock:
     - debit and credit swapped, the same amount;
     - `reverses`, `reason` and `requested_by` on it;
     - source `reversal` (added to POSTING_SOURCES).
   - It refuses, nothing posted: an unknown identifier (404); a posting that is itself a reversal (409); a posting
     already reversed (409); an empty reason or one over 500 characters (422).
   - The posting answered is never touched.
   - `postings_read()` gives the latest postings with their identifiers, each with `reversed_by` and `reversible`.
     It says how many postings carry no identifier ("made before postings carried an identifier": none of them can
     be named, so none can be reversed).
   - The waterfall pots (`balances()`, the legacy view `record()` keeps) are not changed by a reversal. The chart of
     accounts is the book of record (P5.9), and the answer says so (`pots_said`).
2. THE GATE (economy/governance.py).
   - A posting's reversal is a governed class of its own, `posting_reversal`, with no threshold, as the pay run's is.
     It has its own source prefix, a hold title naming the posting, its own description sentence, and its identity
     rebuilt from the title.
   - The title is reserved at Change Control with the economy's other holds (api/change_control.py, its sentence
     too).
3. THE ROUTE: POST /api/v1/economy/{vsb_id}/postings/{posting_id}/reverse {reason}.
   - It is open to the entity's owner or an administrator (`_require_economy_access`: a second person is answered
     404, as for no entity), and it is a money act refused to a reviewer (REVIEWER_REFUSED).
   - The first ask files the hold and notes the reason and asker on it. An ask after approval posts once, with the
     reason and asker the hold recorded. A refused post gives the approval back.
   - One lock beside the books (`reversal_lock`) is held from the check to the post. The ledger read (GET
     /api/v1/economy/ledger/{vsb_id}) now carries `postings`.
4. THE PROFILE (economy/profiles.py; GET and PUT /api/v1/economy/{vsb_id}/profile).
   - One record per entity under the data root (entity_profiles/<id>.json), read strictly and written whole under its
     lock.
   - The fields are legal_form, jurisdiction, accounting_period and registrations, plus a `declared_note`, where a
     real-currency figure is kept as typed and never summed. Each reads `{value, "declared by the Owner, not
     verified", declared_at, declared_by}` or "not declared". Null takes a declaration back.
   - The status (registered or simulated) is read from the roster at read time, or "not known" with the reason.
   - The template is shown as "the economic form that binds the waterfall (a template, not a legal registration)",
     with W1757's sentence beside it.
   - Refused, naming the field, with nothing written: a field named as a bank detail, a password or a tax reference;
     any field not on the list; a value that is not text; a value over 300 characters.
5. THE PAGES (Cockpit).
   - `components/enterprise/PostingReversal.tsx`, one mount line in the ledger card: the postings, and "Correct by
     reversal" through AskPerson with the posting's identifier typed back (keeping it is the recommended option).
   - `components/enterprise/EntityProfilePanel.tsx`, one mount line beside the pay runs: the profile in each state,
     and a declare form.
   - Each is rendered from captures.

## Rows it would register (the cloud registers them at integration, then closes them)
- (P5.9, medium) "A wrong posting cannot be corrected by a second posting that names it: the ledger has no reversal
  (P5.9 clause 3)".
  - Files: agentic_core/economy/ledger.py, agentic_core/economy/governance.py, agentic_core/api/economy.py,
    components/enterprise/PostingReversal.tsx.
  - ACCEPT: the W1803 guard's L1 and L2 green, the reversal page test green, their blinds red.
  - Close note: W1803.
- (P5.9, medium) "An entity has no financial profile: nothing holds its legal form, jurisdiction, accounting period
  and registrations as declared by the Owner and not verified, beside its status read from the roster (P5.9 clause
  1)".
  - Files: agentic_core/economy/profiles.py, agentic_core/api/economy.py,
    components/enterprise/EntityProfilePanel.tsx.
  - ACCEPT: the W1803 guard's L3 green, the profile page test green, their blinds red.
  - Close note: W1803.

## Found and not built (named by title for the cloud to register if it agrees)
- "The capital fund reversal's hold title is not reserved at Change Control".
  - Change control's list of reserved economy titles names the distribution, transfer, contract, payout, fund
    allocation and pay run titles, and now the posting reversal's. It does not name W861's "[economy] capital fund
    reversal".
  - Not changed here: it is not this brief's, and a guard of W861's may hold the sentence.

## Coverage rows (cloud ruling 1: docs/COVERAGE_REGISTER.json and scripts/coverage_register.py unchanged here)
- economy-posting-reversal (new). Driven by
  `test_lane_l_w1803.py::test_w1803_a_wrong_posting_is_answered_by_one_that_names_it_and_the_profile_says_what_was_declared_and_not_verified`
  (L1, L2) and PostingReversal.test.tsx. Today's words: "a wrong posting is answered by one contra posting naming it,
  its reason and who asked, after an administrator's approval at Change Control; nothing posted is changed".
- economy-financial-profile (new). Driven by the same guard (L3) and EntityProfilePanel.test.tsx. Today's words: "each
  field reads declared by the Owner, not verified, with its date, or not declared; the status is read from the
  roster".

## The guard and the blinds
Guard: `integration_tests/test_lane_l_w1803.py::test_w1803_a_wrong_posting_is_answered_by_one_that_names_it_and_the_profile_says_what_was_declared_and_not_verified`
(L1 to L4), with its own copy of the spine's `client` fixture. Sign-in is set on by monkeypatch for four made-up
accounts (an owner, a second person, an administrator, a reviewer), with made-up entities. Change Control decides by
the administrator's review, as W1801's guard does. The page tests: PostingReversal.test.tsx (5 cases) and
EntityProfilePanel.test.tsx (4 cases), rendered from captures.

Blinds (`blinds_w1803.py` in the session's scratchpad): each plants one fault, runs the guard (or, for V1, the
reversal page test), and restores every file's bytes. Every file's sha256 was checked equal afterwards, and the guard
was green once restored. The brief's six are B1, B2, B3, B4, B5 and V1. B6 to B9 are this round's own: the pack's
Change Control rule, the reviewer, the roster and the reserved title.

| Blind | What is planted | Guard |
|---|---|---|
| B0 | the files as on int-base, profiles.py taken away (the base) | RED: no profiles |
| B1 | the first posting edited in place by its reversal (L1) | RED: the posting answered changed |
| B2 | a second reversal of the same posting allowed (L1) | RED: a second ask was held, not refused |
| B3 | a posting from before W760 given an identifier when read (L2) | RED: none said to carry no identifier |
| B4 | a declared field said "verified" (L3) | RED: the profile reads as verified |
| B5 | a bank detail accepted (L3) | RED: 200, not 422 |
| B6 | the reversal posted with no hold at Change Control (L1) | RED: posted on the first ask |
| B7 | a reviewer's refusal of the reversal taken off (L1, L4) | RED: 404, not 403 |
| B8 | the status stored rather than read from the roster (L3) | RED: registered, not simulated |
| B9 | the hold's title not reserved at Change Control (L4) | RED: a submitted change took the title |
| V1 | the reversal asked with no AskPerson, nothing typed back (vitest) | RED |

## Tests run (one at a time)
- The guard: 1 passed (red on the base, B0).
- The spine's readers by node id in the suite's order (108), with the guard, on a scratch store (DATA_DIR,
  WORKSTATION_DATA_DIR and WORKSTATION_UEG_PATH set to it, as pack 3 says to check first).
  - They read POSTING_SOURCES, _source_class, the reserved titles, REVIEWER_REFUSED, the ledger route, the trial
    balance, posting ids, the retention register, the id census, VSBCockpit and AskPerson. The brief's names are among
    them: test_w1143_no_document, test_w499, test_w1801_, test_w760, test_w575, test_w861, test_w968, test_w971,
    test_w868, test_w1757_, test_w1716_ and test_w1719_.
  - 106 passed, 3 failed.
  - test_w1672 failed on its count of the reviewer's refused acts, 40, now 41 with the reversal. The pin was moved on
    purpose and dated, and its count passes.
  - Reds already on int-base (each run on a clean int-base worktree at d353613d on a scratch store, and failing the
    same way there; not this round's):
    - test_w1672's check that `agentic_core/care/hold.py` holds no role check of its own;
    - test_w1673 ("a title waited on names no open row", the clinical-score row's title);
    - test_w1675 (a folder's mode 0o777, not 0o700, on Windows).
- `npx vitest run --no-file-parallelism`: PostingReversal.test.tsx 5 passed, EntityProfilePanel.test.tsx 4 passed;
  the Cockpit's own twelve page files (VSBCockpit.*.test.tsx, 34 cases) and AskPerson.test.tsx (4) all passed. `tsc --noEmit`: clean.
- test_w909_fu399, run again in W1804's neighbours once these page tests were tracked, found four literal test
  ids the app builds from a template (AskPerson's `ask-choose-*` and `ask-recommended-*`, the profile's
  field ids). The tests now find AskPerson's buttons by role and name, the recommended mark by its text, and the
  field by its label. Both files pass again (5 and 4). This commit was amended for it before it was pushed.
- README.md: 718 operations over 674 paths, measured (`scripts/readme_figures.py --check` ok).

## Files
- Named by the brief and touched:
  - agentic_core/economy/ledger.py;
  - agentic_core/api/economy.py (LF; three routes at the end of the router, and the ledger read's `postings`);
  - components/enterprise/EntityProfilePanel.tsx with its test and fixture;
  - the ledger card's control: components/enterprise/PostingReversal.tsx with its test and fixture, a component of
    its own with one mount line in the card;
  - pages/enterprise/VSBCockpit.tsx (two mount lines and two imports);
  - integration_tests/test_mvp_spine.py (test_w1672's pin, dated).
- Outside the list:
  - agentic_core/economy/governance.py (the reversal's class, as the pack's Change Control rule needs);
  - agentic_core/economy/profiles.py (new; the profile's store and rules);
  - agentic_core/api/change_control.py (the reserved title);
  - agentic_core/auth/core.py (REVIEWER_REFUSED, as pack 3 asks; CRLF kept);
  - docs/RETENTION_REGISTER.json (the profile store's entry, as pack 3 asks);
  - README.md (the figures).
- The id census: the reverse route and the profile's GET are classed ENTITY. The profile's PUT is "not driven yet"
  with the census's dated reason. test_w1719 holds both.

## Reviews
Two (money first: every posting before and after, nothing removed; records second). They are not held in the lane;
the cloud holds them at integration.

## Open question for the Owner (the brief's, with the pack's rule beside it)
A reversal is the entity owner's (or an administrator's) act, typed back through AskPerson, and, under pack 3's rule,
held for an administrator's approval at Change Control before it posts. RECOMMENDED: yes, as built.
