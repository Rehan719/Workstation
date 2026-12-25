"""G115a (P18.9 part 1, "The application is the business's own"): archetypes, two solution kits, coverage measured.
Rows FU-3155 (archetypes derived by stated rules, each naming only the modules it needs), FU-3156 (the appointments
kit), FU-3157 (the catalogue-and-orders kit, payment not available), FU-3158 (the kits' common part: kept on the
device with export and import, no network call, an installable web app and never a store app) and FU-3159 (coverage
measured from the written output).

Made-up concepts only, in this test's own data root. Nothing connects outward, is published or deployed; no switch
is flipped; no entity is deleted."""
from __future__ import annotations

import json
import pathlib
import re
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401

#  made-up concepts: a massage studio taking bookings, a bakery taking orders, a tool-share with no rule, adult courses
STUDIO = {"problem": "Clients of our small massage studio cannot book an appointment outside opening hours.",
          "domain": "enterprise",
          "concept": "A studio offering sports massage and relaxation treatment sessions, booked by the client.",
          "design": "One treatment room; the therapist keeps each client's notes.", "commercialisation": ""}
BAKERY = {"problem": "Families in our town cannot get fresh bread before work.",
          "domain": "enterprise",
          "concept": "A small bakery that sells sourdough bread and cakes; customers order the day before.",
          "design": "Ovens in a rented kitchen.", "commercialisation": ""}
TOOLS = {"problem": "Allotment holders cannot see who has the shared rotavator.", "domain": "enterprise",
         "concept": "", "design": "", "commercialisation": ""}
COURSES = {"problem": "Adults returning to work want evening bookkeeping courses.", "domain": "education",
           "concept": "", "design": "", "commercialisation": ""}


def _rec(c, vid="vsb-g115a-rec", name="G115a Rec"):
    return {"vsb_id": vid, "name": name, "challenge": c["problem"], "domain": c["domain"],
            "genesis_blueprint": {"concept": c["concept"], "design": c["design"],
                                  "commercialisation": c["commercialisation"]}}


def _establish(client, c, name=None):
    body = {**c, "name": name or f"G115a {uuid.uuid4().hex[:6]}", "ship_output": False}
    if c["domain"] == "education":
        body["adult_learners_confirmed"] = True
    r = client.post("/api/v1/genesis/establish", json=body)
    assert r.status_code == 200, r.text[:400]
    return r.json()["vsb_id"]


def _repo(vid):
    from agentic_core.api import vsb
    return vsb._REPO_STORE / vid


def _gen(client, vid, surface):
    r = client.post(f"/api/v1/vsb/{vid}/{surface}")
    assert r.status_code == 200, (surface, r.text[:400])
    return r.json()


# ══ FU-3155: archetypes, each naming only the modules it needs ═══════════════════════════════════════════════════
def test_g115a_fu3155_archetypes_differ_and_name_only_their_modules():
    from agentic_core.vbs import kits
    got = {k: kits.archetype(_rec(c)) for k, c in
           (("studio", STUDIO), ("bakery", BAKERY), ("tools", TOOLS), ("courses", COURSES))}
    assert {k: v["value"] for k, v in got.items()} == {"studio": "appointments", "bakery": "catalogue_orders",
                                                        "tools": "general", "courses": "courses"}, got
    #  the module sets differ by archetype, and none asks for every module
    sets = {k: tuple(v["required"]) for k, v in got.items()}
    assert len(set(sets.values())) == 4, sets
    for k, req in sets.items():
        assert set(req) < set(kits.MODULES) and req == kits.ARCHETYPES[got[k]["value"]], (k, req)
    assert "orders" in sets["bakery"] and "orders" not in sets["studio"]
    assert "scheduling" in sets["studio"] and "scheduling" not in sets["bakery"]
    #  each archetype says the rule that named it and the sentence of the record it read
    assert got["studio"]["evidence"]["field"] in ("challenge", "genesis_blueprint.concept")
    assert got["studio"]["evidence"]["quote"] in (STUDIO["problem"], STUDIO["concept"])
    assert got["tools"]["evidence"] is None and got["tools"]["rule"] == "no rule above holds"
    #  deterministic, and G109's design is one of its inputs
    assert kits.archetype(_rec(STUDIO)) == got["studio"]
    assert kits.archetype(dict(_rec(TOOLS), organisation_design={"archetype": {"value": "physical_trade"}}))[
        "value"] == "catalogue_orders"
    #  a built kit carries exactly its archetype's modules; an unbuilt archetype carries none and says so
    k = kits.kit_for(_rec(STUDIO))
    assert k["built"] and list(k["modules"]) == list(kits.ARCHETYPES["appointments"]), list(k["modules"])
    #  G115b built the courses kit; "general" is the one archetype with no kit, and says so
    c = kits.kit_for(_rec(TOOLS))
    assert not c["built"] and c["modules"] == {} and "no solution kit" in c["not_built"]


# ══ FU-3156 / FU-3158: the appointments kit, generated client-side, installable, no network call ══════════════════
def test_g115a_fu3156_the_appointments_kit_is_the_business_own_installable_app(client):
    from agentic_core.vbs import kits
    vid = _establish(client, STUDIO, "Calm Hands Studio")
    m = _gen(client, vid, "mobile")
    w = _gen(client, vid, "webapp")
    assert m["archetype"] == w["archetype"] == "appointments" and m["kit"] == "appointments"
    root = _repo(vid)
    for surface in ("webapp", "mobile"):
        idx = (root / surface / "index.html").read_text(encoding="utf-8")
        js = (root / surface / "kit.js").read_text(encoding="utf-8")
        assert 'src="kit.js"' in idx and 'src="app.js"' not in idx, surface
        csp = re.search(r'Content-Security-Policy" content="([^"]+)"', idx).group(1)
        assert "connect-src 'none'" in csp and "default-src 'self'" in csp, csp
        data = json.loads(re.search(r'<script type="application/json" id="appdata">(.*?)</script>', idx, re.S)
                          .group(1).replace("<\\/", "</"))
        assert list(data["kit"]["modules"]) == list(kits.ARCHETYPES["appointments"])
        for mod in kits.ARCHETYPES["appointments"]:
            assert f"R.{mod} = function" in js, mod
        assert "localStorage" in js and "kit-export" in js and "FileReader" in js     # kept on the device, export/import
        assert not re.search(r"\bfetch\s*\(|XMLHttpRequest|WebSocket|sendBeacon|https?://", js), surface
        assert "standard template" not in data["template_note"] and "not a store app" in data["template_note"]
        served = client.get(f"/api/v1/vsb/{vid}/{surface}/page/kit.js")
        assert served.status_code == 200 and "R.scheduling = function" in served.text
    #  installable as a web app: its manifest, scoped to its own folder; its worker caches the kit; never a store app
    man = json.loads((root / "mobile" / "manifest.webmanifest").read_text(encoding="utf-8"))
    assert man["scope"] == "./" and man["start_url"] == "./" and man["display"] == "standalone"
    assert man.get("prefer_related_applications") is False and "related_applications" not in man
    assert "'kit.js'" in (root / "mobile" / "sw.js").read_text(encoding="utf-8")
    assert "sw.js" in (root / "mobile" / "index.html").read_text(encoding="utf-8")
    assert "not a store app" in m["note"] and any("not a store app" in f for f in m["features"])
    blob = "".join(p.read_text(encoding="utf-8") for p in (root / "mobile").iterdir() if p.is_file())
    for claim in ("App Store", "Google Play", "Play Store", "available in the store"):
        assert claim not in blob, claim


# ══ FU-3157: the catalogue-and-orders kit; payment not available ═════════════════════════════════════════════════
def test_g115a_fu3157_the_catalogue_and_orders_kit_takes_no_payment(client):
    from agentic_core.vbs import kits
    vid = _establish(client, BAKERY, "Sourdough Corner")
    m = _gen(client, vid, "mobile")
    assert m["kit"] == "catalogue_orders"
    data = json.loads((_repo(vid) / "mobile" / "data.json").read_text(encoding="utf-8"))
    mods = data["kit"]["modules"]
    assert list(mods) == list(kits.ARCHETYPES["catalogue_orders"]) and "scheduling" not in mods
    assert mods["orders"]["payment"] == kits.PAYMENT and "not available" in mods["orders"]["payment"]
    js = (_repo(vid) / "mobile" / "kit.js").read_text(encoding="utf-8")
    assert "R.orders = function" in js and "R.resources = function" in js
    assert not re.search(r"card number|checkout|pay now", js, re.I)


# ══ FU-3156: the entity's real approved information; a draft is marked as a draft; the floor is never shown ══════
def test_g115a_fu3156_approved_is_the_owners_record_and_drafts_are_marked(client):
    from agentic_core.api import vsb
    from agentic_core.vbs import kits
    vid = _establish(client, STUDIO, "Marked Drafts Studio")
    #  established with a concept nobody recorded as the founder's own: it is a draft
    d0 = kits.kit_for(vsb._load_vsb(vid))
    said0 = d0["modules"]["customer_portal"]["offer"]
    assert any(s["status"] == "draft" and s["label"] == kits.DRAFT_LABEL for s in said0), said0
    assert all(s["status"] == "approved" for s in said0 if s["field"] == "challenge")
    #  the founder records the concept in their own words: it is now the business's own
    own = "We offer sports massage and deep tissue treatment sessions in a quiet room."
    assert client.post(f"/api/v1/vsb/{vid}/concept", json={"concept": own}).status_code == 200
    e = vsb._load_vsb(vid)
    e["genesis_blueprint"]["design"] = ("The request concerns the studio. Workstation composes a structured "
                                       "response for the design.")                      # the floor's narration
    e.setdefault("body_sources", {})["commercialisation"] = "model"
    e["genesis_blueprint"]["commercialisation"] = "A model wrote that each session costs a set fee per hour."
    vsb._save_vsb(e)
    _gen(client, vid, "webapp")
    data = json.loads((_repo(vid) / "webapp" / "data.json").read_text(encoding="utf-8"))
    flat = json.dumps(data["kit"], ensure_ascii=False)
    items = data["kit"]["modules"]["customer_portal"]["offer"] + data["kit"]["modules"]["products_services"]["items"]
    by_text = {s["text"]: s for s in items}
    assert by_text[own]["status"] == "approved" and by_text[own]["label"] == kits.APPROVED_LABEL, by_text
    model = [s for s in items if s["field"] == "genesis_blueprint.commercialisation"]
    assert model and all(s["status"] == "draft" and s["label"] == kits.DRAFT_LABEL for s in model), model
    assert "request concerns" not in flat and "composes a structured response" not in flat
    #  the script prints each item's label beside it
    assert "it.label" in (_repo(vid) / "webapp" / "kit.js").read_text(encoding="utf-8")


# ══ FU-3159: coverage measured from the written output ═══════════════════════════════════════════════════════════
def test_g115a_fu3159_coverage_is_measured_from_the_bytes_written(client, monkeypatch):
    from agentic_core.api import vsb
    from agentic_core.vbs import kits
    a = _establish(client, STUDIO)
    g = _establish(client, TOOLS)
    ca = _gen(client, a, "webapp")["coverage"]
    assert ca["archetype"] == "appointments" and ca["missing"] == [] and ca["covered"] == "6 of 6", ca
    assert set(ca["measured_from"]) == {"webapp/index.html", "webapp/kit.js", "webapp/data.json"}
    cg = _gen(client, g, "mobile")["coverage"]
    assert cg["archetype"] == "general" and cg["present"] == [] and cg["missing"] == list(kits.ARCHETYPES["general"])
    #  the record is kept beside the app and in the platform's per-entity record
    assert json.loads((_repo(a) / "webapp" / "coverage.json").read_text(encoding="utf-8"))["covered"] == "6 of 6"
    rec = json.loads((vsb._REPO_STORE / f"{a}.app_coverage.json").read_text(encoding="utf-8"))
    assert rec["webapp"]["present"] == ca["present"]
    #  measured, not asserted: a kit whose script lost a renderer is measured as missing that module
    monkeypatch.setattr(kits, "KIT_JS", kits.KIT_JS.replace("R.reporting = function", "R.reportingX = function"))
    c2 = _gen(client, a, "mobile")["coverage"]
    assert c2["missing"] == ["reporting"] and c2["covered"] == "5 of 6", c2
    row = [r for r in c2["modules"] if r["module"] == "reporting"][0]
    assert row["data"] is True and row["renderer"] is False
    rec = json.loads((vsb._REPO_STORE / f"{a}.app_coverage.json").read_text(encoding="utf-8"))
    assert set(rec) == {"webapp", "mobile"} and rec["mobile"]["missing"] == ["reporting"]


# ══ FU-3158: a kit carrying a network call is refused, nothing written ═══════════════════════════════════════════
def test_g115a_fu3158_a_planted_fetch_is_refused_and_nothing_is_written(client, monkeypatch):
    from agentic_core.vbs import kits
    vid = _establish(client, BAKERY)
    monkeypatch.setattr(kits, "KIT_JS", kits.KIT_JS.replace("'use strict';", "'use strict'; fetch('/x');"))
    r = client.post(f"/api/v1/vsb/{vid}/webapp")
    assert r.status_code == 409 and "outbound call" in r.json()["detail"], r.text[:300]
    assert not (_repo(vid) / "webapp" / "kit.js").exists()
    monkeypatch.setattr(kits, "KIT_JS", kits.KIT_JS.replace("fetch('/x');", "new WebSocket('ws:x');"))
    assert client.post(f"/api/v1/vsb/{vid}/mobile").status_code == 409
    assert not (_repo(vid) / "mobile" / "kit.js").exists()
    #  the inline data is data: an entity whose record mentions a web address still generates
    with pytest.raises(kits.Refused):
        kits.refuse_outbound({"webapp/index.html": '<script type="application/json" id="appdata">{}</script>'
                                                   '<script>fetch("https://x")</script>'})
    kits.refuse_outbound({"webapp/index.html": '<script type="application/json" id="appdata">'
                                               '{"t": "see https://example.invalid"}</script>'})


# ══ isolation: one entity's app holds nothing of another's ═══════════════════════════════════════════════════════
def test_g115a_one_entitys_app_holds_nothing_of_anothers(client):
    a = _establish(client, STUDIO, "Isolation Studio Alpha")
    b = _establish(client, BAKERY, "Isolation Bakery Beta")
    for vid in (a, b):
        _gen(client, vid, "webapp")
        _gen(client, vid, "mobile")
    marks = {a: (a, "Isolation Studio Alpha", STUDIO["concept"][:40], "massage"),
             b: (b, "Isolation Bakery Beta", BAKERY["concept"][:40], "sourdough")}
    for vid, other in ((a, b), (b, a)):
        for surface in ("webapp", "mobile"):
            for p in (_repo(vid) / surface).iterdir():
                body = p.read_text(encoding="utf-8")
                for mark in marks[other]:
                    assert mark.lower() not in body.lower(), (vid, p.name, mark)
        data = json.loads((_repo(vid) / "webapp" / "data.json").read_text(encoding="utf-8"))
        assert data["kit"]["store_key"] == f"ws-kit:{vid}" and data["kit"]["entity"] == vid
    #  each app's device store is its own, and an import of another entity's file is refused by the script
    js = (_repo(a) / "webapp" / "kit.js").read_text(encoding="utf-8")
    assert "v.entity === K.entity" in js and "v.entity !== K.entity" in js


# ══ G115a review 2: coverage is read from the page's own data, and that data is JSON the page can parse ═══════════
def test_g115a_review2_coverage_reads_the_pages_own_data_which_stays_json(tmp_path):
    from agentic_core.api import vsb
    from agentic_core.vbs import kits
    rec = dict(_rec(STUDIO, "vsb-g115a-r2", "Review Two Studio"))
    rec["genesis_blueprint"] = dict(rec["genesis_blueprint"],
                                    concept=STUDIO["concept"] + " Our sessions end </script><!-- before six.")
    files = vsb._build_webapp_files(rec)
    for k, v in files.items():
        (tmp_path / k).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / k).write_text(v, encoding="utf-8")
    idx = (tmp_path / "webapp" / "index.html").read_text(encoding="utf-8")
    raw = re.search(r'<script type="application/json" id="appdata">(.*?)</script>', idx, re.S).group(1)
    assert "</script" not in raw and "<!--" not in raw
    #  what JSON.parse reads: the data the kit renders, whole (G115b: only that part of data.json - kits.page_data)
    assert json.loads(raw) == kits.page_data(json.loads(files["webapp/data.json"]))
    assert kits.measure(tmp_path, "webapp", rec)["covered"] == "6 of 6"
    #  the page's data lost a module: the app no longer renders it, so coverage says so (data.json is not read)
    d = json.loads(raw)
    del d["kit"]["modules"]["reporting"]
    (tmp_path / "webapp" / "index.html").write_text(idx.replace(raw, kits.inline_json(d)), encoding="utf-8")
    assert kits.measure(tmp_path, "webapp", rec)["missing"] == ["reporting"]
    #  the kit's page never loads data.json: without it the app renders every module still
    (tmp_path / "webapp" / "index.html").write_text(idx, encoding="utf-8")
    (tmp_path / "webapp" / "data.json").unlink()
    assert kits.measure(tmp_path, "webapp", rec)["covered"] == "6 of 6"
