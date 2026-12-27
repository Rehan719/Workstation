"""G81 (QEP 3) - guards of the round's nine rows: FU-2154 (every religious decision carries the fingerprint of the text
shown), FU-2997 (the kept AI answers listed for a scholar), FU-3004 (bare hadith references and surah names screened),
FU-2936 (a teacher's optional spot-check, by the learner's consent), FU-2939 (the practice recorder and the prize as the
judges awarded it), FU-2126 (offline changes, sent under the same sign-in), FU-2926 (the learner's own delete replayed
after a restore), FU-2967 (the checklist for review accounts) and FU-2966 (the hold marks the walk reads).
Sign-in on in this process only (monkeypatch), made-up accounts and stores in each test's own folder, made-up signals and
placeholder words only: no Qur'an Arabic, tafsir or translation is written here. Nothing connects outward, no switch is
set outside monkeypatch, nothing is approved, released or deleted beyond each test's folder."""
from __future__ import annotations

import base64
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
sys.path.insert(0, str(ROOT / "scripts"))

from test_mvp_spine import (_m24_record, _m24_tracks, _m44_circle, _m44_no_placing, _w1905_setup,  # noqa: E402,F401
                            client)
from test_g42_entities import EA, EB, _in_force, g42  # noqa: E402,F401
from test_g53_recitation_mosque import _cache_verse, _calibrated, _made_up, _madd_at  # noqa: E402
from test_g54_ask_scholar_ai import QUESTION, _calibrate, _set, _world  # noqa: E402

APP = ROOT / "apps/workstation-superapp/src"
Q = "/api/v1/qep"
SR = "/api/v1/scholar-review"
CHECK = "/api/v1/review-checklist"


def _src(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


# ── FU-2154: every decision carries the fingerprint of the text shown ────────────────────────────────────────────
KEYS = {"asbab:9101:1": "asbab", "qep-tafsir:9101:1": "tafsir", "translation:made-up": "translation",
        "circle-attestation-wording:v9": "attestation", "board-ruling-phrases:v9": "boards",
        "qep-child-pack:made-up": "children", "ask-scholar-answer:made-up": "answers", "tajwid-rule:made-up": "tajwid",
        "qep-authored-lesson:made-up:v1": "lesson", "a-key-of-no-known-kind": "other"}


@pytest.mark.parametrize("key", sorted(KEYS))
def test_g81_fu2154_an_edit_between_reading_and_deciding_is_refused_for_every_kind_of_key(
        client, monkeypatch, tmp_path, key):
    """A decision with no fingerprint, or with the fingerprint of a text edited since it was read, records nothing at
    /decide or in decide(); with the text's own it is recorded and carries it; and a learner is shown the text only
    where the approval's fingerprint is that text's (an approval kept without one is withheld)."""
    from agentic_core.api import scholar_review as sr
    monkeypatch.setattr(sr, "_review_path", lambda: tmp_path / "review.json")
    monkeypatch.setattr(sr, "_roster_path", lambda: tmp_path / "roster.json")
    sr.add_scholar("g81-made-up-scholar", "Made Up", "made up", added_by="g81")
    shown = sr.submit(key, KEYS[key], "g81 a made-up placeholder text, as read")["body_hash"]
    ask = {"content_key": key, "scholar_id": "g81-made-up-scholar", "approve": True}

    def refused(body):
        before = (tmp_path / "review.json").read_bytes()
        r = client.post(f"{SR}/decide", json=body)
        assert r.status_code == 409 and "ingerprint" in r.json()["detail"] or r.status_code == 409 and \
            "changed" in r.json()["detail"], (key, r.status_code, r.text[:300])
        assert (tmp_path / "review.json").read_bytes() == before, (key, "a refused decision was written")
    for approve in (True, False):                                   # a rejection too is of the text shown
        refused({**ask, "approve": approve})
    out = sr.decide(key, "g81-made-up-scholar", True)
    assert (out["ok"], out["reason"]) == (False, "text_not_seen"), out
    edited = "g81 a made-up placeholder text, edited after it was read"
    now = sr.submit(key, KEYS[key], edited)["body_hash"]
    assert now != shown
    refused({**ask, "seen_hash": shown})
    r = client.post(f"{SR}/decide", json={**ask, "seen_hash": now})
    assert r.status_code == 200, (key, r.text[:300])
    kept = json.loads((tmp_path / "review.json").read_text())
    assert kept[key]["seen_hash"] == kept[key]["body_hash"] == now
    assert sr.published_body(key, edited)[0] == edited
    for bad in (None, shown):                                       # an approval recorded before this rule, or of another text
        rec = {**kept[key], "seen_hash": bad}
        (tmp_path / "review.json").write_text(json.dumps({**kept, key: rec}))
        body, state, why = sr.published_body(key, edited)
        assert body is None and state == "withheld" and why == sr.APPROVED_UNSEEN, (bad, state, why)


def test_g81_fu2154_a_lesson_records_decision_carries_its_fingerprint_too(client, monkeypatch, tmp_path):
    """The lesson record's own decision (lessons.decide, key qep-lesson:): none without the record's fingerprint, none
    with one from before an edit; the store is unchanged by both; with the record's own it is recorded."""
    from agentic_core.api import scholar_review as sr
    from agentic_core.religious_domain import api as RD
    from agentic_core.religious_domain import lessons as ls
    _m24_tracks(monkeypatch, tmp_path)

    async def _placeholder(s, a):                      # made-up words: no Quran text, and no source is reached
        return "g81a g81b g81c"
    monkeypatch.setattr(RD, "fetch_ayah_arabic", _placeholder)
    pid = client.get(f"{Q}/hifz/practice/1/1").json()["passage_id"]
    sr.add_scholar("g81-made-up-scholar", "Made Up", "made up", added_by="g81", tracks=["w1773-track-a"])
    rec = _m24_record(pid)
    assert ls.put_record(rec)[1] == []
    read = ls.record_hash(ls._load()[rec["lesson_id"]])
    assert ls.put_record({**rec, "version": 2, "objective": rec["objective"] + " (edited)"})[1] == []
    now = ls.record_hash(ls._load()[rec["lesson_id"]])
    assert now != read
    ask = {"content_key": ls.KEY_PREFIX + rec["lesson_id"], "scholar_id": "g81-made-up-scholar", "approve": True}
    before = ls._store_path().read_bytes()
    for body, said in ((ask, ls.NOT_SEEN), ({**ask, "seen_hash": read}, ls.TEXT_CHANGED)):
        r = client.post(f"{SR}/decide", json=body)
        assert r.status_code == 409 and said in r.json()["detail"], r.text[:300]
    assert ls._store_path().read_bytes() == before
    r = client.post(f"{SR}/decide", json={**ask, "seen_hash": now})
    assert r.status_code == 200 and r.json()["record"]["decisions"][-1]["record_hash"] == now, r.text[:300]


def test_g81_fu2154_what_is_listed_or_approved_elsewhere_carries_the_fingerprint_too(client, monkeypatch, tmp_path):
    """The other places a decision is read or made: a reflection prompt is shown to children only where its approval's
    fingerprint is its text's; a lesson waiting beside the queue is listed with the fingerprint its decision needs; the
    authoring reactor approves only with the fingerprint of the text now."""
    import asyncio
    from agentic_core.api import qep_children as qc
    from agentic_core.api import scholar_review as sr
    from agentic_core.reactor.religion.qep_authoring.qep_authoring import QEPAuthoringReactor
    from agentic_core.religious_domain import api as RD
    from agentic_core.religious_domain import lessons as ls
    from agentic_core.religious_domain import screening
    _m24_tracks(monkeypatch, tmp_path)
    monkeypatch.setattr(sr, "_review_path", lambda: tmp_path / "review.json")
    monkeypatch.setattr(sr, "_roster_path", lambda: tmp_path / "roster.json")
    sr.add_scholar("g81-made-up-scholar", "Made Up", "made up", added_by="g81", tracks=["w1773-track-a"])
    key = sr.REFLECTION_PREFIX + "g81-made-up"
    seen = sr.submit(key, "children", "g81 a made-up prompt")["body_hash"]
    assert sr.decide(key, "g81-made-up-scholar", True, seen_hash=seen)["ok"]
    adult = {"username": "g81-made-up-adult", "user_id": "g81-made-up-id"}

    def shown():
        return [x["content_key"] for x in asyncio.run(qc.children_reflection_prompts(adult))["prompts"]]
    assert shown() == [key]
    kept = json.loads((tmp_path / "review.json").read_text())
    for bad in (None, "0" * 64):
        (tmp_path / "review.json").write_text(json.dumps({**kept, key: {**kept[key], "seen_hash": bad}}))
        assert shown() == [], ("a prompt approved unseen was shown", bad)

    async def _placeholder(s, a):                      # made-up words: no Quran text, and no source is reached
        return "g81a g81b g81c"
    monkeypatch.setattr(RD, "fetch_ayah_arabic", _placeholder)
    rec = _m24_record(client.get(f"{Q}/hifz/practice/1/1").json()["passage_id"], state="in_review")
    assert ls.put_record(rec)[1] == []
    listed = {x["content_key"]: x.get("body_hash") for x in screening.lessons_beside()["lessons"]}
    lid = rec["lesson_id"]
    assert listed[ls.KEY_PREFIX + lid] == ls.record_hash(ls._load()[lid])
    assert ls.decide(lid, "g81-made-up-scholar", True, seen_hash=listed[ls.KEY_PREFIX + lid])["ok"] is True

    reactor = QEPAuthoringReactor.__new__(QEPAuthoringReactor)
    read = sr.submit("authoring:tafsir:g81", "qep_authoring/tafsir", "g81 a made-up placeholder")["body_hash"]
    now = sr.submit("authoring:tafsir:g81", "qep_authoring/tafsir", "g81 a made-up placeholder, edited")["body_hash"]
    for sent, status, why in (({}, "DENIED", "text_not_seen"), ({"seen_hash": read}, "DENIED", "text_changed"),
                              ({"seen_hash": now}, "SUCCESS", "approved")):
        out = asyncio.run(reactor._approve_annotation("authoring:tafsir:g81", {"scholar_id": "g81-made-up-scholar", **sent}))
        assert (out["status"], out["reason"]) == (status, why), out


# ── FU-2997: the kept AI answers, listed for a scholar ───────────────────────────────────────────────────────────
def test_g81_fu2997_a_rostered_scholar_is_listed_every_kept_answer_and_reviews_the_text_shown(
        client, monkeypatch, tmp_path):
    """The route says which list it is; the scholar's lists every kept answer and not who asked; the learner's own is
    their own; the panel's component reads the very fields the route answers, and sends the shown fingerprint."""
    sr, N, H, planted, _g = _world(client, monkeypatch, tmp_path)
    _calibrate(monkeypatch, tmp_path, _set())
    A = f"{Q}/ask-scholar-ai/answers"
    b = client.post(f"{Q}/ask-scholar-ai", json={"question": QUESTION}, headers=H["la"]).json()
    aid = b["answer_id"]
    mine = client.get(A, headers=H["la"]).json()
    other = client.get(A, headers=H["lb"]).json()
    got = client.get(A, headers=H["sch"])
    assert got.status_code == 200, got.text[:300]
    s = got.json()
    assert mine["as_scholar"] is False and [x["id"] for x in mine["answers"]] == [aid]
    assert other["as_scholar"] is False and other["answers"] == []
    assert s["as_scholar"] is True and [x["id"] for x in s["answers"]] == [aid] and "not a gate" not in s["answers"][0]
    one = client.get(f"{A}/{aid}", headers=H["sch"]).json()
    assert N["la"] not in json.dumps(s) and N["la"] not in json.dumps(one), "who asked was shown to the scholar"
    panel = _src("apps/workstation-superapp/src/components/qep/AIAnswersForReview.tsx")
    types = dict(re.findall(r"^type (\w+) = \{(.*?)\};\n", panel, re.S | re.M))
    for doc, name in ((s, "Listed"), (s["answers"][0], "Row"), (one, "Kept"), (one["sentences"][0], "Sentence"),
                      (one["sources"][0], "Source")):
        flat = re.sub(r"\{[^{}]*\}", "x", types[name])                       # a nested shape's own fields are not this one's
        wanted = {w for w, maybe in re.findall(r"(\w+)(\??):", flat) if not maybe}
        assert wanted and wanted <= set(doc), (name, wanted - set(doc))
    assert set(one["versions"][0]) >= {"version", "by"}
    ok = {"scholar_id": N["sch"], "seen_hash": one["body_hash"], "verdict": "agrees", "note": "made up"}
    for bad in ({**ok, "seen_hash": ""}, {**ok, "seen_hash": "0" * 64}):
        assert client.post(f"{A}/{aid}/review", json=bad, headers=H["sch"]).status_code == 409
    r = client.post(f"{A}/{aid}/review", json=ok, headers=H["sch"])
    assert r.status_code == 200 and r.json()["reviews"][-1]["said"], r.text[:300]
    assert "seen_hash" in panel and "body_hash" in panel
    assert "<AIAnswersForReview" in _src("apps/workstation-superapp/src/components/qep/ScholarReviewPanel.tsx")


# ── FU-3004: bare references ─────────────────────────────────────────────────────────────────────────────────────
NAMED = ("Sahih Bukhari 1:1", "see Bukhari 6018 there", "Muslim 2564", "Abu Dawud 4", "at-Tirmidhi 1:2", "an-Nasa'i 3",
         "Ibn Majah 224", "please read Al-Baqarah", "Al-Fatihah", "al-kahf", "Ya-Sin", "Ta-Ha", "surah Yusuf",
         "Maryam 19:16", "read Al-Nasr tonight")
PLAIN = ("Dr Bukhari sees patients at 10:30", "a Muslim charity feeds 40 families", "Abu Dawud is our plumber",
         "Yusuf, Maryam and Ibrahim are coming", "Karim Al-Nasr signed the lease", "Abdul Rahman called back",
         "look at tin mines", "Al Gore spoke", "fill the form in the room", "Fatiha is our engineer",
         "the meeting is at 12:30 on Tuesday", "Taha and Yasin ordered 3 chairs", "Dr Bukhari 10:30",
         "Muslim 400 families came", "the class of Muslim 2021")


@pytest.mark.parametrize("text", NAMED)
def test_g81_fu3004_a_reference_alone_keeps_the_words_on_the_platform(text):
    from agentic_core.ai.data_class import why_kept
    from agentic_core.religious_domain.subject_screen import named_references
    assert named_references(text) or "surah" in text, text          # "surah" itself was on the list before
    why = why_kept("business", text)
    assert why and why["by"] == "religious_content", (text, why)


@pytest.mark.parametrize("text", PLAIN)
def test_g81_fu3004_a_common_word_or_a_persons_name_is_not_a_reference(text):
    from agentic_core.religious_domain.subject_screen import named_references
    assert named_references(text) == [], text


def test_g81_fu3004_a_reference_does_not_cross_between_entities(g42):
    """through the pair channel's own check (W3331): each reference is refused; a plain sentence crosses."""
    from agentic_core import holds
    from agentic_core.api import comms as capi
    from agentic_core.org import comms
    M = g42
    M["mp"].setenv("A2A_ENTITIES", "true")
    _in_force(M, EB, EA, ["entity.overview", "a2a.message"], "b", "a")
    real = holds.is_open
    M["mp"].setattr(holds, "is_open", lambda h, u: True if h == "H67" else real(h, u))
    for i, text in enumerate(NAMED):
        with pytest.raises(comms.Refused):
            capi.between_post(EA, EB, M["acct"]["a"], text, f"g81-{i}")
    m, new = capi.between_post(EA, EB, M["acct"]["a"], "the stall plan for Tuesday is attached", "g81-plain")
    assert new and m["message_id"]


# ── FU-2936 and FU-2939: the circle ──────────────────────────────────────────────────────────────────────────────
def _scoring(client, monkeypatch, tmp_path):
    from agentic_core import holds as _holds
    from agentic_core.religious_domain import recitation_scoring as rs
    from agentic_core.religious_domain.recitation_scoring import fixtures, model
    ci, gate, N, H = _m44_circle(client, monkeypatch, tmp_path, uuid.uuid4().hex[:8])
    _calibrated(monkeypatch)           # CHANGED ON PURPOSE (G167 review 2, FU-3495): only a calibrated rule is shown
    _p, wav, verse = _made_up(counts={_madd_at(_made_up()[0]): 1})
    _cache_verse(monkeypatch, verse)
    inner = _holds.is_open
    scoring = {N[x] for x in "EABT"}
    monkeypatch.setattr(_holds, "is_open", lambda hid, u: (isinstance(u, dict) and u.get("username") in scoring)
                        if hid == rs.HOLD else inner(hid, u))
    return ci, N, H, {"take_wav_base64": base64.b64encode(wav).decode("ascii")}, model, fixtures, scoring


def test_g81_fu2936_a_teacher_looks_only_at_what_the_learner_kept_by_consent_and_nothing_waits_for_it(
        client, monkeypatch, tmp_path):
    """Scoring keeps nothing; the learner keeps one result's findings by their own consent; altered findings, another
    account's, or no consent keep nothing; the circle's teacher (nobody else) reads them, never a recording, and writes
    one look shown to the learner with the teacher's name and the day; the score route answers the same with or without
    a look; withdrawing the opt-in hides it, removing takes it, and the learner's own delete takes it."""
    from agentic_core.religious_domain.circle_extras import spot_checks as sc
    ci, N, H, take, model, fixtures, scoring = _scoring(client, monkeypatch, tmp_path)
    E, A, B, T = (N[x] for x in "EABT")
    monkeypatch.setattr(model, "load", lambda: (fixtures.StandIn(), "a made-up model, for this test only"))
    before = ci._path().read_bytes()
    r = client.post(f"{Q}/recitation-scoring/score/2/7", json=take, headers=H[A])
    assert r.status_code == 200, r.text[:300]
    offer = r.json()["for_your_teacher"]
    assert offer["findings"] and offer["consent_said"] == sc.CONSENT and ci._path().read_bytes() == before
    K = f"{Q}/circle/kept-results"
    res = {k: v for k, v in offer.items() if k != "consent_said"}
    worse = {**res, "findings": [{**res["findings"][0], "confidence": 0.01}]}
    for who, body in ((A, {"result": res}), (A, {"result": res, "consent": "yes"}), (A, {"result": worse, "consent": True}),
                      (B, {"result": res, "consent": True})):
        assert client.post(K, json=body, headers=H[who]).status_code == 422, body
    assert ci._path().read_bytes() == before, "something was kept without consent, altered or another's"
    r = client.post(K, json={"result": res, "consent": True}, headers=H[A])
    assert r.status_code == 200, r.text[:300]
    kid = r.json()["kept_result"]["id"]
    assert take["take_wav_base64"][:60] not in ci._path().read_text(), "a recording was kept"
    seen = client.get(K, headers=H[E]).json()
    assert [(x["id"], x["learner"], x["spot_check"]) for x in seen["kept_results"]] == [(kid, A, None)]
    assert "optional" in seen["basis"] and "Nothing waits for it" in seen["basis"]
    _m44_no_placing({k: v for k, v in seen.items() if k != "ai_label"}, "the kept results")
    #  nobody else
    assert client.get(K, headers=H[B]).json()["kept_results"] == []
    look = {"says": "differs", "words": "made up: listen to the second word again"}
    for who in (A, B, T):
        assert client.post(f"{K}/{kid}/spot-check", json=look, headers=H[who]).status_code == 404, who
    scoring.discard(E)
    assert client.post(f"{K}/{kid}/spot-check", json=look, headers=H[E]).status_code == 423
    scoring.add(E)
    for bad in ({"says": "wrong", "words": "x"}, {"says": "agrees", "words": " "},
                {"says": "agrees", "words": chr(0x628) + chr(0x627)}):
        assert client.post(f"{K}/{kid}/spot-check", json=bad, headers=H[E]).status_code == 422, bad
    assert client.post(f"{K}/{kid}/spot-check", json=look, headers=H[E]).status_code == 200
    mine = client.get(K, headers=H[A]).json()["kept_results"][0]
    assert (mine["spot_check"]["teacher"], mine["spot_check"]["on"], mine["spot_check"]["words"]) == (
        E, ci._today(), look["words"]) and mine["findings"][0]["confidence"] == res["findings"][0]["confidence"]
    #  never a gate: the same take is answered the same whether or not a teacher looked
    again = client.post(f"{Q}/recitation-scoring/score/2/7", json=take, headers=H[A]).json()
    assert again["findings"] == r_findings(offer, again) and "spot_check" not in again
    #  the opt-in withdrawn: the teacher sees nothing of it
    monkeypatch.setattr(ci, "_not_withdrawn", lambda name, _r=ci._not_withdrawn: name != A and _r(name))
    assert client.get(K, headers=H[E]).json()["kept_results"] == []
    #  removed by the learner only
    assert client.delete(f"{K}/{kid}", headers=H[B]).status_code == 404
    assert client.delete(f"{K}/{kid}", headers=H[A]).status_code == 200
    assert ci._read()["spot_checks"] == []


def r_findings(offer, again):
    """The second answer's own findings, once they are found to be the first's."""
    keys = ("rule", "word", "from_ms", "to_ms", "confidence", "calibrated")
    assert [{k: f.get(k) for k in keys} for f in again["findings"]] == offer["findings"]
    return again["findings"]


def test_g81_fu2936_a_learners_own_delete_and_the_erasure_take_what_they_kept(client, monkeypatch, tmp_path):
    from agentic_core.api._irreversible import RECORD_WORDS
    from agentic_core.auth import erase_person as EP
    from agentic_core.religious_domain.circle_extras import store as st
    monkeypatch.setattr(EP, "journal_paths", lambda: [tmp_path / "g81_journal.jsonl"])
    ci, N, H, take, model, fixtures, _s = _scoring(client, monkeypatch, tmp_path)
    monkeypatch.setattr(model, "load", lambda: (fixtures.StandIn(), "a made-up model, for this test only"))
    ids = {}
    for x in "AB":
        o = client.post(f"{Q}/recitation-scoring/score/2/7", json=take, headers=H[N[x]]).json()["for_your_teacher"]
        o.pop("consent_said")
        r = client.post(f"{Q}/circle/kept-results", json={"result": o, "consent": True}, headers=H[N[x]])
        ids[x] = r.json()["kept_result"]["id"]
    exp = client.get(f"{Q}/learner/{N['A']}/export", headers=H[N["A"]])
    assert exp.status_code == 200 and ids["A"] in exp.text and ids["B"] not in exp.text
    r = client.delete(f"{Q}/learner/{N['A']}", headers=H[N["A"]], params={"confirm": RECORD_WORDS})
    assert r.status_code == 200, r.text[:300]
    assert [x["id"] for x in ci._read()["spot_checks"]] == [ids["B"]]
    b = next(x for x in ci._read()["spot_checks"])
    with_store = ci._read()
    assert st.erase(with_store, b["learner"]) >= 1 and with_store["spot_checks"] == [], "the erasure left it"


def test_g81_fu2939_the_practice_is_not_assessed_without_a_model_and_the_prize_is_the_judges_decision(
        client, monkeypatch, tmp_path):
    """With no model (FU-2163) an entrant's practice take is answered "not assessed" in words, nothing kept. The prize:
    recorded by the organiser only, naming one entrant and judges of the event; refused before the event opens, for an
    event with no prize, a judge not of the event, or somebody not entered; no mark is read or needed and the entrants
    keep the order they entered; another entrant is told only that one was recorded."""
    from agentic_core.religious_domain import passages as _passages
    from agentic_core.religious_domain.circle_extras import competitions as cm
    ci, N, H, take, _model, _f, _s = _scoring(client, monkeypatch, tmp_path)
    E, A, B, J, K, T = (N[x] for x in "EABJKT")
    crit = [{"name": "a made-up criterion", "most": 10}]
    V = f"{Q}/circle/events"

    def event(**kw):
        return client.post(V, json={"title": "a made-up event", "criteria": crit, "judges": [J, K], "practice_ai": True, **kw},
                           headers=H[E]).json()["event"]["id"]
    eid, bare = event(prize="a made-up book token"), event()
    give = {"learner": B, "judges": [J, K]}
    assert client.post(f"{V}/{eid}/award", json=give, headers=H[E]).status_code == 409        # not opened yet
    rows = dict(_passages.register_rows() or {})
    rows[cm.SCHEME_ROW] = {**rows.get(cm.SCHEME_ROW, {}), "status": "current", "read_on": ci._today(),
                           "permits": ["MADE UP FOR THIS TEST ONLY: judges' marks per criterion, added up"]}
    monkeypatch.setattr(_passages, "register_rows", lambda: rows)
    for e in (eid, bare):
        assert client.post(f"{V}/{e}/open", headers=H[E]).status_code == 200
        for who in (A, B):
            assert client.post(f"{V}/{e}/entry", headers=H[who]).status_code == 200
    before = ci._path().read_bytes()
    r = client.post(f"{V}/{eid}/practice/2/7", json=take, headers=H[A])
    assert r.status_code == 503 and "nothing was assessed" in r.text.lower(), (r.status_code, r.text[:300])
    for who, e, body, code in ((A, eid, give, 404), (J, eid, give, 404), (T, eid, give, 404), (E, bare, give, 409),
                               (E, eid, {"learner": B, "judges": []}, 422), (E, eid, {"learner": B, "judges": [T]}, 422),
                               (E, eid, {"learner": B, "judges": [J, J]}, 422), (E, eid, {"judges": [J]}, 422),
                               (E, eid, {"learner": N["C"], "judges": [J]}, 404),
                               (E, eid, {**give, "mark": 9}, 422)):
        r = client.post(f"{V}/{e}/award", json=body, headers=H[who])
        assert r.status_code == code, (body, r.status_code, r.text[:200])
    assert ci._path().read_bytes() == before, "a refused prize, or a practice take, was kept"
    order = [x["account"] for x in ci._read()["events"][0]["entrants"]]
    #  no judge has marked anybody: the record asks for no mark, because it is not worked out from one
    r = client.post(f"{V}/{eid}/award", json=give, headers=H[E])
    assert r.status_code == 200, r.text[:300]
    assert (r.json()["award"]["learner"], r.json()["award"]["judges"], r.json()["award"]["recorded_by"]) == (B, [J, K], E)
    assert r.json()["basis"] == cm.AWARD_SAID and "did not choose it" in cm.AWARD_SAID

    def seen(who):
        return next(x for x in client.get(V, headers=H[who]).json()["events"] if x["id"] == eid)["award"]
    assert seen(B)["yours"] is True and seen(J)["learner"] == B
    assert set(seen(A)) == {"recorded_on", "yours", "said"} and B not in json.dumps(seen(A))
    assert [x["account"] for x in ci._read()["events"][0]["entrants"]] == order
    src = _src("agentic_core/religious_domain/circle_extras/competitions.py")
    body = src[src.index("def record_award"):src.index("def award_shown")]
    assert not re.search(r"marks\b.*\[|sum\(|max\(|sorted\(|_total", body), "the prize is worked out"
    #  the prize recorded for an entrant who leaves goes with their entry
    assert client.delete(f"{V}/{eid}/entry", headers=H[B]).status_code == 200
    assert seen(E) is None and "award" not in json.dumps([x for x in ci._read()["events"] if x.get("award")])


def test_g81_fu2936_and_fu2939_an_erased_or_leaving_person_is_left_on_no_look_and_no_prize(monkeypatch):
    """In a made-up circle file: an erased teacher's words go from a learner's kept result (the result stays), an erased
    judge's name goes from the prize, and the prize goes with an erased learner, or with their own delete; leaving the
    circle takes what was kept for its teacher; a named learner who withdrew is shown to nobody."""
    import copy
    from agentic_core.religious_domain import circle as ci
    from agentic_core.religious_domain.circle_extras import competitions as cm
    from agentic_core.religious_domain.circle_extras import store as st
    who = {"username": "g81-l", "user_id": "g81-l-id"}
    award = {"learner": "g81-l", "learner_id": "g81-l-id", "judges": ["g81-j", "g81-k"], "recorded_by": "g81-o",
             "recorded_on": "2026-01-02"}
    doc = {**{p: [] for p in ci.PARTS},
           "circles": [{"id": "g81-c", "learners": [{"account": "g81-l", "account_id": "g81-l-id"}]}],
           "spot_checks": [{"id": "g81-s", "circle": "g81-c", "learner": "g81-l", "learner_id": "g81-l-id",
                            "looked": {"by": "g81-j", "by_id": "g81-j-id", "words": "made up"}}],
           "events": [{"id": "g81-e", "circle": "g81-c", "organiser": "g81-o", "marks": [], "prize": "made up",
                       "entrants": [{"account": "g81-l", "account_id": "g81-l-id"}],
                       "judges": [{"account": "g81-j"}, {"account": "g81-k"}], "award": award}]}
    d = copy.deepcopy(doc)
    assert st.erase(d, "g81-j") >= 2
    assert d["spot_checks"][0]["looked"] is None and d["events"][0]["award"]["judges"] == ["g81-k"]
    assert "g81-j" not in json.dumps(d), "the erased person is still named"
    for take in (lambda x: st.erase(x, "g81-l"), lambda x: st.delete_own(x, who),
                 lambda x: st.remove_learner(x, "g81-c", who)):
        d = copy.deepcopy(doc)
        assert take(d)
        assert d["events"][0]["award"] is None and d["spot_checks"] == [], d
    organiser = {"username": "g81-o", "user_id": "g81-o-id"}
    monkeypatch.setattr(ci, "_not_withdrawn", lambda name: True)
    assert cm.award_shown(doc["events"][0], who)["yours"] is True
    monkeypatch.setattr(ci, "_not_withdrawn", lambda name: name != "g81-l")
    assert cm.award_shown(doc["events"][0], who) is None and cm.award_shown(doc["events"][0], organiser) is None


# ── FU-2126: the offline changes, at the server ──────────────────────────────────────────────────────────────────
def test_g81_fu2126_each_offline_kind_is_checked_again_and_takes_only_its_own_fields(client, monkeypatch, tmp_path):
    """A review and a trouble spot made offline are each applied through the learner's own routes, under their own
    sign-in; another account's uid, another kind's field, a time not yet come and an unknown kind write nothing; a
    review the learner made again since is said to have been."""
    from agentic_core.religious_domain import api as RD
    monkeypatch.setattr(RD, "_hifz_path", lambda k, _r=RD._hifz_path: tmp_path / _r(k).name)
    monkeypatch.setattr(RD, "_gami_path", lambda k, _r=RD._gami_path: tmp_path / _r(k).name)
    _mods, N, H, _pw = _w1905_setup(client, monkeypatch, tmp_path)
    for k in ("la", "lb"):
        w = client.get(f"{Q}/consent", headers=H[k]).json()["wording_hash"]
        assert client.post(f"{Q}/consent/opt-in", json={"wording_hash": w}, headers=H[k]).status_code == 200
    R = f"{Q}/offline/replay"
    past = "2026-01-02T03:04:05Z"
    spot = {"kind": "trouble_spot", "uid": N["la"], "surah_number": 1, "ayaat_range": [2, 3], "made_at": past}
    rev = {"kind": "hifz_review", "uid": N["la"], "ayah_ref": "1:2", "quality": 4, "made_at": past}

    def files():
        return {p.name: p.read_bytes() for p in tmp_path.glob("*hifz*")}
    before = files()
    for who, body in (("lb", spot), ("lb", rev), ("la", {**spot, "quality": 4}), ("la", {**rev, "surah_number": 1}),
                      ("la", {**rev, "made_at": "2999-01-01T00:00:00Z"}), ("la", {**spot, "kind": "award"}),
                      ("la", {k: v for k, v in rev.items() if k != "quality"}), ("la", {**spot, "ayaat_range": [2, 99]})):
        r = client.post(R, json=body, headers=H[who])
        assert r.status_code in (403, 404, 422), (body, r.status_code, r.text[:200])
        assert files() == before, body
    r = client.post(R, json=spot, headers=H["la"])
    assert r.status_code == 200 and r.json()["applied"] is True and "trouble spot" in r.json()["said"], r.text[:300]
    r = client.post(R, json=rev, headers=H["la"])
    assert r.status_code == 200 and r.json()["moved_since"] is False, r.text[:300]
    r = client.post(R, json=rev, headers=H["la"])
    assert r.json()["moved_since"] is True and "again after making this one" in r.json()["said"]


def test_g81_fu2126_the_device_side_as_written():
    """The parts a server test can hold of lib/offlinePack.ts (the rendered tests drive the rest): both kinds queued,
    one waiting time for an open answer, nothing but the account's tag and sealed bytes on the kept row, and the one
    sender goes through the sign-in's own client."""
    src = _src("apps/workstation-superapp/src/lib/offlinePack.ts")
    assert re.search(r"QUEUED_KINDS[^=]*= \['hifz_review', 'trouble_spot'\]", src)
    assert "OPEN_ANSWER_HOURS = 24" in src and "NO_ANSWER_SAID" in src and "otherSignInSaid" in src
    assert re.search(r"\.put\(\{ account, iv, sealed \}, 'record'\)", src), "the kept row holds more than sealed bytes"
    assert "fetch(" not in "\n".join(x for x in src.splitlines() if "replay" in x.lower())


# ── FU-2926: the learner's own delete, after a restore ───────────────────────────────────────────────────────────
def test_g81_fu2926_a_learners_delete_survives_a_restore_and_what_they_kept_since_stays(client, monkeypatch, tmp_path):
    """A made-up learner reviews an ayah and keeps a result in the circle; a snapshot; they delete their record; each
    file of the snapshot is restored and the replay takes it out again before anything is served; another learner's
    circle records are untouched; what the learner makes after the delete is kept by a later replay."""
    from agentic_core.api._irreversible import RECORD_WORDS
    from agentic_core.auth import erase_person as EP
    from agentic_core.ops import snapshots as S
    from agentic_core.religious_domain import api as RD
    ci, N, H, take, model, fixtures, _s = _scoring(client, monkeypatch, tmp_path)
    from agentic_core import config
    (tmp_path / "data").mkdir()
    monkeypatch.setitem(config.settings.__dict__, "data_dir", str(tmp_path / "data"))
    monkeypatch.setattr(ci, "_path", lambda: tmp_path / "data" / ci.STORE)                 # under the snapshot's root
    for const, sub in (("_HIFZ_STORE", RD._HIFZ_STORE.name), ("_GAMI_STORE", RD._GAMI_STORE.name)):
        (tmp_path / "data" / sub).mkdir()
        monkeypatch.setattr(RD, const, tmp_path / "data" / sub)
    jr = tmp_path / "g81_journal.jsonl"
    monkeypatch.setattr(EP, "journal_paths", lambda: [jr])
    monkeypatch.setattr(model, "load", lambda: (fixtures.StandIn(), "a made-up model, for this test only"))
    assert ci.main(["name-educator", N["E"], "--confirm", N["E"]]) in (0, 1)
    assert client.post(f"{Q}/circle", headers=H[N["E"]]).status_code == 200
    for x in "AB":
        assert client.post(f"{Q}/circle/learners", json={"account": N[x]}, headers=H[N["E"]]).status_code == 200

    def keep(x):
        o = client.post(f"{Q}/recitation-scoring/score/2/7", json=take, headers=H[N[x]]).json()["for_your_teacher"]
        o.pop("consent_said")
        r = client.post(f"{Q}/circle/kept-results", json={"result": o, "consent": True}, headers=H[N[x]])
        assert r.status_code == 200, r.text[:300]

    def review(ref):
        r = client.post(f"{Q}/hifz/review", json={"uid": N["A"], "ayah_ref": ref, "quality": 4}, headers=H[N["A"]])
        assert r.status_code == 200, r.text[:300]
    keep("A"), keep("B"), review("1:2")
    from agentic_core.auth import core
    who = core._load_users()[N["A"]]
    f = RD._hifz_path(RD.own_learner_key(who))
    if not f.exists():
        f = RD._hifz_path(RD.learner_key_for(N["A"]))
    assert f.exists()
    t = S.take(by="g81", synthetic=True)
    rows = {x["path"]: x for x in S.manifest(t["snapshot"])["files"]}
    time.sleep(1.1)
    d = client.delete(f"{Q}/learner/{N['A']}", headers=H[N["A"]], params={"confirm": RECORD_WORDS})
    assert d.status_code == 200 and d.json()["journal"].startswith("journalled"), d.text[:300]
    line = json.loads(jr.read_text().splitlines()[-1])
    assert (line["event"], line["store"], line["user_id"]) == ("self_deleted", "qep_learner", who["user_id"])
    assert not f.exists()
    rel = f.relative_to(S._root()).as_posix()
    out = S._do_restore(t["snapshot"], rel, rows[rel]["sha256"], "g81-restore")
    assert out["restored"] is True and EP.held() is None, out
    #  G188 - no restore of a snapshot puts the circle's store back; a restore of the disk or of a backup does, and the replay follows
    rel = ci._path().relative_to(S._root()).as_posix()
    with pytest.raises(S.Refused, match="nothing was changed"):
        S._do_restore(t["snapshot"], rel, rows[rel]["sha256"], "g81-restore")
    older = (S.folder() / t["snapshot"] / "files" / rel).read_bytes()
    assert N["A"].encode() in older, "the older copy holds nothing of theirs to bring back"
    EP.restore_begun("g81 a restore of the disk")
    ci._path().write_bytes(older)
    assert EP.replay(via="g81 a restore of the disk", full=True)["stopped"] is None and EP.held() is None
    assert not f.exists(), "the deleted memorisation record came back with the restore"
    doc = ci._read()
    assert [x["learner"] for x in doc["spot_checks"]] == [N["B"]], "the deleted circle record came back"
    assert N["A"] not in json.dumps(doc["self_deletes"])
    #  what they keep since is theirs
    time.sleep(1.1)
    review("1:3")
    keep("A")
    again = EP.replay(via="g81")
    #  the ayaat by name, never the file's text: a time of day in it ("10:41:23") holds "1:2" as well
    assert again["stopped"] is None and f.exists(), again
    assert [x["ayah_ref"] for x in json.loads(f.read_text())["sessions"]] == ["1:3"], again
    assert sorted(x["learner"] for x in ci._read()["spot_checks"]) == sorted((N["A"], N["B"]))
    #  a name another account holds now is not touched
    assert RD.replay_self_delete(N["A"], "another-account-id", "2999-01-01T00:00:00Z", "name:00") == 0 and f.exists()


def test_g81_fu2926_every_part_kept_before_the_delete_is_taken_again_and_none_begun_since(monkeypatch, tmp_path):
    """Each part learner_delete takes, as a restore would bring it back: the memorisation and award records, the
    imported plan, copies set aside, the children's record, the explanation requests, the lesson completions and the
    memory palace. Begun at or before the delete, each goes; begun a second after it, each stays."""
    from agentic_core import config
    from agentic_core.api import qep_children as qc
    from agentic_core.auth import owner_ids as oi
    from agentic_core.religious_domain import api as RD
    from agentic_core.religious_domain import circle as ci
    from agentic_core.religious_domain.authored_lessons import completion, explanations
    from agentic_core.religious_domain.immersive import palace
    monkeypatch.setitem(config.settings.__dict__, "data_dir", str(tmp_path / "data"))
    for const in ("_HIFZ_STORE", "_GAMI_STORE"):
        (tmp_path / const).mkdir()
        monkeypatch.setattr(RD, const, tmp_path / const)
    monkeypatch.setattr(ci, "_path", lambda: tmp_path / "circle.json")
    name, uid, at = "g81-made-up-learner", "g81-made-up-id", "2026-06-01T00:00:00Z"
    monkeypatch.setattr(oi, "_users", lambda: {name: {"username": name, "user_id": uid}})
    key = RD.learner_key_for(name)
    hifz, gami = RD._hifz_path(key), RD._gami_path(key)

    def parts(t):
        aside = t.replace("-", "").replace(":", "")
        return {hifz: {"created_at": t}, gami: {"created_at": t}, RD._extras.plans.path_for(key): {"imported_at": t},
                hifz.with_name(f"{hifz.stem}.corrupt-{aside}-0123abcd.json"): {},
                gami.with_name(f"{gami.stem}.corrupt-{aside}-0123abcd.json"): {},
                qc._record_path(name): {"children": {}, "began_at": t},
                explanations.path_for(key): {"requests": [{"asked_at": t}]},
                completion.path_for(key): {"facts": [{"finished_at": t}]},
                palace._path(): {"palaces": {key: {"made_at": t}, "g81-somebody-else": {"made_at": "2026-01-01T00:00:00Z"}}}}

    def left(t):
        """What a replay leaves of a restore of files begun at T: their names, the palace's by whose it is."""
        for p, body in parts(t).items():
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(body))
        RD.replay_self_delete(name, uid, at, "name:g81")
        assert "g81-somebody-else" in palace._load()["palaces"], "another learner's palace was taken"
        return sorted(p.name for p in parts(t) if p.exists() and (p != palace._path() or key in palace._load()["palaces"]))
    assert left(at) == [], "a part from before the delete was left"
    since = "2026-06-01T00:00:01Z"
    assert left(since) == sorted(p.name for p in parts(since)), "a part begun since the delete was taken"
    #  a children's record says when it began, once: a later write keeps it
    p = qc._record_path("g81-another-made-up-adult")
    qc._keep(p, {"children": {}})
    began = qc._load(p)["began_at"]
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", began)
    qc._keep(p, {**qc._load(p), "began_at": "2026-01-01T00:00:00Z"})
    assert qc._load(p)["began_at"] == "2026-01-01T00:00:00Z"


# ── FU-2967: the review accounts' checklist ──────────────────────────────────────────────────────────────────────
def test_g81_fu2967_the_checklist_answers_an_adult_review_account_only(client, monkeypatch, tmp_path):
    """Every hold of the register and the five features' pages to a review account the Owner's command made; to a plain
    account, a scholar, a tester, a reviewer's plain account, the administrator, a child, nobody at all and sign-in off
    it is an address that is not there; a review account suspended since is told the same."""
    from agentic_core import holds
    (_sr, _al, _st, _ex, ra, core), N, H, _pw = _w1905_setup(client, monkeypatch, tmp_path)
    asked = []
    real = holds.is_open
    monkeypatch.setattr(holds, "is_open", lambda h, u: asked.append(h) or real(h, u))
    r = client.get(CHECK, headers=H["la"])
    assert r.status_code == 200, r.text[:300]
    ids = [x["id"] for x in json.loads(_src("docs/HOLDS_REGISTER.json"))["holds"]]
    assert [x["id"] for x in r.json()["rows"]] == ids and asked == [], "reading the list counted as a use of a hold"
    features = [x["id"] for x in r.json()["features"]]
    assert features == list(json.loads(_src("docs/PREVIEW_CHECKLIST.json"))["features"])
    one = client.get(f"{CHECK}/{features[0]}", headers=H["la"]).json()
    assert one["steps"] and one["holds"] and "nothing" in one["said"]
    miss = client.get(f"{CHECK}/nothing-of-this-name", headers=H["la"])
    for path in (CHECK, f"{CHECK}/{features[0]}"):
        for k in ("au", "sch", "tst", "ait", "rvw", "adm", "ch", None):
            x = client.get(path, headers=H[k] if k else {})
            #  a child's sign-in is stopped before any route of the platform (403); with no account, 401 or 404
            assert x.status_code in {None: (401, 404), "ch": (403,)}.get(k, (404,)) and "H01" not in x.text, (
                path, k, x.text[:200])
            if x.status_code == 404:
                assert x.text == miss.text, k
    #  a reviewer's account whose time ran out, and accounts whose access was ended
    assert client.get(CHECK, headers=H["rr"]).status_code == 200
    users = core._load_users()
    users[N["rr"]][core.REVIEWER_ACCESS] = {**users[N["rr"]][core.REVIEWER_ACCESS], "expires_at": "2026-01-01T00:00:00Z"}
    core._save_users(users)
    assert client.get(CHECK, headers=H["rr"]).status_code in (401, 403, 404)
    assert ra.revoke_all()[1] is None
    assert client.get(CHECK, headers=H["la"]).status_code in (401, 403, 404)
    monkeypatch.setenv("AUTH_ENABLED", "false")
    assert client.get(CHECK).status_code == 404


def test_g81_fu2967_the_checklists_own_check_refuses_an_ended_access_whatever_let_the_request_in(
        client, monkeypatch, tmp_path):
    """The sign-in refuses a suspended account, a reviewer whose time ran out and a child before the route is reached;
    the route's own check, asked here directly, refuses each of them too."""
    from fastapi import HTTPException
    from agentic_core.api import review_checklist as rc
    (_sr, _al, _st, _ex, _ra, core), N, _H, _pw = _w1905_setup(client, monkeypatch, tmp_path)
    users = core._load_users()
    for k in ("la", "rr"):
        assert rc._reviewer(users[N[k]])["username"] == N[k]
    users[N["la"]][core.SUSPENDED] = True
    users[N["rr"]][core.REVIEWER_ACCESS] = {**users[N["rr"]][core.REVIEWER_ACCESS], "expires_at": "2026-01-01T00:00:00Z"}
    core._save_users(users)
    for k in ("la", "rr", "ch", "au", "adm"):
        with pytest.raises(HTTPException) as e:
            rc._reviewer(core._load_users()[N[k]])
        assert (e.value.status_code, e.value.detail) == (404, rc.NOT_HERE), k


# ── FU-2966: the marks and the walk ──────────────────────────────────────────────────────────────────────────────
def test_g81_fu2966_every_hold_with_a_page_draws_a_mark_and_the_walk_reports_those_it_reads():
    """Every hold the checklist places on a page is marked in the page's own sources, with an id of the register; the
    walk lists the marks each page drew and says which shown holds it did not see marked; marks it could not read are
    said to be unread, never "none"."""
    import demo_autopilot as da
    listed = {h: r for h, r in json.loads(_src("docs/PREVIEW_CHECKLIST.json"))["holds"].items()}
    known = {x["id"] for x in json.loads(_src("docs/HOLDS_REGISTER.json"))["holds"]}
    marked = {}
    for p in APP.rglob("*.tsx"):
        if p.name.endswith(".test.tsx"):
            continue
        for ids in re.findall(r'(?:<HoldMark id|data-hold)="([^"]+)"', p.read_text(encoding="utf-8")):
            for h in ids.split():
                marked.setdefault(h, set()).add(p.name)
    assert set(marked) <= known, sorted(set(marked) - known)
    missing = sorted(h for h, r in listed.items() if r.get("page") and h not in marked)
    assert missing == [], ("no mark drawn for", missing)
    assert da.holds_marked(["H21", "H21 H04", "x", None, "H1", "<b>H99999</b>"]) == ["H04", "H21"]
    plan = [{"page": "/qep", "view": "adult", "holds": ["H21", "H24"]}, {"page": "/x", "view": "adult", "holds": []}]
    status = {"view": "adult", "held_shown": [{"id": "H21"}, {"id": "H24"}]}
    drawn = iter([["H21", "H28"], []])
    got = da.preview_walk(plan, lambda v: None, lambda p: True, lambda: status, lambda: next(drawn))
    assert [x["marked"] for x in got] == [["H21", "H28"], []]
    lines = da.preview_walk_lines(got)
    assert "marked on the page: H21, H28" in lines[0] and "not marked as the page opened" in lines[0] and "H24" in lines[0]
    assert "marked on the page: none" in lines[1]
    unread = da.preview_walk(plan[:1], lambda v: None, lambda p: True, lambda: status)
    assert unread[0]["marked"] is None and "marks not read" in da.preview_walk_lines(unread)[0]
    assert "[data-hold]" in da.HOLD_MARKS and "data-hold" in _src("apps/workstation-superapp/src/components/HoldMark.tsx")


def test_g81_nothing_is_released_and_no_switch_is_set():
    """No hold of the register is released by this round and no new hold was needed; the round's new modules name no
    switch and write no Arabic letter."""
    reg = json.loads(_src("docs/HOLDS_REGISTER.json"))["holds"]
    assert all(r.get("released_on") is None for r in reg if r["id"] in ("H21", "H24", "H27", "H28"))
    for rel in ("agentic_core/religious_domain/circle_extras/spot_checks.py", "agentic_core/api/review_checklist.py",
                "apps/workstation-superapp/src/components/qep/SpotChecks.tsx",
                "apps/workstation-superapp/src/components/qep/PracticeTake.tsx",
                "apps/workstation-superapp/src/components/qep/AIAnswersForReview.tsx",
                "apps/workstation-superapp/src/components/ReviewChecklist.tsx"):
        s = _src(rel)
        assert not re.search("[\u0600-\u06ff\u0750-\u077f\ufb50-\ufdff\ufe70-\ufeff]", s), rel
        assert "AI_ALLOW_" not in s and "REAL_MONEY" not in s and "SELF_SERVE" not in s, rel


def test_g81_the_pages_draw_what_the_round_built():
    """The studio's result offers the keep, the circle draws the kept results, the event row records and sends a practice
    take and the organiser's record of the prize, the review band draws the checklist, and each asks the routes above."""
    c = "apps/workstation-superapp/src/components/"
    assert "<KeepForTeacher" in _src(c + "qep/RecitationScoring.tsx") and "<SpotChecks" in _src(c + "qep/CirclePanel.tsx")
    spot = _src(c + "qep/SpotChecks.tsx")
    assert "/api/v1/qep/circle/kept-results" in spot and "consent" in spot and "spot-check" in spot
    comp = _src(c + "qep/Competitions.tsx")
    assert "<PracticeTake" in comp and "/award" in comp and "sendPracticeTake" in _src(c + "qep/PracticeTake.tsx")
    assert "/practice/" in _src("apps/workstation-superapp/src/lib/recitationScoring.ts")
    assert "<ReviewChecklist" in _src(c + "ReviewBand.tsx") and CHECK in _src(c + "ReviewChecklist.tsx")
    assert "qep-queue-answers" in _src(c + "QEPStudio.tsx")
