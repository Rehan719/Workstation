"""Capture ProjectsHub.waiting.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976f_projects_capture.py TREE OUT).

W1976f (F06, part 6): a project that waits on a person (W867). A made-up project is created, its concept stage run (the native engine composes it; only its length
is kept here) and its advance proposed
(a proposal only a person decides), and the list and the project are read as the hub reads them: the project says it
waits on a person, in the list too. Then a second made-up project is created with no proposal, a made-up unreadable record is
written into this capture's own proposal store, as the guard does, and the list and the second project are read: the state is said as not known, never as nothing waiting.
No model installed; sign-in off (the install's defaults; no switch is given a value)."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976fprj_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.projects import api as pa          # noqa: E402


def kept(r, ask=None):
    try:
        body = r.json()
    except ValueError:
        body = None
    return ({"request": ask} if ask is not None else {}) | {"status": r.status_code, "body": body}


out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    ask = {"title": "W1976f a made-up project that waits", "description": "A made-up project whose advance a person decides."}
    out["created"] = kept(c.post("/api/v1/projects/", json=ask), ask)
    pid = out["created"]["body"]["id"]
    r = c.post(f"/api/v1/projects/{pid}/run")
    out["ran"] = {"status": r.status_code, "chars": len(r.text)}
    out["proposed"] = kept(c.post(f"/api/v1/projects/{pid}/propose-advance"))
    out["listed_waiting"] = kept(c.get("/api/v1/projects/"))
    out["project_waiting"] = kept(c.get(f"/api/v1/projects/{pid}"))
    ask2 = {"title": "W1976f a second made-up project", "description": "A made-up project with no proposal of its own."}
    out["created_second"] = kept(c.post("/api/v1/projects/", json=ask2), ask2)
    pid2 = out["created_second"]["body"]["id"]
    pathlib_dir = pa._PROPOSALS_DIR
    os.makedirs(pathlib_dir, exist_ok=True)
    with open(os.path.join(pathlib_dir, "w1976f-made-up-unreadable.json"), "w", encoding="utf-8") as f:
        f.write("{not json")
    out["listed_unread"] = kept(c.get("/api/v1/projects/"))
    out["project_unread"] = kept(c.get(f"/api/v1/projects/{pid2}"))

assert out["project_waiting"]["body"]["waiting_on_person"]["waiting"] is True, out["project_waiting"]
assert out["project_unread"]["body"]["waiting_on_person"]["waiting"] is None, out["project_unread"]
assert [p["waiting_on_person"]["waiting"] for p in out["listed_waiting"]["body"]] == [True], out["listed_waiting"]
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("unread:", json.dumps(out["project_unread"]["body"]["waiting_on_person"])[:300])
