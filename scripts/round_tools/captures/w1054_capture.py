"""Capture Downloads.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1054_capture.py TREE OUT).

The cockpit lists an entity's deliverables and the Projects hub a project's saved outputs; each row's button fetches
that record's file. What each route answered (the heartbeat stopped, as the suite does; no model installed):
  export_refused    GET /api/v1/deliverables/{id}/export?format=md, for the deliverable
                    VSBCockpit.deliverables.fixture.json lists, asked of a store that does not hold it
  exported          the same export, of a deliverable produced here from that fixture's own entity and brief
  download_refused  GET {download_url}, for the output ProjectsHub.fixture.json's project holds, asked of a store
                    that does not hold it
  downloaded        the same download, of an output saved here by a run of that fixture's own project
Each refusal is kept as {url, status, body}; each file as {url, status, content_disposition, content_type, text}.
Nothing is deleted. Made up for the captures this reuses; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1054cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

PAGES = os.path.join(TREE, "apps/workstation-superapp/src/pages")
cockpit = json.load(open(os.path.join(PAGES, "enterprise/VSBCockpit.deliverables.fixture.json"), encoding="utf-8"))
hub = json.load(open(os.path.join(PAGES, "projects/ProjectsHub.fixture.json"), encoding="utf-8"))
listed = cockpit["after"]["body"]["deliverables"][0]
saved = hub["ran"]["body"]["outputs"][0]


def refusal(url, r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"url": url, "status": r.status_code, "body": body}


def file_of(url, r):
    assert r.status_code == 200, (url, r.status_code, r.text[:300])
    return {"url": url, "status": r.status_code, "content_disposition": r.headers.get("content-disposition"),
            "content_type": r.headers.get("content-type"), "text": r.text}


out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    #  the rows as the two fixtures list them, asked of a store that holds neither record
    u = f"/api/v1/deliverables/{listed['id']}/export?format=md"
    out["export_refused"] = refusal(u, c.get(u))
    u = saved["download_url"]
    out["download_refused"] = refusal(u, c.get(u))

    #  the same two asked of records made here as the fixtures made theirs
    r = c.post("/api/v1/genesis/establish", json={"problem": "W1050 made up: a seed exchange kept by a village hall",
                                                  "ship_output": False, "name": "W1050 Seed Exchange"})
    assert r.status_code == 200, (r.status_code, r.text[:300])
    ask = dict(cockpit["ask"], vsb_id=r.json()["vsb_id"])
    p = c.post("/api/v1/deliverables/produce", json=ask)
    assert p.status_code == 200, (p.status_code, p.text[:300])
    assert p.json()["title"] == listed["title"], ("not the title the fixture lists", p.json()["title"], listed["title"])
    u = f"/api/v1/deliverables/{p.json()['id']}/export?format=md"
    out["exported"] = file_of(u, c.get(u))

    pr = c.post("/api/v1/projects/", json=hub["ask"])
    assert pr.status_code == 201, (pr.status_code, pr.text[:300])
    pid = pr.json()["id"]
    run = c.post(f"/api/v1/projects/{pid}/run")
    assert run.status_code == 200, (run.status_code, run.text[:300])
    outs = c.get(f"/api/v1/projects/{pid}").json()["outputs"]
    assert len(outs) == 1, outs
    u = outs[0]["download_url"]
    out["downloaded"] = file_of(u, c.get(u))

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
for k, v in out.items():
    print(k, v["status"], v["url"], "|", json.dumps(v.get("body"))[:160] if "body" in v else
          (v["content_disposition"], v["content_type"], len(v["text"]), v["text"][:80].replace("\n", " / ")))
