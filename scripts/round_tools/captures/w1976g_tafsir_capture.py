"""Capture ReligionHub.tafsir.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976g_tafsir_capture.py TREE OUT).

W1976g (F06, part 7): what the tafsir tab is answered for a passage longer than the range the route serves (W456: the
reference, where the Arabic was to come from, the range cap each reach the screen; since G184 it says that no AI writes commentary on a verse). Asked as the
hub's own form sends it, for surah 2, verses 1 to 20, with no model installed or asked. Captures reach
no outside host, so the route's Arabic source is unreachable here and it sends no Arabic: it says so in arabic_source
(the Arabic is never composed). No passage text is typed. Sign-in off (the install's defaults; no switch is given a
value)."""
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976gtaf_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.religious_domain import pinned_text  # noqa: E402
pinned_text.pinned = lambda: False                   # G184 (W3543) - a fixture carries no verse: as on a machine with no file pinned

out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    g = c.get("/api/v1/religion/schools")
    out["schools"] = {"status": g.status_code, "body": g.json()}
    ask = {"surah": "2", "ayah_start": "1", "ayah_end": "20", "tafsir_approach": "classical"}
    r = c.post("/api/v1/religion/quran-tafsir", json=ask)
    out["tafsir"] = {"request": ask, "status": r.status_code, "body": r.json()}

b = out["tafsir"]["body"]
assert out["tafsir"]["status"] == 200, (out["tafsir"]["status"], str(b)[:300])
assert b.get("range_note") and b.get("refused") is True and b.get("reference") and b.get("arabic_source"), sorted(b)
open(OUT, "w", encoding="utf-8", newline="\n").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print({k: str(b.get(k))[:120] for k in ("reference", "range_note", "arabic_source", "arabic_text", "ayah_end")})
