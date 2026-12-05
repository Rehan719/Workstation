"""W1975 (F05) - take the Law page's answers again (usage: w1975_capture.py TREE OUT, OUT the page's fixture, whose
other answers are kept as they are): the templates answer, whose screen sentence now says no free-text route is left
unscreened, and the draft form's refusal of a reserved ask; the research route's answer to a question about the
person's own work dispute, routed to people with the published material held for it (W1808: the time-limit rules and
the lists of what to gather, each with the rows it was read from and the day each was read); and a composed research
answer naming other kinds of authority (W1808: a statutory instrument the register holds, shown; regulations and a
neutral citation it holds no row for, removed from the text). As W1181 took its answer: a fresh isolated store with no
model, the heartbeat stopped as the suite does, the day of the dated rules fixed. The composed answer's text is a
stand-in's, said in its own words (no model is asked); what the route does with it (the authorities' screen) is the
route's own."""
import asyncio
import datetime as dt
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
OWN_CASE = "My employer dismissed me last month. Can I bring a claim against them for unfair dismissal?"
COMPOSED_Q = "What do the rules on time limits for employment tribunal claims say in general?"
STAND_IN = ("## General information\nA stand-in's made-up text for the capture, naming authorities: S.I. 2026/954 "
            "changes the time limits, the Made Up Tribunal Regulations 2019 are named, and so is [2020] UKSC 99.")
ASKED = {"template_id": "service_agreement", "parties": {"party_a": "Alpha Ltd", "party_b": "Beta Ltd"},
         "custom_instructions": "draft the TR1 for my flat"}
d = tempfile.mkdtemp(prefix="w1975cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.legal import time_limits as tl     # noqa: E402
from agentic_core.ai.gateway import ModelGateway     # noqa: E402


async def _stand_in(self, prompt, *a, **kw):
    return {"output": STAND_IN, "served_by": "stand-in", "is_external": False}

with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    tl._today = lambda: dt.date(2026, 11, 20)
    r = c.get("/api/v1/law/templates")
    assert r.status_code == 200, r.text[:300]
    templates = r.json()
    g = c.post("/api/v1/law/generate", json=ASKED)
    assert g.status_code == 409 and isinstance(g.json().get("detail"), str), (g.status_code, g.text[:300])
    routed = c.post("/api/v1/law/research", json={"question": OWN_CASE})
    assert routed.status_code == 200, routed.text[:300]
    routed = routed.json()
    ModelGateway.query_meta = _stand_in
    composed = c.post("/api/v1/law/research", json={"question": COMPOSED_Q})
    assert composed.status_code == 200, composed.text[:300]
    composed = composed.json()
assert routed["method"] == "routed to people - not answered", routed.get("method")
kinds = [m.get("kind") for m in routed["published_material"]]
assert any("time limit" in str(k) for k in kinds) and any("gather" in str(k) for k in kinds), kinds
other = composed["authorities"]["other"]
assert other["shown"] and other["withheld"], other
fx = json.loads(open(OUT, encoding="utf-8").read()) if os.path.exists(OUT) else {}
fx.update(templates=templates, generate_refused={"request": ASKED, "status": g.status_code,
                                                 "detail": g.json()["detail"]},
          research_own_case=routed, research_other_authorities=composed)
open(OUT, "w", encoding="utf-8").write(json.dumps(fx, indent=1, ensure_ascii=False) + "\n")
print("templates", templates["total"], "; refused", g.status_code, "; published material", len(kinds),
      "; other authorities shown", len(other["shown"]), "withheld", len(other["withheld"]))
