"""G49 (merged round "Curriculum and the circle": W1907 (P6.3 clauses 4 and 8), X4 (P6.4 clause 5), W1909 (P6.5 clauses
1-3), FU-2075, FU-2141, FU-2140 and FU-2878; rows FU-2823, FU-2824, FU-2825). One guard per absorbed brief
(test_w1907_, test_x4_, test_w1909_, test_fu2075_, test_fu2141_, test_fu2140_, test_fu2878_) and the round's own
registers (test_g49_). Sign-in on in this process only (monkeypatch); made-up accounts and stores in each test's own
folder. Nothing connects outward, no switch is set outside monkeypatch, nothing is approved by code (a made-up scholar
decides at the decide route, as a person), released or deleted but a made-up person's own records. Arabic letters are
built from code points, never typed."""
from __future__ import annotations

import json
import pathlib
import re
import sys
import time
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import _w1729_sign_in, _w1905_lesson, _w1905_setup, client  # noqa: E402,F401

APP = ROOT / "apps/workstation-superapp/src"


def _ar(*cps):
    return "".join(chr(c) for c in cps)                 # built from code points, never typed


def _opt_in(client, h):
    w = client.get("/api/v1/qep/consent", headers=h).json()["wording_hash"]
    r = client.post("/api/v1/qep/consent/opt-in", json={"wording_hash": w}, headers=h)
    assert r.status_code == 200, r.text[:300]


def _world(client, monkeypatch, tmp_path):
    """W1905's world (sign-in on, the roster, the review and lesson stores, two made-up open tracks, the made-up
    accounts), with the circle's store, the vetting store and two more adult review accounts on this test's files; a
    lesson by a named author approved by a made-up rostered scholar at the decide route."""
    (sr, al, st, ex, ra, core), N, H, pw = _w1905_setup(client, monkeypatch, tmp_path)
    from agentic_core.auth import teacher_vetting as tv
    from agentic_core.religious_domain import circle as ci
    from agentic_core.religious_domain.authored_lessons import completion as cp
    monkeypatch.setattr(ci, "_path", lambda: tmp_path / "g49_circle.json")
    monkeypatch.setattr(ci, "_recordings_dir", lambda: tmp_path / "g49_recordings")
    monkeypatch.setattr(tv, "_path", lambda: tmp_path / "g49_vetting.json")
    monkeypatch.setattr(cp, "_dir", lambda: (tmp_path / "g49_done").mkdir(exist_ok=True) or tmp_path / "g49_done")
    run = N["la"].rsplit("-", 1)[1]
    for k in ("lc", "ld"):
        N[k] = f"w1905-{k}-{run}"
        acct, why = ra.make(N[k], hashed=core._pwd_ctx.hash(pw), mode=ra.ADULT)
        assert why is None and acct, why
        H[k] = _w1729_sign_in(client, N[k], pw)
    assert st.main(["name-author", N["au"], "--confirm", N["au"]]) == 0
    assert st.main(["name-author", N["au2"], "--confirm", N["au2"]]) == 0
    sr.add_scholar(N["sch"], "Made-up Scholar SCH", "made up", added_by="g49 test", tracks=["w1773-track-a"])
    r = client.post("/api/v1/qep/authoring/lessons", json=_w1905_lesson(), headers=H["au"])
    assert r.status_code == 200, r.text[:300]
    lid = r.json()["lesson"]["id"]
    assert client.post(f"/api/v1/qep/authoring/lessons/{lid}/submit", headers=H["au"]).status_code == 200
    _decide(client, sr, N, H, st.lesson_key(lid, 1))
    assert client.get(f"/api/v1/qep/authored-lessons/{lid}", headers=H["la"]).json()["lesson"]["version"] == 1
    return (sr, al, st, ex, ra, core, ci, tv, cp), N, H, lid


def _seen(sr, key):
    return json.loads(sr._review_path().read_text(encoding="utf-8"))[key]["body_hash"]


def _decide(client, sr, N, H, key, who="sch"):
    b = {"content_key": key, "scholar_id": N[who], "approve": True, "note": "g49 a made-up note",
         "seen_hash": _seen(sr, key)}
    r = client.post("/api/v1/scholar-review/decide", json=b, headers=H[who])
    assert r.status_code == 200 and r.json()["record"]["state"] == sr.APPROVED, r.text[:300]
    return r


QUIZ = {"questions": [
    {"prompt": "g49 made up: in which surah is the verse shown?", "choices": ["the second", "the first"], "answer": 0,
     "passage": "2:255"},
    {"prompt": "g49 made up: which track is this lesson on?", "choices": ["one", "two", "three"], "answer": 2}]}


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1907 (P6.3 clauses 4 and 8) - QUIZZES THROUGH THE VERSIONED GATE; BADGES FOR RECORDED FACTS
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_w1907_a_quiz_checks_written_knowledge_through_the_versioned_gate_and_badges_name_only_recorded_facts(
        client, monkeypatch, tmp_path):
    """Q1 a quiz holds no Arabic script (chr() letters, folded and hidden forms), no question about reciting, reading
    aloud, pronouncing, a voice or a recording, no field it does not take and no verse not in its lesson: each refused,
    nothing kept, nothing said back; Q2 a quiz is put to the scholars under quiz:<id>:v<n> and shown only once a
    rostered scholar (never its author) approves its exact text at /decide; before that a learner sees none and a review
    account sees the draft banded; Q3 the learner is never sent the key; answers are checked against the approved key,
    question by question, saying nothing about recitation; the fact is kept only after the opt-in, in the learner's own
    file and export; an edit is version 2, withheld while version 1 is shown; Q4 badges name recorded facts only (a
    lesson finished, a quiz finished), are the learner's own (another learner sees none of them, no field names anyone),
    are held (H61: a plain account 423) and never reach a child (403); Q5 nothing in the quiz or badge code calls a
    model or reads a recitation record."""
    (sr, al, st, ex, ra, core, ci, tv, cp), N, H, lid = _world(client, monkeypatch, tmp_path)
    from agentic_core.religious_domain.authored_lessons import quiz as qz
    from agentic_core.religious_domain.learning import gamification as gm
    A = f"/api/v1/qep/quiz-authoring/{lid}"
    L = f"/api/v1/qep/lesson-quizzes/{lid}"

    #  Q1 - refused, nothing kept, nothing said back
    ar = _ar(0x628, 0x633, 0x645)
    bad = [
        {"questions": [{**QUIZ["questions"][0], "prompt": f"which word is {ar}?"}]},
        {"questions": [{**QUIZ["questions"][0], "choices": [f"a{chr(0x200F)}{ar}", "b"]}]},
        {"questions": [{**QUIZ["questions"][0], "prompt": "made up " + _ar(0x1EE01, 0x1EE02)}]},
        {"questions": [{**QUIZ["questions"][0], "prompt": "Recite the verse shown and choose"}]},
        {"questions": [{**QUIZ["questions"][0], "prompt": "How is its first word pronounced?"}]},
        {"questions": [{**QUIZ["questions"][0], "choices": ["read it aloud", "b"]}]},
        {"questions": [{**QUIZ["questions"][0], "prompt": "Make a recording of yourself"}]},
        {"questions": [{**QUIZ["questions"][0], "passage": "3:1"}]},
        {"questions": [{**QUIZ["questions"][0], "score": 5}]},
        {"questions": [{**QUIZ["questions"][0], "answer": 7}]},
        {"questions": [], "madeUpField": "g49 made-up value"},
    ]
    for b in bad:
        r = client.post(A, json=b, headers=H["au"])
        assert r.status_code == 422, (r.status_code, r.text[:200])
        assert "g49 made-up value" not in r.text and ar not in r.text and "Recite the verse" not in r.text
    assert "quiz" not in st.load(lid), "a refused quiz was kept"
    assert client.post(A, json=bad[3], headers=H["au"]).json()["detail"].startswith("Nothing was kept: " +
                                                                                    qz.NO_RECITATION)
    assert client.post(A, json=QUIZ, headers=H["au2"]).status_code == 404       # another author: as an unknown id
    assert client.post(A, json=QUIZ, headers=H["la"]).status_code == 403        # not an author

    #  Q2 - through the versioned gate
    r = client.post(A, json=QUIZ, headers=H["au"])
    assert r.status_code == 200, r.text[:300]
    key1 = qz.quiz_key(lid, 1)
    assert json.loads(sr._review_path().read_text(encoding="utf-8"))[key1]["state"] == sr.IN_REVIEW
    assert client.post(A, json=QUIZ, headers=H["au"]).json()["said"].startswith("nothing changed")
    got = client.get(L, headers=H["la"]).json()
    assert got["quiz"] is None and got["draft"]["marked"] == st.DRAFT_MARK and got["said"] == qz.NOT_RECITATION, got
    assert "answer" not in json.dumps(got["draft"]["questions"])
    b = {"content_key": key1, "scholar_id": N["au"], "approve": True, "note": "x", "seen_hash": _seen(sr, key1)}
    sr.add_scholar(N["au"], "Made-up Author", "made up", added_by="g49 test", tracks=["w1773-track-a"])
    r = client.post("/api/v1/scholar-review/decide", json=b, headers=H["au"])
    assert r.status_code == 409 and r.json()["detail"] == st.SELF_DECIDES, r.text[:200]
    b["seen_hash"] = None
    assert client.post("/api/v1/scholar-review/decide", json=b, headers=H["sch"]).status_code in (409, 422)
    _decide(client, sr, N, H, key1)

    #  Q3 - the learner's quiz, never the key; answers checked; the fact kept only after the opt-in
    got = client.get(L, headers=H["la"]).json()
    q = got["quiz"]
    assert q["version"] == 1 and [x["n"] for x in q["questions"]] == [1, 2] and "Made-up Scholar SCH" in q["approved"]
    assert all(set(x) <= {"n", "prompt", "choices", "passage", "source", "rendering"} for x in q["questions"]), q
    assert q["questions"][0]["source"] == "/api/v1/qep/ayah/2/255" and "Key:" not in json.dumps(got)
    P = f"{L}/answers"
    assert client.post(P, json={"version": 2, "answers": [0, 2]}, headers=H["la"]).status_code == 409
    for bad_a in ({"version": 1, "answers": [0]}, {"version": 1, "answers": [0, 9]}, {"version": 1},
                  {"version": 1, "answers": [0, 2], "recording": "x"}, {"version": 1, "answers": [True, 2]}):
        assert client.post(P, json=bad_a, headers=H["la"]).status_code == 422, bad_a
    r = client.post(P, json={"version": 1, "answers": [0, 1]}, headers=H["la"])
    assert r.status_code == 200 and r.json()["each"] == [{"n": 1, "matches_key": True}, {"n": 2, "matches_key": False}]
    assert r.json()["kept"] is False and qz.NOT_RECITATION in r.json()["said"], r.text[:300]
    assert not qz.quiz_facts(cp.key_for(N["la"]))
    _opt_in(client, H["la"])
    r = client.post(P, json={"version": 1, "answers": [0, 2]}, headers=H["la"])
    assert r.json()["kept"] is True and r.json()["matched"] == 2, r.text[:300]
    facts = qz.quiz_facts(cp.key_for(N["la"]))
    assert [(f["lesson"], f["version"], f["matched"]) for f in facts] == [(lid, 1, 2)]
    assert cp.export_of(cp.key_for(N["la"]))["quiz_facts"] == facts
    r = client.post(A, json={"questions": QUIZ["questions"][:1]}, headers=H["au"])
    assert r.status_code == 200 and client.get(L, headers=H["la"]).json()["quiz"]["version"] == 1
    assert client.get(L, headers=H["la"]).json()["draft"]["version"] == 2
    assert client.get(L, headers=H["ch"]).status_code == 403 if H["ch"] else True
    decided = client.get("/api/v1/qep/authoring", headers=H["au"]).json()["lessons"][0]["decisions"]
    assert ("quiz, version 1", "approved") in [(d["of"], d["decision"]) for d in decided], decided

    #  Q4 - badges: recorded facts only, the learner's own, held, never a child's
    from agentic_core.religious_domain.authored_lessons import tracks as _tracks
    _open = _tracks.is_open
    monkeypatch.setattr(_tracks, "is_open", lambda t: t == "w1773-track-a" or _open(t))     # the made-up track, played
    assert client.post(f"/api/v1/qep/player/{lid}/completion", headers=H["la"]).status_code == 200
    r = client.get("/api/v1/qep/badges", headers=H["la"])
    assert r.status_code == 200, r.text[:300]
    got = r.json()
    assert sorted((b["kind"], b["of"]) for b in got["badges"]) == [("lesson", lid), ("quiz", lid)], got
    assert got["said"] == gm.BADGES_SAID and N["la"] not in r.text and N["lb"] not in r.text
    for b in got["badges"]:
        assert set(b) == {"badge", "kind", "of", "on", "fact"} and "recit" not in json.dumps(b).lower()
    assert client.get("/api/v1/qep/badges", headers=H["lb"]).json()["badges"] == []      # never another's
    assert client.get("/api/v1/qep/badges", headers=H["pub"]).status_code == 423         # held (H61)
    if H["ch"]:
        assert client.get("/api/v1/qep/badges", headers=H["ch"]).status_code == 403
    assert gm.badges_from([], [], []) == []
    assert [b["kind"] for b in gm.badges_from([{"lesson": "L-1", "finished_at": "2026-12-01T00:00:00Z"}] * 2, [],
                                              [{"course": "c", "recorded_at": "2026-12-02"}])] == ["lesson", "course"]

    #  Q5 - no model, no recitation record
    for f in ("agentic_core/religious_domain/authored_lessons/quiz.py",):
        src = (ROOT / f).read_text(encoding="utf-8")
        assert not re.search(r"\b(import (anthropic|openai)|agentic_core\.ai\b|llm|complete\()", src), f
    gsrc = (ROOT / "agentic_core/religious_domain/learning/gamification.py").read_text(encoding="utf-8")
    badges_src = gsrc.split("def badges_of(", 1)[1]
    assert "_load_hifz" not in badges_src and "recording" not in badges_src and "sessions" not in badges_src


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  X4 (P6.4 clause 5) - AN ADULT'S OPT-IN STREAK, NEVER FOR A CHILD, NEVER COMPARED
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_x4_an_adults_streak_is_off_until_turned_on_shown_only_to_them_never_for_a_child_and_never_compared(
        client, monkeypatch, tmp_path):
    """S1 off by default (nothing counted); turning it on waits for the opt-in (409), then is kept in the adult's own
    memorisation record; S2 it counts days in a row with a recorded review only (a review's quality never read: two
    records alike but for quality count alike); S3 another learner's id is not found, their own answer carries no one
    else's field; S4 a child's account is refused (403), a plain account is held (423, H62); S5 off again hides it."""
    from agentic_core.religious_domain import api as q
    from agentic_core.religious_domain.memorisation_extras import streaks as sk
    (sr, al, st, ex, ra, core), N, H, pw = _w1905_setup(client, monkeypatch, tmp_path)
    monkeypatch.setattr(q, "_HIFZ_STORE", tmp_path / "g49_hifz")
    (tmp_path / "g49_hifz").mkdir()
    S = lambda k: f"/api/v1/qep/memorisation/streak/{N[k]}"            # noqa: E731
    r = client.get(S("la"), headers=H["la"])
    assert r.status_code == 200 and r.json()["on"] is False and "days_in_a_row" not in r.json(), r.text[:300]
    assert client.post(S("la"), json={"on": True}, headers=H["la"]).status_code == 409
    _opt_in(client, H["la"])
    for bad in ({"on": "yes"}, {"on": True, "others": True}, {}):
        assert client.post(S("la"), json=bad, headers=H["la"]).status_code == 422
    r = client.post(S("la"), json={"on": True}, headers=H["la"])
    assert r.status_code == 200 and r.json()["on"] is True and r.json()["days_in_a_row"] == 0, r.text[:300]
    assert client.post("/api/v1/qep/hifz/review", json={"uid": N["la"], "ayah_ref": "1:1", "quality": 1},
                       headers=H["la"]).status_code == 200
    assert client.get(S("la"), headers=H["la"]).json()["days_in_a_row"] == 1
    today = time.strftime("%Y-%m-%d", time.gmtime())
    import datetime as dt
    d = dt.date.fromisoformat(today)
    days = [(d - dt.timedelta(days=i)).isoformat() for i in (1, 2, 4)]
    rec = {"sessions": [{"reviewed_at": f"{x}T10:00:00Z", "quality": qv} for x, qv in zip(days, (5, 0, 5))],
           sk.FIELD: {"on": True, "changed_on": today}}
    assert sk.days_in_a_row(rec, today) == 2
    same = {**rec, "sessions": [{**s, "quality": 3} for s in rec["sessions"]]}
    assert sk.days_in_a_row(same, today) == sk.days_in_a_row(rec, today)       # quality never read
    #  S3 - their own only
    assert client.get(S("la"), headers=H["lb"]).status_code == 404
    assert client.get(S("lb"), headers=H["lb"]).json()["on"] is False
    body = client.get(S("la"), headers=H["la"]).json()
    assert set(body) - {"identity_verified", "identity_basis", "content_role"} == {"uid", "on", "days_in_a_row", "since", "said",
                                                                    "basis"}, body          # no one else's field
    #  S4 - never a child; held for the public
    if H["ch"]:
        assert client.get(f"/api/v1/qep/memorisation/streak/{N['ch']}", headers=H["ch"]).status_code == 403
    from fastapi import HTTPException
    from agentic_core.religious_domain import memorisation_extras as mx
    with pytest.raises(HTTPException) as e:                      # the streak's own refusal, below child mode's floor
        mx._streak_who(core._get_user(N["ch"]))
    assert (e.value.status_code, e.value.detail) == (403, sk.CHILD_NEVER)
    assert client.get(S("pub"), headers=H["pub"]).status_code == 423
    #  S5 - off again
    r = client.post(S("la"), json={"on": False}, headers=H["la"])
    assert r.json()["on"] is False and "days_in_a_row" not in r.json()
    #  no route but these two reads a streak, and no board, circle or educator's view does
    for p in (ROOT / "agentic_core").rglob("*.py"):
        t = p.read_text(encoding="utf-8", errors="replace")
        if "streaks" in t and p.name not in ("streaks.py", "__init__.py"):
            assert "days_in_a_row" not in t and "_streaks.answer" not in t, p


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1909 (P6.5 clauses 1-3) - LESSONS AND QUIZZES ASSIGNED, ANNOUNCEMENTS, WRITTEN FEEDBACK; MORE CIRCLES (H11); THE
#  ADULTS-ONLY EFFORT BOARD (H12) WITH X3'S LEADERBOARD
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_w1909_coursework_more_circles_and_the_effort_board_stay_in_their_own_circle_and_never_reach_a_child(
        client, monkeypatch, tmp_path):
    """C1 more circles (H11): a review account that is the educator makes a second circle (and no more than five);
    where H11 is held the cap of one stands; each circle's view holds only its own learners and facts, another's id is
    answered as none; C2 a shown lesson or its shown quiz is assigned (an unapproved one refused, a learner of no own
    circle as none, a score field refused); C3 an announcement reaches its own circle's learners only; C4 written
    feedback on a share reaches that learner only, never with a grade field; C5 the board: off by default, too few
    under two, ordered by marks done this week, shown to the educator and to learners on it only; a child is refused,
    and a child planted on the board is never shown (X5); a plain account is held; C6 the learner's export holds their
    coursework and their own delete removes it."""
    (sr, al, st, ex, ra, core, ci, tv, cp), N, H, lid = _world(client, monkeypatch, tmp_path)
    for k in ("la", "lb", "lc", "ld"):
        _opt_in(client, H[k])
    E = N["rv"]
    assert ci.main(["name-educator", E, "--confirm", E]) == 0
    c1 = client.post("/api/v1/qep/circle", headers=H["rv"]).json()["circle"]["id"]
    #  C1 - more circles, held (H11): on for the review account; the cap of one where H11 is held
    orig = ci.more_circles
    monkeypatch.setattr(ci, "more_circles", lambda u: False)
    r = client.post("/api/v1/qep/circle", headers=H["rv"])
    assert (r.status_code, r.json()["detail"]) == (409, ci.CAPPED_CIRCLE), r.text[:200]
    monkeypatch.setattr(ci, "more_circles", orig)
    r = client.post("/api/v1/qep/circle", headers=H["rv"])
    assert r.status_code == 200, r.text[:300]
    c2 = r.json()["circle"]["id"]
    for _ in range(ci.MORE_CIRCLES_CAP - 2):
        assert client.post("/api/v1/qep/circle", headers=H["rv"]).status_code == 200
    r = client.post("/api/v1/qep/circle", headers=H["rv"])
    assert (r.status_code, r.json()["detail"]) == (409, ci.CAPPED_MORE), r.text[:200]
    for who, c in (("la", c1), ("lc", c1), ("ld", c1), ("lb", c2)):
        r = client.post("/api/v1/qep/circle/learners", json={"account": N[who], "circle": c}, headers=H["rv"])
        assert r.status_code == 200, (who, r.text[:300])
    v1 = client.get(f"/api/v1/qep/circle?circle_id={c1}", headers=H["rv"]).json()
    v2 = client.get(f"/api/v1/qep/circle?circle_id={c2}", headers=H["rv"]).json()
    assert {x["account"] for x in v1["circle"]["learners"]} == {N["la"], N["lc"], N["ld"]}
    assert [x["account"] for x in v2["circle"]["learners"]] == [N["lb"]] and N["la"] not in json.dumps(v2)
    assert len(v1["circles"]) == ci.MORE_CIRCLES_CAP and "hold H11" in v1["more_circles"]
    for bad in ("c-0000000000000000", "nothing"):
        assert client.get(f"/api/v1/qep/circle?circle_id={bad}", headers=H["rv"]).status_code == 404
        assert client.post("/api/v1/qep/circle/learners", json={"account": N["lb"], "circle": bad},
                           headers=H["rv"]).status_code == 404
    assert client.get(f"/api/v1/qep/circle?circle_id={c2}", headers=H["la"]).status_code == 404     # not hers

    #  C2 - lessons and quizzes assigned (shown ones only)
    LA = "/api/v1/qep/circle/lesson-assignments"
    r = client.post(LA, json={"learner": N["la"], "lesson": lid, "quiz": False, "instruction": "g49 read it"},
                    headers=H["rv"])
    assert r.status_code == 200, r.text[:300]
    la1 = r.json()["lesson_assignment"]["id"]
    assert client.post(LA, json={"learner": N["la"], "lesson": lid, "quiz": True}, headers=H["rv"]).status_code == 409
    r = client.post("/api/v1/qep/authoring/lessons", json=_w1905_lesson(), headers=H["au"])
    unapproved = r.json()["lesson"]["id"]
    assert client.post(LA, json={"learner": N["la"], "lesson": unapproved, "quiz": False},
                       headers=H["rv"]).status_code == 409
    assert client.post(LA, json={"learner": N["pub"], "lesson": lid, "quiz": False}, headers=H["rv"]).status_code == 404
    assert client.post(LA, json={"learner": N["la"], "lesson": lid, "quiz": False, "score": 3},
                       headers=H["rv"]).status_code == 422
    assert client.post(LA, json={"learner": N["lb"], "lesson": lid, "quiz": False}, headers=H["la"]).status_code == 403
    #  the quiz, once shown, is assigned too
    from agentic_core.religious_domain.authored_lessons import quiz as qz
    assert client.post(f"/api/v1/qep/quiz-authoring/{lid}", json=QUIZ, headers=H["au"]).status_code == 200
    _decide(client, sr, N, H, qz.quiz_key(lid, 1))
    r = client.post(LA, json={"learner": N["la"], "lesson": lid, "quiz": True}, headers=H["rv"])
    assert r.status_code == 200 and r.json()["lesson_assignment"]["quiz"] is True, r.text[:300]
    assert client.post(f"{LA}/{la1}/done", headers=H["lb"]).status_code == 404      # another's: as none
    r = client.post(f"{LA}/{la1}/done", headers=H["la"])
    assert r.status_code == 200 and r.json()["lesson_assignment"]["done_on"], r.text[:300]

    #  C3 - announcements reach their own circle only
    AN = "/api/v1/qep/circle/announcements"
    assert client.post(AN, json={"text": "g49 to the second circle", "circle": c2}, headers=H["rv"]).status_code == 200
    assert client.post(AN, json={"text": "g49 to the first"}, headers=H["rv"]).status_code == 200
    assert client.post(AN, json={"text": f"g49 {_ar(0x628, 0x633)}"}, headers=H["rv"]).status_code == 422
    assert client.post(AN, json={"text": "g49 not mine"}, headers=H["la"]).status_code == 403
    cw_a = client.get("/api/v1/qep/circle/coursework", headers=H["la"]).json()
    cw_b = client.get("/api/v1/qep/circle/coursework", headers=H["lb"]).json()
    assert [x["text"] for x in cw_a["announcements"]] == ["g49 to the first"], cw_a
    assert [x["text"] for x in cw_b["announcements"]] == ["g49 to the second circle"], cw_b
    assert [(x["lesson"], x["quiz"]) for x in cw_a["lesson_assignments"]] == [(lid, False), (lid, True)]
    assert cw_b["lesson_assignments"] == [] and lid not in json.dumps(cw_b)
    assert client.get(f"/api/v1/qep/circle/coursework?circle_id={c2}", headers=H["la"]).status_code == 404

    #  C4 - written feedback on a share, to that learner only; never a grade
    r = client.post("/api/v1/qep/circle/shares", json={"what": "note", "note": "g49 my made-up note"}, headers=H["la"])
    assert r.status_code == 200, r.text[:300]
    sid = r.json()["share"]["id"]
    FB = f"/api/v1/qep/circle/shares/{sid}/feedback"
    assert client.post(FB, json={"text": "g49 well written", "grade": 9}, headers=H["rv"]).status_code == 422
    assert client.post(FB, json={"text": "g49 well written"}, headers=H["la"]).status_code == 403
    assert client.post("/api/v1/qep/circle/shares/s-0000000000000000/feedback", json={"text": "x"},
                       headers=H["rv"]).status_code == 404
    r = client.post(FB, json={"text": "g49 well written"}, headers=H["rv"])
    assert r.status_code == 200 and set(r.json()["feedback"]) == {"id", "share", "text", "written_on"}, r.text[:300]
    assert [f["text"] for f in client.get("/api/v1/qep/circle/coursework", headers=H["la"]).json()["feedback"]] == [
        "g49 well written"]
    assert client.get("/api/v1/qep/circle/coursework", headers=H["lb"]).json()["feedback"] == []
    ed = client.get(f"/api/v1/qep/circle/coursework?circle_id={c1}", headers=H["rv"]).json()
    assert [f["learner"] for f in ed["feedback"]] == [N["la"]] and ed["as"] == "educator"

    #  C5 - the board (H12): opt-in, adults only, its own circle, ordered by this week's marks done
    B = "/api/v1/qep/circle/board"
    assert client.get(B, headers=H["la"]).json()["said"] == _board().NOT_ON
    assert client.post(B, json={"on": True}, headers=H["la"]).status_code == 200
    assert client.get(B, headers=H["la"]).json()["said"] == _board().TOO_FEW
    assert client.post(B, json={"on": True}, headers=H["lc"]).status_code == 200
    got = client.get(B, headers=H["la"]).json()
    assert [(x["learner"], x["done_this_week"]) for x in got["board"]] == [(N["la"], 1), (N["lc"], 0)], got
    assert N["ld"] not in json.dumps(got) and N["lb"] not in json.dumps(got)          # not on it; another circle
    assert set(got["board"][0]) == {"learner", "done_this_week"}                       # no badge, no streak
    assert client.get(B, headers=H["rv"]).json()["board"] == got["board"]
    assert client.get(B, headers=H["ld"]).json()["board"] is None                     # not on it: not shown
    assert client.get(B, headers=H["lb"]).json()["board"] is None
    assert client.get(B, headers=H["pub"]).status_code == 423
    if H["ch"]:
        assert client.get(B, headers=H["ch"]).status_code == 403
        assert client.post(B, json={"on": True}, headers=H["ch"]).status_code == 403
    #  X5 - a child planted on the board and in the circle is never shown
    d = json.loads(ci._path().read_text(encoding="utf-8"))
    c = next(x for x in d["circles"] if x["id"] == c1)
    c["learners"].append({"account": N["ch"], "account_id": core._get_user(N["ch"])["user_id"], "added_on": "2026-12-19"})
    d["board"].append({"circle": c1, "learner": N["ch"], "learner_id": core._get_user(N["ch"])["user_id"], "on_since": "2026-12-19"})
    ci._path().write_text(json.dumps(d), encoding="utf-8")
    monkeypatch.setattr(ci, "_not_withdrawn", lambda name: True)          # as if the child's opt-in stood: still never
    assert N["ch"] not in json.dumps(client.get(B, headers=H["rv"]).json())
    assert client.post(B, json={"on": False}, headers=H["lc"]).json()["on"] is False
    assert client.get(B, headers=H["la"]).json()["board"] is None

    #  C6 - the learner's export and own delete
    ex_ = ci.export_of(core._get_user(N["la"]))
    assert len(ex_["lesson_assignments"]) == 2 and ex_["feedback"] and ex_["board"], ex_
    said = ci.delete_own(core._get_user(N["la"]))
    assert any("lessons and quizzes assigned" in s for s in said) and any("written feedback" in s for s in said)
    ex_ = ci.export_of(core._get_user(N["la"]))
    assert ex_["lesson_assignments"] == [] and ex_["feedback"] == [] and ex_["board"] == []


def _board():
    from agentic_core.religious_domain.circle_extras import board
    return board


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  FU-2141 - THE OWNER'S COMMAND ENDS AN EDUCATOR'S NAMING; FU-2075 - THE VETTING RECORD BEFORE ANY TEACHER-CHILD LINK
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_fu2141_ending_an_educators_naming_closes_their_circles_tells_the_learners_and_keeps_their_records(
        client, monkeypatch, tmp_path):
    """E1 end-educator is the Owner's command only (no route; a name not typed again or no standing naming refused,
    nothing written); E2 the naming is kept with its end, the circle closed, its learners told on their view, their own
    assignments kept in their export, every share to it ended; E3 the ended account is no educator; the cap counts only
    a standing naming, so another educator can be named."""
    (sr, al, st, ex, ra, core, ci, tv, cp), N, H, lid = _world(client, monkeypatch, tmp_path)
    from fastapi.routing import APIRoute
    _opt_in(client, H["la"])
    E = N["rv"]
    assert ci.main(["name-educator", E, "--confirm", E]) == 0
    c1 = client.post("/api/v1/qep/circle", headers=H["rv"]).json()["circle"]["id"]
    assert client.post("/api/v1/qep/circle/learners", json={"account": N["la"]}, headers=H["rv"]).status_code == 200
    r = client.post("/api/v1/qep/circle/assignments", json={"learner": N["la"], "passage": "uthmani/hafs/1:1"},
                    headers=H["rv"])
    assert r.status_code == 200, r.text[:300]
    assert client.post("/api/v1/qep/circle/shares", json={"what": "note", "note": "g49 n"},
                       headers=H["la"]).status_code == 200
    #  E1
    src = (ROOT / "agentic_core/religious_domain/circle.py").read_text(encoding="utf-8")
    assert re.findall(r"\bend_educator\(", src) == ["end_educator(", "end_educator("]
    assert not [r.path for r in client.app.routes if isinstance(r, APIRoute) and "end-educator" in r.path]
    before = ci._path().read_bytes()
    assert ci.main(["end-educator", E, "--confirm", E + "x"]) == 1
    assert ci.main(["end-educator", N["la"], "--confirm", N["la"]]) == 1
    assert ci._path().read_bytes() == before
    #  E2
    assert ci.main(["end-educator", E, "--confirm", E]) == 0
    d = json.loads(ci._path().read_text(encoding="utf-8"))
    e = d["educators"][0]
    assert e["ended_on"] and e["ended_by"] == ci.COMMAND and d["circles"][0]["closed_on"], d
    assert d["shares"] == [] and d["circles"][0]["learners"] == []
    v = client.get("/api/v1/qep/circle", headers=H["la"]).json()
    assert v["closed"]["said"] == ci.CIRCLE_CLOSED and len(v["assignments"]) == 1, v
    assert len(ci.export_of(core._get_user(N["la"]))["assignments"]) == 1
    #  E3
    assert client.get("/api/v1/qep/circle", headers=H["rv"]).status_code == 404
    assert client.post("/api/v1/qep/circle", headers=H["rv"]).status_code == 403
    assert ci.main(["end-educator", E, "--confirm", E]) == 1               # nothing stands now
    assert ci.main(["name-educator", N["lc"], "--confirm", N["lc"]]) == 0  # the cap counts only a standing naming
    assert ci.main(["name-educator", N["ld"], "--confirm", N["ld"]]) == 1  # and still one


def test_g49r1_an_ended_naming_reaches_no_teacher_view_and_no_judged_event_of_its_closed_circle(
        client, monkeypatch, tmp_path):
    """Review 1 (FU-2141 bypass): once the Owner's command ended an educator's naming, the teacher's own view
    (GET /teacher, /teacher/circles/{id}) answered as before, listing the closed circle, and the judged events of the
    closed circle still showed its organiser (and judges) the former learners' entries; an event could still be opened.
    Now: the teacher's view is none (404), the closed circle's events are shown to no organiser or judge and refused for
    opening, and a former entrant may still leave the event (their own record)."""
    (sr, al, st, ex, ra, core, ci, tv, cp), N, H, lid = _world(client, monkeypatch, tmp_path)
    from agentic_core.religious_domain import teachers as tc
    from agentic_core.religious_domain.circle_extras import competitions as comp
    monkeypatch.setattr(tc, "_path", lambda: tmp_path / "g49r1_teachers.json")
    _opt_in(client, H["la"])
    E = N["rv"]
    assert ci.main(["name-educator", E, "--confirm", E]) == 0
    assert tc.main(["onboard", E, "--named-by", "made up", "--basis", "made up", "--confirm", E]) == 0
    c1 = client.post("/api/v1/qep/circle", headers=H["rv"]).json()["circle"]["id"]
    assert client.post("/api/v1/qep/circle/learners", json={"account": N["la"]}, headers=H["rv"]).status_code == 200
    d = json.loads(ci._path().read_text(encoding="utf-8"))
    eid = "e-00000000000000g4"
    d["events"].append({"id": eid, "circle": c1, "organiser": E, "organiser_id": core._get_user(E)["user_id"],
                        "title": "g49r1 made up", "criteria": [{"name": "made up", "most": 5}],
                        "judges": [{"account": N["lb"], "account_id": core._get_user(N["lb"])["user_id"]}],
                        "made_on": "2026-12-01", "opened_on": None, "scheme": None,
                        "entrants": [{"account": N["la"], "account_id": core._get_user(N["la"])["user_id"],
                                      "entered_on": "2026-12-01"}], "marks": []})
    ci._path().write_text(json.dumps(d), encoding="utf-8")
    assert N["la"] in client.get("/api/v1/qep/circle/events", headers=H["rv"]).text          # before: the organiser's
    assert client.get("/api/v1/qep/teacher", headers=H["rv"]).status_code == 200
    assert ci.main(["end-educator", E, "--confirm", E]) == 0
    assert client.get("/api/v1/qep/teacher", headers=H["rv"]).status_code == 404
    assert client.get(f"/api/v1/qep/teacher/circles/{c1}", headers=H["rv"]).status_code == 404
    for who in ("rv", "lb"):                                        # the ended organiser, a judge
        r = client.get("/api/v1/qep/circle/events", headers=H[who])
        assert N["la"] not in r.text and eid not in r.text, (who, r.status_code, r.text[:300])
    monkeypatch.setattr(comp, "scheme_read", lambda: {"read": True, "row": "made up", "read_on": "2026-12-01"})
    assert client.post(f"/api/v1/qep/circle/events/{eid}/open", headers=H["rv"]).status_code == 404
    assert client.delete(f"/api/v1/qep/circle/events/{eid}/entry", headers=H["la"]).status_code == 200
    assert json.loads(ci._path().read_text(encoding="utf-8"))["events"][0]["entrants"] == []


def test_fu2075_no_teacher_is_linked_to_a_child_without_the_owners_vetting_record(client, monkeypatch, tmp_path):
    """V1 the vetting record is the Owner's command only (no route reaches it; no other module writes one); it takes the
    type, date and reference as entered, never a certificate; a child's, a reviewer's or a tester's account, a future
    date or a name not typed again is refused, nothing written; V2 a link without a vetting record is refused, nothing
    written; with one the link is kept, naming the vetting's date; V3 the erasure takes the person's records."""
    (sr, al, st, ex, ra, core, ci, tv, cp), N, H, lid = _world(client, monkeypatch, tmp_path)
    from fastapi.routing import APIRoute
    if not H["ch"] and not core.is_child_account(core._get_user(N["ch"])):
        pytest.skip("no made-up child account in this tree")
    #  V1
    assert not [r.path for r in client.app.routes if isinstance(r, APIRoute) and "vetting" in r.path]
    for p in (ROOT / "agentic_core").rglob("*.py"):
        t = p.read_text(encoding="utf-8", errors="replace")
        if p.name not in ("teacher_vetting.py",):
            assert "teacher_vetting.record" not in t and "teacher_vetting.link(" not in t, p
    T = N["rv"]
    today = time.strftime("%Y-%m-%d", time.gmtime())
    assert tv.main(["link", N["ch"], T, "--confirm", N["ch"]]) == 1          # V2: no vetting record
    assert not tv._path().exists()
    assert tv.link_problem(core._get_user(T)) == tv.NO_VETTING
    for who in ("ch", "rr", "tst", "ait"):
        assert tv.main(["record", N[who], "--type", "made up", "--on", today, "--reference", "g49",
                        "--confirm", N[who]]) == 1, who
    assert tv.main(["record", T, "--type", "made up", "--on", "2999-01-01", "--reference", "g49", "--confirm", T]) == 1
    assert tv.main(["record", T, "--type", "made up", "--on", today, "--reference", "g49", "--confirm", T + "x"]) == 1
    assert not tv._path().exists()
    assert tv.main(["record", T, "--type", "made-up check", "--on", today, "--reference", "g49-ref",
                    "--confirm", T]) == 0
    v = json.loads(tv._path().read_text(encoding="utf-8"))["vetting"][0]
    assert set(v) == {"account", "account_id", "type", "on", "reference", "recorded_on", "recorded_by"}, v
    #  V2 - the link, on the record
    assert tv.main(["link", N["la"], T, "--confirm", N["la"]]) == 1          # not a child
    assert tv.main(["link", N["ch"], T, "--confirm", N["ch"]]) == 0
    links = json.loads(tv._path().read_text(encoding="utf-8"))["links"]
    assert [(x["child"], x["teacher"], x["vetting_on"]) for x in links] == [(N["ch"], T, today)]
    #  V3 - the erasure
    assert tv.erase_person(T) == 2 and json.loads(tv._path().read_text(encoding="utf-8")) == {"vetting": [],
                                                                                              "links": []}


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  FU-2140 (the take shared from hear yourself) AND FU-2878 (the lesson player reads pacing) - the pages
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_fu2140_fu2878_the_take_is_handed_to_the_circle_panel_and_the_player_reads_pacing():
    """P1 HearYourself.tsx offers "Share this recording with my educator" beside a take only when the page hands it
    onShare, and itself still sends nothing (no fetch, no apiJson); the studio hands it the circle panel's share only
    where the circle's answer says the recording share opens; the panel sends one take at a time and shows the
    server's sentence; P2 the lesson player reads the person's pacing and, unhurried, shows one part at a time; it
    draws the quiz the server answers, never a key, with the server's sentence that it says nothing about recitation;
    P3 the rendered tests drive both."""
    hy = (APP / "components/HearYourself.tsx").read_text(encoding="utf-8")
    code = re.sub(r"//.*", "", hy)
    assert "Share this recording with my educator" in hy and "onShare" in code
    for sent in (r"\bfetch\(", r"apiJson", r"XMLHttpRequest", r"sendBeacon", r"localStorage"):
        assert not re.search(sent, code), sent
    share = (APP / "lib/circleRecordingShare.ts").read_text(encoding="utf-8")
    assert "/api/v1/qep/circle/recordings" in share
    panel = (APP / "components/qep/CirclePanel.tsx").read_text(encoding="utf-8")
    assert "recording_open" in panel and "offerRecordingShare" in panel
    studio = (APP / "components/QEPStudio.tsx").read_text(encoding="utf-8")
    assert "onShare={shareTake ?? undefined}" in studio
    lp = (APP / "components/qep/LessonPlayer.tsx").read_text(encoding="utf-8")
    assert "getPrefs()" in lp and "unhurried" in lp and "/api/v1/qep/lesson-quizzes/" in lp
    quiz = lp.split("const Quiz", 1)[1].split("const Badges", 1)[0]
    assert ".answer" not in quiz and "key:" not in quiz.lower(), "the page reads or shows a quiz's key"
    assert (APP / "components/qep/LessonQuiz.test.tsx").exists() and (APP / "components/HearYourselfShare.test.tsx").exists()


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  THE ROUND'S REGISTERS
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_g49_registers_holds_release_list_retention_and_census_name_what_the_round_built(client):
    """R1 H11 and H12 built and sited, H61-H63 (H90-H92 at the build) built, each gate's site asking is_open for its own id,
    none released, each on for review accounts; R2 the release list holds an item per new hold; R3 the retention
    register names the vetting store and its erasure row; R4 the route census classes the new ids; R5 no new route under
    /api/v1/qep reaches a model."""
    from agentic_core import route_inventory as ri
    from agentic_core.auth import erase_person as ep
    reg = {r["id"]: r for r in json.loads((ROOT / "docs/HOLDS_REGISTER.json").read_text(encoding="utf-8"))["holds"]}
    for h in ("H11", "H12", "H61", "H62", "H63"):
        r = reg[h]
        assert r["built"] is True and r["released_on"] is None and r["opens_for_review_accounts"] is True, h
        site = (ROOT / r["site"]["file"]).read_text(encoding="utf-8")
        assert r["site"]["check"] in site, h
        if r["how"] == "gate":
            assert f'is_open("{h}", ' in site, h
    items = json.loads((ROOT / "docs/BEFORE_PUBLIC_RELEASE.json").read_text(encoding="utf-8"))["items"]
    for h in ("H11", "H12", "H61", "H62", "H63"):
        assert any(i["what"] == reg[h]["what"] and h in i["hold_ids"] and i["status"] == "open" for i in items), h
    ret = {s["store"]: s for s in json.loads((ROOT / "docs/RETENTION_REGISTER.json").read_text(encoding="utf-8"))["stores"]}
    assert "teacher_vetting.json" in ret and "teacher_vetting.json" in ep.HOOKS
    census = {(r["method"], r["path"]): (r["class"], r["kind"]) for r in ri.id_census(client.app)}
    assert census[("POST", "/api/v1/qep/circle/lesson-assignments/{lesson_assignment_id}/done")][1] == \
        "lesson_assignment_id"
    assert census[("POST", "/api/v1/qep/circle/shares/{share_id}/feedback")] == (ri.DRIVEN, "share_id")
    for f in ("circle_extras/coursework.py", "circle_extras/board.py", "authored_lessons/quiz.py",
              "memorisation_extras/streaks.py"):
        t = (ROOT / "agentic_core/religious_domain" / f).read_text(encoding="utf-8")
        assert "agentic_core.ai" not in t and "anthropic" not in t.lower(), f
