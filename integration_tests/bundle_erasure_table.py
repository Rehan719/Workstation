"""G186 (FU-3516, P16.21 clause 4) - THE ERASURE'S OWN TABLE AGAINST THE BUNDLE'S RULES. Not a test module.

Every row of retention.ERASERS and of erase_person.HOOKS is in ERASED_AND_CARRIED, with the rules of
agentic_core/migration/bundle.py that carry what it takes, or in LEFT_OUT_OF, with the kind of THE_EXCEPTION it is of (the
Owner's ruling of 2026-12-26: safety, security and administration records, each kind named with why). wrong() says what is
not so. It stands beside bundle_left_out.py: the module itself names a store it leaves out in its table LEFT_OUT alone."""
from __future__ import annotations

ERASED_AND_CARRIED = {
    "user_workspace": ("user_workspace/*.json",), "projects": ("projects/*.json",),
    #  G186 step 4 (FU-3824)
    "synthesis_outputs": ("synthesis_outputs/*",), "made_files": ("made_files/*.json",), "proposals": ("proposals/*.json",),
    "journey_artefacts": ("journey_artefacts/*.json",), "realms": ("realms/*.json",),
    "support_tickets.json": ("support_tickets.json",), "user_satisfaction.json": ("user_satisfaction.json",),
    "support_claims.json": ("support_claims.json",), "feedback.json": ("feedback.json",),
    "ingestion_registry.json": ("ingestion_registry.json", "uploads/*"), "memory.json": ("memory.json",),
    "interactions.db": ("interactions.db",), "sign_in_days.json": ("sign_in_days.json",),
    "work_budget.json": ("work_budget.json",), "care/holds.json": ("care/holds.json",), "people/seats.json": ("people/seats.json",),
    "computed:agentic_core/org/comms.py:_channels_path": ("org/*/channels.json",),
    "computed:agentic_core/org/comms.py:_messages_path": ("org/*/messages/*/seg/*.json", "org/*/messages/*/head.json",
                                                          "org_between/*/seg/*.json"),
    "ops_alerts.json": ("ops_alerts.json",), "computed:agentic_core/notifications.py:_path": ("notifications/*.json",),
    "computed:agentic_core/org/meetings.py:_path": ("org/*/meetings.json", "org/*/meetings.json: minutes adopted"),
    "wellbeing/entries.json": ("wellbeing/entries.json",),
    "qep_circle.json": ("qep_circle.json", "qep_circle_recordings/*", "qep_circle.json: what a circle's teacher set"),
    "qep_plan_imports": ("qep_plan_imports/*.json",), "immersive/palaces.json": ("immersive/palaces.json",),
    "qep_authored_lessons": ("qep_authored_lessons/*.json",), "qep_explanation_requests": ("qep_explanation_requests/*.json",),
    "qep_lesson_completions": ("qep_lesson_completions/*.json",), "children_practice": ("children_practice/*.json",),
    "pricing_choices.json": ("pricing_choices.json",), "model_usage_tally.json": ("model_usage_tally.json",),
    "pricing_terms_kept.json": (), "digital_twins": ("digital_twins/*.json",), "hifz_progress": ("hifz_progress/*.json",),
    "qep_gamification": ("qep_gamification/*.json",), "qep_production.json": ("qep_production.json",),
    "genesis_journeys": ("genesis_journeys/*.json",),
    "computed:agentic_core/api/agreements.py:_path": ("agreements.json", "agreement_parties.json", "assets.json"),
    "legal/artefacts.json": ("legal/artefacts.json",), "forge_runs.json": ("forge_runs.json",),
    "forecasts_cache.json": ("forecasts_cache.json",), "agentic_core/api/v250/treaties.py:DRAFTS": ("treaty drafts",),
    "federation_twins.json": ("federation_twins.json",),
    "computed:agentic_core/science/evidence.py:_path": ("science/evidence/*.json",),
    "capital_fund.json": ("capital_fund.json",), "change_control": ("change_control/*.json",),
    "computed:agentic_core/science/gmp_signoff.py:_p": ("science/gmp_*.json",),
    "ops_incidents.json": ("ops_incidents.json",), "ops_diagnoses.json": ("ops_diagnoses.json",),
    "vsb_assurance": ("vsb_assurance/*.json",), "commissions.json": ("commissions.json", "commissions.json: bd_plans"),
    "org_g17": ("org/*/ai_roles.json", "org/*/assignments.json", "org/*/knowledge.json", "org/*/meeting_records.json",
                "org/*/standing_order.json"),
    "org_g28": ("org/*/mentoring.json", "org/*/challenges.json", "org/*/pathways.json"),
    "ops_verifications.json": ("ops_verifications.json",), "ops_knowledge.json": ("ops_knowledge.json",),
    "ops_support_consents.json": ("ops_support_consents.json",), "ops_action_runs.json": ("ops_action_runs.json",),
    "ops_entity_actions.json": ("ops_entity_actions.json",), "science_reviews": ("science/evidence/*.json",),
    "ingestion_adapter": ("ingestion/adapter.json",),
    "org_cascade_runs.json": ("org_cascade_runs.json",), "proposed_catalogue.json": ("proposed_catalogue.json",),
    "swarm_runs.json": ("swarm_runs.json",), "qep_intel": ("qep_intel/adaptation_registry.json",),
    #  G186 step 5 (FU-3826): agentic_core/person_rows.py's two tables, and the stores with a rule of their own
    "handoffs": ("handoffs/*.json",), "agent_messages": ("agent_messages/*.json",), "horizon/lessons.json": ("horizon/lessons.json",),
    "horizon/intent.json": ("horizon/intent.json",), "horizon/consumption.json": ("horizon/consumption.json",),
    "resource_compositions.json": ("resource_compositions.json",), "composition_runs.json": ("composition_runs.json",),
    "assembly_specifications.json": ("assembly_specifications.json",), "deliverables.json": ("deliverables.json",),
    "swarm_cascades.json": ("swarm_cascades.json",), "meeting_log.json": ("meeting_log.json",),
    "board_directives.json": ("board_directives.json",), "delivery_acceptances.json": ("delivery_acceptances.json",),
    "avatars/ratifications.json": ("avatars/ratifications.json",), "qms_state_vbs.json": ("qms_state_*.json",),
    "deliverable_costs.json": ("deliverable_costs.json",), "entity_specialists.json": ("entity_specialists.json",),
    "entity_signatures.json": ("entity_signatures.json",),
    "computed:agentic_core/economy/profiles.py:_path": ("entity_profiles/*.json",), "economy_invoices.json": ("economy_invoices.json",),
    "economy_owner_accruals_pending.json": ("economy_owner_accruals_pending.json",), "vsb_contracts.json": ("vsb_contracts.json",),
    "marketplace": ("marketplace/*.json",), "marketplace/receipts": ("marketplace/receipts/*.json",),
    "operations_outcomes.json": ("operations_outcomes.json",), "method_amendments.json": ("method_amendments.json",),
    "method_breaches.json": ("method_breaches.json",), "economy": ("economy/*_ledger.json",),
    "transformation_runs": ("transformation_runs/*.json",), "evolution_proposals.json": ("evolution_proposals.json",),
    "integration": ("integration/*.json",), "token_ledger_snapshot.json": ("token_ledger_snapshot.json",),
    "quarantine": (),                                   # rows taken out of use, set aside: said in the file (ASIDE_SAID)
    "migration_bundles": (),                            # copies of these same records, held until fetched
    "economy_obligations": ("economy_obligations/*.json",), "economy_funding": ("economy_funding/*.json",),
    "reflection_private": ("reflection_private/*.json",), "qep_institutions.json": ("qep_institutions.json",),
    "qep_trust": ("qep_trust/ledger.json",), "qep_trust/interest.json": ("qep_trust/interest.json",),
    "customers": ("customers/*.json",), "child_facts.json": ("a child's days, limits and theme", "a child's consent record"),
    "agui_runs": ("agui/*",), "qep_translations.json": ("qep_translations.json",),
    "qep_count_permissions.json": ("qep_count_permissions.json",), "qep_community.json": ("qep_community.json",),
    "ask_scholar_ai_answers.json": ("ask_scholar_ai_answers.json",),
    "qep_teaching_sessions.json": ("qep_teaching_sessions.json",), "qep_teaching_records.json": ("qep_teaching_records.json",),
    "agent_registry": ("agent_registry/*.json",), "interop_commerce": ("interop/commerce/records.json",),
    "ivva/runs.json": ("ivva/runs.json",), "migrations/readers": ("migrations/*/assimilated.json",),
}
#  {the erasure's row: which kind of THE_EXCEPTION it is of}, judged by what the store holds
LEFT_OUT_OF = {
    "care/reviewers.json": "whether you are named", "scholar_roster.json": "whether you are named",
    "qep_teachers.json": "whether you are named", "qep_lesson_authors.json": "whether you are named",
    "admin_actions.jsonl": "an administrator's acts", "record_returns.json": "an administrator's acts",
    "teacher_vetting.json": "a teacher's vetting", "qep_moderation.json": "a teacher's vetting",
    "second_factor.json": "your second factor", "outside_signin.json": "your second factor", "mcp": "your second factor",
    "g111_service_identities": "your second factor",
    #  the name of the administrator who acted on the platform's own settings
    **dict.fromkeys(("capability_decisions.json", "model_lifecycle.json", "ops_approvals.json", "review_misses.json",
                     "avatars/balance_objectives.json", "organism_config.json", "organism_config_history.json",
                     "organism_suspension.json", "ops_briefs.json"), "an administrator's acts"),
    #  G176, in bundle.LEFT_OUT by its own reason (COMPLAINTS_SAID): it is kept without its maker's account, so a file that
    #  carried one would say who complained; the erasure finds one by the contact typed in it
    "data_complaints.json": "complaints about how data is used",
}


def wrong(erasers=None, hooks=None) -> list:
    """What is not so between the two tables, said; [] when nothing is."""
    from agentic_core import retention as R
    from agentic_core.auth import erase_person as EP
    from agentic_core.migration import bundle as B
    erased = set(R.ERASERS if erasers is None else erasers) | set(EP.HOOKS if hooks is None else hooks)
    carried, left = set(ERASED_AND_CARRIED), set(LEFT_OUT_OF)
    rules = {r[0] for r in B.PERSON_STORES} | {r[0] for r in B.PERSON_PARTS} | set(B.PERSON_READ)
    kinds = [what for _kind, what, _why in B.THE_EXCEPTION]
    by_name = {s: what for what, *_why, stores in B.LEFT_OUT.values() for s in stores}      # left out by name, its reason said there
    return ([f"{k}: the erasure takes it, and the person's file neither carries it nor says why not" for k in sorted(erased - carried - left)]
            + [f"{k}: said twice" for k in sorted(carried & left)] + [f"{k}: no eraser" for k in sorted((carried | left) - erased)]
            + [f"{k}: no rule reads {p}" for k, ps in ERASED_AND_CARRIED.items() for p in ps if p not in rules]
            + [f"{k}: of no kind the file says" for k, w in LEFT_OUT_OF.items()
               if by_name.get(k) != w and sum(what.startswith(w) for what in kinds) != 1]
            + [f"{k}: not one of the three kinds" for k, *_rest in B.THE_EXCEPTION if k not in ("safety", "security", "administration")])
