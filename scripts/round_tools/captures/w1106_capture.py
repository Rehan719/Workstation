"""W1106 - capture what the Law page's statute panel reads without reaching a publisher (usage: w1106_capture.py TREE
OUT). A fresh isolated store with no model, the heartbeat stopped as the suite does. Each answer is kept as
{status, body}:
  help            GET /api/v1/law/help                                    where help from a person is, and the five
                                                                         expectations as the server assesses them
  not_an_address  GET /api/v1/law/statute/ukpga/<year>/<number>/section/<section>, asked as the panel asks it, for
                  a year that is not one: refused before anything is fetched
No provision is read here: that needs the publisher (the legislation publisher's site), which this environment's network refuses."""
import asyncio
import json
import os
import sys
import tempfile
from urllib.parse import quote

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1106cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


#  what a person types into the panel's three boxes, made up: a year that is not one
ASK = {"kind": "ukpga", "year": "twenty", "number": "18", "section": "1"}
out = {"ask": ASK}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    out["help"] = kept(c.get("/api/v1/law/help"))
    url = (f"/api/v1/law/statute/{ASK['kind']}/{quote(ASK['year'], safe='')}/{quote(ASK['number'], safe='')}"
           f"/section/{quote(ASK['section'], safe='')}")
    out["not_an_address"] = {"url": url, **kept(c.get(url))}
h = out["help"]["body"]
assert out["help"]["status"] == 200 and h["regulated_and_free_help"] and h["this_platform_is_not"], out["help"]
assert isinstance(h.get("expectations"), dict) and len(h["expectations"]["rows"]) == 5, h.get("expectations")
assert out["not_an_address"]["status"] == 422, out["not_an_address"]
assert out["not_an_address"]["body"]["detail"].startswith("That does not name a provision: "), out["not_an_address"]
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("help", out["help"]["status"], len(h["regulated_and_free_help"]), "places;", len(h["this_platform_is_not"]),
      "not;", [r["state"] for r in h["expectations"]["rows"]])
print("not_an_address", out["not_an_address"]["status"], out["not_an_address"]["body"]["detail"])
