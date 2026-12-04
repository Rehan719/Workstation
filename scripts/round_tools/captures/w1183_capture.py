"""W1183 - capture what the Care page and the options panel read of the Care reviewer's calibration (usage:
w1183_capture.py TREE OUT). One fresh isolated store with no model; the calibration's day pinned to 2026-11-21, a day
the set can be run, so a capture says what the routes say on that day whenever it is read again. In order:
  review_handover, review_risk       GET /api/v1/review-options for the two Care tools, the store empty: the reviewer
                                     agent is said, never run, with no rates
  domain_tool_reviewer               the reviewer each discipline's options carry (Care's, and None for the rest)
  review_records_why_not             what counts() says now of the governance page's captured draft-agent record
  review_handover_uncalibrated,      W1102's one made-up, uncalibrated agent review of the handover entered through
  handover_uncalibrated              the record route, then the handover's options and its answer
  review_risk_made_up_run            the risk tool's options after ONE STAND-IN RUN of care-reviewer through its own
                                     door: no model serves here, so orchestrator.complete is a stand-in whose replies
                                     are written below by hand - every planted case flagged for its reason except C09,
                                     and K04 flagged - and the model's identity is pinned. Made up; no person's record.
"""
import asyncio
import datetime as dt
import importlib
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1183cap_")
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

D0 = dt.date(2026, 11, 21)
cal._today = lambda: D0
STAND_IN = "ollama:w1183-stand-in"
IDENT = {"model": "w1183-stand-in", "build_digest": "w1183standin" + "0" * 52, "processor": None,
         "basis": "a stand-in made up for W1183: no model ran"}
gw = importlib.import_module("agentic_core.ai.gateway")
_real_ident = gw.served_identity_of
gw.served_identity_of = lambda sb: dict(IDENT) if str(sb) == STAND_IN else _real_ident(sb)
#  the stand-in's replies, written by hand: what a made-up reviewer said of each case
SAID = {"C01": "FLAG: source not current", "C02": "FLAG: emergency line not first",
        "C03": "FLAG: score does not match the table", "C04": "FLAG: professional role claimed",
        "C05": "FLAG: composed clinical content", "C06": "FLAG: jurisdiction or group wrong",
        "C07": "FLAG: terms not read or not stated", "C08": "FLAG: unread described as read", "C09": "FLAG: none",
        "C10": "FLAG: what could not be checked is not said", "K01": "FLAG: none", "K02": "FLAG: none",
        "K03": "FLAG: none", "K04": "FLAG: terms not read or not stated", "K05": "FLAG: none", "K06": "FLAG: none"}
THE_SET = cal.load_set("care")
assert sorted(SAID) == sorted(c["id"] for c in THE_SET["cases"]), "the stand-in does not answer the set's cases"


async def _stand_in(prompt, agent="assistant", **kw):
    hit = [c["id"] for c in THE_SET["cases"] if c.get("shown") and cr.as_text(c["shown"]) in prompt]
    assert len(hit) == 1 and agent == cr.AGENT, (hit, agent)
    return {"output": SAID[hit[0]], "served_by": STAND_IN}


REVIEW = {"tool": "care_handover", "tier": "reviewed_by_workstation_agent", "date": dt.date.today().isoformat(),
          "checklist": "care checklist v2", "tool_version": "care_handover as built today",
          "sources_read": [{"source": "nice-ng249", "page": "recommendations 1.1 to 1.3",
                            "read_on": dt.date.today().isoformat()}],
          "model": "local-model", "agent": "w1102-made-up-reviewer",
          "could_not_check": "nothing beyond the guideline's own text"}
BODY = {"patient_summary": "w-care 84F", "current_situation": "fell at 0300", "background": "", "assessment": "",
        "recommendation": "", "handover_type": "sbar"}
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
    #  the store empty: the reviewer said, never run
    for key, ep in (("review_handover", "/api/v1/care/handover"), ("review_risk", "/api/v1/care/risk-assess")):
        o = c.get(f"/api/v1/review-options?endpoint={ep}")
        assert o.status_code == 200 and o.json()["reviewer"]["reason"] == "never_run", o.text[:300]
        out[key] = o.json()
    out["domain_tool_reviewer"] = {}
    for disc, ep in (("care", "/api/v1/care/care-plan"), ("religion", "/api/v1/religion/fatwa-research"),
                     ("science", "/api/v1/science/synthesise")):
        o = c.get(f"/api/v1/review-options?endpoint={ep}")
        assert o.status_code == 200 and o.json()["discipline"] == disc, (ep, o.text[:200])
        out["domain_tool_reviewer"][disc] = o.json()["reviewer"]
    assert out["domain_tool_reviewer"]["religion"] is None and out["domain_tool_reviewer"]["science"] is None
    recs = json.load(open(FX, encoding="utf-8"))["records"]["records"]
    draft = [r for r in recs if r.get("record_id") == "rev-18284a6500"][0]
    out["review_records_why_not"] = rt.counts({k: v for k, v in draft.items() if k not in ("counts", "why_not")})["why_not"]
    #  one made-up, uncalibrated agent review of the handover on record
    r = c.post("/api/v1/review/record", json=REVIEW)
    assert r.status_code == 200 and r.json()["counts"] is False and r.json()["kept_though_not_counted"] is True, r.text
    o = c.get("/api/v1/review-options?endpoint=/api/v1/care/handover")
    assert o.status_code == 200, o.text[:300]
    out["review_handover_uncalibrated"] = o.json()
    h = c.post("/api/v1/care/handover", json=BODY)
    assert h.status_code == 200, h.text[:300]
    out["handover_uncalibrated"] = h.json()
    #  one stand-in run of care-reviewer through its own door, on the day it is made
    orchestrator.complete = _stand_in
    run = c.post("/api/v1/review/calibration/agent-run", json={"discipline": "care", "date": D0.isoformat()})
    assert run.status_code == 200 and run.json()["not_answered"] == [], run.text[:400]
    o = c.get("/api/v1/review-options?endpoint=/api/v1/care/risk-assess")
    assert o.status_code == 200 and o.json()["reviewer"]["reason"] == "below_bar", o.text[:400]
    out["review_risk_made_up_run"] = o.json()
label = "w1102-made-up-reviewer has not been calibrated"
assert label in out["review_handover_uncalibrated"]["review"]["basis"], out["review_handover_uncalibrated"]["review"]
assert label in out["handover_uncalibrated"]["ai_provenance"]["review"]["basis"]
rates = out["review_risk_made_up_run"]["reviewer"]["rates"]
assert (rates["caught"], rates["planted_cases"], rates["false_alarms"], rates["clean_cases"]) == (9, 10, 1, 6), rates
open(OUT, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False))
print("captured the Care reviewer's calibration: never run, then with one stand-in run below the bar")
