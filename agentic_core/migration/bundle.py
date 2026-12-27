"""THE BUNDLE, FOR AN ENTITY AND FOR A PERSON (W3119, merged round G37 BM-18; P16.21). Exit is here too (W3120, BM-19's
exit; P16.22): a bundle, then an appended "exited" state, every record kept.

ONE FORMAT (integration I8 of rounds v2). A bundle is A08's snapshot format (agentic_core/ops/snapshots.py FORMAT, the
contract StoreSnapshot), as one zip: MANIFEST.json (checked by the same contract: id, version, format, taken_at, files,
omitted, chains, verification, provenance, said) and the files it lists under files/, each row {path, stores, bytes,
sha256, records} exactly as a snapshot's. The rows are the bundle's PARTITIONS, files/bundle/<name>.jsonl, in this
order: authority (mandate versions, never a credential or a key), sources (each upload's verdict and inspections, never
its name as stated), data (per object type), organisation (the entity's records), processes, mappings (the identity
crosswalk), finance, blueprint, equivalence, products and steps (G159, FU-3455: the mandate's own records of the
migration, below), security (the access grant log's and the grants' ids), assurance (the fidelity summary, counts only) and
recovery (the snapshot it was read from). The manifest's own "bundle" section adds the scope, the snapshot read, the
partition order, this installation's id, the manifest's digest (RFC 8785 canonical JSON, sha256), this installation's
local signature over it and, where a mandate's secret key fits, that mandate's seal. "Checksums show integrity, not
truth" is stated (STATEMENT). There is no second bundle format.

THE MANDATE'S OWN RECORDS (G159, FU-3455; bundle/2). RECORDS names each of the five partitions, its stores and the
reach its own page asks (crosswalk.reach): the mandate's current representative, or an administrator under a current
grant. A business's owner who is neither reads none of them there, so none is in their bundle, and each is listed
(NOT_YOURS_SAID). An administrator's grant names kinds of record, so the older partitions of the mandate (OLDER) ask an
administrator the same way; the business's owner takes them as their business's own records. Within a store carry() decides record by record: the step history leaves out the customer's values a
step was given (no page shows them; the imported records are the data partition) and a failure's own words (they may
quote a value); the equivalence matrix leaves out suggestions (its page shows their number alone). Any other file of
the mandate's folder is listed by name. A bundle/1, made before, still opens: LACKS names what it does not hold.

WHAT OF THE PLATFORM'S STORES IS THE BUSINESS'S (G159 review). A bundle once took every row of every store that named the
business, so its owner was handed the platform's own records about it: a safeguarding message, an administrator's
incident note, an approval's reason, another person's draft, the pair's channel with another business. The organisation
partition is now what ENTITY_STORES names and nothing else: the row must BE the business's (own_row: keyed or filed by
its id, or its own entity field), never only mention it; a row a person made (MADE_BY) is carried only where that person
is the business's owner; a list many businesses share gives up its own rows alone. A store added later is out until it is
named here. An administrator under a grant takes the business's record, its stores where the grant covers records, and
none of the organisation's words (org/comms.py: an administrator reads those only through a seat). WHAT IS LEFT OUT OF
THESE IS SAID IN FIXED WORDS (FIXED_SAID), the same for every business, with no count: a line that appeared only where a
private channel, a notice or a concern exists would tell its reader that one does.

WHAT IS NEVER IN A BUNDLE: a credential, a key, a token or a password (a secret-shaped string anywhere refuses the
whole bundle: SECRET_SHAPES, the crosswalk's hash and token shapes and the privacy screen's credential shapes, and the
install's and the mandates' own key bytes; a field named like a credential is left out and listed as an omission); a
customer's upload as received (A08 never copies one); another customer's or another business's records (a row naming
another customer business, or for a person's bundle another account, is left out and listed); an erased data subject
(the export reads only a snapshot taken at its start, after every erasure journalled so far, and a resume after a later
erasure is refused; the erased rows are listed as omissions "erased on <date> under the retention register", never
exported). EVERY OMISSION CARRIES ITS REASON: an omission without one is refused (omit(), check_manifest()).

READ FROM A FROZEN SOURCE, STREAMED, RESUMABLE (clause 3). export() first takes A08's snapshot and verifies it (the one
call: snapshots.take, snapshots.verify) and records its id in the manifest; every partition is read from that snapshot,
never from the live stores, in a fixed order, streamed line by line into the bundle's working folder with a checkpoint
(partition, count, byte offset, omissions so far); a resume after a kill truncates the open partition to its checkpoint
and goes on, so it makes the same partition digests as a run that was never killed. The manifest is written last.

A PERSON'S OWN BUNDLE (clause 4; FU-3515) works by the same rule as a business's. PERSON_STORES names each store that keeps
a person's own records, whose each row is (its owner's field, its key or its file's name, matched as the erasure matches
it: by the account's id, or by a name only for the time the account held it) and which fields are carried. No other store
is opened. Every store the retention register names has such a rule or a recorded reason (LEFT_OUT), and census() lists
one that has neither: it is left out, and the guard is red until a person decides. A person's right to their records is
never cut silently: the manifest says, in the same fixed words to everyone, every kind of record left out, why, and how to
ask for it (person_said), and PERSON_PARTS carries what they wrote or did in a record that is
not theirs (own_parts). The clause's own words, that a person's bundle reaches everything erasure reaches, are NOT met: the
erasure also reaches safety, sign-in and children's records and rows with no rule, which are said and not carried (FU-3516). The business's bundle has the
same census: a store is the business's (ENTITY_STORES, MADE_BY, its partitions), a person's own, or left out with a reason.

WHO. A person only (never a model, a loop principal, the biobus or an MCP client): an entity's bundle by its owner (by
account id), or by an administrator under a CURRENT access grant on a customer business (owner_ids.admin_reach, logged
to the customer); a person's bundle by that person only; an exit by the entity's owner only. NOTHING CONNECTS OUTWARD:
the bundle is handed to the person who asked (api/migrations.py) and held under data/migration_bundles/ only until it
is fetched; it is never copied into a snapshot, and every erasure (an account's or a data subject's) removes every
bundle held there (rows of the one erasure journal's table), so no bundle outlives an erasure on the server. NO PATH
HERE DELETES AN ENTITY. Nothing here calls a model or sets a switch."""
from __future__ import annotations

import fnmatch
import hashlib
import hmac
import json
import os
import pathlib
import re
import secrets
import shutil
import sqlite3
import uuid
import zipfile
from typing import Any, Dict, Iterable, Iterator, List, Optional, Tuple

from agentic_core.migration import mandate as M

KIND = "bundle/2"
PARTITIONS = ("authority", "sources", "data", "organisation", "processes", "mappings", "finance", "blueprint",
              "equivalence", "products", "steps", "own_parts", "security", "assurance", "recovery")
#  G159 (FU-3455) - each partition of the mandate's own records: its stores under the mandate's folder, and the reach
#  (crosswalk.reach's kind) that their own page asks of whoever reads them
RECORDS = {"finance": (("finance/finance.json", "finance/reconcile.json"), "migration_finance"),
           "blueprint": (("blueprint.json",), "migration_mandate"),
           "equivalence": (("equivalence.json",), "migration_equivalence"),
           "products": (("products.json",), "migration_products"),
           "steps": (("execution.json",), "migration_mandate")}
#  the mandate's older partitions, and the kind an administrator's grant must name for each (its own page's)
OLDER = {"authority": "migration_mandate", "sources": "migration_mandate", "data": "migration_crosswalk",
         "mappings": "migration_crosswalk", "assurance": "migration_fidelity"}
#  every kind this format has had, and its partitions: an older bundle is checked as it was made
KINDS = {KIND: PARTITIONS, "bundle/1": tuple(p for p in PARTITIONS if p not in RECORDS and p != "own_parts")}
#  partitions whose rows are records of a store ({store, key, record}): a restore writes them back into that store;
#  the others are derived summaries, restored as they came (migration/restore.py)
STORE_PARTITIONS = ("authority", "data", "organisation", "mappings") + tuple(RECORDS)
STATEMENT = "checksums show integrity, not truth"
FOLDER = "migration_bundles"
KEY_BYTES = 32
BUNDLE_ID = re.compile(r"^bnd-[0-9a-f]{16}\Z")
CHECKPOINT_EVERY = 50
FILE_READ_MAX = 64 * 1024 * 1024
SQLITE_ROWS_MAX = 200_000
WALK_DEPTH = 12
ERASED_SAID = "erased on {date} under the retention register: never exported"
CREDENTIAL_FIELD_SAID = "a field named like a credential (a password, a token, a key or a secret): never exported"
#  how a person asks for what their bundle does not hold: said with every kind left out (a right is never cut silently)
ASK = "To ask for yours, use the Support page or ask the platform's Owner"
OTHER_BUSINESS_SAID = "a record naming another customer business: never in this bundle"
OTHER_PERSON_SAID = "a record naming another person's account: never in a person's own bundle"
#  G44a: a person's own bundle never walks an organisation's stores: a segment of a channel holds other people's words
ORGANISATION_SAID = ("an organisation's own records, which hold other people's words: the business's bundle carries them, "
                     "never here." + " Your own part, where a rule names it, is in own_parts. " + ASK)
#  G44a review 1: the business's bundle goes to its owner, or to an administrator under a grant, and neither reads a
#  channel, a meeting, a draft or a note they are not in (org/comms.py, "WHO READS A CHANNEL")
PRIVATE_SAID = ("words or marks only the people in them may read (a private channel, a meeting, a draft, a mentoring pair, "
                "a person's own progress or notices): never in a business's bundle; they stay on this installation, and "
                "each person takes their own words from the channels' own export")
#  G159 joined with G164: the store came with the join, and the census went red until it was named
ORDER_SAID = ("an order its owner gave in person, sealed by this installation: it opens work here alone and never travels, and "
              "after a restore the owner gives a new one")
NOT_YOURS_SAID = ("only the mandate's representative, or an administrator under a current grant, reads these records of "
                  "the migration, and the person who asked for this bundle is neither: they stay on this installation")
STEP_VALUES_SAID = ("the customer's values a step was given: no page shows them, and the imported records are the data "
                    "partition")
STEP_WORDS_SAID = "a failure's own words, which may quote a customer's value: the kind of failure is carried"
SUGGESTION_SAID = "a suggestion no person decided: the matrix shows their number alone, and the decisions are carried"
UNREAD_SAID = "could not be read whole, or is larger than a bundle carries: it stays on this installation"
TIMES_SAID = "each store's file time (microseconds): several pages order what they list by it, and a restore sets it"
OTHER_FILE_SAID = ("a working record of the migration (a cursor, a text read out of an upload, a zone's file): it stays on "
                   "this installation")
#  the commerce records hold every buyer's and every merchant's sessions, orders and signed mandates in one document
COMMERCE = "interop/commerce/records.json"
COMMERCE_SAID = ("the platform's commerce records hold other buyers' and other businesses' sessions, orders and signed "
                 "mandates together: never in a business's bundle")
#  G159 review - the business's own records among the platform's stores: each store its owner reads on a page of the
#  business's. Every other store that may name a business is the platform's, another person's or another business's
ENTITY_STORES = ("business_plans/*.json", "entity_profiles/*.json", "economy/*.json", "economy_funding/*.json",
                 "economy_obligations/*.json", "vsb_board_packs/*/*.json", "vsb_repos/*.json", "vsb_assurance/*.json",
                 "customers/*.json", "living_vsbs.json", "vsb_compliance_history.json", "entity_signatures.json",
                 "entity_specialists.json", "entity_assets.json", "org/organisation_designs.json", "people/imported.json",
                 "economy_ventures_portfolio.json", "economy_venture_funding_share.json", "revenue_events.json",
                 "pricing_choices.json", "pricing_terms_kept.json", "economy_invoices.json", "vsb_contracts.json")
#  ... and those whose rows a person makes and owns: carried where that person is the business's owner
MADE_BY = ("deliverables.json", "projects/*.json", "marketplace/*.json", "genesis_journeys/*.json",
           "resource_compositions.json", "composition_runs.json", "assembly_specifications.json", "swarm_cascades.json",
           "agreements.json", "agreement_parties.json", "assets.json")
#  the fields that say which business a row is (never one that only mentions it)
ENTITY_FIELDS = ("vsb_id", "concerns_entity", "scope", "established_vsb", "issuer_vsb", "payer_vsb", "client_vsb",
                 "provider_vsb")
OWNER_FIELDS = ("owner_id", "owner", "creator_id")
ELSEWHERE_SAID = ("a record the platform, another person or another business keeps is not the business's own, whether or "
                  "not one names it: never in its bundle")
REPOSITORY_SAID = ("the business's generated code, pages and version history are files, not records: the bundle carries "
                   "their manifests, and the files stay on this installation")
FOLDER_SAID = "<this installation's data folder>"
#  said in every business's bundle, whatever is held, with no count: the words tell nothing of what exists
FIXED_SAID = (
    ("org: private channels and their messages, and a member's message in an imported one", PRIVATE_SAID),
    ("org: each reader's own markers, acknowledgements and answers to a meeting", PRIVATE_SAID),
    ("org: meetings and their records", PRIVATE_SAID),
    ("org: knowledge scoped to a channel, and answers the AI composed for one person", PRIVATE_SAID),
    ("org: mentoring, the AI roles' drafts, a person's own progress and milestones", PRIVATE_SAID),
    ("org: a link to a channel, a meeting or a record that is not here", PRIVATE_SAID),
    ("notifications: a person's own notices", PRIVATE_SAID),
    ("org: the standing order its owner gave for its roles' duties", ORDER_SAID),
    (COMMERCE, COMMERCE_SAID),
    ("the generated repository's files and its version history", REPOSITORY_SAID),
    ("the platform's other stores (operations, support, safety, approvals, jobs, logs, and the channel two businesses "
     "share)", ELSEWHERE_SAID),
    ("a record of the business that another person made and owns", ELSEWHERE_SAID))
#  a person's own bundle: safety records are read by the people named to keep them, and never said to exist
SAFETY_SAID = ("safety and administration records are kept by the people named to keep them, whether or not one names a "
               "person: never in a person's own bundle. " + ASK)
CREDENTIALS_SAID = ("they hold secrets or decide who may reach what (a password's hash, a second factor, a sign-in link, a "
                    "grant): never in a bundle. " + ASK)
CHILDREN_SAID = ("another person's records, a child's, kept for the child's safety: never in a person's own "
                 "bundle. " + ASK)
BUSINESS_SAID = ("the business's records, not one person's: its owner takes them in the business's own "
                 "bundle. Your own part, where a rule names it, is in own_parts. " + ASK)
DECISIONS_SAID = ("the platform's record of what was done or decided, whether or not one names who did it: kept whole, never in "
                  "a person's own bundle. Your own part, where a rule names it, is in own_parts. " + ASK)
SHARED_SAID = ("each holds other people's words or accounts beside a person's own, whether or not one names you: not included. "
               "Your own part, where a rule names it, is in own_parts. " + ASK)
FILES_SAID = "a bundle carries records, not files: each is downloaded on its own page. " + ASK
EXCHANGES_SAID = ("they hold other buyers' and other systems' records together, and copies of answers the pages already show: not "
                  "included. Your own part, where a rule names it, is in own_parts. " + ASK)
OWNERS_SAID = "written by the platform's Owner alone, about the platform: not included. " + ASK
PLATFORM_SAID = "none is kept as a person's record: not included. If you think one is about you: " + ASK
OTHER_FIELD_SAID = ("a bundle carries the fields its rules name, and leaves out one added since: not included. " + ASK)
EARLIER_SAID = ("a record that states no time, under a name an earlier account also held: whose it is is not known, so it is not "
                "included. " + ASK)
#  FU-3515 (G159 review 2) - WHAT OF THE PLATFORM'S STORES IS A PERSON'S. One row a store: (the store, the part of its
#  document its rows are under or None, the fields that say whose a row is - the first a row gives decides -, and the
#  fields carried with those). The account's id decides; a name decides only for the time its account held it (whose()).
#  KEY and FILE read whose a row is from its key or its file's name; "field|user:" a name written after that word and
#  stamped by the server as the signed-in account (field_verified: api/support.py's own rule); ALL carries an entry kept
#  under the person's own key whole (a map keyed by days or ids: it has no fixed fields)
KEY, FILE, ALL = "<key>", "<file>", None
PERSON_STORES = (
    ("user_workspace/*.json", None, ("owner_id",),
        ("history", "prefs", "profile", "updated_at")),
    ("support_tickets.json", None, ("user_id",),
        ("id", "owner_id", "vsb_id", "tier", "query", "created_at", "state", "history", "messages", "answer",
        "answered_at", "confirmed", "confirmed_at", "confirmed_by", "next_step")),
    ("support_claims.json", None, ("raised_by",),
        ("claim_id", "artefact_kind", "artefact_id", "what_is_wrong", "raised_at", "artefact", "cca_id", "ueg")),
    ("user_satisfaction.json", None, ("given_by|user:",),
        ("id", "subject", "rating", "scale_min", "scale_max", "comment", "created_at", "signal", "given_by_verified")),
    ("feedback.json", None, ("owner_id",),
        ("feedback_id", "text", "page", "left_at", "form_role", "answers", "how_much")),
    ("interactions.db", None, ("owner_id",),
        ("timestamp", "agent", "user_query", "ai_response", "feedback", "kept_id", "owner_basis", "said")),
    ("memory.json", None, ("metadata.owner_id",),
        ("text", "metadata")),
    ("wellbeing/entries.json", "entries", ("owner",),
        ("id", "week", "text", "written_at")),
    ("work_budget.json", "owners", ("<key>",),
        ALL),
    ("model_usage_tally.json", "owners", ("<key>",),
        ALL),
    ("sign_in_days.json", None, ("<key>",),
        ALL),
    ("qep_production.json", "users", ("<key>",),
        ("progress", "memorization", "settings", "billing")),
    ("notifications/*.json", None, ("<file>",),
        ("notices", "prefs")),
    ("ingestion_registry.json", None, ("owner_id",),
        ("file_id", "filename", "stored_name", "content_type", "size", "timestamp", "extracted_text", "status",
        "extraction_method", "extraction_basis", "in_knowledge_base", "category")),
    ("projects/*.json", None, ("owner_id",),
        ("id", "title", "description", "realm", "domain", "taxonomy_realm", "realm_source", "stage", "status",
        "created_at", "updated_at", "outputs", "first_description", "first_description_at", "waiting_on_person",
        "vsb_id", "imported")),
    ("deliverables.json", None, ("owner_id",),
        ("id", "type", "title", "brief", "domain", "realm", "vsb_id", "sections", "content", "ai_provenance",
        "faith_content", "quality_assurance", "homeostasis", "versions", "reusable", "rerunnable", "living",
        "living_basis", "improvement", "created_at", "updated_at")),
    ("marketplace/*.json", None, ("creator_id",),
        ("id", "name", "description", "author", "category", "price_wst", "priced", "price_basis", "tier", "tags",
        "certified", "source_deliverable_id", "status", "compliance", "sales_count", "created_at", "updated_at",
        "origin", "route", "vsb_id")),
    ("marketplace/receipts/*.json", None, ("user_id",),
        ("receipt_id", "listing_id", "listing_name", "quantity", "total_cost_wst", "purchased_at", "status",
        "reference", "currency", "virtual", "real_money", "price_wst", "price_read")),
    ("genesis_journeys/*.json", None, ("owner_id",),
        ("journey_id", "recorded_at", "candidates", "tie", "candidates_distinct", "selection_basis",
        "stage_verifications", "ai_provenance", "established_vsb", "vsb_id")),
    ("forge_runs.json", None, ("owner_id",),
        ("run_id", "name", "objective", "domain", "realm", "usage_area", "pipeline", "pipeline_source",
        "pipeline_basis", "ceo_framing", "ceo_served_by", "stage_outputs", "integrated_deliverable",
        "integration_served_by", "governance", "ai_provenance", "reusable", "rerunnable", "duration_ms", "created_at",
        "next", "rerun_of", "config_carried", "config_carried_by_position", "rerun_basis")),
    #  G186 review 1 - what the person asked the AI organisation's teams; a run for a business is that business's
    ("org_cascade_runs.json", None, ("owner_id",),
        ("run_id", "mission", "domain", "csuite_engaged", "created_at")),
    ("proposed_catalogue.json", None, ("owner_id",),
        ("run_id", "mission", "domain", "status", "items", "created_at")),
    ("swarm_runs.json", None, ("owner_id",),
        ("run_id", "task", "domain", "realm", "agents_requested", "ceo_synthesis", "created_at")),
    ("qep_intel/adaptation_registry.json", None, ("owner_id",),
        ("id", "pattern", "from", "to", "status", "ts")),
    ("forecasts_cache.json", "by_owner", ("<key>",),
        ("forecast", "served_by", "is_external", "generated_at", "portfolio_size", "evidence_level",
        "evidence_level_number", "evidence_basis")),
    ("digital_twins/*.json", None, ("owner_id",),
        ("model_id", "level", "level_basis", "system_name", "system_description", "domain", "model_type", "trained",
        "template_note", "complexity", "entity_scope", "model_spec", "composition", "simulations", "projections",
        "stage2_runs", "created_at")),
    ("federation_twins.json", None, ("owner_id",),
        ("twin_id", "node_id", "spawned_at")),
    ("resource_compositions.json", None, ("owner_id",),
        ("id", "name", "usage_area", "resources", "model", "quality_assurance", "commit_ready", "reusable",
        "rerunnable", "created_at", "updated_at", "expires_at", "expiry_recorded", "lifecycle_events", "version")),
    ("composition_runs.json", None, ("owner_id",),
        ("run_id", "composition_id", "name", "version", "objective", "state", "capability_digest", "started_at",
        "created_at", "commit_ready", "usage_area_supported", "run_params_applied", "composed", "stand_ins",
        "stand_ins_basis", "specification", "needs_unmet_at_run", "real_resources", "org_cascade_run_id", "served_by",
        "any_external", "any_external_basis", "served_by_basis", "evidence_level", "evidence_level_number",
        "evidence_basis", "qms_gate_passed", "plan_binding", "duration_ms", "cost", "refused",
        "refused_reason", "attempted")),
    ("assembly_specifications.json", None, ("owner_id",),
        ("id", "kind", "lineage", "version", "supersedes", "digest", "saved_at", "saved_by", "objective",
        "required_capabilities", "acceptance_criteria", "usage_area", "max_stages", "proposed", "selection_rule",
        "uncovered")),
    ("swarm_cascades.json", None, ("owner_id",),
        ("id", "name", "kind", "stages", "context", "usage_area", "posture", "reusable", "rerunnable", "created_at",
        "updated_at", "capability_digest", "vsb_id", "org")),
    ("agent_registry/*.json", None, ("registered_by",),
        ("agent_id", "role", "capability_tags", "registered_at", "last_active", "retired_at")),
    ("agreements.json", None, ("owner",),
        ("id", "title", "parties", "parties_as_stated", "versions", "drafted", "reviews", "approval",
        "approvals_ended", "executed", "in_force", "ended", "obligations", "notice", "premises", "equipment",
        "concerns_entity", "imported")),
    ("agreement_parties.json", None, ("owner",),
        ("id", "kind", "name", "registered_on", "registered_number", "read_from", "read_on", "entered_by", "entered_at")),
    ("assets.json", None, ("owner",),
        ("id", "what", "kind", "owned_by", "possessed_by", "agreement_id", "owned_as_stated", "entered_by",
        "entered_at", "evidence", "use", "use_entered_by", "use_entered_at", "concerns_entity", "imported")),
    ("legal/artefacts.json", "artefacts", ("owner_id",),
        ("artefact_id", "template_id", "status", "filing_shaped", "particulars", "authorities", "sourced", "blanks",
        "unresolved_checks", "authorities_refused", "authorities_held", "is_template", "not_legal_advice", "face",
        "created_at")),
    ("science/evidence/*.json", None, ("owner_id",),
        ("sources", "retrievals", "spans", "claims", "links")),
    ("care/holds.json", None, ("owner",),
        ("hold_id", "tool", "observations", "clinical_context", "state", "made_at", "reviewed_at")),
    ("vsb_entities/*.json", None, ("owner_id",),
        ("vsb_id", "name", "challenge", "domain", "realm", "product", "scope", "status", "stage", "created_at",
        "generation", "established_through", "ceo_specification", "genesis_blueprint", "genesis_journey",
        "body_sources", "owner_edits")),
    ("hifz_progress/*.json", None, ("uid",),
        ("sessions", "cards", "total_ayaat_memorised", "created_at")),
    ("qep_gamification/*.json", None, ("uid",),
        ("xp", "achievements", "award_days", "history", "created_at")),
    ("qep_consent/*.json", None, ("<file>",),
        ("entries",)),
    ("qep_plan_imports/*.json", None, ("uid",),
        ("owner_id", "imported_by", "imported_said", "imported_basis", "imported_at", "format", "version", "portions",
        "dropped")),
    ("qep_lesson_completions/*.json", None, ("owner_id",),
        ("facts", "records")),
    ("qep_explanation_requests/*.json", None, ("owner_id",),
        ("requests",)),
    ("qep_authored_lessons/*.json", None, ("author_id", "author"),
        ("id", "created_at", "versions", "explanations")),
    ("immersive/palaces.json", "palaces", ("owner_id",),
        ("palace_id", "made_at", "placements")),
    ("reflection_private/*.json", None, ("account_id",),
        ("format", "made_at", "writing", "fitrah", "deeds")),
    ("children_practice/*.json", None, ("<file>",),
        ("children", "feedback", "circle")),
    ("qep_circle.json", "notes", ("learner_id", "learner"),
        ("id", "passage", "note", "pinned_on")),
    ("qep_circle.json", "assignments", ("learner_id", "learner"),
        ("id", "passage", "instruction", "assigned_on", "opened_on", "done_on")),
    ("qep_circle.json", "shares", ("learner_id", "learner"),
        ("id", "what", "assignment", "note", "kind", "bytes", "shared_on", "until")),
    ("qep_circle.json", "word_notes", ("learner_id", "learner"),
        ("id", "assignment", "passage", "word", "note", "pinned_on")),
    ("ask_scholar_ai_answers.json", "answers", ("asker_id", "asker"),
        ("id", "asked_at", "question", "type")),
)
#  fields of those stores left out on purpose, each said in every person's bundle
PERSON_FIELDS_OUT = (
    ("care/holds.json: the score, the reviewer and their note", "a held score is not shown until its reviewer has decided, "
     "and the reviewer is another person: the Care page shows what was decided. " + ASK),
    ("ask_scholar_ai_answers.json: the answer composed", "no answer is shown before a scholar approves its words: the page "
     "shows an approved one. " + ASK),
    ("support_claims.json: who made what the claim is about", "another person may have made it. " + ASK),
    ("user_satisfaction.json: a rating not given signed in", "anyone could have typed your name on it. " + ASK),
    ("wellbeing/entries.json: who an entry is shared with", "another person's account. " + ASK),
    ("qep_circle.json: the educator, the circle's other learners and its other parts", "other people's records. " + ASK),
    ("vsb_entities: a business record's figures and settings", "the words its founder typed are here; the rest is in the "
     "business's own bundle, which its owner asks for. " + ASK))
#  G159 review 3 (P16.21 clause 4) - A PERSON'S OWN PART OF A RECORD THAT IS NOT THEIRS. The platform, a business or a group
#  keeps the record; what this person wrote or did in it is theirs. One row: (the store, the fields that say who acted, as
#  the erasure reads them, and the plain values of that same row carried with it - "name.": those of the rows it lists,
#  each only where it names nobody). The rest of the record, whose it is and its place are never carried; a row that names
#  another person is left out whole. No safety record, sign-in record or child's record is here: LEFT_OUT says each.
#  These rows are never written back into a store: a restore keeps them beside it (they are not whole records)
DID = ("at", "on", "to", "from", "state", "status", "kind", "action", "created_at", "recorded_at", "made_at")
PERSON_PARTS = (
    ("migrations/mandates/*.json", ("representative.account_id",), ("version", "made_at", "representative.role")),
    ("change_control/*.json", ("submitted_by",), ("title", "description", "rationale", "rollback_plan", "change_type", "status",
                                                 "submitted_at")),
    ("org/*/channels.json", ("created_by",), DID),
    ("org/*/messages/*/seg/*.json", ("author", "sent_by"), ("body", "at")),
    ("org/*/meetings.json", ("organiser",), ("title", "kind", "starts_at", "state")),
    ("org/*/knowledge.json", ("author", "by"), ("title", "body", "at", "created_at", "state", "version")),
    ("org/*/assignments.json", ("created_by", "by"), ("objective", "words", *DID)),
    ("org/*/mentoring.json", ("by",), ("expertise", "words", *DID)),
    ("org/*/mentoring.json", ("mentee",), ("mentee_at", "state", "items.kind", "items.text", "items.at")),
    ("org/*/challenges.json", ("by", "created_by"), ("title", "words", "team", "milestone", *DID)),
    ("org/*/pathways.json", ("created_by",), ("title", "created_at")),
    ("org/*/standing_order.json", ("by",), ("until", "withdrawn_at", *DID)),
    ("commissions.json", ("opened_by", "principal_id"), ("title", "need.what", "need.evidence", *DID)),
    ("qep_community.json", ("author_id", "account_id", "by_id"), ("title", "text", *DID)),
    ("qep_count_permissions.json", ("account_id",), ("on",)),
    ("qep_translations.json", ("by_id", "account_id"), ("locale", "key", "text", "on", "status")),
    ("qep_teaching_sessions.json", ("teacher_id",), ("title", "kind", "starts_at", "minutes", "state", "scheduled_at")),
    ("qep_teaching_records.json", ("participant",), ("kind", "label", "text")),
    ("qep_trust/ledger.json", ("given_by",), ("at", "purpose", "amount_wst", "channel")),
    ("qep_trust/interest.json", ("account_id",), ("words", "expressed_at", "invited_at")),
    ("interop/commerce/records.json", ("buyer", "person"), ("mode", "currency", "reason", "updated_at", "line_items.base_amount",
                                                            "line_items.total", "totals.type", "totals.amount", *DID)),
    ("science/gmp_*.json", ("signed_by_account",), ("signed_at", "meaning")),
    ("customers/*.json", ("recorded_by", "by"), DID),
    ("economy_funding/*.json", ("by", "recorded_by"), DID),
    ("economy_obligations/*.json", ("by", "entered_by", "withdrawn_by"), DID),
    ("ops_incidents.json", ("by",), DID),
    ("ops_diagnoses.json", ("by", "asked_by"), DID),
    ("ops_verifications.json", ("verifier",), DID),
    ("ops_knowledge.json", ("proposed_by", "accepted_by", "deprecated_by", "reconfirmed_by"), DID),
    ("ops_action_runs.json", ("executor", "requested_by"), DID),
    ("ops_support_consents.json", ("by",), DID),
    ("ops_entity_actions.json", ("by", "for", "offered_by", "accepted_by", "applied_by"), DID))
#  every register store with no rule, by kind: (the kind as a person's bundle says it, why, why a business's bundle does
#  not hold it, the stores). A store is named, never matched: one added tomorrow is in none, and the census goes red
LEFT_OUT = {
    "credentials": ("sign-in, permission and key records", CREDENTIALS_SAID, ELSEWHERE_SAID,
        ("jwt_secret.key", "second_factor.json", "second_factor.key", "users.json", "outside_signin.json",
        "avatar_keys.json", "audit_model_tag.key", "qep_launch_nonces.json", "mcp/*", "mcp/lifecycle.json",
        "mcp/ceilings.json", "mcp/intents.json", "interop/nonces/peer-<32 hex>.json", "interop/admissions.json",
        "interop/peer_revocations.jsonl", "interop/ap2/test_roots/root.pem", "interop/ap2/test_roots/root.json",
        "interop/ap2/keys/person-<32 hex>.pem", "interop/ap2/keys/closer.pem", "interop/ap2/nonces.json",
        "keys/commerce_webhooks.key", "keys/commerce_webhooks.json", "keys/a2a_push.key", "keys/mesh_instance.key")),
    "safety": ("safety and administration records", SAFETY_SAID, ELSEWHERE_SAID,
        ("safeguarding_queue.jsonl", "qep_moderation.json", "teacher_vetting.json", "admin_actions.jsonl",
        "care/reviewers.json", "qep_teachers.json", "qep_institutions.json", "qep_lesson_authors.json",
        "scholar_pack_decisions.json", "scholar_review.json", "scholar_roster.json", "scholar_roster_retired.json",
        "review_access_uses.json", "review_accounts_log.jsonl", "names_history.json", "erasure_journal.jsonl",
        "record_returns.json", "sole_trader/*")),
    "children": ("a child's account: consents, sittings, recordings and codes", CHILDREN_SAID, ELSEWHERE_SAID,
        ("child_consent.json", "child_facts.json", "child_recordings/*", "child_codes.json")),
    "organisation": ("org: an organisation's own channels, messages, meetings, knowledge and seats", ORGANISATION_SAID, PRIVATE_SAID,
        ("org/{vsb_id}/channels.json", "org/{vsb_id}/messages/{channel_id}/head.json",
        "org/{vsb_id}/messages/{channel_id}/seg/*.json", "org/{vsb_id}/messages/{channel_id}/ids/*.json",
        "org/{vsb_id}/messages/{channel_id}/keys/*.json", "org/{vsb_id}/messages/{channel_id}/repairs.json",
        "org/{vsb_id}/meetings.json", "org/{vsb_id}/ai_roles.json", "org/{vsb_id}/assignments.json",
        "org/{vsb_id}/knowledge.json", "org/{vsb_id}/meeting_records.json", "org/{vsb_id}/mentoring.json",
        "org/{vsb_id}/challenges.json", "org/{vsb_id}/observations.json", "org/{vsb_id}/pathways.json",
        "org/{vsb_id}/vital_setpoints.json", "org_between/*", "people/seats.json", "people/pay_runs.json")),
    "order": ("org: the standing order an organisation's owner gave for its roles' duties", ORGANISATION_SAID, ORDER_SAID,
        ("org/{vsb_id}/standing_order.json",)),
    "business": ("a business's own records", BUSINESS_SAID, None,
        ("business_plans/*", "entity_profiles/*.json", "economy/*", "economy_funding/*.json", "economy_funding/*",
        "economy_obligations/*.json", "economy_obligations/*", "vsb_board_packs/*", "vsb_repos/*", "vsb_assurance/*",
        "customers/*.json", "customers", "living_vsbs.json", "vsb_compliance_history.json", "entity_signatures.json",
        "entity_specialists.json", "entity_assets.json", "org/organisation_designs.json", "people/imported.json",
        "economy_ventures_portfolio.json", "economy_venture_funding_share.json", "revenue_events.json",
        "pricing_choices.json", "pricing_terms_kept.json", "economy_invoices.json", "vsb_contracts.json",
        "migrations/**")),
    "decisions": ("operations, approvals, changes, costs and audit", DECISIONS_SAID, ELSEWHERE_SAID,
        ("agents/acp_runs.json", "capability_evaluations.json", "capability_decisions.json",
        "capability_proposals.json", "board_directives.json", "capital_fund.json", "change_control/*",
        "commissions.json", "compliance_certificates.json", "dcms_ledger.created", "dcms_ledger.anchor.json",
        "dcms_ledger.jsonl", "dcms_registry.json", "deliverable_costs.json", "delivery_acceptances.json",
        "economy_charity_directives.json", "economy_charity_signals.json", "economy_gate_locks/*",
        "economy_owner_accruals_pending.json", "economy_owner_payments.json", "economy_pending_transfers.json",
        "economy_waterfall_overrides.json", "evolution_proposals.json", "science/gmp_*.json", "qms_state_*.json",
        "qms_state_vbs.json", "computed:agentic_core/vbs/qms.py:_load_state", "logs/*", "meta/gaas_v5_ueg.json",
        "meta/genome_ledger.json", "meta/ueg_graph.json", "method_amendments.json", "method_breaches.json",
        "operations_outcomes.json", "proposals/*", "qep_intel/recommendation_model.json",
        "transformation_runs/*", "ueg_audit.log", "ueg_native_ai.log", "review_misses.json",
        "review_calibration_runs.json", "review_tier_records.json", "quran_arabic_blocks.jsonl", "spend/ledger.jsonl",
        "spend/balance_record.json", "spend/ledger.lock", "spend/ledger.torn-*.jsonl", "spend/reconciliations.jsonl",
        "ops_observations.json", "ops_alerts.json", "ops_briefs.json", "ops_sandbox/sink.jsonl",
        "ops_sandbox/dead_letter.jsonl", "ops_approvals.json", "ops_incidents.json", "ops_verifications.json",
        "ops_knowledge.json", "ops_support_consents.json", "ops_action_runs.json", "ops_entity_actions.json",
        "ops_diagnoses.json", "request_log.jsonl", "law_reads/reads.jsonl", "people/platform_roster.json",
        "ivva/runs.json", "ivva/returns/", "ingestion/adapter.json", "ops_snapshots/**",
        "ops_snapshots/*/MANIFEST.json", "migration_bundles/**", "science/hazard_screen/record.jsonl",
        "meeting_log.json", "token_ledger_snapshot.json", "horizon/consumption.json", "horizon/intent.json",
        "horizon/lessons.json", "jobs/jobs.history-*.jsonl", "jobs/jobs.jsonl", "jobs/jobs.jsonl.rolling",
        "jobs/jobs.lock", "jobs/jobs.torn-*.jsonl", "jobs/loop_exercises/attacks-proposed-*.json",
        "jobs/loop_exercises/ex-*.json", "jobs/loop_exercises/ex-*.json.tmp", "jobs/loop_packages/*/*",
        "jobs/loop_replays/rp-*.json", "jobs/recovery_slot.json", "jobs/replay/*/spec.json",
        "jobs/sandbox/*/evidence.json", "jobs/sandbox/*/manifest.json", "jobs/sandbox/*/result.json",
        "jobs/sandbox/*/result.json.tmp", "jobs/sandbox/*/spec.json", "jobs/verify/*/result.json",
        "jobs/verify/*/result.json.tmp", "jobs/verify/*/spec.json")),
    "shared": ("records two or more people share", SHARED_SAID, ELSEWHERE_SAID,
        ("agent_messages/*", "handoffs/*", "qep_teaching_sessions.json", "qep_teaching_records.json",
        "qep_community.json", "qep_translations.json", "qep_count_permissions.json", "qep_trust/ledger.json",
        "qep_trust/interest.json", "qep_trust/governance.json")),
    "files": ("files (an upload as sent, a drawing, a document, a recording)", FILES_SAID, ELSEWHERE_SAID,
        ("uploads/*", "synthesis_outputs/*", "journey_artefacts/*", "render-*.py", "anim_*.py", "draft_*.md",
        "draft-*.md", "qep_circle_recordings/*", "horizon/inbox/*", "horizon/asset_index.json")),
    "exchanges": ("orders, and exchanges with other systems", EXCHANGES_SAID, COMMERCE_SAID,
        ("interop/commerce/records.json", "interop/a2a_tasks.json", "interop/a2a_push.json", "agui/*")),
    "owner": ("the Owner's own records", OWNERS_SAID, ELSEWHERE_SAID,
        ("owner_release_records.json", "owner_qep_wording_records.json", "owner_qep_privacy_signoff_records.json",
        "owner_external_documents.json", "owner_instrument_clearances.json", "owner_science_held_sources.json",
        "science/held/*/*", "owner_release_manifests.json", "owner_outside_review_states.json",
        "owner_own_accounts.json", "regulatory_field_confirmations.json", "migration_customer_import_release.json")),
    "platform": ("the platform's own settings, models, figures and caches", PLATFORM_SAID, ELSEWHERE_SAID,
        ("SANDBOX.json", "agent_hub_retention.json", "avatars/balance_objectives.json", "avatars/ratifications.json",
        "training_lineage.json", "chroma_db/*", "governance/protected_entities.json",
        "governance/protected_entities.json.*", "frontier/platform_sessions.json", "genome_engine/constitution.json",
        "genomes/*", "integration/*", "l7_registry.json", "lab/STOP", "lab/runs", "lab/requests_signature.json",
        "model_baselines.json", "model_health_baselines.json", "model_lifecycle.json", "organism_autonomy.json",
        "organism_config.json", "organism_config_history.json", "organism_suspension.json",
        "qep_lessons.json", "quran_cache/*", "sovereign_evolution_roadmap.json",
        "tier_development.json", "tier_identity.json", "recitation_model.json", "recitation_calibration_set.json",
        "recitation_calibration.json", "qep_platform_settings.json", "demo_seed.json", "science/egress_counts.json",
        "science/observatory_due.json", "PREVIEW_STORE.json", "preview_people.json",
        "science/hazard_screen/patterns.json", "science/calibration_set.json", "duas_hisn/entries.json",
        "ask_scholar_calibration_set.json", "ask_scholar_calibration.json", "root:ACH_HANDOFFS_DIR",
        "root:ACH_MESSAGES_DIR", "root:ACH_REGISTRY_DIR", "root:LISTINGS_DIR", "root:PROJECTS_DIR",
        "root:PROPOSALS_DIR", "root:SYNTHESIS_OUTPUT_DIR", "root:WORKSTATION_UEG_PATH")),
}
#  the register's own patterns two partitions read by their own code, not by a row above
BY_PARTITION = {"person": ("access_grant_log.jsonl",),
                "entity": ("access_grant_log.jsonl", "migrations/**", "vsb_entities/*")}
NO_RULE_SAID = ("no rule says yet which of these records, and which fields, are {whose} own: not included. " + ASK)
NOT_EXPORTED_DIRS = ("migration_bundle",)
#  register stores a bundle never walks for rows: appended-only ledgers no restore puts back (ops/snapshots.py
#  NEVER_RESTORED), each read on its own path (security) or not at all
NEVER_WALKED = ("erasure_journal.jsonl", "names_history.json", "access_grant_log.jsonl", "mcp/grants.json",
                "mcp/grants.ends.jsonl",
                "migration_customer_import_release.json", "ops_support_consents.json", "ops_entity_actions.json")


class Refused(ValueError):
    def __init__(self, why: str, status: int = 422):
        super().__init__(why)
        self.status = status


def _now() -> str:
    from agentic_core.ops import contracts as C
    return C.now_iso()


def canonical(v: Any) -> str:
    from agentic_core.ops.approvals import canonical as _c
    return _c(v)


# ── this installation's signing key (never tracked, exported or snapshotted) ─────────────────────────────────────

def key_path() -> pathlib.Path:
    return M.root() / "keys" / "bundle_signing.key"


def install_key() -> bytes:
    """This installation's bundle signing key: 32 random bytes in data/migrations/keys/bundle_signing.key, made on
    first use, readable by the server's user only; never in a bundle, a snapshot (snapshots omit every *.key) or the
    repository. A bundle made by another installation does not carry this key's signature."""
    p = key_path()
    if p.is_file() and not p.is_symlink():
        b = p.read_bytes()
        if len(b) != KEY_BYTES:
            raise Refused("this installation's bundle key is not whole; no bundle is signed or restored", 409)
        return b
    if os.path.lexists(p):
        raise Refused("this installation's bundle key is not a plain file", 409)
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(str(p), os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    except FileExistsError:
        return install_key()
    try:
        os.write(fd, secrets.token_bytes(KEY_BYTES))
        os.fsync(fd)
    finally:
        os.close(fd)
    return install_key()


def installation_id() -> str:
    return hmac.new(install_key(), b"installation", hashlib.sha256).hexdigest()[:24]


def sign(digest: str) -> str:
    return hmac.new(install_key(), ("bundle|" + digest).encode("utf-8"), hashlib.sha256).hexdigest()


# ── the omissions (clause 2) ──────────────────────────────────────────────────────────────────────────────────────

def omit(omissions: Dict[str, Dict[str, Any]], what: str, why: str, n: int = 1) -> None:
    """One omission, with its reason; an omission without a reason is refused. Counted by (what, why)."""
    if not isinstance(why, str) or not why.strip():
        raise Refused("an omission without a reason is refused: every omission says why")
    if not isinstance(what, str) or not what.strip():
        raise Refused("an omission names what was left out")
    if len(why) > 300:                                    # a long path in `what` is cut below: never a refused download
        raise Refused("an omission's reason is said whole or not at all: this one is too long")
    k = canonical([what, why])
    o = omissions.setdefault(k, {"path": what[:200], "why": why[:300], "count": 0})
    o["count"] += int(n)


def check_manifest(man: Any) -> Dict[str, Any]:
    """The manifest in A08's snapshot shape (contract StoreSnapshot), its format the snapshot's, the bundle section
    whole, every partition listed once in order, and every omission with its reason."""
    from agentic_core.ops import contracts as C
    from agentic_core.ops import snapshots as SN
    if not isinstance(man, dict):
        raise Refused("a bundle's manifest is one JSON object")
    probs = C.check("StoreSnapshot", man)
    if probs:
        raise Refused("the manifest is not in A08's snapshot shape: " + "; ".join(probs)[:200])
    if man.get("format") != SN.FORMAT:
        raise Refused("not A08's snapshot format: the one bundle format is the snapshot's")
    b = man.get("bundle")
    if not isinstance(b, dict) or b.get("kind") not in KINDS:
        raise Refused(f"the manifest's bundle section is not one of {', '.join(KINDS)}")
    held = KINDS[b["kind"]]
    if b.get("partitions") != list(held):
        raise Refused("the partitions are listed once each, in the bundle's order")
    paths = [r.get("path") for r in man.get("files") or [] if isinstance(r, dict)]
    if paths != [f"bundle/{p}.jsonl" for p in held]:
        raise Refused("the manifest's files are the partitions, once each, in order")
    for o in man.get("omitted") or []:
        if not isinstance(o, dict) or not str(o.get("why") or "").strip() or not str(o.get("path") or "").strip():
            raise Refused("an omission without a reason is refused: every omission says why")
    if man.get("chains") != []:
        raise Refused("a bundle carries no audit chain")
    return man


def lacks(man: Dict[str, Any]) -> List[str]:
    """What an older bundle does not hold that this format carries now, each said; [] for a bundle of this format."""
    held = KINDS.get((man.get("bundle") or {}).get("kind")) or ()
    return [f"{p}: this bundle was made before the format carried the business's {p} records; make a new bundle to take "
            "them" for p in PARTITIONS if p not in held and p != "own_parts"]


def manifest_digest(man: Dict[str, Any]) -> str:
    """sha256 of the manifest's canonical JSON (RFC 8785), without its digest, signature and seals."""
    m = json.loads(json.dumps(man))
    b = m.get("bundle") or {}
    for k in ("manifest_digest", "signature", "mandate_seals"):
        b.pop(k, None)
    return hashlib.sha256(canonical(m).encode("utf-8")).hexdigest()


# ── secrets (clause 1) ────────────────────────────────────────────────────────────────────────────────────────────

def _shapes() -> List[Tuple[str, Any]]:
    from agentic_core import privacy_exposure as PX
    from agentic_core.migration import crosswalk as XW
    return [(w, rx) for w, rx in PX.CREDENTIAL_SHAPES] + [("a password hash, a token or a private key", rx)
                                                         for rx in XW.SECRET_SHAPES]


def secret_in(value: Any, keys: Iterable[bytes] = (), shapes: Optional[List[Tuple[str, Any]]] = None
              ) -> Optional[str]:
    """What secret a value holds anywhere (a credential's shape, or one of these keys' bytes in hex), or None."""
    shapes = _shapes() if shapes is None else shapes
    hexes = [k.hex() for k in keys]
    stack = [value]
    while stack:
        v = stack.pop()
        if isinstance(v, dict):
            stack.extend(v.keys())
            stack.extend(v.values())
        elif isinstance(v, list):
            stack.extend(v)
        elif isinstance(v, str):
            for what, rx in shapes:
                if rx.search(v):
                    return what
            if any(h in v.lower() for h in hexes):
                return "a key of this installation"
    return None


def _data_folders() -> List[str]:
    from agentic_core.config import data_path
    d = data_path()
    return sorted({x for p in (str(d), os.path.abspath(str(d)), os.path.realpath(str(d)))
                   for x in (p, p.replace("\\", "/")) if len(x) > 3}, key=len, reverse=True)


def _strip_credential_fields(rec: Any, omissions: Dict[str, Dict[str, Any]], where: str,
                             folders: Optional[List[str]] = None) -> Any:
    """A record without its fields named like a credential, and without this machine's own folder in any of its words
    (a repository's manifest keeps it; the page leaves it out: G159 review 2)."""
    from agentic_core.migration import crosswalk as XW
    folders = _data_folders() if folders is None else folders
    if isinstance(rec, str):
        for f in folders:
            rec = rec.replace(f, FOLDER_SAID) if f in rec else rec
        return rec
    if isinstance(rec, dict):
        out = {}
        for k, v in rec.items():
            if XW._secret_name(str(k)) and v not in (None, "", [], {}):
                omit(omissions, f"{where}: a field named {str(k)[:40]}", CREDENTIAL_FIELD_SAID)
                continue
            out[k] = _strip_credential_fields(v, omissions, where, folders)
        return out
    if isinstance(rec, list):
        return [_strip_credential_fields(v, omissions, where, folders) for v in rec]
    return rec


# ── reading a root laid out as the data root (a snapshot's files/, or a restore's fresh root) ─────────────────────

def _load(root: pathlib.Path, rel: str) -> Any:
    p = root.joinpath(*rel.split("/"))
    if not p.is_file() or p.is_symlink() or p.stat().st_size > FILE_READ_MAX:
        return None
    try:
        return json.loads(p.read_bytes().decode("utf-8"))
    except (OSError, ValueError):
        return None


def _lines(root: pathlib.Path, rel: str) -> List[Any]:
    p = root.joinpath(*rel.split("/"))
    if not p.is_file() or p.is_symlink() or p.stat().st_size > FILE_READ_MAX:
        return []
    out = []
    for ln in p.read_bytes().decode("utf-8", errors="replace").split("\n"):
        try:
            out.append(json.loads(ln)) if ln.strip() else None
        except ValueError:
            continue
    return out


def _files(root: pathlib.Path) -> List[str]:
    """Every file under the root a retention register entry names (the register's walk), in path order: never a
    dot file, a link, a never-walked ledger, a bundle's own restored summaries or a file no entry names."""
    from agentic_core import retention
    reg = retention.load_register()
    out = []
    if not root.is_dir():
        return out
    for dirpath, dirs, files in os.walk(root):
        rel_dir = pathlib.Path(dirpath).relative_to(root)
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and not (rel_dir == pathlib.Path(".")
                                                                           and d in NOT_EXPORTED_DIRS + (FOLDER,)))
        for name in sorted(files):
            p = pathlib.Path(dirpath) / name
            rel = (rel_dir / name).as_posix()
            if name.startswith(".") or p.is_symlink() or rel in NEVER_WALKED or name.endswith(".key"):
                continue
            if retention.entry_for(rel, reg):
                out.append(rel)
    return out


def _holds(v: Any, needles: set, depth: int = 0) -> bool:
    if depth > WALK_DEPTH:
        return False
    if isinstance(v, str):
        return v in needles
    if isinstance(v, dict):
        return any(_holds(x, needles, depth + 1) for x in v.values())
    if isinstance(v, list):
        return any(_holds(x, needles, depth + 1) for x in v)
    return False


_VSB_ANY = re.compile(r"(?<![0-9A-Za-z_-])vsb-[0-9a-f]{10}(?![0-9A-Za-z_])")
_WORD = re.compile(r"[0-9A-Za-z_-]+")
#  a field whose value is a word of the platform's, never an account's name, though an account may bear the word
_NOT_A_NAME = ("role", "kind", "account_kind", "status", "state", "type", "basis", "format", "api")


def _entities_in(v: Any) -> List[str]:
    """Every entity id a record holds, read WHOLE (owner_ids.named_entity_ids stops at a depth and a count: a listing may,
    a bundle may not; G159 review 2)."""
    return list(dict.fromkeys(_VSB_ANY.findall(json.dumps(v, ensure_ascii=False, default=str))))


def _names_another(rec: Any, ids: set, names: set) -> bool:
    """Whether a record names another person's account: its id anywhere (a key, a value, or inside words), or its name as
    a key or a whole value of a field that holds names."""
    stack: List[Tuple[Any, Any]] = [(None, rec)]
    while stack:
        k, v = stack.pop()
        if isinstance(v, dict):
            stack.extend(v.items())
            stack.extend(("", x) for x in v if x in names or x in ids)
        elif isinstance(v, list):
            stack.extend((k, x) for x in v)
        elif isinstance(v, str) and v:
            if v in ids or (v in names and k not in _NOT_A_NAME) or not ids.isdisjoint(_WORD.findall(v)):
                return True
    return False


def _rows_holding(root: pathlib.Path, rel: str, needles: set) -> Iterator[Dict[str, Any]]:
    """Every row of one store that holds one of the needles as a value: the whole document (key None) when a field
    of its own holds it, or its path names it; else each top-level entry (its key) or item ("item", in order); for
    JSON lines each line ("line", in order); for SQLite each row (sqlite:<table>:<its place among them>)."""
    p = root.joinpath(*rel.split("/"))
    named = any(part in needles or pathlib.PurePosixPath(part).stem in needles for part in rel.split("/"))
    if rel.endswith((".jsonl", ".log")):
        for d in _lines(root, rel):
            if named or _holds(d, needles):
                yield {"store": rel, "key": "line", "record": d}
        return
    if rel.endswith((".db", ".sqlite")):
        yield from _sqlite_rows(p, rel, needles, named)
        return
    if not rel.endswith(".json"):
        return
    d = _load(root, rel)
    if d is None:
        return
    if named or (isinstance(d, dict) and any(isinstance(v, str) and v in needles for v in d.values())):
        yield {"store": rel, "key": None, "record": d}
        return
    if isinstance(d, dict):
        for k in sorted(d, key=str):
            if _holds(d[k], needles) or k in needles:
                yield {"store": rel, "key": str(k), "record": d[k]}
    elif isinstance(d, list):
        for v in d:
            if _holds(v, needles):
                yield {"store": rel, "key": "item", "record": v}


_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}\Z")


def _sqlite_rows(p: pathlib.Path, rel: str, needles: set, named: bool) -> Iterator[Dict[str, Any]]:
    try:
        con = sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True)
    except sqlite3.Error:
        return
    try:
        tables = sorted(r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")
                        if _IDENT.match(str(r[0])) and not str(r[0]).startswith("sqlite_"))
        n = 0
        for t in tables:
            mine = 0                                    # its place among the rows carried, never among everybody's
            cur = con.execute(f'SELECT rowid, * FROM "{t}" ORDER BY rowid')
            cols = [c[0] for c in cur.description][1:]
            for row in cur:
                n += 1
                if n > SQLITE_ROWS_MAX:
                    return
                rec = {c: (v if not isinstance(v, bytes) else None) for c, v in zip(cols, row[1:])}
                if named or any(isinstance(v, str) and v in needles for v in rec.values()):
                    mine += 1
                    yield {"store": rel, "key": f"sqlite:{t}:{mine}", "record": rec}
    except sqlite3.Error:
        return
    finally:
        con.close()


def _mandates_of(root: pathlib.Path, vid: str) -> List[str]:
    out = []
    d = root / "migrations" / "mandates"
    if not d.is_dir():
        return out
    #  G44a: the mandate a new business was born under (its parent's: mandate.entity_of) is its mandate too. Only an
    #  existing target's was read, so the bundle of every business Genesis bore held no migration record at all
    born = {r.get("mandate_id") for r in _born_rows(root, vid) if r.get("born") == "parent"}
    for p in sorted(d.glob("*.json")):
        if not M.valid_id(p.stem):
            continue
        rec = _load(root, f"migrations/mandates/{p.name}")
        t = (((rec or {}).get("versions") or [{}])[-1].get("doc") or {}).get("entity_target") or {}
        if (t.get("kind") == "existing" and t.get("vsb_id") == vid) or p.stem in born:
            out.append(p.stem)
    return out


CUSTOMER_LIST = "migrations/customer_entities.json"


def _born_rows(root: pathlib.Path, vid: str) -> List[Dict[str, Any]]:
    """The customer list's rows of this entity in this root (mandate.note_born, _note_customer_entity)."""
    rows = _load(root, CUSTOMER_LIST)
    return [r for r in rows if isinstance(r, dict) and r.get("vsb_id") == vid] if isinstance(rows, list) else []


def _assimilated_of(root: pathlib.Path, mid: str, vid: str) -> Optional[Dict[str, Any]]:
    """The mandate's assimilation index, this entity's part only (a subsidiary's records are its own bundle's)."""
    d = _load(root, f"migrations/{mid}/assimilated.json")
    if not isinstance(d, dict):
        return None
    recs = {w: r for w, r in (d.get("records") or {}).items() if isinstance(r, dict) and r.get("vsb_id") == vid}
    return {**d, "records": recs,
            **{k: {a: w for a, w in (d.get(k) or {}).items() if w in recs} for k in ("persons", "channels",
                                                                                    "agreements")},
            **({"readers": [x for x in d["readers"] if x.get("vsb_id") == vid]} if "readers" in d else {})}


def _org_record(root: pathlib.Path, rel: str, vid: str) -> Optional[Dict[str, Any]]:
    """G44a review 1: one of this entity's organisation stores as its bundle may carry it, or None. Carried: what was
    imported (the business brought it), what every member reads (announcements, entity-wide knowledge), and the
    business's own work (assignments, challenges, pathways, counts, setpoints). Everything else, and a store this does
    not know, is left out, and said in FIXED_SAID's words alone (G159 review). The same rows filtered again are the same rows (the restore's round trip)."""
    doc = _load(root, rel)
    parts = rel.split("/")[2:]
    name = parts[0]
    if not isinstance(doc, dict):
        return None

    def some(rows: Any, keep: Any) -> List[Any]:
        return [r for r in rows if isinstance(r, dict) and keep(r)] if isinstance(rows, list) else []

    def imported(r: Dict[str, Any]) -> bool:
        return r.get("imported") is True

    def open_channel(c: Dict[str, Any]) -> bool:
        return imported(c) or c.get("kind") == "announcements"

    def open_record(r: Dict[str, Any]) -> bool:
        return imported(r) or (r.get("scope") or {}).get("kind") == "entity"

    def linked(row: Dict[str, Any]) -> Dict[str, Any]:
        """A link to what is not here keeps its kind and loses its id, as its page shows it ("a link you cannot open")."""
        if not row.get("links"):
            return row
        here = {("channel", c.get("channel_id")) for c in some((_load(root, f"org/{vid}/channels.json") or {}).get(
            "channels"), open_channel)} | {("knowledge", k.get("record_id")) for k in some((_load(
                root, f"org/{vid}/knowledge.json") or {}).get("records"), open_record)}
        return {**row, "links": [x if x.get("kind") == "project" or (x.get("kind"), x.get("id")) in here else
                                 {"kind": x.get("kind"), "id": None} for x in row["links"] if isinstance(x, dict)]}

    if parts == ["channels.json"]:
        return {**doc, "channels": some(doc.get("channels"), open_channel)}
    if name == "messages" and len(parts) >= 3:
        chans = (_load(root, f"org/{vid}/channels.json") or {}).get("channels") or []
        c = next((x for x in chans if isinstance(x, dict) and x.get("channel_id") == parts[1]), {})
        every = c.get("kind") == "announcements"
        if not every and not imported(c):
            return None
        if not every and parts[2] in ("head.json", "ids"):
            #  G159 review 2: an imported channel people went on writing in - how many messages it holds since, and
            #  which, is theirs; the bundle's count and index are of the messages it carries
            segs = root / "org" / vid / "messages" / parts[1] / "seg"
            held = {m.get("message_id"): m.get("seq") for f in (sorted(segs.glob("*.json")) if segs.is_dir() else ())
                    for m in some((_load(root, f"org/{vid}/messages/{parts[1]}/seg/{f.name}") or {}).get("messages"),
                                  imported)}
            if parts[2] == "ids":
                kept = {k: v for k, v in (doc.get("ids") or {}).items() if k in held}
                return {**doc, "ids": kept} if kept else None
            doc = {**doc, "seq": max([s for s in held.values() if isinstance(s, int)], default=0)}
        if parts[2] == "head.json":                     # each reader's own markers are theirs alone
            return {**doc, "marks": {}}
        if parts[2] == "seg":
            rows = some(doc.get("messages"), lambda m: every or imported(m))
            if not rows and not every:                  # one held for later messages alone: not said, by an empty file
                return None
            return {**doc, "messages": [linked({**m, "acks": []} if m.get("acks") else m) for m in rows]}
        return doc if parts[2] == "ids" else None       # the day's repeat keys and the repairs' record: not carried
    if parts == ["meetings.json"]:
        return {**doc, "meetings": [{**m, "rsvp": {}, "joined": {}} for m in
                                    some(doc.get("meetings"), imported)]}
    if parts == ["knowledge.json"]:
        return {**doc, "records": some(doc.get("records"), open_record), "derived": []}
    if parts == ["pathways.json"]:
        return {**doc, "progress": {}}
    if parts == ["challenges.json"]:
        return {**doc, "challenges": [linked({**c, "milestones": []}) for c in doc.get("challenges") or [] if isinstance(c, dict)]}
    if parts in (["assignments.json"], ["observations.json"], ["vital_setpoints.json"]):
        return doc
    return None


def entity_store(rel: str) -> Optional[str]:
    """"business" for a store of the business's own records, "made" for one whose rows a person makes, else None."""
    for said, pats in (("business", ENTITY_STORES), ("made", MADE_BY)):
        if any(fnmatch.fnmatchcase(rel, p) and rel.count("/") == p.count("/") for p in pats):
            return said
    return None


def own_part(v: Any, key: Any, vid: str, ent: Any, made: bool, depth: int = 0) -> Any:
    """What of a value is this business's own, or None: a row that is the business's (under its id, or its own entity
    field), whole; of a list or a map of rows, its own rows alone. The same part taken again is the same part."""
    if isinstance(v, dict):
        fields = [(x.get("vsb_id") if isinstance(x, dict) else x) for x in (v.get(f) for f in ENTITY_FIELDS)]
        if vid in fields or key == vid:
            return v if not made or _made_by_owner(v, ent) else None
        if depth > 1 or any(isinstance(x, str) and x.startswith("vsb-") for x in fields):
            return None
        out = {k: p for k, x in v.items() for p in [own_part(x, k, vid, ent, made, depth + 1)] if p is not None}
        return out or None
    if isinstance(v, list):
        if key == vid:
            return v
        out = [p for x in v for p in [own_part(x, None, vid, ent, made, depth + 1)] if p is not None]
        return out or None
    return v if key == vid else None


def _made_by_owner(row: Dict[str, Any], ent: Any) -> bool:
    """Whether the person a row names as its owner is the business's owner: by account id once bound, else by name. With
    sign-in on, a row that names nobody is the administrator's alone (its own page's rule), never the business's."""
    from agentic_core.auth.core import auth_enabled
    from agentic_core.auth import owner_ids
    ent = ent if isinstance(ent, dict) else {}
    if owner_ids.is_bound(row):
        return row.get("owner_account_id") == ent.get("owner_account_id") and bool(
            row.get("owner_account_id") or not auth_enabled())
    names = [row.get(f) for f in OWNER_FIELDS if row.get(f)]
    return names[0] == ent.get("owner_id") if names else not auth_enabled()


def own_row(row: Dict[str, Any], vid: str, ent: Any) -> Optional[Dict[str, Any]]:
    """One row of the organisation partition as this business's bundle may hold it, or None (a restore asks it again of
    a bundle made before this rule). The entity's own record and its organisation's stores are judged elsewhere."""
    rel = str(row.get("store") or "")
    if rel == f"vsb_entities/{vid}.json" or rel.startswith(f"org/{vid}/"):
        return row
    kind = entity_store(rel)
    if kind is None:
        return None
    if row.get("key") is None and vid in (pathlib.PurePosixPath(rel).stem, *rel.split("/")):
        return row                                      # the business's own file
    part = own_part(row.get("record"), row.get("key"), vid, ent, kind == "made")
    return None if part is None else {**row, "record": part}


def carry(rel: str, doc: Dict[str, Any], omissions: Dict[str, Dict[str, Any]], where: str) -> Dict[str, Any]:
    """G159: one of the mandate's own stores as its reader may take it, record by record (see above). The same document
    carried again is the same document (the restore's round trip)."""
    from agentic_core.migration import execute as X
    if rel == "execution.json":
        steps = {}
        for sid, s in (doc.get("steps") or {}).items():
            if not isinstance(s, dict):
                continue
            if s.get("records"):
                omit(omissions, f"{where}: a step's records", STEP_VALUES_SAID, len(s["records"]))
            why = X.without_words(s.get("reason"))
            if why != s.get("reason"):
                omit(omissions, f"{where}: a failed step's words", STEP_WORDS_SAID)
            steps[sid] = {**s, "records": None, "reason": why}
        return {**doc, "steps": steps}
    if rel == "equivalence.json":
        if doc.get("proposals"):
            omit(omissions, f"{where}: a suggestion", SUGGESTION_SAID, len(doc["proposals"]))
        return {**doc, "proposals": []}
    return doc


def may_read(root: pathlib.Path, mids: List[str], by: Any, owner: bool = True, vid: str = "") -> Dict[str, List[str]]:
    """{mandate: the partitions of RECORDS this person may read now}, and under "" what of the platform's own stores
    (the access log's view, the organisation's stores, the business's other records); each asked as its own page asks it,
    and only where the root holds such a record (an administrator's read, or its refusal, is a line of the access log, as it is there)."""
    from agentic_core.migration import crosswalk as XW
    out: Dict[str, List[str]] = {"": ["access", "org", "stores"] if owner else []}
    if vid and not owner:                               # G159 review: an administrator, never the organisation's words
        from agentic_core.auth import owner_ids
        if owner_ids.admin_reach(by, vid, "record", "read", log_denied=False):
            out[""].append("stores")
    for mid in mids:
        out[mid] = list(OLDER) if owner else []
        for name, kind in OLDER.items() if not owner else ():
            try:
                XW.reach(mid, by, "read", kind=kind)
            except XW.Refused:
                continue
            out[mid].append(name)
        for name, (rels, kind) in RECORDS.items():
            if not any((root / "migrations" / mid / rel).is_file() for rel in rels):
                continue
            try:
                XW.reach(mid, by, "read", kind=kind)
            except XW.Refused:
                continue
            out[mid].append(name)
    return out


# ── the partitions ────────────────────────────────────────────────────────────────────────────────────────────────

def _erased_date(v: Dict[str, Any]) -> str:
    return str(((v or {}).get("tombstone") or {}).get("erased_at") or "a date not recorded")[:10]


def entity_partitions(root: pathlib.Path, vid: str, omissions: Dict[str, Dict[str, Any]],
                      meta: Dict[str, Any]) -> Dict[str, Iterator[Dict[str, Any]]]:
    """Each partition's rows for one entity, read from the root (a snapshot's files/, or a restored root)."""
    from agentic_core.auth import owner_ids
    from agentic_core.migration import staging as ST
    mids = _mandates_of(root, vid)
    times: Dict[str, int] = {}

    def may(name: str) -> List[str]:
        """The mandates whose partition of this name this bundle's reader may read; each other one is listed."""
        out = []
        for mid in mids:
            if name in meta.get("may", {}).get(mid, () if "may" in meta else PARTITIONS):
                out.append(mid)
            else:
                omit(omissions, f"migrations/{mid}: the {name} partition", NOT_YOURS_SAID)
        return out

    def authority():
        for r in _born_rows(root, vid):
            yield {"store": CUSTOMER_LIST, "key": "item", "record": r}
        for mid in may("authority"):
            rel = f"migrations/mandates/{mid}.json"
            if _load(root, rel) is not None:
                yield {"store": rel, "key": None, "record": _load(root, rel)}
            rel = f"migrations/{mid}/authority.json"
            if _load(root, rel) is not None:
                yield {"store": rel, "key": None, "record": _load(root, rel)}

    def sources():
        for mid in may("sources"):
            idx = _load(root, f"migrations/{mid}/staging.json") or {}
            for iid in sorted(idx.get("items") or {}):
                it = idx["items"][iid] or {}
                yield {"mandate_id": mid, "item_id": iid, "zone": it.get("zone"), "verdict": it.get("verdict"),
                       "sha256": it.get("sha256"), "size": it.get("size"), "landed_at": it.get("landed_at"),
                       "erased": bool(it.get("erased")),
                       "objects": [{k: o.get(k) for k in ("inspected", "state", "records")}
                                   for o in it.get("objects") or []]}
            if idx.get("items"):
                omit(omissions, f"migrations/{mid}: each upload's name as stated and its objects' names",
                     "a file's or a sheet's name may name a person: never exported (the upload's id, verdict and "
                     "inspections are)", len(idx["items"]))
            for z in ST.ZONES:
                omit(omissions, f"migrations/{mid}/{z}", "a working zone of the migration, not the business's "
                                                        "records (the imported records are the data partition); an "
                                                        "upload as received is never copied (A08)")

    def data():
        for mid in may("data"):
            rel = f"migrations/{mid}/{ST.AFTER_VALIDATED}/records.json"
            d = _load(root, rel) or {}
            for k in sorted(d):
                v = d[k]
                if isinstance(v, dict) and v.get("erased"):
                    omit(omissions, f"{rel}: a data subject's record", ERASED_SAID.format(date=_erased_date(v)))
                    continue
                yield {"store": rel, "key": k, "record": v}

    def records(name: str):
        """G159: one partition of the mandate's own records, for whoever may read it; anything else is listed."""
        for mid in mids:
            for tail in RECORDS[name][0]:
                rel = f"migrations/{mid}/{tail}"
                if not root.joinpath(*rel.split("/")).is_file():
                    continue
                if name not in meta.get("may", {}).get(mid, () if "may" in meta else RECORDS):
                    omit(omissions, rel, NOT_YOURS_SAID)
                    continue
                doc = _load(root, rel)
                if not isinstance(doc, dict):
                    omit(omissions, rel, UNREAD_SAID)
                    continue
                if any(v != vid and owner_ids.is_customer_entity(v) for v in _entities_in(doc)):
                    omit(omissions, rel, OTHER_BUSINESS_SAID)
                    continue
                yield {"store": rel, "key": None, "record": carry(tail, doc, omissions, rel)}

    def others_said():
        """Every file of the mandate's folder no partition reads, by its name in the folder (never an upload's)."""
        known = {f for rels, _k in RECORDS.values() for f in rels} | {
            "authority.json", "staging.json", "assimilated.json", "crosswalk.json", "fidelity.json",
            f"{ST.AFTER_VALIDATED}/records.json"}
        for mid in mids:
            base = root / "migrations" / mid
            for p in sorted(base.rglob("*")) if base.is_dir() else ():
                rel = p.relative_to(base).as_posix()
                if p.is_file() and rel not in known and rel.split("/")[0] not in ST.ZONES:
                    omit(omissions, f"migrations/{mid}/{rel.split('/')[0]}", OTHER_FILE_SAID)

    def organisation():
        rel = f"vsb_entities/{vid}.json"
        if _load(root, rel) is not None:
            yield {"store": rel, "key": None, "record": _load(root, rel)}
        for what, why in FIXED_SAID:
            omit(omissions, what, why, 0)
        for p in census("entity")[0]:
            omit(omissions, f"{p}: this kind of record", NO_RULE_SAID.format(whose="the business's"), 0)
        reach = meta.get("may", {}).get("", ()) if "may" in meta else ("org", "stores")
        ent = _load(root, rel)
        for f in _files(root):
            if f.startswith(f"org/{vid}/"):             # its organisation's own folder, as every member may read it
                rec = _org_record(root, f, vid) if "org" in reach else None
                rows = [] if rec is None else [{"store": f, "key": None, "record": rec}]
            elif entity_store(f) and "stores" in reach:
                rows = [x for x in (own_row(y, vid, ent) for y in _rows_holding(root, f, {vid})) if x is not None]
            else:
                continue
            for row in rows:
                others = [v for v in _entities_in(row["record"]) if v != vid]
                if any(owner_ids.is_customer_entity(v) for v in others):
                    omit(omissions, f"{f}: a record", OTHER_BUSINESS_SAID)
                    continue
                if row["key"] is None:                  # its own file: a shared list's time tells when others wrote
                    times[f] = root.joinpath(*f.split("/")).stat().st_mtime_ns // 1000
                yield row

    def processes():
        others_said()
        omit(omissions, "processes", "the process graph is the blueprint's, in the blueprint partition; nothing else is "
                                     "kept of a process, so this partition is empty")
        return iter(())

    def mappings():
        for mid in may("mappings"):
            idx = _assimilated_of(root, mid, vid)
            if idx is not None:
                yield {"store": f"migrations/{mid}/assimilated.json", "key": None, "record": idx}
            rel = f"migrations/{mid}/crosswalk.json"
            d = _load(root, rel)
            if d is None:
                continue
            es = d.get("entries") or []
            erased_old = [e for e in es if e.get("rule") == "erased: a data subject"]
            gone = {e.get("supersedes") for e in erased_old}
            if any("seal" not in e and e.get("entry_id") in gone for e in es):
                omit(omissions, rel, "a crosswalk made before merged round G37 holds an erased subject's source id "
                                     "under its chain: never exported whole")
                continue
            n = sum(1 for e in es if "tombstone" in e)
            if n:
                omit(omissions, f"{rel}: a data subject's personal fields",
                     ERASED_SAID.format(date=_erased_date(next(e for e in es if "tombstone" in e))), n)
            yield {"store": rel, "key": None, "record": d}

    def security():
        me = meta.get("account_id")                     # the whole log is the customer's own view; anyone else's, theirs
        every = "may" not in meta or "access" in meta["may"].get("", ())
        for ln in _lines(root, "access_grant_log.jsonl"):
            if isinstance(ln, dict) and ln.get("entity") == vid and (every or ln.get("grantee") == me):
                yield {"access": {k: ln.get(k) for k in ("at", "grant", "basis", "entity", "grantee", "kind", "op",
                                                         "outcome")}}
        g = _load(root, "mcp/grants.json")
        rows = g.get("grants") if isinstance(g, dict) else g
        for r in rows if isinstance(rows, list) else []:
            if isinstance(r, dict) and r.get("entity") == vid and (every or r.get("account_id") == me):
                yield {"grant": {k: r.get(k) for k in ("id", "kind", "basis", "entity", "account_id", "record_kinds",
                                                       "op", "purpose", "starts", "expires_at", "revoked_at",
                                                       "reviewed_at", "review_outcome")}}
        omit(omissions, "security: each grant's reason", "an administrator's own words: the grant's ids, basis, "
                                                         "kinds and dates are exported")

    def assurance():
        for mid in may("assurance"):
            d = _load(root, f"migrations/{mid}/fidelity.json") or {}
            for lid in sorted(d.get("ledgers") or {}):
                lg = d["ledgers"][lid] or {}
                yield {"mandate_id": mid, "ledger_id": lid, "source": lg.get("source"), "snapshot": lg.get("snapshot"),
                       "count": lg.get("count"), "source_set_digest": lg.get("source_set_digest"),
                       "dispositions": {k: (v or {}).get("count") for k, v in (lg.get("dispositions") or {}).items()},
                       "erased": len(lg.get("erased") or [])}
            if d.get("ledgers"):
                omit(omissions, f"migrations/{mid}/fidelity.json: the member digests", "keyed under the mandate's "
                     "secret key, which never leaves this installation: the counts and the set digest are exported")

    def recovery():
        yield {"snapshot": meta.get("snapshot"), "taken_at": meta.get("snapshot_taken_at"),
               "verified": meta.get("snapshot_verified"), "rpo": "not measured", "rto": "not measured"}
        yield {"times": dict(times), "said": TIMES_SAID}
    omit(omissions, RUNS_WHAT, RUNS_SAID, 0)
    omit(omissions, "own_parts", "a person's own part of others' records is in that person's bundle", 0)
    meta["mandates"] = mids
    return {"authority": authority(), "sources": sources(), "data": data(), "organisation": organisation(),
            "processes": processes(), "mappings": mappings(), **{n: records(n) for n in RECORDS},
            "own_parts": iter(()), "security": security(), "assurance": assurance(),
            "recovery": recovery()}


def _samples(pattern: str) -> List[str]:
    """Paths a register pattern names ("projects/*": projects/x.json, projects/x/x.json), to ask the rules about."""
    p = re.sub(r"\*+|\{[a-z_]+\}|<[^>]+>", "x", pattern)
    return [p] if "." in p.rsplit("/", 1)[-1] else [p + ".json", p + "/x.json"]


def person_rules(rel: str) -> List[Tuple]:
    """The rows of PERSON_STORES for one store ([] when no rule names it: it is left out)."""
    return [r for r in PERSON_STORES if fnmatch.fnmatchcase(rel, r[0]) and rel.count("/") == r[0].count("/")]


def census(scope: str) -> Tuple[List[str], List[str]]:
    """FU-3515: (the register's patterns with neither a rule nor a recorded reason for this kind of bundle, the recorded
    ones the register does not hold). Both are empty, or the guard is red (integration_tests/test_g159_bundle.py)."""
    from agentic_core import retention
    reg = retention.load_register()
    pats = list(dict.fromkeys(p for e in reg["stores"] for p in (e.get("lives") or [e["store"]])))
    pending = {p for e in reg.get("pending") or [] for p in e.get("lives") or []}
    said = {p for k, row in LEFT_OUT.items() for p in row[3] if scope == "person" or row[2]}

    def ruled(p: str) -> bool:
        #  for a business, a person's own store has its reason too: it is in that person's bundle
        return p in BY_PARTITION[scope] or any(person_rules(x) or (scope == "entity" and entity_store(x))
                                               for x in _samples(p))
    return ([p for p in pats if p not in said and not ruled(p)],
            sorted(p for p in {x for row in LEFT_OUT.values() for x in row[3]} if p not in pats and p not in pending))


def _keys_of(account_id: str, names: List[str]) -> Dict[str, Optional[str]]:
    """Every value a store keeps the person under: the account's id and what is made from it (certain, None), and their
    name and what is made from it (the name it is judged by: whose() asks whose the name was when the record was made)."""
    from agentic_core.auth import owner_ids
    from agentic_core.religious_domain.api import learner_key_for

    def sha(v: str, n: int) -> str:
        return hashlib.sha256(v.encode("utf-8")).hexdigest()[:n]
    out: Dict[str, Optional[str]] = {}
    for n in names:
        out.update({n: n, learner_key_for(n): n, sha(n, 32): n})
        own = n + owner_ids.acct_key(account_id)
        out.update({own: None, learner_key_for(own): None})
    out.update({account_id: None, "k-" + sha(account_id, 40): None})
    return out


def whose(value: Any, rec: Any, path: Any, account_id: str, keys: Dict[str, Optional[str]]) -> bool:
    """Whether a record kept under this value is this account's: by the id it is bound to; else by the value. A name is the
    account's only for a record made while it held the name (owner_ids.account_for_name), and a record that states no time,
    under a name an earlier account also held, is nobody's here (said: EARLIER_SAID)."""
    from agentic_core.auth import owner_ids
    if not isinstance(value, str) or value not in keys:
        return False
    if isinstance(rec, dict) and owner_ids.is_bound(rec) and rec.get(owner_ids.ENTITY_ACCOUNT):
        return rec.get(owner_ids.ENTITY_ACCOUNT) == account_id
    name = keys[value]
    if name is None:
        return True
    try:
        made = owner_ids.made_at_any(rec, path if path is not None else owner_ids.STATED_ONLY)
        if made is None:
            gone = owner_ids._removed(name)
            return gone is None or owner_ids.key_of(gone) == account_id
        return owner_ids.account_for_name(name, made)[0] == account_id
    except owner_ids.Unread:
        raise Refused("the users store or the names' history could not be read whole; no person's bundle is made", 503) from None


def person_rows(root: pathlib.Path, rel: str, account_id: str, keys: Dict[str, Optional[str]]) -> Iterator[Dict[str, Any]]:
    """One store's rows that are this person's, each with the fields its rule names. A row again is the same row."""
    from agentic_core.auth import owner_ids
    from agentic_core.auth.core import REVIEW_MARK
    p = root.joinpath(*rel.split("/"))
    for _pat, at, by, fields in person_rules(rel):
        one = "*" in _pat                                   # one file a record, its last write a time it was made by
        said = tuple(f.split("|")[0] for f in by if f not in (KEY, FILE) and "." not in f) + owner_ids.KEYS + (REVIEW_MARK,)

        def mine(rec: Any, key: Any = None) -> bool:
            for f in by:
                part = rec
                if "|" in f:
                    f, word = f.split("|")
                    v = str(rec.get(f) or "") if isinstance(rec, dict) else ""
                    return (v.startswith(word) and rec.get(f"{f}_verified") is True
                            and whose(v[len(word):], rec, None, account_id, keys))
                if "." in f:
                    part, f = (rec.get(f.split(".")[0]) if isinstance(rec, dict) else None), f.split(".")[1]
                v = key if f == KEY else pathlib.PurePosixPath(rel).stem if f == FILE else \
                    part.get(f) if isinstance(part, dict) else None
                if v:
                    return whose(v, part, p if one else None, account_id, keys)
            return False

        def own(rec: Any) -> Any:
            return rec if fields is ALL else {k: v for k, v in rec.items() if k in fields or k in said}
        if rel.endswith((".db", ".sqlite")):
            n: Dict[str, int] = {}
            for row in _sqlite_rows(p, rel, set(), True):   # its place among the rows carried, never among everybody's
                if mine(row["record"]):
                    t = row["key"].split(":")[1]
                    n[t] = n.get(t, 0) + 1
                    yield {"store": rel, "key": f"sqlite:{t}:{n[t]}", "record": own(row["record"])}
            continue
        doc = _load(root, rel)
        if one:
            if isinstance(doc, dict) and mine(doc):
                yield {"store": rel, "key": None, "record": own(doc)}
            continue
        part = doc if at is None else doc.get(at) if isinstance(doc, dict) else None
        if isinstance(part, dict):
            got = {str(k): own(v) for k, v in sorted(part.items(), key=lambda kv: str(kv[0]))
                   if (fields is ALL or isinstance(v, dict)) and mine(v, str(k))}
            if at is None:
                yield from ({"store": rel, "key": k, "record": v} for k, v in got.items())
        else:
            got = [own(v) for v in part if isinstance(v, dict) and mine(v)] if isinstance(part, list) else []
            if at is None:
                yield from ({"store": rel, "key": "item", "record": v} for v in got)
        if at is not None and got:
            yield {"store": rel, "key": at, "record": got}


def person_parts(root: pathlib.Path, rel: str, account_id: str, keys: Dict[str, Optional[str]]) -> Iterator[Dict[str, Any]]:
    """This person's own part of one store that is not theirs (PERSON_PARTS): from each row they acted in, the plain
    values its rule names. The store is said by its kind alone: a path holds a business's, a channel's or a mandate's id."""
    rules = [r for r in PERSON_PARTS if fnmatch.fnmatchcase(rel, r[0]) and rel.count("/") == r[0].count("/")]
    doc = _load(root, rel) if rules else None

    def me(row: Dict[str, Any], f: str) -> bool:
        part, _, f = f.rpartition(".")
        at = row.get(part) if part else row
        v = at.get(f) if isinstance(at, dict) else None
        v = v[len("account:"):] if isinstance(v, str) and v.startswith("account:") else v
        return isinstance(v, str) and (keys.get(v, "") is None or whose(v, row, None, account_id, keys))

    def plain(v: Any) -> bool:
        return isinstance(v, (str, int, float)) and v != ""
    for pat, by, fields in rules:
        stack = [doc]
        while stack:
            v = stack.pop()
            if isinstance(v, (dict, list)):
                stack.extend(reversed(list(v.values()) if isinstance(v, dict) else v))
            if not isinstance(v, dict):
                continue
            did = [f for f in by if me(v, f)]
            if not did:
                continue
            out: Dict[str, Any] = {}
            for f in fields:
                part, _, k = f.rpartition(".")
                if not part:
                    out.update({f: v[f]} if plain(v.get(f)) else {})
                    continue
                rows = v.get(part) if isinstance(v.get(part), list) else [v.get(part)]
                got = [x[k] for x in rows if isinstance(x, dict) and plain(x.get(k))]
                out.update({f: got} if got else {})
            yield {"kept_in": pat, "as": [f.rpartition(".")[2] for f in did], "record": out}


def person_said(omissions: Dict[str, Dict[str, Any]]) -> None:
    """What a person's bundle never holds, said the same to every person, with no count and in words fixed before anything
    is read: each kind of record left out, why and how to ask; and any register store no rule and no reason names."""
    for label, why, _b, _stores in LEFT_OUT.values():
        omit(omissions, label, why, 0)
    for what, why in PERSON_FIELDS_OUT:
        omit(omissions, what, why, 0)
    omit(omissions, "a record of any store that names another person", OTHER_PERSON_SAID, 0)
    omit(omissions, "a record of any store that names a customer business the person does not own", OTHER_BUSINESS_SAID, 0)
    omit(omissions, ASKS_WHAT, ASKS_SAID, 0)
    omit(omissions, "org_cascade_runs.json, proposed_catalogue.json, swarm_runs.json: a run with nobody's name on it",
         OLD_RUNS_SAID, 0)
    omit(omissions, RUNS_WHAT, RUNS_SAID, 0)
    omit(omissions, "interactions.db: an ask kept with no person's name on it", UNOWNED_SAID, 0)
    omit(omissions, "a field of any store that no rule names", OTHER_FIELD_SAID, 0)
    omit(omissions, "a record of any store kept under a name an earlier account held", EARLIER_SAID, 0)
    for p in census("person")[0]:
        omit(omissions, f"{p}: this kind of record", NO_RULE_SAID.format(whose="a person's"), 0)


#  G159 review 3: the platform writes a business's name, words and its owner's name into the prompts it composes about it, and
#  keeps the prompt as the asker's (an administrator's board pack, a former owner's). Those words are the business's
ASKS = ("interactions.db", "memory.json")
ASKS_WHAT = "a prompt or an answer that carries another person's words, or a business's the person does not own"
ASKS_SAID = ("words that stand in another person's or business's record too, and cannot be told to be yours alone, are left "
             "out: the row says so where they stood, and what you typed is carried where it was kept apart. The count is of such rows. " + ASK)
#  review 1, second part - nothing one person writes takes a row out of another's file unseen: this stands in its place
ASK_LEFT_OUT = ("[LEFT OUT: these words stand in another person's or business's record too, so they cannot be told to be "
                "yours alone. " + ASK + "]")
RUNS_WHAT = "org_cascade_runs.json, proposed_catalogue.json: a run of the AI organisation's teams asked for a business"
RUNS_SAID = ("a run asked for a business is that business's, whoever asked. Its owner reads it on the business's own page; it is "
             "in no person's file, and in no business's yet. " + ASK)
#  a run asked for before its asker was recorded (G186): shown to an administrator alone, guessed to be nobody's
OLD_RUNS_SAID = ("runs of the AI organisation's teams kept by an earlier version have nobody's name on them. Such older runs may exist "
                 "and cannot be told to be yours, so none is included. " + ASK)
#  G186 - the fields of a PERSON_PARTS row, and of a Board directive, that hold what its writer wrote; a prompt is known to
#  carry them by their first WORDS_LONG characters (a shorter text is never told apart from a common phrase)
WORDS = ("title", "description", "rationale", "rollback_plan", "body", "words", "objective", "expertise", "text", "label",
         "what", "evidence", "reason", "instruction")
WORDS_LONG = 24
#  G186 review 1 - what a Board directive and a business plan hold is not a PERSON_PARTS row's: a deliberation names no
#  owner, and a plan none but its business. A shorter directive is known where the AI CEO's prompt, or the floor after
#  its answer, sets it under its own words (v138/ceo.py; the prompt's "## " is taken off before it is sent).
BOARD_WORDS = ("instruction", "topic", "resolution", "chief_directive")
PLAN_WORDS = ("mission", "vision", "strategy", "concept", "executive_summary", "title", "kpi", "aims")
DIRECTIVES = ("Board directives (most recent first)", "Latest Board instruction:")
#  the composers whose `said` is a stored record's title and description, not only what the asker typed
SAID_OF_A_RECORD = ("cca_", "projects", "vsb", "deliverable:", "cascade_", "appraise_")
#  G186 (FU-3517): the gateway reads the owner itself, so a signed-in person's prompt is under their name; what an earlier
#  version kept with no name cannot be told to be anyone's and is aged out by the retention rule
UNOWNED_SAID = ("an earlier version may have kept a prompt from your words with nobody's name on it, and the platform's own "
                "work names nobody: neither can be told to be yours, so neither is included. " + ASK)


def _anothers_words(root: pathlib.Path, account_id: str, keys: Dict[str, Optional[str]]):
    """(text) -> whether it carries another's words: a business's this person does not own (its problem as written, or a
    short problem together with its name; an id they typed themselves is not its words), or what another person wrote in a
    record the platform composes prompts from (a PERSON_PARTS store, a Board directive)."""
    theirs, own, begun, mine, short, businesses = [], set(), set(), set(), set(), {}

    def flat(v: Any) -> str:
        return " ".join(str(v).split())
    for f in _files(root):
        if f.startswith("vsb_entities/") and f.count("/") == 1 and f.endswith(".json"):
            rec = _load(root, f)
            if rec is None:
                raise Refused("a business's record could not be read whole; no person's bundle is made", 503)
            if isinstance(rec, dict):
                said = str(rec.get("challenge") or "").strip()
                businesses[f.rpartition("/")[2][:-5]] = rec.get("owner_account_id") == account_id
                if rec.get("owner_account_id") == account_id:
                    own.add(said)
                else:
                    theirs.append((said, str(rec.get("name") or "").strip()))
        by = {x for r in PERSON_PARTS if fnmatch.fnmatchcase(f, r[0]) and f.count("/") == r[0].count("/") for x in r[1]}
        if f in ("board_directives.json",) or f.startswith("business_plans/") and f.endswith(".json"):
            continue                                    # below, once whose each business is is known
        if not by:
            continue
        stack = [_load(root, f)]
        while stack:
            v = stack.pop()
            if isinstance(v, (dict, list)):
                stack.extend(v.values() if isinstance(v, dict) else v)
            if not isinstance(v, dict):
                continue
            who = {x.removeprefix("account:") for b in by for x in [v.get(b)] if isinstance(x, str) and x}
            if not who:
                continue
            words = {flat(x)[:WORDS_LONG] for k in ("", "need") for at in [v.get(k) if k else v] if isinstance(at, dict)
                     for w, x in at.items() if w in WORDS and isinstance(x, str) and len(flat(x)) >= WORDS_LONG}
            (mine if who & set(keys) else begun).update(words)

    def put(texts: Any, givers: bool, board: bool = False) -> None:
        for x in texts:
            x = flat(x) if isinstance(x, str) else ""
            if len(x) >= WORDS_LONG:
                (mine if givers else begun).add(x[:WORDS_LONG])
            elif board and not givers and len(x) >= 3:
                short.add(x)
    #  review 2 - the platform's plan, and a deliberation kept with no name, bear nobody's: to an administrator, whose own
    #  records they are to write and read, they are no other person's words, so what the AI CEO answered them is theirs. A
    #  directive bears its giver's name and is another's to every one but them
    from agentic_core.api.business_plan import caller_may_reach
    from agentic_core.auth import owner_ids
    acct = owner_ids.account_by_id(account_id)
    platforms_keeper = acct is not None and caller_may_reach(acct, "workstation")
    rows = _load(root, "board_directives.json") if (root / "board_directives.json").is_file() else []
    for r in rows if isinstance(rows, list) else []:
        if isinstance(r, dict):
            givers = r.get("owner") in keys or businesses.get(r.get("business_plan_scope") or r.get("scope")) is True
            if platforms_keeper and not r.get("owner") and (r.get("business_plan_scope") or r.get("scope")
                                                            or "workstation") == "workstation":
                continue
            put((_uncarried(r.get(w)) for w in BOARD_WORDS), givers, board=True)
    for f in _files(root):
        if f.startswith("business_plans/") and f.count("/") == 1 and f.endswith(".json"):
            if platforms_keeper and f == "business_plans/workstation.json":
                continue
            plan = _load(root, f)
            if isinstance(plan, dict):
                at = [plan] + [o for o in plan.get("objectives") or [] if isinstance(o, dict)]
                put((x for v in at for w in PLAN_WORDS for x in (v.get(w) if isinstance(v.get(w), list) else [v.get(w)])),
                    businesses.get(f.rpartition("/")[2][:-5]) is True)
    begun -= mine
    platforms: Dict[str, bool] = {}                      # {a phrase: whether the platform's own code holds it}

    def carries(text: Any) -> bool:
        text = str(text or "")
        for said, name in theirs:
            if said and said not in own and said in text and (len(said) >= WORDS_LONG or name and name in text):
                x = said if len(said) >= WORDS_LONG else name        # nor by a problem or a name in the platform's words
                if x not in platforms:
                    platforms[x] = _platforms_own(" ".join(x.split()))
                if not platforms[x]:
                    return True
        if short and any(h in text for h in DIRECTIVES) and any(
                x in flat(text[text.index(h):][:1200]) for h in DIRECTIVES if h in text for x in short):
            return True
        line = flat(text) if begun else ""
        for n in range(len(line) - WORDS_LONG + 1):
            x = line[n:n + WORDS_LONG]
            if x in begun:
                #  a phrase the platform itself writes into its prompts and its answers is nobody's words: a person who
                #  saves one in a record of theirs, meant or not, takes nothing out of anyone else's file
                if x not in platforms:
                    platforms[x] = _platforms_own(x)
                if not platforms[x]:
                    return True
        return False
    return carries


def _uncarried(v: Any) -> Any:
    """A directive's text as the AI CEO's prompt holds it: without the engine's banner and role line (v138/ceo.py)."""
    if not isinstance(v, str):
        return v
    try:
        from agentic_core.ai.words_owner import as_prompted      # pure text: the migration package names no engine (W3103)
        return as_prompted(v)
    except Exception:                                    # noqa: BLE001 - as stored
        return v


def _platforms_own(phrase: str) -> bool:
    """Whether the platform's own code holds this phrase: adjacent string literals read as the one text they make, white
    space as one space. Read once in a process, and only when a phrase of another's record was met in an ask."""
    global _OWN_TEXT
    if _OWN_TEXT is None:
        base = pathlib.Path(__file__).resolve().parents[1]
        parts = []
        for p in sorted(base.rglob("*.py")):
            try:
                t = p.read_text(encoding="utf-8")
            except (OSError, ValueError):
                continue
            t = re.sub(r"""["']\s*\n\s*(?:\+\s*)?[fr]?["']""", "", t).replace("\\n", " ")
            parts.append(" ".join(t.split()))
        _OWN_TEXT = "\n".join(parts)
    return phrase in _OWN_TEXT


_OWN_TEXT: Optional[str] = None


def _typed(root: pathlib.Path, account_id: str, keys: Dict[str, Optional[str]]) -> List[str]:
    """What this person typed, as the log keeps it beside their asks, the longest first: theirs wherever a prompt repeats
    it. A shorter text is not read: a letter typed would be taken out of another's words all along."""
    if not (root / "interactions.db").is_file():
        return []
    got = {str(r["record"].get("said") or "").strip() for r in person_rows(root, "interactions.db", account_id, keys)
           if not str(r["record"].get("agent") or "").startswith(SAID_OF_A_RECORD)}
    return sorted((x for x in got if len(x) >= WORDS_LONG), key=lambda x: (-len(x), x))


def _ask_kept(row: Dict[str, Any], anothers: Any, typed: List[str]) -> Tuple[Dict[str, Any], bool]:
    """(an ask as its asker's file may hold it, whether any of it was left out): whole, or with ASK_LEFT_OUT where the
    prompt or the answer carries another's words, what the person typed still there. No row goes unsaid."""
    rec = row["record"] if isinstance(row.get("record"), dict) else {}
    of_a_record = str(rec.get("agent") or "").startswith(SAID_OF_A_RECORD)      # a `said` a composer reads from a record

    def left(v: Any) -> bool:
        v = str(v or "")
        for own in typed:
            v = v.replace(own, " ")
        return anothers(v)
    gone = [k for k in ("user_query", "ai_response", "text", "said") if rec.get(k) and (k != "said" or of_a_record)
            and left(rec[k])]
    if not gone:
        return row, False
    out = {k: ASK_LEFT_OUT if k in gone else v for k, v in rec.items()}
    for at in (out, out.get("metadata")):                # an agent's name can hold the id of the business it was asked about
        if isinstance(at, dict) and re.search(r"vsb-[0-9a-f]", str(at.get("agent") or "")):
            new = {**at, "agent": None}
            out = new if at is out else {**out, "metadata": new}
    return {**row, "record": out}, True


def same_ask(was: Any, now: Any) -> bool:
    """Whether a kept ask is the one a bundle holds with some of its words left out: every other field equal. Whose words
    stand beside it can have changed since, so what was left out is not compared (migration/restore.py)."""
    if not isinstance(was, dict) or not isinstance(now, dict) or set(was) != set(now):
        return False

    def bare(v: Any) -> Any:
        return {k: x for k, x in v.items() if k != "agent"} if isinstance(v, dict) else v
    return ASK_LEFT_OUT in was.values() and all(
        ASK_LEFT_OUT in (v, now[k]) or bare(v) == bare(now[k]) or k == "agent" for k, v in was.items())


def person_partitions(root: pathlib.Path, account_id: str, names: List[str], others: Tuple[set, set],
                      omissions: Dict[str, Dict[str, Any]], meta: Dict[str, Any]) -> Dict[str, Iterator]:
    """A person's own bundle: of each store PERSON_STORES names, the rows and the fields its rule says are theirs. No
    other store is opened (FU-3515)."""
    from agentic_core.auth import owner_ids
    walked: List[str] = []
    times: Dict[str, int] = {}
    keys = _keys_of(account_id, [n for n in names if n])
    person_said(omissions)

    def kept(rec: Any) -> bool:
        """Said above, never counted or placed (G159 review): a record that names another person, or a customer business
        this person does not own."""
        return not _names_another(rec, *others) and not any(
            owner_ids.is_customer_entity(v) and not _owned_in(root, v, account_id) for v in _entities_in(rec))

    def sifted(row: Dict[str, Any], at: Any) -> Optional[Dict[str, Any]]:
        rec = row["record"]
        if at is not None and row["key"] == at:             # a part of a document: each of its rows is judged alone
            rec = [r for r in rec if kept(r)] if isinstance(rec, list) else {k: r for k, r in rec.items() if kept(r)}
            return {**row, "record": rec} if rec else None
        return row if kept(rec) else None

    def rows(pred):
        for f in _files(root):
            rules = person_rules(f)
            if not rules or not pred(f):
                continue
            walked.append(f)
            parts = {r[1] for r in rules}
            anothers = _anothers_words(root, account_id, keys) if f in ASKS else None
            typed = _typed(root, account_id, keys) if anothers else []
            place: Dict[str, int] = {}
            for row in owner_ids._walk(lambda: list(person_rows(root, f, account_id, keys))):
                row = sifted(row, row["key"] if row["key"] in parts else None)
                if row is not None and anothers:
                    row, out = _ask_kept(row, anothers, typed)
                    if out:
                        omit(omissions, ASKS_WHAT, ASKS_SAID)
                if row is None:
                    continue
                if str(row["key"]).startswith("sqlite:"):       # its place among the rows carried, as a restore reads it
                    table = row["key"].rpartition(":")[0]
                    place[table] = place.get(table, 0) + 1
                    row = {**row, "key": f"{table}:{place[table]}"}
                if row["key"] is None:
                    times[f] = root.joinpath(*f.split("/")).stat().st_mtime_ns // 1000
                yield row

    def own_parts():
        for f in sorted(set(_files(root)) | {x for x in NEVER_WALKED if root.joinpath(*x.split("/")).is_file()}):
            for row in owner_ids._walk(lambda: list(person_parts(root, f, account_id, keys))):
                if kept(row["record"]):
                    yield row

    def security():
        for ln in _lines(root, "access_grant_log.jsonl"):
            if isinstance(ln, dict) and ln.get("grantee") == account_id:
                yield {"access": {k: ln.get(k) for k in ("at", "grant", "basis", "entity", "grantee", "kind", "op",
                                                         "outcome")}}

    def none(what, why):
        omit(omissions, what, why)
        return iter(())

    def recovery():
        yield {"snapshot": meta.get("snapshot"), "taken_at": meta.get("snapshot_taken_at"),
               "verified": meta.get("snapshot_verified"), "rpo": "not measured", "rto": "not measured",
               "register_walk": "every store of the snapshot a rule names, by the rule's own rows and fields"}
        yield {"times": dict(times), "said": TIMES_SAID}
    meta["walked"] = walked
    meta["mandates"] = []
    return {"authority": none("authority", "a migration's authority is its business's record, in its business's bundle"),
            "sources": none("sources", "a person's own bundle has no migration source of its own"),
            "data": rows(lambda f: not f.startswith("vsb_entities/")),
            "organisation": rows(lambda f: f.startswith("vsb_entities/")),
            "processes": none("processes", "a business's processes are in its own bundle"),
            **{n: none(n, "a mandate's own records are in its business's bundle") for n in RECORDS},
            "own_parts": own_parts(),
            "mappings": none("mappings", "a person's own records carry no migration mapping"),
            "security": security(),
            "assurance": none("assurance", "the fidelity ledgers are a mandate's records, in its entity's bundle"),
            "recovery": recovery()}


def _accounts(account_id: str) -> Tuple[List[str], Tuple[set, set]]:
    """The person's account names, and every other account's (ids, names), from the users store read WHOLE (owner_ids._users:
    a store that cannot be read whole refuses the bundle, never an empty answer that would match nothing)."""
    from agentic_core.auth import owner_ids
    try:
        users = owner_ids._users() or {}
    except owner_ids.Unread:
        raise Refused("the users store could not be read whole; no person's bundle is made", 503) from None
    mine = [n for n, a in users.items() if isinstance(a, dict) and a.get("user_id") == account_id]
    others = {n: str(a.get("user_id") or n) for n, a in users.items()
              if isinstance(a, dict) and a.get("user_id") != account_id}
    return mine, (set(others.values()), set(others))


def _owned_in(root: pathlib.Path, vid: str, account_id: str) -> bool:
    rec = _load(root, f"vsb_entities/{vid}.json")
    return isinstance(rec, dict) and rec.get("owner_account_id") == account_id


# ── who ───────────────────────────────────────────────────────────────────────────────────────────────────────────

def _person(by: Any) -> Dict[str, Any]:
    from agentic_core.auth import owner_ids
    from agentic_core.auth.core import auth_enabled
    from agentic_core.migration.spec import person_refusal
    why = person_refusal(by)
    if why:
        raise Refused(why, 403)
    return {"account_id": owner_ids.account_id_of(by) if auth_enabled() else None,
            "signin": "on" if auth_enabled() else "off"}


def _entity(vid: Any) -> Dict[str, Any]:
    from agentic_core.auth import owner_ids
    if not isinstance(vid, str) or not re.fullmatch(r"vsb-[0-9a-f]{10}", vid):
        raise Refused("no such entity", 404)
    p = owner_ids._store() / f"{vid}.json"
    if not p.is_file():
        raise Refused("no such entity", 404)
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise Refused("the entity's record could not be read whole", 503) from None


def authorise(scope: Dict[str, Any], by: Any) -> Dict[str, Any]:
    """Who may have this bundle: an entity's owner, or an administrator under a current grant on a customer business
    (read, logged to the customer); a person's own bundle, that person only. Anyone else meets "no such entity"."""
    from agentic_core.auth import owner_ids
    who = _person(by)
    if set(scope) == {"entity"}:
        ent = _entity(scope["entity"])
        if owner_ids.is_owner(by, ent):
            return {**who, "as": "owner"}
        vid = scope["entity"]
        if owner_ids.is_customer_entity(vid) and owner_ids.admin_reach(by, vid, "entity", "read"):
            return {**who, "as": "administrator under a current grant"}
        raise Refused("no such entity", 404)
    if set(scope) == {"person"}:
        if not who.get("account_id") or scope["person"] != who["account_id"]:
            raise Refused("a person's bundle is that person's own: no one else's", 404)
        return {**who, "as": "the person"}
    raise Refused("a bundle's scope is one entity or one person")


# ── the export ────────────────────────────────────────────────────────────────────────────────────────────────────

def folder() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path("migration_bundles"))


def _work(bid: str) -> pathlib.Path:
    if not BUNDLE_ID.match(str(bid)):
        raise Refused("no such bundle", 404)
    return folder() / f".{bid}.partial"


def _save_progress(work: pathlib.Path, prog: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    atomic_write_json(work / "progress.json", prog)


def erasure_ids(events: Tuple[str, ...] = ("erased", "subject_erased")) -> List[str]:
    """The ids of the erasure journal's lines of these events, now (read whole: a journal that cannot be read stops
    the bundle)."""
    from agentic_core.auth import erase_person as EP
    return sorted(str(e.get("id")) for e in EP.read_journal(strict=True) if e.get("event") in events)


def self_deletes(account_id: Any) -> List[str]:
    """The ids of this person's own delete-everything lines in the journal: their own acts, said to nobody else."""
    from agentic_core.auth import erase_person as EP
    return sorted(str(e.get("id")) for e in EP.read_journal(strict=True)
                  if e.get("event") == "self_deleted" and account_id and e.get("user_id") == account_id)


def erased_seal(bundle_id: str, ids: List[str]) -> str:
    """The accounts' erasures journalled when a bundle was made, as this installation alone can compare them: never the
    lines themselves, whose number is the platform's own (G159 review 2). Keyed, and of this bundle, so two bundles do
    not say whether one happened between them."""
    return hmac.new(install_key(), ("erased|" + canonical([bundle_id, ids])).encode("utf-8"), hashlib.sha256).hexdigest()


def _erasures_before(mids: List[str]) -> Dict[str, List[str]]:
    from agentic_core.auth import erase_person as EP
    rows = EP.read_journal(strict=True)
    return {"accounts": sorted(str(e.get("id")) for e in rows if e.get("event") == "erased"),
            "subjects": sorted(str(e.get("id")) for e in rows if e.get("event") == "subject_erased"
                               and e.get("mandate_id") in mids)}


def _erasure_since(known: List[str]) -> bool:
    """Whether an erasure (an account's or a data subject's) was journalled since these lines were the journal's."""
    return bool(set(erasure_ids()) - set(known or []))


def export(scope: Dict[str, Any], *, by: Any, resume: Optional[str] = None,
           _rows_hook: Any = None) -> Dict[str, Any]:
    """Make one bundle (an entity's or a person's), or resume one a kill stopped. Returns {bundle_id, path, manifest}.
    Refused, and the working folder removed: a secret-shaped string anywhere, a snapshot that does not verify, a
    resume after an erasure journalled since the snapshot was taken."""
    from agentic_core.auth import core
    from agentic_core.ops import contracts as C
    from agentic_core.ops import snapshots as SN
    who = authorise(scope, by)
    if "entity" in scope and resume is None:
        _refuse_if_exited(scope["entity"])                  # review 1 of G37: an exited business makes no new bundle
    folder().mkdir(parents=True, exist_ok=True)
    if resume is None:
        bid = "bnd-" + uuid.uuid4().hex[:16]
        work = _work(bid)
        #  second review of G37: the journal's lines are read BEFORE the snapshot is taken, so an erasure journalled
        #  while the snapshot is taken or verified (its rows perhaps caught half erased) is one "since" the snapshot
        known, own_deletes = erasure_ids(), self_deletes(scope.get("person"))
        work.mkdir(parents=True)
        try:
            snap = SN.take(by=f"bundle {bid}")["snapshot"]
            v = SN.verify(snap, by=f"bundle {bid}")
        except SN.Refused as r:
            shutil.rmtree(work, ignore_errors=True)
            raise Refused(f"the snapshot a bundle reads from could not be taken: {r.detail}", r.status) from None
        if v.get("state") != "verified":
            shutil.rmtree(work, ignore_errors=True)
            raise Refused("the snapshot a bundle reads from did not verify; no bundle was made", 409)
        prog = {"bundle_id": bid, "scope": scope, "snapshot": snap, "snapshot_taken_at": SN.manifest(snap)["taken_at"],
                "erasures_known": known, "self_deletes_known": own_deletes,
                "snapshot_verified": v["state"], "made_at": _now(), "made_by": who, "parts": {}}
        _save_progress(work, prog)
    else:
        bid = resume
        work = _work(bid)
        if not (work / "progress.json").is_file():
            raise Refused("no such bundle to resume", 404)
        prog = json.loads((work / "progress.json").read_text(encoding="utf-8"))
        if prog.get("scope") != scope:
            raise Refused("a resume carries on the same bundle's scope", 409)
        try:
            SN.manifest(prog["snapshot"])
        except SN.Refused:
            shutil.rmtree(work, ignore_errors=True)
            raise Refused("the snapshot this bundle read from is gone; make a new bundle", 410) from None
    try:
        if resume is not None and _erasure_since(prog.get("erasures_known") or []):
            raise Refused("an erasure was journalled after this bundle's snapshot was taken: its records could hold "
                          "an erased person; make a new bundle", 409)
        root = SN.folder() / prog["snapshot"] / "files"
        meta = {k: prog.get(k) for k in ("snapshot", "snapshot_taken_at", "snapshot_verified")}
        meta["account_id"] = who.get("account_id")
        if "entity" in scope:                               # G159: who asks decides what of the mandate's own is carried
            meta["may"] = may_read(root, _mandates_of(root, scope["entity"]), by, who.get("as") == "owner",
                                   scope["entity"])
            if prog.setdefault("may", meta["may"]) != meta["may"]:
                raise Refused("what the person asking may read changed since this bundle was begun, or another person "
                              "resumed it: make a new bundle", 409)
            _save_progress(work, prog)
        omissions: Dict[str, Dict[str, Any]] = {}       # made again on a resume: every row is read again, in order
        if "entity" in scope:
            parts = entity_partitions(root, scope["entity"], omissions, meta)
        else:
            mine, others = _accounts(scope["person"])
            parts = person_partitions(root, scope["person"], mine, others, omissions, meta)
        keys = [install_key()]
        for mid in meta.get("mandates") or []:
            kp = M.root() / "keys" / f"{mid}.key"
            if kp.is_file() and not kp.is_symlink():
                keys.append(kp.read_bytes())
        shapes = _shapes()
        for name in PARTITIONS:
            _stream(work, prog, name, parts[name], omissions, keys, shapes, _rows_hook)
        before = _erasures_before(list(meta.get("mandates") or []))     # read first: one since is refused below
        #  second review of G37: an erasure journalled while the partitions were read (not only before a resume)
        #  refuses the bundle, so no bundle made from a snapshot older than an erasure is ever finished
        if _erasure_since(prog.get("erasures_known") or []):
            raise Refused("an erasure was journalled while this bundle was made: its records could hold an erased "
                          "person; make a new bundle", 409)
        if self_deletes(scope.get("person")) != (prog.get("self_deletes_known") or []):    # G159 review 3
            raise Refused("you deleted records of your own while this bundle was made: make a new bundle", 409)
        man = _manifest(work, prog, scope, meta, omissions, before, C, SN)
        out = folder() / f"{bid}.zip"
        _zip(work, out)
        shutil.rmtree(work, ignore_errors=True)
        return {"bundle_id": bid, "path": out, "manifest": man}
    except Refused as r:
        if r.status != 503:
            shutil.rmtree(work, ignore_errors=True)
        raise


def _stream(work, prog, name, rows, omissions, keys, shapes, hook) -> None:
    """One partition, streamed line by line, checkpointed every CHECKPOINT_EVERY rows (count and byte offset), so a
    resume truncates to the checkpoint and goes on making the same bytes. Every row is read again on a resume (the
    rows written before the checkpoint are read and skipped), so the omissions are counted again exactly."""
    st = prog["parts"].setdefault(name, {"done": False, "count": 0, "bytes": 0})
    if st["done"]:
        for row in rows:                                # read again: its omissions are counted again, exactly
            if isinstance(row, dict) and "record" in row:
                _strip_credential_fields(row["record"], omissions, row.get("store") or name)
        return
    p = work / "files" / "bundle" / f"{name}.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        p.write_bytes(b"")
    with open(p, "r+b") as f:
        f.truncate(st["bytes"])
        f.seek(st["bytes"])
        skip = st["count"]
        n = 0
        for row in rows:
            n += 1
            where = row.get("store") if isinstance(row, dict) and row.get("store") else name
            if isinstance(row, dict) and "record" in row:
                row = {**row, "record": _strip_credential_fields(row["record"], omissions, where)}
            if n <= skip:
                continue
            what = secret_in(row, keys, shapes)
            if what:
                raise Refused(f"a secret-shaped string ({what}) is in the {name} partition: the bundle is refused "
                              "whole and nothing was kept", 422)
            if hook is not None:
                hook(name, n)
            f.write((canonical(row) + "\n").encode("utf-8"))
            if n % CHECKPOINT_EVERY == 0:
                f.flush()
                os.fsync(f.fileno())
                st.update({"count": n, "bytes": f.tell()})
                _save_progress(work, prog)
        f.flush()
        os.fsync(f.fileno())
        st.update({"done": True, "count": n, "bytes": f.tell()})
    _save_progress(work, prog)


def _manifest(work, prog, scope, meta, omissions, before, C, SN) -> Dict[str, Any]:
    rows = []
    for name in PARTITIONS:
        p = work / "files" / "bundle" / f"{name}.jsonl"
        rows.append({"path": f"bundle/{name}.jsonl", "stores": [f"the bundle's {name} partition"],
                     "bytes": p.stat().st_size, "sha256": SN._sha(p), "records": SN._records(p)})
    who = prog["made_by"]
    man = {"id": C.new_id("StoreSnapshot"), "version": 1, "format": SN.FORMAT, "taken_at": prog["made_at"],
           "files": rows,
           "omitted": [{"path": o["path"], "why": o["why"], "count": o["count"]}
                       for _, o in sorted(omissions.items())] +
                      [{"path": "the stores A08 never copies", "why": "credentials, keys, the Owner's own records "
                        "and every customer's upload as received are never in a snapshot (agentic_core/ops/"
                        "snapshots.py), so never in a bundle", "count": 0}],
           "chains": [], "verification": None, "restorations": [],
           "provenance": C.provenance(who.get("account_id") or "the one person of this install",
                                      "agentic_core/migration/bundle.py"),
           "said": f"{STATEMENT}; read from snapshot {prog['snapshot']} ({SN.SAID})",
           "bundle": {"kind": KIND, "bundle_id": prog["bundle_id"], "scope": scope, "made_at": prog["made_at"],
                      "made_by": who.get("account_id"), "made_as": who.get("as"), "snapshot": prog["snapshot"],
                      "partitions": list(PARTITIONS), "mandates": list(meta.get("mandates") or []),
                      "installation": installation_id(), "statement": STATEMENT,
                      "accounts_erased_before": erased_seal(prog["bundle_id"], before["accounts"]),
                      "erasures_before": before["subjects"],
                      "register_walk": bool(meta.get("walked")) if "person" in scope else None,
                      **({"self_deletes_before": prog.get("self_deletes_known") or []} if "person" in scope else {})}}
    check_manifest(man)
    d = manifest_digest(man)
    seals = {}
    for mid in man["bundle"]["mandates"]:
        from agentic_core.migration import fidelity as FD
        try:
            #  G159: a mandate that has made no digest yet has no key, and a bundle without its seal is never restored
            #  (restore.check reads it as a mandate erased whole), so its key is made here; one erased whole makes none
            seals[mid] = FD.keyed(mid, "bundle|" + d)
        except FD.Refused:
            continue
    man["bundle"].update({"manifest_digest": d, "signature": sign(d), "mandate_seals": seals})
    from agentic_core.config import atomic_write_json
    atomic_write_json(work / "MANIFEST.json", man)
    return man


def _zip(work: pathlib.Path, out: pathlib.Path) -> None:
    tmp = out.with_name(out.name + ".partial")
    with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.write(work / "MANIFEST.json", "MANIFEST.json")
        for name in PARTITIONS:
            z.write(work / "files" / "bundle" / f"{name}.jsonl", f"files/bundle/{name}.jsonl")
    os.replace(tmp, out)
    if os.name == "posix":
        os.chmod(out, 0o600)


def rows_of(scope: Dict[str, Any], root: pathlib.Path) -> Dict[str, List[Any]]:
    """Every partition's rows as a bundle of this scope would hold them, read from a root (the round trip's check,
    migration/restore.py). Derived partitions a restore keeps as they came are read from where it put them."""
    omissions: Dict[str, Dict[str, Any]] = {}
    kept = root / "migration_bundle"
    recovery = _lines(root, "migration_bundle/recovery.jsonl")
    meta = dict((recovery or [{}])[0]) if recovery else {}
    meta = {"snapshot": meta.get("snapshot"), "snapshot_taken_at": meta.get("taken_at"),
            "snapshot_verified": meta.get("verified")}
    if "entity" in scope:
        parts = entity_partitions(root, scope["entity"], omissions, meta)
    else:
        mine, others = _accounts(scope["person"])
        parts = person_partitions(root, scope["person"], mine, others, omissions, meta)
    out = {}
    for name in PARTITIONS:
        if name in STORE_PARTITIONS:
            out[name] = [json.loads(canonical(r)) for r in parts[name]]
        else:
            for _ in parts[name]:
                pass
            out[name] = _lines(root, f"migration_bundle/{name}.jsonl") if kept.is_dir() else []
    return out


# ── erasure: every bundle held on the server goes (rows of the one erasure journal's table) ──────────────────────

def _erase_all() -> int:
    n = 0
    base = folder()
    if not base.is_dir():
        return 0
    for p in sorted(base.iterdir()):
        if p.is_dir() and not p.is_symlink():
            n += sum(1 for x in p.rglob("*") if x.is_file())
            shutil.rmtree(p, ignore_errors=True)
        elif p.is_file() or p.is_symlink():
            p.unlink()
            n += 1
    return n


def erase_hook(mandate_id: str, source_refs: Optional[List[str]], who: Dict[str, Any], reason: str) -> int:
    """The journal's data-subject row "migrations/bundles": every bundle held on the server (made or part made) is
    removed, so none outlives a data subject's erasure; the person who asked for one makes it again."""
    return _erase_all()


def erase_account_hook(name: str, acct: Any) -> int:
    """The journal's account row "migration_bundles": every bundle held on the server is removed with any account's
    erasure (a person's own bundle, and an entity's, may hold their records)."""
    return _erase_all()


# ── exit (W3120, BM-19; P16.22): a bundle, then an appended "exited" state, every record kept ────────────────────

def _refuse_if_exited(vid: Any) -> None:
    """Review 1 of G37: "exited" blocks. An exited business (not since reopened under its mandate: mandate.reopen)
    takes no second exit and no new entity bundle (409)."""
    if M.exited(vid):
        raise Refused(M.EXITED, 409)


def exit_entity(vid: str, *, by: Any) -> Dict[str, Any]:
    """The entity's owner asks to leave: the bundle is made, then the entity gains an APPENDED state "exited" {at, by,
    bundle digest}; every record stays (decision 19). Personal data is erased only through retention.erase() and the
    journal, on the drill's path, never by the exit. No path here deletes an entity. Only the owner (by account id);
    never an administrator, a grant or a machine."""
    from agentic_core.auth import owner_ids
    from agentic_core.api import vsb as V
    who = _person(by)
    ent = _entity(vid)
    from agentic_core.auth.core import auth_enabled
    if auth_enabled() and not (owner_ids.bound(ent) and owner_ids.bound(ent) == who.get("account_id")):
        raise Refused("no such entity", 404)
    _refuse_if_exited(vid)                                  # review 1 of G37: a second exit is refused (409)
    made = export({"entity": vid}, by=by)
    from agentic_core.config import store_lock
    p = owner_ids._store() / f"{vid}.json"
    with store_lock(p):
        rec = _entity(vid)
        if M.lifecycle(rec) and M.lifecycle(rec).get("state") == "exited":
            pathlib.Path(made["path"]).unlink(missing_ok=True)   # two exits at once: the second appends nothing
            raise Refused(M.EXITED, 409)
        state = {"state": "exited", "at": _now(), "by": who.get("account_id") or "the one person of this install",
                 "bundle_digest": made["manifest"]["bundle"]["manifest_digest"], "bundle_id": made["bundle_id"]}
        rec.setdefault("lifecycle_states", []).append(state)
        V._save_vsb(rec)
    return {"bundle_id": made["bundle_id"], "path": made["path"], "manifest": made["manifest"], "state": state,
            "records": "kept: every record of the entity stays (decision 19); nothing is deleted"}
