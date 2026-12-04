"""Capture EntitySpecialists.fixture.json from the roster route's own answers, on a fresh isolated store (usage:
w933_capture.py TREE OUT).

  vsb_id            an entity the Genesis journey generated (every name below is a made-up test record)
  generated_empty   GET /api/v1/entity-specialists/{vsb_id} before anything is attached
  attach_request    the five things clause 5 names, as the component sends them
  attached          the attach's answer
  after_attach      GET after the attach
  held              GET read two days on: one specialist holds a place, one has lapsed, one was retired
  refused_full      the attach's 409 detail when five places are held
  refused_reason    the retire route's 422 detail for an empty reason
  unreadable        GET's 503 detail when the store cannot be read
  not_generated     GET on an entity whose record names no generating door"""
import asyncio
import datetime as dt
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w933cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient                # noqa: E402
from agentic_core.app_mvp import app                     # noqa: E402
from agentic_core.organism import heartbeat as hb        # noqa: E402
from agentic_core.api import entity_specialists as es    # noqa: E402
from agentic_core.api import vsb as vsb_mod              # noqa: E402

out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    def get(path):
        r = c.get(path)
        assert r.status_code == 200, (path, r.status_code, r.text[:300])
        return r.json()

    def post(path, body, code=200):
        r = c.post(path, json=body)
        assert r.status_code == code, (path, r.status_code, r.text[:300])
        return r.json()

    est = post("/api/v1/genesis/establish", {"problem": "w933 a generated entity with its own specialists",
                                             "ship_output": False, "name": "W933 Roster"})
    vid = est["vsb_id"]
    base = f"/api/v1/entity-specialists/{vid}"
    out["vsb_id"] = vid
    out["generated_empty"] = get(base)

    today = dt.date.today()
    req = {"name": "A. Example (a made-up specialist)", "discipline": "care",
           "credential_as_stated": "a registered nurse, as stated for this test", "reviews": "the entity's care plans",
           "lapses_on": (today + dt.timedelta(days=200)).isoformat()}
    out["attach_request"] = req
    out["attached"] = post(base, req)
    out["after_attach"] = get(base)

    post(base, {**req, "name": "B. Example (a made-up specialist)", "discipline": "law",
                "credential_as_stated": "a solicitor, as stated for this test", "reviews": "the entity's contracts",
                "lapses_on": (today + dt.timedelta(days=1)).isoformat()})
    gone = post(base, {**req, "name": "C. Example (a made-up specialist)", "discipline": "education",
                       "credential_as_stated": "a qualified teacher, as stated for this test",
                       "reviews": "the entity's lesson materials"})["specialist"]["specialist_id"]
    post(f"{base}/{gone}/retire", {"reason": "the engagement ended"})
    real_today = es._today
    es._today = lambda: today + dt.timedelta(days=2)          # read two days on: B's place has lapsed
    out["held"] = get(base)
    es._today = real_today

    for i in range(3):                                          # A and B hold places today; three more fill five
        post(base, {**req, "name": f"Filler {i} (a made-up specialist)"})
    out["refused_full"] = post(base, {**req, "name": "Sixth (a made-up specialist)"}, 409)["detail"]
    out["refused_reason"] = post(f"{base}/{gone}/retire", {"reason": " "}, 422)["detail"]

    store = es._path()
    kept = store.read_bytes()
    store.write_text("{not json", encoding="utf-8")
    r = c.get(base)
    assert r.status_code == 503, (r.status_code, r.text[:200])
    out["unreadable"] = r.json()["detail"]
    store.write_bytes(kept)

    other = post("/api/v1/genesis/establish", {"problem": "w933 an entity whose record names no generating door",
                                               "ship_output": False, "name": "W933 Plain"})["vsb_id"]
    record = vsb_mod._load_vsb(other)
    record.pop("established_through", None)
    record.pop("established_through_basis", None)
    vsb_mod._save_vsb(record)
    out["not_generated"] = get(f"/api/v1/entity-specialists/{other}")

g, n, h = out["generated_empty"]["recommendation"], out["not_generated"]["recommendation"], out["held"]
assert g["recommended"] is True and n["recommended"] is False, (g, n)
assert (len(h["active"]), len(h["lapsed"]), len(h["retired"])) == (1, 1, 1), h
with open(OUT, "w", encoding="utf-8", newline="\n") as f:
    json.dump(out, f, indent=1, ensure_ascii=False)
    f.write("\n")
print("captured", OUT, os.path.getsize(OUT), "bytes; recommended:", g["recommended"], n["recommended"],
      "; held:", len(h["active"]), len(h["lapsed"]), len(h["retired"]))
