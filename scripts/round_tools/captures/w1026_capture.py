"""Capture what the Employment application studio reads and is answered (usage: w1026_capture.py TREE OUT).

On a fresh isolated store with no model installed, the heartbeat stopped as the suite does: one made-up CV put in the
'cv_history' slot, the uploads list, /career/generate's answer for a CV, /career/job-search's answer, a listing used as
the target job ad and the list after it, and the refusals the routes give: generate with no output type (400), a
listing with neither a title nor a description (422), and the removal of a file the list no longer holds (404). Every text is made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1026cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

CV = (b"W1026 made up. A delivery coordinator for a cooperative of village bakeries: two vans, one booking line, "
      b"orders closing at four in the afternoon.")
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    up = c.post("/api/v1/ingest/", files={"file": ("w1026-made-up-cv.txt", CV, "text/plain")}, data={"category": "cv_history"})
    assert up.status_code == 200, up.text[:300]
    fid = up.json()["file_id"]
    out = {"uploads": c.get("/api/v1/ingest/list").json()}
    g = c.post("/api/v1/career/generate", json={"file_ids": [fid], "company_website": "", "linkedin_url": "",
                                                "instructions": "W1026 made up: a delivery coordinator role",
                                                "output_types": ["cv"]})
    assert g.status_code == 200, g.text[:300]
    out["generate"] = g.json()
    js = c.post("/api/v1/career/job-search", json={"file_ids": [fid], "instructions": "", "query": "W1026 made up: delivery coordinator", "limit": 12})
    assert js.status_code == 200, js.text[:300]
    out["job_search"] = js.json()
    #  a model's reply, MADE UP for this capture and run through the route: one listing whole, one that leaves out
    #  its employer and its location
    from agentic_core.ai.gateway import gateway as _gw
    _lines = "\n".join(json.dumps(x) for x in [
        {"title": "W1026 made up: delivery coordinator", "company": "W1026 made up: a bakery cooperative",
         "location": "W1026 made up: a market town", "salary_estimate": "", "tags": ["logistics"],
         "description": "W1026 made up: plans the two vans."},
        {"title": "W1026 made up: booking line lead", "tags": ["scheduling"],
         "description": "W1026 made up: runs the one booking line."}])

    _said = {"output": _lines}

    async def _reply(prompt, **_kw):
        return {"output": _said["output"], "served_by": "ollama:w1026-made-up", "is_external": False}
    _real = _gw.query_meta
    _gw.query_meta = _reply
    try:
        jm = c.post("/api/v1/career/job-search", json={"file_ids": [fid], "instructions": "",
                                                      "query": "W1026 made up: delivery coordinator", "limit": 12})
        #  and a reply in prose, with no line in a listing's shape
        _said["output"] = "W1026 made up: a reply in prose, with no listing in it."
        jp = c.post("/api/v1/career/job-search", json={"file_ids": [fid], "instructions": "",
                                                      "query": "W1026 made up: delivery coordinator", "limit": 12})
    finally:
        _gw.query_meta = _real
    assert jm.status_code == 200, jm.text[:300]
    assert jp.status_code == 200, jp.text[:300]
    out["job_search_model"] = jm.json()
    out["job_search_prose"] = jp.json()
    use = c.post("/api/v1/career/job-search/use", json={"title": "W1026 made up: delivery coordinator", "company": "",
                                                         "location": "", "listing_id": "w1026-made-up", "description": "W1026 made up.",
                                                         "salary_estimate": None})
    assert use.status_code == 200, use.text[:300]
    out["use"] = use.json()
    out["uploads_after_use"] = c.get("/api/v1/ingest/list").json()
    r1 = c.post("/api/v1/career/generate", json={"file_ids": [fid], "output_types": []})
    r2 = c.post("/api/v1/career/job-search/use", json={"title": "", "description": ""})
    r3 = c.delete("/api/v1/ingest/w1026-made-up-none")
    out["generate_refused"] = {"status": r1.status_code, "body": r1.json()}
    out["use_refused"] = {"status": r2.status_code, "body": r2.json()}
    out["delete_refused"] = {"status": r3.status_code, "body": r3.json()}
    out["review_options"] = {ep: c.get("/api/v1/review-options", params={"endpoint": ep}).json()
                             for ep in ("/api/v1/career/uploads/auto", "/api/v1/career/generate", "/api/v1/career/job-search")}
json.dump(out, open(OUT, "w", encoding="utf-8"), indent=2, sort_keys=True)
print("uploads", len(out["uploads"]), "generate keys", sorted(out["generate"]), "results", len(out["generate"].get("results") or []))
for k in ("job_search", "job_search_model", "job_search_prose"):
    j = out[k]
    print(k, "total", j.get("total"), "served_by", (j.get("ai_provenance") or {}).get("served_by"),
          "results", [(r.get("title"), r.get("company"), r.get("location")) for r in j.get("results") or []],
          "none_basis", j.get("none_basis"))
print("refusals", r1.status_code, r2.status_code, r3.status_code)
