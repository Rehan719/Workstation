"""The one census of the routes this process serves (W613, FU-504, M1 v8 R6.0).

Three surfaces asked "is this router mounted?" by reading `app.routes` and taking each entry's `path`. On the
pinned FastAPI that is a flat list of routes. On FastAPI 0.142 an included router is ONE `_IncludedRouter`
entry with an empty path, so the census read 11 distinct paths out of 521, every prefix check came back
false, and the vision-realisation, heartbeat-coverage and cognition-wiring surfaces reported the heartbeat,
economy, GaaS gate, Board and Sovereign Evolution Office as NOT MOUNTED - 12% coverage, 0 of 13 tiers - on
a process that was serving all of them. Nothing failed loudly, because an empty set is a valid answer to
"which of these prefixes are present".

So the census reads the OpenAPI schema's paths - the public, version-stable list FastAPI itself serves at
/openapi.json - together with every flat route's path, and it says which it read. A census that reads
nothing is returned as None, never as an empty set, so a caller cannot report "not mounted" from a reading
that failed.
"""
from __future__ import annotations

from typing import Any, Dict, Optional, Set, Tuple


def mounted_paths() -> Tuple[Optional[Set[str]], Dict[str, Any]]:
    """(paths or None, census). None means the census could not be read - NOT that nothing is mounted."""
    census: Dict[str, Any] = {"flat_paths": 0, "schema_paths": 0, "paths": 0, "error": None}
    try:
        from agentic_core.app_mvp import app
    except Exception as exc:  # the app could not be imported, so nothing can be said about its routes
        census.update(error=f"the app could not be imported: {type(exc).__name__}: {exc}",
                      basis="NOT ASSESSABLE - the route census could not be read")
        return None, census
    flat = {p for p in (getattr(r, "path", "") for r in getattr(app, "routes", []) or []) if p}
    schema: Set[str] = set()
    try:
        schema = set(((app.openapi() or {}).get("paths") or {}).keys())
    except Exception as exc:
        census["error"] = f"the OpenAPI schema could not be built: {type(exc).__name__}: {exc}"
    paths = flat | schema
    census.update(flat_paths=len(flat), schema_paths=len(schema), paths=len(paths))
    if not paths:
        census["basis"] = ("NOT ASSESSABLE - the route census read zero paths, which means the reading failed, "
                           "not that nothing is mounted")
        return None, census
    census["basis"] = (f"{len(paths)} distinct paths: the OpenAPI schema's {len(schema)} plus the "
                       f"{len(flat)} flat routes' paths (a route hidden from the schema is counted if flat)")
    return paths, census


#  ══ W1719 (merged round M12; FU-1972, P4.1) - THE ISOLATION CENSUS ═══════════════════════════════════════════════════
#  Every mounted route keyed on a record id - a path parameter, or a field of a write's body or query that names a
#  record - is classified, so a new one with no class fails the census (test_w1719_):
#  DRIVEN   - test_w1719_ holds a recipe that makes the first person's record of that kind through the real routes;
#             the second person's call with the first person's id is driven and answered as for an id that names no
#             record (the same status; when both are 200, the same body once the id and per-call fields are read out);
#  CATALOGUE - the parameter is a published catalogue's key, not a person's record (each says whose catalogue);
#  PLATFORM - the record is the platform's own, read by every account by design (each says the ruling or row);
#  ENTITY   - an entity's id, driven as a second person by test_w1075_ (reused, never duplicated: GET and POST);
#  RETIRED  - the route answers 410 to everyone;
#  NOT_DRIVEN_YET - a person's record whose recipe is not built yet: named, with the date, by one registered P4.1 row
#             (by title: NOT_DRIVEN_ROW), never marked CATALOGUE or PLATFORM to pass.
#  The census is a reading: it drives nothing; the guard drives the DRIVEN kinds. Module-level state shared across the
#  process is listed in agentic_core/retention.py's PROCESS_MEMORY (one list, read by the register and by this census).
DRIVEN, CATALOGUE, PLATFORM, ENTITY, RETIRED, NOT_DRIVEN_YET = (
    "DRIVEN", "CATALOGUE", "PLATFORM", "ENTITY", "RETIRED", "NOT_DRIVEN_YET")
#  test_w1075_'s entity parameters (its ENTITY set and its rule: "vsb" in the name, or ending in entity_id)
ENTITY_PARAMS = {"vsb_id", "entity_id", "twin_id", "scope", "vid", "from_vsb", "to_vsb", "parent_id", "target_vsb",
                 "vsb", "entity", "parent_vsb", "child_vsb", "source_vsb", "target_id", "client_vsb", "provider_vsb"}
NOT_DRIVEN_ROW = ("The isolation census names routes keyed on a person's record that no recipe drives yet as a second "
                  "person")
_DATED = "not driven yet (2026-11-29): no recipe makes the first person's record of this kind in test_w1719_"
_REVIEW = ("the review register's tier and a reviewer agent's calibration are the platform's own, shown to every "
           "account before a tool is used (OWNER RULING 2026-10-12, P5.15 RELEASE; W925)")
KINDS = {
    #  DRIVEN (test_w1719_'s RECIPES make each)
    "project_id": (DRIVEN, "a person's project"),
    "deliverable_id": (DRIVEN, "a person's deliverable"),
    "claim_id": (DRIVEN, "a person's support claim"),
    "hold_id": (DRIVEN, "a person's held care score (W1718)"),
    "file_id": (DRIVEN, "a person's upload"),
    "record_id": (DRIVEN, "a person's GMP record (W1713)"),
    "cca_id": (DRIVEN, "a person's change request"),
    "ticket_id": (DRIVEN, "a person's support ticket"),
    "treaty_id": (DRIVEN, "a treaty draft a person made (kept in process memory: retention.PROCESS_MEMORY)"),
    "session_id": (DRIVEN, "a person's avatar session"),
    "mark": (DRIVEN, "the tick a person gave on one request (kept in process memory: retention.PROCESS_MEMORY)"),
    #  W1777, W1778 (merged round M33) - the teaching circle (hold H28): test_w1719_'s recipes make each as a learner
    "assignment_id": (DRIVEN, "a learner's assignment in the teaching circle (W1777)"),
    "share_id": (DRIVEN, "a learner's share with their circle's educator, a shared recording among them (W1778)"),
    "note_id": (DRIVEN, "a learner's private pinned note (W1778)"),
    #  CATALOGUE
    "surah_number": (CATALOGUE, "the Quran's surah number: the published mushaf's order (the Tanzil text, W1730)"),
    "ayah_number": (CATALOGUE, "an ayah's number within its surah, in the same published text"),
    "kind": (CATALOGUE, "a statute's type in the legislation.gov.uk address (W1722)"),
    "year": (CATALOGUE, "a statute's year in the legislation.gov.uk address (W1722)"),
    "number": (CATALOGUE, "a statute's number in the legislation.gov.uk address (W1722)"),
    "section": (CATALOGUE, "a statute's section in the legislation.gov.uk address (W1722)"),
    "base_path": (CATALOGUE, "a GOV.UK guidance page's published path (W1724)"),
    "citation": (CATALOGUE, "a judgment's neutral citation, as the National Archives publishes it (W1807)"),
    "stage": (CATALOGUE, "a review gate's stage name, one of the gate's fixed stages (with its entity's id)"),
    "name": (CATALOGUE, "a website page's name, one of the entity site's fixed pages (with its entity's id)"),
    "feature": (CATALOGUE, "a child mode feature's name, one of child_accounts' fixed features (W1958)"),
    "template_id": (CATALOGUE, "a legal template's id in the Law generator's fixed templates (legal/specialist.py)"),
    #  PLATFORM
    "tool": (PLATFORM, _REVIEW),
    "agent": (PLATFORM, _REVIEW),
    "lesson_id": (PLATFORM, "a lesson of the delivery method register (docs/DELIVERY_METHOD.json): the platform's "
                            "own method, read by every account (W1795, the method door)"),
}
#  the parameters a route names a person's record by that no recipe drives yet: every one is NOT_DRIVEN_YET, under
#  NOT_DRIVEN_ROW (one P4.1 row by title)
for _k in ("aid", "cid", "run_id", "uid", "defect_id", "listing_id", "sid", "proposal_id", "rid", "user_id",
           "resource_id", "specialist_id", "output_id", "scholar_id", "feedback_id", "artefact_id", "oid", "eid",
           "agent_id", "handoff_id", "partner_id", "model_id", "allocation_id", "key_id", "username", "genome_id",
           "transfer_id", "device_id", "mode_id", "child", "creator_id", "creation_id", "id", "ai_assistant_id",
           "item_id", "agreement_id", "signatory_id", "sender_id", "objective_id", "engine_id", "genome_a_id",
           "genome_b_id", "row_id", "round_id", "recommendation_id", "swarm_id", "holding_id", "node_id",
           "artifact_id", "intent_id", "consumption_id", "journey_id"):
    KINDS.setdefault(_k, (NOT_DRIVEN_YET, _DATED))
#  M11's seats (agentic_core/api/people.py, built in M11, in review): PUT /api/v1/people/{vsb_id}/seats/{seat_id}/fill
KINDS["seat_id"] = (NOT_DRIVEN_YET, _DATED + " (a seat of M11's, built in M11, in review: an entity's PUT, which "
                                             "test_w1075_ does not drive)")
#  M18 (W1745, W1758, W1802) - a person's kept question (its kept id) and a person's week entry: each is driven as a
#  second person by its own round's guard (test_w1745_ L2, test_w1758_ L4, test_w1802_ L2: the same 404 as an id that
#  names nothing), not by this census's recipes, so they rest on NOT_DRIVEN_ROW here
KINDS["rowid"] = (NOT_DRIVEN_YET, _DATED + " (a person's kept question on a domain page: test_w1745_ and test_w1758_ "
                                           "drive it as a second person)")
KINDS["entry_id"] = (NOT_DRIVEN_YET, _DATED + " (a person's record of their week, held by hold H07: test_w1802_ "
                                              "drives it as a second person and as an administrator)")
KINDS["page"] = (CATALOGUE, "a domain page's id, one of the five fixed pages agentic_core/api/kept.py serves (W1758)")
#  W1804 (P5.9 clause 2) - an invoice between two entities: scoped to the issuer's and the payer's owners (a second
#  person is answered as for no invoice, 404, driven by test_w1804_), not yet by test_w1719_'s recipes
KINDS["invoice_id"] = (NOT_DRIVEN_YET, _DATED + " (an invoice of W1804's: its GET, PUT and POSTs answer a second "
                                                "person 404, driven by test_w1804_)")
#  M44 (W1828, W1829) - the circle's extras, held (hold H28 and the extras' own): each driven as a second person by
#  its round's guard (the same 404 as an id that names nothing, and nothing changed), not yet by test_w1719_'s recipes
KINDS["word_note_id"] = (NOT_DRIVEN_YET, _DATED + " (a note the circle's educator pinned to a word for one learner: "
                                                 "test_w1828_ drives its delete as a second person)")
KINDS["event_id"] = (NOT_DRIVEN_YET, _DATED + " (a judged event of one circle: test_w1829_ drives its open, entry and "
                                             "marks as a second person)")
#  W1905 (P6.3 clauses 1 and 6) - a named author's lesson and a learner's explanation request: each driven as a second
#  person by test_w1719_'s recipes (the first author's draft, the first learner's request)
KINDS["qep_lesson_id"] = (DRIVEN, "a named author's lesson (W1905): the first author's draft is driven, and a second "
                                  "person's token reads and edits none of it; a version a scholar on the roster "
                                  "approved is read by every account the lessons' hold opens to, by design")
KINDS["explanation_request_id"] = (DRIVEN, "a learner's request for an explanation of a passage (W1905)")
#  W1906 (P6.3 clauses 2, 7) - a course's record of completion is the caller's own, driven as a second person by
#  test_w1719_'s recipe (the first learner's completion of a course); a track page names one of four fixed tracks
KINDS["course_id"] = (DRIVEN, "a course, a track's course (W1906): its record of completion is made from the caller's "
                              "own completions only; a second person's token reaches no record of the first's")
KINDS["track_id"] = (CATALOGUE, "one of the four fixed tracks of religious_domain/authored_lessons/tracks.py (W1906): "
                                "the same page for every account the hold opens for, with the caller's own completions")
#  W1918 (P6.9) - immersive learning (hold H16): a letter of the fixed 28-letter list and a place of the palace's fixed
#  loci are published alike to every learner the hold opens for; a learner's memory palace is their own, driven as a
#  second person by test_w1719_'s recipe (the first learner's palace)
KINDS["letter_id"] = (CATALOGUE, "one of the 28 letters of docs/ARTICULATION_LETTERS.json (W1918): the fixed list, "
                                 "published to every learner the hold opens for; a letter's teaching shows only as a "
                                 "scholar on the roster approved it")
KINDS["locus_id"] = (CATALOGUE, "one of the memory palace's fixed loci (religious_domain/immersive/palace.py ROOMS, "
                                "W1918), the same places in every learner's palace")
KINDS["palace_id"] = (DRIVEN, "a learner's memory palace (W1918): private to them; a second person's token reads, "
                              "places in and clears none of it, answered as an id that names no palace")
#  W1919 (P6.9 clause 2; merged round G53) - a setting of the fixed list (the historical settings and the virtual mosque)
KINDS["setting_id"] = (CATALOGUE, "one of the settings of docs/IMMERSIVE_SETTINGS.json (W1919): the fixed list, published "
                                  "to every learner the hold opens for; a setting shows only as a scholar on the roster "
                                  "approved its exact form, its narrative sourced paragraph by paragraph")
#  W2004 (P7.5, merged round N03) - RULED: a commission is the platform's record of what the loop is asked to do, not a
#  person's. No route proposes one (the Sovereign Evolution Office and the Appraisal Cell file them in-process, in the
#  platform's scope); an entity's scope opens with W2013, whose round drives it as a second person
#  W2111 (merged round A06, P8.10) - ATS's standing approvals and circuits: an administrator's routes (the ops router's
#  mount) whose ids name the platform's own action kinds and circuits, never a person's record
_OPS2111 = ("the platform's own: an action kind of ATS's registry or a circuit of its retry-storm breaker (W2111); "
            "an administrator's route only (the ops router is mounted with require_admin)")
KINDS["circuit_id"] = (PLATFORM, _OPS2111)
#  CHANGED ON PURPOSE (2026-12-12, merged round G07, W2013; P7.14): an entity's founder opens commissions over the
#  entity's own records (POST .../commissions/entity/{vsb_id}, ENTITY's), so a commission id can name a person's record:
#  DRIVEN now, by test_w1719_'s recipe (A's entity's commission read, moved and traced as B) and test_w2013_'s census
KINDS["commission_id"] = (DRIVEN, "a commission (W2004): the platform's, read and moved by an administrator and the "
                                  "loop's principals; an entity's (W2013), by its founder only - every other account, "
                                  "an administrator who is not its founder among them, meets the answer of an id that "
                                  "names nothing (test_w1719_ and test_w2013_ drive it as a second person)")
#  W3325, W3326 (merged round G35; P17.25, P17.26) - the Agentic Commerce facade's records: a person's checkout session
#  (its buyer's, or the agent's that prepared it for them), a person's order (its buyer's, and its merchant entity's
#  owner's) and a dispute on it: each DRIVEN by test_w1719_'s recipes (A's record, reached as B, answered as no record)
KINDS["checkout_session_id"] = (DRIVEN, "a person's Agentic Commerce checkout session (W3325)")
KINDS["order_id"] = (DRIVEN, "a person's Agentic Commerce order, its buyer's and its merchant entity's owner's (W3326)")
KINDS["dispute_id"] = (DRIVEN, "a person's dispute on their Agentic Commerce order (W3326)")
#  G97 (FU-2789, FU-2911; P17.21) - an A2A task a peer sent with a view: it waits for one person (its entity's owner,
#  or an administrator for a task of no entity), and its view and its one acting button answer that person alone
KINDS["task_id"] = (DRIVEN, "an A2A task a peer sent with a view (G97): its entity's owner's, or an administrator's for "
                             "a task of no entity; anyone else is answered as for no task")
#  one route's own class, where it is not its parameter's (each with why)
ROUTE_CLASS = {
    ("POST", "/api/v1/ops/approvals"): (PLATFORM, _OPS2111),
    ("DELETE", "/api/v1/kept/{page}/{rowid}"): KINDS["rowid"],
    #  W1804 - raising an invoice: the issuer's entity id is in the body (a second person is answered 404 as for no
    #  entity, driven by test_w1804_); contract_id is a label the invoice carries, never read as a record
    ("POST", "/api/v1/economy/invoices"): (NOT_DRIVEN_YET, _DATED + " (W1804's raise: the issuer's entity in its body)"),
    ("GET", "/api/v260/user/preferences"): (RETIRED, "W692: retired, 410 to everyone (USER_PREFERENCES_ROUTE_RETIRED)"),
    ("GET", "/api/v260/user/recommendations"): (RETIRED, "W692: retired with the preferences route, 410 to everyone"),
    ("POST", "/api/v260/user/activity"): (RETIRED, "W692: retired with the preferences route, 410 to everyone"),
    #  G99 (FU-3069) - a voice is heard by the local transcriber alone (POST /api/v1/describe/voice)
    ("POST", "/api/v1/avatar/transcribe"): (RETIRED, "G99: retired, 410 to everyone (AVATAR_TRANSCRIBE_RETIRED)"),
}
#  F03 (W1972; W2502's brief) - THE DIGITAL TWIN STORE IS ITS OWNERS': its five routes (agentic_core/api/digital_twin.py).
#  The three keyed on a twin's id (a read, a scenario, an optimisation) are DRIVEN by test_w1719_'s "model_id" recipe (a
#  twin the first person made, read, simulated and optimised as the second person); the parameter's other routes keep
#  model_id's own class. A route here carries its kind as a third member, so the drive finds its recipe.
TWIN_ROUTES = (("GET", "/api/v1/twin/models"), ("POST", "/api/v1/twin/model"), ("GET", "/api/v1/twin/models/{model_id}"),
               ("POST", "/api/v1/twin/simulate"), ("POST", "/api/v1/twin/optimise"))
_TWIN_WHY = ("a person's digital twin (W1972): another person's id is answered 404 as an id that names no twin, and "
             "nothing is written into it")
for _m, _p in TWIN_ROUTES[2:]:
    ROUTE_CLASS[(_m, _p)] = (DRIVEN, _TWIN_WHY, "model_id")
#  G55 (W1925, P6.14 clause 1) - a stage-2 run kept on a twin (body model_id): the caller's own twin only, another's
#  answered as an id that names no twin and nothing written into it; driven by test_w1719_'s "model_id" recipe
ROUTE_CLASS[("POST", "/api/v1/twin/stage2")] = (DRIVEN, _TWIN_WHY, "model_id")
#  ══ F04 (W1974; found-row round, 2026-12-05) - EVERY KIND THE CENSUS NAMES IS DRIVEN OR RULED ══════════════════════
#  NOT_DRIVEN_YET is left with no kind: each kind named under NOT_DRIVEN_ROW has a recipe in test_w1719_ (the first
#  person's record made through the real routes, every route of the kind driven as the second person), or a ruling
#  below that says why it is no person's record a second person could reach (an administrator's route, a label no
#  route reads as a record, a number read only inside the caller's own record). A route whose path parameter names a
#  different record from its parameter's kind carries its own kind (a third member), and PARAM_OF names the path
#  parameter that kind fills.
_ADMIN = "an administrator's route only (require_admin): every other account is refused 403 whatever the id, before "
_F04_DRIVEN = {
    "aid": "a person's agreement record (W1084): another's is answered as an id that names no agreement",
    "asset_aid": "a person's asset record, held under one of their agreements (W1749)",
    "agreement_id": "the agreement a new asset is held under: the caller's own, or none",
    "oid": "an objective in the plan of a person's entity (business_plan._reach_or_404)",
    "cid": "a person's resource composition (resource_fabric._require_design_access)",
    "contract_cid": "a contract between two entities, reached by either side's owner (W1974: a stranger meets the "
                    "unknown id's sentence)",
    "invoice_id": "an invoice between two entities (W1804), the issuer's and the payer's owners'",
    "kept_rowid": "a person's kept question on a domain page (W1758): the interaction log's row of their own",
    "rowid": "a person's kept question at the law page (W1745)",
    "transfer_id": "a transfer between two entities, the sender's owner's",
    "vsb_id": "an entity's PUT (its profile; a seat's fill): another person's entity is answered as none",
    "intent_id": "a person's Horizon intent record (horizon/kernel.py)",
    "journey_id": "a person's Genesis journey (W1736): another's is read as a journey with no record",
    "allocation_id": "a Capital Fund allocation to a person's entity (capital_fund.py)",
    "proposal_id": "a governance proposal on a person's project (projects/api.py)",
    "listing_id": "a person's held or draft marketplace listing (an active listing is advertised to every account)",
    "key_id": "an API key on the caller's own account",
    "rid": "a learner's avatar ratification (avatars/core/ratifications.py)",
    "user_id": "a person's account name keying their wallet and ratifications (W1974: another's wallet is answered "
               "as an id with no ledger)",
    "uid": "a learner's own practice records (W848's _learner_key: an id not the caller's is not found)",
    "guardian_child": "a guardian's child account (W1958): another guardian's child is answered as none",
    "event_id": "a judged event of one circle (W1829), driven as a review account in no circle",
    "word_note_id": "a note the circle's educator pinned to a word for one learner (W1828)",
    "entry_id": "a person's record of their week (W1802, held: hold H07)",
    "artefact_id": "the deliverable a support claim names (the claim's artefact_id)",
}
_F04_DRIVEN.update({
    "sid": "a person's saved swarm cascade (resource_fabric._require_design_access)",
    "spec_sid": "a person's kept specification (resource_fabric)",
    "swarm_id": "the person's swarm cascade a run names",
    "run_id": "a person's organisation cascade run for their entity (W1093): its proposed catalogue and its delivery",
    "forge_run_id": "a person's forge run (W1974: stamped with its maker)",
    "composition_run_id": "a person's composition run (W324), read by the instrument cell's verify",
    "output_id": "a person's synthesis output (W887)",
    "agent_id": "a person's agent registration in the hub, one file per account (W1703)",
    "handoff_id": "a hub work-order a person filed (W1703)",
    "sender_id": "the sender label of a hub message: only the caller's own registration is touched (W1703)",
    "defect_id": "a QMS defect a person filed (vbs_systems._require_defect_access)",
    "artifact_id": "a document version line in the DCMS ledger",
    "partner_id": "a partnership application (partnerships.framework, process memory)",
    "id": "a realm a person created (v290/realms.py)",
})
#  W3129 and W3104 (merged round G08) - a migration mandate is its representative's own (another person's answered as
#  an unknown id); an access grant is answered only to its grantee, the customer it concerns and the Board: test_w1719_'s
#  recipes make each as the first person and drive every route of the kind as the second
_F04_DRIVEN["mandate_id"] = "a person's migration mandate (W3129, P16.1): another's is answered as an unknown id"
_F04_DRIVEN["grant_id"] = ("an administrator's access grant to a customer business's records (W3104, P16.33): consented, "
                           "reviewed or revoked only by its customer, the Board or its grantee; anyone else meets the "
                           "unknown grant's answer")
#  review 2 of G21 (W3313): an AG-UI run is its owner's own (data/agui/<owner>/, read through adapter._reach): its
#  three routes name it {run_id}, which the census otherwise reads as an organisation cascade run (W1093), so the
#  drive gave B a cascade run's id that no AG-UI route holds; test_w1719_'s "agui_run_id" recipe makes A's run
_F04_DRIVEN["agui_run_id"] = ("a person's own AG-UI run (W3313): kept in its owner's folder; another account's run, "
                              "another entity's and an id naming nothing are one 404")
for _k, _w in _F04_DRIVEN.items():
    KINDS[_k] = (DRIVEN, _w)
PARAM_OF = {"asset_aid": "aid", "contract_cid": "cid", "kept_rowid": "rowid", "guardian_child": "child",
            "spec_sid": "sid", "forge_run_id": "run_id", "composition_run_id": "run_id",
            "agui_run_id": "run_id"}
KINDS.update({
    "username": (PLATFORM, _ADMIN + "the users store is read (POST /api/v1/auth/users/{username}/revoke, W1672)"),
    #  G176 (FU-3489) - the person who complained reads theirs by a reference and a key in the body, never by an address
    "complaint_reference": (PLATFORM, "a complaint anyone made about how their data is used: " + _ADMIN + "the store is read "
                                      "(api/data_complaints.py)"),
    "scholar_id": (PLATFORM, "the scholar roster is the platform's own record, read by every account at "
                             "GET /api/v1/scholar-review/status; only an administrator adds or retires a scholar, and "
                             "a decision is entered only by the account whose username is the scholar_id (W1905)"),
    "signatory_id": (PLATFORM, "the GMP QA signatory roster is the platform's own, engaged by the Owner: " + _ADMIN +
                               "the roster is read (science.py)"),
    "item_id": (PLATFORM, "a label the caller names for a checkout line, sent to the payment provider as the product's "
                          "name: no record is read or written under it (v310/payments.py create-session)"),
    "consumption_id": (PLATFORM, "the Owner's own fields on a run's record: " + _ADMIN + "the store is read "
                                 "(horizon.py owner-field; REVIEWER_REFUSED)"),
    "creation_id": (PLATFORM, "a product's name typed into a plan's prompt: nothing is stored or looked up under it, "
                              "and the route takes no record (v310/business.py generate-plan)"),
    "resource_id": (CATALOGUE, "a resource of the fabric's fixed registry (resource_fabric._BY_ID), the same for every "
                               "account"),
    "node_id": (PLATFORM, "a federation node's label the caller types: spawn-twin reads no record by it; the "
                          "registration it is kept in (federation_twins.json) is stamped with its maker and listed "
                          "only to them and an administrator (review 1 of W1974: every account listed every label)"),
    "engine_id": (CATALOGUE, "a cognitive engine's name in the fixed engine registry (cognitive._ENGINE_REGISTRY)"),
    "row_id": (PLATFORM, "a row of docs/FOLLOWUPS.json, the platform's own register read from the repository"),
    "recommendation_id": (CATALOGUE, "one of the Appraisal Cell's fixed recommendation names, computed over the "
                                     "platform's own plan and register (method.py)"),
    "mode_id": (CATALOGUE, "one of the four fixed modes (integration_surface._MODES)"),
    "genome_id": (PLATFORM, "the entity genome is the platform's own DNA: the whole genome router is an "
                            "administrator's (app_mvp: dependencies=[_require_admin], W505), 403 to every other account"),
    "genome_a_id": (PLATFORM, "the entity genome is the platform's own DNA: the whole genome router is an "
                              "administrator's (app_mvp: dependencies=[_require_admin], W505)"),
    "device_id": (PLATFORM, "no device record exists: the label is echoed and the telemetry is the platform's own "
                            "organism state, the same for every account (integration_surface.py)"),
})
ROUTE_CLASS.update({
    ("POST", "/api/v1/economy/invoices"): (ENTITY, "raising an invoice is keyed on the issuer's entity in its body "
                                                   "(issuer_vsb), which test_w1075_ drives as a POST with another "
                                                   "person's entity; contract_id is a label, never read as a record"),
    ("DELETE", "/api/v1/kept/{page}/{rowid}"): (DRIVEN, _F04_DRIVEN["kept_rowid"], "kept_rowid"),
    ("POST", "/api/v191/evolution/proposals/{proposal_id}/approve"): (
        PLATFORM, "an evolution proposal changes the platform itself, decided by an administrator only (require_admin)"),
    ("POST", "/api/v191/evolution/proposals/{proposal_id}/reject"): (
        PLATFORM, "an evolution proposal changes the platform itself, decided by an administrator only (require_admin)"),
    ("POST", "/api/v1/avatar/ratifications/{rid}/cosign"): (
        PLATFORM, "the Owner's co-signature of a learner's approval of a high-impact mode: " + _ADMIN + "it is read"),
    ("POST", "/api/v1/law/matter/artefacts/{artefact_id}/approve"): (
        PLATFORM, "the Owner's own legal matter's filing-shaped artefact, approved by the administrator only "
                  "(require_admin) and served only on the Owner's own install (W1742)"),
    ("POST", "/api/v1/support/accessibility-reports/{report_id}/answered"): (
        PLATFORM, "closing a barrier someone reported is the administrator's: " + _ADMIN + "the store is read; the report "
                  "names no account (G185)"),
    ("POST", "/api/v200/contribute/feedback/{feedback_id}/triage"): (
        PLATFORM, "triaging feedback is the administrator's inbox action: " + _ADMIN + "the store is read"),
    ("PUT", "/api/v1/economy/{vsb_id}/profile"): (DRIVEN, _F04_DRIVEN["vsb_id"], "vsb_id"),
    ("GET", "/api/v1/resources/specifications/{sid}"): (DRIVEN, _F04_DRIVEN["spec_sid"], "spec_sid"),
    ("POST", "/api/v1/forge/runs/{run_id}/rerun"): (DRIVEN, _F04_DRIVEN["forge_run_id"], "forge_run_id"),
    ("GET", "/api/v1/agui/runs/{run_id}/events"): (DRIVEN, _F04_DRIVEN["agui_run_id"], "agui_run_id"),
    ("POST", "/api/v1/agui/runs/{run_id}/stop"): (DRIVEN, _F04_DRIVEN["agui_run_id"], "agui_run_id"),
    ("POST", "/api/v1/agui/runs/{run_id}/resume"): (DRIVEN, _F04_DRIVEN["agui_run_id"], "agui_run_id"),
    ("POST", "/api/v1/resources/cell/verify"): (DRIVEN, _F04_DRIVEN["composition_run_id"], "composition_run_id"),
    #  G20 (W2508, W3006) - the model lifecycle's writes carry approval_id in their body: the id of a W2111 Change
    #  Control approval, checked by claim_exact (a person's decision, the exact digest, single use), never a person's
    #  record read by it; each route is the administrator's (require_admin) over the platform's own models
    **{("POST", f"/api/v1/native-ai/lifecycle/{_w}"): (
        PLATFORM, "the platform's own model lifecycle, an administrator's write (require_admin); its approval_id names a "
                  "W2111 approval that claim_exact checks, not a person's record (G20)")
       for _w in ("evaluate", "promote", "retire", "reinstate")},
    ("GET", "/api/v1/native-ai/baseline/{run_id}"): (
        PLATFORM, "a behavioural baseline is the platform's own measurement of a serving tier: only an administrator "
                  "runs one, and every account lists them (native_ai.py)"),
    ("POST", "/api/v1/native-ai/baseline/{run_id}/reproduce"): (
        PLATFORM, "a platform baseline's re-run: " + _ADMIN + "it is read (native_ai.py, dependencies=_ADMIN)"),
    ("POST", "/api/v1/swarm/cascade"): (ENTITY, "the objective is looked up only inside the plan of the body's scope, "
                                                "an entity's id that test_w1075_ drives as a POST (AS_NAMED)"),
    ("PUT", "/api/v1/people/{vsb_id}/seats/{seat_id}/fill"): (DRIVEN, _F04_DRIVEN["vsb_id"], "vsb_id"),
    #  W2202 (merged round R02, P9.3) - a seat's state, changed by the entity's owner only: driven as F04 drives the
    #  fill, by test_w1719_'s "vsb_id" recipe (the second person's PUT on the first person's entity answered as none);
    #  POST .../seats/{seat_id}/leave names the entity in its path, so it is ENTITY's (test_w2202_ drives it too)
    ("PUT", "/api/v1/people/{vsb_id}/seats/{seat_id}/fill/state"): (DRIVEN, _F04_DRIVEN["vsb_id"], "vsb_id"),
    #  W2411 (merged round G14; P11.19 clause 2): the entity's own accent, its owner's edit; another person's entity is
    #  answered as none before the body is read (test_w1719_'s "vsb_id" recipe drives it)
    ("PUT", "/api/v1/vsb/{vsb_id}/design"): (DRIVEN, _F04_DRIVEN["vsb_id"], "vsb_id"),
})
#  W2204 (merged round R03, P9.4) - AN ENTITY'S CHANNELS AND MESSAGES (agentic_core/api/comms.py). Every route names the
#  entity in its path, so its GETs and POSTs are ENTITY's (test_w1075_ drives them as a second person). The two PUTs, a
#  message's edit and the caller's own read marker, are keyed on a channel id and a message id inside an entity: a
#  caller who is not a member of the entity now is answered before either id is read, exactly as for an id that names
#  nothing, so test_w1719_ drives them by its "vsb_id" recipe (the second person's PUT on the first person's entity);
#  test_w2204_ drives every channel route with a member's channel and message ids as the other entity's owner, an
#  administrator with no seat, an ended holder and a child's account, byte for byte against ids that name nothing
_COMMS_WHY = ("a channel's or a message's id inside an entity (W2204): a caller who is not a member of the entity now "
              "is answered before either id is read, exactly as for an id that names nothing; test_w2204_ drives the "
              "channel and message ids themselves")
KINDS["channel_id"] = (DRIVEN, _COMMS_WHY)
#  W2205 (merged round R04, P9.5) - A NOTICE (agentic_core/api/notifications.py): its id is looked for only in the
#  caller's own file, so another person's id is answered exactly as an id that names nothing; test_w1719_'s "notice_id"
#  recipe makes the first person's notice and drives the read and the acknowledgement as the second (test_w2205_ L3 too)
KINDS["notice_id"] = (DRIVEN, "a person's own notice (W2205): looked for only in the caller's own notices file")
#  W2104 + W2105 (merged round A03) - ATS's alerts and the Owner's morning brief (agentic_core/api/ops.py): the platform's
#  own records, under a router mounted with the administrator's dependency
KINDS["alert_id"] = (PLATFORM, _ADMIN + "an alert is read (the ops router: dependencies=[_require_admin], W2101); an "
                               "alert is the platform's own record of a probe or an event, naming ids and counts only")
KINDS["day"] = (PLATFORM, _ADMIN + "a brief is read (the ops router, W2101); a UK date naming the platform's own brief")
#  G06 (W2106, W2108; merged round absorbing A04 and A05) - ATS's incidents and problems (agentic_core/api/ops.py): the
#  platform's own records, under the router mounted with the administrator's dependency; they name service ids, failure
#  classes and record ids, never a person's words
KINDS["incident_id"] = (PLATFORM, _ADMIN + "an incident is read or moved (the ops router: dependencies=[_require_admin], "
                                           "W2101); an incident is the platform's own record of a failure class")
KINDS["problem_id"] = (PLATFORM, _ADMIN + "a problem is moved (the ops router, W2101); a problem is the platform's own "
                                          "record of a recurring failure class")
#  G18 (W2117) - VERIFYING AN ENTITY'S APPLIED FIX (agentic_core/api/ops.py): under the ops router mounted with the
#  administrator's dependency; ops/actions.verify_fix answers anyone the entity's owner check or admin_reach does not
#  allow as for an offer that names nothing, before the offer is read further
ROUTE_CLASS[("POST", "/api/v1/ops/fixes/{offer_id}/verify")] = (
    PLATFORM, _ADMIN + "an entity's applied fix is verified (the ops router: dependencies=[_require_admin], W2117); an "
                       "offer is ATS's own record of a platform-verified fix offered to one entity, and verify_fix "
                       "answers an administrator admin_reach does not allow as for an unknown offer")
#  merged round G88 (FU-2941, FU-2841) - two acts keyed on the platform's own records: a typed recovery action queued
#  by its action kind and a standing approval's id (the ops router, mounted with the administrator's dependency), and
#  an administrator's move of a peer (the one list of outside callers, W3302): the administrator's own account only,
#  and a peer that lists an entity another account owns is answered as a peer not listed, before anything is moved
ROUTE_CLASS[("POST", "/api/v1/ops/recover")] = (
    PLATFORM, _ADMIN + "a typed recovery action is queued (the ops router: dependencies=[_require_admin], G88): its "
                       "action id names ATS's registry and its approval id a Change Control record, never a person's")
ROUTE_CLASS[("POST", "/api/v1/interop/centre/peers/{peer_id}/move")] = (
    PLATFORM, "a peer is the platform's own record of an outside caller (the one list, W3302); moved only by an "
              "administrator's own account (G88), and a peer listing an entity another account owns is answered as one "
              "not listed")
#  W2205 (the brief W2207) - AN ENTITY'S MEETINGS (routes in agentic_core/api/org.py): GETs and POSTs name the entity, so
#  they are ENTITY's (test_w1075_); the PUTs are driven by the "vsb_id" recipe as the channels' are (a caller who is not a
#  member is answered before a meeting or item id is read); test_w2207_ drives the meeting ids themselves
_MEET_WHY = ("a meeting's or an agenda item's id inside an entity (W2207): a caller who is not a member of the entity now "
             "is answered before either id is read, exactly as for an id that names nothing; test_w2207_ drives the "
             "meeting ids themselves")
KINDS["meeting_id"] = (DRIVEN, _MEET_WHY)     # an agenda item's id is classed by the route (KINDS["item_id"] is a
                                               # checkout line's, PLATFORM, and stays so)
for _p in ("/api/v1/org/{vsb_id}/meetings/{meeting_id}", "/api/v1/org/{vsb_id}/meetings/{meeting_id}/rsvp",
           "/api/v1/org/{vsb_id}/meetings/{meeting_id}/agenda/{item_id}/notes"):
    ROUTE_CLASS[("PUT", _p)] = (DRIVEN, _MEET_WHY, "vsb_id")
#  G17 (W2209) - AN ENTITY'S KNOWLEDGE RECORD (routes in agentic_core/api/org.py): its GETs and POSTs name the entity
#  (ENTITY's, test_w1075_); its PUT (a new version) is driven by the "vsb_id" recipe as the meetings' PUTs are (a caller
#  who is not a member now is answered before the record's id is read); test_w2209_ drives the record ids themselves
ROUTE_CLASS[("PUT", "/api/v1/org/{vsb_id}/knowledge/{record_id}")] = (
    DRIVEN, ("a knowledge record's id inside an entity (W2209): a caller who is not a member of the entity now is "
             "answered before the id is read, exactly as for an id that names nothing; test_w2209_ drives the record "
             "ids themselves"), "vsb_id")
KINDS["message_id"] = (DRIVEN, _COMMS_WHY)
for _p in ("/api/v1/org/{vsb_id}/channels/{channel_id}/messages/{message_id}",
           "/api/v1/org/{vsb_id}/channels/{channel_id}/read"):
    ROUTE_CLASS[("PUT", _p)] = (DRIVEN, _COMMS_WHY, "vsb_id")
for _p in ("/api/v1/qep/children/challenge/{child}/practised", "/api/v1/qep/children/challenge/{child}",
           "/api/v1/qep/children/companion/{child}", "/api/v1/qep/children/companion/{child}/feedback"):
    for _m in ("GET", "POST", "DELETE"):
        ROUTE_CLASS[(_m, _p)] = (CATALOGUE, "one of the signed-in adult's own numbered children, 1 to 9 "
                                            "(qep_children._child): the number is read only inside the caller's own "
                                            "record (_record_path), so it names no other person's record")
for _p in ("/api/v1/child-mode/guardian/{child}/feature/{feature}", "/api/v1/child-mode/guardian/{child}/keep-recordings",
           "/api/v1/child-mode/guardian/{child}/withdraw"):
    ROUTE_CLASS[("POST", _p)] = (DRIVEN, _F04_DRIVEN["guardian_child"], "guardian_child")
#  G47 (W1920, FU-2838): the guardian's view, limits, theme, portions, one-time code and hand-over, each its own
#  child's only (child_accounts._own_child): another guardian's child is answered as none, driven by test_w1719_
for _m, _p in (("GET", "/api/v1/child-mode/guardian/{child}/view"), ("POST", "/api/v1/child-mode/guardian/{child}/portions"),
               ("POST", "/api/v1/child-mode/guardian/{child}/limits"), ("POST", "/api/v1/child-mode/guardian/{child}/theme"),
               ("POST", "/api/v1/child-mode/guardian/{child}/code"),
               ("POST", "/api/v1/child-mode/guardian/{child}/hand-over")):
    ROUTE_CLASS[(_m, _p)] = (DRIVEN, _F04_DRIVEN["guardian_child"], "guardian_child")
#  G155 review 1 (FU-3471) - a safeguarding concern: the lead's own acts on the platform's safeguarding queue
for _a in ("open", "dealt-with", "reopen"):          # G162 (FU-3475): and reading one, which is recorded
    ROUTE_CLASS[("POST", f"/api/v1/child-mode/safeguarding/{{concern_id}}/{_a}")] = (PLATFORM, "the safeguarding lead's alone, at their own session: every other account, an "
                                           "administrator's or a key among them, is refused 403 before any concern is looked "
                                           "up, so none learns whether an id is held (test_fu3471_)")
for _m, _p in (("GET", "/api/v1/assets/{aid}"), ("POST", "/api/v1/assets/{aid}/evidence"),
               ("POST", "/api/v1/assets/{aid}/use")):
    ROUTE_CLASS[(_m, _p)] = (DRIVEN, _F04_DRIVEN["asset_aid"], "asset_aid")
for _a in ("accept", "decline", "cancel", "deliver", "settle"):
    ROUTE_CLASS[("POST", f"/api/v1/economy/contracts/{{cid}}/{_a}")] = (DRIVEN, _F04_DRIVEN["contract_cid"],
                                                                         "contract_cid")
#  2026-12-05 - THE PAGE FALLBACK (app_mvp's GET /{full_path:page}, mounted only when the built pages exist): its one
#  path parameter is a path of the built pages' own files, never a record's id, so a person's record is not reached
#  through it; without this a tree with a dist/ read class None here and failed test_w1719_ L1
ROUTE_CLASS[("GET", "/{full_path:page}")] = (CATALOGUE, "the page fallback: a path of the built pages' own files "
                                                        "(the same for every account), never a record's id")
#  W2302 and W2303 (merged round SC02) - THE EVIDENCE STORE'S READS: a person's source, span and claim, each read in the
#  caller's own file only; test_w1719_'s recipes make A's record through the writers (no write route exists yet)
for _p, _k, _w in (("/api/v1/science/sources/{source_id}", "source_id", "a person's source in their evidence store (W2302)"),
                   ("/api/v1/science/spans/{span_id}", "span_id", "a person's cited span in their evidence store (W2302)"),
                   ("/api/v1/science/claims/{science_claim_id}", "science_claim_id",
                    "a person's claim in their evidence store, with its links (W2303)")):
    ROUTE_CLASS[("GET", _p)] = (DRIVEN, _w, _k)
#  review 2 (G15): merged round G15's routes keyed on a person's enquiry and review run (W2310, W2312, W2313, W2319)
#  had no class, so test_w1974_ and test_w1719_ L1 read class None; each is read or acted on in the caller's own file
#  (or, for a review, by a screener its owner named), and test_w1719_'s recipes drive them as a second person
KINDS["enquiry_id"] = (DRIVEN, "a person's enquiry with its stage records, in their evidence store (W2310)")
KINDS["review_id"] = (DRIVEN, "a person's review run, reached by its owner and the screeners its owner named only "
                              "(W2312, W2313, W2319)")
#  G33 (merged round; W2323, W2326): a person's Observatory topic, read, run, scheduled and a proposal on it decided in
#  the caller's own file only (test_w1719_'s recipe drives it as a second person); a classical case of the instrument's
#  increment 2 is one of the five fixed cases of docs/instruments/cus/cases.json, the same for every account
KINDS["topic_id"] = (DRIVEN, "a person's Observatory topic, in their evidence store (W2323)")
KINDS["case_id"] = (CATALOGUE, "one of the five fixed classical cases of docs/instruments/cus/cases.json (W2326): the same "
                               "for every account, never a record's id; its run is kept in the caller's own store")
ROUTE_CLASS[("POST", "/api/v1/science/observatory/topics/{topic_id}/proposals/{proposal_id}")] = (
    DRIVEN, "a proposal a run of the person's own Observatory topic made, decided in the caller's own file only (W2323)",
    "topic_id")
#  G25 (merged round; W2314, W2320, W2321): a person's library collection and their note on a span, a dossier, and a
#  Science record's export through the deliverables route: each read, changed or taken in the caller's own file only
#  (test_w1719_'s recipes drive each as a second person); a library note and a Science record have kinds of their own,
#  since note_id and record_id already name a learner's note and a GMP record
KINDS["collection_id"] = (DRIVEN, "a person's library collection, in their evidence store (W2314)")
KINDS["dossier_id"] = (DRIVEN, "a person's dossier, in their evidence store (W2320)")
KINDS["library_note_id"] = (DRIVEN, "a person's note on a span of their library, in their evidence store (W2314)")
KINDS["science_record_id"] = (DRIVEN, "a person's Science record taken as a file (a dossier, a review's deliverable, an "
                                      "enquiry, a computation or a collection), read in their evidence store (W2321)")
PARAM_OF.update({"library_note_id": "note_id", "science_record_id": "record_id"})
#  G40 (W2327, SC15; P10.24 cl 1): Genesis's journey takes ONE enquiry or dossier id of the founder's own for stage 3
#  (evidence_id, with evidence_vsb_id its one scope), read in the caller's own file and scope only before anything is
#  composed; another person's id, or another scope's, is the unknown id's 404 (test_w1719_'s recipe drives it as B)
KINDS["evidence_id"] = (DRIVEN, "a person's own enquiry or dossier given to Genesis's stage 3, read in their evidence "
                                "store and one scope only (W2327)")
ROUTE_CLASS[("POST", "/api/v1/genesis/journey")] = (
    DRIVEN, "Genesis's journey reads the founder's own enquiry or dossier (evidence_id) in their own file and one scope "
            "(evidence_vsb_id, one of their entities, or none) only; another's is the unknown id's 404 (W2327)",
    "evidence_id")
ROUTE_CLASS[("DELETE", "/api/v1/science/library/sources/{source_id}")] = (
    DRIVEN, "a person's library source deleted in the caller's own file only (W2314)", "source_id")
ROUTE_CLASS[("POST", "/api/v1/science/library/notes/{note_id}")] = (
    DRIVEN, "a person's note on a span of their library, edited in the caller's own file only (W2314)", "library_note_id")
ROUTE_CLASS[("GET", "/api/v1/deliverables/science/{record_id}/export")] = (
    DRIVEN, "a person's Science record taken as a file, read in the caller's own file only (W2321)", "science_record_id")
#  the kinds M12's list named that no mounted route names now (W1974 read the census): taken out, so a route that names
#  one again meets class None and fails the census (test_w1719_ L1) until it is driven or ruled
for _k in [k for k, v in KINDS.items() if v[0] == NOT_DRIVEN_YET]:
    del KINDS[_k]
#  W1900 (P6.2 clause 1) - THE ADMIN CONSOLE'S ACTS ON AN ACCOUNT, BY ITS NAME (agentic_core/api/qep_admin.py): admin-only,
#  each refused to every other account before any account is looked up, so no second person learns whether a name is held
_ADMIN_CONSOLE_WHY = ("admin-only: test_w1900_ drives a user, a viewer, a reviewer and a child account as the second "
                      "person")
for _p in ("/api/v1/qep/admin/accounts/{username}/role", "/api/v1/qep/admin/accounts/{username}/suspend",
           "/api/v1/qep/admin/accounts/{username}/unsuspend",
           "/api/v1/qep/admin/accounts/{username}/second-factor/reset"):
    ROUTE_CLASS[("POST", _p)] = (DRIVEN, _ADMIN_CONSOLE_WHY, "username")
#  G46 (W1901, P6.1 clauses 3-4) - a teacher's own circle and an institution's own space: each answers a second person
#  (and another institution's people) as an id that names no record, driven by test_w1719_'s recipes and test_g46_
KINDS["circle_id"] = (DRIVEN, "a teacher's own circle (G46, W1901): another teacher's, a learner's or any other account's "
                              "token reads none of it, answered as an id that names no circle")
KINDS["institution_id"] = (DRIVEN, "an institution's own space (G46, W1901): a person who is neither its administrator "
                                   "nor its member, another institution's administrator among them, reads and changes "
                                   "none of it, answered as an id that names no institution")
#  G48 (W1902, P6.2 clause 2) - moderation's cases, decisions and appeals: a case is acted on only by its own named
#  moderator, a decision appealed only by its reporter or subject, an appeal decided only by its own (different)
#  moderator; anyone else is answered as for an id that names nothing (test_g48_administration's test_w1902_)
_MOD48 = ("moderation (G48, W1902): {what}; any other account is answered as for an id that names nothing, and a "
          "caller not on the roster is refused before anything is read")
ROUTE_CLASS[("POST", "/api/v1/qep/moderation/cases/{case_id}/decision")] = (
    DRIVEN, _MOD48.format(what="a case is decided only by the named moderator it was given to"), "moderation_case_id")
ROUTE_CLASS[("POST", "/api/v1/qep/moderation/decisions/{decision_id}/appeal")] = (
    DRIVEN, _MOD48.format(what="a decision is appealed only by its case's reporter or subject"), "moderation_decision_id")
ROUTE_CLASS[("POST", "/api/v1/qep/moderation/appeals/{appeal_id}/decision")] = (
    DRIVEN, _MOD48.format(what="an appeal is decided only by the different moderator it was given to"),
    "moderation_appeal_id")
#  G48 (W1904, P6.2 clause 5) - the translator workflow: a locale is one of a fixed list; a proposal is reviewed only by
#  the locale's named reviewer (never its translator)
_TR48 = "a locale of the translator workflow's fixed list (religious_domain/translations.py LOCALES; G48, W1904)"
ROUTE_CLASS[("GET", "/api/v1/qep/translations/{locale}/work")] = (CATALOGUE, _TR48, "locale")
ROUTE_CLASS[("POST", "/api/v1/qep/translations/{locale}/proposals")] = (CATALOGUE, _TR48, "locale")
ROUTE_CLASS[("POST", "/api/v1/qep/translations/{locale}/proposals/{proposal_id}/review")] = (
    DRIVEN, "a proposal is reviewed only by its locale's named reviewer, never its translator; anyone else is refused "
            "before it is read (G48, W1904)", "translation_proposal_id")
#  G52 (W1916, W1917; P6.8) - a live teaching session: anyone who is neither its teacher nor one of its learners, another
#  session's people among them, reads and changes none of it, answered as an id that names no session (test_g52_)
KINDS["teaching_id"] = (DRIVEN, "a live teaching session (G52, W1916): anyone who is neither its teacher nor one of "
                                "its learners reads, joins and changes none of it (its room, board, screen, lines, "
                                "materials, breakouts or records), answered as an id that names no session")
#  G49 (W1909, P6.5 clause 1) - a lesson or quiz assigned in a circle: its done mark answers a second person (another
#  learner of the circle, the educator, anyone else) as an id that names nothing, driven by test_w1719_'s recipe and
#  test_w1909_
KINDS["lesson_assignment_id"] = (DRIVEN, "a lesson or quiz assigned to one learner of a circle (G49, W1909): another "
                                         "learner's token marks none of it done, answered as an id that names nothing")
#  G56 (W1921, P6.11 clause 5) - a spend of QEP's trust: the Owner's (the administrator's) alone, refused to every other
#  account before the spend is looked up, driven by test_w1719_'s recipe and test_w1921_
KINDS["spend_id"] = (DRIVEN, "a spend of QEP's trust (G56, W1921): the administrator's alone; every other account is "
                             "answered as for an id that names no spend, before anything is read")
#  G58 (FU-2424, decision C2) - an offer of a record that is no one's: answered (confirmed or declined) only by the
#  account it was offered to; anyone else is answered as for an offer that names nothing (test_w1719_'s recipe)
_RR58 = ("an administrator's offer of a record that is no one's (G58, FU-2424): {what} only by the account it was "
         "offered to, from their own sign-in; anyone else is answered as for an id that names no offer")
ROUTE_CLASS[("POST", "/api/v1/auth/record-returns/{offer_id}/confirm")] = (
    DRIVEN, _RR58.format(what="confirmed"), "record_return_offer_id")
ROUTE_CLASS[("POST", "/api/v1/auth/record-returns/{offer_id}/decline")] = (
    DRIVEN, _RR58.format(what="declined"), "record_return_offer_id")
#  G51 (W1914, W1915; P6.7) - community: a board is named by its scope (a circle, an institution, a platform topic) and
#  read and written only by that scope's people; a post, an event and a question to a scholar live on (or are kept for)
#  their own people; anyone else is answered as for an id that names nothing (test_g51_community)
KINDS["board_id"] = (DRIVEN, "a board of one circle, institution or platform topic (G51, W1914): a person not of that "
                             "circle or institution reads and writes none of it, answered as a board that does not exist")
KINDS["post_id"] = (DRIVEN, "a post or reply on a board (G51, W1914): a person who may not read its board is answered as "
                            "for a post that does not exist")
KINDS["community_event_id"] = (DRIVEN, "an event on a board (G51, W1915): a person who may not read its board is "
                                       "answered as for an event that does not exist; its address only to those who RSVP")
#  G51 (FU-2906, the Owner's ruling of 20 Dec) - the judged events of the caller's own circle now take circle_id, the
#  circle an educator with more than one views (another educator's id answered as none, test_fu2906_); a learner is
#  answered for their own circle whatever is named, as GET /circle is. The route reads no record by that id a second
#  person could reach, so it stays driven as the event's kind (W1829), as a review account in no circle
ROUTE_CLASS[("GET", "/api/v1/qep/circle/events")] = (
    DRIVEN, "the judged events of the caller's own circle (W1829; FU-2906: circle_id names which of an educator's own "
            "circles): driven as a review account in no circle", "event_id")
KINDS["question_id"] = (DRIVEN, "a question to the rostered scholars (G51, W1915): only a scholar on the roster answers "
                                "it; anyone else is refused before it is read")
#  G70 (FU-2919, FU-2921) - an invitation to express interest in QEP (the invited adult's alone) and a movement between
#  QEP's trust and the Workstation (the administrator's alone), driven by test_g70_
KINDS["invite_id"] = (DRIVEN, "an invitation to express interest in QEP (G70, FU-2919): the invited adult's alone; any "
                              "other account is answered as for an id that names no invitation")
KINDS["movement_id"] = (DRIVEN, "a grant or charge between QEP's trust and the Workstation (G70, FU-2921): the "
                                "administrator's alone; every other account is refused before anything is read")
#  G54 (W1955, P6.17 clause 4) - an AI Ask-a-Scholar answer kept for its asker and a scholar's later review (hold H22)
KINDS["answer_id"] = (DRIVEN, "an AI Ask-a-Scholar answer (G54, W1955): read by its asker and a scholar on the roster (not "
                              "the administrator); anyone else is answered as for no answer, and only a scholar reviews it")
#  G81 (FU-2936) - a scoring result a learner kept for their circle's teacher; and (FU-2967) the review checklist's page
KINDS["kept_id"] = (DRIVEN, "a scoring result a learner kept for their teacher (G81, FU-2936): its learner removes it and "
                            "their circle's educator writes one look on it; anyone else is answered as for an id that "
                            "names none")
ROUTE_CLASS[("GET", "/api/v1/review-checklist/{item}")] = (
    CATALOGUE, "a feature's page of the review checklist (G81, FU-2967): the tree's own file, the same for every review "
               "account, and an address that is not there for anyone else", "item")
#  fields of a body or query that are not a record's id
NOT_A_RECORD = {"owner_id"}


def _entityish(n: str) -> bool:
    return n in ENTITY_PARAMS or "vsb" in n or n.endswith("entity_id")


def _named(route):
    """(path parameters, body and query fields naming a record) of one route."""
    dep = route.dependant
    pn = [p.name for p in dep.path_params]
    fields = [q.name for q in dep.query_params]
    for bp in dep.body_params:
        fi = getattr(bp, "field_info", None)
        mf = getattr(getattr(fi, "annotation", None), "model_fields", None)
        fields += list(mf) if mf else [bp.name]
    named = [f for f in fields if (f.endswith("_id") or f == "id") and f not in NOT_A_RECORD]
    return pn, named

#  G136c (FU-3217 (a)) - Workstation's own roster: a seat of the one catalogue, applied with its ratified record by the
#  Owner only; every account but an administrator is answered 404 as for Workstation's tree, before any id is read
ROUTE_CLASS[("POST", "/api/v1/org/platform/roster/{seat_id}")] = (
    PLATFORM, "a seat of Workstation's own catalogue (G107), the platform's own roster: only an administrator, a person "
              "at their own session, reaches it (every other account is answered 404 as for Workstation's tree before "
              "the id is read), and it applies nothing without the ratified platform_roster record (G136c)")


def id_census(app=None) -> list:
    """Every mounted route (method and path) keyed on a record id, each with its class and why: [{method, path,
    params, class, kind, why}]. A route whose parameter has no class reads class None, which fails the census."""
    from fastapi.routing import APIRoute
    if app is None:
        from agentic_core.app_mvp import app
    out = []
    for route in app.routes:
        if not isinstance(route, APIRoute):
            continue
        pn, named = _named(route)
        keyed = pn or named
        if not keyed:
            continue
        for method in sorted(route.methods or ()):
            row = {"method": method, "path": route.path, "params": pn, "fields": [] if pn else named}
            if (method, route.path) in ROUTE_CLASS:
                row["class"], row["why"], *_kind = ROUTE_CLASS[(method, route.path)]
                row["kind"] = _kind[0] if _kind else None            # F03 (W1972) - a route's own kind, when named
            elif any(_entityish(n) for n in keyed) and method in ("GET", "POST"):
                row.update({"class": ENTITY, "kind": next(n for n in keyed if _entityish(n)),
                            "why": "an entity's id: test_w1075_ drives it as a second person"})
            else:
                kinds = [n for n in keyed if not _entityish(n)] or keyed
                kind = kinds[0]
                cls, why = KINDS.get(kind, (None, None))
                if _entityish(kind):
                    cls, why = NOT_DRIVEN_YET, _DATED + " (test_w1075_ drives an entity's GET and POST only)"
                row.update({"class": cls, "kind": kind, "why": why})
            out.append(row)
    return out


def id_census_said(rows: list) -> str:
    """One line: how many routes of each class, as the round's notes and message say it."""
    from collections import Counter
    c = Counter(r["class"] for r in rows)
    return ", ".join(f"{k} {c.get(k, 0)}" for k in (DRIVEN, CATALOGUE, PLATFORM, ENTITY, RETIRED, NOT_DRIVEN_YET))
