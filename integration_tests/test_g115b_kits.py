"""G115b (P18.9 part 2, "three kits and the real offer"). Rows FU-3176 (the founder confirms the app's archetype: the
rules propose, a person confirms), FU-3177 (the courses, intake-and-proposals and requests-and-reports kits, each with
only its archetype's modules; courses for adults only; no AI-composed Qur'an Arabic; no clinical content and no health
field), FU-3178 (the real offer: the entity's own products, services and terms from its own record, a price only where
the owner approved it, never the platform's pricing, no payment and no checkout, no testimonial and no invented
figure), FU-3179 (the rendered test: each kit's page, captured from the generator, completes one workflow in jsdom and
survives a reload - apps/workstation-superapp/src/kits/EntityKits.test.ts) and FU-3180 (coverage of every kit,
measured from the written page's own data).

Made-up concepts only, in this test's own data root. Nothing connects outward, is published or deployed; no switch
is flipped (sign-in is turned on by monkeypatch in a test's own process); no entity is deleted."""
from __future__ import annotations

import json
import pathlib
import re
import secrets
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401

FIXTURE = ROOT / "apps/workstation-superapp/src/kits/EntityKits.fixture.json"
RENDERED = ROOT / "apps/workstation-superapp/src/kits/EntityKits.test.ts"
CAPTURE = ROOT / "scripts/round_tools/captures/g115b_capture.py"

#  made-up concepts, one per kit G115b builds
COURSES = {"problem": "Adults returning to work want evening bookkeeping courses.", "domain": "education",
           "concept": "", "design": "", "commercialisation": ""}
INTAKE = {"problem": "Small firms wait weeks for a quote for a new garden design.", "domain": "enterprise",
          "concept": "We write a proposal for each client brief, with a fixed quote.", "design": "",
          "commercialisation": ""}
REPAIRS = {"problem": "Tenants in our block cannot report a repair when the office is shut.", "domain": "enterprise",
           "concept": "Residents report faults and request repairs; the caretaker works through them.", "design": "",
           "commercialisation": ""}
STUDIO = {"problem": "Clients of our small massage studio cannot book an appointment outside opening hours.",
          "domain": "enterprise",
          "concept": "A studio offering sports massage and relaxation treatment sessions, booked by the client.",
          "design": "", "commercialisation": ""}
G115B_KITS = ("courses", "intake_proposals", "requests_reports")


def _rec(c, vid="vsb-g115b-rec", name="G115b Rec", **extra):
    return {"vsb_id": vid, "name": name, "challenge": c["problem"], "domain": c["domain"],
            "genesis_blueprint": {"concept": c["concept"], "design": c["design"],
                                  "commercialisation": c["commercialisation"]}, **extra}


def _establish(client, c, name=None, headers=None):
    body = {**c, "name": name or f"G115b {uuid.uuid4().hex[:6]}", "ship_output": False}
    if c["domain"] == "education":
        body["adult_learners_confirmed"] = True
    r = client.post("/api/v1/genesis/establish", json=body, headers=headers or {})
    assert r.status_code == 200, r.text[:400]
    return r.json()["vsb_id"]


def _repo(vid):
    from agentic_core.api import vsb
    return vsb._REPO_STORE / vid


def _gen(client, vid, surface, headers=None):
    r = client.post(f"/api/v1/vsb/{vid}/{surface}", headers=headers or {})
    assert r.status_code == 200, (surface, r.text[:400])
    return r.json()


def _page_data(vid, surface):
    idx = (_repo(vid) / surface / "index.html").read_text(encoding="utf-8")
    return json.loads(re.search(r'<script type="application/json" id="appdata">(.*?)</script>', idx, re.S).group(1))


def _person(client, monkeypatch, tag):
    from agentic_core.auth import core, review_accounts as ra
    monkeypatch.setenv("AUTH_ENABLED", "true")
    pw = f"g115b {tag} a made-up password"
    acct, why = ra.make(f"g115b-{tag}-{uuid.uuid4().hex[:6]}", mode=ra.ADULT, hashed=core._pwd_ctx.hash(pw))
    assert why is None, why
    t = client.post("/api/v1/auth/token", data={"username": acct["username"], "password": pw})
    assert t.status_code == 200, t.text[:200]
    return acct, {"Authorization": f"Bearer {t.json()['access_token']}"}


# ══ FU-3177 / FU-3180: three more kits, each with only its archetype's modules, measured from the page ═══════════
def test_g115b_fu5701_three_kits_each_with_only_its_modules_and_measured_whole(client):
    from agentic_core.vbs import kits
    assert set(kits.KITS_BUILT) == set(kits.ARCHETYPES) - {"general"}
    sets = {}
    for c, want in ((COURSES, "courses"), (INTAKE, "intake_proposals"), (REPAIRS, "requests_reports")):
        vid = _establish(client, c)
        for surface in ("webapp", "mobile"):
            man = _gen(client, vid, surface)
            assert man["archetype"] == want and man["kit"] == want, (want, man["archetype"], man["kit"])
            data = _page_data(vid, surface)
            assert list(data["kit"]["modules"]) == list(kits.ARCHETYPES[want]), (want, list(data["kit"]["modules"]))
            cov = man["coverage"]
            n = len(kits.ARCHETYPES[want])
            assert cov["missing"] == [] and cov["covered"] == f"{n} of {n}", cov
            wc = man["quality_assurance"]["workflow_coverage"]          # the quality record carries it
            assert wc["passed"] is True and wc["covered"] == cov["covered"] and wc["missing"] == [], wc
            idx = (_repo(vid) / surface / "index.html").read_text(encoding="utf-8")
            assert "connect-src 'none'" in idx and 'src="kit.js"' in idx and 'src="app.js"' not in idx
            assert "standard template" not in data["template_note"] and "not a store app" in data["template_note"]
        sets[want] = set(data["kit"]["modules"])
        js = (_repo(vid) / "webapp" / "kit.js").read_text(encoding="utf-8")
        for mod in kits.ARCHETYPES[want]:
            assert f"R.{mod} = function" in js, mod
    #  the module sets differ, none asks for every module, and each is its archetype's alone
    assert len({frozenset(v) for v in sets.values()}) == 3
    assert "support" in sets["requests_reports"] and "support" not in sets["intake_proposals"]
    assert "scheduling" in sets["courses"] and "scheduling" not in sets["requests_reports"]
    assert "orders" not in set().union(*sets.values())
    #  general names no business shape: no kit, measured as missing what it needs
    g = kits.kit_for(_rec({"problem": "Allotment holders cannot see who has the rotavator.", "domain": "enterprise",
                           "concept": "", "design": "", "commercialisation": ""}))
    assert not g["built"] and g["modules"] == {} and "app-archetype" in g["not_built"]
    gv = _establish(client, {"problem": "Allotment holders cannot see who has the rotavator.", "domain": "enterprise",
                             "concept": "", "design": "", "commercialisation": ""})
    wc = _gen(client, gv, "webapp")["quality_assurance"]["workflow_coverage"]
    assert wc["passed"] is False and wc["covered"] == "0 of 3", wc


# ══ FU-3177: courses are for adults only; no AI-composed Qur'an Arabic ═══════════════════════════════════════════
def test_g115b_fu5701_courses_are_for_adults_and_carry_no_ai_composed_arabic(client):
    from agentic_core.api import vsb
    from agentic_core.vbs import kits
    vid = _establish(client, COURSES, "Evening Ledger School")
    #  a course offered for children is refused, and nothing is written
    before = json.dumps(vsb._load_vsb(vid).get("offer"))
    for bad in ("Bookkeeping for ages 8-12", "Spreadsheets for children", "Year 6 maths club"):
        r = client.post(f"/api/v1/vsb/{vid}/offer", json={"items": [{"name": bad, "kind": "course"}]})
        assert r.status_code == 422 and "adults only" in r.json()["detail"], (bad, r.text[:300])
        assert json.dumps(vsb._load_vsb(vid).get("offer")) == before
    ok = client.post(f"/api/v1/vsb/{vid}/offer", json={"items": [{"name": "Bookkeeping for adults", "kind": "course",
                                                                  "description": "Ten evening classes."}]})
    assert ok.status_code == 200, ok.text[:300]
    _gen(client, vid, "webapp")
    sch = _page_data(vid, "webapp")["kit"]["modules"]["scheduling"]
    assert sch["mode"] == "enrol" and sch["adult_age"] == 18 and sch["adults_only"] == kits.ADULTS_ONLY
    #  the device refuses an enrolment under the age, and keeps no age
    js = kits.KIT_JS
    assert "box.checked === true" in js and "adult: true" not in js and "age: age" not in js  # review 1: no age asked
    #  a draft no person approved, in Arabic script, is never shown; the founder's own words are
    e = vsb._load_vsb(vid)
    e["genesis_blueprint"]["concept"] = "\u0628\u0633\u0645 \u0627\u0644\u0644\u0647 \u0627\u0644\u0631\u062d\u0645\u0646."
    e["concept_source"] = "model"
    vsb._save_vsb(e)
    _gen(client, vid, "mobile")
    assert not re.search(kits.ARABIC_SCRIPT, json.dumps(_page_data(vid, "mobile"), ensure_ascii=False))
    assert kits.left_out(e, e["genesis_blueprint"]["concept"], kits.DRAFT) and \
        kits.left_out(e, e["genesis_blueprint"]["concept"], kits.APPROVED) is None


def test_g115b_review1_courses_ask_no_age_and_read_children_as_the_platform_does(client):
    """G115b review 1. (a) The enrolment asked "Your age" (a number field): a generated business app collected an age.
    It now asks the learner to tick "I am 18 or over" (unticked to start) and keeps nothing about the answer. (b) The
    kit's own children detector read children more narrowly than the platform's rule (data_class.children_stage_named):
    "Lessons for 12-year-olds", "11-plus revision", "SATs preparation" and "Tutoring for minors" were accepted as an
    adults-only course. (c) The record's own sentences offering a course to children were shown in an adults-only
    courses app, and the offer's terms naming children were shown when the archetype became courses later."""
    from agentic_core.api import vsb
    from agentic_core.vbs import kits
    js = kits.KIT_JS
    enrol = js[js.index("if (m.mode === 'enrol')"):js.index("var rows = db.bookings")]
    assert 'id="en-adult" type="checkbox"' in enrol and "en-age" not in js
    assert not re.search(r"age|birth|type=\"date\"", enrol.replace("adults_only", "").replace("Enrolments", "")
                         .replace("enrolments", "")), enrol
    add = js[js.index("on('en-add'"):js.index("on('br-add'")]
    assert "db.enrolments.push({ who: w, what: p, state: 'requested', at: stamp() })" in add
    sch = kits._module("scheduling", _rec(COURSES), "courses")
    assert sch["declaration"] == "I am 18 or over" and "age" not in sch["note"].replace("Choose", "")
    vid = _establish(client, COURSES, "Evening Ledger Two")
    for bad in ("Lessons for 12-year-olds", "11-plus revision", "SATs preparation", "Tutoring for minors",
                "Homework club for your son", "Grade 5 science"):
        r = client.post(f"/api/v1/vsb/{vid}/offer", json={"items": [{"name": bad, "kind": "course"}]})
        assert r.status_code == 422 and "adults only" in r.json()["detail"], (bad, r.text[:300])
    e = vsb._load_vsb(vid)
    e["genesis_blueprint"]["concept"] = "We also run maths tutoring for children aged 8 to 11 after school."
    e["concept_source"] = "founder"
    e["offer"] = {"items": [{"name": "Bookkeeping", "kind": "course"}], "terms": "Open to schoolchildren too.",
                  "by_person": True, "at": "2026-12-25T00:00:00Z"}
    vsb._save_vsb(e)
    _gen(client, vid, "webapp")
    page = json.dumps(_page_data(vid, "webapp"), ensure_ascii=False)
    assert "tutoring for children" not in page and "schoolchildren" not in page, page[:400]
    assert kits.offer_for(vsb._load_vsb(vid))["terms"] == ""


def test_g115b_r2_an_offer_recorded_before_courses_were_confirmed_shows_no_childs_age_in_its_terms():
    """G115b review 2: offer_for reads the offer again under today's rules. An offer recorded while the entity was
    an appointments business, whose terms name children's ages, is not shown once its owner confirms courses (adults
    only): its items were already re-read, its terms were not."""
    from agentic_core.vbs import kits
    v = _rec(STUDIO, vid="vsb-g115b-r2", name="G115b R2")
    assert kits.proposed(v)["value"] == "appointments"
    v["offer"] = kits.offer_record(v, [{"name": "Evening class", "kind": "service"}],
                                   "Children welcome, ages 8 to 12", "made-up owner", "2026-12-25T00:00:00Z")
    assert kits.offer_for(v)["terms"]
    v["app_archetype"] = kits.confirmation_record(v, "courses", "made-up owner", "2026-12-25T00:01:00Z")
    shown = kits.offer_for(v)
    assert shown["terms"] == "" and shown["left_out"] >= 1, shown

# ══ FU-3177: a care-type kit carries no clinical content and asks for no health field ════════════════════════════
def test_g115b_fu5701_care_kits_carry_no_clinical_content_and_no_health_field(client):
    from agentic_core.api import vsb
    from agentic_core.vbs import kits
    vid = _establish(client, STUDIO, "Quiet Room Studio")
    e = vsb._load_vsb(vid)
    e["domain"] = "care"
    e["genesis_blueprint"]["concept"] = ("Sessions are booked by the client. Our therapist will diagnose each "
                                         "client's condition and give a medication plan.")
    e["concept_source"] = "founder"
    vsb._save_vsb(e)
    assert kits.is_care(e)
    r = client.post(f"/api/v1/vsb/{vid}/offer", json={"items": [{"name": "Massage that cures back disease"}]})
    assert r.status_code == 422 and "clinical content" in r.json()["detail"], r.text[:300]
    _gen(client, vid, "webapp")
    data = _page_data(vid, "webapp")
    flat = (_repo(vid) / "webapp" / "index.html").read_text(encoding="utf-8").lower()
    assert "diagnose" not in flat and "medication" not in flat          # even the founder's: not in this app's page
    assert "sessions are booked by the client" in flat
    assert data["kit"]["care"] == kits.NO_CLINICAL
    #  no kit asks for a health field: every input, select and textarea the script draws, by id and label
    js = kits.KIT_JS
    fields = re.findall(r'<label>([^<]*)<(?:input|select|textarea) id="([^"]+)"', js)
    assert len(fields) >= 18, fields
    for label, fid in fields:
        for w in kits.HEALTH_FIELD_WORDS:
            assert w not in label.lower() and w not in fid.lower(), (label, fid, w)


# ══ FU-3176: the rules propose; only the owner, in person, confirms ══════════════════════════════════════════════
def test_g115b_fu5700_the_owner_confirms_the_archetype_and_the_rules_only_propose(client, monkeypatch):
    from agentic_core.api import vsb
    from agentic_core.auth import core
    from agentic_core.vbs import kits
    acct, H = _person(client, monkeypatch, "own")
    vid = _establish(client, INTAKE, "Garden Brief Studio", headers=H)
    #  proposed, not confirmed; generating the apps and reading writes no confirmation
    _gen(client, vid, "webapp", H)
    got = client.get(f"/api/v1/vsb/{vid}/app-kit", headers=H).json()
    assert got["archetype"]["value"] == "intake_proposals" and got["archetype"]["confirmed"] is False
    assert got["confirmation"] is None and "app_archetype" not in vsb._load_vsb(vid)
    assert "Proposed by stated rules" in _page_data(vid, "webapp")["kit"]["archetype_note"]
    #  another person: as for no entity; a key the owner issued (a job, a script): refused 403; nothing written
    _o, H2 = _person(client, monkeypatch, "other")
    assert client.post(f"/api/v1/vsb/{vid}/app-archetype", json={"archetype": "courses"},
                       headers=H2).status_code == 404
    raw = f"{core.API_KEY_MARK}{secrets.token_hex(24)}"
    users = core._load_users()
    users[acct["username"]].setdefault("api_keys", []).append({
        "key_id": uuid.uuid4().hex[:8], "key_prefix": raw[:core.API_KEY_PREFIX_LEN],
        "hashed_key": core._pwd_ctx.hash(raw), "created_at": "2026-12-25T00:00:00Z"})
    core._save_users(users)
    K = {"Authorization": f"Bearer {raw}"}
    for url, body in ((f"/api/v1/vsb/{vid}/app-archetype", {"archetype": "requests_reports"}),
                      (f"/api/v1/vsb/{vid}/offer", {"items": [{"name": "A job's offer"}]})):
        r = client.post(url, json=body, headers=K)
        assert r.status_code == 403 and "the entity's owner does" in r.json()["detail"], r.text[:300]
    #  an administrator who holds no seat in it reads it, and is answered as for no entity when they act
    users = core._load_users()
    users[_o["username"]]["role"] = "admin"
    core._save_users(users)
    assert client.get(f"/api/v1/vsb/{vid}/app-kit", headers=H2).status_code == 200
    assert client.post(f"/api/v1/vsb/{vid}/app-archetype", json={"archetype": "courses"},
                       headers=H2).status_code == 404
    bad = client.post(f"/api/v1/vsb/{vid}/app-archetype", json={"archetype": "casino"}, headers=H)
    assert bad.status_code == 422
    e = vsb._load_vsb(vid)
    assert "app_archetype" not in e and "offer" not in e
    #  the owner confirms another archetype: the app follows it when next generated, the proposal kept beside it
    r = client.post(f"/api/v1/vsb/{vid}/app-archetype", json={"archetype": "requests_reports"}, headers=H)
    assert r.status_code == 200, r.text[:300]
    a = r.json()["archetype"]
    assert a["value"] == "requests_reports" and a["confirmed"] and a["proposed"] == "intake_proposals"
    assert a["differs_from_proposal"] is True
    man = _gen(client, vid, "mobile", H)
    assert man["kit"] == "requests_reports" and "support" in _page_data(vid, "mobile")["kit"]["modules"]
    assert _page_data(vid, "mobile")["kit"]["archetype_note"] == "Confirmed by the owner."
    rec = vsb._load_vsb(vid)["app_archetype"]
    assert rec["by_person"] is True and rec["proposed"] == "intake_proposals"
    #  a record nobody's act wrote (no by_person) is never read as confirmed
    assert kits.archetype(dict(_rec(INTAKE), app_archetype={"value": "courses"}))["confirmed"] is False


# ══ FU-3178: the real offer, the owner's own; a price only where approved; no payment, no platform pricing ════════
def test_g115b_fu5702_the_real_offer_is_the_owners_and_takes_no_payment(client, monkeypatch):
    from agentic_core.api import vsb
    from agentic_core.vbs import kits
    vid = _establish(client, REPAIRS, "Block Repairs Desk")
    items = [{"name": "Emergency call-out", "kind": "service", "description": "Within the day.",
              "price": "40 per visit", "price_approved": True, "terms": "Weekdays only."},
             {"name": "Planned repair", "kind": "service", "price": "a model's guess 95", "price_approved": False}]
    r = client.post(f"/api/v1/vsb/{vid}/offer", json={"items": items, "terms": "The caretaker confirms each job."})
    assert r.status_code == 200, r.text[:300]
    shown = r.json()["offer_shown"]["items"]
    assert shown[0]["price"] == "40 per visit" and shown[1]["price"] == "" and shown[1]["price_note"]
    _gen(client, vid, "webapp")
    page = (_repo(vid) / "webapp" / "index.html").read_text(encoding="utf-8")
    off = _page_data(vid, "webapp")["kit"]["offer"]
    assert [i["name"] for i in off["items"]] == ["Emergency call-out", "Planned repair"]
    assert off["terms"] == "The caretaker confirms each job." and "40 per visit" in page
    assert "a model's guess 95" not in page                     # a price the owner did not approve is never shown
    assert off["payment"] == kits.PAYMENT_NONE
    #  read again on the way to the page: a price on the record no owner approved is not shown, nor an offer no
    #  person's act wrote
    planted = {"by_person": True, "items": [{"name": "Gutter clean", "price": "9", "price_approved": False}]}
    assert kits.offer_for(dict(_rec(REPAIRS), offer=planted))["items"][0]["price"] == ""
    assert kits.offer_for(dict(_rec(REPAIRS), offer=dict(planted, by_person=False)))["items"] == []
    #  a testimonial, an invented figure, a price on what is not for sale: each refused, nothing written
    before = json.dumps(vsb._load_vsb(vid)["offer"])
    for bad in ({"name": "Repairs", "description": '"Best caretaker ever" - A Tenant'},
                {"name": "Repairs", "description": "Trusted by 500 families."},
                {"name": "Repairs", "description": "Rated five stars."},
                {"name": "Quran recitation evening", "price": "10", "price_approved": True},
                {"name": "Repairs", "price": "10 by card", "price_approved": True, "terms": "We take payments at checkout."}):
        r = client.post(f"/api/v1/vsb/{vid}/offer", json={"items": [bad]})
        assert r.status_code == 422 and "Nothing was written" in r.json()["detail"], (bad, r.text[:300])
        assert json.dumps(vsb._load_vsb(vid)["offer"]) == before
    #  never the platform's own pricing, never a payment: the module reads neither, and the switch is untouched
    import ast
    tree = ast.parse((ROOT / "agentic_core/vbs/kits.py").read_text(encoding="utf-8"))
    imported = [n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)] + [
        a.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names]
    read = [n.id for n in ast.walk(tree) if isinstance(n, ast.Name)] + [
        n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)]
    for word in ("pricing", "price_catalogue", "payments", "wallet", "economy.ledger", "os"):
        assert not [m for m in imported if word in m.split(".") or m.endswith(word)], (word, imported)
    assert not [r for r in read if r in ("environ", "getenv", "REAL_MONEY_ENABLED", "real_money_enabled")], read
    js = kits.KIT_JS
    assert not re.search(r"checkout|card number|pay now|<form", js, re.I)
    import os
    assert os.environ.get("REAL_MONEY_ENABLED", "false").lower() in ("", "false", "0")
    #  an offer stays its entity's own
    other = _establish(client, INTAKE, "Other Garden Firm")
    _gen(client, other, "webapp")
    assert "Emergency call-out" not in (_repo(other) / "webapp" / "index.html").read_text(encoding="utf-8")


# ══ FU-3179: the rendered test reads pages the generator wrote, and drives each kit ══════════════════════════════
def test_g115b_fu5703_the_rendered_test_reads_each_kits_page_as_generated():
    from agentic_core.vbs import kits
    fx = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert fx["kit_js"] == kits.KIT_JS, "the captured kit script is not the generator's: run g115b_capture.py"
    assert sorted(fx["pages"]) == sorted(kits.KITS_BUILT)
    for kit, page in fx["pages"].items():
        data = json.loads(re.search(r'<script type="application/json" id="appdata">(.*?)</script>', page["index_html"],
                                    re.S).group(1))
        assert data["kit"]["kit"] == kit and list(data["kit"]["modules"]) == list(kits.ARCHETYPES[kit]), kit
        assert data["kit"]["kit_version"] == kits.VERSION
        assert "connect-src 'none'" in page["index_html"]
    test = RENDERED.read_text(encoding="utf-8")
    for kit in kits.KITS_BUILT:
        assert f"'{kit}'" in test, kit
    assert "waitFor" in test and "reload" in test and "EntityKits.fixture.json" in test
    assert "EntityKits.fixture.json" in CAPTURE.read_text(encoding="utf-8")
    index = json.loads((ROOT / "scripts/round_tools/captures/INDEX.json").read_text(encoding="utf-8"))["fixtures"]
    assert index["apps/workstation-superapp/src/kits/EntityKits.fixture.json"]["scripts"] == [
        "scripts/round_tools/captures/g115b_capture.py"]
