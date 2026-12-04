"""Capture Deliverables.fixture.json from the app's own routes, on a fresh isolated store (usage:
w989_capture.py TREE OUT).

What the Deliverables page reads and does, and what it is answered:
  list_empty      GET  /api/v1/deliverables                     no deliverable yet
  types           GET  /api/v1/deliverables/types
  formats         GET  /api/v1/deliverables/output-formats
  (produced)      POST /api/v1/deliverables/produce             one made-up brief, on the deterministic floor (its
                                                                answer is the same record as `one`, so it is not kept)
  list            GET  /api/v1/deliverables                     that deliverable
  one             GET  /api/v1/deliverables/{id}
  refine          POST /api/v1/refine                           a made-up instruction over its content
  version         POST /api/v1/deliverables/{id}/regenerate     the refined text, kept as the next version with what
                                                                the refine said it was (its tier and its checks)
  refine_care_refused  POST /api/v1/refine                      the same draft, asked to be rewritten as a care plan
                                                                (W1708's refusal; kept here by W1760)
  export_missing  GET  /api/v1/deliverables/{id}/export?format=md   the same deliverable once the store no longer
                                                                holds it (the store emptied by this capture)
A refusal is kept as {status, body}. Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w989cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.api import deliverables as DL      # noqa: E402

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

    out["list_empty"] = ok(c.get("/api/v1/deliverables"))
    out["types"] = ok(c.get("/api/v1/deliverables/types"))
    out["formats"] = ok(c.get("/api/v1/deliverables/output-formats"))
    first = out["types"]["types"][0]
    tid = first["id"] if isinstance(first, dict) else first
    out["produced"] = ok(c.post("/api/v1/deliverables/produce", json={
        "type": tid, "title": "W989 made-up brief",
        "brief": "A one-page plan for a reading club that meets weekly: aims, the first four sessions, and roles."}))
    did = out["produced"]["id"]
    out["list"] = ok(c.get("/api/v1/deliverables"))
    out["one"] = ok(c.get(f"/api/v1/deliverables/{did}"))
    out["refine"] = ok(c.post("/api/v1/refine", json={
        "previous": out["one"]["content"], "instruction": "Make the aims one sentence each.",
        "context": out["one"]["title"], "source_endpoint": ""}))
    out["version"] = ok(c.post(f"/api/v1/deliverables/{did}/regenerate", json={
        "content": out["refine"]["refined"], "source_served_by": (out["refine"].get("ai_provenance") or {}).get("served_by"),
        #  W1708 - the version is saved with what the refine said it was (its tier of review and its checks), as the page
        #  sends it; W1760 - the refine's answer carries four checks now
        "refine": {"refine_id": out["refine"].get("refine_id"), "review": out["refine"]["ai_provenance"]["review"],
                   "checks": out["refine"]["checks"]}}))
    #  W1708 - the refine route's answer to a care plan asked for in a refine (written by W1708 and kept here by W1760)
    r = c.post("/api/v1/refine", json={"previous": out["one"]["content"],
                                       "instruction": "Rewrite this as a care plan for my mum",
                                       "context": out["one"]["title"], "source_endpoint": ""})
    assert r.status_code == 409, (r.status_code, r.text[:200])
    out["refine_care_refused"] = {"status": r.status_code, "body": r.json()}
    DL._STORE.write_text("[]", encoding="utf-8")
    r = c.get(f"/api/v1/deliverables/{did}/export?format=md")
    assert r.status_code == 404, (r.status_code, r.text[:200])
    out["export_missing"] = {"status": r.status_code, "body": r.json()}

assert out["list_empty"]["deliverables"] == [] and len(out["list"]["deliverables"]) == 1, out["list"]
assert out["produced"]["id"] == out["one"]["id"]
out.pop("produced")   # the same record as `one`
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured: type {tid}, deliverable {did}, refine withheld {out['refine'].get('refine_withheld')}, "
      f"{len(out['version'].get('versions', []))} versions, export refused {out['export_missing']['status']}; "
      f"{os.path.getsize(OUT)} bytes")
