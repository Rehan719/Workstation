"""Capture QEPIntelligence.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1072_capture.py TREE OUT).

The Quran platform's intelligence layer (components/qep/QEPIntelligence.tsx) reads the adaptation registry and the
compliance audit on opening, and again after a proposal or a blueprint; explains how the SM-2 scheduler would
schedule a review for typed inputs; proposes recommendation weights (a change record is filed, nothing is applied);
and generates an adaptation blueprint. What each route answered (the heartbeat stopped, as the suite does; no model
installed), in this order: the registry and the audit on a fresh store; an explanation for the panel's default
inputs, one for other inputs, and the route's field check of an input out of range; a weights proposal as the panel
sends it, and the route's refusal of weights that do not sum to one; a blueprint for a made-up pedagogical pattern
adapted from education into science (the native floor composes it); the registry and the audit after it; and the
registry and audit routes' own 500s. Nothing is approved or applied; no religious text and no Arabic is kept."""
import asyncio
import json
import os
import re
import sys
import tempfile
from urllib.parse import urlencode

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1072cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
import agentic_core.api.qep_intelligence as QI        # noqa: E402

ARABIC = re.compile(r"[\u0600-\u06ff\u0750-\u077f\ufb50-\ufdff\ufe70-\ufeff]")


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


def xai(inputs):
    return kept(c.get("/api/v1/qep/xai/explanations?" + urlencode({k: str(v) for k, v in inputs.items()})))


out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    out["registry"] = kept(c.get("/api/v1/qep/adaptation/registry"))
    out["audit"] = kept(c.get("/api/v1/qep/compliance/audit"))
    #  the panel's own default inputs, then others, then one out of range
    out["xai_ask"] = {"ease_factor": 2.5, "interval_days": 6, "repetition": 3, "last_quality": 4}
    out["xai"] = xai(out["xai_ask"])
    out["xai_other_ask"] = {"ease_factor": 2.5, "interval_days": 6, "repetition": 3, "last_quality": 1}
    out["xai_other"] = xai(out["xai_other_ask"])
    out["xai_out_of_range_ask"] = {"ease_factor": 5, "interval_days": 6, "repetition": 3, "last_quality": 4}
    out["xai_out_of_range"] = xai(out["xai_out_of_range_ask"])
    out["weights_ask"] = {"ease_weight": 0.4, "interval_weight": 0.35, "quality_weight": 0.25}
    out["weights_proposed"] = kept(c.post("/api/v1/qep/recommendation/update", json=out["weights_ask"]))
    out["weights_bad"] = kept(c.post("/api/v1/qep/recommendation/update",
                                     json={"ease_weight": 0.5, "interval_weight": 0.5, "quality_weight": 0.5}))
    out["adapt_ask"] = {"pattern": "W1072 made up: spaced practice with a short daily review",
                        "source_domain": "education", "target_domain": "science"}
    out["blueprint"] = kept(c.post("/api/v1/qep/adaptation/execute", json=out["adapt_ask"]))
    out["registry_after"] = kept(c.get("/api/v1/qep/adaptation/registry"))
    out["audit_after"] = kept(c.get("/api/v1/qep/compliance/audit"))

    def _fails_inside(*a, **k):
        raise RuntimeError("W1072 capture: the read made to fail inside the route")
    real_load = QI._load
    QI._load = _fails_inside
    try:
        out["registry_failed"] = kept(c.get("/api/v1/qep/adaptation/registry"))
    finally:
        QI._load = real_load
    real_weights = QI.shared_weights
    QI.shared_weights = _fails_inside
    try:
        out["audit_failed"] = kept(c.get("/api/v1/qep/compliance/audit"))
    finally:
        QI.shared_weights = real_weights

raw = json.dumps(out, indent=1, ensure_ascii=False) + "\n"
assert not ARABIC.search(raw), "the capture holds Arabic"
open(OUT, "w", encoding="utf-8").write(raw)
for k, v in out.items():
    if isinstance(v, dict) and "status" in v and "body" in v:
        print(k, v["status"], json.dumps(v["body"])[:230])
    else:
        print(k, json.dumps(v)[:160])
