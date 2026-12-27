"""G149 (FU-3046; P5.14, the critic's A10 of 2026-11-21) - EVERY STORE JUDGED ONCE: DOES A RECORD OF IT WAIT ON A PERSON?

agentic_core/api/waiting.py is the one list of what waits on a person. Its stores were found by a census made once (W1087),
so a store added since could hold something waiting and be missing from the list with nothing saying so. Here every store the
code writes (agentic_core/retention.enumerate_stores) is in one of three places:
  READ      the list reads it; the name is the function of waiting.py that does (or that reads what it holds);
  NOT_READ  a record of it can wait on a person and the list does not read it yet: the sentence is on the list itself
            (waiting.NOT_READ_YET is made from these), so an empty list is never taken for nothing waiting there;
  NOTHING   nothing in it waits on a person, or what waits is read elsewhere: why, a group of stores to a reason.
A store may be in READ and NOT_READ at once when the list reads one kind of its records and not another. Its guard
(integration_tests/test_g149_safety.py) is red for a store in none of them, for a name no code writes, and for a store
in NOTHING with another. Judged on 26 Dec 2026 from what each store's module says of itself and the states its records
carry, not by driving each one; a judgement found wrong is corrected here."""
from __future__ import annotations

from typing import Dict, List, Tuple

READ: Dict[str, str] = {
    "avatars/ratifications.json": "_cosigns",
    "change_control": "_changes",
    "computed:agentic_core/api/agreements.py:_path": "_agreements",
    "computed:agentic_core/science/gmp_signoff.py:_p": "_gmp",
    "computed:agentic_core/vbs/qms.py:_load_state": "_defects",
    "computed:agentic_core/vbs/qms.py:_save_state": "_defects",
    "delivery_acceptances.json": "_deliveries",
    "entity_assets.json": "_assets",
    "evolution_proposals.json": "_proposals",
    "legal/artefacts.json": "_artefacts",
    "mcp": "_emergency_access",
    "method_amendments.json": "_owner_rows",
    "org_cascade_runs.json": "_deliveries",
    "projects": "_projects",
    "proposals": "_projects",
    "proposed_catalogue.json": "_catalogue",
    "qms_state_vbs.json": "_defects",
    "review_misses.json": "_review_checks",
    "root:PROJECTS_DIR": "_projects",
    "root:PROPOSALS_DIR": "_projects",
    "scholar_pack_decisions.json": "_reviews",
    "scholar_review.json": "_reviews",
    "scholar_roster.json": "_reviews",
    "data_complaints.json": "_data_complaints",
    "support_tickets.json": "_tickets",
    "vsb_contracts.json": "_contracts",
    "vsb_entities": "_entities",
}

#  G155 (FU-3444) - the nineteen kinds this census first named as not read yet, each read now: the kind, the function that
#  reads it for whoever may act on it, and the stores it is in. An outside agent's task and paused run are decided on a
#  Change Control record (protocol.delegate, a2a.input, agui.interrupt), which the list reads from Change Control
READ_KINDS: Dict[str, Tuple[str, Tuple[str, ...]]] = {
    "a safeguarding concern waiting for the safeguarding lead": ("_safeguarding", ("safeguarding_queue.jsonl",)),
    "an administrator's request to reach your business's records, waiting for your consent":
        ("_access_requests", ("mcp",)),
    "a clinical score held for a named reviewer": ("_care_holds", ("care/holds.json",)),
    "a report, a flag or an appeal waiting for a moderator of the Quran platform":
        ("_moderation", ("qep_moderation.json",)),
    "an interface translation waiting for its named reviewer": ("_translations", ("qep_translations.json",)),
    "a learner's request for an explanation, waiting for a lesson's author":
        ("_explanations", ("qep_explanation_requests",)),
    "a record offered back to you, waiting for your confirmation": ("_record_returns", ("record_returns.json",)),
    "an assignment open on your seat, or delivered and waiting to be checked":
        ("_organisation", ("computed:agentic_core/org/assignments.py:_path",)),
    "a challenge waiting for your judgement": ("_organisation", ("computed:agentic_core/org/challenges.py:_path",)),
    "a mentoring request waiting for your answer": ("_organisation", ("computed:agentic_core/org/mentoring.py:_path",)),
    "a draft of a meeting's minutes waiting to be adopted":
        ("_organisation", ("computed:agentic_core/org/meetings.py:_path",)),
    "an announcement waiting for your acknowledgement":
        ("_organisation", ("computed:agentic_core/org/comms.py:_messages_path",)),
    "a notice waiting for your acknowledgement": ("_notices", ("computed:agentic_core/notifications.py:_path",)),
    "a draft the organisation's AI wrote for you, neither sent nor discarded":
        ("_organisation", ("computed:agentic_core/org/ai_participant.py:_path",)),
    "an entry in a sole trader's books waiting for its category":
        ("_sole_trader", ("computed:agentic_core/api/sole_trader.py:store_path",)),
    "an invoice in draft waiting for approval": ("_invoices", ("economy_invoices.json",)),
    "a migration's held upload, mapping exception or proposed match": ("_migrations", ("migrations",)),
    "a commission delivered or held, waiting for a person to end it": ("_commissions", ("commissions.json",)),
    "an operator's alert or incident waiting for a person": ("_operations", ("ops_alerts.json", "ops_incidents.json",)),
    #  G185 (FU-3514) - what anyone, with or without an account, tells the Owner is hard to use
    "a barrier reported, or another format asked for, waiting for an administrator":
        ("_accessibility", ("accessibility_reports.json",)),
    "an outside agent's task or paused run waiting for a decision":
        ("_changes", ("computed:agentic_core/interop/a2a/tasks.py:store_path",
                      "computed:agentic_core/interop/agui/log.py:root",)),
}
READ.update({s: fn for fn, stores in READ_KINDS.values() for s in stores if s not in READ})

#  a kind found and not read yet goes here, and the list then names it (waiting.NOT_READ_YET); none is left (G155)
NOT_READ: Dict[str, Tuple[str, ...]] = {k: v for k, v in ()}

NOTHING: Dict[str, Tuple[str, ...]] = {
    ("its decision is a Change Control record, which the list reads from Change Control's own store"): (
        "board_directives.json", "capability_decisions.json", "capability_evaluations.json",
        "capability_proposals.json", "capital_fund.json", "computed:agentic_core/economy/funding.py:_path",
        "economy_funding", "economy_gate_locks", "feedback.json", "genesis_journeys", "genomes",
        "method_breaches.json", "ops_action_runs.json", "ops_approvals.json", "ops_diagnoses.json",
        "ops_entity_actions.json", "org/organisation_designs.json", "people/pay_runs.json",
        "qep_trust/governance.json", "sovereign_evolution_roadmap.json", "support_claims.json",
        "tier_development.json", "transformation_runs", "vsb_board_packs"),
    ("it opens only by the Owner's own command on the machine or a dated release, which the Owner's action "
     "list and the holds register hold"): (
        "computed:agentic_core/science/providers/held.py:held_path", "lab/STOP", "lab/requests_signature.json",
        "migration_customer_import_release.json", "owner_external_documents.json",
        "owner_instrument_clearances.json", "owner_outside_review_states.json", "owner_own_accounts.json",
        "owner_release_manifests.json", "owner_release_records.json", "owner_science_held_sources.json",
        "science/hazard_screen/patterns.json", "science/hazard_screen/record.jsonl"),
    ("its records say what was done, measured, set, made or kept; none of them asks a person for an act"): (
        "LAST_LOOK.json", "MANIFEST.json", "PREVIEW_STORE.json", "capital_fund_created.json", "realms", "SANDBOX.json", "access_grant_log.jsonl", "admin_actions.jsonl",
        "agent_hub_retention.json", "agent_messages", "agent_registry", "agents/acp_runs.json",
        "ask_scholar_ai_answers.json", "ask_scholar_calibration.json", "ask_scholar_calibration_set.json",
        "assembly_specifications.json", "audit_model_tag.key", "avatar_keys.json", "avatars/balance_objectives.json",
        "business_plans", "care/reviewers.json", "child_codes.json", "child_consent.json", "child_facts.json",
        "chroma_db", "compliance_certificates.json", "composition_runs.json",
        "computed:agentic_core/api/economy.py:name_protected_entities",
        "computed:agentic_core/api/qep_children.py:_record_path", "computed:agentic_core/customers/records.py:path",
        "computed:agentic_core/economy/obligations.py:_path", "computed:agentic_core/economy/profiles.py:_path",
        "computed:agentic_core/interop/a2a/push.py:key_path", "computed:agentic_core/interop/a2a/push.py:store_path",
        "computed:agentic_core/interop/admit.py:store_path", "computed:agentic_core/interop/ap2/mandates.py:seen",
        "computed:agentic_core/interop/ap2/trust.py:_dir",
        "computed:agentic_core/interop/ap2/trust.py:test_root_public",
        "computed:agentic_core/interop/commerce/checkout.py:store_path",
        "computed:agentic_core/interop/commerce/webhooks.py:_path",
        "computed:agentic_core/interop/mesh_private.py:key_path",
        "computed:agentic_core/interop/peer_auth.py:nonce_path",
        "computed:agentic_core/interop/revocations.py:store_path",
        "computed:agentic_core/mcp/ceilings.py:store_path", "computed:agentic_core/mcp/lifecycle.py:store_path",
        "computed:agentic_core/mcp/perimeter.py:_intents_path", "computed:agentic_core/ops/snapshots.py:folder",
        "computed:agentic_core/org/comms.py:_channels_path",
        "computed:agentic_core/org/imported_people.py:_imported_path",
        "computed:agentic_core/org/knowledge.py:_path", "computed:agentic_core/org/meeting_store.py:_path",
        "computed:agentic_core/org/observations.py:_kept_path", "computed:agentic_core/org/pathways.py:_path",
        "computed:agentic_core/org/standing_order.py:_path",                     # G145: an order given or withdrawn
        "computed:agentic_core/organism/vitals.py:_setpoints_path",
        "computed:agentic_core/religious_domain/consent.py:_path", "computed:agentic_core/science/evidence.py:_path",
        "computed:agentic_core/science/observatory.py:_due_path",
        "computed:agentic_core/synthesis/content_production.py:generate_manim_animation",
        "computed:agentic_core/synthesis/content_production.py:produce_scientific_draft",
        "computed:agentic_core/vbs/dcms.py:_marker_path", "customers", "dcms_ledger.anchor.json",
        "dcms_ledger.jsonl", "dcms_registry.json", "deliverable_costs.json", "deliverables.json", "demo_seed.json",
        "digital_twins", "duas_hisn/entries.json", "economy", "economy_charity_directives.json",
        "economy_charity_signals.json", "economy_obligations", "economy_owner_accruals_pending.json",
        "economy_owner_payments.json", "economy_pending_transfers.json", "economy_venture_funding_share.json",
        "economy_ventures_portfolio.json", "economy_waterfall_overrides.json", "entity_signatures.json",
        "entity_specialists.json", "erasure_journal.jsonl", "federation_twins.json", "forecasts_cache.json",
        "forge_runs.json", "frontier/platform_sessions.json", "genome_engine/constitution.json",
        "governance/protected_entities.json", "handoffs", "hifz_progress", "horizon/asset_index.json",
        "horizon/consumption.json", "horizon/inbox", "horizon/intent.json", "horizon/lessons.json",
        "immersive/palaces.json", "ingestion/adapter.json", "ingestion_registry.json", "integration",
        "interactions.db", "ivva/returns", "ivva/runs.json", "jobs", "journey_artefacts", "jwt_secret.key",
        "l7_registry.json", "lab/runs", "law_reads/reads.jsonl", "living_vsbs.json", "logs",
        "made_files", "marketplace",
        "marketplace/receipts", "meeting_log.json", "memory.json", "meta/gaas_v5_ueg.json",
        "meta/genome_ledger.json", "meta/ueg_graph.json", "migration_bundles", "model_baselines.json",
        "model_health_baselines.json", "model_lifecycle.json", "model_usage_tally.json", "names_history.json",
        "operations_outcomes.json", "ops_briefs.json", "ops_knowledge.json", "ops_observations.json",
        "ops_sandbox/dead_letter.jsonl", "ops_sandbox/sink.jsonl", "ops_support_consents.json",
        "ops_verifications.json", "org_between", "organism_autonomy.json", "organism_config.json",
        "organism_config_history.json", "organism_suspension.json", "outside_signin.json",
        "people/platform_roster.json", "people/seats.json", "preview_people.json", "pricing_choices.json",
        "pricing_terms_kept.json", "qep_authored_lessons", "qep_circle.json", "qep_circle_recordings",
        "qep_community.json", "qep_count_permissions.json", "qep_gamification", "qep_institutions.json", "qep_intel",
        "qep_launch_nonces.json", "qep_lesson_authors.json", "qep_lesson_completions", "qep_lessons.json",
        "qep_plan_imports", "qep_platform_settings.json", "qep_production.json", "qep_teachers.json",
        "qep_teaching_records.json", "qep_teaching_sessions.json", "qep_trust/interest.json",
        "qep_trust/ledger.json", "quran_arabic_blocks.jsonl", "quran_cache", "recitation_calibration.json",
        "recitation_calibration_set.json", "recitation_model.json", "recovery_slot.json", "reflection_private",
        #  G146: the Owner's confirmations made (the drafts still to confirm are on the Owner's list, FU-3107)
        "regulatory_field_confirmations.json",
        "request_log.jsonl", "resource_compositions.json", "revenue_events.json", "review_access_uses.json",
        "review_accounts_log.jsonl", "review_calibration_runs.json", "review_tier_records.json",
        "root:ACH_HANDOFFS_DIR", "root:ACH_MESSAGES_DIR", "root:ACH_REGISTRY_DIR", "root:LISTINGS_DIR",
        "root:SYNTHESIS_OUTPUT_DIR", "root:WORKSTATION_UEG_PATH", "scholar_roster_retired.json",
        "science/calibration_set.json", "science/egress_counts.json", "second_factor.json", "second_factor.key",
        "sign_in_days.json", "spend", "swarm_cascades.json", "swarm_runs.json", "synthesis_outputs",
        "teacher_vetting.json", "tier_identity.json", "token_ledger_snapshot.json", "training_lineage.json",
        "ueg_audit.log", "ueg_native_ai.log", "uploads", "user_satisfaction.json", "user_workspace", "users.json",
        "vsb_assurance", "vsb_compliance_history.json", "vsb_repos", "wellbeing/entries.json", "work_budget.json"),
}


def not_read_yet() -> List[str]:
    return list(NOT_READ)
