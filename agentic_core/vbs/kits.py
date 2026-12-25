"""THE APPLICATION IS THE BUSINESS'S OWN (G115a, P18.9 part 1; rows FU-3155..FU-3159).

The generated web app and phone app were one fixed template for every entity: a viewer of its plan record that said
of itself "it does not deliver the solution". This module makes the app the business's own, inside the same
generators (agentic_core/api/vsb.py _build_webapp_files and _build_mobile_files; no second generator):

ARCHETYPES (FU-3155). A small set of business archetypes, each naming the application modules it needs out of
MODULES - only those, never all eleven. An entity's archetype is derived by the stated rules of ARCHETYPE_RULES from
its own recorded concept: the sentences G109's designer reads (agentic_core/org/design.py read_concept, SOURCES), its
domain, and the archetype of its organisation design (design.archetype). The first rule that holds names it; where
none holds it is "general". Deterministic, no model. The founder's confirmation of the archetype is G115b's.

TWO SOLUTION KITS, BUILT (FU-3156, FU-3157): the appointments kit and the catalogue-and-orders kit, the first two the
plan names (wave4.md G115, FU-3088 and FU-3089). Each kit's modules are generated client-side (KIT_JS, vanilla JS,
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
VERSION = 1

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

#  the kits built in this round (G115a); the other archetypes' kits are G115b's
KITS_BUILT: Tuple[str, ...] = ("appointments", "catalogue_orders")
KIT_NOT_BUILT = ("no solution kit is built for the {a} archetype yet (G115b builds the courses, intake-and-proposals "
                 "and requests-and-reports kits): the app stays the platform's standard template, and its coverage "
                 "record says which required modules are missing")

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
ARCHETYPE_BASIS = ("derived by the stated rules of agentic_core/vbs/kits.py ARCHETYPE_RULES from the entity's own "
                   "record; no model; the founder's confirmation is G115b's")

APPROVED, DRAFT = "approved", "draft"
DRAFT_LABEL = "Draft - written for the business, not yet approved by its owner"
APPROVED_LABEL = "From the owner's own record"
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
    """The entity's application archetype: {value, rule, evidence, design_archetype, basis, required}."""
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
            seen.add(s.lower())
            out.append({"text": s[:280], "field": path, "status": status,
                        "label": APPROVED_LABEL if status == APPROVED else DRAFT_LABEL})
    out.sort(key=lambda r: 0 if r["status"] == APPROVED else 1)
    return out[:limit]


def _org_roles(vsb: Dict[str, Any]) -> List[Dict[str, str]]:
    od = vsb.get("organisation_design")
    roles = od.get("roles") if isinstance(od, dict) else None
    if not isinstance(roles, list):
        return []
    keep = [r for r in roles if isinstance(r, dict) and r.get("state") in ("active", "pooled")
            and r.get("tier") in ("board", "ceo", "csuite")]
    return [{"title": str(r.get("title") or r.get("seat_id")), "state": str(r["state"])} for r in keep][:16]


def _module(mid: str, vsb: Dict[str, Any], kit: str) -> Dict[str, Any]:
    from agentic_core.org import design as _d
    if mid == "customer_portal":
        offer = statements(vsb, None, 3)
        return {"offer": offer, "device": DEVICE_STATEMENT,
                "act": "Book an appointment" if kit == "appointments" else "Place an order"}
    if mid == "products_services":
        items = statements(vsb, _d.FACET_WORDS["products"] + ("service", "offer"), 6)
        return {"items": items, "owner_adds": "The owner adds each service or product, with its price if any, on "
                                              "this device; nothing here is invented for the business."}
    if mid == "scheduling":
        return {"note": "Choose a service, a day and a time. The business confirms each booking; until then it is "
                        "requested.", "states": ["requested", "confirmed", "cancelled"]}
    if mid == "orders":
        return {"payment": PAYMENT, "states": ["requested", "confirmed", "cancelled"]}
    if mid == "resources":
        return {"note": "The owner keeps the stock of each product here, on this device."}
    if mid == "records":
        return {"note": "Each customer who booked or ordered on this device, with what they asked for."}
    if mid == "reporting":
        return {"note": "Counted from the records on this device, when you open this tab."}
    if mid == "organisation":
        return {"roles": _org_roles(vsb), "note": "The roles of this business's organisation that are active or "
                                                  "pooled now (its organisation design)."}
    return {}


def kit_for(vsb: Dict[str, Any]) -> Dict[str, Any]:
    """The kit record for the entity: its archetype, the required modules, and - for a built kit - each module's
    content from the entity's own record. Built only from `vsb`: nothing of another entity enters it."""
    arch = archetype(vsb)
    a = arch["value"]
    vid = str(vsb.get("vsb_id") or "")
    rec: Dict[str, Any] = {"kit_version": VERSION, "archetype": arch, "required": arch["required"],
                           "built": a in KITS_BUILT, "kit": a if a in KITS_BUILT else None,
                           "store_key": "ws-kit:" + vid, "entity": vid,
                           "store": STORE_STATEMENT, "device": DEVICE_STATEMENT}
    if a in KITS_BUILT:
        rec["modules"] = {m: dict(_module(m, vsb, a), label=MODULES[m]) for m in arch["required"]}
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


def kit_index(head: str, data: Dict[str, Any], links: str, phone: bool) -> str:
    """The kit's page: the CSP meta, the inline data, the kit's script (and on the phone, the worker's registration,
    allowed by its hash)."""
    csp = CSP.format(sw=sw_hash())
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            f"<meta http-equiv=\"Content-Security-Policy\" content=\"{csp}\">" + head +
            "</head><body><div id=\"app\"></div>" + links +
            "<script type=\"application/json\" id=\"appdata\">" + inline_json(data) + "</script>"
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
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); };
  var blank = function () { return { services: [], bookings: [], orders: [], stock: [] }; };
  function load() { try { var v = JSON.parse(localStorage.getItem(KEY) || 'null'); return (v && typeof v === 'object' && v.entity === K.entity) ? v.db : blank(); } catch (e) { return blank(); } }
  var db = load();
  ['services', 'bookings', 'orders', 'stock'].forEach(function (k) { if (!Array.isArray(db[k])) db[k] = []; });
  function save() { try { localStorage.setItem(KEY, JSON.stringify({ entity: K.entity, db: db })); } catch (e) {} }
  function stamp() { return new Date().toISOString().slice(0, 16).replace('T', ' '); }
  function said(items) { return (items || []).map(function (it) { return '<li class="' + (it.status === 'approved' ? 'approved' : 'draft') + '">' + esc(it.text) + ' <small class="tag">' + esc(it.label) + '</small></li>'; }).join(''); }
  function M(id) { return (K.modules || {})[id] || {}; }
  function val(id) { var el = document.getElementById(id); return el ? String(el.value || '').trim() : ''; }
  var R = {};
  R.customer_portal = function () {
    var m = M('customer_portal');
    return '<h2>' + esc(d.name) + '</h2>' + (m.offer && m.offer.length ? '<ul class="said">' + said(m.offer) + '</ul>' : '<p class="muted">The owner has not recorded the offer yet.</p>') +
      '<p class="muted">' + esc(m.device) + '</p><p><button data-go="' + (K.kit === 'appointments' ? 'scheduling' : 'orders') + '">' + esc(m.act) + '</button></p>';
  };
  R.products_services = function () {
    var m = M('products_services');
    var own = db.services.map(function (s, i) { return '<li>' + esc(s.name) + (s.price ? ' - ' + esc(s.price) : '') + ' <button data-del-service="' + i + '">Remove</button></li>'; }).join('');
    return '<h2>Products and services</h2>' + (m.items && m.items.length ? '<h3>What the record says</h3><ul class="said">' + said(m.items) + '</ul>' : '') +
      '<h3>The list the owner keeps</h3><ul id="services">' + (own || '<li class="muted">None added yet.</li>') + '</ul>' +
      '<p class="muted">' + esc(m.owner_adds) + '</p><label>Name <input id="svc-name"></label><label>Price (optional) <input id="svc-price"></label><button id="svc-add">Add</button>';
  };
  function choose() { return db.services.length ? '<select id="pick">' + db.services.map(function (s) { return '<option>' + esc(s.name) + '</option>'; }).join('') + '</select>' : '<p class="muted">Add a service or product first, under Products and services.</p>'; }
  R.scheduling = function () {
    var m = M('scheduling');
    var rows = db.bookings.map(function (b, i) { return '<li>' + esc(b.day) + ' ' + esc(b.time) + ' - ' + esc(b.what) + ' for ' + esc(b.who) + ' <b class="state">' + esc(b.state) + '</b>' + (b.state === 'requested' ? ' <button data-confirm-booking="' + i + '">Confirm</button> <button data-cancel-booking="' + i + '">Cancel</button>' : '') + '</li>'; }).join('');
    return '<h2>Scheduling</h2><p class="muted">' + esc(m.note) + '</p>' + choose() + '<label>Your name <input id="bk-who"></label><label>Day <input id="bk-day" type="date"></label><label>Time <input id="bk-time" type="time"></label><button id="bk-add">Request the booking</button><h3>Bookings</h3><ul id="bookings">' + (rows || '<li class="muted">No bookings yet.</li>') + '</ul>';
  };
  R.orders = function () {
    var m = M('orders');
    var rows = db.orders.map(function (o, i) { return '<li>' + esc(o.qty) + ' x ' + esc(o.what) + ' for ' + esc(o.who) + ' <b class="state">' + esc(o.state) + '</b>' + (o.state === 'requested' ? ' <button data-confirm-order="' + i + '">Confirm</button> <button data-cancel-order="' + i + '">Cancel</button>' : '') + '</li>'; }).join('');
    return '<h2>Orders</h2><p class="pay" id="payment">' + esc(m.payment) + '</p>' + choose() + '<label>Quantity <input id="or-qty" type="number" min="1" value="1"></label><label>Your name <input id="or-who"></label><button id="or-add">Request the order</button><h3>Orders</h3><ul id="orders">' + (rows || '<li class="muted">No orders yet.</li>') + '</ul>';
  };
  R.resources = function () {
    var m = M('resources');
    var rows = db.stock.map(function (s) { return '<li>' + esc(s.what) + ': ' + esc(s.qty) + '</li>'; }).join('');
    return '<h2>Resources</h2><p class="muted">' + esc(m.note) + '</p>' + choose() + '<label>In stock <input id="st-qty" type="number" min="0" value="0"></label><button id="st-set">Set</button><ul id="stock">' + (rows || '<li class="muted">No stock recorded.</li>') + '</ul>';
  };
  R.records = function () {
    var m = M('records');
    var who = {};
    db.bookings.forEach(function (b) { (who[b.who] = who[b.who] || []).push('booking: ' + b.what + ' ' + b.day); });
    db.orders.forEach(function (o) { (who[o.who] = who[o.who] || []).push('order: ' + o.qty + ' x ' + o.what); });
    var rows = Object.keys(who).sort().map(function (k) { return '<li><b>' + esc(k) + '</b>: ' + esc(who[k].join('; ')) + '</li>'; }).join('');
    return '<h2>Records</h2><p class="muted">' + esc(m.note) + '</p><ul id="records">' + (rows || '<li class="muted">No records yet.</li>') + '</ul>';
  };
  R.reporting = function () {
    var m = M('reporting');
    var n = function (a, s) { return a.filter(function (x) { return x.state === s; }).length; };
    return '<h2>Reporting</h2><p class="muted">' + esc(m.note) + '</p><table id="report"><tr><th></th><th>requested</th><th>confirmed</th><th>cancelled</th></tr>' +
      '<tr><td>Bookings</td><td>' + n(db.bookings, 'requested') + '</td><td>' + n(db.bookings, 'confirmed') + '</td><td>' + n(db.bookings, 'cancelled') + '</td></tr>' +
      '<tr><td>Orders</td><td>' + n(db.orders, 'requested') + '</td><td>' + n(db.orders, 'confirmed') + '</td><td>' + n(db.orders, 'cancelled') + '</td></tr></table>' +
      '<p>Services and products listed: ' + db.services.length + '</p>';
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
    fr.onload = function () { try { var v = JSON.parse(fr.result); if (!v || v.entity !== K.entity || !v.db) { alert('This file is not this business\'s data.'); return; } db = v.db; ['services', 'bookings', 'orders', 'stock'].forEach(function (k) { if (!Array.isArray(db[k])) db[k] = []; }); save(); render(); } catch (e) { alert('The file could not be read.'); } };
    fr.readAsText(file);
  }
  function render() {
    app.innerHTML = '<header><h1>' + esc(d.name) + '</h1><nav>' + mods.map(function (k) { return '<button data-tab="' + k + '" class="' + (k === active ? 'active' : '') + '">' + esc(((K.modules || {})[k] || {}).label || k) + '</button>'; }).join('') + '</nav></header>' +
      '<div class="content" data-module="' + esc(active) + '">' + (R[active] ? R[active]() : '') + '</div>' +
      '<footer><p>' + esc(K.store) + '</p><p>' + esc(K.device) + '</p><p><button id="kit-export">Export my data</button> <label>Import <input id="kit-import" type="file" accept="application/json"></label></p><p>' + esc(d.footer_note || '') + '</p></footer>';
    app.querySelectorAll('[data-tab]').forEach(function (b) { b.onclick = function () { active = b.dataset.tab; render(); }; });
    app.querySelectorAll('[data-go]').forEach(function (b) { b.onclick = function () { if (R[b.dataset.go] && mods.indexOf(b.dataset.go) >= 0) { active = b.dataset.go; render(); } }; });
    var on = function (id, f) { var el = document.getElementById(id); if (el) el.onclick = f; };
    on('svc-add', function () { var n = val('svc-name'); if (!n) return; db.services.push({ name: n, price: val('svc-price') }); save(); render(); });
    on('bk-add', function () { var w = val('bk-who'), p = val('pick'); if (!w || !p) return; db.bookings.push({ who: w, what: p, day: val('bk-day'), time: val('bk-time'), state: 'requested', at: stamp() }); save(); render(); });
    on('or-add', function () { var w = val('or-who'), p = val('pick'); if (!w || !p) return; db.orders.push({ who: w, what: p, qty: Math.max(1, parseInt(val('or-qty'), 10) || 1), state: 'requested', at: stamp() }); save(); render(); });
    on('st-set', function () { var p = val('pick'); if (!p) return; db.stock = db.stock.filter(function (s) { return s.what !== p; }); db.stock.push({ what: p, qty: Math.max(0, parseInt(val('st-qty'), 10) || 0) }); save(); render(); });
    on('kit-export', exportData);
    var imp = document.getElementById('kit-import'); if (imp) imp.onchange = function () { if (imp.files && imp.files[0]) importData(imp.files[0]); };
    var act = function (attr, list, state) { app.querySelectorAll('[' + attr + ']').forEach(function (b) { b.onclick = function () { db[list][+b.getAttribute(attr)].state = state; save(); render(); }; }); };
    act('data-confirm-booking', 'bookings', 'confirmed'); act('data-cancel-booking', 'bookings', 'cancelled');
    act('data-confirm-order', 'orders', 'confirmed'); act('data-cancel-order', 'orders', 'cancelled');
    app.querySelectorAll('[data-del-service]').forEach(function (b) { b.onclick = function () { db.services.splice(+b.dataset.delService, 1); save(); render(); }; });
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
           "table{border-collapse:collapse}td,th{border:1px solid var(--line);padding:6px 10px}")
