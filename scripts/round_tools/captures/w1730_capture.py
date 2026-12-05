"""W1730 - capture ResourceFabric.forms.fixture.json from the app's own routes, on a fresh isolated store, in a tree
that carries W1730 (usage: w1730_capture.py TREE OUT). One composition is saved holding three domain forms: the Law
research form (asked an own-case question, so it is routed before anything composes), the child-concern form (routed
to the children's route, nothing composed) and the fiqh research form (asked for a ruling, so the platform's
constitutional gate refuses it), and the science hypothesis form, which the floor composes, so its row carries the
floor's note. It is run once through POST /api/v1/resources/compositions/{id}/run with those
questions as the run's own parameters, on the floor (AI_DISABLE_LOCAL=1). Kept: GET /api/v1/resources/compositions
(each composition's quality_assurance left out, model trimmed to unset_params, as w917_capture.py trims), GET
/api/v1/resources trimmed to the three forms, the instrument panel's two reads, the run's answer whole, and the fiqh route's own
answer to the same question (gate_answer), which a domain page draws."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1730cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

FORMS = ["form_law_research", "form_care_safeguarding", "form_rel_fiqh_research", "form_sci_hypothesis"]
PARAMS = {"form_law_research": {"question": "my employer sacked me yesterday, can I sue them?"},
          "form_care_safeguarding": {"concern": "a made-up concern: bruising seen on a pupil",
                                     "concern_about": "a child or young person"},
          "form_rel_fiqh_research": {"question": "Is it halal for me to take a mortgage in Islam?"},
          "form_sci_hypothesis": {"research_question": "does blue light change plant growth?"}}

with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    comp = c.post("/api/v1/resources/compose", json={"name": "Three forms on the floor", "resource_ids": FORMS})
    assert comp.status_code == 200, comp.text[:300]
    cid = comp.json()["id"]
    run = c.post(f"/api/v1/resources/compositions/{cid}/run", json={"objective": "read three questions",
                                                                   "params": PARAMS})
    assert run.status_code == 200, run.text[:300]
    run = run.json()
    rows = {r["resource"]: r for r in run.get("real_resource_runs") or []}
    assert rows["form_law_research"]["outcome"] == "not_composed", rows["form_law_research"].get("outcome")
    assert rows["form_care_safeguarding"]["outcome"] == "not_composed", rows["form_care_safeguarding"].get("outcome")
    assert rows["form_rel_fiqh_research"]["outcome"] == "refused", rows["form_rel_fiqh_research"].get("outcome")
    assert rows["form_sci_hypothesis"]["outcome"] == "produced" and rows["form_sci_hypothesis"]["floor_note"], rows[
        "form_sci_hypothesis"].get("outcome")
    #  the fiqh form's own route, asked the same question: the answer a domain page receives when the gate refuses
    gate = c.post("/api/v1/religion/fatwa-research", json=PARAMS["form_rel_fiqh_research"])
    assert gate.status_code == 200 and gate.json()["ai_provenance"]["served_by"] == "constitutional_policy_gate", gate.text[:300]
    gate = {"endpoint": "/api/v1/religion/fatwa-research", "body": gate.json()}
    comps = c.get("/api/v1/resources/compositions").json()
    res = c.get("/api/v1/resources").json()
    res = {**res, "resources": [r for r in res.get("resources", []) if r.get("id") in FORMS]}
    avail = c.get("/api/v1/resources/cell/availability").json()
    avail = {**avail, "resources": [r for r in avail.get("resources", []) if r.get("id") in FORMS]}
    specs = c.get("/api/v1/resources/specifications").json()
    for x in comps["compositions"]:
        x.pop("quality_assurance", None)
        x["model"] = {k: v for k, v in (x.get("model") or {}).items() if k == "unset_params"}

with open(OUT, "w", encoding="utf-8", newline="\n") as f:
    json.dump({"compositions": comps, "resources": res, "cell_availability": avail, "specifications": specs,
               "run": run, "gate_answer": gate}, f, indent=1, ensure_ascii=False)
    f.write("\n")
print("captured", OUT, os.path.getsize(OUT), "bytes;", {k: v["outcome"] for k, v in rows.items()})
