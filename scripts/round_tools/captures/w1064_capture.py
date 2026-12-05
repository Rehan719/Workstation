"""Capture NativeAgentPanel.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1064_capture.py TREE OUT).

The shell's in-house assistant (components/NativeAgentPanel.tsx) reads which owned model resources exist and sends
a conversation, flattened into one prompt, to the native orchestrator. What each route answered (the heartbeat
stopped, as the suite does; no model installed), in this order: the owned model list the panel reads on opening; a
first message (one of the panel's own suggested prompts) and a second turn built from the first exchange, each asked
exactly as the panel builds it; the route's refusal of a model that is not installed, and of a request with no
prompt; and the model list's own 500 when its read fails inside. Each answer is kept as {status, body}. Nothing is
deleted. No person's text: the two messages are the panel's suggestion and a made-up follow-up."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1064cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
import agentic_core.api.native_ai as NA               # noqa: E402


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


#  the panel's own prompt, built as NativeAgentPanel.buildPrompt builds it
SYSTEM_PREAMBLE = ("You are the assistant embedded in Workstation, a sovereign intelligence platform. "
                   "Be concise, precise and practical. If you do not know something about this deployment, say so "
                   "rather than inventing it.")


def build_prompt(history, nxt):
    turns = "\n\n".join(f"{'User' if m['role'] == 'user' else 'Assistant'}: {m['content']}" for m in history)
    return f"{SYSTEM_PREAMBLE}\n\n{(turns + chr(10) * 2) if turns else ''}User: {nxt}\n\nAssistant:"


FIRST = "What is the current system state?"           # the panel's first suggested prompt
SECOND = "W1064 made up: and what would you check first?"
out = {"first": FIRST, "second": SECOND}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    out["models"] = kept(c.get("/api/v1/native-ai/models"))
    out["ask_first"] = {"prompt": build_prompt([], FIRST), "agent": "workstation-assistant", "model": "auto",
                        "timeout": 120}
    out["first_reply"] = kept(c.post("/api/v1/native-ai/complete", json=out["ask_first"]))
    reply = (out["first_reply"]["body"] or {}).get("output") or ""
    history = [{"role": "user", "content": FIRST}, {"role": "assistant", "content": reply}]
    out["ask_second"] = {"prompt": build_prompt(history, SECOND), "agent": "workstation-assistant", "model": "auto",
                         "timeout": 120}
    out["second_reply"] = kept(c.post("/api/v1/native-ai/complete", json=out["ask_second"]))
    out["not_installed"] = kept(c.post("/api/v1/native-ai/complete", json={**out["ask_first"],
                                                                           "model": "ollama:w1064-not-installed"}))
    out["no_prompt"] = kept(c.post("/api/v1/native-ai/complete", json={**out["ask_first"], "prompt": ""}))

    import agentic_core.ai.native.model_resource as MR
    real = MR.local_models

    def _fails_inside(*a, **k):
        raise RuntimeError("W1064 capture: the model list's read made to fail inside the route")
    MR.local_models = _fails_inside
    try:
        out["models_failed"] = kept(c.get("/api/v1/native-ai/models"))
    finally:
        MR.local_models = real

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
for k, v in out.items():
    if isinstance(v, dict) and "status" in v:
        print(k, v["status"], json.dumps(v["body"])[:240])
    else:
        print(k, json.dumps(v)[:160])
