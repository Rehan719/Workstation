# Round SC01 (W2300 then W2301): builder's notes

## What was built

### W2300 (P10.1 cl 1-5): every Science surface says what it is
- **Science answers** (`agentic_core/api/science.py`):
  - `_what_this_is(provenance, what)` gives the sentence by who served the answer. A model is named: "... composed by <served_by>: no source was retrieved or checked; any study, figure or reference in it is the model's and is unverified." The floor speaks in its own words and never calls itself a model.
  - The four answers gain `what_this_is` and `sources_retrieved: 0`.
  - The hypotheses answer gains `novelty_basis`, which is `NOVELTY_BASIS`: the exact sentence on the page's Hypotheses tab. The guard checks both the page and the answer.
  - The synthesis answer gains `methodology_label`, e.g. "lens: systematic review (no systematic review was run)".
- **Prompts**:
  - The comprehensive depth now asks for "a fuller synthesis of 2000+ words with detailed recommendations" plus `NO_RETRIEVED_STUDIES`. That sentence says no GRADE assessment, subgroup analysis or heterogeneity statement can be made without retrieved studies, and tells the model to say so and not produce one.
  - Brief and standard are byte-for-byte unchanged. The synthesise docstring no longer says "evidence report".
- **Page and registry**:
  - `toolRegistry.ts` research card: "A structured draft composed by the model, with no sources retrieved, ...".
  - Literature card: "A themed outline and search strategy for a review you would run ...".
  - `ScienceHub.tsx` (CRLF kept) has the same words; "in-house" is kept where true.
  - One line component `WhatThisIs` (`data-testid="science-what-this-is"`) is drawn beneath each of the four answers' text. It uses a new optional `DomainTool` prop, `renderAfter`, drawn right after the text. `renderExtra` draws above the text, and the brief asks for beneath.
- **Discovery**:
  - The `/api/tools/discover` docstring says "Names listed here; nothing is connected or registered".
  - Each external entry carries `connected: False` and `listing_basis`, and the constellation's metadata carries `listing_basis`. The answer is still a list.
  - The licensed scholarly index's entry is removed from `discovery_engine.py`, with a comment saying why.
- **Archive**:
  - `git mv` of `configs/constitutional/science_rules.json` and `agentic_core/reactor/science/cognitive_computing.py` to the same paths under `_archive/`, with an `_archive/README.md` "Later moves" entry.
  - The factory's `science:cognitive_computing` branch is removed; the generic class answers NOT_IMPLEMENTED.
  - One-line comments at the old sites: `reactor/science/__init__.py`, `factory.py`, and the one pattern reader, `products/OctoVeritasEngine/constitutional/gaas_validator_v2.py`.
  - The ten science registrations in `reactor/__init__.py` are prefixed "name only: ". `law_rules.json` is untouched.
- **Genesis**:
  - New `genesis.research_basis(served_by)`. The journey answer gains `research_basis`: "composed by <served_by> with no retrieval; no evidence cutoff; 'latest' is the model's own word ...".
  - The floor has its own wording, and a failed call says nothing was composed.
  - `GenesisJourney.tsx` shows it beside stage 3 (`data-testid="genesis-research-basis"`).

### W2301 (P10.2 cl 1-5): a GMP sign-off names the account bound to the signatory id
- **Roster** (`gmp_signoff.add_signatory`, `POST /gmp/roster`):
  - The body gains `account`. With sign-in on it is required (422 `account_required`) and must name an account on the platform, matched exactly (422 `no_such_account`). With sign-in off the entry is bound to none and says so.
  - Binding an id again keeps the replaced entry in `history`, said "unbound on <date> by <admin>".
  - The whole read-modify-write runs under one hold of the roster's `store_lock`.
- **Sign** (`gmp_signoff.sign`): refusals now come in this order:
  1. `no_qa_engaged` (unchanged)
  2. `signatory_not_on_roster` (unchanged)
  3. `not_submitted` (unchanged)
  4. `signatory_not_bound_to_caller` (new), refused when:
     - no account stands behind the call (sign-in off): "signing a GMP record needs sign-in, so the signer can be bound to an account";
     - the id is bound to no account;
     - the caller is not the bound account, administrator included: "the signatory id <id> is bound to another account; only that account can sign as it".
  - The roster is re-read under its own lock (records lock, then roster lock; nothing takes them in the other order) and held through the write, so a concurrent rebind is seen.
  - The route passes the signed-in username only when sign-in is on.
- **Identity words**:
  - A new signature stores `signer_identity_verified: "bound"` and `signed_by_account`. `_gmp_signer_identity` reads it as `identity_verified: "bound"` with "signed by the account bound to signatory id <id>; this platform does not check who the person behind the account is".
  - Older records keep False and FU-963's words, unrewritten. An unsigned record stays None. True is never written.
- **No model path**: the guard's census covers agentic_core/ai/, organism/, sandbox/ and swarm/, plus every module that imports the gateway (relative imports resolved). It flags an import of `sign`, a call of `<gmp module>.sign`, a `getattr` on the module, or the sign route. Planted imports (absolute, relative, module alias) are found; a module that only reads (`lookup`) is not flagged.
- **Words**: the guard scans science.py, gmp_signoff.py, ScienceHub.tsx and its fixture for "GMP-compliant", "GMP certified", "QA-approved by the platform" and "validated system".

### Records and docs
- **Rows**: six rows added with `scripts/followups.py add` (P10.1 ×4, P10.2 ×2) and closed `--because built`, each close note naming its guard. The row that removed artefacts carries `--check` (the import census). IDs were read back by title and are not typed in code.
- **RETENTION_REGISTER.json**: the GMP store's entry lists the roster's `account`, `added_by` and `history[*]` fields and the records' `sign_requested_by` and `signed_by_account`, with a sentence on them. test_w1716 holds fields ⊇ the drive's reach.
- **PAGE_GUARD_CENSUS.json**: re-written by `scripts/page_guard_census.py --write`.
- **ScienceHub.fixture.json**: recaptured by its own script. `w1004_capture.py` now also captures the four tools' floor answers; INDEX.json `written_by` gains W2300. EducationHub.fixture.json was not rewritten.
- **Spine**: two guards appended. Three pins moved on purpose with dated comments ("moved on purpose 2026-12-05: W2301 ..."):
  - test_w610: the sign-in-off sign-off is now refused, and the signed state is seeded in its pre-W2301 shape.
  - test_t2_a_gmp_sign_off...: FU-963's words held on seeded pre-W2301 records; the direct `sign()` call is now refused.
  - test_w1713 L2: the roster binds w1713-qa to ann and a new w1713-qb to bo; the sign-in-off OFF-1 sign-off is refused and withheld.

## Decisions for the reviewers
1. **Where the binding is enforced**: in `gmp_signoff.sign()` itself, not only the route. A direct caller with no account, or the wrong one, is refused too, so no path can sign around the route.
2. **Order of the refusals**: the new reason is checked fourth, after `not_submitted`, as the brief words it ("a fourth"). The record lookup before it stays within the caller's own records (W1713's `find`), so an unbound caller learns nothing of another person's record.
3. **One reason code covers both cases**: sign-in off and wrong account both use `signatory_not_bound_to_caller`, with different detail sentences. The brief names only one new reason.
4. **The bound account must exist**: with sign-in on, binding to an account not in the user store is refused, matched exactly with whitespace stripped. Otherwise an id could be bound to a name someone registers later. Case is not folded: "QA-One" is not "qa-one".
5. **Who a QA account can sign for**: W1713's scoping is unchanged. A bound QA account signs the records in its own reach; an administrator names `owner` but must also be the bound account. So signing another maker's record takes an administrator who is bound to the id. The brief's "an administrator is NOT exempt" is kept. Cross-account QA signing waits for SC16's panel, and I did not widen access here.
6. **Re-adding with sign-in off**: an id re-added with sign-in off is re-bound to no account, and its old binding goes into history. That is the conservative reading of "with sign-in off add_signatory records account: null".
7. **Census scope**: the brief says to fail on an import of `sign()` or a call to the route. `agentic_core/api/vsb.py` imports the gateway and `gmp_signoff` for `concerning()` only (F03), so the census flags importing or reaching `sign`, not importing the module.
8. **Where the line is drawn**: `what_this_is` goes beneath the text through a new `DomainTool` prop, `renderAfter`. `renderExtra` draws above, and other forms depend on it. No other form passes `renderAfter`, so nothing else changes.
9. **What the page shows**: if an answer carries no `what_this_is`, the page draws nothing; it never invents the words. The line also appends "Sources retrieved: N." from the answer.
10. **Floor wording**: `what_this_is` and `research_basis` on the floor say "the native floor (native), not by a model", following the repo's `is_floor_served` rule (served_by starting "native" is the floor). They never say "the model's".
11. **Methodology label scope**: added to the synthesis answer only. The brief puts it under the synthesise prompt, and the experiment-design answer keeps its shape.
12. **Hypotheses prompt**: "Novel contribution score (1-10)" is kept, as the brief keeps the novelty sentence. The score is labelled by `novelty_basis`, not removed.
13. **science_rules.json's one pattern reader**: the unimported validator under `products/` reads `configs/constitutional/{domain}_rules.json` by pattern. For "science" it now finds no file, which it already handles by returning []. It gets the old-site comment.
14. **GenesisJourney fixture not recaptured**: many tests read it, so a recapture would churn them. The vitest patches `research_basis` into the captured journey ("the same answer changed the ways the server changes it"). The server's own words are held by the spine guard's L6, on the floor and with a stood-in model.
15. **Figures re-derived**:
    - science.py's line numbers in the brief match the base. tools.py is CRLF (the brief did not say); kept CRLF.
    - The page census moved: tests_naming_a_page 543 → 545.
    - The register moved: 1684 → 1690 rows.
16. **The licensed index's name**: not written in any new comment or served text. The guard checks its absence by that name.
17. **Mistake made and undone**: an early `followups.py add` meant only to test whether slot P10.1 was valid created a row titled "x" (FU-2188). The three register files it touched held none of my changes at that point, so I restored them from git with `git checkout --`. `check` showed 1684 rows again. The real rows were then added, so FU-2188 is now the first of my six.

## Checks

| Command | Result |
|---|---|
| `pytest -k "test_w2300_ or test_w2301_"` (isolated data dir) | 2 passed |
| Python blinds W2300: `SC01_BLINDS=w2300 python scripts/round_tools/blinds.py .lane/blinds_w2300.py -k test_w2300_` | 5/5 BLIND(red), bad 0 |
| Python blinds W2301: `SC01_BLINDS=w2301 python scripts/round_tools/blinds.py .lane/blinds_w2300.py -k test_w2301_` | 6/6 BLIND(red), bad 0 |
| Vitest blinds: `python .lane/blinds_w2300_vitest.py` | 4/4 BLIND(red), bad 0 (bytes restored, sha checked) |
| Neighbours W2300: `-k "test_w858_ or test_w1754_ or test_w1508_ or test_w642_ or test_w648_ or test_w470_ or test_w1255_ or test_w1027_ or test_w506 or test_w415 or test_w1769 ..."` | 26 passed, 1 failed: test_w1769 (L3, the monkeypatch seam), which fails the same way on an untouched base worktree (environment: pytest 9.1.1 leaves the instance attribute); its L1/L4/L5/L2 pass before L3. No test_w415 exists at this base |
| Neighbours W2301: `-k "test_w1713_ or test_w963 or test_w868 or test_w692_ or test_w610_ or test_w1716_ or test_w1719_ or test_t2_a_gmp or test_w909_ or test_w1143_no_document or test_w499_"` | 14 passed |
| Every spine test naming a changed file (127 tests, 3 slices) | 126 passed; test_w1738 was red until `scripts/page_guard_census.py --write`, then passed |
| Final: `-k "test_w2300_ or test_w2301_ or test_w1716_ or test_w1717_ or test_w1738_fu399 or test_w1713_ or test_t2_a_gmp or test_w610_ or test_w1004_ or test_w824_"` | 12 passed |
| `python scripts/followups.py check` | ok: 1690 rows, 242 plan items |
| `python scripts/literal_outcomes.py` | ok: 818 handlers, 88 typed outcomes all allowed |
| `python scripts/readme_figures.py --check` | ok |
| `python scripts/privacy_facts.py --check` | not present at this base |
| `python scripts/quran_content_scan.py` | ok (no new unclassified Arabic run) |
| `npm ci` (apps/workstation-superapp) | done with `--ignore-scripts --cafile=<system bundle>`: the sandbox's TLS proxy and onnxruntime-node's GPU-binary postinstall (404) fail otherwise |
| `npx vitest run src/pages/domains/ScienceHub.test.tsx --no-cache --no-file-parallelism` | 9 passed |
| `npx vitest run src/pages/synthesis/GenesisJourney.test.tsx --no-cache --no-file-parallelism` | 11 passed |
| `npx vitest run --no-cache` (full frontend suite, once) | 260 files, 1352 tests passed |
| `npx tsc --noEmit` | clean |
| `npx vite build --outDir <tmp>` | built (output outside the tree) |

Known base reds were not chased: test_w593_p220_bcdef, test_w1012_, test_w703. test_w1769's L3 is an environment red (above).
