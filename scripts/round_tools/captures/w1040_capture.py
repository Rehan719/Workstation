"""Capture LivingMarketplace.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1040_capture.py TREE OUT).

The Living Marketplace shows the product catalogue (what exists) and the listings priced for trade in virtual WST
(what someone has priced). What it reads is answered (the heartbeat stopped, as the suite does; no model installed):
  catalog          GET /api/v1/catalog/products        the catalogue
  listings         GET /api/v1/marketplace/listings    the listings on a fresh store
  catalog_failed   GET /api/v1/catalog/products        the server's own 500 when reading the catalogue fails inside
  listings_failed  GET /api/v1/marketplace/listings    the server's own 500 when reading the listings fails inside
Each answer is kept as {status, body}. Nothing here is a person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1040cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), LISTINGS_DIR=os.path.join(d, "marketplace"),
                  AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient          # noqa: E402
from agentic_core.app_mvp import app               # noqa: E402
from agentic_core.organism import heartbeat as hb  # noqa: E402
from agentic_core.catalog import api as _cat       # noqa: E402
from agentic_core.api import marketplace as _mkt   # noqa: E402


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


def failing(mod, name):
    def raise_(*a, **k):
        raise RuntimeError("W1040 made up: a failure inside the route")
    was = getattr(mod, name)
    setattr(mod, name, raise_)
    return lambda: setattr(mod, name, was)


out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    out["catalog"] = kept(c.get("/api/v1/catalog/products"))
    out["listings"] = kept(c.get("/api/v1/marketplace/listings"))
    quiet = TestClient(app, raise_server_exceptions=False)
    undo = failing(_cat, "list_products")
    try:
        out["catalog_failed"] = kept(quiet.get("/api/v1/catalog/products"))
    finally:
        undo()
    undo = failing(_mkt, "_all_listings")
    try:
        out["listings_failed"] = kept(quiet.get("/api/v1/marketplace/listings"))
    finally:
        undo()

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured: catalog {out['catalog']['status']} {len((out['catalog']['body'] or {}).get('products') or [])} products; "
      f"listings {out['listings']['status']} {len(out['listings']['body'] or [])}; catalog_failed "
      f"{out['catalog_failed']['status']} {json.dumps(out['catalog_failed']['body'])[:140]}; listings_failed "
      f"{out['listings_failed']['status']} {json.dumps(out['listings_failed']['body'])[:140]}; {os.path.getsize(OUT)} bytes")
