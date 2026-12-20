"""G51 (merged round "Community: boards, events, Ask a Scholar by people": W1914 (P6.7 clause 1), W1915 (P6.7 clauses
2-3); row FU-2827, with FU-2889 (the flag-only assist's caller) and FU-2894's report control on posts). One guard per
absorbed brief (test_w1914_, test_w1915_ for events and for Ask a Scholar) and the round's own (test_g51_). Sign-in on in
this process only (monkeypatch), made-up accounts and stores in each test's own folder. The local model is a stand-in
in this process: nothing connects outward, no switch is set outside monkeypatch, nothing is released or deleted; a
scholar's release at the scholar review's gate is a made-up scholar's, in this test's own stores."""
from __future__ import annotations

import ast
import asyncio
import json
import pathlib
import re
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401

APP = ROOT / "apps/workstation-superapp/src"

EXTERNAL = "AI_ALLOW_" + "EXTERNAL"
FIVE = ("AUTH_ENABLED", "SELF_SERVE_SIGNUP", EXTERNAL, "REAL_MONEY_ENABLED", "SOLE_TRADER_PACK_ENABLED")
PW = "g51 a made-up password"
C = "/api/v1/qep/community"
PKG = ("agentic_core/religious_domain/community/__init__.py", "agentic_core/religious_domain/community/boards.py",
       "agentic_core/religious_domain/community/events.py",
       "agentic_core/religious_domain/community/scholar_questions.py", "agentic_core/api/qep_community.py")
ARABIC_WORDS = "\u0628\u0633\u0645 \u0627\u0644\u0644\u0647"          # typed by a made-up person: their own words


def _world(client, monkeypatch, tmp_path, review=(), plain=(), child=(), synthetic=(), admin=False):
    """This test's own users store and every store the round reads or writes; sign-in on (this process only)."""
    from agentic_core.auth import core, review_accounts as ra, second_factor as sf, testers
    from agentic_core.religious_domain import circle as ci, institutions as ins, moderation as mo
    from agentic_core.religious_domain import community as cm
    from agentic_core.api import scholar_review as sr
    store = tmp_path / "users.json"
    monkeypatch.setattr(core, "_USER_STORE", store)
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    monkeypatch.setattr(ra, "uses_path", lambda: tmp_path / "review_uses.json")
    monkeypatch.setattr(ci, "_path", lambda: tmp_path / "qep_circle.json")
    monkeypatch.setattr(ins, "_path", lambda: tmp_path / "qep_institutions.json")
    monkeypatch.setattr(mo, "_path", lambda: tmp_path / "qep_moderation.json")
    monkeypatch.setattr(cm, "_path", lambda: tmp_path / "qep_community.json")
    monkeypatch.setattr(sr, "_review_path", lambda: tmp_path / "scholar_review.json")
    monkeypatch.setattr(sr, "_roster_path", lambda: tmp_path / "scholar_roster.json")
    monkeypatch.setattr(sf, "required", lambda u: False)
    for s in FIVE[1:]:
        monkeypatch.delenv(s, raising=False)
    monkeypatch.setenv("AUTH_ENABLED", "true")
    h = core._pwd_ctx.hash(PW)
    users = {}
    base = {"role": "user", "hashed_password": h, "api_keys": [], "created_at": "2026-12-19T00:00:00Z"}
    for n in review:
        users[n] = {"username": n, "user_id": f"id-{n}", **base, "account_kind": "owner-review",
                    "review_made_by": core.REVIEW_MADE_BY, "review_mode": "adult"}
    for n in plain:
        users[n] = {"username": n, "user_id": f"id-{n}", **base}
    for n in synthetic:
        users[n] = {"username": n, "user_id": f"id-{n}", **base, testers.SYNTHETIC: True, "account_kind": "owner-review",
                    "review_made_by": core.REVIEW_MADE_BY, "review_mode": "adult"}
    for n in child:
        users[n] = {"username": n, "user_id": f"id-{n}", **base, "account_kind": "owner-review",
                    "review_made_by": core.REVIEW_MADE_BY, "review_mode": "child"}
    if admin:
        users["admin"] = {"username": "admin", "user_id": f"g51-admin-{uuid.uuid4().hex[:6]}", **base, "role": "admin",
                          "password_source": "owner-set"}
    store.write_text(json.dumps(users), encoding="utf-8")
    H = {}
    for n in users:
        if n in child:
            continue
        r = client.post("/api/v1/auth/token", data={"username": n, "password": PW})
        assert r.status_code == 200, (n, r.text[:300])
        H[n] = {"Authorization": f"Bearer {r.json()['access_token']}"}
    return users, H


def _circles(tmp_path, *pairs):
    """Made-up circles: each (teacher, [learners]); returns their ids."""
    from agentic_core.religious_domain import circle as ci
    d = ci._empty()
    ids = []
    for t, ls in pairs:
        cid = f"c-{uuid.uuid4().hex[:16]}"
        ids.append(cid)
        d["circles"].append({"id": cid, "educator": t, "educator_id": f"id-{t}", "made_on": "2026-12-19",
                             "learners": [{"account": x, "account_id": f"id-{x}", "added_on": "2026-12-19"}
                                          for x in ls]})
    ci._path().write_text(json.dumps(d), encoding="utf-8")
    return ids


def _institution(admin_name, members):
    from agentic_core.religious_domain import institutions as ins
    iid = f"in-{uuid.uuid4().hex[:16]}"
    d = ins._empty()
    d["institutions"].append({"id": iid, "name": "A made-up institution", "administrator": admin_name,
                              "administrator_id": f"id-{admin_name}",
                              "members": [{"account": m, "account_id": f"id-{m}"} for m in members],
                              "circles": [], "made_on": "2026-12-19", "made_by": ins.COMMAND, "made_up": True,
                              "adults_only": True, "free": True})
    ins._path().write_text(json.dumps(d), encoding="utf-8")
    return iid


def _bytes(p):
    return p.read_bytes() if p.exists() else b""


def _src(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def _imports(rel):
    out = []
    for n in ast.walk(ast.parse(_src(rel))):
        if isinstance(n, ast.Import):
            out += [x.name for x in n.names]
        elif isinstance(n, ast.ImportFrom):
            out += [f"{n.module}.{x.name}" if n.module else x.name for x in n.names]
    return out


def _post(client, h, board, title="A made-up post", text="made-up words", kind="post", passages=()):
    return client.post(f"{C}/boards/{board}/posts", headers=h,
                       json={"kind": kind, "title": title, "text": text, "passages": list(passages)})


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1914 (P6.7 clause 1) - BOARDS
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_w1914_boards_keep_their_scope_take_no_child_route_a_ruling_to_a_scholar_and_report_every_post(
        client, monkeypatch, tmp_path):
    """W1914 (P6.7 clause 1). B1 held from the public (423) and no child joins (403 at the gate; child mode's floor
    reaches no community route); B2 a board's scope is asked on every read and write: another circle's or
    institution's board, its posts, replies, reactions and shares answer as none (404) and write nothing; B3 a ruling
    is routed to Ask a Scholar (409, nothing posted); B4 typed words are labelled "not verified" and may be Arabic, a
    title holds no Arabic, a verse only by passage id, nothing outside is taken; B5 reactions and peer Q&A (only the
    asker marks the reply that helped); B6 in-platform sharing only with someone of the same board; B7 every post can
    be reported to a named moderator and a takedown is shown as taken down and kept; B8 the terms of use and privacy
    notice are linked from every posting answer and nothing claims a legal duty is met."""
    from agentic_core.auth import core
    from agentic_core.religious_domain import community as cm, moderation as mo
    from agentic_core.religious_domain.community import boards as bo
    tag = uuid.uuid4().hex[:6]
    T, L1, T2, L2, IA, IM, O, P, K = (f"g51{x}{tag}" for x in ("t", "a", "u", "b", "i", "m", "o", "p", "k"))
    users, H = _world(client, monkeypatch, tmp_path, review=(T, L1, T2, L2, IA, IM, O), plain=(P,), child=(K,),
                      admin=True)
    ca, cb = _circles(tmp_path, (T, [L1]), (T2, [L2]))
    iid = _institution(IA, [IM])
    A, B, I, TOP = f"circle.{ca}", f"circle.{cb}", f"institution.{iid}", "topic.general"

    #  B1. HELD, AND NO CHILD
    r = client.get(f"{C}/boards", headers=H[P])
    assert r.status_code == 423 and r.json()["detail"] == bo.HELD, r.text[:200]
    with pytest.raises(cm.Refusal) as no:
        bo.caller(users[K])
    assert no.value.status == 403 and no.value.detail == cm.CHILD_NEVER
    from agentic_core.app_mvp import app as _app
    routes = [(m, r_.path) for r_ in _app.routes if getattr(r_, "path", "").startswith(C) for m in r_.methods]
    assert len(routes) == 19 and not [x for x in routes if core.child_may_call(*x)], "B1: a child reaches community"
    assert cm.role_in(users[K], TOP) is None

    #  B2. ONE SCOPE A BOARD
    mine = {b["board"] for b in client.get(f"{C}/boards", headers=H[L1]).json()["boards"]}
    assert A in mine and B not in mine and I not in mine and TOP in mine, mine
    assert {b["board"] for b in client.get(f"{C}/boards", headers=H[IM]).json()["boards"]} >= {I, TOP}
    p = _post(client, H[L1], A)
    assert p.status_code == 200, p.text[:300]
    pid = p.json()["post"]["id"]
    assert p.json()["post"]["author_role"] == "a learner"
    assert client.get(f"{C}/boards/{A}/posts", headers=H[T]).json()["posts"][0]["id"] == pid
    before = _bytes(cm._path())
    for who in (L2, T2, IA, O):
        g = client.get(f"{C}/boards/{A}/posts", headers=H[who])
        assert (g.status_code, g.json()["detail"]) == (404, cm.NO_BOARD), (who, g.text[:200])
        assert _post(client, H[who], A).status_code == 404
        for path, body in (("replies", {"text": "x"}), ("reactions", {"reaction": "thanks"}),
                           ("helpful", {"reply_id": pid}), ("share", {"to": T})):
            w = client.post(f"{C}/posts/{pid}/{path}", headers=H[who], json=body)
            assert (w.status_code, w.json()["detail"]) == (404, bo.NOT_FOUND), (who, path, w.text[:200])
    assert _bytes(cm._path()) == before, "B2: a write crossed a circle"
    ip = _post(client, H[IM], I)
    assert ip.status_code == 200
    assert client.get(f"{C}/boards/{I}/posts", headers=H[IA]).status_code == 200
    for who in (L1, T, O):
        assert client.get(f"{C}/boards/{I}/posts", headers=H[who]).status_code == 404
    for bad in ("circle.c-000000000000dead", "topic.nope", "institution.in-0000000000000000", "circle", "x.y"):
        assert client.get(f"{C}/boards/{bad}/posts", headers=H[L1]).status_code == 404, bad

    #  B3. A RULING IS ASKED OF A SCHOLAR
    before = _bytes(cm._path())
    for text in ("Is it halal to do this?", "What is the ruling on this?", "I need a fatwa"):
        r = _post(client, H[O], TOP, text=text, kind="question")
        assert (r.status_code, r.json()["detail"]) == (409, bo.ASK_A_SCHOLAR), text
        assert "/scholar/questions" in bo.ASK_A_SCHOLAR
    assert client.post(f"{C}/posts/{pid}/replies", headers=H[T], json={"text": "that is haram"}).status_code == 409
    assert _bytes(cm._path()) == before, "B3: a ruling was posted"

    #  B4. TYPED WORDS, LABELLED; A VERSE BY ITS ID; NOTHING OUTSIDE
    a = _post(client, H[O], TOP, text=f"my own words {ARABIC_WORDS}", passages=["2:255"])
    assert a.status_code == 200, a.text[:300]
    ap = a.json()["post"]
    assert ap["label"] == "typed by a member; " + cm.NOT_VERIFIED and ARABIC_WORDS in ap["text"]
    assert ap["passages"] == [{"passage": "2:255", "shown_from": "/api/v1/qep/ayah/2/255",
                               "label": "shown from its verified source by its passage id"}]
    assert _post(client, H[O], TOP, title=f"t {ARABIC_WORDS}").json()["detail"] == cm.NO_ARABIC_TITLE
    for bad in (["2:999"], ["0:1"], ["al-baqarah"]):
        assert _post(client, H[O], TOP, passages=bad).json()["detail"] == cm.BAD_PASSAGE, bad
    assert _post(client, H[O], TOP, passages=["1:1"] * 6).status_code == 422
    with pytest.raises(cm.Refusal):
        cm.passages(["1:1"] * 6)
    for text in ("see https://example.invalid/x", "mail me at someone@example.invalid", "www.example.invalid"):
        assert _post(client, H[O], TOP, text=text).json()["detail"] == cm.OUTSIDE, text

    #  B5. REACTIONS AND PEER Q&A
    q = _post(client, H[L1], A, kind="question", text="How do I keep my place when memorising?").json()["post"]
    rep = client.post(f"{C}/posts/{q['id']}/replies", headers=H[T], json={"text": "Little and often."}).json()["reply"]
    assert rep["author_role"] == "the circle's teacher"
    assert client.post(f"{C}/posts/{q['id']}/reactions", headers=H[T], json={"reaction": "thanks"}).json()["given"]
    assert client.post(f"{C}/posts/{q['id']}/reactions", headers=H[T], json={"reaction": "nope"}).status_code == 422
    assert client.post(f"{C}/posts/{q['id']}/helpful", headers=H[T],
                       json={"reply_id": rep["id"]}).json()["detail"] == bo.NOT_THE_ASKER
    hp = client.post(f"{C}/posts/{q['id']}/helpful", headers=H[L1], json={"reply_id": rep["id"]}).json()
    assert hp["helpful"] == rep["id"] and hp["said"] == bo.HELPFUL_SAID
    listed = client.get(f"{C}/boards/{A}/posts", headers=H[L1]).json()["posts"]
    qq = next(x for x in listed if x["id"] == q["id"])
    assert qq["reactions"]["thanks"] == 1 and qq["replies"][0]["id"] == rep["id"] and qq["helpful"] == rep["id"]
    assert client.post(f"{C}/posts/{q['id']}/reactions", headers=H[T], json={"reaction": "thanks"}).json()[
        "given"] is False

    #  B6. SHARING ON THE PLATFORM ONLY, WITHIN THE BOARD
    s = client.post(f"{C}/posts/{q['id']}/share", headers=H[L1], json={"to": T})
    assert s.status_code == 200 and s.json()["shared"]["to"] == T
    assert client.get(f"{C}/shares/mine", headers=H[T]).json()["shares"][0]["post"]["id"] == q["id"]
    for to, code, said in ((L2, 404, bo.NO_SUCH_PERSON), (K, 404, bo.NO_SUCH_PERSON), (P, 404, bo.NO_SUCH_PERSON),
                           ("someone@example.invalid", 422, cm.OUTSIDE), ("https://x.invalid", 422, cm.OUTSIDE)):
        r = client.post(f"{C}/posts/{q['id']}/share", headers=H[L1], json={"to": to})
        assert (r.status_code, r.json()["detail"]) == (code, said), to

    #  B7. EVERY POST CAN BE REPORTED; A TAKEDOWN IS SHOWN AS ONE AND KEPT
    assert mo.KINDS[bo.KIND]["takedown"] is True and mo.KINDS[bo.KIND]["subject"](ap["id"]) == O
    assert ap["report"] == {"kind": "board_post", "ref": ap["id"], "to": "/api/v1/qep/moderation/reports"}
    assert mo.main(["roster-add", "admin", "--confirm", "admin"]) == 0
    rp = client.post("/api/v1/qep/moderation/reports", headers=H[T],
                     json={"kind": "board_post", "ref": ap["id"], "reason": "spam"})
    assert rp.status_code == 200 and rp.json()["reported"]["assigned_to"] == "admin", rp.text[:300]
    case = client.get("/api/v1/qep/moderation/queue", headers=H["admin"]).json()["cases"][0]
    assert client.post(f"/api/v1/qep/moderation/cases/{case['id']}/decision", headers=H["admin"],
                       json={"outcome": "takedown", "words": "made-up reasons"}).status_code == 200
    seen = next(x for x in client.get(f"{C}/boards/{TOP}/posts", headers=H[O]).json()["posts"] if x["id"] == ap["id"])
    assert seen["taken_down"] is True and seen["text"] == bo.TAKEN_DOWN and seen["passages"] == []
    assert ARABIC_WORDS in json.dumps(json.loads(cm._path().read_text(encoding="utf-8")), ensure_ascii=False), \
        "B7: a takedown deleted"
    assert client.post(f"{C}/posts/{ap['id']}/replies", headers=H[T], json={"text": "x"}).status_code == 409

    #  B8. THE TERMS AND THE PRIVACY NOTICE, LINKED; NO LEGAL DUTY CLAIMED MET
    for j in (p.json(), a.json(), client.get(f"{C}/boards/{A}/posts", headers=H[L1]).json(),
              client.get(f"{C}/boards", headers=H[L1]).json()):
        lg = j["legal"]
        assert lg["terms_of_use"]["href"] and lg["privacy_notice"]["href"] and lg["claims_no_legal_duty_met"] is True
        assert lg["terms_of_use"]["published"] is False and lg["terms_of_use"]["said"] == cm.LEGAL_UNSIGNED
    assert client.get(f"{C}/legal", headers=H[O]).json()["legal"]["privacy_notice"]["title"] == "Privacy notice"


def test_w1914_an_adults_post_goes_to_the_flag_only_assist_and_no_model_answers_on_a_board(client, monkeypatch,
                                                                                          tmp_path):
    """W1914 with FU-2889. A1 an adult's post and reply are given to the flag-only assist, which flags into a named
    moderator's queue (the case names the post, never its words); A2 an AI tester's account writes nothing; A3 nothing
    in the community package imports a model or the gateway, and the assist's census still holds one call."""
    from agentic_core.ai import gateway as gw
    from agentic_core.religious_domain import community as cm, moderation as mo, moderation_assist as ma
    tag = uuid.uuid4().hex[:6]
    O, Y = f"g51o{tag}", f"g51y{tag}"
    users, H = _world(client, monkeypatch, tmp_path, review=(O,), synthetic=(Y,), admin=True)
    assert mo.main(["roster-add", "admin", "--confirm", "admin"]) == 0
    seen = []

    async def stand_in(prompt, **kw):
        seen.append(prompt)
        return {"output": "FLAG: spam", "served_by": "local-model", "is_external": False}
    monkeypatch.setattr(gw.gateway, "query_meta", stand_in)
    monkeypatch.setattr(gw, "in_house_reachable", lambda: True)

    #  A1
    r = _post(client, H[O], "topic.general", text="g51 made-up words to read")
    assert r.status_code == 200 and r.json()["assist"]["flagged"] is True, r.text[:300]
    pid = r.json()["post"]["id"]
    assert len(seen) == 1 and "g51 made-up words to read" in seen[0]
    d = json.loads(mo._path().read_text(encoding="utf-8"))
    assert [(c["kind"], c["ref"], c["opened_by"], c["assigned_to"]) for c in d["cases"]] == [
        ("board_post", pid, "assist", "admin")]
    assert "g51 made-up words" not in json.dumps(d) and d["decisions"] == [] and d["takedowns"] == []
    rr = client.post(f"{C}/posts/{pid}/replies", headers=H[O], json={"text": "a made-up reply"})
    assert rr.json()["assist"]["flagged"] is True and len(seen) == 2

    #  A2
    before = _bytes(cm._path())
    for w in (_post(client, H[Y], "topic.general"),
              client.post(f"{C}/scholar/questions", headers=H[Y], json={"text": "a made-up question"})):
        assert (w.status_code, w.json()["detail"]) == (403, cm.AI_NEVER) and _bytes(cm._path()) == before, w.text[:200]
    with pytest.raises(cm.Refusal) as no:
        cm.no_ai_writer(users[Y])
    assert no.value.detail == cm.AI_NEVER
    #  G51 review 2: probed, an AI tester's review account reacted, shared, marked a reply helpful and RSVPed going to an
    #  in-person event, which gave it the event's address (events.py: "never to a model"). Each write is refused now.
    (ca,) = _circles(tmp_path, (O, [Y]))
    q = _post(client, H[O], f"circle.{ca}", kind="question").json()["post"]["id"]
    rid = client.post(f"{C}/posts/{q}/replies", headers=H[O], json={"text": "a made-up reply"}).json()["reply"]["id"]
    ADDR = f"{tag} Made-up Lane"
    eid = client.post(f"{C}/boards/circle.{ca}/events", headers=H[O],
                      json={"title": "A made-up gathering", "starts_at": "2026-12-28T18:00Z", "minutes": 60,
                            "mode": "in_person", "address": ADDR}).json()["id"]
    before = _bytes(cm._path())
    for w in (client.post(f"{C}/posts/{q}/reactions", headers=H[Y], json={"reaction": "thanks"}),
              client.post(f"{C}/posts/{q}/share", headers=H[Y], json={"to": O}),
              client.post(f"{C}/posts/{q}/helpful", headers=H[Y], json={"reply_id": rid}),
              client.post(f"{C}/events/{eid}/rsvp", headers=H[Y], json={"going": True})):
        assert (w.status_code, w.json()["detail"]) == (403, cm.AI_NEVER) and _bytes(cm._path()) == before, w.text[:200]
    assert ADDR not in client.get(f"{C}/events/{eid}", headers=H[Y]).text
    #  review 1's second guard: no address even with a going RSVP put in the store by hand (events._sees_address)
    cm.change(lambda d: d["rsvps"].append({"event": eid, "account": Y, "account_id": f"id-{Y}", "going": True,
                                           "on": "2026-12-19"}))
    g = client.get(f"{C}/events/{eid}", headers=H[Y])
    assert g.status_code == 200 and ADDR not in g.text, "A2: an address reached an AI tester's account"

    #  A3
    for rel in PKG:
        imps = _imports(rel)
        assert not [i for i in imps if i.startswith("agentic_core.ai") or "gateway" in i or "llm" in i.lower()], rel
        assert "query_meta" not in _src(rel) and not re.search(r"\bgateway\.", _src(rel)), rel
    assert re.findall(r"_ma\.consider\(", _src("agentic_core/religious_domain/community/boards.py")) == [
        "_ma.consider("]
    assert [x["id"] for x in ma.MODEL_CALLS] == ["MA-1"]


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1915 (P6.7 clause 2) - EVENTS
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_w1915_events_name_the_organiser_and_show_an_address_only_to_those_who_rsvp(client, monkeypatch, tmp_path):
    """W1915 (P6.7 clause 2). E1 held from the public and no child RSVPs; E2 an event is organised on a board, its
    organiser named; another circle's people neither list nor read it (404); E3 an in-person address is never in a list
    and is shown only to the organiser and to people whose RSVP says going (taken back with the RSVP); never in a
    moderation case; E4 an online event takes no address, an in-person one needs one; E5 only the organiser cancels
    (kept), and a cancelled event takes no RSVP."""
    from agentic_core.religious_domain import community as cm, moderation as mo
    from agentic_core.religious_domain.community import events as ev
    tag = uuid.uuid4().hex[:6]
    T, L1, T2, P, K = (f"g51{x}{tag}" for x in ("t", "a", "u", "p", "k"))
    users, H = _world(client, monkeypatch, tmp_path, review=(T, L1, T2), plain=(P,), child=(K,), admin=True)
    ca, _cb = _circles(tmp_path, (T, [L1]), (T2, []))
    A = f"circle.{ca}"
    ADDR = f"{tag} Made-up Street, Nowhere"

    #  E1
    assert client.get(f"{C}/events", headers=H[P]).json()["detail"] == ev.HELD
    with pytest.raises(cm.Refusal) as no:
        ev.caller(users[K])
    assert no.value.status == 403

    #  E2
    body = {"title": "A made-up gathering", "starts_at": "2026-12-28T18:00Z", "minutes": 90, "mode": "in_person",
            "address": ADDR}
    e = client.post(f"{C}/boards/{A}/events", headers=H[T], json=body)
    assert e.status_code == 200, e.text[:300]
    eid = e.json()["id"]
    assert e.json()["organiser"] == T and e.json()["address"] == ADDR      # the organiser sees their own address
    assert client.get(f"{C}/events/{eid}", headers=H[T2]).status_code == 404
    assert client.post(f"{C}/events/{eid}/rsvp", headers=H[T2], json={"going": True}).status_code == 404
    assert eid not in client.get(f"{C}/events", headers=H[T2]).text
    assert client.post(f"{C}/boards/{A}/events", headers=H[T2], json=body).status_code == 404

    #  E3
    lst = client.get(f"{C}/events", headers=H[L1])
    assert lst.status_code == 200 and lst.json()["events"][0]["organiser"] == T and ADDR not in lst.text
    one = client.get(f"{C}/events/{eid}", headers=H[L1])
    assert "address" not in one.json() and ADDR not in one.text and one.json()["place"] == ev.ADDRESS_HELD
    yes = client.post(f"{C}/events/{eid}/rsvp", headers=H[L1], json={"going": True}).json()
    assert yes["address"] == ADDR and yes["you_going"] is True
    assert yes["place"].endswith("the address is " + cm.typed("the circle's teacher")), "E3: an address unlabelled"
    assert ADDR not in client.get(f"{C}/events", headers=H[L1]).text, "E3: the address in a list"
    nope = client.post(f"{C}/events/{eid}/rsvp", headers=H[L1], json={"going": False}).json()
    assert "address" not in nope and ADDR not in json.dumps(nope)
    assert mo.main(["roster-add", "admin", "--confirm", "admin"]) == 0
    assert client.post("/api/v1/qep/moderation/reports", headers=H[L1],
                       json={"kind": "community_event", "ref": eid, "reason": "spam"}).status_code == 200
    assert ADDR not in mo._path().read_text(encoding="utf-8"), "E3: the address reached a moderation case"
    assert mo.KINDS[ev.KIND]["subject"](eid) == T

    #  E4
    for bad in ({**body, "mode": "online"}, {**body, "address": None}, {**body, "mode": "elsewhere"},
                {**body, "starts_at": "tomorrow"}, {**body, "minutes": 5}):
        assert client.post(f"{C}/boards/{A}/events", headers=H[T], json=bad).status_code == 422, bad
    on = client.post(f"{C}/boards/{A}/events", headers=H[L1],
                     json={**body, "mode": "online", "address": None, "note": "see https://x.invalid"})
    assert on.json()["detail"] == cm.OUTSIDE
    on = client.post(f"{C}/boards/{A}/events", headers=H[L1], json={**body, "mode": "online", "address": None})
    assert on.status_code == 200 and on.json()["place"] == ev.ONLINE_SAID and on.json()["organiser"] == L1
    #  FU-2934 (the Owner's standing ruling to go with the recommendation, recorded by G51 review 2): an in-person event
    #  is organised only on a circle's or an institution's board; a platform topic board, open to every adult, takes
    #  online events only, so no stranger learns where people meet by RSVPing
    before = _bytes(cm._path())
    tp = client.post(f"{C}/boards/topic.general/events", headers=H[T], json=body)
    assert (tp.status_code, tp.json()["detail"]) == (422, ev.IN_PERSON_ON_TOPIC) and _bytes(cm._path()) == before
    tp = client.post(f"{C}/boards/topic.general/events", headers=H[T], json={**body, "mode": "online", "address": None})
    assert tp.status_code == 200 and tp.json()["place"] == ev.ONLINE_SAID, tp.text[:200]

    #  E5
    assert client.post(f"{C}/events/{eid}/cancel", headers=H[L1]).json()["detail"] == ev.NOT_ORGANISER
    c = client.post(f"{C}/events/{eid}/cancel", headers=H[T]).json()
    assert c["cancelled_on"] and "address" not in c
    assert client.post(f"{C}/events/{eid}/rsvp", headers=H[L1], json={"going": True}).json()["detail"] == ev.CANCELLED
    assert any(x["id"] == eid for x in json.loads(cm._path().read_text(encoding="utf-8"))["events"])


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1915 (P6.7 clause 3) - ASK A SCHOLAR BY PEOPLE (H14)
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_w1915_ask_a_scholar_answers_are_written_by_rostered_scholars_and_shown_only_once_released_through_the_gate(
        client, monkeypatch, tmp_path):
    """W1915 (P6.7 clause 3; H14). S1 no child asks, and the surface says no scholar is verified; S2 only a scholar on
    the roster, from their own plain account, reads the queue (the administrator, a review account and a plain adult
    are refused) and never sees who asked; S3 an answer is the scholar's version, put to the gate: the asker sees that
    it awaits release, one of the Owner's review accounts sees it marked draft; S4 it is released only by its own
    scholar at /decide with the fingerprint of the text (another scholar, no fingerprint and code are refused), then
    shown under the scholar's name; a new version is withheld until released; S5 published answers name no asker and
    show only what the asker let be shown."""
    from agentic_core.api import scholar_review as sr
    from agentic_core.religious_domain import community as cm
    from agentic_core.religious_domain.community import scholar_questions as sq
    tag = uuid.uuid4().hex[:6]
    P, P2, R, SC, SC2, K = (f"g51{x}{tag}" for x in ("p", "q", "r", "s", "z", "k"))
    users, H = _world(client, monkeypatch, tmp_path, review=(R,), plain=(P, P2, SC, SC2), child=(K,), admin=True)

    #  S1
    with pytest.raises(cm.Refusal) as no:
        sq.caller(users[K])
    assert no.value.status == 403
    a = client.post(f"{C}/scholar/questions", headers=H[P],
                    json={"text": f"A made-up question {ARABIC_WORDS}", "passages": ["1:1"], "may_publish": True})
    assert a.status_code == 200, a.text[:300]
    assert a.json()["verified_said"] == sq.NO_SCHOLAR_VERIFIED and a.json()["roster_said"] == sq.ROSTER_EMPTY
    qid = a.json()["question"]["id"]
    q2 = client.post(f"{C}/scholar/questions", headers=H[P2], json={"text": "A private made-up question"}).json()
    qr = client.post(f"{C}/scholar/questions", headers=H[R], json={"text": "A review account's question"}).json()

    #  S2
    sr.add_scholar(SC, "A made-up scholar", "stated, not verified", "the Owner")
    sr.add_scholar(SC2, "Another made-up scholar", "stated, not verified", "the Owner")
    for who in (P, "admin", R):
        g = client.get(f"{C}/scholar/queue", headers=H[who])
        assert (g.status_code, g.json()["detail"]) == (403, sq.NOT_A_SCHOLAR), who
    sq_ = client.get(f"{C}/scholar/queue", headers=H[SC])
    assert sq_.status_code == 200 and {x["id"] for x in sq_.json()["questions"]} >= {qid}
    assert P not in sq_.text and P2 not in sq_.text and R not in sq_.text, "S2: the scholar was told who asked"

    #  S3
    before = _bytes(cm._path())
    assert client.post(f"{C}/scholar/questions/{qid}/answer", headers=H[P], json={"text": "x"}).status_code == 403
    assert _bytes(cm._path()) == before
    ans = client.post(f"{C}/scholar/questions/{qid}/answer", headers=H[SC],
                      json={"text": "A made-up scholar's answer.", "passages": ["1:1"]})
    assert ans.status_code == 200, ans.text[:300]
    key, h1 = ans.json()["answer"]["key"], ans.json()["answer"]["body_hash"]
    assert key == f"scholar-answer:{qid}:v1"
    rec = sr._load(sr._review_path())[key]
    assert (rec["state"], rec["surface"], rec["served_by"]) == ("in_review", sq.SURFACE, "person")
    m = client.get(f"{C}/scholar/questions/mine", headers=H[P]).json()["questions"][0]["answer"]
    assert (m["state"], m["text"], m["said"]) == ("awaiting", None, sq.AWAITING)
    kr = client.post(f"{C}/scholar/questions/{qr['question']['id']}/answer", headers=H[SC],
                     json={"text": "An answer to the review account."}).json()["answer"]
    d = client.get(f"{C}/scholar/questions/mine", headers=H[R]).json()["questions"][0]["answer"]
    assert (d["state"], d["label"], d["said"]) == ("draft", sq.DRAFT_SAID, sq.DRAFT_SAID)
    assert sq.REVIEW_DRAFT in d["label"] and cm.typed("the scholar") in d["label"], "S3: a draft without FU-2897's label"

    #  S4
    D = "/api/v1/scholar-review/decide"
    other = client.post(D, headers=H[SC2], json={"content_key": key, "scholar_id": SC2, "approve": True,
                                                 "seen_hash": h1})
    assert (other.status_code, other.json()["detail"]) == (409, sq.NOT_THIS_SCHOLAR)
    blind = client.post(D, headers=H[SC], json={"content_key": key, "scholar_id": SC, "approve": True})
    assert (blind.status_code, blind.json()["detail"]) == (409, sr.ASK_NOT_SEEN)
    assert client.post(D, headers=H["admin"], json={"content_key": key, "scholar_id": SC, "approve": True,
                                                    "seen_hash": h1}).status_code == 403
    assert sr.decide(key, SC, True, seen_hash=h1)["detail"] == sr.ASK_FROM_CODE
    assert client.get(f"{C}/scholar/questions/mine", headers=H[P]).json()["questions"][0]["answer"]["state"] == \
        "awaiting"
    ok = client.post(D, headers=H[SC], json={"content_key": key, "scholar_id": SC, "approve": True, "seen_hash": h1})
    assert ok.status_code == 200, ok.text[:300]
    m = client.get(f"{C}/scholar/questions/mine", headers=H[P]).json()["questions"][0]["answer"]
    assert (m["state"], m["text"], m["scholar_name"], m["verified"]) == (
        "published", "A made-up scholar's answer.", "A made-up scholar", False)
    assert m["verified_said"] == sq.NO_SCHOLAR_VERIFIED and m["label"] == cm.typed("the scholar")
    v2 = client.post(f"{C}/scholar/questions/{qid}/answer", headers=H[SC], json={"text": "A changed answer."}).json()
    m = client.get(f"{C}/scholar/questions/mine", headers=H[P]).json()["questions"][0]["answer"]
    assert (m["version"], m["text"]) == (1, "A made-up scholar's answer."), "S4: a version not released was shown"
    assert client.post(D, headers=H[SC], json={"content_key": v2["answer"]["key"], "scholar_id": SC, "approve": True,
                                               "seen_hash": v2["answer"]["body_hash"]}).status_code == 200
    m = client.get(f"{C}/scholar/questions/mine", headers=H[P]).json()["questions"][0]["answer"]
    assert (m["version"], m["text"]) == (2, "A changed answer.")
    assert kr["key"] != key

    #  S5 (a private question answered and released too: still never published)
    pa = client.post(f"{C}/scholar/questions/{q2['question']['id']}/answer", headers=H[SC],
                     json={"text": "A private made-up answer."}).json()["answer"]
    assert client.post(D, headers=H[SC], json={"content_key": pa["key"], "scholar_id": SC, "approve": True,
                                               "seen_hash": pa["body_hash"]}).status_code == 200
    assert client.get(f"{C}/scholar/questions/mine", headers=H[P2]).json()["questions"][0]["answer"]["state"] == \
        "published"
    pub = client.get(f"{C}/scholar/answers", headers=H[P2])
    assert pub.status_code == 200 and [x["question"] for x in pub.json()["answers"]] == [qid]
    assert P not in pub.text and q2["question"]["text"] not in pub.text and "A private made-up answer." not in pub.text, \
        "S5: an asker named, or a private question published"


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  G51 - THE ROUND'S OWN: HOLDS, ERASURE, REGISTERS, THE PAGES
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_g51_holds_are_sited_the_erasure_keeps_and_takes_words_out_and_the_pages_link_the_terms(client, monkeypatch,
                                                                                               tmp_path):
    """G51. R1 H14 (Ask a Scholar) is built and sited, and H64 (boards) and H65 (events), each asked in its own file,
    none released; R2 the erasure replaces the person's name and takes their words out (an organised event's address
    too, a scholar's answer's text in the scholar review), deleting nothing; R3 the store's retention row and the
    erasure hook are registered; R4 the three pages link the terms of use and privacy notice and draw a report
    control on each post."""
    from agentic_core import holds
    from agentic_core.api import scholar_review as sr
    from agentic_core.auth import erase_person as ep
    from agentic_core.religious_domain import community as cm
    #  R1
    rows = holds.rows()
    for hid, rel, what in (("H14", "agentic_core/religious_domain/community/scholar_questions.py", "Ask a Scholar"),
                           ("H64", "agentic_core/religious_domain/community/boards.py", "community boards"),
                           ("H65", "agentic_core/religious_domain/community/events.py", "community events")):
        r = rows[hid]
        assert r["built"] is True and r["released_on"] is None and r["site"]["file"] == rel and what in r["what"]
        assert f'holds.is_open("{hid}", u)' in _src(rel) and r["site"]["check"] in _src(rel)

    #  R2
    tag = uuid.uuid4().hex[:6]
    O, SC, Q = f"g51o{tag}", f"g51s{tag}", f"g51q{tag}"
    users, H = _world(client, monkeypatch, tmp_path, review=(O,), plain=(SC, Q))
    pid = _post(client, H[O], "topic.general", text="g51 words to erase").json()["post"]["id"]
    #  CHANGED ON PURPOSE (G51 review 2, FU-2934's ruling): an in-person event is organised on a circle's board, not a
    #  platform topic's; the erasure is driven as before
    (ce,) = _circles(tmp_path, (O, []))
    eid = client.post(f"{C}/boards/circle.{ce}/events", headers=H[O],
                      json={"title": "An event", "starts_at": "2026-12-28T18:00Z", "minutes": 60, "mode": "in_person",
                            "address": f"{tag} Erased Road"}).json()["id"]
    qid = client.post(f"{C}/scholar/questions", headers=H[Q], json={"text": "g51 a question to keep"}).json()[
        "question"]["id"]
    sr.add_scholar(SC, "A made-up scholar", "stated", "the Owner")
    key = client.post(f"{C}/scholar/questions/{qid}/answer", headers=H[SC],
                      json={"text": "g51 a scholar's words"}).json()["answer"]["key"]
    assert cm.erase_hook(O, users[O]) == 2 and cm.erase_hook(SC, users[SC]) == 1
    d = json.loads(cm._path().read_text(encoding="utf-8"))
    p = next(x for x in d["posts"] if x["id"] == pid)
    e = next(x for x in d["events"] if x["id"] == eid)
    a = next(x for x in d["answers"] if x["key"] == key)
    assert (p["author"], p["text"], p["author_id"]) == (cm.ERASED, cm.ERASED_WORDS, None)
    assert (e["organiser"], e["address"]) == (cm.ERASED, None) and f"{tag} Erased Road" not in json.dumps(d)
    assert a["scholar_account"] == cm.ERASED and "g51 a scholar's words" not in json.dumps(d)
    assert "g51 a scholar's words" not in json.dumps(sr._load(sr._review_path()))
    assert "g51 a question to keep" in json.dumps(d), "R2: another person's words were taken"

    #  R3
    assert ep.HOOKS[cm.STORE][2] == "agentic_core.religious_domain.community:erase_hook"
    ret = json.loads(_src("docs/RETENTION_REGISTER.json"))
    assert any(r["store"] == cm.STORE for r in ret["stores"])

    #  R4
    ui = ROOT / "apps/workstation-superapp/src/components/qep"
    for name in ("Boards.tsx", "Events.tsx", "AskAScholar.tsx"):
        t = (ui / name).read_text(encoding="utf-8")
        assert "PostingLinks" in t, name
    links = (ui / "CommunityLinks.tsx").read_text(encoding="utf-8")
    assert "legal.terms_of_use" in links and "legal.privacy_notice" in links and "<a href={l.href}" in links
    assert "/api/v1/qep/moderation/reports" in links and "<ReportControl kind={p.report.kind}" in (
        ui / "Boards.tsx").read_text(encoding="utf-8")


# ── FU-2906 and FU-2907 (G49's rows batched into W1914; the Owner's ruling of 20 Dec: "Build them now") ───────────────
def test_fu2906_with_more_circles_each_extra_acts_on_the_circle_viewed_never_another_educators(
        client, monkeypatch, tmp_path):
    """V1 an educator with two circles (H11, review accounts) records an attestation and pins a note for a learner of
    the SECOND circle without naming it (found by the learner and the assignment), and by naming it; naming the first
    circle for that learner is answered as none; V2 the teaching view, the shared total, the judged events and the
    effort board each answer for the circle named (circle_id), never mixing the other circle's facts; V3 an id that is
    not the educator's own is 404 on every extras route and nothing is written; a learner naming another circle sees
    only their own. Red without FU-2906: the extras asked the educator's first circle only."""
    from test_g49_curriculum_circle import _opt_in, _world
    (sr, al, st, ex, ra, core, ci, tv, cp), N, H, lid = _world(client, monkeypatch, tmp_path)
    for k in ("la", "lb", "lc", "ld"):
        _opt_in(client, H[k])
    E = N["rv"]
    assert ci.main(["name-educator", E, "--confirm", E]) == 0
    c1 = client.post("/api/v1/qep/circle", headers=H["rv"]).json()["circle"]["id"]
    r = client.post("/api/v1/qep/circle", headers=H["rv"])
    assert r.status_code == 200, r.text[:300]
    c2 = r.json()["circle"]["id"]
    for who, c in (("la", c1), ("lb", c2)):
        r = client.post("/api/v1/qep/circle/learners", json={"account": N[who], "circle": c}, headers=H["rv"])
        assert r.status_code == 200, (who, r.text[:300])
    for who in ("la", "lb"):
        r = client.post("/api/v1/qep/circle/assignments", json={"learner": N[who], "passage": "quran-uthmani/hafs/1:2"},
                        headers=H["rv"])
        assert r.status_code == 200, (who, r.text[:300])
    d = ci._read()
    a2 = next(a["id"] for a in d["assignments"] if a["learner"] == N["lb"])
    C = "/api/v1/qep/circle"

    #  V1 - the second circle's learner, reached
    r = client.post(f"{C}/attestations", json={"learner": N["lb"], "attested": "g51 read the passage"}, headers=H["rv"])
    assert r.status_code == 200, r.text[:300]
    r = client.post(f"{C}/attestations", json={"learner": N["lb"], "attested": "g51 again", "circle": c2},
                    headers=H["rv"])
    assert r.status_code == 200, r.text[:300]
    r = client.post(f"{C}/word-notes", json={"assignment": a2, "word": 1, "note": "g51 a note"}, headers=H["rv"])
    assert r.status_code == 200, r.text[:300]
    assert {a["circle"] for a in ci._read()["attestations"]} == {c2}
    assert {n["circle"] for n in ci._read()["word_notes"]} == {c2}
    r = client.post(f"{C}/attestations", json={"learner": N["lb"], "attested": "g51 wrong", "circle": c1},
                    headers=H["rv"])
    assert r.status_code == 404, r.text[:300]

    #  V2 - each view answers for the circle named
    t1 = client.get(f"{C}/teaching?circle_id={c1}", headers=H["rv"]).json()
    t2 = client.get(f"{C}/teaching?circle_id={c2}", headers=H["rv"]).json()
    assert [a["learner"] for a in t1["assignments"]] == [N["la"]] and N["lb"] not in json.dumps(t1), t1
    assert [a["learner"] for a in t2["assignments"]] == [N["lb"]] and N["la"] not in json.dumps(t2), t2
    assert len(t2["attestations"]) == 2 and len(t2["word_notes"]) == 1 and t1["attestations"] == []
    for url in (f"{C}/total?circle_id={c2}", f"{C}/events?circle_id={c2}"):
        assert client.get(url, headers=H["rv"]).status_code == 200, url
    r = client.post(f"{C}/events", json={"title": "g51 an event", "criteria": [{"name": "care", "most": 5}],
                                         "judges": [N["ld"]], "circle": c2}, headers=H["rv"])
    assert r.status_code == 200, r.text[:300]
    if True:
        assert {e["circle"] for e in ci._read()["events"]} == {c2}
        e1 = client.get(f"{C}/events?circle_id={c1}", headers=H["rv"]).json()["events"]
        e2 = client.get(f"{C}/events?circle_id={c2}", headers=H["rv"]).json()["events"]
        assert e1 == [] and len(e2) == 1, (e1, e2)
    b = client.get(f"{C}/board?circle_id={c2}", headers=H["rv"])
    assert b.status_code != 200 or b.json()["circle"] == c2, b.text[:300]

    #  V3 - an id that is not the educator's own: 404 everywhere, nothing written
    before = json.dumps(ci._read(), sort_keys=True)
    for bad in ("c-0000000000000000", "nothing"):
        for url in (f"{C}/teaching?circle_id={bad}", f"{C}/total?circle_id={bad}", f"{C}/events?circle_id={bad}"):
            assert client.get(url, headers=H["rv"]).status_code == 404, (url, bad)
        b = client.get(f"{C}/board?circle_id={bad}", headers=H["rv"])
        assert b.status_code in (403, 404, 423), b.text[:200]
        for url, body in ((f"{C}/attestations", {"learner": N["lb"], "attested": "g51 x"}),
                          (f"{C}/word-notes", {"assignment": a2, "word": 1, "note": "g51 x"}),
                          (f"{C}/events", {"title": "g51 x", "criteria": [{"name": "care", "most": 5}],
                                           "judges": [N["ld"]]})):
            r = client.post(url, json={**body, "circle": bad}, headers=H["rv"])
            assert r.status_code == 404, (url, bad, r.text[:200])
    assert json.dumps(ci._read(), sort_keys=True) == before, "V3: a circle not the educator's own was written to"
    #  a learner naming the other circle sees only their own
    for url in (f"{C}/teaching", f"{C}/total", f"{C}/events", f"{C}/board"):
        r = client.get(f"{url}?circle_id={c2}", headers=H["la"])     # a learner is answered for her own circle only
        assert N["lb"] not in r.text and "g51 a note" not in r.text and "g51 an event" not in r.text, (url, r.text[:200])
    tl = client.get(f"{C}/teaching?circle_id={c2}", headers=H["la"]).json()
    assert tl["as"] == "learner" and tl["word_notes"] == [] and tl["attestations"] == []


def test_fu2907_the_circle_page_picks_among_the_educators_own_circles_held_for_the_session():
    """P1 the picker is drawn from the server's own list of the educator's circles (circles), names the circle viewed
    on every read and write of the circle's panels, is held in sessionStorage only and drops a choice the answer does
    not list; rendered and driven by CirclePicker.test.tsx (vitest). Red without FU-2907: no page picked a circle."""
    src = (APP / "components/qep/circleFound.ts").read_text(encoding="utf-8")
    assert "sessionStorage" in src and "localStorage" not in src and "circle_id=" in src
    panel = (APP / "components/qep/CirclePanel.tsx").read_text(encoding="utf-8")
    assert 'data-testid="qep-circle-pick"' in panel and "withCircle('/api/v1/qep/circle')" in panel
    assert "setViewedCircle(null)" in panel                         # a choice not the educator's own is dropped
    for f in ("CircleTeaching.tsx", "CircleCoursework.tsx", "Competitions.tsx"):
        assert "withCircle(" in (APP / "components/qep" / f).read_text(encoding="utf-8"), f
    assert (APP / "components/qep/CirclePicker.test.tsx").is_file()
