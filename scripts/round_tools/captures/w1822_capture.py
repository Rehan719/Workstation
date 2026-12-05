"""Capture DomainTool.education.fixture.json and refresh EducationHub.fixture.json's `tools` and `serving_model` from the
app's own routes, on a fresh isolated store (usage: w1822_capture.py TREE OUT_DOMAINTOOL_EDUCATION OUT_EDUCATIONHUB).

M37 (W1821, W1822; P5.12 clauses 3, 5 and 6). What is captured:
  DomainTool.education.fixture.json:
    answers   POST /api/v1/education/lesson-plan, /curriculum, /assessment and /feedback, each with the request it was
              asked (made-up adult courses; no child, no learner's name), answered on the native floor
    review    GET /api/v1/review-options?endpoint=<each route> (the tier card DomainTool reads)
    status    GET /api/v1/native-ai/status (the floor's)
  EducationHub.fixture.json (its other keys are kept as they are):
    tools          GET /api/v1/education/tools (each form's sentence, with a model and on the floor)
    serving_model  GET /api/v1/native-ai/status, answered while the model registry lists one local resource, a
                   made-up stand-in that is never called (the registry's two reads stood in for that one request
                   only, asked before anything is served on the store), so the hub can be mounted on a machine
                   where a model serves
Made up for this capture; no person's text."""
import asyncio
import json
import os
import shutil
import sys
import tempfile

TREE, OUT_DT, OUT_HUB = sys.argv[1], sys.argv[2], sys.argv[3]
d = tempfile.mkdtemp(prefix="w1822cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.ai.native import registry          # noqa: E402

ASKED = {
    "lesson_plan": ("/api/v1/education/lesson-plan", {
        "subject": "Bookkeeping", "topic": "The trial balance", "level": "Adult evening course",
        "duration_minutes": 60, "special_needs": "Two learners on the course read large print.",
        "adult_learners_confirmed": True}),
    "curriculum": ("/api/v1/education/curriculum", {
        "subject": "Bookkeeping for small charities", "level": "Adult course", "duration_weeks": 12,
        "framework": "uk_national", "learning_objectives_count": 6, "adult_learners_confirmed": True}),
    "assessment": ("/api/v1/education/assessment", {
        "subject": "Bookkeeping", "topic": "The trial balance", "level": "Adult course", "assessment_type": "quiz",
        "learning_objectives": ["explain what a trial balance shows"], "adult_learners_confirmed": True}),
    "feedback": ("/api/v1/education/feedback", {
        "student_work": "A trial balance lists every ledger balance, so the two columns should agree.",
        "task": "Explain what a trial balance shows", "subject": "Bookkeeping", "level": "Adult course",
        "tone": "constructive", "adult_learners_confirmed": True}),
}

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

    #  first, while nothing has been served on this store: what served last is not yet measured, so the status says
    #  what the register lists
    real_available, real_select = registry.available, registry.select
    registry.available = lambda: [{"name": "ollama", "model": "w1822-stand-in", "is_external": False,
                                   "available": True}]
    registry.select = lambda *a, **k: ["ollama"]
    try:
        model = ok(c.get("/api/v1/native-ai/status"))
    finally:
        registry.available, registry.select = real_available, real_select
    answers, review = {}, {}
    for key, (route, body) in ASKED.items():
        a = ok(c.post(route, json=body))
        assert a["ai_provenance"]["served_by"] == "native", (key, a["ai_provenance"].get("served_by"))
        answers[key] = {"route": route, "asked": body, "status": 200, "body": a}
        review[route] = ok(c.get("/api/v1/review-options", params={"endpoint": route}))
    floor = ok(c.get("/api/v1/native-ai/status"))
    tools = ok(c.get("/api/v1/education/tools"))
    assert model.get("is_real_model") is True and model.get("floor_active") is False, model
    assert floor.get("is_real_model") is False, floor

shutil.rmtree(d, ignore_errors=True)         # review 1: the capture's own store, not left behind
hub = json.loads(open(OUT_HUB, encoding="utf-8").read())
hub["tools"], hub["serving_model"] = tools, model
for path, out in ((OUT_DT, {"answers": answers, "review": review, "status": floor}), (OUT_HUB, hub)):
    open(path, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured: {len(answers)} Education answers on the floor; {len(tools.get('forms', []))} forms; the model "
      f"status serving {model.get('active_model_label')}; {os.path.getsize(OUT_DT)} + {os.path.getsize(OUT_HUB)} bytes")
