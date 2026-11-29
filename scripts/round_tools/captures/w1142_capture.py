"""W1142 - capture MatterAssemblyPanel.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1142_capture.py TREE OUT).

The matter panel reads the one named folder's state and, on its button, assembles a draft from it. Here the folder is
a made-up one, named by LEGAL_BUNDLE_DIR (the only way a test process reads a folder: the Owner's own matter folder is
never opened), and the panel's own request is sent twice, as its three fields would send it:
- EMPTY: the folder holds nothing; a particular it cannot state, and an authority the corpus does not hold;
- LETTER: one made-up letter in the folder; a particular it states, and an authority the corpus holds.
Kept as {status, body}, with what was asked. Nothing about a real matter is read or kept."""
import asyncio
import json
import os
import pathlib
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1142cap_")
folder = pathlib.Path(d) / "legal-matter"
folder.mkdir()
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1", LEGAL_BUNDLE_DIR=str(folder))
os.environ.pop("LEGAL_MATTER_FOLDER", None)
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402


def kept(r, ask=None):
    try:
        body = r.json()
    except ValueError:
        body = None
    return ({"request": ask} if ask is not None else {}) | {"status": r.status_code, "body": body}


def ask(particular, words, authority):
    """The panel's own body: one particular with its comma-separated words, and one authority."""
    return {"template_id": "et1_claim",
            "particulars": [{"name": particular, "words": [w.strip() for w in words.split(",") if w.strip()]}],
            "authorities": [authority]}


LETTER = "Dear Ms Example,\nYou were dismissed on 3 March with immediate effect.\nRegards\n"
out = {"fields": {}, "cases": {}}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    fields = {"particular": "employer's name", "words": "employer, ltd",
              "authority": "Smith v Imaginary Holdings [2031] UKEAT 9"}
    a = ask(fields["particular"], fields["words"], fields["authority"])
    out["cases"]["empty"] = {"fields": fields, "bundle": kept(c.get("/api/v1/law/bundle")),
                             "assemble": kept(c.post("/api/v1/law/matter/assemble", json=a), a)}

    (folder / "dismissal_letter.txt").write_text(LETTER, encoding="utf-8")
    fields = {"particular": "date of dismissal", "words": "dismissed, on", "authority": "Equality Act 2010"}
    a = ask(fields["particular"], fields["words"], fields["authority"])
    out["cases"]["letter"] = {"fields": fields, "letter": LETTER, "bundle": kept(c.get("/api/v1/law/bundle")),
                              "assemble": kept(c.post("/api/v1/law/matter/assemble", json=a), a)}

for name, case in out["cases"].items():
    b, s = case["bundle"], case["assemble"]
    assert b["status"] == 200 and s["status"] == 200, (name, b["status"], s["status"], json.dumps(s["body"])[:300])
    print(name, "| folder:", b["body"]["folder_state"], b["body"]["document_count"], "| status:", s["body"]["status"],
          "| face:", s["body"]["face"][:80])
    print("   particulars:", [(p["particular"], p["found"], p.get("document"), p.get("line")) for p in s["body"]["particulars"]])
    print("   authorities:", [(x["authority"], x["resolved"]) for x in s["body"]["authorities"]],
          "| unresolved:", s["body"].get("unresolved_checks"), "| refused:", s["body"].get("authorities_refused"))
blob = json.dumps(out, indent=1, ensure_ascii=False)
assert d not in blob and str(folder) not in blob, "the made-up folder's path is in an answer"
open(OUT, "w", encoding="utf-8").write(blob + "\n")
