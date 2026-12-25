"""G115b (FU-3179) - capture EntityKits.fixture.json from the web app generator's own output, on a fresh isolated store
(usage: g115b_capture.py TREE OUT).

For each of the five solution kits (agentic_core/vbs/kits.py KITS_BUILT), one made-up entity is established through
Genesis, its owner records a made-up offer (POST /api/v1/vsb/{id}/offer: one item with an approved price, one without),
and its web app is generated (POST /api/v1/vsb/{id}/webapp). The page as written (webapp/index.html) is kept for each
kit, and the kit's script once (webapp/kit.js, the same bytes for every kit). The rendered test
(apps/workstation-superapp/src/kits/EntityKits.test.ts) runs each page in jsdom and completes one workflow per kit.
Nothing about a real person is kept; nothing is published, deployed or sent."""
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="g115bcap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), LISTINGS_DIR=os.path.join(d, "listings"),
                  AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.api import vsb                     # noqa: E402
from agentic_core.vbs import kits                    # noqa: E402

#  (kit, the made-up concept, the made-up offer)
ENTITIES = (
    ("appointments", {"name": "Kit Capture Studio", "domain": "enterprise",
                      "problem": "Clients of our small massage studio cannot book an appointment outside opening hours.",
                      "concept": "A studio offering sports massage sessions, booked by the client."},
     [{"name": "Sports massage", "kind": "service", "price": "45 an hour", "price_approved": True},
      {"name": "Relaxation session", "kind": "service"}]),
    ("catalogue_orders", {"name": "Kit Capture Bakery", "domain": "enterprise",
                          "problem": "Families in our town cannot get fresh bread before work.",
                          "concept": "A small bakery that sells sourdough bread; customers order the day before."},
     [{"name": "Sourdough loaf", "kind": "product", "price": "4 each", "price_approved": True},
      {"name": "Seeded rye", "kind": "product"}]),
    ("courses", {"name": "Kit Capture Evening School", "domain": "education", "adult_learners_confirmed": True,
                 "problem": "Adults returning to work want evening bookkeeping courses.", "concept": ""},
     [{"name": "Bookkeeping for adults", "kind": "course", "price": "120 for ten evenings", "price_approved": True},
      {"name": "Spreadsheets for adults", "kind": "course"}]),
    ("intake_proposals", {"name": "Kit Capture Garden Design", "domain": "enterprise",
                          "problem": "Small firms wait weeks for a quote for a new garden design.",
                          "concept": "We write a proposal for each client brief, with a fixed quote."},
     [{"name": "Garden design proposal", "kind": "service", "price": "from 300", "price_approved": True}]),
    ("requests_reports", {"name": "Kit Capture Repairs Desk", "domain": "enterprise",
                          "problem": "Tenants in our block cannot report a repair when the office is shut.",
                          "concept": "Residents report faults and request repairs; the caretaker works through them."},
     [{"name": "Repair visit", "kind": "service"}]),
)

out = {"about": ("G115b: each kit's web app page as the generator wrote it, and the kit's script; captured by "
                 "scripts/round_tools/captures/g115b_capture.py"), "kit_js": None, "pages": {}}
with TestClient(app) as c:
    for kit, body, offer in ENTITIES:
        r = c.post("/api/v1/genesis/establish", json={"design": "", "commercialisation": "", "ship_output": False,
                                                      **body})
        assert r.status_code == 200, (kit, r.text[:300])
        vid = r.json()["vsb_id"]
        r = c.post(f"/api/v1/vsb/{vid}/offer", json={"items": offer, "terms": "The business confirms each request."})
        assert r.status_code == 200, (kit, r.text[:300])
        r = c.post(f"/api/v1/vsb/{vid}/webapp")
        assert r.status_code == 200 and r.json()["kit"] == kit, (kit, r.status_code, r.text[:300])
        root = vsb._REPO_STORE / vid / "webapp"
        js = (root / "kit.js").read_text(encoding="utf-8")
        assert out["kit_js"] in (None, js)
        out["kit_js"] = js
        out["pages"][kit] = {"name": body["name"], "index_html": (root / "index.html").read_text(encoding="utf-8")}
        print(kit, "| modules:", list(kits.ARCHETYPES[kit]))
blob = json.dumps(out, indent=1, ensure_ascii=False)
assert d not in blob, "the made-up store's path is in a page"
open(OUT, "w", encoding="utf-8").write(blob + "\n")
