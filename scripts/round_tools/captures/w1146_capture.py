"""W1146 - capture ConversationPanel.fixture.json from the avatar's own routes, on a fresh isolated store (usage:
w1146_capture.py TREE OUT).

The footer's conversation panel (components/avatar/ConversationPanel.tsx) says, under each reply, what the server
said it could not do: an image it did not read, a language it did not answer in, a profile it could not use or read,
a grounding it did not use, a reply the chain did not clear, and the areas it suggests with how they were matched.
The hook's rendered test reads the grounding line and the send error; nothing read the rest. Captured here, each
message made up and each sent as the hook sends it (the heartbeat stopped, as the suite does; no model installed):
- FLOOR: a message about the business plan, grounded in a made-up entity;
- LANGUAGE: the same, asked for in Arabic;
- IMAGE: the same with a one-pixel image attached;
- PROFILE: a made-up profile saved, then the same message;
- UNREADABLE: that profile's file cut short, then the same message.
Kept as {status, body}, with what was asked, and the entities as the hook reads them."""
import asyncio
import base64
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1146cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient                     # noqa: E402
from agentic_core.app_mvp import app                          # noqa: E402
from agentic_core.organism import heartbeat as hb             # noqa: E402

PIXEL = base64.b64encode(bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360000002000154a24f5f0000000049454e44ae426082")).decode()


def kept(r, ask=None):
    try:
        body = r.json()
    except ValueError:
        body = None
    return ({"request": ask} if ask is not None else {}) | {"status": r.status_code, "body": body}


out = {"cases": {}}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    a = c.post("/api/v1/genesis/establish", json={"problem": "W1146 made up: a lending library for garden tools",
                                                  "ship_output": False, "name": "W1146 Tool Library"})
    assert a.status_code == 200, a.text[:300]
    vid = a.json()["vsb_id"]
    lst = c.get("/api/v1/vsb").json()
    out["vsb"] = {"status": 200, "body": {"entities": [{"vsb_id": e.get("vsb_id"), "name": e.get("name")}
                                                        for e in (lst.get("entities") or [])]}}
    out["status"] = kept(c.get("/api/v1/avatar/status"))
    text = "W1146 made up: where do I write my business plan?"

    def ask(**extra):
        return {"session_id": None, "message": text, "context": "general", "vsb_id": vid, **extra}

    for name, extra in (("floor", {}), ("language", {"language": "Arabic"}), ("image", {"image_base64": PIXEL})):
        q = ask(**extra)
        out["cases"][name] = {"reply": kept(c.post("/api/v1/avatar/chat", json=q), q)}

    p = c.put("/api/v1/user/profile", json={"about_you": "W1146 made up: a volunteer who runs a tool library",
                                            "goals": "lend more tools", "owner_id": "default"})
    out["profile_saved"] = kept(p)
    q = ask()
    out["cases"]["profile"] = {"reply": kept(c.post("/api/v1/avatar/chat", json=q), q)}

    store = os.path.join(d, "user_workspace")
    files = [f for f in os.listdir(store) if f.endswith(".json")] if os.path.isdir(store) else []
    assert len(files) == 1, ("one profile document was expected", files)
    path = os.path.join(store, files[0])
    raw = open(path, "rb").read()
    open(path, "wb").write(raw[: len(raw) // 2])                 # cut short, as an interrupted write leaves it
    q = ask()
    out["cases"]["unreadable"] = {"reply": kept(c.post("/api/v1/avatar/chat", json=q), q)}

for name, case in out["cases"].items():
    b = case["reply"]["body"] or {}
    print(f"== {name}: {case['reply']['status']} served_by={b.get('served_by')} language={b.get('language')!r}")
    for k in ("image_status", "image_refusal", "image_accepts", "profile_applied", "profile_state", "profile_basis",
              "grounded_in", "grounding_used", "grounding_basis", "cleared", "clearance_reason", "suggested_areas",
              "suggested_areas_basis", "language_note"):
        print(f"   {k}: {json.dumps(b.get(k), ensure_ascii=False)[:220]}")
blob = json.dumps(out, indent=1, ensure_ascii=False)
assert d not in blob, "the made-up store's path is in an answer"
open(OUT, "w", encoding="utf-8").write(blob + "\n")
