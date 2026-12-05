"""Capture Login.fixture.json from the app's own routes, on a fresh isolated store with sign-in off, as shipped (usage:
w1005_capture.py TREE OUT).

The sign-in page says whether sign-in is on, offers the sign-in form, offers self-serve signup only when the Owner
turned it on, and offers an administrator the form that adds a user. What it reads when it opens, and what its
three forms are answered (the heartbeat stopped, as the suite does):
  me            GET  /api/v1/auth/me              who the session is
  config        GET  /api/v1/auth/config          whether self-serve signup is on
  bad_signin    POST /api/v1/auth/token           a made-up name and a wrong password, kept as {status, body}
  too_many      POST /api/v1/auth/token           the same, past the attempt limit (W865), kept as {status, body, retry_after}
  signup        POST /api/v1/auth/signup          a made-up account while signup is off, kept as {status, body}
  register      POST /api/v1/auth/register        a made-up user added while sign-in is off, kept as {status, body}
Made up for this capture; no person's text, and no real password."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1005cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}

out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    out["me"] = kept(c.get("/api/v1/auth/me"))
    out["config"] = kept(c.get("/api/v1/auth/config"))
    form = {"username": "w1005-made-up-name", "password": "not-a-real-password"}
    out["bad_signin"] = kept(c.post("/api/v1/auth/token", data=form))
    last = None
    for _ in range(8):
        last = c.post("/api/v1/auth/token", data=form)
        if last.status_code == 429:
            break
    out["too_many"] = {**kept(last), "retry_after": last.headers.get("retry-after")}
    out["signup"] = kept(c.post("/api/v1/auth/signup", json={"username": "w1005-made-up", "password": "not-a-real-password"}))
    out["register"] = kept(c.post("/api/v1/auth/register", json={"username": "w1005-made-up-2",
                                                                 "password": "not-a-real-password", "role": "user"}))

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
for k, v in out.items():
    print(k, v["status"], json.dumps(v["body"], ensure_ascii=False)[:220])
