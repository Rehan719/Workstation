"""LANE-E W1733 (P5.13; FU-1886, FU-1824) - the Care risk door composes nothing only a clinician may say, the
emergency line is the first thing under a safeguarding answer, and the handover's own text says it is unreviewed.

Built in lane E (the Owner's local session) beside the cloud's rounds; the cloud moves this guard into the spine at
integration. Its own copy of the spine's `client` fixture is here, so this file runs alone:
    python -m pytest integration_tests/test_lane_e_w1733.py -q
The page's half (the 999 line before the badge and the tier box; the score block first) is
apps/workstation-superapp/src/pages/domains/CareHub.test.tsx, run with vitest.
"""
import asyncio
import json
import os
import pathlib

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


#  the headings the removed prompt asked a model for; none may appear in an answer of the risk door
COMPOSED_HEADINGS = ("Clinical Interpretation", "Recommended Actions", "Escalation Triggers", "Documentation Guidance")
CANARY = "W1733CANARY a stand-in's clinical interpretation"


def test_w1733_the_care_risk_door_composes_nothing_only_a_clinician_may_say_and_the_999_line_comes_first(
        client, monkeypatch):
    """W1733 (lane E), on P5.13's rulings of 2026-10-12 and the Owner's ruling of 2026-11-28, decision 1. Held here,
    with a stand-in model that answers anything it is asked (its canary marks its words):
    (a) POST /risk-assess with NEWS2 observations: the stand-in is never called; the answer holds the computed score,
        band, the chart's response wording and the acknowledgement, none of the stand-in's words and no composed
        section heading; its provenance says no call served it and nothing composed it, with the tool's tier; its text
        ends with NOT_REVIEWED, and a clinical context sent is said to be unread and is not echoed;
    (b) /risk-assess with each entry that is not a score (the three frames and the safeguarding entry): 409, each
        naming its own form's route, nothing composed; and the catalogue says which door each entry is used through;
    (c) POST /handover: the composed text ends with NOT_REVIEWED, composed by the stand-in or by the floor;
    (d) the 47 NEWS2 boundary cases still score as the chart does (the spine's own checker, called, not copied)."""
    from agentic_core.api import care as CARE
    from agentic_core.api._ai_provenance import review_said
    from agentic_core.ai.native.orchestrator import orchestrator
    from agentic_core.care.scoring import score_news2
    calls = []

    async def _ai_text(prompt, agent, **kw):
        calls.append(agent)
        return CANARY, {"served_by": "ollama:w1733-stand-in", "is_external": False}

    async def _model(prompt, agent="assistant", **kw):
        calls.append(agent)
        return {"output": CANARY, "served_by": "ollama:w1733-stand-in"}
    monkeypatch.setattr(CARE, "ai_text", _ai_text)
    monkeypatch.setattr(orchestrator, "complete", _model)
    tail = "_" + CARE.NOT_REVIEWED + "_"

    #  (a) the risk door computes, and composes nothing
    obs = {"resp_rate": "25", "spo2": "91", "oxygen": "yes", "systolic_bp": "90", "pulse": "131", "temp": "39.1",
           "consciousness": "voice"}
    r = client.post("/api/v1/care/risk-assess", json={"tool": "news2", "patient_data": obs,
                                                      "clinical_context": "W1733CTX a made-up context"})
    assert r.status_code == 200, r.text[:300]
    assert calls == [], ("the risk door asked a model or the floor", calls)
    body = r.json()
    said = json.dumps(body, ensure_ascii=False)
    want = score_news2(obs)
    s = body["score"]
    assert (s["total"], s["band"], s["response"]) == (want["total"], want["band"], want["response"]), s
    assert s["band"] == "high" and s["acknowledgement"] == next(t for t in CARE._TOOLS if t["id"] == "news2")["acknowledgement"]
    text = body["assessment"]
    assert s["response"] in text and s["acknowledgement"] in text, text
    assert CANARY not in said and "W1733CTX" not in said, "a composed word, or the context, is in the answer"
    for h in COMPOSED_HEADINGS:
        assert h not in said, ("a composed section heading is in the answer", h)
    assert not [ln for ln in text.split("\n") if ln.lstrip().startswith("#")], "the text holds a heading"
    prov = body["ai_provenance"]
    assert (prov["served_by"], prov["composed"], prov["is_external"], body["composed"]) == ("none", False, False, False), prov
    assert prov["review"] == review_said("care_risk_assess") and prov["review"].get("label"), prov["review"]
    assert text.rstrip().endswith(tail) and CARE.RISK_CONTEXT_NOT_READ in text, text[-400:]
    assert body["clinical_context_read"] is False
    plain = client.post("/api/v1/care/risk-assess", json={"tool": "news2", "patient_data": obs}).json()
    assert CARE.RISK_CONTEXT_NOT_READ not in plain["assessment"] and plain["assessment"].rstrip().endswith(tail)
    assert "computed in-house from the published table" in body["disclaimer"] and "nothing was composed" in body["disclaimer"]
    #  the prompt is removed, not reworded: nothing in the module asks a model for what only a clinician may say
    import inspect
    src = inspect.getsource(CARE)
    for asked in ("Reference current clinical guidelines", "## Clinical Interpretation", "## Escalation Triggers",
                  "## Recommended Actions (prioritised"):
        assert asked not in src, ("the risk prompt is still in the module", asked)
    assert calls == []

    #  (b) an entry that is not a score is refused at the risk door, with the route to its own form
    doors = {"care_plan": CARE.PLAN_DOOR, "checklist": CARE.PLAN_DOOR, "process_guidance": CARE.SAFEGUARDING_DOOR,
             "risk_score": CARE.RISK_DOOR, "withheld": None, "retired": None}
    cat = {t["id"]: t for t in client.get("/api/v1/care/tools").json()["tools"]}
    for tid, t in cat.items():
        assert t["door"] == doors[t["type"]] and t["door_said"], (tid, t.get("door"), t.get("door_said"))
    refused = [tid for tid, t in cat.items() if t["door"] in (CARE.PLAN_DOOR, CARE.SAFEGUARDING_DOOR)]
    assert sorted(refused) == ["dementia_care", "discharge", "mental_health", "safeguarding"], refused
    for tid in refused:
        g = client.post("/api/v1/care/risk-assess", json={"tool": tid, "patient_data": {"mood": "low"},
                                                          "clinical_context": "W1733CTX"})
        assert g.status_code == 409 and isinstance(g.json()["detail"], str), (tid, g.status_code, g.text[:300])
        d = g.json()["detail"]
        assert f"Its own form is POST {cat[tid]['door']}" in d and "composes nothing" in d, (tid, d)
        if tid == "safeguarding":
            assert "who the concern is about and the jurisdiction" in d and "999" in d, d
    assert calls == [], ("an entry that is not a score was composed at the risk door", calls)

    #  (c) the handover's own text says no professional reviewed it, whoever composed it
    h = client.post("/api/v1/care/handover", json={"patient_summary": "w1733 made-up 84F",
                                                   "current_situation": "w1733 made-up: settled overnight"})
    assert h.status_code == 200 and calls == ["care_handover"], (h.status_code, calls)
    assert CANARY in h.json()["handover"] and h.json()["handover"].rstrip().endswith(tail), h.json()["handover"][-300:]
    monkeypatch.undo()
    f = client.post("/api/v1/care/handover", json={"patient_summary": "w1733 made-up 84F",
                                                   "current_situation": "w1733 made-up: settled overnight"}).json()
    assert f["ai_provenance"]["served_by"] != "ollama:w1733-stand-in" and f["handover"].rstrip().endswith(tail), (
        f["handover"][-300:])

    #  (d) the 47 boundary cases, by the spine's own checker
    from integration_tests.test_mvp_spine import test_care_the_early_warning_score_matches_its_chart_at_every_boundary
    test_care_the_early_warning_score_matches_its_chart_at_every_boundary()
