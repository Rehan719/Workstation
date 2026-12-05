"""Capture EntityWorkReview.fixture.json from the signature routes' own answers, on a fresh isolated store (usage:
w935_capture.py TREE OUT). Every name in it is a made-up test record.

  vsb_id, deliverable_id  an entity the Genesis journey generated, and one deliverable of it (the floor's text)
  roster                  GET /api/v1/entity-specialists/{vsb_id}: one specialist holding a place
  before                  GET .../signatures before anything is signed: the deliverable is unreviewed
  sign_request            what the component sends: the deliverable, what in it was reviewed, the two dates
  signed                  the sign route's answer
  after                   GET .../signatures after the signature: signed by a qualified person
  rerun                   GET .../signatures after the deliverable was run again: the signature does not count
  refused_empty           the sign route's 422 detail when nothing is said of what was reviewed
  unreadable              GET .../signatures' 503 detail when the store cannot be read
  bare_roster, bare       an entity with no specialist and no deliverable: its roster and its signatures"""
import asyncio
import datetime as dt
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w935cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient                # noqa: E402
from agentic_core.app_mvp import app                     # noqa: E402
from agentic_core.organism import heartbeat as hb        # noqa: E402
from agentic_core.api import entity_specialists as es    # noqa: E402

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

    today = dt.date.today()
    vid = post("/api/v1/genesis/establish", {"problem": "w935 an entity whose work is signed", "ship_output": False,
                                             "name": "W935 Signed"})["vsb_id"]
    base = f"/api/v1/entity-specialists/{vid}"
    sid = post(base, {"name": "A. Example (a made-up specialist)", "discipline": "care",
                      "credential_as_stated": "a registered nurse, as stated for this test",
                      "reviews": "the entity's reports",
                      "lapses_on": (today + dt.timedelta(days=200)).isoformat()})["specialist"]["specialist_id"]
    did = post("/api/v1/deliverables/produce", {"vsb_id": vid, "type": "report", "title": "W935 care report",
                                                "brief": "w935 a report a specialist signs"})["id"]
    out.update(vsb_id=vid, deliverable_id=did, roster=get(base), before=get(f"{base}/signatures"))
    req = {"deliverable_id": did, "reviewed": "the report's recommendations", "date": today.isoformat(),
           "lapses_on": (today + dt.timedelta(days=100)).isoformat()}
    out["sign_request"] = req
    out["signed"] = post(f"{base}/{sid}/sign", req)
    out["after"] = get(f"{base}/signatures")
    post(f"/api/v1/deliverables/{did}/regenerate", {"content": "W935 a later version, written by the person."})
    out["rerun"] = get(f"{base}/signatures")
    out["refused_empty"] = post(f"{base}/{sid}/sign", {**req, "reviewed": " "}, 422)["detail"]

    store = es._signed_path()
    kept = store.read_bytes()
    store.write_text("{not json", encoding="utf-8")
    r = c.get(f"{base}/signatures")
    assert r.status_code == 503, (r.status_code, r.text[:200])
    out["unreadable"] = r.json()["detail"]
    store.write_bytes(kept)

    bare = post("/api/v1/genesis/establish", {"problem": "w935 an entity with no specialist yet", "ship_output": False,
                                              "name": "W935 Bare"})["vsb_id"]
    out["bare_roster"] = get(f"/api/v1/entity-specialists/{bare}")
    out["bare"] = get(f"/api/v1/entity-specialists/{bare}/signatures")

b, a, x = out["before"]["deliverables"][did], out["after"]["deliverables"][did], out["rerun"]["deliverables"][did]
assert (b["tier"], a["tier"], x["tier"]) == ("unreviewed", "signed_by_a_qualified_person", "unreviewed"), (b, a, x)
assert out["rerun"]["signatures"][0]["counts"] is False and out["after"]["signatures"][0]["counts"] is True
assert out["bare"]["deliverables"] == {} and out["bare_roster"]["active"] == []
with open(OUT, "w", encoding="utf-8", newline="\n") as f:
    json.dump(out, f, indent=1, ensure_ascii=False)
    f.write("\n")
print("captured", OUT, os.path.getsize(OUT), "bytes; tiers:", b["tier"], a["tier"], x["tier"])
