"""G28 (merged round "Organisation 2: communities and mentoring, 3D viewer, inheritance and completion": R06 (W2210,
W2211), R07 (W2212 with FU-1079, FU-2061, FU-2062), R10 (W2216, W2217 and the W2810 line)). One guard per absorbed brief
(test_w<id>_) and the round's registers. Sign-in on in this process only (monkeypatch), made-up accounts and stores in
each test's own folder; nothing touches the network, flips a switch, approves anything or deletes an entity.

The people (G17's world, the spine's _r02_people and _r04_seat): ann owns the entity EA (the owner); bo holds its seat
dir_finance; q holds cascade_cto; r owns another entity, Beta; adm is the administrator holding no seat."""
from __future__ import annotations

import ast
import json
import pathlib
import re
import sys
import uuid

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import _no_person_metadata, client  # noqa: E402,F401
from test_g17_org import _done, _got, _same, _snap, _world as _world17  # noqa: E402

NONE_ENTITY = "vsb-g28-names-none"
APP = ROOT / "apps" / "workstation-superapp" / "src"


def _world(client, monkeypatch, tmp_path, tag):
    from agentic_core.org import challenges, mentoring, pathways
    W = _world17(client, monkeypatch, tmp_path, tag)
    for mod, name in ((mentoring, "mentoring.json"), (challenges, "challenges.json"), (pathways, "pathways.json")):
        monkeypatch.setattr(mod, "_path", (lambda n: (lambda v: W["org"] / v / n))(name))
    return W


def _child(monkeypatch, who_id):
    from agentic_core.auth import core as _core
    monkeypatch.setattr(_core, "is_child_account", lambda u: isinstance(u, dict) and u.get("user_id") == who_id)


# ── W2210 (R06; P9.10 clause 1) - communities ─────────────────────────────────────────────────────────────────────────
def test_w2210_a_community_is_joined_and_left_by_the_persons_own_act_and_is_isolated_per_organisation(
        client, monkeypatch, tmp_path):
    """W2210 (P9.10 clause 1):
    L1 a member makes a community: its maker is its only member; nobody is added by another (a community named with
       members, on either route, is refused 422 and nothing is written);
    L2 every member sees it listed with only its title and whether they joined; a member who has not joined reads none
       of its messages (as for no channel); joining is their own act; leaving ends its reads at the next read;
    L3 isolation: Beta's owner and the administrator holding no seat are answered on every community route exactly as
       for an entity that names nothing (status, body, headers); a community's id used under another entity names
       nothing; a child's account is refused at the gate;
    L4 no answer carries per-person metadata (W2200's route census)."""
    from agentic_core.api import comms as capi
    W = _world(client, monkeypatch, tmp_path, "g28a")
    N, H, ea, beta, org = W["N"], W["H"], W["ea"], W["beta"], W["org"]
    cb = f"/api/v1/org/{ea}/communities"
    try:
        #  L1
        c = _got(client.post(cb, headers=H["bo"], json={"title": "made-up bakers' practice"}))
        cid = c["channel_id"]
        before = _snap(org)
        r = client.post(f"/api/v1/org/{ea}/channels", headers=H["ann"],
                        json={"kind": "community", "title": "x", "members": ["dir_finance"]})
        assert r.status_code == 422 and "own act" in r.json()["detail"], r.text[:200]
        assert client.post(cb, headers=H["ann"], json={"title": "x", "members": ["dir_finance"]}).status_code == 422
        assert _snap(org) == before, "L1: a refused community wrote"
        #  L2
        listed = _got(client.get(cb, headers=H["q"]))
        assert listed["communities"] == [{"channel_id": cid, "title": "made-up bakers' practice", "joined": False}]
        assert set(listed["communities"][0]) == {"channel_id", "title", "joined"}, "L2: more than title and joined"
        _got(client.post(f"/api/v1/org/{ea}/channels/{cid}/messages", headers=H["bo"],
                         json={"body": "made-up words", "idempotency_key": "g28a-1"}))
        msgs = f"/api/v1/org/{ea}/channels/{cid}/messages"
        assert client.get(msgs, headers=H["q"]).status_code == 404, "L2: read before joining"
        assert client.get(msgs, headers=H["ann"]).status_code == 404, "L2: the owner read a community not joined"
        assert _got(client.post(f"{cb}/{cid}/join", headers=H["q"]))["joined"] is True
        assert [m["body"] for m in _got(client.get(msgs, headers=H["q"]))["messages"]] == ["made-up words"]
        _got(client.post(f"{cb}/{cid}/leave", headers=H["q"]))
        assert client.get(msgs, headers=H["q"]).status_code == 404, "L2: leaving did not end the reads"
        assert client.post(f"{cb}/{cid}/leave", headers=H["q"]).status_code == 404
        assert _got(client.get(cb, headers=H["q"]))["communities"][0]["joined"] is False
        #  L3
        for who in ("r", "adm"):
            h = H[who] if who in H else None
            if h is None:
                continue
            for path, method in ((cb, "get"), (f"{cb}/{cid}/join", "post"), (f"{cb}/{cid}/leave", "post")):
                a = getattr(client, method)(path, headers=h)
                b = getattr(client, method)(path.replace(ea, NONE_ENTITY), headers=h)
                assert _same(a, b, ea, NONE_ENTITY) and a.status_code == 404, (who, path, a.status_code, a.text[:200])
        other = client.post(f"/api/v1/org/{beta}/communities/{cid}/join", headers=H["r"])
        assert other.status_code == 404 and other.json()["detail"] == capi.NOT_FOUND, other.text[:200]
        _child(monkeypatch, N["q_id"])
        ch = client.get(cb, headers=H["q"])
        assert ch.status_code == 403 and "child" in ch.json()["detail"], ch.text[:200]
        #  L4
        assert _no_person_metadata(listed) == []
    finally:
        _done(W)


# ── W2210 (R06; P9.10 clause 2) - mentoring, under the children's safeguards ─────────────────────────────────────────
def test_w2210_mentoring_both_opt_in_the_mentee_owns_the_plan_feedback_is_words_and_the_childrens_safeguards_hold(
        client, monkeypatch, tmp_path):
    """W2210 (P9.10 clause 2; MQ18; E3 of 11 Dec, the Owner named safeguarding lead 12 Dec):
    L1 an offer's expertise is shown "declared, not verified"; the pair is active only when both opted in (the mentee
       asks, the mentor accepts); before that nothing is kept of a plan;
    L2 the plan and notes are the mentee's: only the mentee writes, shares, takes back and removes (kept, words out);
       the mentor sees only what the mentee shares, at once; the entity's owner, another member, Beta's owner and the
       administrator read the pair as for an id that names nothing;
    L3 feedback is the mentor's words only: a planted score, rating or rank field is refused 422 (P9.1's census: the
       closed model), a bare mark is refused, and no answer carries per-person metadata;
    L4 THE CHILDREN'S SAFEGUARDS: a child's account is refused on every mentoring route (403), nothing written; a pair
       with a child as the other party is refused (SAFEGUARD) - a child is never alone with one adult in an unrecorded
       space; mentoring opens no room of its own (no live core call in the module); the live core still refuses a
       child any room with one adult;
    L5 a child's "tell someone" reaches the safeguarding lead, the Owner: the queue line is addressed to the lead, and
       every mentoring answer names the lead read from its one source;
    L6 THE AI IS NEVER THE ADULT, THE MENTOR OR THE DECIDER: an AI caller offers, asks, accepts and gives feedback
       nothing (403, AI_NEVER);
    L7 either party ends it by their own act; nothing is deleted;
    L8 (review 2) when the mentor leaves the entity, the pairing takes nothing new, but the mentee still takes back and
       removes their own items and ends the pairing (the plan and notes are the mentee's, to delete at any time)."""
    from agentic_core.auth import child_accounts as ca
    from agentic_core.live import rooms
    from agentic_core.org import meetings, mentoring
    W = _world(client, monkeypatch, tmp_path, "g28b")
    #  security review of G162 (2026-12-26), CHANGED ON PURPOSE: the lead is named only while an account is known as the lead's
    monkeypatch.setenv("WORKSTATION_OWNER_ID", W["N"]["adm"])
    N, H, ea, org = W["N"], W["H"], W["ea"], W["org"]
    mb = f"/api/v1/org/{ea}/mentoring"
    try:
        #  L1
        o = _got(client.post(f"{mb}/offers", headers=H["bo"], json={"expertise": "made-up bookkeeping"}))
        assert o["expertise_is"] == "declared, not verified" == mentoring.DECLARED
        assert _got(client.get(mb, headers=H["q"]))["offers"][0]["expertise_is"] == "declared, not verified"
        p = _got(client.post(f"{mb}/pairs", headers=H["q"], json={"offer_id": o["offer_id"]}))
        pid, acts = p["pair_id"], f"{mb}/pairs/{p['pair_id']}/acts"
        assert p["state"] == "asked" and p["opted_in"] == {"mentee": True, "mentor": False}
        r = client.post(acts, headers=H["q"], json={"act": "write", "kind": "plan", "text": "x", "shared": True})
        assert r.status_code == 409 and "opted in" in r.json()["detail"], r.text[:200]
        assert client.post(acts, headers=H["q"], json={"act": "accept"}).status_code == 409, "L1: the mentee accepted"
        assert _got(client.post(acts, headers=H["bo"], json={"act": "accept"}))["state"] == "active"
        #  L2
        kept = _got(client.post(acts, headers=H["q"], json={"act": "write", "kind": "plan", "text": "made-up plan",
                                                            "shared": True}))
        own = _got(client.post(acts, headers=H["q"], json={"act": "write", "kind": "note", "text": "made-up private",
                                                           "shared": False}))
        assert len(kept["items"]) == 1 and len(own["items"]) == 2
        seen = _got(client.get(f"{mb}/pairs/{pid}", headers=H["bo"]))
        assert [i["text"] for i in seen["items"]] == ["made-up plan"], "L2: the mentor saw what was not shared"
        assert client.post(acts, headers=H["bo"], json={"act": "write", "kind": "note", "text": "x"}).status_code == 409
        plan_id = kept["items"][0]["item_id"]
        assert client.post(acts, headers=H["bo"], json={"act": "unshare", "item_id": plan_id}).status_code == 404
        _got(client.post(acts, headers=H["q"], json={"act": "unshare", "item_id": plan_id}))
        assert _got(client.get(f"{mb}/pairs/{pid}", headers=H["bo"]))["items"] == [], "L2: taken back, still shown"
        gone = _got(client.post(acts, headers=H["q"], json={"act": "remove", "item_id": plan_id}))
        row = next(i for i in gone["items"] if i["item_id"] == plan_id)
        assert row["text"] is None and row["removed"] == mentoring.REMOVED
        assert "made-up plan" not in (org / ea / "mentoring.json").read_text(encoding="utf-8"), "L2: words kept"
        for who in ("ann", "r", "adm"):
            a = client.get(f"{mb}/pairs/{pid}", headers=H[who])
            b = client.get(f"{mb}/pairs/mp-000000000000", headers=H[who])
            assert a.status_code == 404 and _same(a, b, pid, "mp-000000000000"), (who, a.status_code, a.text[:200])
        #  L3
        before = _snap(org)
        for planted in ({"act": "feedback", "words": "good", "score": 8}, {"act": "feedback", "words": "x", "rank": 1},
                        {"act": "feedback", "words": "x", "rating": "5 stars"}):
            assert client.post(acts, headers=H["bo"], json=planted).status_code == 422, planted
        for mark in ("8/10", "9", "80%", "A+", "4 stars"):
            r = client.post(acts, headers=H["bo"], json={"act": "feedback", "words": mark})
            assert r.status_code == 422 and r.json()["detail"] == mentoring.FEEDBACK_WORDS_ONLY, (mark, r.text[:200])
        assert _snap(org) == before, "L3: a refused feedback wrote"
        fb = _got(client.post(acts, headers=H["bo"], json={"act": "feedback", "words": "Made-up words: a clear plan."}))
        assert fb["feedback"][0]["words"] == "Made-up words: a clear plan." and set(fb["feedback"][0]) == {"words", "at"}
        assert client.post(acts, headers=H["q"], json={"act": "feedback", "words": "self"}).status_code == 409
        assert _no_person_metadata(fb) == [] and _no_person_metadata(_got(client.get(mb, headers=H["q"]))) == []
        #  L4
        _child(monkeypatch, N["q_id"])
        before = _snap(org)
        for path, method, body in ((mb, "get", None), (f"{mb}/offers", "post", {"expertise": "x"}),
                                   (f"{mb}/pairs", "post", {"offer_id": o["offer_id"]}),
                                   (f"{mb}/pairs/{pid}", "get", None), (acts, "post", {"act": "end"})):
            r = getattr(client, method)(path, headers=H["q"], **({"json": body} if body is not None else {}))
            assert r.status_code == 403 and "child" in r.json()["detail"], (path, r.status_code, r.text[:200])
        assert _snap(org) == before, "L4: a child's request wrote"
        #  ...the other party a child: q offers, bo (an adult) asks - refused with the safeguard's words
        _child(monkeypatch, "nobody")
        qo = _got(client.post(f"{mb}/offers", headers=H["q"], json={"expertise": "made-up baking"}))
        _child(monkeypatch, N["q_id"])
        r = client.post(f"{mb}/pairs", headers=H["bo"], json={"offer_id": qo["offer_id"]})
        assert r.status_code == 403 and r.json()["detail"] == mentoring.safeguard_refused(), r.text[:200]
        r = client.post(acts, headers=H["bo"], json={"act": "feedback", "words": "Made-up words."})
        assert r.status_code == 403 and r.json()["detail"] == mentoring.safeguard_refused(), "L4: an active pair with a child"
        _child(monkeypatch, "nobody")
        tree = ast.parse((ROOT / "agentic_core/org/mentoring.py").read_text(encoding="utf-8"))
        names = {ast.unparse(n) for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))}
        assert not any("live" in x for x in names), ("L4: mentoring opened a room of its own", names)
        k = ("g28-mentoring", uuid.uuid4().hex)
        rooms.join(k, "adult-a")
        try:
            rooms.join(k, "child-a", child=True)
            raise AssertionError("L4: a child was alone with one adult in a room")
        except rooms.Refused as e:
            assert e.detail == rooms.SAFEGUARD
        rooms.leave(k, "adult-a")
        #  L5
        assert ca.SAFEGUARDING_LEAD == "the Owner"
        assert mentoring.safeguarding()["lead"] == ca.SAFEGUARDING_LEAD == fb["safeguarding"]["lead"]
        monkeypatch.setattr(ca, "queue_path", lambda: tmp_path / "safeguarding_queue.jsonl")
        told = ca.tell({"username": "made-up-child", "child": {"display_name": "Made-up"}}, "made-up worry", "/m")
        assert told["sent"] is True and ca.queue()[-1]["to"] == "the safeguarding lead" and ca.queue()[-1]["lead_named"]
        #  L6
        monkeypatch.setattr(meetings, "is_ai", lambda u: isinstance(u, dict) and u.get("user_id") == N["bo_id"])
        before = _snap(org)
        for path, body in ((f"{mb}/offers", {"expertise": "x"}), (acts, {"act": "feedback", "words": "AI words"}),
                           (acts, {"act": "accept"})):
            r = client.post(path, headers=H["bo"], json=body)
            assert r.status_code == 403 and r.json()["detail"] == mentoring.AI_NEVER, (path, r.text[:200])
        r = client.post(f"{mb}/pairs", headers=H["ann"], json={"offer_id": qo["offer_id"]})
        assert r.status_code in (200, 403), r.text[:200]
        monkeypatch.setattr(meetings, "is_ai", lambda u: False)
        #  L7
        ended = _got(client.post(acts, headers=H["q"], json={"act": "end"}))
        assert ended["state"] == "ended" and ended["ended"] == "ended by the mentee"
        doc = json.loads((org / ea / "mentoring.json").read_text(encoding="utf-8"))
        assert any(x["pair_id"] == pid for x in doc["pairs"]), "L7: a pair was deleted"
        #  L8 (review 2): the mentor leaves the entity; the mentee's own items stay theirs to take back and remove
        p2 = _got(client.post(f"{mb}/pairs", headers=H["q"], json={"offer_id": o["offer_id"]}))
        acts2 = f"{mb}/pairs/{p2['pair_id']}/acts"
        _got(client.post(acts2, headers=H["bo"], json={"act": "accept"}))
        mine = _got(client.post(acts2, headers=H["q"], json={"act": "write", "kind": "note", "text": "made-up later",
                                                             "shared": True}))
        item = mine["items"][0]["item_id"]
        _got(client.post(f"/api/v1/people/{ea}/seats/dir_finance/leave", headers=H["bo"]))
        r = client.post(acts2, headers=H["q"], json={"act": "write", "kind": "note", "text": "x"})
        assert r.status_code == 409 and "no longer a member" in r.json()["detail"], r.text[:200]
        r = client.post(acts2, headers=H["q"], json={"act": "share", "item_id": item})
        assert r.status_code == 409, ("L8: shared with a mentor who left", r.text[:200])
        assert _got(client.post(acts2, headers=H["q"], json={"act": "unshare", "item_id": item}))["items"][0][
            "shared"] is False
        gone = _got(client.post(acts2, headers=H["q"], json={"act": "remove", "item_id": item}))
        assert gone["items"][0]["text"] is None and gone["items"][0]["removed"] == mentoring.REMOVED
        assert "made-up later" not in (org / ea / "mentoring.json").read_text(encoding="utf-8"), "L8: words kept"
        assert _got(client.post(acts2, headers=H["q"], json={"act": "end"}))["state"] == "ended", "L8: not ended"
    finally:
        _done(W)


# ── W2210 (R06; P9.10 clause 3) - challenges ─────────────────────────────────────────────────────────────────────────
def test_w2210_a_challenge_is_judged_by_named_people_in_words_milestones_are_counts_and_nobody_is_ranked(
        client, monkeypatch, tmp_path):
    """W2210 (P9.10 clause 3):
    L1 a challenge states its criteria in words and names its judges by seat (people only; a seat no person holds is
       refused); every member reads it; another entity's owner and the administrator as for no entity;
    L2 an artefact is linked by id only where its linker may open it, and shown only to a reader who may;
    L3 only a named judge writes a judgement, in words: a planted score field is refused 422, a bare mark too;
    L4 team milestones are counts of people, said only at or above the minimum group size (5), never ranked; no answer
       carries per-person metadata."""
    from agentic_core.org import challenges
    W = _world(client, monkeypatch, tmp_path, "g28c")
    N, H, ea, org = W["N"], W["H"], W["ea"], W["org"]
    cb = f"/api/v1/org/{ea}/challenges"
    try:
        #  L1
        assert client.post(cb, headers=H["ann"], json={"title": "x", "criteria": ["y"], "judges": ["no_seat"]}
                           ).status_code == 422
        c = _got(client.post(cb, headers=H["ann"], json={"title": "made-up oven challenge",
                                                         "criteria": ["bakes evenly", "uses less power"],
                                                         "judges": ["dir_finance"]}))
        cid, acts = c["challenge_id"], f"{cb}/{c['challenge_id']}/acts"
        assert c["ranking"] == challenges.NO_RANKING and _got(client.get(cb, headers=H["q"]))["challenges"][0]["title"]
        for who in ("r", "adm"):
            a, b = client.get(cb, headers=H[who]), client.get(cb.replace(ea, NONE_ENTITY), headers=H[who])
            assert a.status_code == 404 and _same(a, b, ea, NONE_ENTITY), (who, a.text[:200])
        #  L2
        rec = _got(client.post(f"/api/v1/org/{ea}/knowledge", headers=H["q"], json={
            "kind": "lesson", "title": "made-up oven lesson", "body": "made-up words", "review_by": "2027-06-30"}))
        assert client.post(acts, headers=H["q"], json={"act": "link", "kind": "knowledge", "id": "kr-000000000000"}
                           ).status_code == 422
        linked = _got(client.post(acts, headers=H["q"], json={"act": "link", "kind": "knowledge",
                                                              "id": rec["record_id"]}))
        assert linked["links"][0]["opens"] is True and linked["links"][0]["title"] == "made-up oven lesson"
        #  L3
        assert client.post(acts, headers=H["q"], json={"act": "judge", "words": "x"}).status_code == 409
        assert client.post(acts, headers=H["bo"], json={"act": "judge", "words": "x", "score": 3}).status_code == 422
        assert client.post(acts, headers=H["bo"], json={"act": "judge", "words": "7/10"}).status_code == 422
        j = _got(client.post(acts, headers=H["bo"], json={"act": "judge", "words": "Made-up: it bakes evenly."}))
        assert j["judgements"][0]["words"] == "Made-up: it bakes evenly." and "score" not in json.dumps(j)
        #  L4
        for who in ("ann", "bo", "q"):
            _got(client.post(acts, headers=H[who], json={"act": "milestone", "team": "made-up crew", "milestone": "m1"}))
        got = _got(client.get(f"{cb}/{cid}", headers=H["q"]))["milestones"]
        assert got == [{"team": "made-up crew", "milestone": "m1", "people": challenges.FEWER}], got
        many = {"milestones": [{"by": f"p{i}", "team": t, "milestone": "m1"} for i in range(7) for t in ("b",)] +
                [{"by": f"p{i}", "team": "a", "milestone": "m1"} for i in range(2)]}
        assert challenges.milestone_counts(many) == [{"team": "a", "milestone": "m1", "people": challenges.FEWER},
                                                     {"team": "b", "milestone": "m1", "people": 7}]
        assert _no_person_metadata(j) == []
    finally:
        _done(W)


# ── W2210 (R06; P9.10 clause 4) - pathways ───────────────────────────────────────────────────────────────────────────
def test_w2210_pathway_progress_is_the_persons_own_shared_with_the_entitys_owner_only_by_their_act(
        client, monkeypatch, tmp_path):
    """W2210 (P9.10 clause 4; MQ18):
    L1 a pathway is an ordered list of the entity's knowledge records (and library items by id); a step the reader may
       not open says so; no certificate, no accreditation;
    L2 a person's progress is theirs: another member and the administrator read none of it (404 as for no pathway);
       the entity's owner sees it only after the person shares it by their own act, and not after they unshare;
    L3 the erasure's row takes the person's progress out whole."""
    from agentic_core.org import erase_hook_g28, pathways
    W = _world(client, monkeypatch, tmp_path, "g28d")
    N, H, ea, org = W["N"], W["H"], W["ea"], W["org"]
    pb = f"/api/v1/org/{ea}/pathways"
    try:
        rec = _got(client.post(f"/api/v1/org/{ea}/knowledge", headers=H["ann"], json={
            "kind": "training", "title": "made-up safety", "body": "made-up words", "review_by": "2027-06-30"}))
        p = _got(client.post(pb, headers=H["ann"], json={"title": "made-up induction", "steps": [
            {"kind": "knowledge", "id": rec["record_id"]}, {"kind": "library", "id": "lib-made-up"}]}))
        pid, acts = p["pathway_id"], f"{pb}/{p['pathway_id']}/acts"
        assert [s["kind"] for s in p["steps"]] == ["knowledge", "library"] and "no certificate" in p["is"]
        #  L2
        _got(client.post(acts, headers=H["bo"], json={"act": "done", "step": 0}))
        assert client.post(acts, headers=H["bo"], json={"act": "done", "step": 9}).status_code == 422
        mine = _got(client.get(f"{pb}/{pid}/progress", headers=H["bo"]))
        assert mine["yours"] == {"done": [0], "shared_with_owner": False}
        owner = _got(client.get(f"{pb}/{pid}/progress", headers=H["ann"]))
        assert owner["shared_with_you"] == [], "L2: the owner saw progress not shared"
        qread = _got(client.get(f"{pb}/{pid}/progress", headers=H["q"]))
        assert "shared_with_you" not in qread and "Made-up BO" not in json.dumps(qread), qread
        assert _got(client.get(f"{pb}/{pid}/progress", headers=H["q"]))["yours"]["done"] == []
        for who in ("adm", "r"):
            a = client.get(f"{pb}/{pid}/progress", headers=H[who])
            b = client.get(f"{pb}/pw-000000000000/progress".replace(ea, NONE_ENTITY), headers=H[who])
            assert a.status_code == 404 and b.status_code == 404, (who, a.text[:200])
        _got(client.post(acts, headers=H["bo"], json={"act": "share"}))
        assert [r["done"] for r in _got(client.get(f"{pb}/{pid}/progress", headers=H["ann"]))["shared_with_you"]] == [[0]]
        _got(client.post(acts, headers=H["bo"], json={"act": "unshare"}))
        assert _got(client.get(f"{pb}/{pid}/progress", headers=H["ann"]))["shared_with_you"] == []
        assert client.post(acts, headers=H["bo"], json={"act": "done", "step": 1, "score": 1}).status_code == 422
        #  L3
        assert erase_hook_g28(N["bo"], {"user_id": N["bo_id"]}) >= 1
        doc = json.loads((org / ea / "pathways.json").read_text(encoding="utf-8"))
        assert N["bo_id"] not in doc["progress"] and doc["pathways"][0]["pathway_id"] == pid
    finally:
        _done(W)


# ── W2210 - the erasure's one row ────────────────────────────────────────────────────────────────────────────────────
def test_w2210_the_erasure_takes_the_persons_words_from_mentoring_and_challenges_through_the_one_hook_row(
        client, monkeypatch, tmp_path):
    """The hook table's row "org_g28" (one row, integration I7) blanks what a person wrote in mentoring and challenges
    and takes their account id out, keeping every record; a community's members are a channel's, taken out by the
    channels' own erasure."""
    from agentic_core.auth import erase_person
    from agentic_core.org import comms, erase_hook_g28
    W = _world(client, monkeypatch, tmp_path, "g28e")
    N, H, ea, org = W["N"], W["H"], W["ea"], W["org"]
    try:
        assert erase_person.HOOKS["org_g28"][2] == "agentic_core.org:erase_hook_g28"
        assert sum(1 for v in erase_person.HOOKS.values() if v[2] == "agentic_core.org:erase_hook_g28") == 1
        mb = f"/api/v1/org/{ea}/mentoring"
        o = _got(client.post(f"{mb}/offers", headers=H["bo"], json={"expertise": "made-up secret expertise"}))
        p = _got(client.post(f"{mb}/pairs", headers=H["q"], json={"offer_id": o["offer_id"]}))
        acts = f"{mb}/pairs/{p['pair_id']}/acts"
        _got(client.post(acts, headers=H["bo"], json={"act": "accept"}))
        _got(client.post(acts, headers=H["q"], json={"act": "write", "kind": "note", "text": "made-up q words"}))
        _got(client.post(acts, headers=H["bo"], json={"act": "feedback", "words": "made-up bo words"}))
        c = _got(client.post(f"/api/v1/org/{ea}/challenges", headers=H["ann"], json={
            "title": "made-up", "criteria": ["c"], "judges": ["dir_finance"]}))
        _got(client.post(f"/api/v1/org/{ea}/challenges/{c['challenge_id']}/acts", headers=H["bo"],
                         json={"act": "judge", "words": "made-up judge words"}))
        com = _got(client.post(f"/api/v1/org/{ea}/communities", headers=H["bo"], json={"title": "made-up c"}))
        assert erase_hook_g28(N["bo"], {"user_id": N["bo_id"]}) >= 4
        assert comms.erase_channels(N["bo_id"]) >= 1
        for name in ("mentoring.json", "challenges.json", "channels.json"):
            raw = (org / ea / name).read_text(encoding="utf-8")
            assert N["bo_id"] not in raw and "made-up bo words" not in raw and "made-up judge words" not in raw, name
            assert "made-up secret expertise" not in raw, name
        doc = json.loads((org / ea / "mentoring.json").read_text(encoding="utf-8"))
        assert doc["pairs"][0]["state"] == "ended" and doc["pairs"][0]["items"][0]["text"] == "made-up q words"
        assert com["channel_id"] in (org / ea / "channels.json").read_text(encoding="utf-8"), "a community was deleted"
    finally:
        _done(W)


# ── G28 review 1 - the lead on every mentoring answer; a child or an AI never a challenge's judge ─────────────────────
def test_g28_review1_every_mentoring_answer_names_the_lead_and_no_child_or_ai_judges_a_challenge(
        client, monkeypatch, tmp_path):
    """G28 review 1 (P9.10 clause 2's BUILT line: the safeguarding lead is named on every mentoring answer; a child never
    reaches a challenge; no AI decides one):
    L1 an offer's answer (made, listed, withdrawn) names the safeguarding lead, the Owner, from its one source; the
       refusal of a pairing with a child names the lead too;
    L2 a challenge naming as judge a seat held by a child's account is refused 403 and nothing is written; the same for
       a seat held by an AI; an adult's seat is accepted."""
    from agentic_core.auth import child_accounts as ca
    from agentic_core.org import meetings, mentoring
    W = _world(client, monkeypatch, tmp_path, "g28r1")
    #  security review of G162 (2026-12-26), CHANGED ON PURPOSE: the lead is named only while an account is known as the lead's
    monkeypatch.setenv("WORKSTATION_OWNER_ID", W["N"]["adm"])
    N, H, ea, org = W["N"], W["H"], W["ea"], W["org"]
    mb, cb = f"/api/v1/org/{ea}/mentoring", f"/api/v1/org/{ea}/challenges"
    try:
        #  L1
        o = _got(client.post(f"{mb}/offers", headers=H["bo"], json={"expertise": "made-up bookkeeping"}))
        assert o["safeguarding"]["lead"] == ca.SAFEGUARDING_LEAD == "the Owner", o
        listed = _got(client.get(mb, headers=H["q"]))["offers"]
        assert listed and all(x["safeguarding"]["lead"] == "the Owner" for x in listed), listed
        w = _got(client.post(f"{mb}/offers/{o['offer_id']}/withdraw", headers=H["bo"]))
        assert w["state"] == "withdrawn" and w["safeguarding"]["lead"] == "the Owner", w
        qo = _got(client.post(f"{mb}/offers", headers=H["q"], json={"expertise": "made-up baking"}))
        _child(monkeypatch, N["q_id"])
        r = client.post(f"{mb}/pairs", headers=H["bo"], json={"offer_id": qo["offer_id"]})
        assert r.status_code == 403 and r.json()["detail"].startswith(mentoring.SAFEGUARD), r.text[:200]
        assert "safeguarding lead (the Owner)" in r.json()["detail"], r.text[:300]
        #  L2
        before = _snap(org)
        r = client.post(cb, headers=H["ann"], json={"title": "made-up", "criteria": ["x"], "judges": ["cascade_cto"]})
        assert r.status_code == 403 and "child" in r.json()["detail"] and "the Owner" in r.json()["detail"], r.text[:300]
        assert _snap(org) == before, "L2: a challenge naming a child as judge wrote"
        _child(monkeypatch, "nobody")
        monkeypatch.setattr(meetings, "is_ai", lambda u: isinstance(u, dict) and u.get("user_id") == N["q_id"])
        r = client.post(cb, headers=H["ann"], json={"title": "made-up", "criteria": ["x"], "judges": ["cascade_cto"]})
        assert r.status_code == 403 and "AI" in r.json()["detail"], r.text[:300]
        assert _snap(org) == before, "L2: a challenge naming an AI as judge wrote"
        monkeypatch.setattr(meetings, "is_ai", lambda u: False)
        _got(client.post(cb, headers=H["ann"], json={"title": "made-up", "criteria": ["x"], "judges": ["cascade_cto"]}))
    finally:
        _done(W)


# ── W2211 (R06; P9.11) - the headquarters ────────────────────────────────────────────────────────────────────────────
def test_w2211_every_headquarters_room_opens_a_real_page_or_says_not_built_and_the_page_guard_row_exists():
    """W2211 (P9.11): the plan's rooms (the Chief's office, boardroom, operations, departments, academy, library, labs,
    studios, quality, build-to-order) each name a route the app serves (App.tsx) or the sentence "not built"; the
    library room is navigation over the entity's knowledge records only; the page guard census holds a row for the
    component; the component reads in light and dark (semantic tokens only, no raw hex) and honours reduced motion.
    The rendered test (Headquarters.test.tsx) clicks every room."""
    src = (APP / "components/org/Headquarters.tsx").read_text(encoding="utf-8")
    app = (APP / "App.tsx").read_text(encoding="utf-8")
    rooms_ = re.findall(r"\{ id: '([a-z_]+)', name: '([^']+)', to: (null|'[^']*')", src)
    names = {n for _, n, _ in rooms_}
    for want in ("Chief\u2019s office", "Boardroom", "Operations", "Departments", "Academy", "Library", "Labs", "Studios",
                 "Quality", "Build to order"):
        assert want in names, (want, names)
    for rid, name, to in rooms_:
        if to == "null":
            continue
        path = to.strip("'")
        assert re.search(r"path=[\"']" + re.escape(path) + r"[\"']", app), (name, path, "no such route in App.tsx")
    assert "not built" in src and "prefers-reduced-motion" in src and not re.search(r"#[0-9a-fA-F]{3,8}\b", src)
    census = json.loads((ROOT / "docs/PAGE_GUARD_CENSUS.json").read_text(encoding="utf-8"))
    assert "components/org/Headquarters.tsx" in json.dumps(census), "the page guard census has no row"


# ── W2212 (R07; P9.12) - the 3D viewer ───────────────────────────────────────────────────────────────────────────────
def test_w2212_the_3d_viewer_loads_only_local_listed_licensed_models_bounded_and_executes_nothing_from_them():
    """W2212 (P9.12; FU-2217: no model is supplied, so a labelled placeholder stands, E10):
    L1 docs/MODELS.json: every row is local (a path under /models/, never a scheme or a host), licensed or authored, a
       row of docs/SOURCES.json, its size bounded by the file's cap; the placeholder row is authored in code;
    L2 ModelViewer.tsx (with modelGuard.ts) refuses at load a model with no row, no SOURCES row, a path with a scheme,
       a host or "..", or a size above the cap; it fetches only the listed same-origin path; it executes nothing from a
       model file (no eval, no Function, no script element, no dynamic import of a model's URL, no external buffer or
       image URI accepted); the scene is labelled "simulated, not training certification"; an XR control is shown
       only where navigator.xr says the session is supported; a 2D fallback (the SOP text) when WebGL is absent;
    L3 FU-1079, FU-2061 and FU-2062 stay open, each with this round's note: nothing connects outward, so no publisher's
       page was read."""
    models = json.loads((ROOT / "docs/MODELS.json").read_text(encoding="utf-8"))
    sources = json.loads((ROOT / "docs/SOURCES.json").read_text(encoding="utf-8"))
    ids = {r.get("id") for r in (sources.get("sources") or sources.get("rows") or [])} if isinstance(sources, dict) \
        else {r.get("id") for r in sources}
    cap = models["max_bytes"]
    assert isinstance(cap, int) and 0 < cap <= 20 * 1024 * 1024 and models["outside_hosts"] == []
    assert models["rows"], "no row"
    for row in models["rows"]:
        assert row["licence"] in ("authored", "CC0-1.0", "CC-BY-4.0") and row["sources_row"] in ids, row
        if row["kind"] == "placeholder":
            assert row["path"] is None and row["authored_in"].endswith(".tsx"), row
            continue
        assert row["path"].startswith("/models/") and "://" not in row["path"] and ".." not in row["path"], row
        assert isinstance(row["bytes"], int) and 0 < row["bytes"] <= cap, row
    guard = (APP / "components/immersive/modelGuard.ts").read_text(encoding="utf-8")
    viewer = (APP / "components/immersive/ModelViewer.tsx").read_text(encoding="utf-8")
    both = guard + viewer
    for bad in (r"\beval\(", r"new Function\(", r"createElement\(['\"]script", r"import\(\s*(?!['\"])", r"https?://",
                r"innerHTML", r"\.load\(", r"loadAsync", r"XMLHttpRequest", r"WebSocket"):
        assert not re.search(bad, both), bad
    assert "GLTFLoader().parse(buf" in viewer and "checkBytes(buf" in viewer, "a file is parsed only after its check"
    assert "simulated, not training certification" in viewer and "isSessionSupported" in viewer
    assert "MODELS.json" in viewer and "max_bytes" in guard and "sources_row" in guard
    rows = {r["id"]: r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    #  CHANGED ON PURPOSE (G174, 2026-12-26, the Owner's sitting I): both pages were read later and both rows closed
    for fu, st in (("FU-1079", "open"), ("FU-2061", "done"), ("FU-2062", "done")):
        assert rows[fu]["status"] == st and "G28" in rows[fu]["note"], fu


# ── W2216 (R10; P9.14) - inheritance, and the W2810 line ─────────────────────────────────────────────────────────────
def _birth_writers():
    """Every place in agentic_core/ (but the profile's own module) that enters assurance.entity.birth."""
    out = []
    for p in sorted((ROOT / "agentic_core").rglob("*.py")):
        rel = p.relative_to(ROOT).as_posix()
        if rel == "agentic_core/assurance/entity.py":
            continue
        tree = ast.parse(p.read_text(encoding="utf-8"))
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and (n.module or "").endswith("assurance.entity") and any(
                    a.name == "birth" for a in n.names):
                out.append(rel)
            if isinstance(n, ast.Attribute) and n.attr == "birth" and (
                    ast.unparse(n.value).endswith("entity") or ast.unparse(n.value).startswith("_ae")):
                out.append(rel)
    return sorted(set(out))


def test_w2216_the_genesis_hook_is_the_one_birth_writer_and_a_new_entity_inherits_code_never_data(
        client, monkeypatch, tmp_path):
    """W2216 (P9.14 clauses 1-3; I9; the W2810 line):
    L1 the census of birth writers: only agentic_core/org/genesis_hook.py enters assurance.entity.birth, and
       /establish's write goes through it (api/genesis.py imports born from the hook);
    L2 Genesis makes Beta (the hook's birth around the entity store's one writer): its one profile is written "at
       birth"; the census over every P9 store and N07's scope reads zero for it; it names what is inherited (code) and
       what is never (members, messages, transcripts, knowledge, assignments, pay runs, private records, credentials,
       governance privileges) and that the lab is not eligible;
    L3 Beta's owner reads nothing of Alpha on every P9 route and stream: answered exactly as for an entity that names
       nothing (status, body, headers), with Alpha's records in every store;
    L4 the census is the entity's owner's only."""
    from agentic_core.api import vsb as _vsb
    from agentic_core.assurance import entity as ae
    from agentic_core.org import genesis_hook
    #  L1
    assert _birth_writers() == ["agentic_core/org/genesis_hook.py"], _birth_writers()
    src = (ROOT / "agentic_core/api/genesis.py").read_text(encoding="utf-8")
    assert "from agentic_core.org.genesis_hook import born as _birth2810" in src
    W = _world(client, monkeypatch, tmp_path, "g28f")
    N, H, ea, org = W["N"], W["H"], W["ea"], W["org"]
    b2 = f"vsb-{uuid.uuid4().hex[:10]}"
    try:
        #  Alpha's records in every store this round reaches
        ch = _got(client.post(f"/api/v1/org/{ea}/channels", headers=H["ann"],
                              json={"kind": "group", "title": "made-up", "members": ["dir_finance"]}))
        _got(client.post(f"/api/v1/org/{ea}/channels/{ch['channel_id']}/messages", headers=H["ann"],
                         json={"body": "alpha words", "idempotency_key": "g28f-1"}))
        rec = _got(client.post(f"/api/v1/org/{ea}/knowledge", headers=H["ann"], json={
            "kind": "policy", "title": "alpha policy", "body": "alpha body", "review_by": "2027-06-30"}))
        com = _got(client.post(f"/api/v1/org/{ea}/communities", headers=H["ann"], json={"title": "alpha c"}))
        off = _got(client.post(f"/api/v1/org/{ea}/mentoring/offers", headers=H["bo"], json={"expertise": "alpha"}))
        pair = _got(client.post(f"/api/v1/org/{ea}/mentoring/pairs", headers=H["q"], json={"offer_id": off["offer_id"]}))
        cg = _got(client.post(f"/api/v1/org/{ea}/challenges", headers=H["ann"], json={
            "title": "alpha", "criteria": ["c"], "judges": ["dir_finance"]}))
        pw = _got(client.post(f"/api/v1/org/{ea}/pathways", headers=H["ann"], json={
            "title": "alpha", "steps": [{"kind": "knowledge", "id": rec["record_id"]}]}))
        alpha = genesis_hook.census(ea)
        assert alpha["fresh"] is False and all(r["records"] is not None for r in alpha["stores"]), alpha
        held = {r["store"]: r["records"] for r in alpha["stores"]}
        for store in ("seats and their fills (members)", "channels and communities", "messages",
                      "knowledge records and answers", "mentoring offers and pairs", "challenges",
                      "pathways and progress"):
            assert held[store] >= 1, ("the census does not count Alpha's records", store, held)
        #  L2 GENESIS MAKES BETA
        with genesis_hook.born(b2):
            _vsb._save_vsb({"vsb_id": b2, "name": "made-up Beta two", "owner_id": N["r"],
                            "owner_account_id": N["r_id"]})
        h = ae.history(b2)
        assert len(h) == 1 and h[0]["written"] == "at birth: /establish", h
        beta = _got(client.get(f"/api/v1/org/{b2}/inheritance", headers=H["r"]))
        assert beta["fresh"] is True and all(r["records"] == 0 for r in beta["stores"]), beta
        assert len(beta["stores"]) == len(genesis_hook.STORES) >= 13
        assert set(beta["never_inherited"]) == {"members", "messages", "transcripts", "knowledge", "assignments",
                                                "pay runs", "private records", "credentials", "governance privileges"}
        assert beta["lab"] == "lab: not eligible until the Owner says"
        #  L3 BETA'S OWNER READS NOTHING OF ALPHA
        ids = {"ch": ch["channel_id"], "kr": rec["record_id"], "com": com["channel_id"], "mp": pair["pair_id"],
               "cg": cg["challenge_id"], "pw": pw["pathway_id"], "mo": off["offer_id"]}
        reads = ["view", "channels", f"channels/{ids['ch']}/messages", "meetings", "assignments", "knowledge",
                 f"knowledge/{ids['kr']}", "communities", "mentoring", f"mentoring/pairs/{ids['mp']}", "challenges",
                 f"challenges/{ids['cg']}", "pathways", f"pathways/{ids['pw']}/progress", "observations",
                 "inheritance", "messages/export"]
        writes = [(f"communities/{ids['com']}/join", {}), (f"mentoring/pairs", {"offer_id": ids["mo"]}),
                  (f"mentoring/pairs/{ids['mp']}/acts", {"act": "end"}),
                  (f"challenges/{ids['cg']}/acts", {"act": "milestone", "team": "t", "milestone": "m"}),
                  (f"pathways/{ids['pw']}/acts", {"act": "done", "step": 0})]
        before = _snap(org)
        for who in ("r",):
            for rel in reads:
                a = client.get(f"/api/v1/org/{ea}/{rel}", headers=H[who])
                b = client.get(f"/api/v1/org/{NONE_ENTITY}/{rel}", headers=H[who])
                #  the export is the caller's own words (none here): the same answer as for no entity, nothing of Alpha
                want = 200 if rel == "messages/export" else 404
                assert a.status_code == want and _same(a, b, ea, NONE_ENTITY), (rel, a.status_code, a.text[:200])
                assert "alpha" not in a.text.lower(), rel
            for rel, body in writes:
                a = client.post(f"/api/v1/org/{ea}/{rel}", headers=H[who], json=body)
                b = client.post(f"/api/v1/org/{NONE_ENTITY}/{rel}", headers=H[who], json=body)
                assert a.status_code == 404 and _same(a, b, ea, NONE_ENTITY), (rel, a.status_code, a.text[:200])
            #  ...and Alpha's ids under Beta's own entity name nothing
            for rel in (f"channels/{ids['ch']}/messages", f"knowledge/{ids['kr']}", f"challenges/{ids['cg']}",
                        f"mentoring/pairs/{ids['mp']}", f"pathways/{ids['pw']}/progress"):
                a = client.get(f"/api/v1/org/{b2}/{rel}", headers=H[who])
                assert a.status_code in (404, 423), (rel, a.status_code, a.text[:200])
            st = client.get(f"/api/v1/org/{ea}/channels/stream", headers=H[who])
            sn = client.get(f"/api/v1/org/{NONE_ENTITY}/channels/stream", headers=H[who])
            assert st.status_code == 404 and _same(st, sn, ea, NONE_ENTITY), st.text[:200]
        assert _snap(org) == before, "L3: Beta's owner changed something of Alpha"
        #  L4
        for who in ("bo", "q", "adm"):
            assert client.get(f"/api/v1/org/{ea}/inheritance", headers=H[who]).status_code == 404, who
    finally:
        _done(W)
        pathlib.Path(_vsb._vsb_path(b2)).unlink(missing_ok=True)


def test_fu2735_genesis_drives_establish_end_to_end_for_beta_and_betas_owner_reads_nothing_of_alpha(
        client, monkeypatch, tmp_path):
    """FU-2735 (merged round G59; P9.15 clause 1, census C1; journey step 8): Beta is made by POST
    /api/v1/genesis/establish on the floor, with sign-in on and made-up people (its owner R signed in), not inside the
    hook by hand: its one profile is written "at birth: /establish" through the hook; the census reads zero in every
    P9 store; and the same isolation legs as test_w2216_ hold for Beta's owner over Alpha (every P9 read, write and
    stream answered as for an entity that names nothing, nothing of Alpha changed)."""
    from agentic_core.api import vsb as _vsb
    from agentic_core.assurance import entity as ae
    from agentic_core.org import genesis_hook
    from test_g17_org import _same, _snap
    W = _world(client, monkeypatch, tmp_path, "g59j")
    N, H, ea, org = W["N"], W["H"], W["ea"], W["org"]
    made = []
    try:
        ch = _got(client.post(f"/api/v1/org/{ea}/channels", headers=H["ann"],
                              json={"kind": "group", "title": "made-up", "members": ["dir_finance"]}))
        _got(client.post(f"/api/v1/org/{ea}/channels/{ch['channel_id']}/messages", headers=H["ann"],
                         json={"body": "alpha words", "idempotency_key": "g59j-1"}))
        rec = _got(client.post(f"/api/v1/org/{ea}/knowledge", headers=H["ann"], json={
            "kind": "policy", "title": "alpha policy", "body": "alpha body", "review_by": "2027-06-30"}))
        r = client.post("/api/v1/genesis/establish", headers=H["r"], json={
            "problem": "g59 a made-up community bakery", "name": f"G59 Beta {uuid.uuid4().hex[:4]}", "concept": "c",
            "design": "d", "commercialisation": "m", "ship_output": False, "entity_type": "ltd"})
        assert r.status_code == 200, r.text[:300]
        b2 = r.json()["vsb_id"]
        made.append(b2)
        h = ae.history(b2)
        assert len(h) == 1 and h[0]["written"] == "at birth: /establish", h
        assert (_vsb._load_vsb(b2) or {}).get("owner_id") == N["r"], "Beta is not its signed-in owner's"
        beta = _got(client.get(f"/api/v1/org/{b2}/inheritance", headers=H["r"]))
        assert beta["fresh"] is True and all(x["records"] == 0 for x in beta["stores"]), beta
        assert len(beta["stores"]) == len(genesis_hook.STORES)
        before = _snap(org)
        for rel in ("view", "channels", f"channels/{ch['channel_id']}/messages", "meetings", "assignments",
                    "knowledge", f"knowledge/{rec['record_id']}", "communities", "mentoring", "challenges",
                    "pathways", "observations", "inheritance"):
            a = client.get(f"/api/v1/org/{ea}/{rel}", headers=H["r"])
            b = client.get(f"/api/v1/org/{NONE_ENTITY}/{rel}", headers=H["r"])
            assert a.status_code == 404 and _same(a, b, ea, NONE_ENTITY), (rel, a.status_code, a.text[:200])
            assert "alpha" not in a.text.lower(), rel
        for rel in (f"channels/{ch['channel_id']}/messages", f"knowledge/{rec['record_id']}"):
            assert client.get(f"/api/v1/org/{b2}/{rel}", headers=H["r"]).status_code in (404, 423), rel
        st = client.get(f"/api/v1/org/{ea}/channels/stream", headers=H["r"])
        sn = client.get(f"/api/v1/org/{NONE_ENTITY}/channels/stream", headers=H["r"])
        assert st.status_code == 404 and _same(st, sn, ea, NONE_ENTITY), st.text[:200]
        assert _snap(org) == before, "Beta's owner changed something of Alpha"
    finally:
        _done(W)
        for b in made:                                   # this test's own made-up record file, not an entity's deletion
            pathlib.Path(_vsb._vsb_path(b)).unlink(missing_ok=True)


# ── W2217 (R10; P9.15) - the matrix, the journey, and P9's completion record ─────────────────────────────────────────
def _test_names():
    out = set()
    for p in sorted((ROOT / "integration_tests").glob("test_*.py")):
        for m in re.finditer(r"^(?:async )?def (test_\w+)\(", p.read_text(encoding="utf-8"), re.M):
            out.add(f"{p.name}::{m.group(1)}")
    return out


def test_w2217_every_matrix_row_and_journey_step_resolves_to_a_test_and_p9s_completion_record_is_written():
    """W2217 (P9.15; census C1 and C9): docs/P9_MATRIX.json holds the 24 rows of the matrix, each a guard leg (a test
    the tree has, file and name) or a named refusal; the journey's nine steps each name their guard or "not built: why";
    FABLE's P9 block carries the completion line of P9.10 to P9.15, each citing its guard, with no word "compliant"."""
    m = json.loads((ROOT / "docs/P9_MATRIX.json").read_text(encoding="utf-8"))
    names = _test_names()
    assert len(m["matrix"]) == 24 and len({r["row"] for r in m["matrix"]}) == 24
    for r in m["matrix"]:
        assert bool(r.get("guard")) != bool(r.get("refusal")), r
        if r.get("guard"):
            assert r["guard"] in names, ("a matrix row names no test", r)
    assert [s["step"] for s in m["journey"]] == list(range(1, 10))
    for s in m["journey"]:
        assert (s.get("guard") in names) or str(s.get("not_built", "")).startswith("not built: "), s
    fable = (ROOT / "docs/FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8")
    for item, guard in (("P9.10", "test_w2210_"), ("P9.11", "test_w2211_"), ("P9.12", "test_w2212_"),
                        ("P9.14", "test_w2216_"), ("P9.15", "test_w2217_")):
        #  an item the plan marks done reads "✅ DONE W####" before its title (the P6 and P9 records audit marked
        #  P9.10 and P9.11 done on 2026-12-13)
        block = fable[re.search(rf"^ {re.escape(item)} (?:✅ DONE W\d+ )?[A-Z]", fable, re.M).start():]
        block = block[:block.index("ROUNDS:")]
        assert "BUILT (G28" in block and guard in block, item
        assert "compliant" not in block.lower(), item


# ── the registers ────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g28_registers_the_files_the_stores_and_the_switches():
    """The round's rows: one hook row; the three stores in the retention register erased by it; the protected paths;
    the five switches untouched in the new files; the files LF and UTF-8 with no address, model id or home path."""
    from agentic_core.auth import erase_person
    assert "org_g28" in erase_person.HOOKS
    reg = json.loads((ROOT / "docs/RETENTION_REGISTER.json").read_text(encoding="utf-8"))
    rows = reg["stores"] if isinstance(reg, dict) and "stores" in reg else reg
    rows = rows if isinstance(rows, list) else next(v for v in reg.values() if isinstance(v, list))
    for mod in ("mentoring", "challenges", "pathways"):
        row = [r for r in rows if isinstance(r, dict) and r.get("store") == f"computed:agentic_core/org/{mod}.py:_path"]
        assert len(row) == 1 and "org_g28" in row[0]["erasure"]["method"], mod
    pp = json.dumps(json.loads((ROOT / "docs/PROTECTED_PATHS.json").read_text(encoding="utf-8")))
    for f in ("agentic_core/org/genesis_hook.py", "agentic_core/org/mentoring.py", "docs/MODELS.json"):
        assert f in pp, f
    files = ["agentic_core/org/" + f for f in ("mentoring.py", "challenges.py", "pathways.py", "genesis_hook.py")]
    files += ["integration_tests/test_g28_org2.py", "docs/MODELS.json", "docs/P9_MATRIX.json"]
    files += ["apps/workstation-superapp/src/components/org/" + f for f in (
        "Community.tsx", "Mentoring.tsx", "Headquarters.tsx")]
    files += ["apps/workstation-superapp/src/components/immersive/" + f for f in ("ModelViewer.tsx", "modelGuard.ts")]
    for rel in files:
        raw = (ROOT / rel).read_bytes()
        raw.decode("utf-8")
        assert b"\r\n" not in raw, rel
        for sw in ("AUTH_ENABLED", "SELF_SERVE_SIGNUP", "AI_ALLOW_" + "EXTERNAL", "REAL_MONEY_ENABLED",
                   "SOLE_TRADER_PACK_ENABLED"):
            assert not re.search(sw.encode() + rb"\s*=\s*['\"]?(1|true|on|yes)", raw, re.I), (rel, sw)
        assert not re.search(rb"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", raw), (rel, "an address")
        assert not re.search(rb"[\w.]+@[\w-]+\.[a-z]{2,}", raw), (rel, "an email")
        assert not re.search(rb"/ho" + rb"me/|C:\\\\Users|claude-[a-z]+-\d", raw), (rel, "a home path or model id")


def test_the_release_image_carries_every_file_the_pages_read_from_outside_their_folder():
    """The image's build type-checks the pages and their tests with only what the Dockerfile copies, so a file imported from
    outside the app and not copied stops the image from being built, which no other test sees (2026-12-27, W3544's page test)."""
    import pathlib
    import re
    root = pathlib.Path(__file__).resolve().parents[1]
    app = root / "apps" / "workstation-superapp"
    #  the pages' own stage alone: what a later stage copies is not there when they are built
    pages = re.split(r"(?m)^FROM ", (root / "Dockerfile").read_text(encoding="utf-8"))[1]
    assert " AS pages\n" in pages and "npm run build" in pages, pages[:80]
    copied = set(re.findall(r"(?m)^COPY (\S+) \./\S+$", pages))
    read = set()
    for f in [*(app / "src").rglob("*.ts"), *(app / "src").rglob("*.tsx")]:
        #  a ?raw import is any text to the type check, and only a test's own run opens it
        for ref in re.findall(r"""(?:from|import)\s*\(?\s*['"](\.\./[^'"?]+)['"]""", f.read_text(encoding="utf-8")):
            at = (f.parent / ref).resolve()
            if not at.is_relative_to(app):
                read.add(at.relative_to(root).as_posix())
    assert {"docs/MODELS.json", "agentic_core/ai/outside_doors.json"} <= read, ("the reading found less than there is", read)
    missing = {r for r in read if not any(r == c or r.startswith(c.rstrip("/") + "/") for c in copied)}
    assert not missing, ("the pages read a file the release image's build is not given: add a COPY line to the Dockerfile", missing)
