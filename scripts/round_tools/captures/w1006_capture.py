"""Capture Generator.fixture.json and ReactorStudio.fixture.json from the app's own routes, on a fresh isolated store
(usage: w1006_capture.py TREE OUT_GENERATOR OUT_STUDIO).

The Generator composes one artefact (code, a configuration, a schema, a document) from a description; the Reactor's
Studio draws a chart over a data series a person types, with computed statistics and a narrative. What each is
answered (the heartbeat stopped, as the suite does; no model is installed, as in the suite):
  generator:  produced   POST /api/v1/generator/produce   a made-up REST endpoint, as the page sends it
              refused    POST /api/v1/generator/produce   a request with no description, kept as {status, body} (a field
                         check answers a list)
  studio:     drawn      POST /api/v1/reactor/studio      a made-up series of four points, as the page sends it
              refused    POST /api/v1/reactor/studio      a series with no point, kept as {status, body}
A route takes an artefact type or a chart type it does not know (the type is echoed, or a bar is drawn), so neither
is a refusal; the two refusals above are the ones these routes give.
Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT_G, OUT_S = sys.argv[1], sys.argv[2], sys.argv[3]
d = tempfile.mkdtemp(prefix="w1006cap_")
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

with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    gen = {"produced": kept(c.post("/api/v1/generator/produce", json={
               "artefact_type": "code", "spec": "W1006 made up: a REST endpoint that validates and stores a user record",
               "domain": "software", "format": "python", "model": "auto"})),
           "refused": kept(c.post("/api/v1/generator/produce", json={"artefact_type": "code", "domain": "software"}))}
    series = [{"label": "Q1", "value": 12}, {"label": "Q2", "value": 18}, {"label": "Q3", "value": 9},
              {"label": "Q4", "value": 21}]
    studio = {"drawn": kept(c.post("/api/v1/reactor/studio", json={
                  "title": "W1006 made-up quarterly orders", "domain": "enterprise", "chart_type": "bar", "series": series})),
              "refused": kept(c.post("/api/v1/reactor/studio", json={
                  "title": "W1006 made up", "domain": "enterprise", "chart_type": "bar", "series": []}))}

for path, out in ((OUT_G, gen), (OUT_S, studio)):
    open(path, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
for name, out in (("generator", gen), ("studio", studio)):
    for k, v in out.items():
        b = v["body"]
        print(name, k, v["status"], (sorted(b) if isinstance(b, dict) else b)[:14] if b is not None else None,
              json.dumps(b.get("detail") if isinstance(b, dict) else b, ensure_ascii=False)[:240] if isinstance(b, dict) and "detail" in b else "")
