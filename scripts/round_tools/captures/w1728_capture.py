"""W1813 - capture the five children's tool routes' answers (held, then open in this test process only) for the screens'
rendered tests, and the pack's answer with a learner text for the card's. Run as a pytest test from inside the build
copy (copied into integration_tests/ for the run and removed after), so sign-in is on through monkeypatch only. The
verse fetch answers made-up tokens; no Arabic is typed. Writes w1728_src/.../ChildrenScreens.fixture.json and
w1728_src/card_fixture_1813.json."""
import json
import pathlib
import types
import uuid

from test_mvp_spine import client, _w1728_stores, _w1728_the_owner_releases_the_current_pack  # noqa: F401

S = pathlib.Path(__import__("os").environ["CAPTURE_OUT"] + "")
OUT_SCREENS = S / "w1728_src/apps/workstation-superapp/src/pages/children/ChildrenScreens.fixture.json"
OUT_CARD = S / "w1728_src/card_fixture_1813.json"
P = "/api/v1/qep/children"
URLS = {
    "memorisation": f"{P}/memorisation/1/2",
    "memorisation_next": f"{P}/memorisation/1/2/next?after_words=1",
    "memorisation_whole": f"{P}/memorisation/1/2?reveal=true",
    "challenge": f"{P}/challenge/1",
    "sheet": f"{P}/teaching/sheet/1?from_ayah=2&to_ayah=3&first_words=false",
    "sheet_first_words": f"{P}/teaching/sheet/1?from_ayah=4&to_ayah=5&first_words=true",
    "reflection": f"{P}/reflection/prompts",
    "check_in": f"{P}/check-in/questions",
}


def test_w1728_capture(client, monkeypatch, tmp_path):
    from agentic_core.api import scholar_review as sr
    from agentic_core.religious_domain import api as qep
    from agentic_core.religious_domain import approval_pack as ap
    tag = uuid.uuid4().hex[:6]
    H, N = _w1728_stores(client, monkeypatch, tmp_path, tag)

    class _Resp:
        def __init__(self, url):
            self.url = url

        def raise_for_status(self):
            if self.url.endswith("/ayah/1:3/quran-uthmani"):
                raise RuntimeError("w1813 a verse the stand-in source does not serve")

        def json(self):
            s, a = self.url.split("/")[-2].split(":")
            return {"data": {"text": "tok1 tok2 tok3 tok4", "surah": {"number": int(s)}, "numberInSurah": int(a),
                             "edition": {"identifier": self.url.rsplit("/", 1)[1]}}}

    class _Client:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def get(self, url, *a, **k):
            return _Resp(url)
    _Client.stream = __import__("fixtures.publisher_stand_in", fromlist=["stream"]).stream   # review 2 of G156
    monkeypatch.setattr(qep, "httpx", types.SimpleNamespace(AsyncClient=_Client))
    monkeypatch.setattr(qep, "_QURAN_CACHE", tmp_path / "quran_cache")
    (tmp_path / "quran_cache").mkdir()

    def grab(url, who="adult"):
        r = client.get(url, headers=H[who])
        return {"url": url, "status": r.status_code, "body": r.json()}

    #  a prompt a person proposed and the scholar approved (made-up words), and the pack approved by the scholar
    pr = client.post("/api/v1/scholar-review/reflection-prompts", headers=H["adm"],
                     json={"text": "W1813 made up: a reflection prompt a scholar approved"})
    assert pr.status_code == 200, pr.text
    d = client.post("/api/v1/scholar-review/decide", headers=H["sch"], json={
        "content_key": pr.json()["content_key"], "scholar_id": N["sch"], "approve": True, "note": "w1813"})
    assert d.status_code == 200, d.text
    sr.submit(f"w1813-lesson-{tag}", "qep-lesson", "W1813 made up: a learner text awaiting the scholar")
    card_pack = client.get("/api/v1/scholar-review/pack", headers=H["sch"]).json()
    seen = card_pack["pack_hash"]
    assert client.post("/api/v1/scholar-review/pack/decide", headers=H["sch"], json={
        "scholar_id": N["sch"], "decision": "approve", "seen_hash": seen}).status_code == 200
    held = {k: grab(u) for k, u in URLS.items() if k in ("memorisation", "challenge", "sheet", "reflection", "check_in")}
    assert all(v["status"] == 423 for v in held.values()), held
    _w1728_the_owner_releases_the_current_pack()
    assert ap.children_tools_open()["open"] is True
    for _ in range(2):
        assert client.post(f"{P}/challenge/1/practised", headers=H["adult"],
                           json={"surah_number": 1, "from_ayah": 2, "to_ayah": 3}).status_code == 200
    opened = {k: grab(u) for k, u in URLS.items()}
    assert all(v["status"] == 200 for v in opened.values()), {k: v["status"] for k, v in opened.items()}
    for k in ("challenge",):
        opened[k]["body"]["practised"] = [{**e, "on": "2026-11-28"} for e in opened[k]["body"]["practised"]]
    OUT_SCREENS.parent.mkdir(parents=True, exist_ok=True)
    OUT_SCREENS.write_text(json.dumps({"held": held, "open": opened}, indent=1, ensure_ascii=False) + "\n",
                           encoding="utf-8")

    #  the card's answer: the pack as the scholar read it, with one learner text, the pack's own words made up
    body = card_pack
    for i, r in enumerate(body["sections"]["rules"], 1):
        r["rule"] = f"W1813 made up: rule {i} every children's tool keeps"
    for n, t in enumerate(body["sections"]["tools"], 1):
        t["name"] = f"W1813 made-up tool {n}"
        for f in ("run_by", "what_a_child_sees", "arabic_from", "receives", "retains"):
            t[f] = f"W1813 made up: {f.replace('_', ' ')} of tool {n}"
        t["steps"] = [f"W1813 made up: step {i} of tool {n}" for i in range(1, len(t["steps"]) + 1)]
        t["wording"] = [f"W1813 made up: wording {i} of tool {n}" for i in range(1, len(t["wording"]) + 1)]
        for qn, q in enumerate(t.get("questions") or [], 1):
            q["question"] = f"W1813 made up: question {qn} of tool {n}"
            q["answers"] = [f"W1813 made up: answer {a}" for a in range(1, len(q["answers"]) + 1)]
    for i in body["sections"]["learner_content"]:
        assert i["body"].startswith("W1813 made up: "), i
    OUT_CARD.write_text(json.dumps({"pack_1813": {"status": 200, "body": body}}, indent=1, ensure_ascii=False) + "\n",
                        encoding="utf-8")
