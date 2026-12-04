"""W1104 - capture what DomainTool says under an answer the deterministic floor composed (usage: w1104_capture.py TREE
OUT). A fresh isolated store with no model. The care plan tool is asked as DomainTool posts a form, with the
reader's language sent the standard way (Accept-Language):
  review_care_plan   GET /api/v1/review-options for the care plan tool, which the page reads before its form
  care_plan_profile  PUT /api/v1/user/profile: a made-up profile, so a preamble reaches the prompt
  care_plan_welsh    POST /api/v1/care/care-plan in Welsh (cy), with that profile on record: the floor composes in
                     English, says so, and says the profile reached the prompt and did not shape the answer
  care_plan_echo     POST /api/v1/care/care-plan in English once the profile is deleted, naming a gambling support
                     group among the care needs: the screen matches the person's own word, which the floor repeated,
                     and says REVIEW, not FAIL
Made-up text, typed for this capture; no person's record."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1104cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

PROFILE = {"about_you": "w1104 a made-up carer", "context": "w1104 community care", "goals": "w1104 a plan to work from",
           "constraints": "", "success_criteria": ""}
#  what the page posts for the care plan tool: its five fields, the three it fills in as the person left them
PAGE = {"setting": "community", "duration_weeks": "4", "care_model": "person_centred"}
WELSH = {"patient_profile": {"notes": "w1104 lives alone"}, "care_needs": ["w1104 help with meals"], **PAGE}
ECHO = {"patient_profile": {"notes": "w1104 lives alone"},
        "care_needs": ["w1104 attends a gambling support group on Tuesdays"], **PAGE}
out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    o = c.get("/api/v1/review-options?endpoint=/api/v1/care/care-plan")
    assert o.status_code == 200, o.text[:300]
    out["review_care_plan"] = {"endpoint": "/api/v1/care/care-plan", "status": o.status_code, "body": o.json()}
    p = c.put("/api/v1/user/profile", json=PROFILE)
    assert p.status_code == 200, p.text[:300]
    out["care_plan_profile"] = {"status": p.status_code, "body": p.json()}
    w = c.post("/api/v1/care/care-plan", json=WELSH, headers={"Accept-Language": "cy"})
    assert w.status_code == 200, w.text[:300]
    out["care_plan_welsh"] = {"endpoint": "/api/v1/care/care-plan", "asked": WELSH, "language": "cy",
                         "status": w.status_code, "body": w.json()}
    #  the profile is taken off the record before the second ask, so the echo's answer is read on its own
    r = c.delete("/api/v1/user/profile")
    assert r.status_code == 200, r.text[:300]
    e = c.post("/api/v1/care/care-plan", json=ECHO, headers={"Accept-Language": "en-GB"})
    assert e.status_code == 200, e.text[:300]
    out["care_plan_echo"] = {"endpoint": "/api/v1/care/care-plan", "asked": ECHO, "language": "en-GB",
                        "status": e.status_code, "body": e.json()}
pw, pe = out["care_plan_welsh"]["body"]["ai_provenance"], out["care_plan_echo"]["body"]["ai_provenance"]
assert pw["language_requested"] == "cy" and pw["language_delivered"] == "en", pw["language_basis"]
assert pw["language_basis"].startswith("NOT DELIVERED IN CY: "), pw["language_basis"]
assert pw["profile_state"] == "not_usable_by_floor" and pe["profile_state"] == "none_written", (pw["profile_state"], pe["profile_state"])
assert pw["floor_note"] and pe["floor_note"] and "floor_note" not in out["care_plan_welsh"]["body"]
assert pe["quality_assurance"]["compliance_overall"] == "review" and pe["quality_assurance"]["compliance_echo_only"] is True
assert pw["quality_assurance"]["compliance_overall"] == "review" and pw["quality_assurance"]["compliance_echo_only"] is False
assert pw["served_identity"]["model"] is None and pe["served_identity"]["model"] is None
open(OUT, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False))
for k in ("care_plan_welsh", "care_plan_echo"):
    b = out[k]["body"]
    pv = b.get("ai_provenance") or {}
    qa = pv.get("quality_assurance") or {}
    print(k, "| keys", sorted(b)[:12], "| top floor_note", "floor_note" in b)
    print("  floor_note", (pv.get("floor_note") or "")[:80])
    print("  language", pv.get("language_requested"), pv.get("language_delivered"), (pv.get("language_basis") or "")[:90])
    print("  profile", pv.get("profile_state"), (pv.get("profile_basis") or "")[:90])
    print("  compliance", qa.get("compliance_overall"), qa.get("compliance_echo_only"), (qa.get("compliance_basis") or "")[:90])
    print("  served_identity", pv.get("served_identity"))
