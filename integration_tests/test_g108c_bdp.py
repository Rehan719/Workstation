"""G108c (P18.2's remaining clause; row FU-3189): a new entity's Genesis keeps its Business Development Plan - BDP's eight
stages, read from the bdp engine's own stage table, each a draft read word for word from the entity's own record ("not
stated" where it is silent; no model is called, so nothing is invented) - and its owner reads it back through the
business development routes, nobody else (P18.2's ACCEPT clause 1). And the CBDO seat's standing duty (G110b; its
switch OFF, so a person files and opens the due assignment) moves a business development step it leads through
G110a's path, never the owner's authorisation and never past it (clause 2, driven here end to end).

Made-up concepts and records only, in this test's own data root; sign-in is set by monkeypatch in this process only.
Nothing connects outward, decides, releases a hold, moves money or deletes an entity. No switch is flipped: the jobs'
switches are passed to on_beat() and claim() as values, in this process only."""
from __future__ import annotations

import asyncio
import json
import re
import pathlib
import socket
import sys
import threading

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401
from test_g109_designer import BAKERY, TUTORS, _establish, _load  # noqa: E402

BDP_IDS = ("market_analysis", "value_proposition", "customer_discovery", "business_model", "go_to_market",
           "financial_model", "risk_assessment", "executive_summary")


@pytest.fixture
def stores(monkeypatch, tmp_path):
    from agentic_core.api import commissions as cm
    from agentic_core.org import design
    monkeypatch.setattr(cm, "_store", lambda: tmp_path / "commissions.json")
    monkeypatch.setattr(design, "_path", lambda: tmp_path / "organisation_designs.json")
    monkeypatch.setenv("AUTH_ENABLED", "false")
    return tmp_path


def _no_connect(monkeypatch):
    """Every outward connection refused in this process (socket.socketpair builds its own pair: Windows asyncio)."""
    spy = []
    _real_connect, _real_pair = socket.socket.connect, socket.socketpair
    _in_pair = threading.local()

    def _pair(*a, **k):
        _in_pair.on = True
        try:
            return _real_pair(*a, **k)
        finally:
            _in_pair.on = False

    def no_connect(self, *a, **k):
        if getattr(_in_pair, "on", False):
            return _real_connect(self, *a, **k)
        spy.append(a)
        raise AssertionError("a connection was attempted")
    monkeypatch.setattr(socket.socket, "connect", no_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", lambda self, *a, **k: no_connect(self, *a, **k))
    monkeypatch.setattr(socket, "create_connection", lambda *a, **k: no_connect(None, *a))
    monkeypatch.setattr(socket, "socketpair", _pair)
    return spy


# ══ FU-3189 (clause 1): BDP's eight stages, drafted at birth from the concept, read back from the entity's store ══════
def test_g108c_fu3189_bdps_eight_stages_are_read_back_from_a_new_entitys_store(client, stores, monkeypatch):
    from agentic_core.api import commissions as cm
    from agentic_core.api.intelligence import _BDP_STAGES
    spy = _no_connect(monkeypatch)
    vid = _establish(client, BAKERY)
    v = _load(vid)
    assert spy == [], "Genesis's plan connected outward"
    plan = v.get("business_development_plan")
    assert isinstance(plan, dict) and "error" not in plan, plan
    #  BDP's own eight stages, in the engine's order: red when Genesis skips bdp
    assert [s["stage"] for s in plan["stages"]] == [k for k, _l, _d in _BDP_STAGES] == list(BDP_IDS)
    assert plan["engine"] == "bdp" and plan["label"] == "draft"
    for s in plan["stages"]:
        assert s["served_by"] and "no model is called" in s["served_by"], s
        assert s["draft"]["label"] == "draft" and s["sent"] is False and s["played_by"], s
    #  never invented: every stated draft is the record's own words; a silent facet says "not stated"
    blob = " ".join(BAKERY[k] for k in ("problem", "concept", "design", "commercialisation"))
    quoted = [s["draft"]["text"] for s in plan["stages"] if s["draft"]["from"]]
    assert quoted and all(q in blob for q in quoted), quoted
    assert all(s["draft"]["text"] == "not stated" for s in plan["stages"] if not s["draft"]["from"])
    t = _load(_establish(client, TUTORS))["business_development_plan"]
    assert [s["stage"] for s in t["stages"]] == list(BDP_IDS)
    assert {s["draft"]["text"] for s in t["stages"]} != {s["draft"]["text"] for s in plan["stages"]}
    #  the eighth stage is an executive summary (the 22 Nov ruling): no investor's document anywhere in the plan
    assert plan["stages"][-1]["title"] == "Executive summary"
    assert "investor" not in json.dumps(plan).lower()
    #  no figure supposed, nothing outbound, no commission opened at birth
    assert plan["figures"].startswith("none") and "nothing outbound" in plan["outbound"]
    assert cm.for_entity(vid) == []
    #  read back by the owner through the business development routes, as stored
    got = client.get(f"/api/v1/org/{vid}/bd")
    assert got.status_code == 200 and got.json()["business_development_plan"] == plan


def test_g108c_fu3189_a_stage_whose_concept_is_silent_says_not_stated(client, stores):
    silent = {**BAKERY, "concept": "A made-up idea.", "design": "", "commercialisation": "",
              "problem": "A made-up idea with nothing else said."}
    p = _load(_establish(client, silent))["business_development_plan"]
    assert [s["stage"] for s in p["stages"]] == list(BDP_IDS)
    nots = [s for s in p["stages"] if s["draft"]["text"] == "not stated"]
    assert nots and all(s["draft"]["from"] is None for s in nots), p["stages"]


# ══ FU-3189 (clause 1): the plan is its owner's alone ════════════════════════════════════════════════════════════
def test_g108c_fu3189_isolation_only_the_entitys_owner_reads_its_plan(client, monkeypatch, tmp_path):
    from test_g17_org import _done, _world
    from agentic_core.api import vsb as _vsb
    W = _world(client, monkeypatch, tmp_path, "g108c")
    H = W["H"]
    vid = _establish(client, BAKERY, headers=H["ann"])
    W["paths"] = tuple(W["paths"]) + (_vsb._vsb_path(vid),)
    try:
        mine = client.get(f"/api/v1/org/{vid}/bd", headers=H["ann"])
        assert mine.status_code == 200, mine.text[:300]
        assert [s["stage"] for s in mine.json()["business_development_plan"]["stages"]] == list(BDP_IDS)
        for who in ("q", "r", "bo", "adm"):
            r = client.get(f"/api/v1/org/{vid}/bd", headers=H[who])
            assert r.status_code == 404 and "market_analysis" not in r.text, (who, r.status_code, r.text[:200])
        #  Workstation's own business development carries no entity's plan
        assert "business_development_plan" not in client.get("/api/v1/org/platform/bd", headers=H["adm"]).json()
    finally:
        _done(W)


# ══ clause 2: the CBDO's standing duty moves a step it leads, through G110a's path, never past the authorisation ════
def test_g108c_a_cbdo_duty_moves_a_bd_step_it_leads_and_never_past_the_owners_authorisation(client, monkeypatch,
                                                                                            tmp_path):
    from test_g110b_duties import CBDO, OFF, _beat, _duties, _run_one, _w
    from test_g17_org import _done, _got
    from agentic_core.api import commissions as cm
    from agentic_core.org import assignments as A, bd
    W, jobs = _w(client, monkeypatch, tmp_path, "g108c2")
    H, ea = W["H"], W["ea"]
    try:
        #  the switch is off: the beat files nothing; the CBDO's duty is due, for a person to file
        _beat(jobs, OFF)
        assert A.read_all(ea) == [] and not jobs.fold(jobs.read_rows())
        duty = _duties(client, W)[CBDO]
        assert duty["state"] == "due", duty
        oid = _got(client.post(f"/api/v1/org/{ea}/bd", headers=H["ann"], json={
            "what": "a made-up signal: households ask for an earlier loaf", "evidence": "made-up notes"}))[
            "opportunity"]["commission_id"]
        aid = _got(client.post(f"/api/v1/org/{ea}/duties/file", headers=H["ann"],
                               json={"duty_key": CBDO}))["assignment"]["assignment_id"]
        url = f"/api/v1/org/{ea}/assignments/{aid}/run"

        def op(frm, to):
            return client.post(url, headers=H["ann"], json={
                "act": "draft", "uses": duty["uses"], "budget_tokens": 8000,
                "bd_step": {"commission_id": oid, "from_step": frm, "to": to}})
        #  never the owner's authorisation, never past it: refused at the owner's act, nothing queued
        d = cm.read_all()
        d["commissions"][oid]["bd"]["step"] = "go_to_market"
        cm._write(d)
        r = op("go_to_market", "owner_authorisation")
        assert r.status_code == 409 and "never makes the owner's authorisation" in r.text, r.text[:300]
        d["commissions"][oid]["bd"]["step"] = "acquisition"
        cm._write(d)
        r = op("acquisition", "onboarding_delivery")
        assert r.status_code == 409, r.text[:300]
        d["commissions"][oid]["bd"]["step"] = "signals"
        cm._write(d)
        assert not jobs.fold(jobs.read_rows()), "a refused act queued a job"
        #  a step the CBDO leads (its centre's opportunity unit, its line): the person opens the duty's work, the job
        #  runs through G110a's path, the step moves, recorded as the seat's and never a person's
        got = _got(op("signals", "opportunity"))
        assert got["assignment"]["run"]["job_state"] == "queued"
        job = _run_one(jobs)
        assert job["payload"]["bd_step"]["to"] == "opportunity"
        c = cm.read_all()["commissions"][oid]
        h = c["bd"]["history"][-1]
        assert c["bd"]["step"] == "opportunity" and h["seat_id"] == "cascade_cbdo" and h["person"] is False, h
        assert h["via"]["job_id"] == job["id"] and h["output"]["label"] == "draft" and h["output"]["sent"] is False
        a = next(x for x in A.read_all(ea) if x["assignment_id"] == aid)
        assert a["from_duty"]["duty_key"] == CBDO and a["bd_step"]["moved"] is True
        assert bd.authorisation(c) is None                              # nothing authorised by the duty
    finally:
        _done(W)


# ══ review: the departure left in the bdp engine (its eighth stage's investor wording) is held on an open row ═══════
def test_g108c_review_the_engines_investor_wording_left_unchanged_is_held_on_an_open_row():
    """G108c titles the eighth stage "Executive summary" (the 22 Nov ruling) on the entity but leaves the bdp engine's
    own stage table and prompts as they are; while they still carry an investor's wording, an open row must name the
    engine's file and that wording (its notes cited wave 4's draft row 4143, never registered)."""
    src = (ROOT / "agentic_core" / "api" / "intelligence.py").read_text(encoding="utf-8")
    if "investor-ready" not in src and "investor-grade" not in src:
        return
    rows = json.loads((ROOT / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]
    held = [r for r in rows if r.get("status") == "open" and "agentic_core/api/intelligence.py" in (r.get("files") or [])
            and "investor-ready" in r.get("title", "") + r.get("why", "") and r.get("slot") != "P18.2"]
    assert held, "the bdp engine's investor wording is left unchanged with no open row holding it"


# ══ G108c landing (W3470; FU-3212): no generated BD or BDP text says "investor" (the Owner's ruling of 22 Nov) ══════
def test_g108c_landing_no_generated_bd_or_bdp_text_says_investor(client, stores, monkeypatch):
    """The ruling of 22 Nov bars investor material. G108c titled the entity's eighth stage "Executive summary" but the
    bdp engine itself still asked for an "investor-ready executive summary", an "investor-grade market analysis" and
    "The Ask & Use of Funds ... if funded", and the BD measures' answer named "investor material". None of it is
    asked for or said now: the engine's stage table and prompts, its stream for a made-up challenge, the captured
    stream the Intelligence Lab's rendered test plays, an entity's Genesis plan, its BD listing and its measures."""
    from agentic_core.api import intelligence as I
    bad = re.compile(r"investor|use of funds|if funded", re.I)
    for k, label, desc in I._BDP_STAGES:
        assert not bad.search(label + " " + desc), (k, desc)
    for k, prompt in I._BDP_PROMPTS.items():
        assert not bad.search(prompt), (k, bad.search(prompt).group(0))
    r = client.post("/api/v1/intelligence/bdp", json={"challenge": "G108c landing made up: a village bakery's delivery",
                                                      "domain": "enterprise", "rigor": "standard", "focus": "balanced"})
    assert r.status_code == 200 and "executive_summary" in r.text, r.text[:300]
    assert not bad.search(r.text), bad.search(r.text).group(0)
    fx = (ROOT / "apps/workstation-superapp/src/pages/IntelligenceLab.fixture.json").read_text(encoding="utf-8")
    assert not bad.search(fx), "the captured BDP stream still says it"
    vid = _establish(client, BAKERY)
    assert not bad.search(json.dumps(_load(vid).get("business_development_plan")))
    for u in (f"/api/v1/org/{vid}/bd", f"/api/v1/org/{vid}/bd/measures"):
        got = client.get(u)
        assert got.status_code == 200 and not bad.search(got.text), (u, got.status_code, got.text[:300])
