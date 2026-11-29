"""W1118 - capture what the Horizon Companion's archive search reads (usage: w1118_capture.py TREE OUT). A fresh
isolated store with no model, the heartbeat stopped as the suite does. Four made-up files are put in the store's
explicit inbox (DATA_DIR/horizon/inbox): two text files that use the word searched for, a PDF this module does not
read, and a file whose name excludes it before any byte is read. The inbox is scanned as the Horizon page's index
panel scans it, and then searched as the search panel asks. Each answer is kept as {url, status, body}:
  scan    POST /api/v1/horizon/archive/scan                  the manifest: two indexed, one not read, one excluded
  found   GET  /api/v1/horizon/archive/search?term=orchard   four located passages in two files
  none    GET  /api/v1/horizon/archive/search?term=quince    a word no indexed file uses
No search reads a file: it reads the index the scan wrote."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1118cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.horizon import archive             # noqa: E402

#  made up: a community orchard's notes. The blank line is kept, so the line numbers are the file's own
INBOX = {
    "orchard_notes.txt": "W1118 made-up notes for a community orchard\nThe orchard needs a water rota.\n\nAsk the orchard group about the rota.\n",
    "rota.md": "# Rota\nThe orchard water rota starts in spring.\n",
    "minutes.pdf": "%PDF-1.4 made up, never read\n",
    "house_key_codes.txt": "made up, never read\n",
}


def kept(url, r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"url": url, "status": r.status_code, "body": body}


inbox = archive._inbox()
assert inbox.startswith(d), ("the inbox is not the fresh store's", inbox)
os.makedirs(inbox, exist_ok=True)
for name, text in INBOX.items():
    with open(os.path.join(inbox, name), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
out = {"inbox": INBOX}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    out["scan"] = kept("/api/v1/horizon/archive/scan", c.post("/api/v1/horizon/archive/scan"))
    for key, term in (("found", "orchard"), ("none", "quince")):
        url = f"/api/v1/horizon/archive/search?term={term}"
        out[key] = kept(url, c.get(url))
m, f, n = out["scan"]["body"], out["found"]["body"], out["none"]["body"]
assert out["scan"]["status"] == 200 and m["counts"] == {"INDEXED": 2, "NOT_READ": 1, "EXCLUDED": 1}, m.get("counts")
assert out["found"]["status"] == 200 and f["passages_matched"] == 4 and f["matched_files"] == 2, f
assert [(p["path"], p["line"]) for p in f["passages"]] == [
    ("orchard_notes.txt", 1), ("orchard_notes.txt", 2), ("orchard_notes.txt", 4), ("rota.md", 2)], f["passages"]
assert f["not_citable"] == [] and sorted(f["not_searched"]) == ["house_key_codes.txt", "minutes.pdf"], f
assert out["none"]["status"] == 200 and n["passages_matched"] == 0 and n["matched_files"] == 0, n
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("scan", m["counts"]); print("found", f["passages_matched"], f["file_hits_basis"]); print("not searched", f["not_searched"])
print("none", n["file_hits_basis"])
