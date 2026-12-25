import datetime
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter
from agentic_core.api._ai_provenance import (reply_evidence as _reply_evidence,      # W708
                                             no_reply_evidence as _no_reply_evidence)
from pydantic import BaseModel

from agentic_core.catalog.api import catalogue_counts, list_products, not_served_reason, served_products

router = APIRouter(prefix="/bto", tags=["BTO Configurator"])

COMPONENT_ROUTES: Dict[str, str] = {
    "vsb": "/ceo",
    "csuite": "/ceo",          # W669 (ledger v16 R5.2) - /debate is not a route of the app
    "coe": "/audit",
    "realms": "/settings",     # W669 - /realm-editor is not a route; the default realm is chosen in Settings
    "products": "/bto",
    "services": "/marketplace",
}


#  G107 (P18.1; FU-3116) - THE BTO AND ITS UNITS, each a seat of the one catalogue (agentic_core/api/swarm.py catalogue
#  reads these records; no other file lists them). Every unit is an AI seat a person may fill, delivers what a CoE
#  hands it, and decides nothing: a buy, a contract and a premises act are a person's. What runs is measured by the
#  catalogue (runs_path is a census route the unit's own work goes through; with none it is "charter only").
_BTO_IO = {"inputs": ["CoE work products", "the AI CEO's directive"], "outputs": ["programmes, blueprints and builds"]}
BTO_UNITS: List[Dict[str, Any]] = [
    {"seat_id": "bto", "title": "Business Transformation Office",
     "remit": "Turns strategy and CoE input into a transformation programme and delivers it to Build-to-Order",
     "parent": "cascade_coo", "sponsor": "dir_operations", "reporting_line": "executive", "state": "A", **_BTO_IO,
     "plays": ["route:POST /api/v1/transformation/orchestrate", "route:GET /api/v1/transformation"],
     "runs_path": "route:POST /api/v1/swarm/cascade",
     "runs_basis": "the cascade's Business Transformation Office tier"},
    {"seat_id": "bto_programme_office", "title": "Programme Office",
     "remit": "Programmes and projects: the roadmap's milestones, their owners and their dependencies",
     "parent": "bto", "reporting_line": "executive", "state": "A", **_BTO_IO,
     "plays": ["route:GET /api/v1/business-plan/progress"]},
    {"seat_id": "bto_procurement", "title": "Procurement unit",
     "remit": "Vendors and libraries: the capability lifecycle's intake drafts; a buy is a human act",
     "parent": "bto", "reporting_line": "executive", "state": "P", **_BTO_IO,
     "plays": ["store:capability_proposals.json", "route:GET /api/v1/forge/resources"]},
    {"seat_id": "bto_facilities", "title": "Facilities (digital)",
     "remit": "The Forge's digital facilities; physical premises and assets are a later line",
     "parent": "bto", "reporting_line": "executive", "state": "A", **_BTO_IO,
     "plays": ["route:GET /api/v1/forge/resources"], "runs_path": "route:POST /api/v1/forge/run",
     "runs_basis": "the Forge's facility runs (POST /api/v1/forge/run)"},
    {"seat_id": "bto_build_to_order", "title": "Build-to-Order",
     "remit": "Produces the catalogue's products to order through the deliverables engine and says what it built",
     "parent": "bto", "reporting_line": "executive", "state": "A", **_BTO_IO,
     "plays": ["resource:build_to_order", "route:POST /api/v1/bto/build"], "runs_path": "route:POST /api/v1/bto/build",
     "runs_basis": "its own route, POST /api/v1/bto/build, and the cascade's Build-to-Order tier"},
]


class BTOConfigureRequest(BaseModel):
    entity_name: str = "Unnamed Entity"
    components: List[str] = []
    product_resources: List[str] = []   # slugs of catalog products to integrate


def _build_component(kind: str) -> Dict[str, Any]:
    # W415 — these read "Provisioned" / "Bootstrapped" / "Active" / "ACTIVE", and BTOCatalog.tsx
    # renders the `status` string verbatim as each component's summary line. They are past-tense
    # state assertions, but configure_bto provisions, bootstraps and activates nothing — it
    # dict-builds a design blueprint. Nothing here is running when the user reads "Active".
    # The honest label is what this actually is: a specification. POST /bto/build is the sibling
    # that really produces (via the §13 deliverables engine) and honestly reports BUILT/FAILED.
    _SPEC = "SPECIFIED (blueprint only)"
    if kind == "entity":
        return {"type": "Sovereign Digital Entity", "status": _SPEC, "provisioned": False,
                "identity_layer": "L1 Core Identity"}
    if kind == "organism":
        return {"type": "Sovereign Digital Organism", "layers": [f"L{n}" for n in range(1, 13)],
                "status": _SPEC, "bootstrapped": False}
    if kind == "vsb":
        return {"name": "Virtual Sovereign Business", "ai_ceo": "VSB AI CEO", "status": _SPEC,
                "activated": False, "route": COMPONENT_ROUTES["vsb"]}
    if kind == "csuite":
        #  G107 (FU-3116) - the one catalogue's C-suite and centres, not a list of this file's own
        from agentic_core.api.swarm import _AGENTS
        return {
            "members": [{"role": k, "status": _SPEC, "instantiated": False} for k in _AGENTS if k != "CEO"],
            "route": COMPONENT_ROUTES["csuite"],
        }
    if kind == "coe":
        from agentic_core.facts import COE_UNITS
        return {"centers": list(COE_UNITS), "route": COMPONENT_ROUTES["coe"]}
    if kind == "domains":
        # §17.1 (W311) — the CANONICAL taxonomy, not a local variant
        from agentic_core.taxonomy import DOMAIN_LABELS
        return {
            "available": list(DOMAIN_LABELS.values()),
            "routes": {
                "Religion": "/qep-religion", "Science": "/science", "Law": "/law",
                "Care": "/care", "Employment": "/employment", "Education": "/education",
            },
        }
    if kind == "realms":
        # §17.1 (W311) — was a drifted five-item list (LEARNER/DEVELOPER/ENTERPRISE/SCHOLAR/GENOME);
        # the canon is the Whole Vision's 4 Realms.
        from agentic_core.taxonomy import REALM_LABELS
        return {"available": list(REALM_LABELS.values()), "route": COMPONENT_ROUTES["realms"]}
    if kind == "products":
        # W470 — the blueprint's catalogue is what a route serves; the rest is named, never built from
        every = list_products()
        return {"catalog": served_products(), "counts": catalogue_counts(every),
                "not_served": [{"slug": p["slug"], "name": p["name"], "status": p["status"], "reason": not_served_reason(p)}
                               for p in every if not p.get("live")],
                "route": COMPONENT_ROUTES["products"]}
    if kind == "services":
        return {"available": ["Synthesis Studio", "Capital Fund", "Living Marketplace"], "route": COMPONENT_ROUTES["services"]}
    return {"status": "Unknown component"}


def _integrate_product(product: Dict[str, Any]) -> Dict[str, Any]:
    """Wraps a catalog product entry as a SELECTED BTO resource record (design-time, not wired)."""
    # W415 — this stamped every selected catalog slug "status": "INTEGRATED" with
    # "integration_mode": "Plug-in resource — accessible via Sovereign Mesh". No integration runs
    # here and nothing is made reachable: the function copies catalog fields into a dict. The
    # reachability sentence was the worst of it — it told the user the resource was live.
    return {
        "slug": product["slug"],
        "name": product["name"],
        "tier": product["tier"],
        "category": product["category"],
        "features": product.get("features", []),
        "route": product.get("route"),
        "status": "SELECTED (blueprint only)",
        "integrated": False,
        "integration_mode": "Not integrated by /bto/configure — POST /bto/build produces it for real.",
    }


@router.get("/components")
async def list_components():
    return {
        "components": [
            {"id": "entity",   "label": "Entity"},
            {"id": "organism", "label": "Organism"},
            {"id": "vsb",      "label": "Virtual Sovereign Business"},
            {"id": "csuite",   "label": "C-Suite"},
            {"id": "coe",      "label": "Centers of Excellence"},
            {"id": "domains",  "label": "Domains"},
            {"id": "realms",   "label": "Realms"},
            {"id": "products", "label": "Products"},
            {"id": "services", "label": "Services"},
        ]
    }


class BTOBuildRequest(BaseModel):
    entity_name: str = "Unnamed Entity"
    product_resources: List[str] = []   # catalog product slugs to build-to-order
    objective: str = ""
    domain: str = "enterprise"


@router.post("/build")
async def build_to_order(request: BTOBuildRequest):
    """Build-to-Order: take the configured catalog products and genuinely PRODUCE a deliverable for each via
    the §13 living-deliverables engine (QMS-gated, §8-metered) — turning a blueprint into REAL build-to-order
    output on Workstation's OWN engines, not just an 'INTEGRATED' descriptor. Closes the
    Catalogue → Build-to-Order → delivery path."""
    slug_index: Dict[str, Dict[str, Any]] = {p["slug"]: p for p in list_products()}
    asked = [slug_index[s] for s in request.product_resources if s in slug_index]
    selected = [p for p in asked if p.get("live")]
    objective = request.objective or f"Build-to-order delivery for {request.entity_name}"
    # W470 — a legacy archive or a source pointer is never built: it is answered as what it is
    built: List[Dict[str, Any]] = [{"slug": p["slug"], "name": p["name"], "status": "NOT_BUILT",
                                    "reason": not_served_reason(p)} for p in asked if not p.get("live")]
    if selected:
        from agentic_core.api.deliverables import produce, ProduceRequest
        for p in selected:
            try:
                brief = (f"Build-to-order the '{p['name']}' product (category {p.get('category', '')}, "
                         f"tier {p.get('tier', '')}) for «{request.entity_name}». Objective: {objective}. "
                         f"Realise these features: {', '.join((p.get('features') or [])[:8]) or 'core capabilities'}.")
                d = await produce(ProduceRequest(type="report", title=f"{p['name']} — Build-to-Order",
                                                 brief=brief, domain=request.domain))
                qms = ((d.get("quality_assurance") or {}).get("quality") or {}).get("qms_gate_passed") if isinstance(d, dict) else None
                # §5 (W494, FU-147) — "BUILT" was set whenever produce() did not raise, so a
                # floor-composed report scaffold with qms_gate_passed None counted as a built product
                # and the page showed a green BUILT chip. "did not raise" is not "was built". The
                # status now names what actually happened, and only a PASSED quality gate is BUILT.
                _status = ("BUILT" if qms is True else
                           "COMPOSED_GATE_FAILED" if qms is False else
                           "COMPOSED_NOT_ASSESSED")
                # P2.2 (W511) — the §13 engine returns ai_provenance {posture, served_by, is_external} and
                # this handler dropped it, so a build carried no record of what served it. The provenance
                # existed one layer up and died here.
                _prov = (d.get("ai_provenance") or {}) if isinstance(d, dict) else {}
                built.append({**_reply_evidence(_prov.get('served_by')), "slug": p["slug"], "name": p["name"],
                              "deliverable_id": d.get("id") if isinstance(d, dict) else None,
                              "served_by": _prov.get("served_by"),
                              "is_external": bool(_prov.get("is_external")),
                              "qms_gate_passed": qms, "status": _status,
                              "status_basis": (
                                  "the living-QMS gate passed on this deliverable" if qms is True else
                                  "the living-QMS gate FAILED on this deliverable" if qms is False else
                                  "a document was composed and the living-QMS gate could not assess it "
                                  "(floor-served: the floor emits the requested headings, so coverage "
                                  "cannot be measured). Composed is not built.")})
            except Exception as e:
                # a build that raised was served by nothing: stated, not left absent (a missing key reads as
                # "not recorded", and "the call raised" is a different and stronger fact)
                built.append({**_no_reply_evidence(), "slug": p["slug"], "name": p["name"], "status": "FAILED",
                              "served_by": None, "is_external": False,
                              "served_by_basis": "the produce call raised, so nothing served this entry",
                              "error": str(e)[:160]})
    _built_n = sum(1 for b in built if b["status"] == "BUILT")
    # W494 (refutation) - startswith("COMPOSED") also matched COMPOSED_GATE_FAILED, so a product whose
    # quality gate FAILED was counted and printed as "composed, not assessed". A gate that ran and said
    # no is the opposite of a gate that could not say anything. Counted apart.
    _composed_n = sum(1 for b in built if b["status"] == "COMPOSED_NOT_ASSESSED")
    _gate_failed_n = sum(1 for b in built if b["status"] == "COMPOSED_GATE_FAILED")
    # P2.2 (W511) — what served this RUN, counted per server. A count map, not a single name: a build of five
    # products is not served by one thing, and naming the first would be the §4.5 class (D-SELECT).
    _served_map: Dict[str, int] = {}
    for b in built:
        _sb = b.get("served_by")
        if _sb:
            _served_map[str(_sb)] = _served_map.get(str(_sb), 0) + 1
    _bto_provenance = {**_reply_evidence(), 
        "served_by": _served_map or None,
        "any_external": any(b.get("is_external") for b in built),
        "entries_with_no_server": sum(1 for b in built if not b.get("served_by")),
        "basis": (("counted from each deliverable's own ai_provenance, as the §13 engine reported it"
                   if _served_map else
                   "no entry records a server: nothing was produced, or every produce call raised")
                  + ". An entry with no server is counted separately and is never folded into a total."),
    }
    try:
        from agentic_core.organism.biobus import biobus
        biobus.fire_signal("motor", "bto.build",
                           f"Build-to-order: {_built_n} gate-passed, {_composed_n} composed but "
                           f"unassessed → {request.entity_name}", 0.7)
    except Exception:
        pass
    return {**_reply_evidence(_bto_provenance['served_by']), "entity_name": request.entity_name, "objective": objective, "domain": request.domain,
            "requested": request.product_resources, "built": built,
            #  W660 (FU-717) - a slug that matches nothing is in neither `built` nor a NOT_BUILT row
            "unknown_slugs": [s for s in request.product_resources if s not in slug_index],
            # W494 (FU-147) — this counted every non-raising produce() call and was printed as
            # "Delivered N". It counts gate-passed products only, and the composed-but-unassessed
            # ones are counted separately rather than folded into a delivery figure.
            "delivered_count": _built_n,
            "composed_not_assessed_count": _composed_n,
            "gate_failed_count": _gate_failed_n,
            "delivered_basis": (
                f"{_built_n} product(s) passed the living-QMS gate; {_composed_n} had a document "
                "composed that the gate could not assess (floor-served); "
                f"{_gate_failed_n} had a document composed that the gate FAILED. Neither of the last "
                "two is a delivery, and they are not the same outcome"
                #  W660 (FU-717) - a slug that matched nothing is in none of the three counts above
                + ((lambda _u: f". {len(_u)} slug(s) asked for match nothing in the catalogue and were not "
                               f"attempted: {', '.join(_u[:8])}" if _u else "")(
                    [s for s in request.product_resources if s not in slug_index]))),
            "posture": "in-house-first",
            # P2.2 (W511) — the run's provenance, read from each deliverable's own ai_provenance
            "ai_provenance": _bto_provenance,
            "served_by": _bto_provenance["served_by"],
            "any_external": _bto_provenance["any_external"],
            "note": ("Build-to-order via the §13 living-deliverables engine. A product counts as BUILT "
                     "only when the living-QMS gate PASSED on its deliverable; a composed document the "
                     "gate could not assess is reported as composed, not delivered.")}


@router.post("/configure")
async def configure_bto(request: BTOConfigureRequest):
    """Assemble a DESIGN blueprint for the requested components and catalog resources.

    W415 — nothing in this handler provisions, bootstraps, activates or integrates anything; it
    resolves catalog slugs and builds a dict. The per-component "Provisioned"/"Active"/"INTEGRATED"
    state assertions it used to return are now honest specification labels, and the response says
    plainly that it is a blueprint so a reader does not take it for a running system.
    """
    # Resolve requested product resources from the catalog
    all_products: List[Dict[str, Any]] = list_products()
    slug_index: Dict[str, Dict[str, Any]] = {p["slug"]: p for p in all_products}
    integrated = [
        _integrate_product(slug_index[slug])
        for slug in request.product_resources
        if slug in slug_index and slug_index[slug].get("live")        # W470 — served entries only
    ]
    not_buildable = [{"slug": slug, "name": slug_index[slug]["name"], "status": slug_index[slug]["status"],
                      "reason": not_served_reason(slug_index[slug])}
                     for slug in request.product_resources if slug in slug_index and not slug_index[slug].get("live")]

    #  W660 (ledger v15 FU-717) - WHAT MATCHED NOTHING IS NAMED. An unknown slug vanished (it is in neither
    #  list above) and an unknown component was counted in component_count beside the real ones.
    _components = {kind: _build_component(kind) for kind in request.components}
    _unknown_components = [k for k, v in _components.items() if (v or {}).get("status") == "Unknown component"]
    _unknown_slugs = [s for s in request.product_resources if s not in slug_index]
    blueprint = {**_no_reply_evidence(), 
        "blueprint_id": str(uuid.uuid4()),
        "entity_name": request.entity_name,
        "timestamp": datetime.datetime.utcnow().isoformat(),
        "components": _components,
        "product_resources": integrated,
        "not_buildable": not_buildable,
        "unknown_slugs": _unknown_slugs,
        "unknown_components": _unknown_components,
        "unknown_basis": ((f"{len(_unknown_slugs)} product slug(s) and {len(_unknown_components)} component(s) "
                           f"asked for match nothing in the catalogue and are in no list above; the counts "
                           f"cover what was recognised") if (_unknown_slugs or _unknown_components) else
                          "everything asked for was recognised"),
        "resource_count": len(integrated),
        "component_count": len(request.components) - len(_unknown_components),
        "components_requested": len(request.components),
        "provisioned": False,
        # P2.2 (W511) — DECLARED deterministic rather than left silent. This handler resolves catalog slugs
        # and builds a dict; no model is called, so `served_by` is None and the reason is given. The
        # distinction matters: a reader shown "provenance not recorded" would take it for a missing record,
        # when the provenance is perfectly well known — there is none, because nothing served this.
        "served_by": None,
        "is_external": False,
        "ai_provenance": {**_no_reply_evidence(), 
            "posture": "deterministic",
            "served_by": None,
            "is_external": False,
            "basis": ("no model is called by this endpoint: it resolves catalog slugs and assembles a "
                      "blueprint dict. This is not an unrecorded provenance — it is the absence of one, "
                      "and the two are different facts."),
        },
        "note": ("Design blueprint only — this endpoint provisions, activates and integrates "
                 "nothing. POST /bto/build genuinely produces the selected products via the §13 "
                 "living-deliverables engine and reports BUILT/FAILED per item."),
    }
    return blueprint
