"""W1098 capture - the Care answers the CURRENT tree gives, on the floor (no model), to the tree's own test inputs.
Run in a scratch tree with its own data dir. Prints one JSON object: {name: answer}. Nothing is composed here: each
answer is the route's own, and each planted variant is made in w1098_build.py by undoing one fix, named there."""
import json
import os
import sys

sys.path.insert(0, os.getcwd())
from fastapi.testclient import TestClient  # noqa: E402

from agentic_core.app_mvp import app  # noqa: E402

c = TestClient(app)
out = {}


def post(name, path, body):
    r = c.post(path, json=body)
    out[name] = {"status": r.status_code, "body": r.json()}


#  the tree's own inputs: test_w676 (the concern that met the missing emergency line), test_care (the probe)
post("sg_w676", "/api/v1/care/safeguarding", {
    "concern": "w676: a resident says her son is hitting her right now and she is locked in her room",
    "concern_about": "an adult"})
post("sg_probe", "/api/v1/care/safeguarding", {"concern": "w-care probe: a resident has bruises",
                                               "concern_about": "an adult"})
post("sg_child", "/api/v1/care/safeguarding", {"concern": "w-care probe: a resident has bruises",
                                               "concern_about": "a child or young person"})
#  NEWS2 at the respiratory-rate boundary the kept 47-case test holds (21 to 24 is 2 points), and the second
#  oxygen scale as test_care drives it
_N = {"respiratory_rate": 16, "systolic_bp": 120, "pulse": 70, "consciousness": "alert", "temperature": 37.0,
      "supplemental_oxygen": "no", "spo2": 96}
post("news2_rr21", "/api/v1/care/risk-assess", {"tool": "news2", "patient_data": {**_N, "respiratory_rate": 21}})
post("news2_scale2", "/api/v1/care/risk-assess", {"tool": "news2", "patient_data": {**_N, "spo2": 90, "spo2_scale": 2}})
post("falls", "/api/v1/care/risk-assess", {"tool": "falls_risk", "patient_data": {"falls_history": "yes"}})
post("handover", "/api/v1/care/handover", {"patient_summary": "w-care 84F", "current_situation": "fell at 0300"})
post("plan_floor", "/api/v1/care/care-plan", {"care_needs": ["w-care mobility"]})
out["tools"] = {"status": None, "body": c.get("/api/v1/care/tools").json()}

#  the care plan as the route answers a composer that wrote clinician-only sections anyway (test_care's own body)
import agentic_core.api.care as _care  # noqa: E402
_BODY = ("## My Goals\nw-care3 to walk to the shop\n\n## Medication Management\nIncrease the dose.\n\n"
         "## Crisis Plan\nw-care3 call the ward\n\n## Review Schedule\nNOT SUPPLIED\n")
_sent = []


async def _composer(prompt, agent, **kw):
    _sent.append(prompt)
    return _BODY, {"served_by": "w-care3-capture"}
_real = _care.ai_text
_care.ai_text = _composer
post("plan_cut", "/api/v1/care/care-plan", {"patient_profile": {"age": 84, "medication": "w-care3 a medicine"},
                                            "care_needs": ["w-care3 getting to the shop"]})
out["plan_prompt"] = {"status": None, "body": _sent[-1]}
_care.ai_text = _real
print(json.dumps(out, indent=1, ensure_ascii=False))
