"""Capture SolutionsPlatform.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1045_capture.py TREE OUT).

The Solutions Platform asks the query route for a specification from a brief, and its launch step reads two routes
for readiness. What each is answered (the heartbeat stopped, as the suite does; no model installed):
  brief          the made-up brief the page is given: a name, one domain, a description and one objective
  ask            the request the page sends for it: its own prompt template, read from the page and filled
  answered       POST /api/v1/ai/query          the route's answer
  status         GET  /api/v1/native-ai/status  the fabric's status
  verify         GET  /api/v1/gaas/ueg/verify   the constitutional ledger's verification
Each answer is kept as {status, body}. The route's answer to a request with no query is not kept: it answers one
(W1046 is the round for that). Made up for this capture; no person's text."""
import asyncio
import json
import os
import re
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1045cap_")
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


BRIEF = {"solution_name": "W1045 made up: a timetable checker",
         "domains": ["Education"],
         "description": "W1045 made up: checks a school timetable for rooms booked twice in one period",
         "objectives": ["W1045 made up: name every clash with its room and period"],
         "ai_model": "Recorded in the spec text — the platform routes in-house first"}

#  the page's own template, read from the page and filled as the page fills it, so the capture asks what it asks
page = open(os.path.join(TREE, "apps/workstation-superapp/src/pages/SolutionsPlatform.tsx"), encoding="utf-8").read()
m = re.search(r"const prompt = `(.*?)`;", page, re.S)
assert m, "the page's prompt template was not found"
prompt = m.group(1)
for expr, value in (("${spec.solution_name || 'Untitled Solution'}", BRIEF["solution_name"] or "Untitled Solution"),
                    ("${spec.domains.join(', ') || 'General'}", ", ".join(BRIEF["domains"]) or "General"),
                    ("${spec.description}", BRIEF["description"]),
                    ("${spec.objectives.join('; ') || 'Not specified'}", "; ".join(BRIEF["objectives"]) or "Not specified"),
                    ("${spec.ai_model}", BRIEF["ai_model"])):
    assert prompt.count(expr) == 1, expr
    prompt = prompt.replace(expr, value)
assert "${" not in prompt, prompt
ASK = {"query": prompt}

out = {"brief": BRIEF, "ask": ASK}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    out["answered"] = kept(c.post("/api/v1/ai/query", json=ASK))
    out["status"] = kept(c.get("/api/v1/native-ai/status"))
    out["verify"] = kept(c.get("/api/v1/gaas/ueg/verify"))

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
a = out["answered"]["body"] or {}
print("answered", out["answered"]["status"], {k: a.get(k) for k in a if k != "answer"}, "| answer:", str(a.get("answer"))[:240].replace("\n", "|"))
s = out["status"]["body"] or {}
print("status", out["status"]["status"], {k: s.get(k) for k in ("mode", "floor_active", "is_real_model", "owned_models", "models")})
v = out["verify"]["body"] or {}
print("verify", out["verify"]["status"], json.dumps(v)[:400])
