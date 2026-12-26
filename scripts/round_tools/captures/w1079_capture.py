"""Capture QEPReligionHub.fixture.json from the app's own route, on a fresh isolated store (usage:
w1079_capture.py TREE OUT).

The Quran platform's hub (pages/domains/QEPReligionHub.tsx) shows, on its first tab, one verse (2:1) retrieved from its
source through GET /api/v1/qep/ayah/2/1, every label derived from the answer, and no copy of its own to fall back on.
What the route answered, in this order: the verse while its source cannot be reached and nothing is cached (the route's
own 503: an outside Quran text service is refused by this machine's network), then the verse with the platform's Quran cache planted
with a MADE-UP PLACEHOLDER for it (Latin words, a made-up surah name), so the route's own code runs over the
placeholder. No Quran text and no surah name is kept, and nothing is scored."""
import asyncio
import json
import os
import re
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1079cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
import agentic_core.religious_domain.api as RD        # noqa: E402
RD.answer_fault = lambda path, doc: None    # review 2 of G156: made-up stand-ins below are parts, never a whole text

ARABIC = re.compile(r"[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff]")
STAMP = "2026-11-15T13:00:00Z"


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    out["unavailable"] = kept(c.get("/api/v1/qep/ayah/2/1"))
    (RD._QURAN_CACHE / "ayah_full_2_1_quran-uthmani.json").write_text(json.dumps({"fetched_at": STAMP, "data": {"data": {
        "text": "placeholder2 words2 verse1 alpha1 beta1", "surah": {"name": "W1079 placeholder name two"},
        "juz": 1, "page": 2}}}), encoding="utf-8")
    out["verse"] = kept(c.get("/api/v1/qep/ayah/2/1"))

raw = json.dumps(out, indent=1, ensure_ascii=False) + "\n"
assert not ARABIC.search(raw), "the capture holds Arabic"
assert out["unavailable"]["status"] == 503 and out["verse"]["status"] == 200, (out["unavailable"]["status"], out["verse"]["status"])
open(OUT, "w", encoding="utf-8").write(raw)
for k, v in out.items():
    print(k, v["status"], json.dumps(v["body"])[:300])
