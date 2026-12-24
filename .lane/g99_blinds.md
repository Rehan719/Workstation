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

# Review 2's blinds

How: copies of review 2's commit (tracked files only) under the run's temp folder, defects planted a set at a time, the
copies thrown away; the worktree was never planted. Each red guard's own text was read and names its defect. Unplanted:
the round's file 27 passed; the spine's guards below green.

| defect planted | guard seen red |
|---|---|
| migrations.py: an expired request counts as waiting again | test_g99_review2_a_request_past_its_expiry_ |
| ai_participant.py: the forecast refusal off | test_g99_review2_every_answering_door_ (its channel leg) |
| native_ai.py: /tree no longer reads reserved_help (other copy) | the same guard, naming /native-ai/tree |
| staging.py: the record's history without who stated the charset | test_g99_review2_a_latin1_file_ |
| staging.py: the record keeps its guess after the statement (other copy) | the same guard, and test_fu3041_ |
| centre.py: paused sources shown to any reader | test_g99_review2_a_pause_made_by_the_reader_ |
| remote.py: the drift's sentence no longer the page's (other copy) | the same guard |
| jobs.py: a live job's units also put in the roll's sum | test_g99_review2_a_job_still_running_ |
| ledger_ends.py: an ended record not laid over the ledger | test_fu3056_every_end_ |
| stop.py: a stop over a damaged record ends nothing in the file | test_g99_review1_a_stop_made_while_ |
| pull.py: the socket opened to the name, not the address checked | test_fu3043_ |
| kit.py: an added file not looked for | test_fu3055_ |
| spend_ledger.py: no commission named to reserve() | test_fu3065_ |
| spine.yml: the line-height step made advisory (`|| true`) | test_fu3054_, and the spine's test_w1678_ |
| avatars/api.py: the door not retired | test_fu3069_, test_g99_review1_the_retired_, and the spine's round8_honesty and test_w3100_ |
| avatars/api.py: the kept code's switch, class and money checks off | the spine's round8_honesty, test_w1508_, test_w2003_, test_w3100_ |
| appearance_smoke.mjs: a closed row still excuses (FU-3053 marked done) | test_g105_a3_ |
| README.md: the operation count as the build left it (not planted, found) | test_w499_ |

# The fix run's blinds

How: a copy of the fix run's commit under the run's temp folder, one defect at a time, each file put back after. Run: the
two test_g99_fix_ guards and G94's append_only guard. Unplanted 3 passed; restored 3 passed.

| defect planted | guard seen red |
|---|---|
| revocations.py: an emptied record reads as none (the base's code) | test_g99_fix_a_damaged_ ("a peer was admitted on a damaged record"), and G94's append_only |
| revocations.py: a folder that may not be looked into reads as none (the base's behaviour) | test_g99_fix_a_damaged_ |
| revocations.py: nesting too deep to parse not caught (the base's code) | test_g99_fix_a_damaged_ (RecursionError) |
| peers.py: no act is made over a damaged record (the base's behaviour) | test_g99_fix_a_damaged_, and G94's append_only (StoreUnavailable) |
| peers.py: EVERY change is made over a damaged record | both (did not raise) |
| stop.py: the stop's suspension not said to be narrowing | test_g99_fix_a_damaged_ ('approved' == 'suspended') |
| grants.py: an erasure stops at a damaged record | test_g99_fix_a_damaged_ (StoreUnavailable) |
| snapshots.py: interop/admissions.json restorable (the base's code) | test_g99_fix_no_restore_ (did not raise Refused) |
