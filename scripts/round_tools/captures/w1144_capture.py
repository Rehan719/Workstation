"""W1144 - capture PlanOpening.fixture.json from the plan routes' own answers, on a fresh isolated store (usage:
w1144_capture.py TREE OUT).

The plan's opening (components/PlanOpening.tsx) is drawn from the plan GET /api/v1/business-plan answers, and its
owner-edit form posts to /api/v1/business-plan/set. Captured here, for made-up entities and scopes only:
- TEMPLATED: an entity established through Genesis with no concept: every opening field is a code template;
- OWNER_CONCEPT: one established with a concept in the Owner's words: that field is the Owner's, the rest templates;
- COMPOSED: a scope whose opening a model wrote, the owned model stood in exactly as test_w471 stands it in (the
  gateway's query_meta answering with a draft) after the Owner set the vision; nothing is downloaded or called;
- EDIT: the templated entity's opening edited through the panel's own body (the vision changed, the mission
  cleared), the answer, and the plan read again;
- REFUSED: an edit that types the floor's pending marker, refused with the field it names;
- NONE: a scope whose plan holds no opening (the floor wrote nothing).
Kept as {status, body}, with what was asked. Nothing about a real person is kept."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1144cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.ai import gateway as gw            # noqa: E402

OPENING = ["executive_summary", "concept", "vision", "mission", "strategy"]


def kept(r, ask=None):
    try:
        body = r.json()
    except ValueError:
        body = None
    return ({"request": ask} if ask is not None else {}) | {"status": r.status_code, "body": body}


def panel_body(plan, edit):
    """The body PlanOpening.save sends: the scope, the plan's owner when it has one, the fields emptied that held
    text, and each field the Owner changed (the edit form starts from the plan's own text)."""
    body = {"scope": plan["scope"], **({"owner": plan["owner"]} if plan.get("owner") else {}),
            "clear": [k for k in OPENING if not edit[k].strip() and plan.get(k)]}
    for k in OPENING:
        v = edit[k].strip()
        if v and v != (plan.get(k) or ""):
            body[k] = v
    return body


out = {"cases": {}}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    def establish(name, **extra):
        r = c.post("/api/v1/genesis/establish", json={"problem": f"W1144 made up: {name}", "ship_output": False,
                                                       "name": name, **extra})
        assert r.status_code == 200, (r.status_code, r.text[:300])
        return r.json()["vsb_id"]

    t = establish("W1144 Kettle Cafe")
    out["cases"]["templated"] = {"plan": kept(c.get(f"/api/v1/business-plan?scope={t}"))}
    o = establish("W1144 Bicycle Library",
                  concept="Members borrow a bicycle for a week and bring it back mended if it broke.")
    out["cases"]["owner_concept"] = {"plan": kept(c.get(f"/api/v1/business-plan?scope={o}"))}

    #  a model's opening: the floor first (it writes nothing), the Owner's vision, then the stood-in model
    s = "w1144-composed"
    c.post("/api/v1/business-plan/generate", json={"scope": s, "context": "W1144 made up: a seed library"})
    c.post("/api/v1/business-plan/set", json={"scope": s, "vision": "Every street keeps its own seeds."})
    #  a concept the Owner wrote and then cleared: the model fills the emptied field, which is then the model's
    c.post("/api/v1/business-plan/set", json={"scope": s, "concept": "A first concept, later withdrawn."})
    c.post("/api/v1/business-plan/set", json={"scope": s, "clear": ["concept"]})
    real = gw.gateway.query_meta

    async def _model(prompt, agent="assistant", **kw):
        return {"output": ("Drafted by the owned model.\n## Executive Summary\nA seed library lending seeds by the "
                           "season.\n## Concept\nBorrow seeds, grow them, return seeds from the crop.\n## Vision\n"
                           "MODEL VISION\n## Mission\nKeep local seeds growing.\n## Strategy\nStart at one market "
                           "stall.\n"),
                "served_by": "ollama:test", "is_external": False}
    gw.gateway.query_meta = _model
    try:
        g = c.post("/api/v1/business-plan/generate", json={"scope": s, "context": "x"})
    finally:
        gw.gateway.query_meta = real
    assert g.status_code == 200 and set(g.json()["written"]) == {"executive_summary", "concept", "mission", "strategy"}, g.text[:400]
    out["cases"]["composed"] = {"plan": kept(c.get(f"/api/v1/business-plan?scope={s}"))}

    #  the templated entity's opening edited through the panel's own form
    plan = out["cases"]["templated"]["plan"]["body"]
    edit = {k: plan.get(k) or "" for k in OPENING}
    edit["vision"] = "Every kettle in the town mended, not thrown away."
    edit["mission"] = ""
    ask = panel_body(plan, edit)
    out["cases"]["edit"] = {"fields": {"vision": edit["vision"], "mission": ""},
                            "set": kept(c.post("/api/v1/business-plan/set", json=ask), ask),
                            "plan_after": kept(c.get(f"/api/v1/business-plan?scope={t}"))}

    #  an edit the server refuses: the floor's pending marker typed as the mission
    plan_o = out["cases"]["owner_concept"]["plan"]["body"]
    edit = {k: plan_o.get(k) or "" for k in OPENING}
    edit["mission"] = "content pending the owned model — typed as a mission"
    ask = panel_body(plan_o, edit)
    out["cases"]["refused"] = {"fields": {"mission": edit["mission"]},
                               "set": kept(c.post("/api/v1/business-plan/set", json=ask), ask)}

    n = "w1144-none"
    c.post("/api/v1/business-plan/generate", json={"scope": n, "context": "W1144 made up: nothing composed"})
    out["cases"]["none"] = {"plan": kept(c.get(f"/api/v1/business-plan?scope={n}"))}

for name in ("templated", "owner_concept", "composed", "none"):
    p = out["cases"][name]["plan"]
    assert p["status"] == 200, (name, p["status"], json.dumps(p["body"])[:300])
    b = p["body"]
    prov = b.get("provenance") or {}
    print(name, "| fields:", {k: bool(b.get(k)) for k in OPENING})
    print("   sources:", prov.get("field_sources"), "| templated:", prov.get("templated_fields"))
    print("   written_by:", (prov.get("opening_written_by") or "")[:160])
e = out["cases"]["edit"]
print("edit:", e["set"]["status"], "| asked", e["set"]["request"], "| after sources",
      (e["plan_after"]["body"].get("provenance") or {}).get("field_sources"))
print("refused:", out["cases"]["refused"]["set"]["status"], out["cases"]["refused"]["set"]["body"])
blob = json.dumps(out, indent=1, ensure_ascii=False)
assert d not in blob, "the made-up store's path is in an answer"
open(OUT, "w", encoding="utf-8").write(blob + "\n")
