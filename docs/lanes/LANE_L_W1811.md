# LANE-L W1811: equipment arrangements as the document states them, the accounting handed on (P5.18 clause 6)

Built in lane L (the Owner's local session) on branch `lane-l`, on top of W1810 (the same files, as the brief orders).
Nothing here is legal, tax or accounting advice.

## What it builds
1. THE RECORD. `POST /api/v1/agreements/{aid}/equipment` enters an arrangement (id `eqa-...`); an agreement may hold
   several. `PUT /api/v1/agreements/{aid}/equipment/{eid}` changes one from its hash.
   - Terms: `kind`, `owns`, `possesses`, `maintains`, `insures`, `returned`, `returned_when`, each `{as_stated, clause}`,
     kept as `{as_stated, clause, entered_by, entered_at}`. A term with no clause is refused. `kind` is `purchase`,
     `hire`, `lease`, `hire-purchase`, `service subscription` or `not stated` as the document states it (case folded);
     anything else is refused with "This platform decides no kind, and reads none from the supplier's label."
   - Nothing is inferred: only the terms entered appear; the rest are listed by name in `not_entered`, with the route's
     sentence. Who owns, possesses, maintains and insures are the document's words, not party records.
   - `supplier_label` `{as_stated, clause}` is kept as a label, with the route's sentence that it is not the kind and no
     treatment is read from it. It never replaces the kind.
   - A change from an old hash is refused (409), a change that changes nothing is refused (400), an unknown
     arrangement is 404; the version replaced is kept in the arrangement's `history`. After the agreement's end nothing
     is entered or changed (409).
2. THE LINK. `asset_id` names an asset record of the agreement's own maker that the caller reaches (anything else is
   refused as "not one", as any unknown id is). The arrangement shows `{asset_id, what}`; the asset's record
   (`GET /api/v1/assets/{id}` and the listing) gains `arrangements`: each arrangement on an agreement of the asset's own
   maker that names it, by agreement id, title, arrangement id and the kind as stated. Nothing else in assets.py
   changes: the six facts are computed as before and never read from an arrangement.
3. THE HAND-OFF. Each arrangement's `hand_off`: `accounting_treatment` is always "not inferred: handed to the entity's
   money item (P5.9)", `listed_as` "declared, not assessed" (what W1806's view lists it under), `reporting_regime` as
   the person states it with who and when (or "The reporting regime is not stated."), the route's sentence that no tax
   or accounting outcome is stated, and the row `frc-frs-102-periodic-review-2024` as the register holds it (read
   date, page, who read it, what was not read, `stands`, recently checked). A request carrying `accounting_treatment`
   or `treatment` is refused with the hand-off's own reason, and nothing is kept.
4. THE PAGE. `components/law/EquipmentPanel.tsx`, drawn once in the agreements panel's open record, directly after the
   premises panel. It draws each arrangement (terms, not entered, label, asset, hand-off, the review's row), enters a
   new one or changes a chosen one from its hash, chooses an asset from the person's own asset records (read from
   `/api/v1/assets` only once there is an equipment block to draw), and says each failure in its own place. The asset's
   page (AssetsPanel.tsx) names each arrangement that names the asset.

## Rows it would register (the cloud registers them at integration)
- Title: "An agreement record cannot hold an equipment arrangement (purchase, hire, lease, hire-purchase or a service
  subscription) as the document states it, and nothing hands its accounting treatment to the entity's money item
  (P5.18 clause 6)"
  - Why: P5.18 clause (6): equipment arrangements are recorded as the document states them (who owns, possesses,
    maintains and insures, what is returned and when), and the accounting treatment is never inferred from a
    supplier's label and is handed to the finance item (P5.9) with the reporting regime stated; P5.19: an asset record
    is held under an agreement record. Before this round agreements.py had no equipment fields.
  - Slot: P5.18. Severity: medium.
  - Files: agentic_core/api/agreements.py, agentic_core/api/assets.py (the link only),
    apps/workstation-superapp/src/components/AgreementsPanel.tsx,
    apps/workstation-superapp/src/components/AssetsPanel.tsx (the asset's page names the arrangement),
    apps/workstation-superapp/src/components/law/EquipmentPanel.tsx (+ .test.tsx, .fixture.json),
    integration_tests/test_lane_l_w1811.py.
  - ACCEPT: test_w1811_an_equipment_arrangement_is_recorded_as_stated_and_its_accounting_is_handed_on_never_inferred
    passes and fails with any of the blinds below planted; EquipmentPanel.test.tsx passes; an arrangement keeps each
    term with its words, clause, who and when, keeps the supplier's label as a label beside the kind stated, names its
    asset record and is named by it with the asset's six facts unchanged, and its accounting treatment reads "not
    inferred" with the regime as stated whatever the label.

## Rows it closes
- The row above (registered and closed in this round).

## Coverage row (the cloud's ruling 1: scripts/coverage_register.py and docs/COVERAGE_REGISTER.json unchanged here)
Add at integration, once the guard is in the spine:
```json
{"id": "law-equipment-arrangements", "domain": "Law",
 "subject": "Recording an equipment arrangement as the document states it",
 "nation": "Any: the record states no rule of law and no accounting treatment",
 "state": "journey",
 "driven_by": "test_w1811_an_equipment_arrangement_is_recorded_as_stated_and_its_accounting_is_handed_on_never_inferred",
 "today": "on the Law page, inside an agreement record, a signed-in person enters an equipment arrangement as the document states it (purchase, hire, lease, hire-purchase, a service subscription or not stated; who owns, possesses, maintains and insures it; what is returned and when), each against the clause it was read from with who and when; the supplier's label is kept as a label; the arrangement names an asset record of theirs and the asset's page names it, its six facts unchanged; the accounting treatment is never inferred and is handed to the entity's money item with the reporting regime as stated; nothing is kept before sign-in, and nothing here is legal, tax or accounting advice (built in lane L, W1811)"}
```

## The guard and the blinds
Guard: `integration_tests/test_lane_l_w1811.py::test_w1811_an_equipment_arrangement_is_recorded_as_stated_and_its_accounting_is_handed_on_never_inferred`
(legs L0, L1, L2, L3 and W), with its own copy of the spine's `client` fixture.
Rendered test: `apps/workstation-superapp/src/components/law/EquipmentPanel.test.tsx` (7 tests; the last two mount the
agreements panel and the assets panel). Fixture captured from the routes on a scratch store with made-up parties.

Each blind was planted by hand, run, and the file's bytes restored (all restored byte for byte, guard green after):
| Blind | Planted | Caught at |
|---|---|---|
| B0 | the base: agreements.py, assets.py and both panels as on lane-l's W1810 commit | L0, the route is not there (404) |
| B1 | map the supplier's label to a treatment ("a lease, on the balance sheet") | L1's own-words check, before L3's exact hand-off |
| B2 | drop the clause: the clause made optional | L1, a term with no clause was kept (200) |
| B3 | change an asset fact through the link: the arrangement read as the asset's insurance evidence | L2, "an asset's fact changed" |
| B4 | the supplier's label read as the kind | L1, the kind stated was replaced |
| B5 | a planted treatment accepted and dropped instead of refused | L1's refusals (the treatment was kept as a 200) |
| B6 | the asset's record does not name the arrangement | L2, no `arrangements` on the asset |
| B7 | the agreements panel does not draw the equipment panel | W, the import and the render are missing |
| V1 | the label drawn as the kind | EquipmentPanel.test.tsx, the terms test |
| V2 | the treatment drawn from the label | EquipmentPanel.test.tsx, the hand-off test |
| V3 | the asset's page draws no arrangement | EquipmentPanel.test.tsx, the asset's-page test |
| V4 | the equipment panel not drawn in the agreements area | EquipmentPanel.test.tsx, the agreements-area test |

## Tests run (one at a time)
- `python -m pytest integration_tests/test_lane_l_w1811.py -q`: 1 passed; `integration_tests/test_lane_l_w1810.py`: 1
  passed (the agreement answer now carries `equipment` too).
- vitest, one file at a time: EquipmentPanel.test.tsx 7 passed; PremisesPanel.test.tsx 8 passed;
  AgreementsPanel.test.tsx 19 passed; AssetsPanel.test.tsx 9 passed (their fixtures predate this round; the panels
  draw nothing for an answer without `equipment` or `arrangements`).
- `npx tsc --noEmit`: clean.
- Neighbours, by name in the spine (`-k`), one run: test_w1143_no_document,
  test_w499_the_plan_projects_only_the_work_a_round_closes, test_w1080, test_w1081, test_w1082, test_w1083, test_w1084,
  test_registers_a_named_source_has_a_row, test_w868, test_w1014, test_w909_fu399: 11 passed; then test_w711, run on
  its own: 1 passed.

## Files
- Named by the brief and touched: agentic_core/api/agreements.py; agentic_core/api/assets.py (the link only: one
  imported name and the `arrangements` field of the asset's answer); components/law/EquipmentPanel.tsx (+ test,
  fixture); AgreementsPanel.tsx (one import, one render, the `equipment` field on its type).
- Named by the brief and NOT touched, by the lane's rules: docs/COVERAGE_REGISTER.json (the row is above);
  integration_tests/test_mvp_spine.py (the guard is in its own file).
- Outside the brief: apps/workstation-superapp/src/components/AssetsPanel.tsx (one block: the asset's page names the
  arrangement, as scope 2 asks); README.md, its figures line again (670 to 672 API operations, 630 to 632 distinct
  paths), held by test_w499; at integration it is set to the merged tree's measure.

## Left for later rounds, as the brief orders
- W1806's view lists `hand_off` under "declared, not assessed": not built here; the field it reads is in place.
- An approval is bound to the premises record's hash (W1810), not to an arrangement's: the brief for this round asks
  for no binding. Whether a change to an arrangement should end an approval is a question for the cloud's review.

## Reviews
The brief asks for two reviews (legal and money first, ordinary second). They are not held in the lane; the cloud
holds them at integration. The lane's own read before committing: no treatment, tax or accounting outcome is stated;
no finance product is compared; no supplier or lender is named; the label never stands for the kind.
