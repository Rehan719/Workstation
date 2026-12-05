"""W1117 - capture what the Genesis journey's price panel reads (usage: w1117_capture.py TREE OUT). A fresh isolated
store with no model, the heartbeat stopped as the suite does. Each answer is kept as {url, status, body}:
  standing          GET /api/v1/genesis/price                          the price as the panel asks for it
  non_distributing  GET /api/v1/genesis/price?non_distributing=true    the route's own answer for an entity that
                                                                       distributes nothing: waived, nothing credited
Nothing is charged by either read: the route posts nothing."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1117cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402


def kept(url, r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"url": url, "status": r.status_code, "body": body}


out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    for key, url in (("standing", "/api/v1/genesis/price"),
                     ("non_distributing", "/api/v1/genesis/price?non_distributing=true")):
        out[key] = kept(url, c.get(url))
s, w = out["standing"]["body"], out["non_distributing"]["body"]
assert out["standing"]["status"] == 200 and out["non_distributing"]["status"] == 200, out
assert s["credited_against_first_profit_share"] is True and s["waived"] is False and s["charged_now"] is False, s
#  moved on purpose 2026-12-05: W1824 - the statement names the five gates the price catalogue quotes
assert len(s["conditions"]) == 5 and not any(c["met"] for c in s["conditions"]), s["conditions"]
assert w["waived"] is True and w["waived_basis"] and w["credited_against_first_profit_share"] is False, w
assert s["this_answer_charges"] is False and w["this_answer_charges"] is False
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("standing:", s["price_gbp"], "credited", s["credited_against_first_profit_share"], "charged_now", s["charged_now"])
print("non_distributing:", w["price_gbp"], "waived", w["waived"], "charged_now", w["charged_now"])
