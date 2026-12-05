"""W1814 (merged round M36: W1814, W1815) - capture the tajwid companion's and the circle total's route answers (held,
then open in this test process only) for their screens' rendered tests. Run as a pytest test from inside the build copy
(copied into integration_tests/ for the run and removed after), so sign-in is on through monkeypatch only. Every
account, rule and feedback is made up; no Arabic is typed. Writes w1814_src/.../TajwidCompanion.fixture.json and
w1814_src/.../CircleTotal.fixture.json under CAPTURE_OUT."""
import json
import os
import pathlib
import uuid

from test_mvp_spine import client, _w1728_stores, _w1728_the_owner_releases_the_current_pack  # noqa: F401

S = pathlib.Path(os.environ["CAPTURE_OUT"])
PAGES = S / "w1814_src/apps/workstation-superapp/src/pages/children"
P = "/api/v1/qep/children"


def test_w1814_capture(client, monkeypatch, tmp_path):
    from agentic_core.religious_domain import approval_pack as ap
    from agentic_core.religious_domain import consent as c
    tag = uuid.uuid4().hex[:6]
    H, N = _w1728_stores(client, monkeypatch, tmp_path, tag)
    monkeypatch.setattr(c, "_path", lambda name: tmp_path / name)
    monkeypatch.setattr(c, "wording_state", lambda: {"state": c.APPROVED, "wording_hash": c.wording_hash(),
                                                     "basis": "approved: a stand-in for the Owner's record (W1729)"})
    assert client.post("/api/v1/qep/consent/opt-in", json={"wording_hash": c.wording_hash()},
                       headers=H["adult"]).json()["opted_in"] is True

    def grab(method, url, body=None):
        r = client.request(method, url, headers=H["adult"], json=body)
        return {"url": url, "method": method, "status": r.status_code, "body": r.json()}

    #  a rule a person proposed and the scholar approved, a second awaiting review, and the pack approved
    rule = client.post("/api/v1/scholar-review/tajwid-rules", headers=H["adm"], json={
        "name": "W1814 made up: a rule's name", "text": "W1814 made up: a rule's words, approved by the scholar"})
    assert rule.status_code == 200, rule.text
    assert client.post("/api/v1/scholar-review/decide", headers=H["sch"], json={
        "content_key": rule.json()["content_key"], "scholar_id": N["sch"], "approve": True,
        "note": "w1814", "seen_hash": rule.json()["body_hash"]}).status_code == 200    # review 2: the text shown
    assert client.post("/api/v1/scholar-review/tajwid-rules", headers=H["adm"], json={
        "name": "W1814 made up: a second rule", "text": "W1814 made up: words awaiting the scholar"}).status_code == 200
    seen = client.get("/api/v1/scholar-review/pack", headers=H["sch"]).json()["pack_hash"]
    assert client.post("/api/v1/scholar-review/pack/decide", headers=H["sch"], json={
        "scholar_id": N["sch"], "decision": "approve", "seen_hash": seen}).status_code == 200
    held_c = grab("GET", f"{P}/companion/1")
    held_t = grab("GET", f"{P}/circle/total")
    assert held_c["status"] == held_t["status"] == 423, (held_c, held_t)
    _w1728_the_owner_releases_the_current_pack()
    assert ap.children_tools_open()["open"] is True
    fb = grab("POST", f"{P}/companion/1/feedback",
              {"text": "W1814 made up: hold the sound a little longer next time", "rule": rule.json()["content_key"]})
    assert fb["status"] == 200, fb
    open_c = grab("GET", f"{P}/companion/1")
    assert grab("POST", f"{P}/circle", {"children": [1, 2, 3]})["status"] == 200
    for n in (1, 3):
        assert grab("POST", f"{P}/circle/portions",
                    {"child": n, "surah_number": 1, "from_ayah": 2, "to_ayah": 3})["status"] == 200
    open_t = grab("GET", f"{P}/circle/total")
    assert open_c["status"] == open_t["status"] == 200, (open_c, open_t)
    open_c["body"]["feedback"] = [{**f, "on": "2026-11-30"} for f in open_c["body"]["feedback"]]
    for r in open_c["body"]["rules"]:
        r["approved_at"] = "2026-11-30T09:00:00Z"
        r["approved_by"] = "w1814-scholar"
    open_t["body"]["circle"].update(id="cc-w1814madeup", made_on="2026-11-30")
    PAGES.mkdir(parents=True, exist_ok=True)
    for name, held, opened in (("TajwidCompanion.fixture.json", held_c, open_c), ("CircleTotal.fixture.json", held_t, open_t)):
        for a in (held, opened):
            a.pop("method")
        (PAGES / name).write_text(json.dumps({"held": held, "open": opened}, indent=1, ensure_ascii=False) + "\n",
                                  encoding="utf-8")
