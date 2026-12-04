"""Capture what the deck player is handed (usage: w1023_capture.py TREE OUT).

The synthesis studio opens a deck in PresentationPlayer from /generate's answer for output_type "presentation". With no
model installed the route answers a note that none came back, which the studio does not open (W1021); so this stands
the gateway's call in with a reply MADE UP for the capture, in the shape the route asks the model for (a list in one
slide, as a model may give), from a made-up local model name. Everything after the call is the route's own. Captured
on a fresh isolated store, the heartbeat stopped as the suite does. No person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1023cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.synthesis import api as sa         # noqa: E402

ASK = "W1023 made up: a delivery cooperative for village bakeries"
DECK = [
    {"id": 1, "title": "W1023 made up: two vans", "content": "W1023 made up: two vans serve twelve bakeries.",
     "narration": "W1023 made up: the vans leave at five.", "bullets": ["W1023 made up: one van north", "one van south"]},
    {"id": 2, "title": "W1023 made up: one booking line", "content": "W1023 made up: orders close at four.",
     "narration": "W1023 made up: one line takes every order."},
    {"id": 3, "title": "W1023 made up: the next step", "content": "W1023 made up: a third van in spring.",
     "narration": ""},
]


async def _reply(prompt, **_kw):
    return {"output": "Here is the deck:\n" + json.dumps(DECK), "served_by": "ollama:w1023-made-up", "is_external": False}


with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    real = sa.gateway.query_meta
    sa.gateway.query_meta = _reply
    try:
        r = c.post("/api/v1/synthesis/generate", json={"content_ids": [], "output_type": "presentation",
                                                       "instructions": ASK})
    finally:
        sa.gateway.query_meta = real
    assert r.status_code == 200, r.text[:300]
    answer = r.json()
    answer.pop("output_id", None)
    answer.pop("output_url", None)
    out = {"answer": answer, "slides": json.loads(answer["content"])}
json.dump(out, open(OUT, "w", encoding="utf-8"), indent=2, sort_keys=True)
print("slides", len(out["slides"]), "served_by", answer["served_by"], "slides_count", answer["metadata"].get("slides_count"))
