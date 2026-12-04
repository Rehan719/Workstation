"""Capture VBSSystemsPanel.fixture.json from the app's own routes, on a fresh isolated store (usage:
w983_capture.py TREE OUT).

What the VBS panel reads and does, and what it is answered:
  systems, document_control, backbone   GET /api/v1/vbs/systems, /qms/document-control, /backbone/health
  defects_empty                         GET /api/v1/vbs/qms/defects before any gate
  gate_failed                           POST /api/v1/vbs/qms/gate with a failing what-if (it opens a defect)
  defects_open                          the defects after it and after one more planted under a label no live
                                        surface uses (made up for this capture, opened by the QMS itself)
  refused_live_label                    POST close-source-retired on the what-if's defect with no route named:
                                        its label is live, so the route refuses (status and body)
  closed_retired                        POST close-source-retired on the planted defect, with a reason
  not_reproducible                      POST not-reproducible on the what-if's defect, with what was tried
  defects_after                         the defects after both
  refused_unknown                       a disposal of a defect that does not exist (status and body)
Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w983cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.api import vbs_systems as VS       # noqa: E402

REASON = "w983 the surface that opened this was retired, for the capture"
out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    def ok(r, code=200):
        assert r.status_code == code, (r.request.method, r.request.url, r.status_code, r.text[:300])
        return r.json()

    out["systems"] = ok(c.get("/api/v1/vbs/systems"))
    out["document_control"] = ok(c.get("/api/v1/vbs/qms/document-control"))
    out["backbone"] = ok(c.get("/api/v1/vbs/backbone/health"))
    out["defects_empty"] = ok(c.get("/api/v1/vbs/qms/defects"))
    out["gate_failed"] = ok(c.post("/api/v1/vbs/qms/gate", json={"coverage": 0.5, "stubs_found": True}))
    #  a defect under a label no live surface uses, opened by the QMS itself (a what-if, kept out of the rate)
    c.portal.call(VS.qms.run_quality_gates, {"coverage": 0.1, "stubs_found": True}, "w983-retired-door", None, None, False)
    out["defects_open"] = ok(c.get("/api/v1/vbs/qms/defects"))
    rows = out["defects_open"]["defects"]
    live = next(x for x in rows if x["label_live"] is not False)
    gone = next(x for x in rows if x["label_live"] is False)
    r = c.post(f"/api/v1/vbs/qms/defects/{live['id']}/close-source-retired", json={"reason": REASON})
    out["refused_live_label"] = {"status": r.status_code, "body": r.json()}
    assert r.status_code >= 400, r.text[:300]
    out["closed_retired"] = ok(c.post(f"/api/v1/vbs/qms/defects/{gone['id']}/close-source-retired",
                                      json={"reason": REASON}))
    out["not_reproducible"] = ok(c.post(f"/api/v1/vbs/qms/defects/{live['id']}/not-reproducible",
                                        json={"tried": REASON}))
    out["defects_after"] = ok(c.get("/api/v1/vbs/qms/defects"))
    r = c.post("/api/v1/vbs/qms/defects/w983-no-such-defect/not-reproducible", json={"tried": REASON})
    out["refused_unknown"] = {"status": r.status_code, "body": r.json()}
    assert r.status_code == 404, r.text[:300]

after = {x["id"]: x for x in out["defects_after"]["defects"]}
assert after[gone["id"]]["status"] != "open" and after[live["id"]]["status"] != "open", after
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured {len(rows)} defects ({gone['label']} not live, {live['label']} live), the live one refused "
      f"({out['refused_live_label']['status']}), both taken out of the loop; {os.path.getsize(OUT)} bytes")
