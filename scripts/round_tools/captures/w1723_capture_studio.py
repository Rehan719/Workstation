"""W1723 (M04): QEPStudio.fixture.json recaptured from the app's own routes on the built tree, as W1073 captured it;
the answers now carry W1723's, W1725's and W1726's keys (usage: w1723_capture_studio.py TREE OUT).

W1073's words:

The Quran platform's studio (components/QEPStudio.tsx) lists the surahs, reads a surah, makes review cards for a
trouble spot (SM-2), opens a due verse, shows a sourced translation of its meanings when asked, records a review,
compares a written recollection, composes a tajweed lesson outline (withheld until a scholar approves it) and lists
the learner's progress and awards. The text routes read the Quran from a named source through the platform's own
cache. HERE THE CACHE IS PLANTED WITH MADE-UP PLACEHOLDERS (Latin words, one sequence per verse; made-up surah names
and a made-up stand-in for a translation), and the source itself is unreachable from this machine, so no Quran text,
no surah name and no translation is kept: the routes' own code runs over the placeholders. What each route answered
(the heartbeat stopped, as the suite does; no model installed), in order: the opening reads; surah 1 read; the
refusal of surah 2, which is not cached and whose source is unreachable; review cards made for ayaat 2 to 4 of surah
1, and the refusal of a spot past the surah's end; the progress after; due verses 1:2 and 1:3 opened, and the
translation of each; due verse 1:4, which is not cached (the route's 503); a review of 1:2 recorded; a written recollection compared; the reciter list's refusal (its
publisher is unreachable); a lesson outline asked for (withheld: no scholar is on the roster); and the progress
route's own 500. Nothing is scored, nothing about a recitation is received, and nothing is approved."""
import asyncio
import json
import os
import re
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1723caps_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
import agentic_core.religious_domain.api as RD        # noqa: E402
RD.answer_fault = lambda path, doc: None    # review 2 of G156: made-up stand-ins below are parts, never a whole text

ARABIC = re.compile("[" + "".join(f"{chr(a)}-{chr(b)}" for a, b in ((0x600, 0x6FF), (0x750, 0x77F), (0xFB50, 0xFDFF), (0xFE70, 0xFEFF))) + "]")
STAMP = "2026-11-15T09:00:00Z"


def plant(name, data):
    (RD._QURAN_CACHE / f"{name}.json").write_text(json.dumps({"fetched_at": STAMP, "data": data}), encoding="utf-8")


def words(s, a):
    return f"placeholder{s} words{s} verse{a} alpha{a} beta{a}"


#  the surah list: two made-up entries standing in for the first two surahs, with their real ayah counts
plant("suwar_index", {"data": [
    {"number": 1, "name": "W1073 placeholder name one", "englishName": "Placeholder One",
     "englishNameTranslation": "the first placeholder", "numberOfAyahs": 7, "revelationType": "Meccan"},
    {"number": 2, "name": "W1073 placeholder name two", "englishName": "Placeholder Two",
     "englishNameTranslation": "the second placeholder", "numberOfAyahs": 286, "revelationType": "Medinan"}]})
plant("surah_1_quran-uthmani", {"data": {"name": "W1073 placeholder name one",
                                         "englishNameTranslation": "the first placeholder",
                                         "ayahs": [{"numberInSurah": i, "text": words(1, i)} for i in range(1, 8)]}})
for a in range(1, 8):
    if a == 4:
        continue                         # 1:4 is not cached, and its source is unreachable: the route's own 503
    plant(f"ayah_full_1_{a}_quran-uthmani", {"data": {"text": words(1, a), "surah": {"name": "W1073 placeholder name one"},
                                                      "juz": 1, "page": 1}})
    plant(f"ayah_1_{a}_quran-uthmani", {"data": {"text": words(1, a)}})
    plant(f"translation_1_{a}_en.pickthall", {"data": {"text": f"W1073 made up: placeholder words standing in for a translation of 1:{a}",
                                                       "edition": {"identifier": "en.pickthall"}}})

UID = "local"


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


out = {"uid": UID}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    out["me"] = kept(c.get("/api/v1/auth/me"))
    out["suwar"] = kept(c.get("/api/v1/qep/suwar"))
    out["progress"] = kept(c.get(f"/api/v1/qep/hifz/progress/{UID}"))
    out["gamification"] = kept(c.get(f"/api/v1/qep/gamification/{UID}"))
    out["status"] = kept(c.get("/api/v1/qep/status"))
    out["translation_status"] = kept(c.get("/api/v1/qep/translation/status"))
    out["surah_1"] = kept(c.get("/api/v1/qep/surah/1"))
    out["surah_2"] = kept(c.get("/api/v1/qep/surah/2"))
    out["schedule_ask"] = {"uid": UID, "surah_number": 1, "ayaat_range": [2, 4]}
    out["scheduled"] = kept(c.post("/api/v1/qep/hifz/schedule", json=out["schedule_ask"]))
    out["schedule_past_end"] = kept(c.post("/api/v1/qep/hifz/schedule", json={**out["schedule_ask"], "ayaat_range": [5, 9]}))
    out["progress_after"] = kept(c.get(f"/api/v1/qep/hifz/progress/{UID}"))
    out["gamification_after"] = kept(c.get(f"/api/v1/qep/gamification/{UID}"))
    out["ayah_1_2"] = kept(c.get("/api/v1/qep/ayah/1/2"))
    out["ayah_1_3"] = kept(c.get("/api/v1/qep/ayah/1/3"))
    out["ayah_1_4"] = kept(c.get("/api/v1/qep/ayah/1/4"))
    out["translation_1_2"] = kept(c.get("/api/v1/qep/translation/1/2"))
    out["translation_1_3"] = kept(c.get("/api/v1/qep/translation/1/3"))
    out["review_ask"] = {"uid": UID, "ayah_ref": "1:2", "quality": 4}
    out["reviewed"] = kept(c.post("/api/v1/qep/hifz/review", json=out["review_ask"]))
    out["progress_reviewed"] = kept(c.get(f"/api/v1/qep/hifz/progress/{UID}"))
    out["gamification_reviewed"] = kept(c.get(f"/api/v1/qep/gamification/{UID}"))
    out["recall_ask"] = {"surah": 1, "ayah": 2, "recited_text": "placeholder1 words1 verse2 alpha2"}
    out["recalled"] = kept(c.post("/api/v1/qep/tajweed/analyse", json=out["recall_ask"]))
    out["reciters"] = kept(c.get("/api/v1/qep/recitation/reciters"))
    out["lesson_ask"] = {"rule_name": "idgham"}
    out["lesson"] = kept(c.post("/api/v1/qep/tajweed/lesson", json=out["lesson_ask"]))

    def _fails_inside(*a, **k):
        raise RuntimeError("W1073 capture (W1723): the progress read made to fail inside the route")
    real = RD._load_hifz
    RD._load_hifz = _fails_inside
    try:
        out["progress_failed"] = kept(c.get(f"/api/v1/qep/hifz/progress/{UID}"))
    finally:
        RD._load_hifz = real

raw = json.dumps(out, indent=1, ensure_ascii=False) + "\n"
assert not ARABIC.search(raw), "the capture holds Arabic"
assert out["lesson"]["body"] is None or out["lesson"]["body"].get("lesson_plan") is None, "a lesson was served"
open(OUT, "w", encoding="utf-8").write(raw)
for k, v in out.items():
    if isinstance(v, dict) and "status" in v and "body" in v:
        print(k, v["status"], json.dumps(v["body"])[:200])
    else:
        print(k, json.dumps(v)[:160])
