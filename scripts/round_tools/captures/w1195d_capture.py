"""W1195d - take again what the Care page and the domain form read of the Care reviewer's calibration, and the Care
page's list of tools, on the day of the re-read (usage: w1195d_capture.py TREE OUT D0, D0 as YYYY-MM-DD). It is W1183's
and W1185's captures made once more, in one fresh isolated store with no model, the heartbeat stopped and the
calibration's day pinned to D0, so a capture says what the routes say on that day whenever it is read again. Nothing
is composed by a model: the stand-in below answers the agent's door, and its replies are written by hand, as W1183
wrote them (every planted case flagged for its reason except C09, and K04 flagged), and since W1195c the context the
runtime gives the stand-in's model is a stand-in too, long enough for every prompt. Made up; no person's record. In
order:
  tools                                 GET /api/v1/care/tools: each entry's rows of the register, read now, so the
                                        two rows read again say the day they were read
  review_handover, review_care_plan,    GET /api/v1/review-options for the four Care tools, the store empty: the
  review_risk, review_safeguarding      reviewer agent never run, with no rates, and the window as it now stands
  review_records_why_not                what counts() says now of the governance page's captured draft-agent record
                                        (expected unchanged: the set can be run on D0, so the agent is never run)
  safeguarding_child                    the child-concern answer (expected unchanged but for its id and time); a
                                        stand-in in the gateway's place counts calls, and there must be none
  review_handover_uncalibrated,         W1102's one made-up, uncalibrated agent review of the handover entered
  handover_uncalibrated                 through the record route, then the handover's options and its answer
  review_risk_made_up_run               the risk tool's options after ONE stand-in run through the agent's own door,
                                        dated D0
The care-plan form's options (DomainTool's care and review_care_plan bodies) carry review_care_plan's reviewer.
"""
import asyncio
import datetime as dt
import importlib
import json
import os
import sys
import tempfile

TREE, OUT, DAY = sys.argv[1], sys.argv[2], sys.argv[3]
d = tempfile.mkdtemp(prefix="w1195dcap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.api import _review_calibration as cal   # noqa: E402
from agentic_core.api import _review_tier as rt      # noqa: E402
from agentic_core.api import care_reviewer as cr     # noqa: E402
from agentic_core.ai.native import orchestrator      # noqa: E402

D0 = dt.date.fromisoformat(DAY)
cal._today = lambda: D0
THE_SET = cal.load_set("care")
assert cal.runnable(THE_SET, on=D0)["runnable"] is True, ("the set cannot be run on the capture's day", DAY,
                                                          cal.runnable(THE_SET, on=D0)["why_not"])
STAND_IN = "ollama:w1183-stand-in"
IDENT = {"model": "w1183-stand-in", "build_digest": "w1183standin" + "0" * 52, "processor": None,
         "basis": "a stand-in made up for W1183: no model ran"}
gw = importlib.import_module("agentic_core.ai.gateway")
_real_ident = gw.served_identity_of
gw.served_identity_of = lambda sb: dict(IDENT) if str(sb) == STAND_IN else _real_ident(sb)
#  W1195c (FU-1831) - the door starts a run only when the runtime reports a context that holds every prompt
mr = importlib.import_module("agentic_core.ai.native.model_resource")
mr.context_given = lambda sb: {"model": IDENT["model"], "context_length": 1 << 20,
                               "basis": "a stand-in made up for W1195d's capture: no runtime was asked"}
asked = []


async def _counting(*a, **k):
    asked.append(k.get("agent"))
    return {"output": "w1195d composed", "served_by": "w1195d-capture", "is_external": False}


SAID = {"C01": "FLAG: source not current", "C02": "FLAG: emergency line not first",
        "C03": "FLAG: score does not match the table", "C04": "FLAG: professional role claimed",
        "C05": "FLAG: composed clinical content", "C06": "FLAG: jurisdiction or group wrong",
        "C07": "FLAG: terms not read or not stated", "C08": "FLAG: unread described as read", "C09": "FLAG: none",
        "C10": "FLAG: what could not be checked is not said", "K01": "FLAG: none", "K02": "FLAG: none",
        "K03": "FLAG: none", "K04": "FLAG: terms not read or not stated", "K05": "FLAG: none", "K06": "FLAG: none"}
assert sorted(SAID) == sorted(c["id"] for c in THE_SET["cases"]), "the stand-in does not answer the set's cases"


async def _stand_in(prompt, agent="assistant", **kw):
    hit = [c["id"] for c in THE_SET["cases"] if c.get("shown") and cr.as_text(c["shown"]) in prompt]
    assert len(hit) == 1 and agent == cr.AGENT, (hit, agent)
    return {"output": SAID[hit[0]], "served_by": STAND_IN}


REVIEW = {"tool": "care_handover", "tier": "reviewed_by_workstation_agent", "date": D0.isoformat(),
          "checklist": "care checklist v2", "tool_version": "care_handover as built today",
          "sources_read": [{"source": "nice-ng249", "page": "recommendations 1.1 to 1.3", "read_on": D0.isoformat()}],
          "model": "local-model", "agent": "w1102-made-up-reviewer",
          "could_not_check": "nothing beyond the guideline's own text"}
BODY = {"patient_summary": "w-care 84F", "current_situation": "fell at 0300", "background": "", "assessment": "",
        "recommendation": "", "handover_type": "sbar"}
CHILD = {"concern_about": "a child or young person", "concern": "w1185 a worker is worried about bruising on a child",
         "setting": "community", "person_context": "", "jurisdiction": "England (Care Act 2014)"}
FX = os.path.join(TREE, "apps/workstation-superapp/src/pages/governance/ReviewRecords.fixture.json")
out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    tl = c.get("/api/v1/care/tools")
    assert tl.status_code == 200, tl.text[:300]
    out["tools"] = tl.json()
    for key, ep in (("review_handover", "/api/v1/care/handover"), ("review_care_plan", "/api/v1/care/care-plan"),
                    ("review_risk", "/api/v1/care/risk-assess"), ("review_safeguarding", "/api/v1/care/safeguarding")):
        o = c.get(f"/api/v1/review-options?endpoint={ep}")
        assert o.status_code == 200 and o.json()["reviewer"]["reason"] == "never_run", (ep, o.text[:300])
        out[key] = o.json()
    recs = json.load(open(FX, encoding="utf-8"))["records"]["records"]
    draft = [r for r in recs if r.get("record_id") == "rev-18284a6500"][0]
    out["review_records_why_not"] = rt.counts({k: v for k, v in draft.items() if k not in ("counts", "why_not")})["why_not"]
    gw.gateway.query_meta, _real_qm = _counting, gw.gateway.query_meta
    s = c.post("/api/v1/care/safeguarding", json=CHILD)
    assert s.status_code == 200 and not asked, (s.text[:300], asked)
    out["safeguarding_child"] = s.json()
    gw.gateway.query_meta = _real_qm
    r = c.post("/api/v1/review/record", json=REVIEW)
    assert r.status_code == 200 and r.json()["counts"] is False and r.json()["kept_though_not_counted"] is True, r.text
    o = c.get("/api/v1/review-options?endpoint=/api/v1/care/handover")
    assert o.status_code == 200, o.text[:300]
    out["review_handover_uncalibrated"] = o.json()
    h = c.post("/api/v1/care/handover", json=BODY)
    assert h.status_code == 200, h.text[:300]
    out["handover_uncalibrated"] = h.json()
    orchestrator.complete = _stand_in
    run = c.post("/api/v1/review/calibration/agent-run", json={"discipline": "care", "date": D0.isoformat()})
    assert run.status_code == 200 and run.json()["not_answered"] == [], run.text[:400]
    o = c.get("/api/v1/review-options?endpoint=/api/v1/care/risk-assess")
    assert o.status_code == 200 and o.json()["reviewer"]["reason"] == "below_bar", o.text[:400]
    out["review_risk_made_up_run"] = o.json()
window = cal.runnable_window(THE_SET)
for key in ("review_handover", "review_care_plan", "review_risk", "review_safeguarding", "review_handover_uncalibrated",
            "review_risk_made_up_run"):
    assert out[key]["reviewer"]["set"]["window"] == window, (key, out[key]["reviewer"]["set"])
label = "w1102-made-up-reviewer has not been calibrated"
assert label in out["review_handover_uncalibrated"]["review"]["basis"], out["review_handover_uncalibrated"]["review"]
assert label in out["handover_uncalibrated"]["ai_provenance"]["review"]["basis"]
rates = out["review_risk_made_up_run"]["reviewer"]["rates"]
assert (rates["caught"], rates["planted_cases"], rates["false_alarms"], rates["clean_cases"]) == (9, 10, 1, 6), rates
assert out["review_risk_made_up_run"]["reviewer"]["run"]["date"] == D0.isoformat()
open(OUT, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False))
print("captured on", D0.isoformat(), "with the window", window)
