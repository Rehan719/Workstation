"""EACH ENTITY'S ORGANISATION, DESIGNED FOR IT FROM ITS OWN RECORD (G109, P18.3; rows FU-3142..FU-3148).

THE DESIGNER (FU-3142) is deterministic and calls no model. It reads the entity's recorded concept - the problem its
founder stated, its domain, and the concept, design, commercialisation, research and operations the journey recorded -
against thirteen facets (objectives, customers, industry, geography, model, products, operations, risk, compliance,
resources, human involvement, physical assets, scale). A facet is "stated" only by a sentence of the record, quoted
word for word with the field it came from; where the record is silent the facet says "not stated" and nothing is
supposed. It then reads the one catalogue (agentic_core/api/swarm.py catalogue, G107) and proposes the entity's
organisation: each role ACTIVE, LATENT or POOLED, with its reason from the entity's own record, each latent role's
activation condition, and the delivery stages composed for the entity (FU-3145: the fixed four of
resource_fabric.PLATFORM_DELIVERY_STAGES are no longer what a new entity is given). The same record gives the same
design and the same digest; two different records give measurably different structures.

THE THREE STATES (FU-3143), defined once (STATES): active - its standing duties are this entity's (G110 runs them);
latent - in the catalogue for this entity, defined, running nothing until its condition is met and a person activates
it; pooled - no seat of its own yet: one AI seat (a pool) covers several roles early, on the entity's request, and a
pool never holds two roles whose duties stay apart (swarm.holders_apart, the Owner's decision 11).

BIRTH (FU-3144) writes the design on the entity as `organisation_design`; its swarm_config, its roster
(people.roster_seats) and its cascades (swarm.cascade_orchestration) read it. An entity born before reads as before:
no design, the same roster, the same default cascade.

THE GROWTH RE-READ (FU-3146) re-reads the record on a recorded change (a person filling a seat, the owner's ask) and
files PROPOSALS only. It never changes a state.

ACTIVATION IS A PERSON'S ACT (FU-3147): the entity's owner moves a role to active, pooled or latent with a reason, kept
in the design's history; a move to ACTIVE also needs an approved Change Control record of the entity's existing tier
(vsb_evolution, MEDIUM: a person's approval) naming organisation_design:{seat_id}:active. A machine, a loop principal
and an entity's service identity are refused. Nothing here becomes active by itself. Workstation's own roster is not
designed here: it changes only through people.change_platform_roster and its HIGH platform_roster record (G107).

KEPT, NEVER DELETED (FU-3148): a role made latent stays in the design with its history; no act removes a role.
"""
from __future__ import annotations

import contextlib
import contextvars
import hashlib
import json
import re
import time
from typing import Any, Dict, List, Optional, Tuple

DESIGNER = "agentic_core/org/design.py"
VERSION = 1
NOT_STATED = "not stated"
ACTIVE, LATENT, POOLED = "active", "latent", "pooled"
STATES = {ACTIVE: "its standing duties are this entity's: G110 runs them",
          LATENT: "in the catalogue for this entity and defined, running nothing until its condition is met and the "
                  "entity's owner activates it",
          POOLED: "no seat of its own yet: one AI seat (a pool) covers several roles early, on the entity's request; "
                  "never two roles whose duties stay apart"}
NO_MODEL = "deterministic rules over the entity's own record; no model is called"
APPLIES_NOTHING = ("a design proposes; a role becomes active only by the entity's owner's act, and a re-read files "
                   "proposals and changes nothing")
SCALE_LEVEL = "L1"
SCALE_BASIS = "L1, Owner-only, at birth: no person fills a seat until the owner puts one there"
ARCHETYPE_BASIS = "derived by the stated rules of ARCHETYPE_RULES until G115's archetypes land; the founder confirms"
ACTIVATE_CHANGE_TYPE = "vsb_evolution"          # the entity's existing Change Control tier (MEDIUM: a person approves)
PROPOSAL_RECORD_NEEDED = ("A proposal is applied only with the owner's approved Change Control record: a "
                          "vsb_evolution change of this entity, decided by a person, naming "
                          "organisation_design:{seat_id}:{to}. {why} Nothing was written.")
PROPOSAL_NOT_OPEN = "No open proposal of this entity's design has that id. Nothing was written."
PROPOSAL_MISMATCH = "That proposal is for {seat_id} to become {to}, not this move. Nothing was written."
MACHINE_REFUSED = ("A machine, a loop principal or an entity's service identity never changes an organisation's "
                   "design: the entity's owner does. Nothing was written.")
ACTIVATION_RECORD_NEEDED = ("A role is made active only with the owner's approved Change Control record: a "
                            "vsb_evolution change for this entity, approved by a person, whose affected_systems names "
                            "'organisation_design:{seat_id}:active'. {why} Nothing was written.")

#  where the concept is read from: (record path, what it is)
SOURCES: Tuple[Tuple[str, str], ...] = (
    ("challenge", "the problem the founder stated"),
    ("genesis_blueprint.concept", "the concept recorded at birth"),
    ("genesis_blueprint.design", "the design recorded at birth"),
    ("genesis_blueprint.commercialisation", "the commercialisation recorded at birth"),
    ("genesis_journey.research", "the research the journey recorded"),
    ("genesis_journey.operations", "the operations the journey recorded"),
)
FACETS: Tuple[str, ...] = ("objectives", "customers", "industry", "geography", "model", "products", "operations",
                           "risk", "compliance", "resources", "human_involvement", "physical_assets", "scale")
#  the words that make a sentence state a facet (whole words, a plural "s" allowed). "objectives" is the founder's
#  stated problem itself; "industry" is also the record's domain when it is one of taxonomy.DOMAINS.
FACET_WORDS: Dict[str, Tuple[str, ...]] = {
    "objectives": ("aim", "goal", "objective", "mission", "purpose", "solve", "help", "reduce", "improve"),
    "customers": ("customer", "client", "patient", "student", "learner", "member", "subscriber", "resident",
                  "family", "families", "visitor", "guest", "buyer", "parent", "household", "business", "user"),
    "industry": ("bakery", "farm", "farming", "retail", "software", "health", "healthcare", "food", "hospitality",
                 "manufacturing", "construction", "logistics", "tutoring", "fintech", "agriculture", "craft"),
    "geography": ("local", "regional", "national", "international", "global", "city", "town", "village", "rural",
                  "urban", "country", "countries", "export", "neighbourhood", "nationwide", "worldwide"),
    "model": ("subscription", "fee", "membership", "donation", "grant", "marketplace", "licence", "license", "sale",
              "sell", "retail", "wholesale", "commission", "advertising", "freemium", "contract", "price", "pricing"),
    "products": ("product", "service", "app", "platform", "software", "course", "kit", "bread", "device", "website",
                 "tool", "box", "meal", "lesson", "booking", "dashboard", "hardware"),
    "operations": ("delivery", "deliver", "logistics", "supply", "production", "produce", "manufacture", "schedule",
                   "scheduling", "dispatch", "rota", "maintenance", "fulfilment", "bake", "baking", "routing"),
    "risk": ("risk", "safety", "hazard", "fraud", "liability", "insurance", "injury", "security", "breach", "allergen"),
    "compliance": ("regulation", "regulated", "regulator", "licensing", "compliance", "gdpr", "privacy",
                   "safeguarding", "hygiene", "certification", "certified", "audit", "consent", "inspection"),
    "resources": ("funding", "capital", "budget", "loan", "savings", "investment", "investor", "cash", "grant"),
    "human_involvement": ("volunteer", "staff", "team", "employee", "contractor", "carer", "teacher", "tutor",
                          "founder", "myself", "alone", "partner", "baker", "driver"),
    "physical_assets": ("premises", "shop", "kitchen", "warehouse", "vehicle", "van", "building", "site", "oven",
                        "equipment", "machine", "machinery", "land", "workshop", "studio", "store", "bike", "bikes"),
    "scale": ("small", "single", "thousand", "thousands", "million", "millions", "scale", "growth", "grow",
              "franchise", "expand", "nationwide", "worldwide", "hundreds"),
}
DIGITAL_WORDS = ("app", "software", "platform", "online", "website", "digital", "api", "dashboard", "code", "web")
AI_WORDS = ("ai", "model", "automation", "automated", "chatbot", "assistant", "prediction")
DATA_WORDS = ("data", "analytics", "statistics", "measurement", "measurements", "sensor", "sensors", "dataset")
QUALITY_WORDS = ("hygiene", "standard", "standards", "certification", "certified", "quality", "safety", "allergen")
SUPPLY_WORDS = ("supplier", "suppliers", "supply", "ingredient", "ingredients", "materials", "stock", "equipment",
                "flour", "parts")
INTEGRATION_WORDS = ("integration", "integrate", "interoperable", "api", "systems", "booking")
GROWTH_WORDS = ("growth", "grow", "forecast", "demand", "seasonal", "expand", "scale")
DOMAIN_SEATS = {"science": "cascade_science", "care": "cascade_care", "education": "cascade_education",
                "law": "cascade_law", "religion": "cascade_religion"}

#  ARCHETYPES until G115 lands: the first rule that holds names it, else "general"
ARCHETYPE_RULES: Tuple[Tuple[str, str], ...] = (
    ("faith_community", "the record's domain is religion"),
    ("care_service", "the record's domain is care"),
    ("learning", "the record's domain is education"),
    ("research", "the record's domain is science"),
    ("legal_service", "the record's domain is law"),
    ("digital_product", "its products are stated in digital words (app, software, platform, online, website)"),
    ("physical_trade", "it states physical assets and products that are not digital"),
    ("community_nonprofit", "its model is stated as donations or grants"),
    ("general", "no rule above holds"),
)


class Refused(Exception):
    """An act refused, with its status and the sentence that says why (nothing is written)."""

    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


# ── reading the record ─────────────────────────────────────────────────────────────────────────────────────────────
def _field(vsb: Dict[str, Any], path: str) -> str:
    cur: Any = vsb
    for part in path.split("."):
        cur = cur.get(part) if isinstance(cur, dict) else None
    return cur if isinstance(cur, str) else ""


def _sentences(text: str) -> List[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text or "") if s.strip()]


def _has(sentence: str, words) -> List[str]:
    low = sentence.lower()
    return [w for w in words if re.search(r"\b" + re.escape(w) + r"s?\b", low)]


def read_concept(vsb: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Each facet: stated (with the record's own sentences, quoted word for word, and the field each came from) or
    "not stated". Nothing is supposed where the record is silent."""
    from agentic_core.taxonomy import DOMAINS
    texts = [(path, _field(vsb, path)) for path, _ in SOURCES]
    out: Dict[str, Dict[str, Any]] = {}
    for facet in FACETS:
        ev: List[Dict[str, str]] = []
        words: List[str] = []
        #  the founder's problem states the objectives first; every other facet reads the recorded body first
        for path, text in (texts if facet == "objectives" else texts[1:] + texts[:1]):
            for s in _sentences(text):
                hit = (["the stated problem"] if facet == "objectives" and path == "challenge"
                       else _has(s, FACET_WORDS[facet]))
                if hit:
                    ev.append({"field": path, "quote": s[:240]})
                    words += [w for w in hit if w not in words]
                if len(ev) >= 3:
                    break
            if len(ev) >= 3:
                break
        if facet == "industry" and str(vsb.get("domain") or "").strip().lower() in DOMAINS:
            ev.insert(0, {"field": "domain", "quote": str(vsb["domain"]).strip()})
        out[facet] = ({"stated": True, "evidence": ev, "words": words} if ev else
                      {"stated": False, "says": NOT_STATED})
    return out


def _words_in(concept: Dict[str, Dict[str, Any]], facets, words) -> Optional[Dict[str, str]]:
    """The first quoted sentence of these facets that holds one of these words, or None."""
    for f in facets:
        for e in concept.get(f, {}).get("evidence") or []:
            if e["field"] != "domain" and _has(e["quote"], words):
                return e
    return None


def _stated(concept, *facets) -> Optional[Dict[str, str]]:
    for f in facets:
        ev = concept.get(f, {}).get("evidence") or []
        if ev:
            return ev[0]
    return None


#  G114 (FU-3182) - the owner's confirmed APPLICATION archetype (agentic_core/vbs/kits.py, G115b), read into the
#  organisation's: the two vocabularies differ, so the mapping is stated here, and only where one follows from the
#  other. An application archetype with no entry names no organisation archetype: the stated rules below stand.
FROM_APP_ARCHETYPE = {"courses": "learning", "catalogue_orders": "physical_trade"}
CONFIRMED_BASIS = ("confirmed by the entity's owner, a person, as the application archetype '{app}' (G115b); read "
                   "into the organisation's by the stated mapping FROM_APP_ARCHETYPE; no model is called")
CONFIRMED_NO_MAP = ("the owner confirmed the application archetype '{app}', which names no organisation archetype by "
                    "the stated mapping FROM_APP_ARCHETYPE: the stated rules decide")


def archetype(vsb: Dict[str, Any], concept: Dict[str, Dict[str, Any]]) -> Dict[str, str]:
    from agentic_core.vbs import kits as _kits
    conf = _kits.confirmation(vsb)                     # the owner's act only; a proposal is never read as confirmed
    if conf and conf["value"] in FROM_APP_ARCHETYPE:
        return {"value": FROM_APP_ARCHETYPE[conf["value"]], "rule": f"the owner confirmed '{conf['value']}'",
                "basis": CONFIRMED_BASIS.format(app=conf["value"]), "confirmed": conf["value"]}
    out = _derived_archetype(vsb, concept)
    if conf:
        out["basis"] = CONFIRMED_NO_MAP.format(app=conf["value"])
    return out


def _derived_archetype(vsb: Dict[str, Any], concept: Dict[str, Dict[str, Any]]) -> Dict[str, str]:
    dom = str(vsb.get("domain") or "").strip().lower()
    holds = {
        "faith_community": dom in ("religion", "religious"), "care_service": dom == "care",
        "learning": dom == "education", "research": dom == "science", "legal_service": dom == "law",
        "digital_product": _words_in(concept, ("products",), DIGITAL_WORDS) is not None,
        "physical_trade": bool(concept["physical_assets"]["stated"] and concept["products"]["stated"]),
        "community_nonprofit": _words_in(concept, ("model", "resources"), ("donation", "grant")) is not None,
        "general": True,
    }
    for name, rule in ARCHETYPE_RULES:
        if holds[name]:
            return {"value": name, "rule": rule, "basis": ARCHETYPE_BASIS}
    return {"value": "general", "rule": ARCHETYPE_RULES[-1][1], "basis": ARCHETYPE_BASIS}


# ── the rules for each role ────────────────────────────────────────────────────────────────────────────────────────
def _q(e: Optional[Dict[str, str]]) -> str:
    return f"{e['field']} states \"{e['quote'][:160]}\"" if e else ""


#  C-suite seats: (seat id, a test of the concept -> the evidence that makes it active or None, the state otherwise,
#  the condition when that state is latent). The cascade's five (CSO, CFO, CTO, COO, CLO) are never latent: every
#  cascade engages them, so a silent record pools them.
def _csuite_rules(c: Dict[str, Dict[str, Any]], dom: str):
    return {
        "cascade_cso": (_stated(c, "objectives"), POOLED, None),
        "cascade_cfo": (_stated(c, "model", "resources"), POOLED, None),
        "cascade_cto": (_words_in(c, ("products", "operations"), DIGITAL_WORDS), POOLED, None),
        "cascade_coo": (_stated(c, "operations", "physical_assets"), POOLED, None),
        "cascade_clo": (_stated(c, "compliance"), POOLED, None),
        "cascade_cmo": (_stated(c, "customers"), LATENT, "the entity records whom it serves"),
        "cascade_cpo": (_stated(c, "products"), LATENT, "the entity records its first product or service"),
        "cascade_cbdo": ((_stated(c, "model") if c["customers"]["stated"] else None), LATENT,
                         "a revenue model and a customer group are both recorded"),
        "cascade_cco": (_stated(c, "customers"), LATENT, "the entity records whom it serves"),
        "cascade_crao": (_stated(c, "risk", "compliance"), POOLED, None),
        "cascade_cqo": ((_words_in(c, ("compliance", "risk", "products", "operations"), QUALITY_WORDS)), POOLED, None),
        "cascade_caio": (_words_in(c, ("products", "operations"), AI_WORDS), POOLED, None),
        "cascade_cio": (_words_in(c, ("products", "operations"), INTEGRATION_WORDS), POOLED, None),
        "cascade_forecasting": (_words_in(c, ("scale", "operations", "model"), GROWTH_WORDS), POOLED, None),
        "cascade_cdao": (_words_in(c, ("products", "operations", "objectives"), DATA_WORDS), LATENT,
                         "the entity's first data records"),
        "cascade_cro": (None, LATENT, "sign-in on and the entity's first real customer"),
        "cascade_ciso": (None, LATENT, "sign-in on for outside users"),
        "cascade_chro": (None, LATENT, "a person fills one of the entity's seats"),
        "cascade_policy": (None, LATENT, "a policy question the entity's owner raises"),
        **{sid: (({"field": "domain", "quote": dom} if d == dom or (d == "religion" and dom == "religious") else None),
                 LATENT, f"an entity of the {d} domain") for d, sid in DOMAIN_SEATS.items()},
    }


#  a BTO unit: (seat id -> (evidence test, otherwise, condition))
def _bto_rules(c):
    return {
        "bto": ({"field": "catalogue", "quote": "every centre delivers through the BTO"}, POOLED, None),
        "bto_programme_office": (_stated(c, "objectives"), POOLED, None),
        "bto_build_to_order": (_stated(c, "products"), LATENT, "the entity records a product or service to build"),
        "bto_procurement": (_words_in(c, ("operations", "physical_assets", "resources", "products"), SUPPLY_WORDS),
                            POOLED, None),
        "bto_facilities": (_words_in(c, ("products",), DIGITAL_WORDS), POOLED, None),
    }


#  the proportionate IVVA seat-set: every entity's, and those its record calls for; all latent until it has records
IVVA_CORE = ("ivva_chief_verification_officer", "ivva_slice_assessor", "ivva_adversarial_refuter",
             "ivva_evidence_integrity", "ivva_release_readiness")
IVVA_CONDITION = "the entity's first records, and a person starting an IVVA run (G119)"


def _role(seat: Dict[str, Any], state: str, reason: str, evidence=None, condition=None) -> Dict[str, Any]:
    r = {"seat_id": seat["seat_id"], "title": seat["title"], "tier": seat["tier"], "state": state, "reason": reason,
         "evidence": [evidence] if evidence else [], "authority": {"decides": False}}
    if state == LATENT:
        r["condition"] = condition or seat.get("activation") or "the entity's owner activates it"
    if seat.get("agent_key"):
        r["agent_key"] = seat["agent_key"]
    return r


def _because(e, state, otherwise_why: str) -> str:
    if state == ACTIVE:
        return f"active: {_q(e)}" if e and e.get("field") not in ("catalogue",) else \
            "active: every centre of an entity delivers through its Business Transformation Office"
    return otherwise_why


def _pool(roles: List[Dict[str, Any]], seats: List[Dict[str, Any]]) -> Dict[str, List[str]]:
    """Give each pooled role a pool: the first pool it can join without two roles whose duties stay apart, else a new
    one (swarm.holders_apart, decision 11)."""
    from agentic_core.api import swarm as _swarm
    pools: Dict[str, List[str]] = {}
    for r in roles:
        if r["state"] != POOLED:
            continue
        placed = None
        for pid, members in pools.items():
            trial = {m: pid for m in members + [r["seat_id"]]}
            if not _swarm.holders_apart(trial, seats):
                placed = pid
                break
        if placed is None:
            placed = f"pool_{len(pools) + 1}"
            pools[placed] = []
        pools[placed].append(r["seat_id"])
        r["held_by"] = placed
    return pools


def design(vsb: Dict[str, Any], seats: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """The entity's organisation, proposed from its own record and the one catalogue. Deterministic: the same record
    gives the same design and digest."""
    from agentic_core.api import swarm as _swarm
    seats = _swarm.catalogue() if seats is None else seats
    by_id = {s["seat_id"]: s for s in seats}
    concept = read_concept(vsb)
    dom = str(vsb.get("domain") or "").strip().lower()
    arch = archetype(vsb, concept)
    rules = _csuite_rules(concept, dom)
    bto_rules = _bto_rules(concept)
    template_coe = tuple(getattr(_swarm, "ENTITY_TEMPLATE_COE", ()) or ())
    roles: List[Dict[str, Any]] = []
    not_in_set: List[Dict[str, str]] = []
    state_of: Dict[str, str] = {}
    ivva_set = list(IVVA_CORE)
    if concept["compliance"]["stated"]:
        ivva_set.append("ivva_regulatory_analyst")
    if dom in ("law", "care", "religion", "religious", "education"):
        ivva_set.append("ivva_domain_verification")
    if _words_in(concept, ("products",), DIGITAL_WORDS):
        ivva_set.append("ivva_supply_chain_verifier")
    for s in seats:
        sid, tier = s["seat_id"], s["tier"]
        if tier == "board":
            r = _role(s, ACTIVE, "active: the entity's own Board, composed for it at birth (board.board_for_owner); "
                                 "the designer reads it and changes nothing of it")
        elif tier == "ceo":
            e = _stated(concept, "objectives")
            r = _role(s, ACTIVE, "active: every entity's apex; it frames the objective" +
                      (f" - {_q(e)}" if e else f" - the objective is {NOT_STATED}"), e)
        elif tier == "csuite":
            e, otherwise, cond = rules.get(sid, (None, {"A": ACTIVE, "P": POOLED}.get(s.get("default_state"), LATENT),
                                                 s.get("activation")))
            if e:
                r = _role(s, ACTIVE, f"active: {_q(e)}", e)
            elif otherwise == POOLED:
                r = _role(s, POOLED, "pooled: the record states nothing that needs a seat of its own yet, and every "
                                     "cascade engages this officer, so a shared AI seat covers it early")
            else:
                r = _role(s, LATENT, f"latent: the record states nothing that calls for it ({NOT_STATED})", None, cond)
            if sid == "cascade_religion" and r["state"] == ACTIVE:
                r["reason"] += ("; it advises on the community's own affairs and gives no religious ruling (a religious "
                                "decision is reserved to a person)")
        elif tier == "coe":
            sp = state_of.get(s.get("sponsor") or "", LATENT)
            sp_title = (by_id.get(s.get("sponsor") or "") or {}).get("title", s.get("sponsor"))
            name = s["title"].replace(" Centre of Excellence", "")
            if name not in template_coe:
                #  G107 review: a new entity is born with the centres its template gave it before G107; the
                #  catalogue's others are latent until a person activates one. Where the record calls for it (its
                #  sponsor is active here) the design says so, and a re-read proposes it.
                r = _role(s, LATENT, "latent: not among the centres a new entity is born with "
                                     f"({', '.join(template_coe)}); its sponsor, the {sp_title}, is {sp} here", None,
                          s.get("activation") or "the entity's owner activates it")
                if sp == ACTIVE:
                    r["calls_for"] = f"its sponsor, the {sp_title}, is active for this entity's record"
            elif s.get("default_state") == "L" and sp != ACTIVE:
                r = _role(s, LATENT, f"latent: its sponsor, the {sp_title}, is {sp}", None, s.get("activation"))
            else:
                r = _role(s, sp, f"{sp}: it follows its sponsor officer, the {sp_title}, which is {sp} here",
                          None, f"its sponsor, the {sp_title}, is activated")
        elif tier == "coe_unit":
            pc = state_of.get(s.get("parent") or "", LATENT)
            if s.get("default_state") == "L":
                r = _role(s, LATENT, "latent: the catalogue holds this unit until its own condition is met", None,
                          s.get("activation"))
            elif pc == LATENT:
                r = _role(s, LATENT, "latent: its centre is latent here", None, "its centre is activated")
            elif s.get("default_state") == "P" or pc == POOLED:
                r = _role(s, POOLED, f"pooled: its centre is {pc} and the catalogue serves this unit from a shared "
                                     "seat early")
            else:
                r = _role(s, ACTIVE, "active: its centre is active here")
        elif tier in ("bto", "bto_unit"):
            e, otherwise, cond = bto_rules.get(sid, (None, LATENT, s.get("activation")))
            if e:
                r = _role(s, ACTIVE, _because(e, ACTIVE, ""), e if e.get("field") != "catalogue" else None)
            elif otherwise == POOLED:
                r = _role(s, POOLED, "pooled: the record states nothing that needs this unit's own seat yet")
            else:
                r = _role(s, LATENT, f"latent: {NOT_STATED} in the record", None, cond)
        elif tier == "ivva":
            r = _role(s, LATENT, "latent: the entity's assurance agency, at arm's length; it has no records to "
                                 "verify at birth", None, IVVA_CONDITION)
        elif tier == "ivva_seat":
            if sid not in ivva_set:
                not_in_set.append({"seat_id": sid, "why": "not in this entity's proportionate IVVA seat-set: its "
                                                          "record states nothing that calls for it"})
                continue
            r = _role(s, LATENT, "latent: in this entity's proportionate IVVA seat-set, with no records yet", None,
                      IVVA_CONDITION)
        else:
            continue
        state_of[sid] = r["state"]
        roles.append(r)
    pools = _pool(roles, seats)
    rec: Dict[str, Any] = {
        "designer": DESIGNER, "version": VERSION, "model": None, "how": NO_MODEL,
        "scale_level": SCALE_LEVEL, "scale_basis": SCALE_BASIS, "archetype": arch, "concept": concept,
        "roles": roles, "pools": pools, "not_in_set": not_in_set, "stages": compose_stages(concept, roles),
        "states": dict(STATES), "applies_nothing": APPLIES_NOTHING,
    }
    rec["digest"] = digest(rec)
    return rec


def digest(rec: Dict[str, Any]) -> str:
    body = {k: rec.get(k) for k in ("version", "archetype", "concept", "roles", "pools", "not_in_set", "stages")}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


# ── the delivery stages composed for the entity (FU-3145) ──────────────────────────────────────────────────────────
_STAGE_FACET = {"cascade_cso": "objectives", "cascade_cfo": "model", "cascade_cto": "products",
                "cascade_coo": "operations", "cascade_clo": "compliance", "cascade_cmo": "customers",
                "cascade_cpo": "products", "cascade_cbdo": "model", "cascade_cco": "customers",
                "cascade_crao": "risk", "cascade_cqo": "compliance", "cascade_caio": "products",
                "cascade_cio": "operations", "cascade_forecasting": "scale", "cascade_cdao": "operations"}
MAX_OFFICER_STAGES = 6


def compose_stages(concept: Dict[str, Dict[str, Any]], roles: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    """The entity's delivery stages: its AI CEO, one stage per active officer (at most six, in the catalogue's
    order), its active centres and its Build-to-Order, each instruction read from the entity's own record."""
    officers = [r for r in roles if r["tier"] == "csuite" and r["state"] == ACTIVE]
    centres = [r["title"].replace(" Centre of Excellence", "") for r in roles if r["tier"] == "coe"
               and r["state"] == ACTIVE]
    obj = _stated(concept, "objectives")
    out = [{"role": "ai-ceo", "instruction": (
        "Frame the objective the record states" + (f" (\"{obj['quote'][:160]}\")" if obj else f" ({NOT_STATED})")
        + " and set the directive for this entity's active officers: "
        + (", ".join(r["title"] for r in officers) or "none is active yet; its pooled seats advise") + ".")}]
    for r in officers[:MAX_OFFICER_STAGES]:
        e = (r.get("evidence") or [None])[0]
        out.append({"role": f"c-suite: {r['title']}", "instruction": (
            f"Plan this entity's {_STAGE_FACET.get(r['seat_id'], 'specialist').replace('_', ' ')} workstream from "
            "what its record states" + (f": \"{e['quote'][:160]}\"" if e else f" ({NOT_STATED})") + ".")})
    if centres:
        out.append({"role": "centre-of-excellence", "instruction": (
            "Produce the specialist deliverables through this entity's active centres: " + ", ".join(centres) + ".")})
    prod = _stated(concept, "products")
    out.append({"role": "build-to-order", "instruction": (
        "Integrate the workstreams into a Build-to-Order delivery plan for what the record states it offers"
        + (f": \"{prod['quote'][:160]}\"" if prod else f" ({NOT_STATED})") + ".")})
    return out


def cascade_keys(rec: Dict[str, Any]) -> List[str]:
    """The officers a cascade for this entity engages, and the officers its roster seats: the cascade's five (never
    latent; active or pooled, every cascade engages them), then every other active officer, in the catalogue's order.
    A latent officer is never engaged; a pooled one beyond the five serves only when a person names it."""
    from agentic_core.api import swarm as _swarm
    st = {r.get("agent_key"): r["state"] for r in rec["roles"] if r["tier"] == "csuite" and r.get("agent_key")}
    five = [k for k in _swarm._DEFAULT_CSUITE if st.get(k) in (ACTIVE, POOLED)]
    return five + [k for k, v in st.items() if v == ACTIVE and k not in five and k != "CEO"]


def swarm_config(rec: Dict[str, Any], name: str) -> Dict[str, Any]:
    """The entity's swarm_config, derived from its design: its AI CEO, each officer its cascade engages (its remit
    read from the one source, never typed here), its active centres and, latent, the catalogue's others."""
    from agentic_core.api import swarm as _swarm
    out: Dict[str, Any] = {"CEO": f"AI CEO — {name}"}
    for k in cascade_keys(rec):
        out[k] = _swarm._remit_of(k)
    centres = [r for r in rec["roles"] if r["tier"] == "coe"]
    out["CoE"] = [r["title"].replace(" Centre of Excellence", "") for r in centres if r["state"] == ACTIVE]
    out["CoE_latent"] = [r["title"].replace(" Centre of Excellence", "") for r in centres if r["state"] != ACTIVE]
    out["CoE_latent_basis"] = getattr(_swarm, "ENTITY_LATENT_BASIS", LATENT)
    return out


def at_birth(entity: Dict[str, Any], name: str) -> Dict[str, Any]:
    """Birth (FU-3144): the design on the entity, and its swarm_config derived from it."""
    rec = design(entity)
    entity["organisation_design"] = rec
    entity["swarm_config"] = swarm_config(rec, name)
    return rec


# ── the design now: birth's, with the owner's acts applied (FU-3147) ───────────────────────────────────────────────
def _path():
    from agentic_core.config import data_path
    return data_path("org", "organisation_designs.json")


def _store() -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    return read_json_strict(_path(), dict, expect=dict)


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def designed(vsb: Any) -> bool:
    return isinstance(vsb, dict) and isinstance(vsb.get("organisation_design"), dict) and \
        isinstance(vsb["organisation_design"].get("roles"), list)


#  PR 501 CI fix (G135 review 2's bound kept): the duties job reads the catalogue ONCE a run and each scope's design
#  ONCE a run. Within read_once(), current() builds its pools from the catalogue the run already read (never one build
#  per call: a scope's Here, its members, its seats and its role states each asked current(), and each call built the
#  catalogue and its census again), and a scope's design is read once and handed out as a copy.
_ONE_READ: contextvars.ContextVar = contextvars.ContextVar("org_design_one_read", default=None)


@contextlib.contextmanager
def read_once(seats: Optional[List[Dict[str, Any]]]):
    """Within it, the catalogue is `seats` (read once by the caller) and each entity's design is read once."""
    token = _ONE_READ.set({"seats": seats, "current": {}})
    try:
        yield
    finally:
        _ONE_READ.reset(token)


def catalogue_now() -> List[Dict[str, Any]]:
    """The one catalogue: the one read_once() holds, else built now (agentic_core/api/swarm.py)."""
    held = _ONE_READ.get()
    if held is not None and held.get("seats") is not None:
        return held["seats"]
    from agentic_core.api import swarm as _swarm
    return _swarm.catalogue()


def current(vsb: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The entity's design now: its birth design with its history's acts applied in order, its proposals beside it.
    None for an entity born before the designer (it reads as before)."""
    if not designed(vsb):
        return None
    import copy
    held = _ONE_READ.get()
    key = (str(vsb.get("vsb_id") or ""), str(vsb["organisation_design"].get("digest") or ""))
    if held is not None and vsb.get("vsb_id") and key in held["current"]:
        return copy.deepcopy(held["current"][key])
    rec = copy.deepcopy(vsb["organisation_design"])
    kept = (_store().get(str(vsb.get("vsb_id"))) or {}) if vsb.get("vsb_id") else {}
    by = {r["seat_id"]: r for r in rec["roles"]}
    for h in kept.get("history") or []:
        r = by.get(h.get("seat_id"))
        if r:
            r["state"] = h["to"]
            r["reason"] = f"{h['to']}: the entity's owner's act of {h['at']}: {h['reason']}"
            r.pop("held_by", None)
            if h["to"] == LATENT:
                r.setdefault("condition", "the entity's owner activates it")
    rec["pools"] = _pool(rec["roles"], catalogue_now())
    rec["history"] = list(kept.get("history") or [])
    rec["proposals"] = list(kept.get("proposals") or [])
    rec["birth_digest"] = rec.get("digest")
    if held is not None and vsb.get("vsb_id"):
        held["current"][key] = copy.deepcopy(rec)
    return rec


def serving_agent_keys(vsb: Dict[str, Any]) -> Optional[List[str]]:
    """The officers this entity's cascade engages and its roster seats now (cascade_keys over its current design), or
    None for an entity born before the designer."""
    rec = current(vsb)
    return None if rec is None else cascade_keys(rec)


def is_machine(user: Any) -> bool:
    """A machine acting: a loop principal, an AI tester's made-up account, a caller marked as an AI, or a service
    identity (an entity's own, G111's, or the loop's)."""
    if not isinstance(user, dict):
        return False
    from agentic_core.org.meetings import is_ai
    if is_ai(user) or user.get("service_identity") is True \
            or str(user.get("account_kind") or "") in ("service_identity", "entity_service_identity"):
        return True
    #  G109 review 1 - an issued key (a job or a script holding the owner's key), an MCP client, an agent account, a
    #  machine's name or a loop run acting in this process is no person either: the one person check
    #  (owner_ids.person_refusal; with sign-in off there is one person, the Owner)
    from agentic_core.auth import owner_ids
    return owner_ids.person_refusal(user) is not None


def _activation_record(vsb_id: str, seat_id: str, cca_id: Optional[str], to: str = ACTIVE) -> None:
    """The approved Change Control record of the entity's tier (vsb_evolution) naming organisation_design:{seat}:{to},
    decided by a person; G112 reads the same for a proposal applied to any state (FU-3173)."""
    from agentic_core.api import change_control as _cca
    c = _cca._load_change(str(cca_id)) if cca_id and _cca._valid_cca_id(str(cca_id)) else None
    why = None
    if not isinstance(c, dict):
        why = f"No Change Control record '{str(cca_id or '')[:40]}' is kept."
    elif c.get("change_type") != ACTIVATE_CHANGE_TYPE:
        why = f"Record {cca_id} is a {c.get('change_type')} change, not a {ACTIVATE_CHANGE_TYPE} change."
    elif str(c.get("vsb_id") or "") != vsb_id:
        why = f"Record {cca_id} is not this entity's."
    elif c.get("status") not in ("approved", "implemented"):
        why = f"Record {cca_id} is {c.get('status')}, not approved by a person."
    elif _cca.awaiting_board_ratification(c) or (_cca.machine_approval(c)       # G113 review (FU-3218): fail closed
                                                 and _cca._ratification_decision(c) != "ratified"):
        #  G109 review 1 - an approval no person made (a model's marker, the health rule, the LOW-tier rule, an
        #  unrecorded decision) waits for a person, as Change Control holds it, and activates nothing
        why = (f"Record {cca_id} was approved by {_cca.approval_source(c)}, not by a person; it waits for a "
               "person's decision.")
    elif f"organisation_design:{seat_id}:{to}" not in [str(a) for a in (c.get("affected_systems") or [])]:
        why = f"Record {cca_id} does not name this change (organisation_design:{seat_id}:{to})."
    if why:
        raise Refused(409, ACTIVATION_RECORD_NEEDED.format(seat_id=seat_id, why=why) if to == ACTIVE
                      else PROPOSAL_RECORD_NEEDED.format(seat_id=seat_id, to=to, why=why))


@contextlib.contextmanager
def _recorded(vid: str, seat_id: str, cca_id: Any, to: str, needed: bool):
    """G193 (FU-3580) - the approved record read again under its own lock, held while what it allows is written."""
    if not needed:
        yield
        return
    from agentic_core.api import change_control as _cca
    with _cca._change_mutation(str(cca_id)):
        _activation_record(vid, seat_id, cca_id, to)
        yield


def act(vsb: Dict[str, Any], seat_id: str, to: str, reason: str, user: Any = None,
        cca_id: Optional[str] = None, proposal_id: Optional[str] = None) -> Dict[str, Any]:
    """The owner's act on one role: active (with its approved record), pooled or latent, with a reason; kept in the
    design's history. The caller has already found the entity and its owner.
    G112 (FU-3173) - GOVERNED ROLE EVOLUTION: with `proposal_id` the owner applies a filed proposal (a re-read's or the
    AI CEO's role observation's); it must be open, name this seat and this state, and - whatever the state - carry the
    entity's approved Change Control record of its tier (vsb_evolution) naming organisation_design:{seat}:{to},
    decided by a person. Nothing applies a proposal but this act of the owner's."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    from agentic_core.auth import testers as _t145
    if is_machine(user) or not _t145.counts_as_decision(user):      # G145 - nor an AI tester's account (G103)
        raise Refused(403, MACHINE_REFUSED)
    if not designed(vsb):
        raise Refused(409, "This entity was made before the organisation designer, so it has no design to change. "
                           "Nothing was written.")
    if to not in STATES:
        raise Refused(422, f"'{str(to)[:20]}' is not a state ({', '.join(STATES)}). Nothing was written.")
    why = " ".join(str(reason or "").split())
    if not why or len(why) > 300:
        raise Refused(422, "A reason of 1 to 300 characters is needed. Nothing was written.")
    vid = str(vsb.get("vsb_id") or "")
    now = current(vsb)
    role = next((r for r in now["roles"] if r["seat_id"] == seat_id), None)
    if role is None:
        raise Refused(404, f"No role '{str(seat_id)[:60]}' is in this entity's design. Nothing was written.")
    if role["tier"] == "board":
        raise Refused(409, "The Board is the entity's own record, composed at birth; the designer does not move it. "
                           "Nothing was written.")
    if role["state"] == to:
        raise Refused(409, f"The role is {to} already. Nothing was written.")
    if to == ACTIVE:
        #  G110a (P18.4; FU-3152) - an active role runs, so a role with nothing executable in the census (it plays no
        #  capability that runs) is not made active: it stays latent or pooled (agentic_core/org/role_run.py)
        from agentic_core.api import swarm as _swarm110
        from agentic_core.org import role_run as _rr110
        seat110 = next((x for x in _swarm110.catalogue() if x.get("seat_id") == seat_id), None)
        if seat110 is None or not _rr110.executable(seat110):
            raise Refused(409, "This role has nothing executable in the capability census (it plays no capability "
                               "that runs), so it is not made active: it stays latent or pooled. Nothing was written.")
        _activation_record(vid, seat_id, cca_id)
    elif proposal_id is not None:
        _activation_record(vid, seat_id, cca_id, to)    # G112 (FU-3173) - a proposal applied: its record, any state
    path = _path()
    with store_lock(path), _recorded(vid, seat_id, cca_id, to, to == ACTIVE or proposal_id is not None):
        doc = read_json_strict(path, dict, expect=dict)
        mine = doc.setdefault(vid, {"history": [], "proposals": []})
        if (to == ACTIVE or proposal_id is not None) and any(h.get("cca_id") == cca_id
                                                             for h in mine.get("history") or []):
            raise Refused(409, f"Record {cca_id} was already applied. Nothing was written.")
        prop = None
        if proposal_id is not None:
            prop = next((p for p in mine.get("proposals") or [] if p.get("proposal_id") == proposal_id), None)
            if prop is None or prop.get("state") != "proposed":
                raise Refused(409, PROPOSAL_NOT_OPEN)
            if prop.get("seat_id") != seat_id or prop.get("propose") != to:
                raise Refused(409, PROPOSAL_MISMATCH.format(seat_id=prop.get("seat_id"), to=prop.get("propose")))
        rec = {"seat_id": seat_id, "from": role["state"], "to": to, "reason": why[:300], "by": "the entity's owner",
               "at": _now(), "cca_id": cca_id if (to == ACTIVE or prop is not None) else None,
               **({"proposal_id": proposal_id} if prop is not None else {})}
        mine.setdefault("history", []).append(rec)
        settled = []
        for p in mine.get("proposals") or []:
            if p.get("seat_id") == seat_id and p.get("state") == "proposed":
                p["state"] = ("applied by the owner's act, with its Change Control record" if p is prop
                              else "acted on by the owner")
                settled.append((dict(p), p is prop))
        atomic_write_json(path, doc)
    from agentic_core.org import role_terms as _rt145
    for p, applied in settled:
        _rt145.settle(p, user, applied)                 # G145 (FU-3175 (c)) - the same person's act on its commission
    return rec


def change_terms(vsb: Dict[str, Any], seat_id: str, what: str, value: Any, reason: str, user: Any, cca_id: Optional[str],
                 duty_key: Optional[str] = None, proposal_id: Optional[str] = None) -> Dict[str, Any]:
    """G145 (P18.6; FU-3175 (d)) - the owner's act on one role's TERMS: its duty's cadence, or how its mandate reads
    (agentic_core/org/role_terms.py). A person's, with the entity's approved Change Control record of its tier naming
    organisation_design:{seat}:cadence:{period} or :mandate - a mandate's record states the wording itself. Kept in the
    design store beside the role's history; the catalogue, and what the seat may do, are untouched."""
    from agentic_core.api import change_control as _cca
    from agentic_core.auth import testers
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    from agentic_core.org import role_terms as RT
    if is_machine(user) or not testers.counts_as_decision(user):
        raise Refused(403, MACHINE_REFUSED)
    if what not in ("cadence", "mandate"):
        raise Refused(422, "A role's terms are its cadence or its mandate. Nothing was written.")
    why = " ".join(str(reason or "").split())
    if not why or len(why) > 300:
        raise Refused(422, "A reason of 1 to 300 characters is needed. Nothing was written.")
    vid = str(vsb.get("vsb_id") or "")
    role = next((r for r in (current(vsb) or {}).get("roles") or [] if r["seat_id"] == seat_id), None)
    if role is None:
        raise Refused(404, f"No role '{str(seat_id)[:60]}' is in this entity's design. Nothing was written.")
    if role["tier"] in ("board", "ivva", "ivva_seat"):
        raise Refused(409, "The Board's roles and IVVA's are not changed here. Nothing was written.")
    to = f"cadence:{str(value)[:10]}" if what == "cadence" else "mandate"
    _activation_record(vid, seat_id, cca_id, to)
    bad = RT.problem(vid, seat_id, what, value, duty_key, _cca._load_change(str(cca_id)) or {})
    if bad:
        raise Refused(422, bad)
    path = _path()
    with store_lock(path), _recorded(vid, seat_id, cca_id, to, True):
        doc = read_json_strict(path, dict, expect=dict)
        mine = doc.setdefault(vid, {"history": [], "proposals": []})
        if any(h.get("cca_id") == cca_id for h in (mine.get("history") or []) + (mine.get("terms_history") or [])):
            raise Refused(409, f"Record {cca_id} was already applied. Nothing was written.")
        prop = None
        if proposal_id is not None:
            prop = next((p for p in mine.get("proposals") or [] if p.get("proposal_id") == proposal_id), None)
            if prop is None or prop.get("state") != "proposed":
                raise Refused(409, PROPOSAL_NOT_OPEN)
            if prop.get("seat_id") != seat_id or prop.get("propose") != to or prop.get("duty_key") != duty_key:
                raise Refused(409, PROPOSAL_MISMATCH.format(seat_id=prop.get("seat_id"), to=prop.get("propose")))
        text = RT.words(value)
        mine.setdefault("terms", {}).setdefault(what, {})[duty_key if what == "cadence" else seat_id] = text
        rec = {"seat_id": seat_id, "what": what, "to": text, "reason": why, "by": "the entity's owner", "at": _now(),
               "cca_id": cca_id, **({"duty_key": duty_key} if what == "cadence" else {}),
               **({"proposal_id": proposal_id} if prop is not None else {})}
        mine.setdefault("terms_history", []).append(rec)
        if prop is not None:
            prop["state"] = "applied by the owner's act, with its Change Control record"
        atomic_write_json(path, doc)
    if prop is not None:
        RT.settle(prop, user, True)
    return rec


# ── the growth re-read (FU-3146): proposals only ───────────────────────────────────────────────────────────────────
OUTSIDE_USERS = "sign-in on for outside users"


def outside_users() -> "tuple[Optional[bool], str]":
    """G169 review 1 - whether sign-in is on FOR OUTSIDE USERS, as the condition says, with where it was read: True, False,
    or None when it cannot be told (never taken for a yes). Sign-in being on is not enough: the Owner signs in to their own
    machine, and so do administrators, the made-up testers, the review accounts the Owner's command makes and the platform's
    machine identities. It is met when sign-up is open to the public (its switch on and the core's gate clear), or when an
    account that can sign in now was made by the platform's own register, invitation or sign-up for someone else (an
    outside reviewer's included). An account whose maker is not recorded is no one's evidence."""
    from agentic_core.auth import account_origin, core, entity_service, loop_principals, owner_ids, testers
    try:
        if not core.auth_enabled():
            return False, "sign-in is off"
        if core.self_serve_signup_enabled() and not core.core_gate_refusal(review=False):
            return True, "sign-in is on and sign-up is open to the public"
        unknown = False
        for name, a in core._load_users_strict().items():
            if (not isinstance(a, dict) or a.get("role") == "admin" or testers.is_synthetic(a)
                    or a.get("ai_simulated") is True or core._review_kind_of(a) or entity_service.looks_like(a)
                    or loop_principals.is_loop_principal(a) or a.get("account_kind") in owner_ids.NOT_PERSON_KINDS
                    or core.is_owners_own_name(name, user_id=str(a.get("user_id") or ""))
                    or core.sign_in_refusal(a)):
                continue
            if account_origin.record_of(a) is not None:
                return True, "sign-in is on and an account made for someone other than the Owner can sign in"
            unknown = True
    except Exception as e:                              # noqa: BLE001 - not read: not known, never a yes
        return None, f"not read ({type(e).__name__})"
    if unknown:
        return None, "sign-in is on; who the other accounts are for is not recorded"
    return False, "sign-in is on, and no outside user has an account"


def _readings(vsb: Dict[str, Any]) -> "Dict[str, tuple[Optional[bool], str]]":
    """Each condition a recorded fact answers: (met, where it was read); None is not known, and is never a yes."""
    vid = str(vsb.get("vsb_id") or "")
    out: "Dict[str, tuple[Optional[bool], str]]" = {}
    person = "a person fills one of the entity's seats"
    try:
        from agentic_core.api import people
        from agentic_core.config import read_json_strict
        seats = (read_json_strict(people._seats_path(), dict, expect=dict).get(vid) or {})
        out[person] = (any(isinstance(v, dict) and v.get("kind") == "person" and people.state_of(v) == people.APPOINTED
                           for v in seats.values()), "people/seats.json holds a person's appointed fill")
    except Exception as e:                              # noqa: BLE001 - a store not read gives no signal
        out[person] = (None, f"not read ({type(e).__name__})")
    out[OUTSIDE_USERS] = outside_users()
    out["the entity's first data records"] = (bool(vsb.get("customers")), "the entity's record holds customer records")
    return out


def _signals(vsb: Dict[str, Any]) -> Dict[str, str]:
    """The recorded facts that meet a latent role's condition now, each with where it was read."""
    return {c: basis for c, (met, basis) in _readings(vsb).items() if met is True}


def condition_met(seat_id: str, condition: Any, sig: Dict[str, str]) -> Optional[Dict[str, Any]]:
    """The proposal a latent role's own condition calls for once a recorded fact meets it, or None. One rule for an entity's
    roles and Workstation's own (G169, FU-3256)."""
    if condition not in sig:
        return None
    return {"seat_id": seat_id, "propose": ACTIVE, "condition": condition,
            "why": f"its condition, {condition}, is met: {sig[condition]}"}


#  G169 review 1 - A PERSON'S ANSWER STANDS UNTIL THE CONDITION ITSELF CHANGES. The re-read filed a condition's proposal again
#  whenever none was open: after the owner made the role latent again it came back at every run. The store keeps, for each
#  condition, whether it was met when last read and since when; a condition that lapsed and is met again is a new fact.
def note_conditions(mine: Dict[str, Any], readings: "Dict[str, tuple[Optional[bool], str]]") -> bool:
    """Keep what each condition reads now (the caller holds the store's lock); whether anything changed. One not known now
    is left as it was: a store not read is no change of the condition."""
    kept, moved = mine.setdefault("conditions", {}), False
    for c, (met, _basis) in readings.items():
        was = kept.get(c)
        if met is None or (was and was.get("met") is met):
            continue
        #  the first reading cannot say when the condition was met: "" - every answer already kept stands
        kept[c] = {"met": met, "since": _now() if was else ""}
        moved = True
    return moved


def answered(p: Dict[str, Any], mine: Dict[str, Any], made_latent: List[str]) -> bool:
    """Whether a person already answered this condition's proposal since the condition was last met: a proposal of it no
    longer open (refused, applied, or acted on another way), or the role made latent by a person (made_latent: when)."""
    c = p.get("condition")
    if not c:
        return False
    was = (mine.get("conditions") or {}).get(c)
    if was and was.get("met") is False:
        return False                                    # it was not met when last read: met anew
    since = str((was or {}).get("since") or "")
    said = [str(x.get("at") or "") for x in mine.get("proposals") or []
            if x.get("seat_id") == p["seat_id"] and x.get("propose") == ACTIVE and x.get("state") != "proposed"
            and (x.get("condition") == c or str(x.get("why") or "").startswith(f"its condition, {c},"))]
    return any(at >= since for at in said + list(made_latent))


def close_refused(mine: Dict[str, Any]) -> bool:
    """A condition's open proposal whose commission a person deferred is refused: no longer open (the caller holds the
    store's lock). A commission store not read closes nothing."""
    from agentic_core.api import commissions as cm
    waiting = [p for p in mine.get("proposals") or [] if p.get("state") == "proposed" and p.get("condition")
               and p.get("commission_id")]
    if not waiting:
        return False
    try:
        rows = cm.read_all()["commissions"]
        states = {r.get("id"): r.get("state") for r in (rows.values() if isinstance(rows, dict) else rows)}
    except Exception:                                   # noqa: BLE001 - not read: left open, never guessed
        return False
    shut = [p for p in waiting if states.get(p["commission_id"]) in ("deferred", "dormant")]
    for p in shut:
        p["state"] = "refused by a person: its commission was deferred"
    return bool(shut)


def _found(vsb: Dict[str, Any]) -> List[Dict[str, Any]]:
    """What a re-read would propose now (nothing filed): see reread."""
    now = current(vsb)
    fresh = {r["seat_id"]: r for r in design(vsb)["roles"]}
    sig = _signals(vsb)
    kept = _store().get(str(vsb.get("vsb_id") or "")) or {}
    found: List[Dict[str, Any]] = []
    for r in now["roles"]:
        if r["state"] == LATENT and r.get("calls_for") and not any(h.get("seat_id") == r["seat_id"]
                                                                    for h in now["history"]):
            found.append({"seat_id": r["seat_id"], "propose": ACTIVE, "why": f"the record calls for it: {r['calls_for']}"})
            continue
        met = condition_met(r["seat_id"], r.get("condition"), sig) if r["state"] == LATENT else None
        if met and not answered(met, kept, [str(h.get("at") or "") for h in now["history"]
                                            if h.get("seat_id") == r["seat_id"] and h.get("to") == LATENT]):
            found.append(met)
        f = fresh.get(r["seat_id"])
        if f and f["state"] != r["state"] and not any(x["seat_id"] == r["seat_id"] for x in found) \
                and not any(h.get("seat_id") == r["seat_id"] for h in now["history"]):
            found.append({"seat_id": r["seat_id"], "propose": f["state"], "why": f"the record now reads: {f['reason']}"})
    return found


def pending(vsb: Dict[str, Any]) -> List[str]:
    """G112 (FU-3171) - the latent roles whose condition (or the record) a re-read would propose now: seat ids only,
    nothing filed. The AI CEO's role observation counts them."""
    if not designed(vsb):
        return []
    return sorted({p["seat_id"] for p in _found(vsb) if p["propose"] == ACTIVE})


def reread(vsb: Dict[str, Any], change: str) -> List[Dict[str, Any]]:
    """Re-read the record on a recorded change and file proposals for the owner (never applied): a latent role whose
    condition the records now meet, and a role the record as it stands now designs differently.
    G112 (FU-3171, FU-3172) - and a role change the AI CEO's role observation reads from the seats' outcomes
    (agentic_core/org/learning.py role_findings); each proposal carries an id and the Change Control record a person
    must approve before the owner applies it (act, proposal_id). Proposals only: nothing here changes a state."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    if not designed(vsb):
        return []
    readings, vid, path = _readings(vsb), str(vsb.get("vsb_id") or ""), _path()
    with store_lock(path):                              # G169 review 1 - what a person refused is closed first
        doc = read_json_strict(path, dict, expect=dict)
        if vid in doc and close_refused(doc[vid]):
            atomic_write_json(path, doc)
    found = _found(vsb)
    try:
        from agentic_core.org import learning as _l112
        states = {x["seat_id"] for x in found}          # one state a role; its terms are proposed apart (G145)
        found += [f for f in _l112.role_findings(vsb) if f["seat_id"] not in states]
    except Exception as e:                              # noqa: BLE001 - outcomes not read: said in the log, re-read kept
        import logging
        logging.getLogger("agentic_core.org.design").warning("G112 role findings not read (%s)", type(e).__name__)
    with store_lock(path):
        doc = read_json_strict(path, dict, expect=dict)
        mine = doc.setdefault(vid, {"history": [], "proposals": []})
        noted = note_conditions(mine, readings)
        open_ = {(p.get("seat_id"), p.get("propose")) for p in mine.get("proposals") or []
                 if p.get("state") == "proposed"}
        filed = []
        for p in found:
            if (p["seat_id"], p["propose"]) in open_:
                continue
            filed.append({**p, "state": "proposed", "on": " ".join(str(change or "").split())[:160], "at": _now(),
                          "applies": "nothing: the entity's owner decides",
                          "proposal_id": "pr-" + hashlib.sha256(f"{vid}|{p['seat_id']}|{p['propose']}|{_now()}|"
                                                                f"{len(mine.get('proposals') or [])}".encode()
                                                                ).hexdigest()[:12],
                          "needs": {"change_type": ACTIVATE_CHANGE_TYPE,
                                    "names": f"organisation_design:{p['seat_id']}:{p['propose']}",
                                    "decided_by": "a person (Change Control), then the entity's owner applies it"}})
            from agentic_core.org import role_terms as _rt145
            filed[-1]["commission_id"] = _rt145.commission_for(vid, filed[-1])     # G145 (FU-3175 (c))
        if filed:
            mine.setdefault("proposals", []).extend(filed)
        if filed or noted:
            atomic_write_json(path, doc)
    return filed
