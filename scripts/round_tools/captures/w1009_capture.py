"""Capture Factory.fixture.json and DigitalReactor.fixture.json from the app's own routes, on a fresh isolated store
(usage: w1009_capture.py TREE OUT_FACTORY OUT_REACTOR).

The Factory runs a production line: one product (a name, a type, a domain and a description) composed and streamed
back as it is written, with what wrote it. The Digital Reactor asks the serving resource to narrate a domain's
pipeline as a streamed log, executing nothing. What each run is answered, as the server streams it (the heartbeat
stopped, as the suite does; no model installed):
  factory:  produced   POST /api/v1/factory/produce   a made-up product, the stream kept as the text the server sent
            refused    POST /api/v1/factory/produce   a request with no body, kept as {status, body}
  reactor:  narrated   POST /api/v1/reactor/run       a made-up domain's narrative, the stream kept as sent
            refused    POST /api/v1/reactor/run       a request with no body, kept as {status, body}
Each route takes any product or domain it is sent (a product with no description is written, a request with no
domain narrates the default), so the one refusal either gives is the field check of a request with no body.
Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT_F, OUT_R = sys.argv[1], sys.argv[2], sys.argv[3]
d = tempfile.mkdtemp(prefix="w1009cap_")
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

def streamed(r):
    assert r.status_code == 200, (r.status_code, r.text[:300])
    return {"status": r.status_code, "content_type": r.headers.get("content-type"), "stream": r.text}

with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    factory = {"produced": streamed(c.post("/api/v1/factory/produce", json={
                   "name": "W1009 made-up order tracker", "product_type": "app", "domain": "enterprise",
                   "description": "W1009 made up: a page where a bakery cooperative tracks the morning's orders"})),
               "refused": kept(c.post("/api/v1/factory/produce"))}
    reactor = {"narrated": streamed(c.post("/api/v1/reactor/run", json={
                   "domain": "enterprise", "params": {}, "label": "enterprise narrative", "model": "auto"})),
               "refused": kept(c.post("/api/v1/reactor/run"))}

for path, out in ((OUT_F, factory), (OUT_R, reactor)):
    open(path, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
for name, out, key in (("factory", factory, "produced"), ("reactor", reactor, "narrated")):
    frames = [l for l in out[key]["stream"].split("\n") if l.startswith("data: ")]
    print(name, out[key]["content_type"], len(frames), "frames; last", frames[-1][:200] if frames else None,
          "| refused", out["refused"]["status"], json.dumps(out["refused"]["body"])[:200])
