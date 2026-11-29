"""W1195 - take the Law page's captured answers again from the routes (usage: w1195_capture.py TREE OUT): the templates
answer, which now says the reserved documents and what the screen of a request's words reads, and the draft form's own
refusal of a request whose words the screen recognises, by a real POST (review PW5). As W1181 took the research
answer: a fresh isolated store with no model, the heartbeat stopped as the suite does. Nothing composes either answer,
so no model is needed and none is asked."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1195cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

#  as the Draft tab posts it: a listed template, the parties typed and the words (its rendered test reads the body)
ASKED = {"template_id": "service_agreement", "parties": {"party_a": "Alpha Ltd", "party_b": "Beta Ltd"},
         "custom_instructions": "draft the TR1 for my flat"}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    r = c.get("/api/v1/law/templates")
    assert r.status_code == 200, r.text[:300]
    templates = r.json()
    g = c.post("/api/v1/law/generate", json=ASKED)
    assert g.status_code == 409 and isinstance(g.json().get("detail"), str), (g.status_code, g.text[:300])
res = templates["reserved"]
assert res["source"]["read"] is True and res["reason"] and res["screen_basis"] and len(res["kinds"]) == 4, res
out = {"templates": templates,
       "generate_refused": {"request": ASKED, "status": g.status_code, "detail": g.json()["detail"]}}
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("templates", templates["total"], "reserved kinds", len(res["kinds"]), "read on", res["source"]["read_on"],
      "; refused", g.status_code)
