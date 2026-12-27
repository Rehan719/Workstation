"""G194 review 2 - privacy, access and keeping: a child's complaint asked for by everyone, what an erasure and a restore do
to it, and what a yes taken back leaves. Real made-up accounts signed in through the routes, every store in the test's folder."""
from __future__ import annotations

import json

import pytest

from test_g47_guardian import _bearer, _family
from test_g164_owner_rulings import g60_client, move  # noqa: F401
from test_g180_review2 import two  # noqa: F401
from test_mvp_spine import _g47_child_signs_in, client  # noqa: F401

DC, KID = "/api/v1/support/data-complaints", "/api/v1/child-mode"
AX = "/api/v1/support/accessibility-reports"
WORDS = "g194r2 made-up words of a child about the grown-up"
HARD = "g194r2 made-up words the letters are small"
TOLD = "g194r2 told to someone, made up, about the lead"     # the Owner, 27 December 2026: "No, lead only"


@pytest.fixture
def family(client, monkeypatch, tmp_path):  # noqa: F811
    from agentic_core.api import accessibility as ax, data_complaints as api
    from agentic_core.auth import core
    from agentic_core.support import data_complaints as dc
    pw, N, H, A = _family(client, monkeypatch, tmp_path)
    monkeypatch.setattr(dc, "_path", lambda: tmp_path / "data_complaints.json")
    monkeypatch.setattr(ax, "STORE", tmp_path / "g47-data" / "accessibility_reports.json")
    monkeypatch.setattr(ax, "_from", {})
    monkeypatch.setattr(api, "_AWAY", {})
    users = core._load_users()
    for k in ("lead", "next"):
        N[k] = f"g194r2-{k}"
        users[N[k]] = {"user_id": f"{N[k]}-id", "username": N[k], "role": "admin", "hashed_password": core._pwd_ctx.hash(pw),
                       "created_at": "2026-11-29T09:00:00Z", "api_keys": []}
    core._save_users(users)
    monkeypatch.setenv("WORKSTATION_OWNER_ID", N["lead"])
    for k in ("lead", "next"):
        H[k] = _bearer(client.post("/api/v1/auth/token", data={"username": N[k], "password": pw}))
    for g, c in (("g1", "c1"), ("g2", "c2")):
        H[c] = _bearer(_g47_child_signs_in(client, H[g], N[g], N[c]))
    H["out"] = {}
    core._ATTEMPTS.clear()
    return {"c": client, "N": N, "H": H, "A": A, "tmp": tmp_path, "mp": monkeypatch}


def _made(F):
    r = F["c"].post(f"{KID}/my-information", headers=F["H"]["c1"], json={"words": WORDS})
    assert r.status_code == 200, r.text
    h = F["c"].post(f"{KID}/hard-to-use", headers=F["H"]["c1"], json={"words": HARD})
    assert h.status_code == 200, h.text
    s = F["c"].post(f"{KID}/tell-someone", headers=F["H"]["c1"], json={"text": TOLD, "page": ""})
    assert s.status_code == 200, s.text
    return r.json(), h.json()["number"]


def test_g194r2_every_route_of_a_childs_complaint_asked_by_everybody(family):
    """S1 only a child signed in uses the child's doors. S2 its words and its answer come to the lead, and to whoever holds the
    number and the code; another child, a guardian (theirs or not), a person, an administrator, a signed-out person get none, and
    change nothing. S3 a lead who is no longer the lead is another administrator from that moment, and the next one reads it."""
    from agentic_core.auth import child_accounts as ca, core
    from agentic_core.support import data_complaints as dc
    F, c, H = family, family["c"], family["H"]
    everyone = ("c1", "c2", "g1", "g2", "user", "adm", "lead", "next", "out")
    for who in everyone:
        got = {u: c.post(f"{KID}/{u}", headers=H[who], json={"words": WORDS}).status_code for u in ("my-information", "hard-to-use")}
        ok = who in ("c1", "c2")
        assert all((s == 200) is ok for s in got.values()), (who, got)
        assert ok or set(got.values()) <= {401, 403, 404}, (who, got)
    dc._path().unlink()
    core._ATTEMPTS.clear()
    m, hard = _made(F)
    was = dc._path().read_bytes()
    act = f"{DC}/{m['number']}"
    sg = next(x["id"] for x in map(json.loads, ca.queue_path().read_text(encoding="utf-8").splitlines()) if x.get("text") == TOLD)
    asks = [("POST", f"{KID}/safeguarding/{sg}/open", None), ("GET", DC, None), ("GET", f"{DC}?show=finished", None), ("POST", f"{act}/look", {"turn": 1, "note": "made-up"}),
            ("POST", f"{act}/answer", {"turn": 1, "outcome": "agreed", "answer": "a made-up answer"}),
            ("POST", f"{act}/remove", {"confirm_reference": m["number"], "why": "made-up reason"}),
            ("GET", AX, None), ("POST", f"{AX}/{hard}/answered", {}), ("POST", f"{AX}/{hard}/answered", {"remove_words": hard}),
            ("POST", f"{DC}/read", {"reference": m["number"], "key": "made-up"}),
            ("POST", f"{KID}/my-information/answer", {"reference": m["number"], "key": "made-up"}),
            ("GET", "/api/v1/waiting", None), ("GET", "/api/v1/auth/me", None), ("GET", f"{KID}/safeguarding", None), ("GET", f"{KID}/guardian", None), ("GET", f"{KID}/guardian/{F['N']['c1']}/view", None), ("GET", f"{KID}/home", None)]

    def none_of_it(who):
        for method, url, body in asks:
            r = c.request(method, url, headers=H[who], json=body)
            assert not [w for w in (WORDS, HARD, TOLD) if w in r.text], (who, method, url)
            admin = who in ("adm", "next", "lead")
            assert admin and url in (DC, f"{DC}?show=finished", AX) or m["number"] not in r.text and hard not in r.text, (who, url)
            assert method == "GET" or r.status_code in (401, 403, 404), (who, url, r.status_code, r.text[:200])
            assert admin or url not in (DC, AX) or r.status_code in (401, 403), (who, url, r.status_code)
        assert dc._path().read_bytes() == was, who
    for who in ("c1", "c2", "g1", "g2", "user", "adm", "next", "out"):
        none_of_it(who)
    core._ATTEMPTS.clear()
    assert WORDS in c.get(DC, headers=H["lead"]).text and HARD in c.get(AX, headers=H["lead"]).text
    seen = c.post(f"{KID}/safeguarding/{sg}/open", headers=H["lead"])
    assert TOLD in seen.text, seen.text[:300]
    F["mp"].setenv("WORKSTATION_OWNER_ID", F["N"]["next"])
    none_of_it("lead")
    assert WORDS in c.get(DC, headers=H["next"]).text and m["number"] in c.get("/api/v1/waiting", headers=H["next"]).text


def test_g194r2_no_erasure_takes_a_childs_complaint_and_no_store_says_whose_it_is(family):
    """T1 a child's complaint takes no way to be reached, so a grown-up's name in it is refused and nothing is kept. T2 the
    erasure of the child, of the guardian it is about and of the lead who looked leaves the words, and of the lead no name. T3
    no store but the complaints' own holds the words or the number, and that one names no child or guardian. T4 what the lead
    removed stays out after an older copy is put back, and the erased lead's name with it."""
    from agentic_core.auth import child_accounts as ca, erase_person as EP
    from agentic_core.support import data_complaints as dc
    F, c, H, N, A = family, family["c"], family["H"], family["N"], family["A"]
    r = c.post(f"{KID}/my-information", headers=H["c1"], json={"words": WORDS, "contact": N["g1"]})
    assert r.status_code == 422 and not dc._path().exists(), r.text
    m, hard = _made(F)
    at = f"{DC}/{m['number']}"
    assert c.post(f"{at}/look", headers=H["lead"], json={"turn": 1, "note": "a made-up note"}).status_code == 200
    older = dc._path().read_bytes()
    from agentic_core.config import data_path
    queue = ca.queue_path()
    for p in (*F["tmp"].rglob("*"), *data_path("users.json").parent.rglob("*")):
        if p.is_file() and p.name not in ("data_complaints.json", "accessibility_reports.json"):
            t = p.read_text(encoding="utf-8", errors="replace")
            assert not [x for x in (WORDS, HARD, m["key"]) if x in t], p.name
            #  the number alone is in the lead's own queue too (review 1), and not whose it is
            assert p == queue or not [x for x in (m["number"], hard) if x in t], p.name
    lines = [x for x in queue.read_text(encoding="utf-8").splitlines() if m["number"] in x or hard in x]
    assert len(lines) == 2 and not [x for k in ("c1", "g1") for x in (N[k], A[k]["user_id"]) if x in "".join(lines)]
    for name in ("data_complaints.json", "accessibility_reports.json"):
        t = next(F["tmp"].rglob(name)).read_text(encoding="utf-8")
        assert m["key"] not in t and not [x for k in ("c1", "g1") for x in (N[k], A[k]["user_id"]) if x in t], name
    for k in ("c1", "g1", "lead"):
        dc.erase_hook(N[k], A.get(k) or {"user_id": f"{N[k]}-id", "username": N[k]})
    row = dc._read()[0]
    assert row["words"] == WORDS and row["state"] == dc.LOOKING and N["lead"] not in json.dumps(row)
    dc._path().write_bytes(older)
    assert c.post(f"{at}/remove", headers=H["lead"], json={"confirm_reference": m["number"], "why": "made-up reason"}).status_code == 200
    dc._path().write_bytes(older)
    out = EP.replay(via="g194r2")
    assert out["stopped"] is None and out["self_deletes_replayed"] == 1, out
    assert WORDS not in dc._path().read_text(encoding="utf-8")


def test_g194r2_a_yes_taken_back_leaves_no_name_where_no_erasure_reaches(two):  # noqa: F811
    """The approvals' record of single uses says that the yes was taken back, and not by whom (the change's own record does);
    taken twice it is the same, and it is never taken over an act already made."""
    from agentic_core.ops import approvals as A
    r = two.ask()
    two.say(r)
    #  a record of uses that cannot be read is no act made: the representative is not told that it was carried out
    was = A.store_path().read_bytes() if A.store_path().exists() else None
    A.store_path().write_text("{ made-up, cut off", encoding="utf-8")
    got = two.m.post("rep", f"{two.base}/approvals/{r['cca_id']}/take-back", {"payload_sha256": r["payload_sha256"]}, 503)
    assert "carried out already" not in str(got) and "was not taken back" in str(got), got
    A.store_path().write_bytes(was) if was is not None else A.store_path().write_text(json.dumps(A._new()), encoding="utf-8")
    two.m.post("rep", f"{two.base}/approvals/{r['cca_id']}/take-back", {"payload_sha256": r["payload_sha256"]})
    use = A._read()["uses"][r["cca_id"]]
    assert use["taken_back"] is True and two.m.rep["username"] not in A.store_path().read_text(encoding="utf-8")
    A.end_unused(r["cca_id"])
    made = two.both()
    two.join(made)
    with pytest.raises(A.Refused):
        A.end_unused(made["cca_id"])


def test_g194r2_a_spanish_ask_whose_verb_ends_as_an_english_word_does_waits_too():
    from agentic_core.religious_domain.community import boards as bo
    assert bo._unsure("Necesito saber sobre el ayuno estando enferma") == "language"
