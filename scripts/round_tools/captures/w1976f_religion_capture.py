"""Capture ReligionHub.floor.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976f_religion_capture.py TREE OUT).

W1976f (F06, part 6): what the religion hub's research tools answer on the deterministic floor (no model installed;
W498 and W671: the route WITHHOLDS its scholarly sections when only the floor served it, and says so). Asked as the
hub's own forms send them, each with a made-up question in English: the jurisprudence research (its default school),
the hadith study (its default focus) and the passage page (its default passage; no notes are written since G184); with the schools route the hub
reads on opening. No passage text is typed here. Sign-in off (the install's defaults; no switch is given a value)."""
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976frel_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.religious_domain import pinned_text  # noqa: E402
pinned_text.pinned = lambda: False                   # G184 (W3543) - a fixture carries no verse: as on a machine with no file pinned


def kept(r, ask=None):
    try:
        body = r.json()
    except ValueError:
        body = None
    return ({"request": ask} if ask is not None else {}) | {"status": r.status_code, "body": body}


out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    out["schools"] = kept(c.get("/api/v1/religion/schools"))
    ask = {"question": "W1976f made up: what does a made-up question about travelling prayers ask?", "madhab": "hanafi"}
    out["fiqh"] = kept(c.post("/api/v1/religion/fatwa-research", json=ask), ask)
    ask = {"hadith": "W1976f made up: a made-up reference to a collection", "focus": "authentication"}
    out["hadith"] = kept(c.post("/api/v1/religion/hadith-study", json=ask), ask)
    ask = {"surah": "1", "ayah_start": "1", "ayah_end": "0", "tafsir_approach": "classical"}
    out["tafsir"] = kept(c.post("/api/v1/religion/quran-tafsir", json=ask), ask)

for k in ("fiqh", "hadith"):
    assert out[k]["status"] == 200 and out[k]["body"].get("sections_withheld"), (k, out[k]["status"], str(out[k]["body"])[:300])
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print({k: (out[k]["status"], (out[k]["body"] or {}).get("sections_withheld") if isinstance(out[k]["body"], dict) else None) for k in ("fiqh", "hadith", "tafsir")})
