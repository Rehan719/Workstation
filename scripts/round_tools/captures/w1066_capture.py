"""Capture AgentHubPanel.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1066_capture.py TREE OUT).

The organism's Agent Collaboration Hub panel (components/organism/AgentHubPanel.tsx) reads the hub's participants,
its message bus and its work-order letterbox, posts to the general channel as USER and moves a work-order's status.
What each route answered (the heartbeat stopped, as the suite does; no model installed), in this order: every read
the panel makes on opening an empty hub; a message posted as the panel posts it, and the bus read again; a made-up
work-order filed through the hub's own handoff route, and the letterbox read again; its status moved as the panel
moves it, the route's refusal of an id it does not hold, and the letterbox after the move; the route's field check
of a message with no content; and the two list routes' own 500s when their read fails inside. Each answer is kept as
{status, body}. Nothing is deleted. Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1066cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
import agentic_core.api.agent_hub as AH               # noqa: E402


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    out["agents"] = kept(c.get("/api/v1/hub/agents"))
    out["messages"] = kept(c.get("/api/v1/hub/messages?limit=30"))
    out["handoffs"] = kept(c.get("/api/v1/hub/handoffs?limit=20"))
    #  posted as the panel posts it
    out["post_ask"] = {"sender_id": "owner-console", "sender_role": "USER",
                       "content": "W1066 made up: the repair cafe opens at ten on Saturday"}
    out["posted"] = kept(c.post("/api/v1/hub/message", json=out["post_ask"]))
    out["messages_after"] = kept(c.get("/api/v1/hub/messages?limit=30"))
    #  a work-order filed through the hub's own route, then moved as the panel moves it
    out["handoff_ask"] = {"from_agent": "w1066-capture", "task_title": "W1066 made up: list the tools to bring",
                          "task_description": "W1066 made up: a list of the hand tools the volunteers bring each week",
                          "priority": "normal"}
    out["filed"] = kept(c.post("/api/v1/hub/claude-code-handoff", json=out["handoff_ask"]))
    out["handoffs_after"] = kept(c.get("/api/v1/hub/handoffs?limit=20"))
    rows = (out["handoffs_after"]["body"] or {}).get("handoffs") or []
    hid = rows[0]["handoff_id"] if rows else None
    out["handoff_id"] = hid
    if hid:
        out["moved"] = kept(c.post(f"/api/v1/hub/handoffs/{hid}/status", json={"status": "in_progress"}))
        out["handoffs_moved"] = kept(c.get("/api/v1/hub/handoffs?limit=20"))
    out["move_missing"] = kept(c.post("/api/v1/hub/handoffs/w1066-no-such-handoff/status", json={"status": "done"}))
    out["post_empty"] = kept(c.post("/api/v1/hub/message", json={**out["post_ask"], "content": ""}))

    def _fails_inside(*a, **k):
        raise RuntimeError("W1066 capture: the list's read made to fail inside the route")
    real_load = AH._load_all_messages
    AH._load_all_messages = _fails_inside
    try:
        out["messages_failed"] = kept(c.get("/api/v1/hub/messages?limit=30"))
    finally:
        AH._load_all_messages = real_load

    class _Unreadable:
        def glob(self, *a, **k):
            raise RuntimeError("W1066 capture: the letterbox's read made to fail inside the route")
    real_dir = AH._HANDOFF_DIR
    AH._HANDOFF_DIR = _Unreadable()
    try:
        out["handoffs_failed"] = kept(c.get("/api/v1/hub/handoffs?limit=20"))
    finally:
        AH._HANDOFF_DIR = real_dir

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
for k, v in out.items():
    if isinstance(v, dict) and "status" in v:
        print(k, v["status"], json.dumps(v["body"])[:220])
    else:
        print(k, json.dumps(v)[:160])
