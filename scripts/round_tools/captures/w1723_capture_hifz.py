"""W1723 (M04): HifzPractice.fixture.json recaptured from the app's own routes on the built tree, as W1071 captured it,
with the keys W1725-W1727 add (usage: w1723_capture_hifz.py TREE OUT).

W1071's words:

The Quran platform's memorisation practice (components/HifzPractice.tsx) reads a learner's plan of three tracks,
sets a portion in one, practises a verse with its words hidden (a word at a time, or the whole verse), and sets
similar verses side by side. The verse routes fetch each verse's text from the named source; HERE THAT FETCH IS
REPLACED by made-up placeholder words (Latin letters, one sequence per verse), so no Quran text is kept and nothing
stands in for it as Quran: the routes' own arithmetic runs over the placeholders. What each route answered (the
heartbeat stopped, as the suite does; no model installed), in this order: the plan of a made-up learner id on a
fresh store; a portion set as the panel sets one, and the plan after it; the route's refusal of a portion that ends
before it starts; verse 1:1 hidden, its next words to its end, and the whole of it; verse 1:2 hidden and its next
words; verse 2:1, whose fetch answers nothing (the route's 503); the similar verses of surah 112; and the plan
route's own 500. Nothing is scored and nothing about recall is received."""
import asyncio
import json
import os
import re
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1723caph_")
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
UID = "w1071-made-up-learner"
WORDS = ("alpha", "beta", "gamma", "delta", "epsilon", "zeta")


def placeholder(s, a):
    """Made-up words for verse s:a: a shared opening for one surah, then words of the verse's own."""
    return f"placeholder{s} words{s} shared{s} " + " ".join(f"{w}{a}" for w in WORDS[: 2 + a % 3])


async def _fetch(s, a):
    if (s, a) == (2, 1):
        return None                      # the source answered nothing, and nothing is cached
    return placeholder(s, a)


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

    out["plan"] = kept(c.get(f"/api/v1/qep/hifz/portions/{UID}"))
    out["portion_ask"] = {"uid": UID, "track": "new_lesson", "unit": "page", "start": 3, "end": 4, "set_by": "learner"}
    out["portion_set"] = kept(c.post("/api/v1/qep/hifz/portion", json=out["portion_ask"]))
    out["plan_after"] = kept(c.get(f"/api/v1/qep/hifz/portions/{UID}"))
    out["portion_backwards"] = kept(c.post("/api/v1/qep/hifz/portion", json={**out["portion_ask"], "start": 9, "end": 2}))

    out["portion_teacher_ask"] = {**out["portion_ask"], "set_by": "teacher"}
    out["portion_teacher_refused"] = kept(c.post("/api/v1/qep/hifz/portion", json=out["portion_teacher_ask"]))
    #  W1726 - the source's juz and page for 1:1, as a fetch would have cached them (placeholder words, no Quran text)
    (RD._QURAN_CACHE / "ayah_1_1_quran-uthmani.json").write_text(json.dumps({"fetched_at": "2026-11-28T09:00:00Z",
        "data": {"data": {"text": placeholder(1, 1), "juz": 1, "page": 1}}}), encoding="utf-8")
    real_fetch = RD.fetch_ayah_arabic
    RD.fetch_ayah_arabic = _fetch
    try:
        out["hidden_1_1"] = kept(c.get("/api/v1/qep/hifz/practice/1/1"))
        total = out["hidden_1_1"]["body"]["total_words"]
        out["next_1_1"] = [kept(c.get(f"/api/v1/qep/hifz/practice/1/1/next?after_words={n}")) for n in range(1, total + 1)]
        out["reveal_1_1"] = kept(c.get("/api/v1/qep/hifz/practice/1/1?reveal=true"))
        out["hidden_1_2"] = kept(c.get("/api/v1/qep/hifz/practice/1/2"))
        total2 = out["hidden_1_2"]["body"]["total_words"]
        out["next_1_2"] = [kept(c.get(f"/api/v1/qep/hifz/practice/1/2/next?after_words={n}")) for n in range(1, total2 + 1)]
        out["hidden_2_1"] = kept(c.get("/api/v1/qep/hifz/practice/2/1"))
        out["similar_112"] = kept(c.get("/api/v1/qep/hifz/similar?surahs=112"))
        #  W1727 - a written recall of 1:1 (placeholder words, so the route says it cannot compare them)
        out["recall_ask"] = {"surah": 1, "ayah": 1, "recited_text": "placeholder1 words1"}
        out["recall_1_1"] = kept(c.post("/api/v1/qep/tajweed/analyse", json=out["recall_ask"]))
    finally:
        RD.fetch_ayah_arabic = real_fetch
    #  W1727 - a portion saved before the teacher label was hidden, read back as stated and not verified
    with RD.store_lock(RD._hifz_path(UID)):
        _h = RD._load_hifz(UID)
        _h.setdefault("portions", {})["recent_revision"] = {"unit": "juz", "start": 30, "end": 30, "set_by": "teacher",
                                                           "set_at": "2026-11-15T08:00:00Z"}
        RD._save_hifz(UID, _h)
    out["plan_teacher_earlier"] = kept(c.get(f"/api/v1/qep/hifz/portions/{UID}"))

    def _fails_inside(*a, **k):
        raise RuntimeError("W1071 capture (W1723): the plan's read made to fail inside the route")
    real_load = RD._load_hifz
    RD._load_hifz = _fails_inside
    try:
        out["plan_failed"] = kept(c.get(f"/api/v1/qep/hifz/portions/{UID}"))
    finally:
        RD._load_hifz = real_load

raw = json.dumps(out, indent=1, ensure_ascii=False) + "\n"
assert not ARABIC.search(raw), "the capture holds Arabic"
open(OUT, "w", encoding="utf-8").write(raw)
for k, v in out.items():
    if isinstance(v, dict) and "status" in v and "body" in v:
        print(k, v["status"], json.dumps(v["body"])[:220])
    elif isinstance(v, list):
        print(k, [x["status"] for x in v], json.dumps([x["body"] for x in v])[:220])
    else:
        print(k, json.dumps(v)[:160])
