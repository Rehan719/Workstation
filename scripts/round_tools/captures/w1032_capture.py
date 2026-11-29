"""Capture what the BTO catalogue is answered (usage: w1032_capture.py TREE OUT).

On a fresh isolated store with no model installed, the heartbeat stopped as the suite does: the blueprint the configure
route composes for a made-up entity with three components, as the page asks for it (no product resources), the
build-to-order route's answer for the first live products of that blueprint's catalogue, and what the server answers
when the configure route fails inside (its own 500; the component builder is made to raise for the capture)."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1032cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.catalog import bto as _bto         # noqa: E402

NAME = "W1032 made up: a village bakery cooperative"
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    body = {"entity_name": NAME, "components": ["entity", "vsb", "products"], "product_resources": []}
    bp = c.post("/api/v1/bto/configure", json=body)
    assert bp.status_code == 200, bp.text[:300]
    blueprint = bp.json()
    catalog = ((blueprint.get("components") or {}).get("products") or {}).get("catalog")
    rows = catalog if isinstance(catalog, list) else (catalog or {}).get("products") or []
    slugs = [p["slug"] for p in rows if p.get("live") and p.get("slug")][:3]
    built = c.post("/api/v1/bto/build", json={"entity_name": NAME, "product_resources": slugs,
                                              "objective": f"Build-to-order delivery for {NAME}"})
    assert built.status_code == 200, built.text[:300]
    _real = _bto._build_component
    _bto._build_component = None
    try:
        failed = c.post("/api/v1/bto/configure", json=body)
    finally:
        _bto._build_component = _real
    out = {"name": NAME, "request": body, "blueprint": blueprint, "slugs": slugs, "build": built.json(),
           "configure_failed": {"status": failed.status_code, "body": failed.json()}}
json.dump(out, open(OUT, "w", encoding="utf-8"), indent=2, sort_keys=True)
print("blueprint", sorted(blueprint), "components", sorted(blueprint.get("components") or {}))
print("slugs", slugs, "build", sorted(out["build"]), out["build"].get("delivered_count"))
print("failed", out["configure_failed"]["status"], str(out["configure_failed"]["body"])[:200])
