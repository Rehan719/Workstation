"""THE APPLICATION IS THE BUSINESS'S OWN (G115a, P18.9 part 1; rows FU-3155..FU-3159).

The generated web app and phone app were one fixed template for every entity: a viewer of its plan record that said
of itself "it does not deliver the solution". This module makes the app the business's own, inside the same
generators (agentic_core/api/vsb.py _build_webapp_files and _build_mobile_files; no second generator):

ARCHETYPES (FU-3155). A small set of business archetypes, each naming the application modules it needs out of
MODULES - only those, never all eleven. An entity's archetype is derived by the stated rules of ARCHETYPE_RULES from
its own recorded concept: the sentences G109's designer reads (agentic_core/org/design.py read_concept, SOURCES), its
domain, and the archetype of its organisation design (design.archetype). The first rule that holds names it; where
none holds it is "general". Deterministic, no model.

G115b (P18.9 part 2; rows FU-3176..FU-3180):
- THE FOUNDER CONFIRMS THE ARCHETYPE (FU-3176). The rules above PROPOSE (proposed()); the entity's owner, a person at
  their own session, confirms that archetype or chooses another (POST /api/v1/vsb/{id}/app-archetype, in
  agentic_core/api/vsb.py). archetype() reads the confirmed one in place of the proposal. Nothing here ever writes it.
- THE THREE REMAINING KITS (FU-3177): courses (adults only: no age or date of birth is asked - an enrolment the learner
  has not declared "I am 18 or over" is refused on the device, and nothing about the answer is kept; no AI-composed Qur'an Arabic - a draft sentence in Arabic script is never shown),
  intake-and-proposals and requests-and-reports, each with only its archetype's modules and the same rules as the
  first two. Every kit, the care-type ones above all, carries no clinical content and asks for no health field.
- THE REAL OFFER (FU-3178): the entity's own products and services and its terms, from the offer its owner recorded
  (POST /api/v1/vsb/{id}/offer); a price is shown only where the owner approved it; never Workstation's own pricing
  (nothing here reads the platform's price catalogue); no payment and no checkout (REAL_MONEY_ENABLED is not read and
  stays the Owner's switch); no testimonial and no invented figure.

TWO SOLUTION KITS, BUILT (FU-3156, FU-3157): the appointments kit and the catalogue-and-orders kit, the first two the
plan names (wave4.md G115, its draft rows 4212 and 4213). Each kit's modules are generated client-side (KIT_JS, vanilla JS,
no build) and filled with the entity's OWN information: a sentence the record says the founder wrote (the stated
problem; a concept or body section whose source is "founder") stands as the business's own; a sentence another
writer composed is shown only marked as a draft awaiting the owner; the floor's narration is never shown. Payment is
"not available": an order is a request the business confirms; no money moves.

THE KITS' COMMON PART (FU-3158): device persistence (localStorage, under a key named by the entity's own id, so two
entities' apps on one origin never read each other's records) with export to a file and import from one; the data is
inline in the page and the page's Content-Security-Policy says connect-src 'none', so the app makes no network call;
a generated kit carrying one is refused before anything is written (refuse_outbound); the platform's tokens in light
and dark; on the phone surface, the existing PWA (manifest scoped to its own folder, service worker). It is an
installable WEB app and is never called a store app.

COVERAGE, MEASURED (FU-3159): for each entity and surface, which of its archetype's required modules exist in the app
as generated - read back from the written bytes (the data file's modules and the script's renderers), never from
what the generator meant to write - kept as a generated record beside the app and in the manifest.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Dict, List, Optional, Tuple

KITS_MODULE = "agentic_core/vbs/kits.py"
VERSION = 2                   # G115b: three more kits, the confirmed archetype, the real offer

#  the application modules an archetype may need (id -> label)
MODULES: Dict[str, str] = {
    "customer_portal": "Customer portal", "products_services": "Products and services", "orders": "Orders",
    "projects_workflows": "Projects and workflows", "support": "Support", "reporting": "Reporting",
    "documents": "Documents", "scheduling": "Scheduling", "records": "Records", "resources": "Resources",
    "organisation": "Organisation",
}

#  each archetype's required modules - only the modules the entity requires
ARCHETYPES: Dict[str, Tuple[str, ...]] = {
    "appointments": ("customer_portal", "products_services", "scheduling", "records", "reporting", "organisation"),
    "catalogue_orders": ("customer_portal", "products_services", "orders", "resources", "reporting", "organisation"),
    "courses": ("customer_portal", "products_services", "scheduling", "records", "documents", "reporting",
                "organisation"),
    "intake_proposals": ("customer_portal", "projects_workflows", "documents", "records", "reporting",
                         "organisation"),
    "requests_reports": ("customer_portal", "support", "projects_workflows", "records", "reporting", "organisation"),
    "general": ("records", "reporting", "organisation"),
}

#  the kits built: G115a's two, then G115b's three. "general" names no business shape, so it has no kit
KITS_BUILT: Tuple[str, ...] = ("appointments", "catalogue_orders", "courses", "intake_proposals", "requests_reports")
KIT_NOT_BUILT = ("no solution kit exists for the {a} archetype: no stated rule found the shape of this business, so "
                 "the app stays the platform's standard template and its coverage record says which required modules "
                 "are missing. The owner may confirm another archetype (POST /api/v1/vsb/{{id}}/app-archetype)")

APPOINTMENT_WORDS = ("appointment", "booking", "book", "session", "consultation", "clinic", "salon", "treatment",
                     "therapy", "massage", "haircut", "visit", "slot")
ORDER_WORDS = ("order", "shop", "sell", "sale", "buy", "catalogue", "menu", "stock", "basket", "delivery", "bread",
               "cake", "box", "goods")
COURSE_WORDS = ("course", "lesson", "tutoring", "tuition", "class", "workshop", "curriculum", "learner")
PROPOSAL_WORDS = ("proposal", "quote", "consultancy", "consulting", "brief", "contract", "engagement", "tender")
REQUEST_WORDS = ("request", "report", "repair", "maintenance", "fault", "complaint", "issue", "ticket")

#  (archetype, the rule as stated). The first rule that holds names the archetype.
ARCHETYPE_RULES: Tuple[Tuple[str, str], ...] = (
    ("courses", "the record's domain is education, or its organisation design is 'learning', or its recorded "
                "concept states courses or lessons"),
    ("appointments", "its recorded concept states appointments, bookings or sessions, or its organisation design is "
                     "'care_service'"),
    ("catalogue_orders", "its recorded concept states orders, a shop or goods for sale, or its organisation design "
                         "is 'physical_trade'"),
    ("intake_proposals", "its recorded concept states proposals, quotes or client briefs, or its organisation "
                         "design is 'legal_service'"),
    ("requests_reports", "its recorded concept states requests, reports, repairs or faults, or its organisation "
                         "design is 'community_nonprofit'"),
    ("general", "no rule above holds"),
)
ARCHETYPE_BASIS = ("proposed by the stated rules of agentic_core/vbs/kits.py ARCHETYPE_RULES from the entity's own "
                   "record; no model; it stands as proposed until the entity's owner confirms it")
CONFIRMED_BASIS = ("confirmed by the entity's owner, a person at their own session (POST "
                   "/api/v1/vsb/{id}/app-archetype); the rules' proposal is kept beside it")
PROPOSES_ONLY = ("the rules propose an archetype; only the entity's owner confirms one. Generating an app, reading "
                 "the design or reading this record never writes a confirmation")

#  G115b - the care-type entity: its kit carries no clinical content and asks for no health field
CARE_DOMAINS = ("care", "health", "healthcare")
CLINICAL_WORDS = ("diagnose", "diagnosis", "diagnoses", "symptom", "medication", "medicine", "prescription",
                  "prescribe", "dosage", "dose", "clinical", "disease", "illness", "disorder", "cure", "cures",
                  "treats", "patient record", "medical history", "allergy", "allergies")
HEALTH_FIELD_WORDS = ("health", "medical", "medication", "allerg", "symptom", "diagnos", "condition", "disab",
                      "pregnan", "nhs", "gp", "doctor", "prescri", "blood", "weight", "height", "birth")
NO_CLINICAL = ("This app carries no clinical content and asks for no health information: write nothing about "
               "anyone's health here.")
#  G115b - the courses kit is for adults only
ADULT_AGE = 18
ADULTS_ONLY = ("Courses here are for adults only (18 or over). An enrolment for anyone under 18 is refused, and no "
               "age is kept.")
#  G115b review 1 - the enrolment asks no age and no date of birth: the learner ticks "I am 18 or over" themselves, the
#  box starts unticked, and nothing about the answer is kept or sent (an enrolment holds who, what, when and its state)
ADULT_DECLARATION = "I am 18 or over"
CHILD_AGE = (r"\b(?:child|children|kids?|pupils?|toddlers?|teens?|teenagers?|juniors?|under[- ]1[0-8]s?|"
             r"under[- ]?(?:[1-9]|1[0-7])\b|year\s*(?:[1-9]|1[0-3])\b|key stage|ages?\s*(?:[1-9]|1[0-7])\b|"
             r"aged\s*(?:[1-9]|1[0-7])\b|(?:[1-9]|1[0-7])\s*(?:-|to)\s*(?:[1-9]|1[0-7])\s*(?:year|yr)s?)")
ARABIC_SCRIPT = r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]"
#  G115b (FU-3178) - the real offer states what the business offers; no testimonial and no invented figure
TESTIMONIAL = (r"testimonial", r"\bstars?\b", r"\u2605", r"\brated\b", r"\bratings?\b",
               r"\b(?:said|says)\s*[:\u2013\u2014-]?\s*[\"\u201c]", r"[\"\u201c][^\"\u201d]{6,}[\"\u201d]\s*[-\u2013\u2014]\s*[A-Z]",
               r"\bhappy (?:customers|clients)\b", r"\btrusted by\b", r"\baward[- ]winning\b")
FIGURE_CLAIM = (r"\b\d[\d,.]*\s*%", r"\b\d[\d,.]*\+?\s*(?:customers|clients|users|members|learners|students|"
                r"families|people|orders|bookings|years? of experience)\b", r"\bnumber one\b|\b#1\b|\bno\.? ?1\b")
OFFER_KINDS = ("product", "service", "course")
OFFER_MAX_ITEMS = 40
OFFER_BASIS = ("the business's own offer, as its owner recorded it (POST /api/v1/vsb/{id}/offer). A price is shown "
               "only where the owner approved it. Never the platform's own pricing, and no payment is taken here.")
NOT_SOLD = "Not for sale: this offer carries the Qur'an's text, which takes no price."
PRICE_NOT_SHOWN = "Price on request: the owner has not approved a price for this."

APPROVED, DRAFT = "approved", "draft"
DRAFT_LABEL = "Draft - written for the business, not yet approved by its owner"
APPROVED_LABEL = "From the owner's own record"
PAYMENT_NONE = ("No payment is taken in this app: the business confirms each request with you and agrees with you "
                "how it is paid.")
PAYMENT = ("Payment is not available in this app: an order is a request that the business confirms with you. No "
           "money is taken here.")
STORE_STATEMENT = ("An installable web app (add it to your home screen from the browser). It is not a store app and "
                   "is not published in any app store.")
DEVICE_STATEMENT = ("What you enter is kept on this device only, in this browser. Nothing is sent anywhere: the app "
                    "makes no network call. Export saves a file you keep; import reads one back.")

#  outbound primitives a kit's script or page may never carry (FU-3158)
OUTBOUND = (r"\bfetch\s*\(", r"XMLHttpRequest", r"\bWebSocket\b", r"sendBeacon", r"\bEventSource\b",
            r"https?://", r"\bimportScripts\s*\(", r"<form\b[^>]*\baction\s*=")
CSP = ("default-src 'self'; connect-src 'none'; object-src 'none'; frame-src 'none'; form-action 'none'; "
       "img-src 'self' data:; style-src 'self'; script-src 'self' 'sha256-{sw}'")
SW_REGISTER = "if('serviceWorker' in navigator){navigator.serviceWorker.register('sw.js').catch(function(){});}"


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


# ── the archetype ──────────────────────────────────────────────────────────────────────────────────────────────────
def _texts(vsb: Dict[str, Any]) -> List[Tuple[str, str]]:
    from agentic_core.org import design as _d
    return [(path, _d._field(vsb, path)) for path, _ in _d.SOURCES]


def _first_hit(vsb: Dict[str, Any], words) -> Optional[Dict[str, str]]:
    from agentic_core.org import design as _d
    for path, text in _texts(vsb):
        if _looks_floor(text):
            continue
        for s in _d._sentences(text):
            hit = _d._has(s, words)
            if hit:
                return {"field": path, "quote": s[:240], "words": ", ".join(hit)}
    return None


def _design_archetype(vsb: Dict[str, Any]) -> str:
    od = vsb.get("organisation_design")
    if isinstance(od, dict) and isinstance(od.get("archetype"), dict) and od["archetype"].get("value"):
        return str(od["archetype"]["value"])
    from agentic_core.org import design as _d
    return _d.archetype(vsb, _d.read_concept(vsb))["value"]


def archetype(vsb: Dict[str, Any]) -> Dict[str, Any]:
    """G115b (FU-3176) - the entity's application archetype: the one its owner confirmed, else the rules' proposal.
    {value, rule, evidence, design_archetype, basis, required, confirmed, proposed}. Reads; never writes."""
    prop = proposed(vsb)
    c = confirmation(vsb)
    if c is None:
        return dict(prop, confirmed=False, proposed=prop["value"])
    a = c["value"]
    return {"value": a, "rule": "confirmed by the entity's owner", "evidence": prop["evidence"],
            "design_archetype": prop["design_archetype"], "basis": CONFIRMED_BASIS, "required": list(ARCHETYPES[a]),
            "confirmed": True, "proposed": prop["value"], "confirmed_at": c.get("at"),
            "differs_from_proposal": a != prop["value"]}


def confirmation(vsb: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The owner's confirmation as the record holds it, when it names a known archetype; None otherwise (a value
    the record holds that names none is never read as confirmed)."""
    c = vsb.get("app_archetype")
    if isinstance(c, dict) and c.get("value") in ARCHETYPES and c.get("by_person") is True:
        return c
    return None


def confirmation_record(vsb: Dict[str, Any], value: str, by: str, at: str) -> Dict[str, Any]:
    """What the owner's act writes on the entity (the route writes it; nothing in this module does)."""
    if value not in ARCHETYPES:
        raise Refused(422, f"'{str(value)[:30]}' is not an archetype ({', '.join(ARCHETYPES)}). Nothing was written.")
    prop = proposed(vsb)
    prev = confirmation(vsb)
    hist = list(vsb.get("app_archetype", {}).get("history") or []) if isinstance(vsb.get("app_archetype"), dict) else []
    if prev:
        hist.append({"value": prev["value"], "by": prev.get("by"), "at": prev.get("at")})
    return {"value": value, "by": by, "at": at, "by_person": True, "proposed": prop["value"],
            "proposed_rule": prop["rule"], "proposed_evidence": prop["evidence"], "history": hist[-20:],
            "basis": CONFIRMED_BASIS}


def proposed(vsb: Dict[str, Any]) -> Dict[str, Any]:
    """The archetype the stated rules propose: {value, rule, evidence, design_archetype, basis, required}."""
    dom = str(vsb.get("domain") or "").strip().lower()
    da = _design_archetype(vsb)
    tests = (
        ("courses", ({"field": "domain", "quote": dom} if dom == "education" else
                     {"field": "organisation_design.archetype", "quote": da} if da == "learning" else
                     _first_hit(vsb, COURSE_WORDS))),
        ("appointments", _first_hit(vsb, APPOINTMENT_WORDS) or
         ({"field": "organisation_design.archetype", "quote": da} if da == "care_service" else None)),
        ("catalogue_orders", _first_hit(vsb, ORDER_WORDS) or
         ({"field": "organisation_design.archetype", "quote": da} if da == "physical_trade" else None)),
        ("intake_proposals", _first_hit(vsb, PROPOSAL_WORDS) or
         ({"field": "organisation_design.archetype", "quote": da} if da == "legal_service" else None)),
        ("requests_reports", _first_hit(vsb, REQUEST_WORDS) or
         ({"field": "organisation_design.archetype", "quote": da} if da == "community_nonprofit" else None)),
    )
    rules = dict(ARCHETYPE_RULES)
    for name, ev in tests:
        if ev:
            return {"value": name, "rule": rules[name], "evidence": ev, "design_archetype": da,
                    "basis": ARCHETYPE_BASIS, "required": list(ARCHETYPES[name])}
    return {"value": "general", "rule": rules["general"], "evidence": None, "design_archetype": da,
            "basis": ARCHETYPE_BASIS, "required": list(ARCHETYPES["general"])}


# ── the entity's own information, approved or draft ───────────────────────────────────────────────────────────────
def is_care(vsb: Dict[str, Any]) -> bool:
    """A care-type entity: its domain is care or health, or its organisation design is 'care_service'."""
    return str(vsb.get("domain") or "").strip().lower() in CARE_DOMAINS or _design_archetype(vsb) == "care_service"


def clinical(text: str) -> List[str]:
    from agentic_core.org import design as _d
    return _d._has(text or "", CLINICAL_WORDS)


def child_age(text: str) -> Optional[str]:
    """A child's age or children the text names, else None. G115b review 1 - the platform's own children's-stage rule
    (agentic_core/ai/data_class.children_stage_named: the 11-plus, SATs, a school grade, schoolchildren, minors,
    "12-year-olds", someone's son or daughter ...) is read too, so a kit never reads children more narrowly than the
    platform does."""
    m = re.search(CHILD_AGE, text or "", re.I)
    if m:
        return m.group(0)
    from agentic_core.ai.data_class import children_stage_named
    return children_stage_named(text or "") or None


def claims(text: str) -> Optional[str]:
    """A testimonial or a claimed figure the text carries (the first found), else None."""
    for pat in TESTIMONIAL + FIGURE_CLAIM:
        m = re.search(pat, text or "", re.I)
        if m:
            return m.group(0)
    return None


def _sells(vsb: Dict[str, Any]) -> bool:
    """Whether the entity's own offer carries a price its owner approved."""
    rec = vsb.get("offer") if isinstance(vsb.get("offer"), dict) else {}
    return rec.get("by_person") is True and any(isinstance(it, dict) and it.get("price_approved") is True and it.get("price")
                                                for it in rec.get("items") or [])


def _offer_text(items: Any, terms: Any) -> str:
    """Every word of an offer, in the order a page shows them."""
    return " ".join([str(it.get(k) or "") for it in items or [] if isinstance(it, dict)
                     for k in ("name", "description", "terms", "price")] + [str(terms or "")])


def left_out(vsb: Dict[str, Any], text: str, status: str) -> Optional[str]:
    """Why a sentence of the record is not shown in the app, or None: clinical content in a care-type entity's app
    (whoever wrote it); and, of a draft no person approved, Arabic script (no AI-composed Qur'an Arabic), a
    testimonial or a claimed figure."""
    if is_care(vsb) and clinical(text):
        return "clinical content"
    if child_age(text) and archetype(vsb)["value"] == "courses":
        #  G115b review 1 - an adults-only courses app never shows a sentence offering a course to children, whoever
        #  wrote it (the offer refuses the same; the record's own prose is read the same way)
        return "children named in an adults-only courses app"
    if _sells(vsb):
        #  review 1 of G152 - an entity whose offer carries a price shows the Qur'an's sourced text nowhere in its app, its
        #  data file or its website: its licence's word on commercial use is not settled
        from agentic_core.economy.not_for_sale import source_text_in
        if source_text_in(text):
            return "the Qur'an's sourced text in the app of an entity that sells"
    if status != APPROVED:
        if re.search(ARABIC_SCRIPT, text or ""):
            return "Arabic script in a draft no person approved"
        if claims(text):
            return "a testimonial or a figure in a draft no person approved"
    return None


def omit_left_out(vsb: Dict[str, Any], data: Any, skip: tuple = ("kit",)) -> Any:
    """G116 review 2 - the record's prose as an app's data file carries it (data.json, served beside the kit's page),
    without the sentences no app of this entity shows whoever wrote them (left_out's first two rules: clinical content
    in a care-type app, children named in an adults-only courses app). A text with no such sentence is unchanged."""
    from agentic_core.org import design as _d
    if isinstance(data, dict):
        return {k: (v if k in skip else omit_left_out(vsb, v, ())) for k, v in data.items()}
    if isinstance(data, list):
        return [omit_left_out(vsb, v, ()) for v in data]
    if isinstance(data, str):
        ss = _d._sentences(data)
        if any(left_out(vsb, s, APPROVED) for s in ss):
            return " ".join(s for s in ss if not left_out(vsb, s, APPROVED))
    return data


def _looks_floor(text: str) -> bool:
    from agentic_core.api.vsb import _looks_like_floor
    low = (text or "").lower()
    return (not low.strip()) or _looks_like_floor(text) or "content pending" in low or "native structured" in low \
        or "awaits the owned model" in low


def _section_of(path: str) -> str:
    return path.split(".")[-1]


def field_status(vsb: Dict[str, Any], path: str) -> str:
    """APPROVED when the record says the founder wrote it (the stated problem; a concept or body section whose
    recorded source is "founder"), else DRAFT."""
    if path == "challenge":
        return APPROVED
    sec = _section_of(path)
    src = vsb.get("body_sources") if isinstance(vsb.get("body_sources"), dict) else {}
    if src.get(sec) == "founder" or (sec == "concept" and vsb.get("concept_source") == "founder"):
        return APPROVED
    return DRAFT


def statements(vsb: Dict[str, Any], words=None, limit: int = 6) -> List[Dict[str, str]]:
    """The record's sentences (holding one of `words` when given), each with its field and its status; the floor's
    narration is left out. Approved sentences come first."""
    from agentic_core.api.vsb import _public_prose
    from agentic_core.org import design as _d
    out: List[Dict[str, str]] = []
    seen = set()
    for path, text in _texts(vsb):
        if _looks_floor(text):
            continue
        status = field_status(vsb, path)
        for s in _d._sentences(_public_prose(text)):
            if len(s) < 8 or s.lower() in seen or _looks_floor(s):
                continue
            if words and not _d._has(s, words):
                continue
            if left_out(vsb, s, status):
                continue
            seen.add(s.lower())
            out.append({"text": s[:280], "field": path, "status": status,
                        "label": APPROVED_LABEL if status == APPROVED else DRAFT_LABEL})
    out.sort(key=lambda r: 0 if r["status"] == APPROVED else 1)
    return out[:limit]


# ── G115b (FU-3178): the real offer, from the owner's own record ──────────────────────────────────────────────────
def _clean(v: Any, n: int) -> str:
    return " ".join(str(v or "").split())[:n]


def offer_record(vsb: Dict[str, Any], items: List[Dict[str, Any]], terms: str, by: str, at: str) -> Dict[str, Any]:
    """Check the offer the owner recorded and shape what the route writes on the entity, or raise Refused (422) with
    the reason: nothing is written. Refused: an item with no name or an unknown kind; a testimonial or a claimed
    figure; clinical content in a care-type entity's offer; a course for children (the courses kit is for adults
    only); a price on what is not for sale (agentic_core/economy/not_for_sale.py, the one register); a price the
    owner did not approve is not kept."""
    from agentic_core.economy import not_for_sale
    if not isinstance(items, list) or len(items) > OFFER_MAX_ITEMS:
        raise Refused(422, f"An offer is a list of at most {OFFER_MAX_ITEMS} items. Nothing was written.")
    courses = archetype(vsb)["value"] == "courses"
    out: List[Dict[str, Any]] = []
    terms = _clean(terms, 1200)
    for i, it in enumerate(items):
        it = it if isinstance(it, dict) else {}
        name, desc = _clean(it.get("name"), 120), _clean(it.get("description"), 600)
        kind = str(it.get("kind") or "service")
        price, iterms = _clean(it.get("price"), 60), _clean(it.get("terms"), 400)
        where = f"Item {i + 1} ({name or 'no name'})"
        if not name:
            raise Refused(422, f"{where} has no name. Nothing was written.")
        if kind not in OFFER_KINDS:
            raise Refused(422, f"{where}: '{kind[:20]}' is not a kind ({', '.join(OFFER_KINDS)}). Nothing was written.")
        text = " ".join((name, desc, iterms, price))
        c = claims(text)
        if c:
            raise Refused(422, f"{where} carries a testimonial or a claimed figure ({c!r}): the offer states what the "
                               "business offers, never what someone said of it or a number not on its record. "
                               "Nothing was written.")
        if is_care(vsb) and clinical(text):
            raise Refused(422, f"{where} carries clinical content ({', '.join(clinical(text))}): a care-type "
                               "business's app carries none. Nothing was written.")
        if (courses or kind == "course") and child_age(text):
            raise Refused(422, f"{where} names a child's age or children ({child_age(text)!r}): courses here are for "
                               "adults only. Nothing was written.")
        approved = bool(it.get("price_approved")) and bool(price)
        if approved:
            ex = not_for_sale.named_exclusion({"domain": vsb.get("domain"), "type": kind, "title": name,
                                               "brief": " ".join((desc, iterms))})
            if ex:
                raise Refused(422, f"{where} is not for sale, so it carries no price: {ex['what']} ({ex['ruling']}). "
                                   "Nothing was written.")
        out.append({"id": f"o{i + 1}", "kind": kind, "name": name, "description": desc, "terms": iterms,
                    "price": price if approved else "", "price_approved": approved})
    c = claims(terms)
    if c or (is_care(vsb) and clinical(terms)) or (courses and child_age(terms)):
        raise Refused(422, "The offer's terms carry a testimonial, a figure, clinical content or a child's age. "
                           "Nothing was written.")
    if any(x["price_approved"] for x in out):
        why = not_for_sale.source_text_refusal(_offer_text(out, terms))   # review 1 of G152: beside a price, or in parts
        if why:
            raise Refused(422, f"The offer carries a price, and read as a whole {why}. Nothing was written.")
    prev = vsb.get("offer") if isinstance(vsb.get("offer"), dict) else {}
    hist = list(prev.get("history") or [])
    if prev.get("at"):
        hist.append({"at": prev.get("at"), "by": prev.get("by"), "items": len(prev.get("items") or [])})
    return {"items": out, "terms": terms, "by": by, "at": at, "by_person": True, "history": hist[-20:],
            "basis": OFFER_BASIS}


def offer_for(vsb: Dict[str, Any]) -> Dict[str, Any]:
    """What the app shows of the offer: only the owner's own record, read again under today's rules (an item that a
    rule now refuses is left out, said by count); a price only where the owner approved it."""
    rec = vsb.get("offer") if isinstance(vsb.get("offer"), dict) else {}
    if rec.get("by_person") is not True:
        return {"items": [], "terms": "", "recorded": False, "basis": OFFER_BASIS,
                "note": "The owner has not recorded the offer yet."}
    from agentic_core.economy import not_for_sale
    #  review 1 of G152 - an offer recorded before the rule: no price is shown beside the sourced text
    unsold = _sells(vsb) and not_for_sale.source_text_in(_offer_text(rec.get("items"), rec.get("terms"))) is not None
    shown, out_n = [], 0
    courses = archetype(vsb)["value"] == "courses"
    for it in rec.get("items") or []:
        if not isinstance(it, dict) or not it.get("name"):
            continue
        text = " ".join(str(it.get(k) or "") for k in ("name", "description", "terms", "price"))
        if claims(text) or (is_care(vsb) and clinical(text)) or ((courses or it.get("kind") == "course")
                                                                 and child_age(text)):
            out_n += 1
            continue
        ok = it.get("price_approved") is True and bool(it.get("price")) and not unsold
        shown.append({"kind": str(it.get("kind") or "service"), "name": _clean(it["name"], 120),
                      "description": _clean(it.get("description"), 600), "terms": _clean(it.get("terms"), 400),
                      "price": _clean(it["price"], 60) if ok else "",
                      "price_note": "" if ok else NOT_SOLD if unsold else PRICE_NOT_SHOWN})
    terms = _clean(rec.get("terms"), 1200)
    if claims(terms) or (is_care(vsb) and clinical(terms)) or (courses and child_age(terms)):
        terms, out_n = "", out_n + 1
    return {"items": shown, "terms": terms, "recorded": True, "recorded_at": rec.get("at"), "left_out": out_n,
            "basis": OFFER_BASIS, "payment": PAYMENT_NONE}


def _org_roles(vsb: Dict[str, Any]) -> List[Dict[str, str]]:
    od = vsb.get("organisation_design")
    roles = od.get("roles") if isinstance(od, dict) else None
    if not isinstance(roles, list):
        return []
    keep = [r for r in roles if isinstance(r, dict) and r.get("state") in ("active", "pooled")
            and r.get("tier") in ("board", "ceo", "csuite")]
    return [{"title": str(r.get("title") or r.get("seat_id")), "state": str(r["state"])} for r in keep][:16]


#  each kit's act on its first screen, and the module it opens
ACTS = {"appointments": ("Book an appointment", "scheduling"), "catalogue_orders": ("Place an order", "orders"),
        "courses": ("Enrol on a course", "scheduling"), "intake_proposals": ("Describe what you need",
                                                                            "projects_workflows"),
        "requests_reports": ("Make a request or report a fault", "support")}
#  what each kit's reporting counts: (label, the device list, its states)
REPORT_ROWS = {
    "appointments": [["Bookings", "bookings", ["requested", "confirmed", "cancelled"]]],
    "catalogue_orders": [["Orders", "orders", ["requested", "confirmed", "cancelled"]]],
    "courses": [["Enrolments", "enrolments", ["requested", "confirmed", "cancelled"]]],
    "intake_proposals": [["Briefs", "briefs", ["received", "proposal drafted", "accepted", "declined"]],
                         ["Documents", "documents", ["draft", "final"]]],
    "requests_reports": [["Requests and reports", "requests", ["open", "in progress", "done", "closed"]]],
}
WORKFLOW = {"intake_proposals": {"list": "briefs", "stages": ["received", "proposal drafted", "accepted", "declined"],
                                 "note": "Each brief a client describes, moved by the owner from received to a "
                                         "proposal drafted, then accepted or declined as the client answers."},
            "requests_reports": {"list": "requests", "stages": ["open", "in progress", "done", "closed"],
                                 "note": "Each request or report, moved by the business from open to in progress "
                                         "to done; a person closes it."}}
RECORDS_NOTE = {"appointments": "Each customer who booked on this device, with what they asked for.",
                "catalogue_orders": "Each customer who ordered on this device, with what they asked for.",
                "courses": "Each adult who asked to enrol on this device, with the course.",
                "intake_proposals": "Each client who described a need on this device, with their briefs.",
                "requests_reports": "Each person who made a request or a report on this device."}
DOCUMENTS_NOTE = {"courses": "The course materials the owner keeps for each course, on this device.",
                  "intake_proposals": "The proposals the owner drafts for each brief, kept on this device. Nothing "
                                      "is sent: the owner shares a final one with the client themselves."}


def _module(mid: str, vsb: Dict[str, Any], kit: str) -> Dict[str, Any]:
    from agentic_core.org import design as _d
    if mid == "customer_portal":
        offer = statements(vsb, None, 3)
        act, go = ACTS[kit]
        return {"offer": offer, "device": DEVICE_STATEMENT, "act": act, "go": go}
    if mid == "products_services":
        items = statements(vsb, _d.FACET_WORDS["products"] + ("service", "offer", "course"), 6)
        return {"items": items, "owner_adds": "The owner adds each service or product, with its price if any, on "
                                              "this device; nothing here is invented for the business."}
    if mid == "scheduling":
        if kit == "courses":
            return {"note": "Choose a course and give your name. The business confirms each enrolment; until then "
                            "it is requested.", "states": ["requested", "confirmed", "cancelled"],
                    "adults_only": ADULTS_ONLY, "adult_age": ADULT_AGE, "declaration": ADULT_DECLARATION,
                    "mode": "enrol"}
        return {"note": "Choose a service, a day and a time. The business confirms each booking; until then it is "
                        "requested.", "states": ["requested", "confirmed", "cancelled"], "mode": "book"}
    if mid == "orders":
        return {"payment": PAYMENT, "states": ["requested", "confirmed", "cancelled"]}
    if mid == "resources":
        return {"note": "The owner keeps the stock of each product here, on this device."}
    if mid == "records":
        return {"note": RECORDS_NOTE[kit]}
    if mid == "reporting":
        return {"note": "Counted from the records on this device, when you open this tab.", "rows": REPORT_ROWS[kit]}
    if mid == "organisation":
        return {"roles": _org_roles(vsb), "note": "The roles of this business's organisation that are active or "
                                                  "pooled now (its organisation design)."}
    if mid == "documents":
        return {"note": DOCUMENTS_NOTE[kit], "states": ["draft", "final"]}
    if mid == "projects_workflows":
        return dict(WORKFLOW[kit])
    if mid == "support":
        return {"note": "Make a request or report a fault. It is kept on this device for the business to see; "
                        "nothing is sent.", "kinds": ["request", "report"]}
    return {}


def kit_for(vsb: Dict[str, Any]) -> Dict[str, Any]:
    """The kit record for the entity: its archetype, the required modules, and - for a built kit - each module's
    content from the entity's own record and its real offer. Built only from `vsb`: nothing of another entity, and
    nothing of the platform's own pricing, enters it."""
    arch = archetype(vsb)
    a = arch["value"]
    vid = str(vsb.get("vsb_id") or "")
    rec: Dict[str, Any] = {"kit_version": VERSION, "archetype": arch, "required": arch["required"],
                           "built": a in KITS_BUILT, "kit": a if a in KITS_BUILT else None,
                           "store_key": "ws-kit:" + vid, "entity": vid,
                           "store": STORE_STATEMENT, "device": DEVICE_STATEMENT,
                           "archetype_note": ("Confirmed by the owner." if arch["confirmed"] else
                                              "Proposed by stated rules; the owner has not confirmed it yet.")}
    if a in KITS_BUILT:
        rec["modules"] = {m: dict(_module(m, vsb, a), label=MODULES[m]) for m in arch["required"]}
        rec["offer"] = offer_for(vsb)
        rec["care"] = NO_CLINICAL if is_care(vsb) else ""
    else:
        rec["modules"] = {}
        rec["not_built"] = KIT_NOT_BUILT.format(a=a)
    return rec


# ── the page, its script, the refusal of an outbound call ─────────────────────────────────────────────────────────
def sw_hash() -> str:
    import base64
    return base64.b64encode(hashlib.sha256(SW_REGISTER.encode("utf-8")).digest()).decode("ascii")


def inline_json(data: Dict[str, Any]) -> str:
    #  every "<" as the JSON escape \u003c: the page's data can close no script and open no comment, and it stays
    #  JSON that JSON.parse reads ("<\\!--" was not: \! is no JSON escape - G115a review 2)
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


#  G115b - what a kit's page carries inline: only what its script renders (never the plan record's prose beside it,
#  which a care-type rule, the courses rule or the offer's rules have not read). data.json beside it is the record.
PAGE_KEYS = ("name", "template_note", "footer_note", "entity_status", "kit")


def page_data(data: Dict[str, Any]) -> Dict[str, Any]:
    return {k: data[k] for k in PAGE_KEYS if k in data}


def kit_index(head: str, data: Dict[str, Any], links: str, phone: bool) -> str:
    """The kit's page: the CSP meta, the inline data, the kit's script (and on the phone, the worker's registration,
    allowed by its hash)."""
    csp = CSP.format(sw=sw_hash())
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            f"<meta http-equiv=\"Content-Security-Policy\" content=\"{csp}\">" + head +
            "</head><body><div id=\"app\"></div>" + links +
            "<script type=\"application/json\" id=\"appdata\">" + inline_json(page_data(data)) + "</script>"
            "<script src=\"kit.js\"></script>" + (f"<script>{SW_REGISTER}</script>" if phone else "") +
            "</body></html>")


def refuse_outbound(files: Dict[str, str]) -> None:
    """A kit's script and page carry no network call (FU-3158): refused, before anything is written."""
    for path, body in files.items():
        if not (path.endswith("/kit.js") or (path.endswith("/index.html") and "id=\"appdata\"" in body)):
            continue
        scan = body
        if path.endswith("/index.html"):           # the inline data is data, not code: scan the page around it
            scan = re.sub(r"<script type=\"application/json\" id=\"appdata\">.*?</script>", "", body, flags=re.S)
        for pat in OUTBOUND:
            m = re.search(pat, scan)
            if m:
                raise Refused(409, f"the generated kit's {path} carries an outbound call ({m.group(0)!r}): a kit "
                                   "makes no network call (connect-src 'none'), so nothing was written")


# ── coverage, measured from the written output ────────────────────────────────────────────────────────────────────
RENDERER = "R.{m} = function"


def measure(root, surface: str, vsb: Dict[str, Any]) -> Dict[str, Any]:
    """Which of the archetype's required modules exist in the app as written under root/surface: a module exists
    when the written page's own data carries it AND the written script renders it AND the written page loads that
    script."""
    from pathlib import Path
    base = Path(root) / surface
    arch = archetype(vsb)
    read: Dict[str, str] = {}
    digests: Dict[str, str] = {}
    for name in ("index.html", "kit.js", "data.json"):
        p = base / name
        if p.exists():
            b = p.read_bytes()
            read[name] = b.decode("utf-8", "replace")
            digests[f"{surface}/{name}"] = hashlib.sha256(b).hexdigest()
    #  the data the page itself carries and the script reads (its inline appdata), never the data.json beside it:
    #  a kit's page does not load data.json, so that file says nothing of what the app renders (G115a review 2)
    inline = re.search(r'<script type="application/json" id="appdata">(.*?)</script>', read.get("index.html", ""),
                       re.S)
    try:
        data = json.loads(inline.group(1)) if inline else {}
    except ValueError:
        data = {}
    mods = ((data.get("kit") or {}).get("modules") or {}) if isinstance(data, dict) else {}
    js = read.get("kit.js", "")
    loads = "src=\"kit.js\"" in read.get("index.html", "")
    rows = []
    for m in arch["required"]:
        has_data = isinstance(mods.get(m), dict) and bool(mods.get(m))
        has_renderer = RENDERER.format(m=m) in js
        rows.append({"module": m, "label": MODULES[m], "exists": bool(has_data and has_renderer and loads),
                     "data": has_data, "renderer": has_renderer, "page_loads_script": loads})
    present = [r["module"] for r in rows if r["exists"]]
    missing = [r["module"] for r in rows if not r["exists"]]
    return {"vsb_id": vsb.get("vsb_id"), "surface": surface, "archetype": arch["value"], "required": arch["required"],
            "present": present, "missing": missing, "modules": rows,
            "covered": f"{len(present)} of {len(arch['required'])}",
            "ratio": round(len(present) / len(arch["required"]), 3) if arch["required"] else 0.0,
            "measured_from": digests, "measured_by": KITS_MODULE + " measure",
            "basis": ("measured from the bytes written: a module exists when the written page's own data carries it, "
                      "the written kit script renders it and the written page loads that script")}


# ── the kit's client-side runtime ─────────────────────────────────────────────────────────────────────────────────
KIT_JS = r"""(function () {
  'use strict';
  var app = document.getElementById('app');
  var d = {};
  try { d = JSON.parse(document.getElementById('appdata').textContent); } catch (e) { app.textContent = 'Could not read this app\'s data.'; return; }
  var K = d.kit || {};
  var KEY = K.store_key || 'ws-kit:';
  var LISTS = ['services', 'bookings', 'orders', 'stock', 'enrolments', 'briefs', 'documents', 'requests'];
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); };
  var blank = function () { var b = {}; LISTS.forEach(function (k) { b[k] = []; }); return b; };
  function whole(v) { LISTS.forEach(function (k) { if (!Array.isArray(v[k])) v[k] = []; }); return v; }
  function load() { try { var v = JSON.parse(localStorage.getItem(KEY) || 'null'); return (v && typeof v === 'object' && v.entity === K.entity && v.db) ? whole(v.db) : blank(); } catch (e) { return blank(); } }
  var db = load();
  var notice = '';
  function save() { try { localStorage.setItem(KEY, JSON.stringify({ entity: K.entity, db: db })); } catch (e) {} }
  function stamp() { return new Date().toISOString().slice(0, 16).replace('T', ' '); }
  function said(items) { return (items || []).map(function (it) { return '<li class="' + (it.status === 'approved' ? 'approved' : 'draft') + '">' + esc(it.text) + ' <small class="tag">' + esc(it.label) + '</small></li>'; }).join(''); }
  function M(id) { return (K.modules || {})[id] || {}; }
  function val(id) { var el = document.getElementById(id); return el ? String(el.value || '').trim() : ''; }
  var O = K.offer || { items: [] };
  function offered() { return (O.items || []).map(function (o) { return o.name; }); }
  function names() { var n = offered(); db.services.forEach(function (s) { if (n.indexOf(s.name) < 0) n.push(s.name); }); return n; }
  function choose() { var n = names(); return n.length ? '<label>Choose <select id="pick">' + n.map(function (s) { return '<option>' + esc(s) + '</option>'; }).join('') + '</select></label>' : '<p class="muted">The owner has not listed anything yet, under Products and services.</p>'; }
  function offerList() {
    var rows = (O.items || []).map(function (o) { return '<li class="offer"><b>' + esc(o.name) + '</b> <small class="tag">' + esc(o.kind) + '</small>' + (o.price ? ' - <span class="price">' + esc(o.price) + '</span>' : ' <small class="muted">' + esc(o.price_note) + '</small>') + (o.description ? '<br>' + esc(o.description) : '') + (o.terms ? '<br><small>' + esc(o.terms) + '</small>' : '') + '</li>'; }).join('');
    return rows ? '<ul id="offer">' + rows + '</ul>' + (O.terms ? '<p id="offer-terms"><b>Terms:</b> ' + esc(O.terms) + '</p>' : '') + '<p class="muted">' + esc(O.payment) + '</p>' : '<p class="muted">' + esc(O.note || 'The owner has not recorded the offer yet.') + '</p>';
  }
  function stateRow(list, i, x, next) { return ' <b class="state">' + esc(x.state) + '</b>' + next.map(function (n) { return ' <button data-move="' + list + ':' + i + ':' + esc(n[1]) + '">' + esc(n[0]) + '</button>'; }).join(''); }
  function confirmable(list, i, x) { return x.state === 'requested' ? stateRow(list, i, x, [['Confirm', 'confirmed'], ['Cancel', 'cancelled']]) : stateRow(list, i, x, []); }
  var R = {};
  R.customer_portal = function () {
    var m = M('customer_portal');
    return '<h2>' + esc(d.name) + '</h2><h3>What we offer</h3>' + offerList() + (m.offer && m.offer.length ? '<h3>About us</h3><ul class="said">' + said(m.offer) + '</ul>' : '') +
      '<p class="muted">' + esc(m.device) + '</p><p><button data-go="' + esc(m.go) + '">' + esc(m.act) + '</button></p>';
  };
  R.products_services = function () {
    var m = M('products_services');
    var own = db.services.map(function (s, i) { return '<li>' + esc(s.name) + (s.price ? ' - ' + esc(s.price) : '') + ' <button data-del-service="' + i + '">Remove</button></li>'; }).join('');
    return '<h2>Products and services</h2><h3>The offer</h3>' + offerList() + (m.items && m.items.length ? '<h3>What the record says</h3><ul class="said">' + said(m.items) + '</ul>' : '') +
      '<h3>The list the owner keeps on this device</h3><ul id="services">' + (own || '<li class="muted">None added yet.</li>') + '</ul>' +
      '<p class="muted">' + esc(m.owner_adds) + '</p><label>Name <input id="svc-name"></label><label>Price (optional) <input id="svc-price"></label><button id="svc-add">Add</button>';
  };
  R.scheduling = function () {
    var m = M('scheduling');
    if (m.mode === 'enrol') {
      var en = db.enrolments.map(function (b, i) { return '<li>' + esc(b.what) + ' for ' + esc(b.who) + confirmable('enrolments', i, b) + '</li>'; }).join('');
      return '<h2>Enrol</h2><p class="muted">' + esc(m.note) + '</p><p class="adults" id="adults-only">' + esc(m.adults_only) + '</p>' + choose() + '<label>Your name <input id="en-who"></label><label><input id="en-adult" type="checkbox"> ' + esc(m.declaration || 'I am 18 or over') + '</label><button id="en-add">Ask to enrol</button><h3>Enrolments</h3><ul id="enrolments">' + (en || '<li class="muted">No enrolments yet.</li>') + '</ul>';
    }
    var rows = db.bookings.map(function (b, i) { return '<li>' + esc(b.day) + ' ' + esc(b.time) + ' - ' + esc(b.what) + ' for ' + esc(b.who) + confirmable('bookings', i, b) + '</li>'; }).join('');
    return '<h2>Scheduling</h2><p class="muted">' + esc(m.note) + '</p>' + choose() + '<label>Your name <input id="bk-who"></label><label>Day <input id="bk-day" type="date"></label><label>Time <input id="bk-time" type="time"></label><button id="bk-add">Request the booking</button><h3>Bookings</h3><ul id="bookings">' + (rows || '<li class="muted">No bookings yet.</li>') + '</ul>';
  };
  R.orders = function () {
    var m = M('orders');
    var rows = db.orders.map(function (o, i) { return '<li>' + esc(o.qty) + ' x ' + esc(o.what) + ' for ' + esc(o.who) + confirmable('orders', i, o) + '</li>'; }).join('');
    return '<h2>Orders</h2><p class="pay" id="payment">' + esc(m.payment) + '</p>' + choose() + '<label>Quantity <input id="or-qty" type="number" min="1" value="1"></label><label>Your name <input id="or-who"></label><button id="or-add">Request the order</button><h3>Orders</h3><ul id="orders">' + (rows || '<li class="muted">No orders yet.</li>') + '</ul>';
  };
  R.resources = function () {
    var m = M('resources');
    var rows = db.stock.map(function (s) { return '<li>' + esc(s.what) + ': ' + esc(s.qty) + '</li>'; }).join('');
    return '<h2>Resources</h2><p class="muted">' + esc(m.note) + '</p>' + choose() + '<label>In stock <input id="st-qty" type="number" min="0" value="0"></label><button id="st-set">Set</button><ul id="stock">' + (rows || '<li class="muted">No stock recorded.</li>') + '</ul>';
  };
  R.support = function () {
    var m = M('support');
    return '<h2>Support</h2><p class="muted">' + esc(m.note) + '</p><label>Kind <select id="rq-kind">' + (m.kinds || []).map(function (k) { return '<option>' + esc(k) + '</option>'; }).join('') + '</select></label><label>Your name <input id="rq-who"></label><label>What is it about <input id="rq-what"></label><label>Where <input id="rq-where"></label><button id="rq-add">Make it</button>' +
      '<p class="muted">' + db.requests.length + ' on this device; follow each under Projects and workflows.</p>';
  };
  R.projects_workflows = function () {
    var m = M('projects_workflows');
    var st = m.stages || [];
    var list = m.list || 'requests';
    var rows = (db[list] || []).map(function (x, i) {
      var at = st.indexOf(x.state);
      var next = list === 'briefs' ? (x.state === 'received' ? [['Proposal drafted', 'proposal drafted']] : x.state === 'proposal drafted' ? [['Accepted', 'accepted'], ['Declined', 'declined']] : []) : (at >= 0 && at < st.length - 1 ? [['Move to ' + st[at + 1], st[at + 1]]] : []);
      return '<li>' + esc(x.kind ? x.kind + ': ' : '') + esc(x.what) + (x.where ? ' (' + esc(x.where) + ')' : '') + ' - ' + esc(x.who) + stateRow(list, i, x, next) + '</li>';
    }).join('');
    var form = list === 'briefs' ? '<label>Your name <input id="br-who"></label><label>What you need <input id="br-what"></label><button id="br-add">Describe it</button>' : '';
    return '<h2>Projects and workflows</h2><p class="muted">' + esc(m.note) + '</p>' + form + '<ul id="workflow">' + (rows || '<li class="muted">Nothing yet.</li>') + '</ul>';
  };
  R.documents = function () {
    var m = M('documents');
    var rows = db.documents.map(function (x, i) { return '<li><b>' + esc(x.title) + '</b>' + (x.for ? ' for ' + esc(x.for) : '') + (x.state === 'draft' ? stateRow('documents', i, x, [['Mark final', 'final']]) : stateRow('documents', i, x, [])) + '<br><small>' + esc(x.body) + '</small></li>'; }).join('');
    return '<h2>Documents</h2><p class="muted">' + esc(m.note) + '</p><label>Title <input id="doc-title"></label><label>For (optional) <input id="doc-for"></label><label>Text <textarea id="doc-body"></textarea></label><button id="doc-add">Keep it</button><ul id="documents">' + (rows || '<li class="muted">No documents yet.</li>') + '</ul>';
  };
  R.records = function () {
    var m = M('records');
    var who = {};
    var add = function (k, s) { (who[k] = who[k] || []).push(s); };
    db.bookings.forEach(function (b) { add(b.who, 'booking: ' + b.what + ' ' + b.day); });
    db.orders.forEach(function (o) { add(o.who, 'order: ' + o.qty + ' x ' + o.what); });
    db.enrolments.forEach(function (o) { add(o.who, 'enrolment: ' + o.what); });
    db.briefs.forEach(function (o) { add(o.who, 'brief: ' + o.what); });
    db.requests.forEach(function (o) { add(o.who, o.kind + ': ' + o.what); });
    var rows = Object.keys(who).sort().map(function (k) { return '<li><b>' + esc(k) + '</b>: ' + esc(who[k].join('; ')) + '</li>'; }).join('');
    return '<h2>Records</h2><p class="muted">' + esc(m.note) + '</p><ul id="records">' + (rows || '<li class="muted">No records yet.</li>') + '</ul>';
  };
  R.reporting = function () {
    var m = M('reporting');
    var n = function (a, s) { return (a || []).filter(function (x) { return x.state === s; }).length; };
    var t = (m.rows || []).map(function (r) { return '<table class="report"><tr><th>' + esc(r[0]) + '</th>' + r[2].map(function (s) { return '<th>' + esc(s) + '</th>'; }).join('') + '</tr><tr><td>count</td>' + r[2].map(function (s) { return '<td>' + n(db[r[1]], s) + '</td>'; }).join('') + '</tr></table>'; }).join('');
    return '<h2>Reporting</h2><p class="muted">' + esc(m.note) + '</p><div id="report">' + t + '</div><p>Listed in the offer: ' + (O.items || []).length + '; kept on this device: ' + db.services.length + '</p>';
  };
  R.organisation = function () {
    var m = M('organisation');
    var rows = (m.roles || []).map(function (r) { return '<li>' + esc(r.title) + ' <small class="tag">' + esc(r.state) + '</small></li>'; }).join('');
    return '<h2>Organisation</h2><p class="muted">' + esc(m.note) + '</p><ul>' + (rows || '<li class="muted">No organisation design recorded.</li>') + '</ul>';
  };
  var mods = Object.keys(K.modules || {}).filter(function (k) { return typeof R[k] === 'function'; });
  var active = mods[0] || '';
  function exportData() {
    var blob = new Blob([JSON.stringify({ entity: K.entity, db: db }, null, 2)], { type: 'application/json' });
    var a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'app-data.json'; document.body.appendChild(a); a.click(); a.remove();
  }
  function importData(file) {
    var fr = new FileReader();
    fr.onload = function () { try { var v = JSON.parse(fr.result); if (!v || v.entity !== K.entity || !v.db) { notice = 'This file is not this business\'s data, so nothing was read from it.'; render(); return; } db = whole(v.db); save(); notice = 'Read back from the file.'; render(); } catch (e) { notice = 'The file could not be read.'; render(); } };
    fr.readAsText(file);
  }
  function render() {
    app.innerHTML = '<header><h1>' + esc(d.name) + '</h1><nav>' + mods.map(function (k) { return '<button data-tab="' + k + '" class="' + (k === active ? 'active' : '') + '">' + esc(((K.modules || {})[k] || {}).label || k) + '</button>'; }).join('') + '</nav></header>' +
      (notice ? '<p class="notice" id="notice" role="status">' + esc(notice) + '</p>' : '') +
      '<div class="content" data-module="' + esc(active) + '">' + (R[active] ? R[active]() : '') + '</div>' +
      '<footer>' + (K.care ? '<p id="no-clinical">' + esc(K.care) + '</p>' : '') + '<p>' + esc(K.store) + '</p><p>' + esc(K.device) + '</p><p><button id="kit-export">Export my data</button> <label>Import <input id="kit-import" type="file" accept="application/json"></label></p><p>' + esc(d.footer_note || '') + '</p></footer>';
    app.querySelectorAll('[data-tab]').forEach(function (b) { b.onclick = function () { active = b.dataset.tab; notice = ''; render(); }; });
    app.querySelectorAll('[data-go]').forEach(function (b) { b.onclick = function () { if (R[b.dataset.go] && mods.indexOf(b.dataset.go) >= 0) { active = b.dataset.go; notice = ''; render(); } }; });
    var on = function (id, f) { var el = document.getElementById(id); if (el) el.onclick = f; };
    var done = function (msg) { notice = msg || ''; save(); render(); };
    on('svc-add', function () { var n = val('svc-name'); if (!n) return; db.services.push({ name: n, price: val('svc-price') }); done(); });
    on('bk-add', function () { var w = val('bk-who'), p = val('pick'); if (!w || !p) return; db.bookings.push({ who: w, what: p, day: val('bk-day'), time: val('bk-time'), state: 'requested', at: stamp() }); done('Booking requested.'); });
    on('or-add', function () { var w = val('or-who'), p = val('pick'); if (!w || !p) return; db.orders.push({ who: w, what: p, qty: Math.max(1, parseInt(val('or-qty'), 10) || 1), state: 'requested', at: stamp() }); done('Order requested.'); });
    on('st-set', function () { var p = val('pick'); if (!p) return; db.stock = db.stock.filter(function (s) { return s.what !== p; }); db.stock.push({ what: p, qty: Math.max(0, parseInt(val('st-qty'), 10) || 0) }); done(); });
    on('en-add', function () {
      var w = val('en-who'), p = val('pick'), box = document.getElementById('en-adult'), min = M('scheduling').adult_age || 18;
      if (!w || !p) return;
      if (!(box && box.checked === true)) { notice = 'Refused: this course is for adults only (' + min + ' or over), so nothing was kept.'; render(); return; }
      db.enrolments.push({ who: w, what: p, state: 'requested', at: stamp() }); done('Enrolment requested.');
    });
    on('br-add', function () { var w = val('br-who'), t = val('br-what'); if (!w || !t) return; db.briefs.push({ who: w, what: t, state: 'received', at: stamp() }); done('Brief received.'); });
    on('rq-add', function () { var w = val('rq-who'), t = val('rq-what'); if (!w || !t) return; db.requests.push({ who: w, kind: val('rq-kind') || 'request', what: t, where: val('rq-where'), state: 'open', at: stamp() }); done('Kept as open.'); });
    on('doc-add', function () { var t = val('doc-title'); if (!t) return; db.documents.push({ title: t, for: val('doc-for'), body: val('doc-body'), state: 'draft', at: stamp() }); done('Kept as a draft.'); });
    on('kit-export', exportData);
    var imp = document.getElementById('kit-import'); if (imp) imp.onchange = function () { if (imp.files && imp.files[0]) importData(imp.files[0]); };
    app.querySelectorAll('[data-move]').forEach(function (b) { b.onclick = function () { var p = b.getAttribute('data-move').split(':'); var row = (db[p[0]] || [])[+p[1]]; if (row && LISTS.indexOf(p[0]) >= 0) { row.state = p.slice(2).join(':'); done(); } }; });
    app.querySelectorAll('[data-del-service]').forEach(function (b) { b.onclick = function () { db.services.splice(+b.dataset.delService, 1); done(); }; });
  }
  render();
})();
"""

KIT_CSS = ("label{display:block;font-size:13px;color:var(--mut);margin-top:6px}select{width:100%;padding:9px 12px;"
           "border:1px solid var(--line);border-radius:9px;margin-bottom:10px;background:var(--card);color:var(--ink)}"
           "button{border:1px solid var(--line);background:var(--card);color:var(--ink);font-weight:700;"
           "font-size:13px;padding:7px 14px;border-radius:9px;cursor:pointer}"
           ".said li.draft{border-left:3px solid var(--line);padding-left:8px;color:var(--mut)}"
           ".tag{color:var(--mut);font-weight:600}.state{text-transform:uppercase;font-size:11px}"
           ".pay{border:1px solid var(--line);border-radius:9px;padding:8px 12px;background:var(--raised)}"
           "table{border-collapse:collapse;margin-bottom:8px}td,th{border:1px solid var(--line);padding:6px 10px}"
           "textarea{width:100%;min-height:80px;padding:9px 12px;border:1px solid var(--line);border-radius:9px;"
           "background:var(--card);color:var(--ink)}.price{font-weight:700}"
           ".notice{margin:0;padding:8px 24px;border-bottom:1px solid var(--line);background:var(--raised)}")
