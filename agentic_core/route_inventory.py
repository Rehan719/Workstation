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
#  one route's own class, where it is not its parameter's (each with why)
ROUTE_CLASS = {
    ("DELETE", "/api/v1/kept/{page}/{rowid}"): KINDS["rowid"],
    #  W1804 - raising an invoice: the issuer's entity id is in the body (a second person is answered 404 as for no
    #  entity, driven by test_w1804_); contract_id is a label the invoice carries, never read as a record
    ("POST", "/api/v1/economy/invoices"): (NOT_DRIVEN_YET, _DATED + " (W1804's raise: the issuer's entity in its body)"),
    ("GET", "/api/v260/user/preferences"): (RETIRED, "W692: retired, 410 to everyone (USER_PREFERENCES_ROUTE_RETIRED)"),
    ("GET", "/api/v260/user/recommendations"): (RETIRED, "W692: retired with the preferences route, 410 to everyone"),
    ("POST", "/api/v260/user/activity"): (RETIRED, "W692: retired with the preferences route, 410 to everyone"),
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
