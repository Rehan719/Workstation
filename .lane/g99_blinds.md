# G99 blinds (W3446)

How: two copies of the round's tree (tracked files only) under the run's temp folder; each defect below planted in a copy, integration_tests/test_g99_cleanup.py run there once per set, the copy thrown away. The worktree itself was never changed, so there was nothing to restore in it. The defects of a set were planted together; each guard's own failure text was read, and named its own defect. Result: set 1, 14 failed and 1 passed; set 2, 12 failed and 3 passed; the unplanted tree, 15 passed.

Passed in both sets because no defect was planted for it there: test_g99_the_centre_page_offers_the_three_acts. Planted by itself afterwards (Centre.tsx no longer draws PausedSource): red. test_fu3069_ and test_fu3054_ have one defect each, in set 1.

## Set 1

| file | the line as built | the defect planted |
|---|---|---|
| agentic_core/avatars/api.py | `AVATAR_TRANSCRIBE_RETIRED = True` | `AVATAR_TRANSCRIBE_RETIRED = False` |
| .github/workflows/spine.yml | `node scripts/arabic_line_height_check.mjs` | `true` |
| apps/workstation-superapp/src/pages/synthesis/GenesisJourney.tsx | `aria-label="Steps of the journey" tabIndex={0}` | `aria-label="Steps of the journey"` |
| agentic_core/ai/spend_ledger.py | `rid = reserve(_COMMISSIONED.get(),` | `rid = reserve(None,` |
| agentic_core/interop/delegation.py | `used += sum(n for did, n in rolled.items() if did in members)` | `used += 0` |
| agentic_core/legal/specialist.py | `return _fr3037.door_help(*pairs)` | `return None` |
| agentic_core/api/migrations.py | `if waiting: r = waiting[0]` | `if False: r = waiting[0]` |
| agentic_core/api/migrations.py | `gone = M.lapsed(rec) if gone: raise HTTPException(status_code=409, detail=f"{gone}: nothing is filed` | `gone = None if gone: raise HTTPException(status_code=409, detail=f"{gone}: nothing is filed` |
| agentic_core/migration/sources/files.py | `if _STATED.get():` | `if False:` |
| agentic_core/migration/sources/remote.py | `if not (sep and kind in KINDS):` | `if not (sep and kind in KINDS): continue` |
| agentic_core/adapters/pull.py | `con._create_connection = (` | `con._unused = (` |
| agentic_core/adapters/agents/kit.py | `return bundle_refusal(agent, program, pin) if agent.bundle else None` | `return None` |
| agentic_core/interop/ledger_ends.py | `return _lay(rows, _Marks(lines(ledger)))` | `return rows` |

## Set 2

| file | the line as built | the defect planted |
|---|---|---|
| apps/workstation-superapp/src/pages/enterprise/VSBEconomy.tsx | `htmlFor="economy-costs"` | (removed) |
| agentic_core/organism/jobs.py | `with _sl3065.commissioned(job.get("commission_id")):` | `with _sl3065.commissioned(None):` |
| agentic_core/organism/jobs.py | `"kept": len(kept), "given": given}` | `"kept": len(kept), "given": {}}` |
| agentic_core/ai/forecast_rule.py | `if got: from` | `if got and where == 'never': from` |
| agentic_core/api/migrations.py | `if st.get("state") not in ("planned", "blocked", "stopped_by_authority"):` | `if False:` |
| agentic_core/api/migrations.py | `kind, args = ST.RELEASE_KIND, ST.release_args(mandate_id, b["item_id"])` | `kind, args = ST.RELEASE_KIND, {**ST.release_args(mandate_id, b["item_id"]), "x": 1}` |
| agentic_core/migration/staging.py | `if not p.is_file() or not F.decodes(p, charset):` | `if not p.is_file():` |
| agentic_core/api/migrations.py | `if not isinstance(b["reason"], str) or not b["reason"].strip():` | `if False:` |
| agentic_core/adapters/pull.py | `return a.is_global or (own and a.is_private)` | `return True` |
| agentic_core/adapters/agents/kit.py | `if seen != set(files):` | `if False:` |
| agentic_core/interop/ledger_ends.py | `rid not in m.lifted and (rid == lifting or rid not in m.stops):` | `rid not in m.lifted:` |
| agentic_core/interop/ledger_ends.py | `if r.get("lifted_at") and rid in m.stops and rid not in m.lifted and rid != lifting:` | `if False:` |
| agentic_core/interop/ledger_ends.py | `if rid in m.held and r.get("state") != m.held[rid] and rid != moving:` | `if False:` |

## FU-3047: P5.14 clause 2's guards (M-EXCH), in a copy of the base

| guard | the defect planted | seen |
|---|---|---|
| test_w678_the_method_says_how_far_it_trails_the_work | method._method_currency answers MET where it is UNMET | red ('MET' == 'UNMET'), restored green |
| test_w678_the_settings_object_never_prints_a_secret | the first secret field of config.Settings printed again (repr=True) | red, restored green |
| test_w696_a_batch_of_lessons_is_one_change_record_and_a_faulty_batch_files_none | lesson M-EXCH-01 with an empty `apply` in docs/DELIVERY_METHOD.json | red (names M-EXCH-01), restored green |
| test_w1234_the_owners_reports_... | lesson M-EXCH-09 (of the 27 ruled as one batch) with an empty `apply` | red, restored green |

A first try for the second and the fourth stayed green: the defect planted (a comment's words; a lesson of another ruling) was not one those guards read. The defects above are the second try. Restored: 4 passed.

# Review 1's blinds

How: a copy of 078f56dc under the run's temp folder with only integration_tests/test_g99_cleanup.py replaced, so every
defect is the build's own code (the transcribing door's flag was set False by hand). Each guard red there, green in the
worktree (7 passed).

| guard (test_g99_review1_) | the defect in the copy | how it went red |
|---|---|---|
| no_special_address_ | own_network and is_global as built | the site-local address was allowed |
| an_unread_folder_ | os.walk with no onerror | "it would have started" |
| an_emptied_record_ | an empty record read as none | did not raise StoreUnavailable |
| a_stop_made_while_the_record_is_damaged_ | the stop's own row only | revoked [], the job not reached |
| no_restore_ | jobs and spend restorable | did not raise Refused |
| a_forecast_ask_split_ | each field alone, no folding | reserved_help answered None |
| the_retired_transcribing_door_ | AVATAR_TRANSCRIBE_RETIRED = False | 503, not 410 |
