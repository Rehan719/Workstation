"""Capture ProjectsHub.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1044_capture.py TREE OUT).

The Projects hub lists projects, creates one, runs its stage as a stream, and proposes its advance. What each is
answered (the heartbeat stopped, as the suite does; no model installed):
  ask            the made-up project the page creates, on the subject and area the form opens on
  empty          GET  /api/v1/projects/                        the list on a fresh store
  created        POST /api/v1/projects/                        the route's answer
  refused        POST /api/v1/projects/                        a request with no title: the route's field check
  stream         POST /api/v1/projects/{id}/run                the stream's text, as it came
  ran            GET  /api/v1/projects/{id}                    the project read again after the run
  proposed       POST /api/v1/projects/{id}/propose-advance    the proposal
  again          POST /api/v1/projects/{id}/propose-advance    a second proposal for the same step: the refusal
  waiting        GET  /api/v1/projects/{id}                    the project read again after the proposal
  listed         GET  /api/v1/projects/                        the list after them
  list_failed    GET  /api/v1/projects/                        the route's own 500 when its read fails inside
Each answer is kept as {status, body}; the stream as {status, text}. Nothing is deleted. Made up for this capture;
no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1044cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
import agentic_core.projects.api as PA               # noqa: E402


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


#  what the form sends when opened with no address and no preference: the first canonical realm, the 'product' area,
#  and no taxonomy_realm (the API keeps its own default)
ASK = {"title": "W1044 made up: a reading-list planner",
       "description": "W1044 made up: plans a term's reading from the books a class already owns",
       "realm": "enterprise", "domain": "product"}
out = {"ask": ASK}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    out["empty"] = kept(c.get("/api/v1/projects/"))
    out["created"] = kept(c.post("/api/v1/projects/", json=ASK))
    out["refused"] = kept(c.post("/api/v1/projects/", json={k: v for k, v in ASK.items() if k != "title"}))
    pid = out["created"]["body"]["id"]
    r = c.post(f"/api/v1/projects/{pid}/run")
    out["stream"] = {"status": r.status_code, "text": r.text}
    out["ran"] = kept(c.get(f"/api/v1/projects/{pid}"))
    out["proposed"] = kept(c.post(f"/api/v1/projects/{pid}/propose-advance"))
    out["again"] = kept(c.post(f"/api/v1/projects/{pid}/propose-advance"))
    out["waiting"] = kept(c.get(f"/api/v1/projects/{pid}"))
    out["listed"] = kept(c.get("/api/v1/projects/"))

    real = PA._all_projects

    def _fails_inside():
        raise RuntimeError("W1044 capture: the list's read made to fail inside the route")
    PA._all_projects = _fails_inside
    try:
        out["list_failed"] = kept(c.get("/api/v1/projects/"))
    finally:
        PA._all_projects = real

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("empty", out["empty"]["status"], out["empty"]["body"])
cb = out["created"]["body"]
print("created", out["created"]["status"], {k: cb.get(k) for k in ("id", "realm", "domain", "stage", "status", "waiting_on_person")})
print("refused", out["refused"]["status"], json.dumps(out["refused"]["body"])[:200])
print("stream", out["stream"]["status"], len(out["stream"]["text"]), "chars;", out["stream"]["text"][:160].replace("\n", "|"))
print("  last frame:", out["stream"]["text"].strip().splitlines()[-1][:400])
rb = out["ran"]["body"]
print("ran", out["ran"]["status"], rb.get("status"), [{k: o.get(k) for k in ("stage", "served_by", "is_external")} for o in rb.get("outputs", [])])
print("proposed", out["proposed"]["status"], json.dumps(out["proposed"]["body"])[:200])
print("again", out["again"]["status"], json.dumps(out["again"]["body"])[:300])
print("waiting", out["waiting"]["status"], json.dumps(out["waiting"]["body"].get("waiting_on_person"))[:300])
print("listed", out["listed"]["status"], len(out["listed"]["body"]))
print("list_failed", out["list_failed"]["status"], json.dumps(out["list_failed"]["body"])[:300])
