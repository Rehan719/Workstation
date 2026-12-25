"""G108b (P18.2 part 2, "BD records and measures"): on G108a's opportunity commissions (no second CRM). Rows FU-3184
(per opportunity: its made-up parties, interactions as drafts, evidence with its source and date, the decision at the
owner's authorisation), FU-3185 (the fifteen measures computed only from recorded facts, each figure labelled actual,
forecast, assumed or simulated, or "not measured"), FU-3186 (FU-3037's recommendation: the platform generates no
forecast; a person's own typed figures, "your assumption", shown only to them), FU-3187 (competitor benchmarks as
records with source and date, typed by a person, never fetched) and FU-3188 (a seat's job moves a business development
step its seat leads, through G110a's path, never past the owner's authorisation).

Made-up concepts, parties and records only, in this test's own data root; sign-in is set by monkeypatch in this process
only. Nothing connects outward, decides, releases a hold, moves money or deletes an entity. No switch is flipped: the
jobs' switch is passed to claim() as a value, in this process only."""
from __future__ import annotations

import asyncio
import json
import pathlib
import socket
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401
from test_g108a_bd import AFTER, WALK, _bakery, _mv, _walk, stores  # noqa: E402,F401
from test_g109_designer import BAKERY, _establish, _load  # noqa: E402

DAY = "2026-11-03"
MACHINE = {"user_id": "u-g108b-si", "service_identity": True}


def _rec(client, vid, cid, **body):
    return client.post(f"/api/v1/org/{vid}/bd/{cid}/records", json=body)


def _measures(client, vid):
    r = client.get(f"/api/v1/org/{vid}/bd/measures")
    assert r.status_code == 200, r.text[:400]
    return r.json()


def _row(got, mid):
    return next(m for m in got["measures"] if m["measure"] == mid)


def _authorise(client, vid, cid):
    _walk(client, vid, cid)
    r = _mv(client, vid, cid, "go_to_market", "owner_authorisation", typed=cid, ev="go: a made-up reason to proceed")
    assert r.status_code == 200, r.text[:300]


# ══ FU-3184: the records of an opportunity, entered by a person; the decision read from the path ══════════════════
def test_g108b_fu3184_an_opportunity_keeps_its_parties_interactions_evidence_and_decision(client, stores):
    from agentic_core.api import commissions as cm
    from agentic_core.org import bd, bd_measures as bm
    vid, cid = _bakery(client)
    #  a party is made-up only (FU-2922), with its kind
    assert _rec(client, vid, cid, kind="party", name="a made-up household", party="customer").status_code == 422
    assert _rec(client, vid, cid, kind="party", name="a made-up household", party="boss", made_up=True).status_code \
        == 422
    p = _rec(client, vid, cid, kind="party", name="a made-up household", party="customer", made_up=True)
    assert p.status_code == 200, p.text[:300]
    pid = p.json()["record"]["id"]
    #  an interaction is a draft with a recorded party: never sent, nobody contacted
    assert _rec(client, vid, cid, kind="interaction", channel="call", text="ask about mornings").status_code == 422
    i = _rec(client, vid, cid, kind="interaction", channel="call", text="made-up: ask about mornings", **{"with": pid})
    assert i.status_code == 200, i.text[:300]
    assert i.json()["record"]["label"] == "draft" and i.json()["record"]["sent"] is False
    assert i.json()["record"]["contacts"] == 0
    #  evidence carries its source and its date (not in the future), and no contact detail
    for bad in ({"source": "", "dated": DAY}, {"source": "a made-up survey", "dated": "03/11/2026"},
                {"source": "a made-up survey", "dated": "2999-01-01"},
                {"source": "see example.org/survey", "dated": DAY}):
        r = _rec(client, vid, cid, kind="evidence", text="made-up: three households asked", **bad)
        assert r.status_code == 422, (bad, r.text[:200])
    e = _rec(client, vid, cid, kind="evidence", text="made-up: three households asked", source="a made-up survey",
             dated=DAY)
    assert e.status_code == 200 and e.json()["record"]["dated"] == DAY and e.json()["record"]["source"]
    #  a machine records nothing
    with pytest.raises(bd.Refused) as x:
        bm.add_record(vid, cid, "evidence", {"text": "made-up", "source": "made-up", "dated": DAY}, MACHINE)
    assert x.value.status == 403
    #  another entity's opportunity: as for an id that names nothing
    other = _establish(client, BAKERY)
    assert _rec(client, other, cid, kind="evidence", text="made-up", source="made-up", dated=DAY).status_code == 404
    #  the decision is read from the path: not decided, then the person's typed-back authorisation with its reason
    shown = client.get(f"/api/v1/org/{vid}/bd").json()["opportunities"][0]["records"]
    assert [r["id"] for r in shown["parties"]] == [pid] and len(shown["interactions"]) == 1
    assert shown["decision"]["state"].startswith("not decided")
    _authorise(client, vid, cid)
    shown = client.get(f"/api/v1/org/{vid}/bd").json()["opportunities"][0]["records"]
    assert shown["decision"]["state"] == "authorised by a person" and "made-up reason" in shown["decision"]["reason"]
    assert "decision" not in cm.read_all()["commissions"][cid]["bd"]          # read, never stored apart
    #  erased with the person: their words, never the opportunity
    who = {"user_id": "u-g108b-made-up", "username": "g108b-made-up"}
    bm.add_record(vid, cid, "party", {"name": "a made-up partner", "party": "partner", "made_up": True}, who)
    cm.erase_hook(who["username"], who)
    recs = cm.read_all()["commissions"][cid]["bd"]["records"]
    assert recs[-1]["name"] == "[erased]" and "u-g108b-made-up" not in json.dumps(recs)


# ══ FU-3185: every figure labelled, from recorded facts only; "not measured" where none ════════════════════════════
def test_g108b_fu3185_every_measure_is_labelled_and_none_is_invented(client, stores):
    from agentic_core.org import bd_measures as bm
    vid = _establish(client, BAKERY)
    got = _measures(client, vid)
    assert [m["measure"] for m in got["measures"]] == list(bm.MEASURE_IDS) and len(bm.MEASURE_IDS) == 15
    assert all(m["label"] == bm.NOT_MEASURED and m["figure"] is None for m in got["measures"])   # nothing recorded
    r = client.post(f"/api/v1/org/{vid}/bd", json={"what": "a made-up signal: offices ask for lunch loaves",
                                                     "evidence": "made-up notes"})
    cid = r.json()["opportunity"]["commission_id"]
    _rec(client, vid, cid, kind="party", name="a made-up office", party="customer", made_up=True)
    _rec(client, vid, cid, kind="party", name="a made-up mill", party="partner", made_up=True)
    _rec(client, vid, cid, kind="evidence", text="made-up: five offices asked", source="a made-up note", dated=DAY)
    _authorise(client, vid, cid)
    _walk(client, vid, cid, "owner_authorisation", AFTER[:2])
    got = _measures(client, vid)
    assert bm.unlabelled(got) == []
    for m in got["measures"]:
        assert m["label"] in bm.LABELS + (bm.NOT_MEASURED,), m
        assert (m["figure"] is None) == (m["label"] == bm.NOT_MEASURED), m
        assert m["basis"], m
    assert _row(got, "qualified_opportunities")["label"] == "actual"
    assert _row(got, "qualified_opportunities")["figure"] == 1
    assert _row(got, "conversion")["figure"] == 100.0 and _row(got, "pipeline_quality")["figure"] == 100.0
    assert _row(got, "adoption")["label"] == "simulated" and _row(got, "adoption")["figure"] == 1
    assert _row(got, "partner_contribution")["label"] == "simulated"
    #  no money moves: the money measures are not measured, and no forecast is composed
    for mid in ("acquisition_cost", "lifetime_value", "retention", "churn", "revenue_per_customer",
                "recurring_revenue", "gross_margin", "payback", "international_performance"):
        assert _row(got, mid)["label"] == bm.NOT_MEASURED and _row(got, mid)["figure"] is None, mid
    blob = json.dumps(got).lower()
    for word in ("valuation of", "investor-ready", "£"):
        assert word not in blob, word


# ══ FU-3186: a forecast is only a person's own typed figure, shown only to them ═══════════════════════════════════
def test_g108b_fu3186_a_forecast_is_a_persons_own_assumption_shown_to_them_alone(client, stores):
    from agentic_core.api import commissions as cm
    from agentic_core.org import bd, bd_measures as bm
    vid, cid = _bakery(client)
    _authorise(client, vid, cid)
    _walk(client, vid, cid, "owner_authorisation", AFTER)
    got = _measures(client, vid)
    #  no person typed an assumption: no figure anywhere is a forecast or an assumption
    labels = [m["label"] for m in got["measures"]]
    assert "forecast" not in labels and "assumed" not in labels and got["your_plan"]["figures"] == []
    url = f"/api/v1/org/{vid}/bd/plan"
    assert client.post(url, json={"measure": "payback", "figure": 7, "unit": "months", "label": "actual"}) \
        .status_code == 422                                                     # a person's figure is never actual
    assert client.post(url, json={"measure": "valuation", "figure": 7, "unit": "amount", "label": "assumed"}) \
        .status_code == 422
    r = client.post(url, json={"measure": "churn", "figure": 4.5, "unit": "percent", "label": "forecast",
                               "note": "my own made-up guess"})
    assert r.status_code == 200 and r.json()["figure"]["said"] == bm.YOURS, r.text[:300]
    with pytest.raises(bd.Refused) as x:
        bm.add_plan_figure(vid, {"measure": "churn", "figure": 1, "unit": "percent", "label": "assumed"}, MACHINE)
    assert x.value.status == 403
    got = _measures(client, vid)
    mine = got["your_plan"]
    assert mine["public"] is False and mine["exported"] is False and mine["said"] == bm.YOURS
    assert [(f["measure"], f["figure"], f["label"], f["said"]) for f in mine["figures"]] == \
        [("churn", 4.5, "forecast", bm.YOURS)]
    assert _row(got, "churn")["label"] == bm.NOT_MEASURED          # the person's figure never becomes the measure
    #  never shown to another person, never in a listing or the commission's own record
    other = {"user_id": "u-g108b-other", "username": "g108b-other"}
    assert bm.plan_of(vid, other)["figures"] == []
    assert bm.measures(vid, other)["your_plan"]["figures"] == []
    for shown in (client.get(f"/api/v1/org/{vid}/bd").text, json.dumps(cm.read_all()["commissions"])):
        assert "my own made-up guess" not in shown and "4.5" not in shown
    #  erased with the person: their planning document is emptied, the opportunity kept
    who = {"user_id": "u-g108b-planner", "username": "g108b-planner"}
    bm.add_plan_figure(vid, {"measure": "retention", "figure": 80, "unit": "percent", "label": "assumed"}, who)
    assert len(bm.plan_of(vid, who)["figures"]) == 1
    cm.erase_hook(who["username"], who)
    assert bm.plan_of(vid, who)["figures"] == [] and cid in cm.read_all()["commissions"]
    #  a figure in the measures with no label is never shown
    assert bm.unlabelled({"x": [{"figure": 3}]}) == ["$.x[0]"]


# ══ FU-3187: a competitor's benchmark is a person's record with its source and date; nothing is fetched ══════════
def test_g108b_fu3187_a_benchmark_carries_its_source_and_date_and_nothing_is_fetched(client, stores, monkeypatch):
    vid, cid = _bakery(client)
    real = socket.socket.connect

    def refuse(self, addr):
        if self.family == getattr(socket, "AF_UNIX", None):
            return real(self, addr)
        raise AssertionError(f"an outward connection was tried: {addr}")
    monkeypatch.setattr(socket.socket, "connect", refuse)
    body = {"kind": "benchmark", "competitor": "a made-up bakery", "measure": "adoption", "figure": 300,
            "unit": "count"}
    assert _rec(client, vid, cid, **body, source="a made-up trade note").status_code == 422      # no date
    assert _rec(client, vid, cid, **body, dated=DAY).status_code == 422                          # no source
    assert _rec(client, vid, cid, **body, source="https://example.org", dated=DAY).status_code == 422
    r = _rec(client, vid, cid, **body, source="a made-up trade note", dated=DAY)
    assert r.status_code == 200, r.text[:300]
    got = _measures(client, vid)
    assert len(got["benchmarks"]) == 1
    b = got["benchmarks"][0]
    assert b["source"] == "a made-up trade note" and b["dated"] == DAY and b["label"] == "actual"
    assert "never fetched" in b["basis"] and b["opportunity"] == cid
    src = (ROOT / "agentic_core/org/bd_measures.py").read_text(encoding="utf-8")
    for word in ("requests", "httpx", "urlopen", "smtplib", "socket", "import openai"):
        assert word not in src, word


# ══ FU-3188: a seat's job moves a step its seat leads, through G110a's path, never past the owner's authorisation ══
def _seat_world(client, monkeypatch, tmp_path, tag):
    from test_g110a_roles_run import _assign, _w
    from agentic_core.api import commissions as cm
    from agentic_core.org import bd
    W, jobs = _w(client, monkeypatch, tmp_path, tag)
    #  an opportunity of the made-up entity, at product and service design (its earlier steps are not under test here)
    c = cm.propose(source_kind=bd.SOURCE_KIND, source_ref=W["ea"], scope=W["ea"],
                   need={"what": "a made-up opportunity", "where": "business development", "evidence": "made-up"},
                   criteria=["made-up"], by_principal="the entity's owner", principal_id=W["N"]["ann_id"]
                   if "ann_id" in W["N"] else None, kind="organisation", opened_by=None,
                   bd={"step": "product_service_design", "history": [], "outbound": bd.NO_OUTBOUND,
                       "served_by": bd.SERVED_BY, "made_up_only": True})
    a = _assign(client, W)
    return W, jobs, c["id"], a["assignment_id"]


def test_g108b_fu3188_a_seat_job_moves_its_step_and_never_passes_the_owners_authorisation(client, monkeypatch,
                                                                                            tmp_path):
    from test_g17_org import _done, _got
    from test_g110a_roles_run import ON, SEAT, USES
    from agentic_core.api import commissions as cm
    from agentic_core.org import assignments as A, bd
    W, jobs, oid, aid = _seat_world(client, monkeypatch, tmp_path, "g108b5")
    ea, H = W["ea"], W["H"]
    url = f"/api/v1/org/{ea}/assignments/{aid}/run"

    def op(**link):
        return client.post(url, headers=H["ann"], json={"act": "draft", "uses": USES, "budget_tokens": 8000,
                                                        "bd_step": {"commission_id": oid, **link}})
    try:
        #  refused at the owner's act, nothing queued: a step the seat does not lead, a skipped step, a stale step,
        #  and the owner's authorisation (or past it)
        for link, word in (({"from_step": "pricing_unit_economics", "to": "go_to_market"}, "is at"),
                           ({"from_step": "product_service_design", "to": "go_to_market"}, "next step only"),
                           ({"from_step": "go_to_market", "to": "owner_authorisation"}, "is at")):
            r = op(**link)
            assert r.status_code == 409 and word in r.text, (link, r.text[:300])
        assert bd.seat_step_refusal(ea, _load(ea), SEAT, {"commission_id": oid, "from_step": "go_to_market",
                                                          "to": "owner_authorisation"}) is not None
        d = cm.read_all()
        d["commissions"][oid]["bd"]["step"] = "go_to_market"
        cm._write(d)
        r = op(from_step="go_to_market", to="owner_authorisation")
        assert r.status_code == 409 and "never makes the owner's authorisation" in r.text, r.text[:300]
        d["commissions"][oid]["bd"]["step"] = "product_service_design"
        cm._write(d)
        assert not jobs.fold(jobs.read_rows()), "a refused act queued a job"
        #  bd.move itself: a seat's job never makes the authorisation and never moves past it
        with pytest.raises(bd.Refused) as x:
            bd.move(ea, _load(ea), oid, "product_service_design", "owner_authorisation", SEAT, "made-up", MACHINE,
                    via={"job_id": "j-made-up"})
        assert x.value.status == 403 and x.value.word == "SEAT_JOB_PAST_AUTHORISATION"
        #  the CFO leads pricing: the work opened for it, the job runs through G110a's path, the step moves
        got = _got(op(from_step="product_service_design", to="pricing_unit_economics"))
        assert got["assignment"]["run"]["job_state"] == "queued"
        leased = jobs.claim(["entity.commission"], **ON)
        assert leased and leased["payload"]["bd_step"]["to"] == "pricing_unit_economics"
        done = asyncio.run(jobs.run(leased))
        assert done["ok"] and done["job"]["state"] == "done", done
        c = cm.read_all()["commissions"][oid]
        h = c["bd"]["history"][-1]
        assert c["bd"]["step"] == "pricing_unit_economics" and h["seat_id"] == SEAT and h["person"] is False
        assert h["via"]["job_id"] == leased["id"] and h["output"]["label"] == "draft" and h["output"]["sent"] is False
        assert A.read_all(ea)[0]["bd_step"]["moved"] is True
        assert bd.authorisation(c) is None                                  # nothing authorised by the job
    finally:
        _done(W)


def test_g108b_fu3188_a_forged_link_past_the_authorisation_runs_nothing(client, monkeypatch, tmp_path):
    from test_g17_org import _done, _got
    from test_g110a_roles_run import ON, USES
    from agentic_core.api import commissions as cm
    from agentic_core.org import assignments as A
    W, jobs, oid, aid = _seat_world(client, monkeypatch, tmp_path, "g108b6")
    ea, H = W["ea"], W["H"]
    try:
        _got(client.post(f"/api/v1/org/{ea}/assignments/{aid}/run", headers=H["ann"], json={
            "act": "draft", "uses": USES, "budget_tokens": 8000,
            "bd_step": {"commission_id": oid, "from_step": "product_service_design", "to": "pricing_unit_economics"}}))
        #  the link is changed after the owner's act to the owner's authorisation: at the claim, refused, runs nothing
        d = cm.read_all()
        d["commissions"][oid]["bd"]["step"] = "go_to_market"
        cm._write(d)
        forged = {"commission_id": oid, "from_step": "go_to_market", "to": "owner_authorisation"}
        with A._lock(ea):
            rows = A.read_all(ea)
            rows[0]["run"]["bd_step"] = forged
            A._write(ea, rows)
        rows = jobs.read_rows()
        assert jobs.claim(["entity.commission"], **ON) is None
        j = next(iter(jobs.fold(jobs.read_rows()).values()))
        assert j["state"] == "failed" and "refused" in j["reason"], j
        c = cm.read_all()["commissions"][oid]
        assert c["bd"]["step"] == "go_to_market" and c["bd"]["history"] == []
        assert A.read_all(ea)[0]["output"] is None and rows is not None
    finally:
        _done(W)


# ══ review 1: a benchmark names one of the fifteen measures - never a valuation or an investor's figure ══════════════
def test_g108br1_a_benchmark_is_never_a_valuation(client, stores):
    from agentic_core.api import commissions as cm
    vid, cid = _bakery(client)
    before = json.dumps(cm.read_all()["commissions"][cid])
    for measure in ("valuation", "pre-money valuation", "investor return", "loaves a day"):
        r = _rec(client, vid, cid, kind="benchmark", competitor="a made-up bakery", measure=measure, figure=5000000,
                 unit="amount", source="a made-up trade note", dated=DAY)
        assert r.status_code == 422, (measure, r.text[:200])
    assert json.dumps(cm.read_all()["commissions"][cid]) == before                       # nothing was written
    assert _measures(client, vid)["benchmarks"] == []
    r = _rec(client, vid, cid, kind="benchmark", competitor="a made-up bakery", measure="churn", figure=3,
             unit="percent", source="a made-up trade note", dated=DAY)
    assert r.status_code == 200 and r.json()["record"]["measure"] == "churn", r.text[:200]


# ══ review 2 (G108b): what P18.2 still lacks after G108a and G108b is an open row of the item ══════════════════════
def test_g108b_review2_bdps_eight_stages_unbuilt_are_said_on_an_open_row_of_p18_2():
    #  P18.2's ACCEPT (1): a floor guard reads BDP's eight stages back from a new entity's store. G108a left the bdp
    #  composition to G108b (its departure 4); while Genesis never calls BDP, an open row of P18.2 must say so
    gen = (ROOT / "agentic_core/api/genesis.py").read_text(encoding="utf-8")
    if "DDPIE and BDP were listed and never called" not in gen:
        return                                          # built: the row's own ACCEPT guard holds it then
    rows = json.loads((ROOT / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]
    open_ = [r for r in rows if r.get("slot") == "P18.2" and r.get("status") == "open"
             and "eight stages" in r.get("why", "") and "bdp" in r.get("why", "")]
    assert open_, "BDP's eight stages are not composed by Genesis, and no open row of P18.2 says so"
