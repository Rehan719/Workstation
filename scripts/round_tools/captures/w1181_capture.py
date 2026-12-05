"""W1181 - take the research route's answer to the Law page's question on a regulated subject again, now that each
quoted sentence says the page it is from (usage: w1181_capture.py TREE OUT). As W1167 took it: a fresh isolated store
with no model, the heartbeat stopped as the suite does, the day the page's other answers were taken. Nothing composes
this answer, so no model is needed and none is asked."""
import asyncio
import datetime as dt
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
QUESTION = "How do I apply for indefinite leave to remain?"
d = tempfile.mkdtemp(prefix="w1181cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.legal import time_limits as tl     # noqa: E402

with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    tl._today = lambda: dt.date(2026, 11, 20)
    r = c.post("/api/v1/law/research", json={"question": QUESTION})
    assert r.status_code == 200, r.text[:300]
    out = r.json()
b = out["boundary"]
assert out["method"] == "routed to an authorised person - not answered", out.get("method")
assert b["id"] == "immigration" and list(out)[0] == "urgent", (b["id"], list(out)[:2])
assert len(b["words_from"]) == len(b["words"]) and all(b["words_from"]), b.get("words_from")
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("research_boundary", b["id"], b["words_from"])
