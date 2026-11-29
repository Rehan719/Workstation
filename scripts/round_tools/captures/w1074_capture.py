"""Capture ChildrenApprovalPack.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1074_capture.py TREE OUT).

The children's approval pack (components/qep/ChildrenApprovalPack.tsx) shows, as one pack a scholar decides as a whole,
the rules every children's tool keeps, each tool as a child would meet it, and the learner-facing text awaiting a
decision; one decision covers the pack and is bound to its fingerprint. What each route answered (the heartbeat
stopped, as the suite does; no model installed), in this order: the pack on a fresh store; a made-up reviewer added
to the roster; the pack RETURNED with made-up notes by that reviewer (nothing is approved); the pack after it; the
decision route's refusal of a decision on a fingerprint that is not the pack's; and the pack route's own 500.
THE PACK'S OWN WORDS ARE NOT KEPT: every rule, tool name, who runs it, child-facing sentence, step, wording, question and answer
in each pack answer is replaced by made-up words before it is written, so no child-facing religious text is in the
fixture. The structure, the counts, the fingerprint, the state and the platform's own sentences about the state stay
as the route answered them."""
import asyncio
import copy
import json
import os
import re
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1074cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient                     # noqa: E402
from agentic_core.app_mvp import app                          # noqa: E402
from agentic_core.organism import heartbeat as hb             # noqa: E402
import agentic_core.religious_domain.approval_pack as AP       # noqa: E402

ARABIC = re.compile(r"[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff]")


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


def made_up(pack):
    """The pack answer with its own words replaced by made-up ones; its shape, counts and fingerprint kept."""
    p = copy.deepcopy(pack)
    sec = p.get("sections") or {}
    for i, r in enumerate(sec.get("rules") or []):
        r["rule"] = f"W1074 made up: rule {i + 1} every children's tool keeps"
    for i, t in enumerate(sec.get("tools") or []):
        n = i + 1
        t["name"] = f"W1074 made-up tool {n}"
        t["what_a_child_sees"] = f"W1074 made up: what a child sees in tool {n}"
        if t.get("run_by"):
            t["run_by"] = f"W1074 made up: who runs tool {n}"
        if t.get("steps"):
            t["steps"] = [f"W1074 made up: step {k + 1} of tool {n}" for k in range(len(t["steps"]))]
        if t.get("wording"):
            t["wording"] = [f"W1074 made up: wording {k + 1} of tool {n}" for k in range(len(t["wording"]))]
        if t.get("questions"):
            t["questions"] = [{"id": q.get("id", f"q{k + 1}"), "question": f"W1074 made up: question {k + 1} of tool {n}",
                               "answers": [f"answer {j + 1}" for j in range(len(q.get("answers") or []))]}
                              for k, q in enumerate(t["questions"])]
        if t.get("arabic_from"):
            t["arabic_from"] = "W1074 made up: the named edition a verse is fetched from"
    sec["learner_content"] = [{"made_up": f"W1074 made up: learner text {k + 1}"} for k in range(len(sec.get("learner_content") or []))]
    return p


out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    first = c.get("/api/v1/scholar-review/pack")
    real_hash = first.json()["pack_hash"]
    out["pack"] = {"status": first.status_code, "body": made_up(first.json())}
    out["scholar_ask"] = {"scholar_id": "w1074-made-up", "name": "W1074 made-up reviewer",
                          "credential": "W1074 made up: a credential stated for this capture"}
    out["scholar_added"] = kept(c.post("/api/v1/scholar-review/roster", json=out["scholar_ask"]))
    out["return_ask"] = {"scholar_id": "w1074-made-up", "decision": "return",
                         "notes": "W1074 made up: notes returned with the pack", "seen_hash": real_hash}
    out["returned"] = kept(c.post("/api/v1/scholar-review/pack/decide", json=out["return_ask"]))
    after = c.get("/api/v1/scholar-review/pack")
    out["pack_after"] = {"status": after.status_code, "body": made_up(after.json())}
    out["stale_decide"] = kept(c.post("/api/v1/scholar-review/pack/decide", json={
        **out["return_ask"], "seen_hash": "w1074-not-the-pack-read"}))

    def _fails_inside(*a, **k):
        raise RuntimeError("W1074 capture: the pack's read made to fail inside the route")
    real = AP.assemble
    AP.assemble = _fails_inside
    try:
        out["pack_failed"] = kept(c.get("/api/v1/scholar-review/pack"))
    finally:
        AP.assemble = real

#  a returned decision's record may echo the pack's own words: keep only what the panel reads of it
rec = (out["returned"]["body"] or {}).get("decision") or {}
out["returned"]["body"] = {"ok": out["returned"]["body"].get("ok"),
                           "decision": {k: rec.get(k) for k in ("decision", "scholar_id", "pack_hash", "decided_at", "notes")}}
raw = json.dumps(out, indent=1, ensure_ascii=False) + "\n"
assert not ARABIC.search(raw), "the capture holds Arabic"
assert out["pack_after"]["body"]["state"] != "approved", "the pack was approved"
open(OUT, "w", encoding="utf-8").write(raw)
for k, v in out.items():
    if isinstance(v, dict) and "status" in v and "body" in v:
        print(k, v["status"], json.dumps(v["body"])[:230])
    else:
        print(k, json.dumps(v)[:160])
