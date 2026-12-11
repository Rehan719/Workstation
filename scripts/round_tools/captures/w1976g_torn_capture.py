"""Capture TornStores.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976g_torn_capture.py TREE OUT).

W1976g (F06, part 7): three listings read from a store that cannot be read whole (W577: a tolerant read is never a
write base, and the reader is told the list may be missing entries, and which way the figure moves). In the capture's
own data root, as test_w577_ tears its stores, each of three stores is written as two JSON documents one after the
other (a torn write), each holding made-up rows only: the org cascade's run history (org_cascade_runs.json), the
fabric's composition runs (composition_runs.json) and the model lifecycle record (its own path, with two made-up model
names retired). Then the three routes that list them are read and kept as {status, body}:
  cascade_runs      GET /api/v1/swarm/cascade/runs     (the Swarm Intelligence hub's history)
  composition_runs  GET /api/v1/resources/compositions/runs?limit=10   (the Resource Fabric's run history)
  lifecycle         GET /api/v1/native-ai/lifecycle    (the Native AI page's lifecycle block)
The configured local model name is set to a made-up one in this process (OLLAMA_MODEL), so no real model name is
kept, as w1736_capture.py does. No model installed (AI_DISABLE_LOCAL); the heartbeat stopped, as the suite does; sign-in off (no switch is given a
value)."""
import asyncio
import json
import os
import pathlib
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976gtorn_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1",
                  OLLAMA_MODEL="w1976g-made-up-model")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient                      # noqa: E402
from agentic_core.app_mvp import app                           # noqa: E402
from agentic_core.organism import heartbeat as hb              # noqa: E402
from agentic_core.config import data_path                      # noqa: E402
from agentic_core.ai.native import model_resource as mr        # noqa: E402


def torn(path, first, second):
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(first) + json.dumps(second), encoding="utf-8")


def kept(r):
    return {"status": r.status_code, "body": r.json()}


out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    torn(data_path("org_cascade_runs.json"), [{"run_id": "w1976g-made-up-run-1", "mission": "W1976g made up"}],
         [{"run_id": "w1976g-made-up-run-2", "mission": "W1976g made up, again"}])
    torn(data_path("composition_runs.json"), [{"run_id": "w1976g-made-up-fabric-run-1", "composition_id": "w1976g-made-up"}],
         [{"run_id": "w1976g-made-up-fabric-run-2", "composition_id": "w1976g-made-up"}])
    torn(mr._lifecycle_path(), {"default_local": None, "retired": [], "evaluations": []},
         {"default_local": None, "retired": ["w1976g-made-up-model-a", "w1976g-made-up-model-b"], "evaluations": []})
    out["cascade_runs"] = kept(c.get("/api/v1/swarm/cascade/runs"))
    out["composition_runs"] = kept(c.get("/api/v1/resources/compositions/runs?limit=10"))
    out["lifecycle"] = kept(c.get("/api/v1/native-ai/lifecycle"))

assert out["cascade_runs"]["body"]["total_is_incomplete"] is True, out["cascade_runs"]
assert out["composition_runs"]["body"]["listing_is_incomplete"] is True, out["composition_runs"]
assert out["lifecycle"]["body"]["retired_is_incomplete"] is True, str(out["lifecycle"])[:300]
s = json.dumps(out, indent=1, ensure_ascii=False)
assert d not in s, "the capture's data root is in an answer"
assert "llama" not in s.lower(), "a real model name is in an answer"
open(OUT, "w", encoding="utf-8", newline="\n").write(s + "\n")
print({k: {kk: v["body"].get(kk) for kk in ("total_basis", "listing_basis", "retired_basis") if kk in v["body"]} for k, v in out.items()})
