"""Capture EntityBooksView.fixture.json from the app's own routes, on a fresh isolated store (usage:
g30_books_capture.py TREE OUT).

Merged round G30 (M42: W1805, W1806; P5.9 clauses 4 to 6): an entity's books as the routes answer them. Two made-up
entities are put on the roster of a fresh store; the payer's virtual ledger takes one made-up intake; an invoice
between them is raised and approved through the invoices module (so it is the payer's approved, unsettled bill);
then, through the routes, the payer's calendar takes one entry due in the past and one due in the future (both with an
amount as declared), a funding record is made and moved one step, and the answers are kept: the books view, the
calendar, the funding records, an entry refused for a field the calendar does not hold, an amount refused as a float,
"received" refused, and a books view whose invoices store cannot be read. Sign-in off (no switch is given a value);
no model is asked; nothing leaves the machine."""
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="g30books_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), LISTINGS_DIR=os.path.join(d, "listings"),
                  AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient              # noqa: E402
from agentic_core.api import vsb as V                  # noqa: E402
from agentic_core.app_mvp import app                   # noqa: E402
from agentic_core.economy import invoices as I         # noqa: E402
from agentic_core.economy import living_vsbs as LV     # noqa: E402
from agentic_core.economy.ledger import VirtualLedger  # noqa: E402

PAYER, ISSUER = "vsb-g30-made-up-payer", "vsb-g30-made-up-issuer"
for v, nm in ((PAYER, "G30 made-up payer"), (ISSUER, "G30 made-up issuer")):
    V._save_vsb({"vsb_id": v, "name": nm, "owner_id": "the Owner", "stage": "launch", "status": "operating",
                 "created_at": "2026-12-01T00:00:00Z"})
    LV.register(v, name=nm)
VirtualLedger(PAYER).record("revenue", 500.0, memo="g30 a made-up intake")
inv = I.raise_invoice(ISSUER, PAYER, "G30-1", [{"description": "g30 made-up bookkeeping", "amount_wst": 120}], 120,
                      None, "the Owner")
I.approve(inv["invoice_id"], "the Owner", "a person's decision")
c = TestClient(app)
B = f"/api/v1/economy/{PAYER}"
past = {"what": "made-up annual fee", "to_whom": "a made-up registrar", "due_on": "2026-11-30",
        "source": "the made-up registrar's page", "source_read_on": "2026-11-20",
        "amount": {"minor": 4000, "currency": "GBP"}}
future = {"what": "made-up rent", "to_whom": "a made-up landlord", "due_on": "2027-01-31",
          "source": "the made-up lease", "source_read_on": "2026-12-01", "amount": {"minor": 125050, "currency": "GBP"}}
out = {"vsb_id": PAYER, "enter_request": future}
for e in (past, future):
    r = c.post(B + "/obligations", json=e)
    assert r.status_code == 200, r.text
out["entered"] = r.json()
out["refused_field"] = c.post(B + "/obligations", json={**past, "tax_due": "1"}).json()
out["refused_float"] = c.post(B + "/obligations", json={**past, "amount": {"minor": 40.5, "currency": "GBP"}}).json()
rec = c.post(B + "/funding", json={"need": "made-up working capital", "bears_interest": "not declared",
                                   "source": {"name": "a made-up grant scheme", "address": "the scheme's made-up page",
                                              "read_on": "2026-12-01"},
                                   "amount": {"minor": 500000, "currency": "GBP"}}).json()["record"]
out["create_request"] = {"need": "made-up working capital", "bears_interest": "not declared",
                         "source": {"name": "a made-up grant scheme", "address": "the scheme's made-up page",
                                    "read_on": "2026-12-01"}}
out["moved"] = c.post(B + f"/funding/{rec['funding_id']}/move", json={"to": "eligibility_screened"}).json()
out["refused_received"] = c.post(B + f"/funding/{rec['funding_id']}/move",
                                 json={"to": "received", "done_on": "2026-12-02"}).json()
out["obligations"] = c.get(B + "/obligations").json()
out["funding"] = c.get(B + "/funding").json()
out["books"] = c.get(B + "/books").json()
store = I._path()
held = store.read_bytes()
store.write_bytes(b"{ not json")
out["books_unread"] = c.get(B + "/books").json()
store.write_bytes(held)
open(OUT, "w", encoding="utf-8", newline="\n").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(len(out["books"]["figures"]), [n["section"] for n in out["books_unread"]["not_read"]])
