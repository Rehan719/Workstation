"""LANE-E W1816 (P5.13 clauses 3, 1 and 2) - Care's urgent routes from the one list: someone seriously ill or injured, a
mental health crisis and someone getting worse, each step quoted from its NHS website page, typed and never composed,
first on every Care answer; the Care texts that typed a row's read date read it from the register; every combination of
the falls count's old factors returns no count; and no Care answer or page calls itself safe, validated or compliant.

Built in lane E (the Owner's local session) beside the cloud's rounds; the cloud moves this guard into the spine at
integration. Its own copy of the spine's `client` fixture is here, so this file runs alone:
    python -m pytest integration_tests/test_lane_e_w1816.py -q
The page's half is pages/domains/CareHub.urgent.test.tsx, run with vitest. Made-up observations and concerns only.
"""
import asyncio
import datetime
import inspect
import itertools
import json
import os
import pathlib
import re

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("AI_DISABLE_LOCAL", "1")
ROOT = pathlib.Path(__file__).resolve().parents[1]


def _refuse_an_unisolated_run(env=os.environ):
    """As the spine's (W748): never against the repository's own data/."""
    real = os.path.normcase(os.path.realpath(ROOT / "data"))
    roots = [env.get("DATA_DIR") or "", env.get("WORKSTATION_DATA_DIR") or ""]
    if not all(roots) or any(os.path.normcase(os.path.realpath(r)) == real for r in roots):
        raise RuntimeError("DATA_DIR or WORKSTATION_DATA_DIR is not set, or names the repository's own data/: run this "
                           "file with integration_tests/conftest.py loaded.")


_refuse_an_unisolated_run()


@pytest.fixture(scope="module")
def client():
    """The spine's fixture (W748): the startup heartbeat loop is stopped, and none is left running."""
    from agentic_core.app_mvp import app
    with TestClient(app, raise_server_exceptions=True) as c:
        from agentic_core.organism import heartbeat as hb

        async def _stop():
            hb.heartbeat.stop()
            t = hb.heartbeat._task
            if t is not None and not t.done():
                t.cancel()
                await asyncio.wait({t})
        c.portal.call(_stop)
        yield c
        import gc
        alive = [id(o) for o in gc.get_objects() if type(o).__name__ == "OrganismHeartbeat"
                 and callable(getattr(getattr(o, "_task", None), "done", None)) and not o._task.done()]
        assert not alive, "a test started the heartbeat loop again and left it running"


OBS = {"resp_rate": "22", "spo2": "93", "oxygen": "air", "systolic_bp": "105", "pulse": "95", "temp": "37.0",
       "consciousness": "alert"}
ENGLAND = "England (Care Act 2014)"
DOORS = (
    ("risk, training", "/api/v1/care/risk-assess", {"tool": "news2", "patient_data": OBS, "purpose": "training"}),
    ("risk, someone's care (held)", "/api/v1/care/risk-assess", {"tool": "news2", "patient_data": OBS}),
    ("safeguarding, a child", "/api/v1/care/safeguarding", {"concern": "W1816 made up", "concern_about":
                                                            "a child or young person", "jurisdiction": ENGLAND}),
    ("safeguarding, an adult", "/api/v1/care/safeguarding", {"concern": "W1816 made up", "concern_about": "an adult",
                                                             "jurisdiction": ENGLAND}),
    ("care plan", "/api/v1/care/care-plan", {"patient_profile": {"age": "80"}, "care_needs": ["W1816 made-up need"]}),
    ("handover", "/api/v1/care/handover", {"patient_summary": "W1816 made up", "current_situation": "W1816 made up"}),
)
#  a claim that the page, a tool or an answer is safe, validated or compliant (a disclaimer that it MUST be validated by
#  a professional claims nothing, nor does the compliance screen's "never reported as compliant")
CLAIM = re.compile(r"\b(?:is|are|been|was|fully|clinically)\s+(?:safe|validated|compliant)\b|"
                   r"\b(?:safe|validated|compliant)\s+(?:tool|tools|score|scores|scoring|assessment|plan|care plan|"
                   r"handover|answer|result|output|draft|page|process|guidance)\b", re.I)


def test_w1816_care_answers_carry_the_urgent_routes_first_from_the_one_list_and_compose_none(client, monkeypatch):
    """W1816 (lane E):
    L1 each Care door, on the floor, with a capture in the model's place and with a composer that returns nothing: the
       answer's first key is Care's three urgent routes, each step equal to its row of the one list, the 999 line first;
       each route's page a row of the register read at its publisher's page, and a row taken away is said NOT CHECKED;
    L2 a row made stale (ninety-one days) reads NOT RECENTLY CHECKED; the nations not read say so; the one list is
       Law's list (one constant), Law's answers keep Law's three; the children's route, the falls 410 and MUST's 409 read
       their own rows by the same rule, and no Care tool's standard types a read date;
    L3 every combination of the falls count's eleven old factors returns no count, with the 410's words;
    L4 no answer, page or registry entry of Care says it is safe, validated or compliant, and the risk tool is not said
       to interpret;
    L5 the risk page draws the 999 line and the routes above the score, and the risk door's 422 cuts a long id."""
    from agentic_core.api import care as _care
    from agentic_core.care import scoring as _sc
    from agentic_core.legal import time_limits as _tl
    from agentic_core.legal import urgent as _urg
    care_rows = [s for s in _urg.SITUATIONS if s.get("for") == "care"]
    assert [s["id"] for s in care_rows] == list(_urg.CARE_IDS) == ["seriously_ill_or_injured", "mental_health_crisis",
                                                                    "getting_worse"], _urg.CARE_IDS
    register = _tl._register()

    def first_routes(j, door):
        assert list(j)[0] == "urgent", (door, "the urgent routes are not the answer's first key", list(j)[:3])
        got = j["urgent"]
        assert [r["id"] for r in got] == list(_urg.CARE_IDS), (door, [r.get("id") for r in got])
        for r, s in zip(got, care_rows):
            assert r["steps"] == list(s["steps"]), (door, "a step is not the list's typed words", r["id"])
            assert r["nations"] == ["England"] and r["nations_not_read"] == ["Wales", "Scotland", "Northern Ireland"]
            for src in r["sources"]:
                assert src["read"] is True and src["page"].startswith("https://www.nhs.uk/"), (door, src)
        assert "999" in got[0]["steps"][0], (door, "the first step is not the 999 line")
        return got

    #  L1 - on the floor, with a capture in the model's place, and with a composer that returns nothing
    async def _capture(*a, **k):
        return "W1816 a stand-in model's capture: SBAR, goals, a process.", {"served_by": "w1816-stand-in-model"}

    async def _nothing(*a, **k):
        return "", {"served_by": "w1816-stand-in-model"}
    for composer in (None, _capture, _nothing):
        with monkeypatch.context() as m:
            if composer is not None:
                m.setattr(_care, "ai_text", composer)
            for door, path, body in DOORS:
                r = client.post(path, json=body)
                assert r.status_code == 200, (door, composer, r.status_code, r.text[:200])
                first_routes(r.json(), (door, getattr(composer, "__name__", "floor")))
    for s in care_rows:
        rows = [(register or {}).get(sid) for sid in s["sources"]]
        for sid, row in zip(s["sources"], rows):
            assert row and row.get("read_on") and row.get("page", "").startswith("https://www.nhs.uk/"), sid
        for step in s["steps"]:          # each step is quoted, word for word, in one of its own rows
            assert any(step in row["says"] for row in rows), (s["id"], "a step is not quoted in its rows", step)
    with monkeypatch.context() as m:                   # a row taken away: said NOT CHECKED, never as read
        m.setattr(_tl, "_register", lambda: {k: v for k, v in (register or {}).items() if k != "nhs-when-to-call-999"})
        got = client.post("/api/v1/care/handover", json=DOORS[-1][2]).json()["urgent"]
        src = got[0]["sources"][0]
        assert src["read"] is False and src["checked"].startswith("NOT CHECKED"), src

    #  L2 - THE NINETY-DAY RULE, THE NATIONS NOT READ, THE ONE LIST
    with monkeypatch.context() as m:
        m.setattr(_tl, "_today", lambda: datetime.date(2026, 11, 29) + datetime.timedelta(days=91))
        got = client.post("/api/v1/care/handover", json=DOORS[-1][2]).json()["urgent"]
        assert all(not src["recently_checked"] and src["checked"].startswith("NOT RECENTLY CHECKED")
                   for r in got for src in r["sources"]), [src["checked"] for r in got for src in r["sources"]]
    assert got[0]["not_read_said"] == _urg.NOT_READ_NATIONS.format(nations="Wales, Scotland and Northern Ireland")
    law = _urg.shown()
    assert [r["id"] for r in law] == list(_urg.FIXED_IDS) and not set(_urg.FIXED_IDS) & set(_urg.CARE_IDS)
    assert "nations_not_read" not in law[0], "Law's routes changed shape"
    src = inspect.getsource(_care)
    assert "_urg.shown(domain=\"care\")" in src and "SITUATIONS" not in src and "steps" not in src.split(
        "def _urgent_care", 1)[1].split("\n\n\n", 1)[0], "care.py keeps a list of its own"
    for name in ("childrens_route", "adult_route_only", "child_concern"):
        assert callable(getattr(_care, name)), name
    child_row = register[_care.CHILDRENS_ROW]
    assert child_row["page"] in _care.childrens_route() and _tl.checked(child_row["read_on"])["checked"] in (
        _care.childrens_route()), _care.childrens_route()
    with monkeypatch.context() as m:
        m.setattr(_tl, "_today", lambda: datetime.date.fromisoformat(child_row["read_on"]) + datetime.timedelta(days=91))
        assert "NOT RECENTLY CHECKED" in _care.childrens_route() and "NOT RECENTLY CHECKED" in _sc.withheld_sentence("must")
        c = client.post("/api/v1/care/safeguarding", json=DOORS[2][2]).json()
        assert "NOT RECENTLY CHECKED" in c["guidance"], c["guidance"][:300]
        f = client.post("/api/v1/care/risk-assess", json={"tool": "falls_risk", "patient_data": {}})
        assert f.status_code == 410 and "NOT RECENTLY CHECKED" in f.json()["detail"], f.text[:300]
    m409 = client.post("/api/v1/care/risk-assess", json={"tool": "must", "patient_data": {}})
    must_row = register[_sc.WITHHELD_ON_TERMS["must"]["row"]]
    assert m409.status_code == 409 and must_row["page"] in m409.json()["detail"] and _tl.checked(
        must_row["read_on"])["checked"] in m409.json()["detail"], m409.text[:300]
    for t in _care._TOOLS:
        assert not re.search(r"20\d\d-\d\d-\d\d", t.get("standard") or ""), ("a standard types a read date", t["id"])
    for d in (_sc.FALLS_RETIRED, _sc.WITHHELD_ON_TERMS["must"]):
        row = register[d["row"]]
        assert (d["page"], d["read_on"]) == (row["page"], row["read_on"]), ("a typed copy of a row", d["row"])

    #  L3 - EVERY COMBINATION OF THE FALLS COUNT'S ELEVEN OLD FACTORS: no count
    factors = list(_sc._FALLS_FACTORS)
    assert len(factors) == 11, factors
    from fastapi import HTTPException

    def refused_410(said):
        assert "do not use falls risk prediction tools" in said and "No count" in said, said[:200]
        assert not re.search(r"\b(?:count|score|total)\s*(?:of|is|:)?\s*\d", said), ("a count", said[:200])

    loop, n = asyncio.new_event_loop(), 0
    try:                         # every combination through the route's own handler (the HTTP client takes minutes)
        for k in range(len(factors) + 1):
            for combo in itertools.combinations(factors, k):
                req = _care.RiskAssessRequest(tool="falls_risk", patient_data={f_: True for f_ in combo})
                with pytest.raises(HTTPException) as e:
                    loop.run_until_complete(_care.risk_assessment(req, None))
                assert e.value.status_code == 410, (combo, e.value.status_code)
                refused_410(e.value.detail)
                n += 1
    finally:
        loop.close()
    assert n == 2 ** 11
    for k in (0, 1, 5, 11):                 # and some through the route, as a page asks
        for combo in itertools.islice(itertools.combinations(factors, k), 3):
            r = client.post("/api/v1/care/risk-assess", json={"tool": "falls_risk",
                                                              "patient_data": {f_: True for f_ in combo}})
            assert r.status_code == 410, (combo, r.status_code)
            refused_410(r.json()["detail"])
    s = _sc.score_falls({f_: True for f_ in factors})
    assert s["total"] is None and s["assessed"] is False and s["retired"] is True

    #  L4 - NOTHING CALLED SAFE, VALIDATED OR COMPLIANT; THE RISK TOOL NOT SAID TO INTERPRET
    said = []
    for door, path, body in DOORS:
        said.append(json.dumps(client.post(path, json=body).json(), ensure_ascii=False))
    claims = [m.group(0) for t in said for m in CLAIM.finditer(t)]
    assert claims == [], ("L4: a Care answer claims it is safe, validated or compliant", claims[:5])
    app = ROOT / "apps" / "workstation-superapp" / "src"
    hub = (app / "pages" / "domains" / "CareHub.tsx").read_text(encoding="utf-8")
    reg = (app / "lib" / "toolRegistry.ts").read_text(encoding="utf-8")
    care_reg = reg.split("{ name: 'Care'", 1)[1].split("]},", 1)[0]
    for text, where in ((hub, "CareHub.tsx"), (care_reg, "the registry's Care entries")):
        for w in (r"\bsafe\b", r"\bvalidated\b", r"\bcompliant\b"):
            assert not re.search(w, text, re.I), (where, w)
    assert "interpretation" not in care_reg and "nothing interprets the score" in care_reg, care_reg[:400]

    #  L5 - THE RISK PAGE AND THE RISK DOOR'S 422 (M16 review 2)
    risk = hub.split('endpoint="/api/v1/care/risk-assess"', 1)[1].split("fields={[", 1)[0]
    assert "emergencyFirst" in risk and "renderFirst=" in risk and "<UrgentRoutes routes={r?.urgent} />" in risk, risk[:300]
    assert hub.count("renderFirst={(r: any) => <div data-testid=\"care-urgent\"><UrgentRoutes routes={r?.urgent} /></div>}") == 4
    long_id = "w1816" * 40
    r = client.post("/api/v1/care/risk-assess", json={"tool": long_id})
    assert r.status_code == 422 and long_id not in r.json()["detail"] and long_id[:80] in r.json()["detail"] and (
        f"({len(long_id)} characters)" in r.json()["detail"]), r.text[:200]
