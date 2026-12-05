"""Capture LawHub.fixture.json from the app's own routes, on a fresh isolated store (usage: w996_capture.py TREE OUT).

What the Law hub reads when it opens, and what it is answered:
  templates   GET /api/v1/law/templates       the templates the API lists, with the one it holds for a qualified read
  tools       GET /api/v1/law/tools           what each Law tool does, and what each form returns with no model
  serving     GET /api/v1/native-ai/status    whether a model is serving (none here: AI_DISABLE_LOCAL=1)
  help        GET /api/v1/law/help            where help from a person is, for the statute panel
Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w996cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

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

    out["templates"] = ok(c.get("/api/v1/law/templates"))
    out["tools"] = ok(c.get("/api/v1/law/tools"))
    out["serving"] = ok(c.get("/api/v1/native-ai/status"))
    out["help"] = ok(c.get("/api/v1/law/help"))

t = out["templates"]
assert t.get("templates"), t
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured: {len(t['templates'])} templates (held: {(t.get('held') or {}).get('templates')}); "
      f"{len(out['tools'].get('needs_no_model', []))} tools need no model, {len(out['tools'].get('needs_a_model', []))} need one; "
      f"{os.path.getsize(OUT)} bytes")
