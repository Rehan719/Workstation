"""G53 (merged round "Recitation scoring completed; historical settings and the virtual mosque": W1953 (P6.16 clauses
4-6) and W1919 (P6.9 clause 2); rows FU-2836 and FU-2829's clause 2, X17 waiting). One guard per clause group
(test_w1953_ x3, test_w1919_) and the round's own (test_g53_). Sign-in on in this process only (monkeypatch), made-up
accounts and made-up children only, every store in each test's own folder, made-up signals only (never a voice, never a
verse: every letter built with chr()). Nothing connects outward, no switch is set outside monkeypatch, nothing is
approved, released or deleted, and no religious text is written: a narrative planted here is labelled made up."""
from __future__ import annotations

import ast
import base64
import json
import pathlib
import re
import sys
import unicodedata
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import (_g47_child_signs_in, _m44_circle, _m44_no_placing, _w1951_made_up_verse,  # noqa: E402,F401
                            client)
from test_g47_guardian import _bearer, _family  # noqa: E402

APP = ROOT / "apps/workstation-superapp/src"
RS = "agentic_core/religious_domain/recitation_scoring/"
H = "/api/v1/child-mode"
S = "/api/v1/qep/recitation-scoring"
X = "/api/v1/qep/immersive"
EXTERNAL = "AI_ALLOW_" + "EXTERNAL"
FIVE = ("AUTH_ENABLED", "SELF_SERVE_SIGNUP", EXTERNAL, "REAL_MONEY_ENABLED", "SOLE_TRADER_PACK_ENABLED")
NEW = [RS + "label.py", "agentic_core/religious_domain/immersive/settings.py", "docs/IMMERSIVE_SETTINGS.json",
       "apps/workstation-superapp/src/components/qep/AiLabel.tsx",
       "apps/workstation-superapp/src/components/qep/AiLabel.test.tsx",
       "apps/workstation-superapp/src/components/immersive/HistoricalSettings.tsx",
       "apps/workstation-superapp/src/components/immersive/HistoricalSettings.test.tsx"]
RANKING = ("rank", "leaderboard", "place", "position", "percentile", "compared_with", "top_5", "winner", "standing",
           "best_of", "better_than")


def _src(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def _code(text):
    """A TSX file's lines that are not comments."""
    return "\n".join(x for x in text.splitlines() if not x.lstrip().startswith("//"))


def _made_up(counts=None):
    """(passage, the WAV of a made-up take with the planted faults, the verse's text): never a voice or a verse."""
    from agentic_core.religious_domain.recitation_scoring import audio, fixtures, phonemes
    verse = _w1951_made_up_verse()
    p = phonemes.derive(verse)
    return p, audio.to_wav(fixtures.take(p, **({"counts": counts} if counts else {}))), verse


def _madd_at(p):
    return next(i for i in p.instances if p.units[i].rule == "madd_natural")


def _calibrated(monkeypatch, rules=("madd_natural",)):
    """A made-up generated report's state that calibrates the named rules (this process only)."""
    from agentic_core.religious_domain.recitation_scoring import calibration
    figs = {"instances": 250, "pipeline_kappa_lowest": 0.71, "teachers_kappa": 0.8,
            "reliability": {"bins": [{"n": 0, "observed_error_share": 0.5}] * calibration.BINS, "pooled_error_share": 0.6}}
    st = {"calibrated": {r: dict(figs, rule=r) for r in rules}, "made_up": False, "said": "made up for this test only"}
    monkeypatch.setattr(calibration, "state", lambda: st)


def _cache_verse(monkeypatch, verse):
    from agentic_core.religious_domain import api as q
    cache = {"ayah_2_7_quran-uthmani": {"fetched_at": "made-up", "data": {"data": {"text": verse}}}}
    monkeypatch.setattr(q, "_cache_read", lambda name: cache.get(name))
    #  CHANGED ON PURPOSE (merged round G184): the made-up verse is a kept copy, read only while no file of the text is pinned
    from fixtures import no_pinned_text
    no_pinned_text.taken_away(monkeypatch)


def _files(root):
    return {x.relative_to(root).as_posix(): x.read_bytes() for x in pathlib.Path(root).rglob("*") if x.is_file()}


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1953 (P6.16 clauses 4 and 6) - THE ONE LABEL ON EVERY SURFACE; A TEACHER'S REVIEW OPTIONAL; NEVER A RANK
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_w1953_every_result_carries_the_one_label_with_scope_confidence_and_sources_and_never_a_rank(
        client, monkeypatch, tmp_path):
    """L1 THE LABEL: every result the pipeline makes, the learner's view of it, the scope answer and the score route's
    answer carry the one block (label.LABEL with the scope's version, assessed and not-assessed lists, a confidence line
    per rule saying whether it is calibrated, and the sources: the verified text, the model's row, the calibration
    report); the learner's view labels only the rules it shows. L2 A TEACHER'S REVIEW IS OPTIONAL: the teacher's
    sentence says a later spot-check, not a gate, and still "Do not rely on them". L3 NEVER A RANK: a key that ranks or
    compares learners is refused anywhere in an answer, and a result planted with one is refused whole. L4 ONE LABEL:
    the wording is typed in label.py only (no other Python file of agentic_core, no app code line), the pages that draw
    a result draw it through AiLabel.tsx, and RecitationScoring.tsx draws no finding without the block."""
    from agentic_core import holds
    from agentic_core.auth import core as _ac
    from agentic_core.religious_domain import recitation_scoring as rs
    from agentic_core.religious_domain.recitation_scoring import calibration, fixtures, label, model, pipeline, scope

    #  L1 - the pipeline's result and the learner's view
    p, _wav, verse = _made_up()
    stand = fixtures.StandIn()
    out = pipeline.run(p, fixtures.take(p, counts={_madd_at(p): 1}), stand)
    assert label.carries(out), "L1: a result without the one label"
    b = out["ai_label"]
    assert b["label"] == label.LABEL == "AI-generated, not reviewed by a teacher/scholar"
    assert b["scope"] == {"version": scope.VERSION, "assessed": [r["label"] for r in scope.SCOPE["rules"]],
                          "not_assessed_said": scope.NOT_ASSESSED_SAID}, b["scope"]
    assert [(r["rule"], r["calibrated"]) for r in b["confidence"]["rules"]] == [(r, False) for r in scope.RULES]
    assert all(r["said"] == calibration.rule_said(r["rule"]) for r in b["confidence"]["rules"])
    assert [s["id"] for s in b["sources"]] == ["verified-text", model.ROW, calibration.REPORT], b["sources"]
    assert b["spot_check"] == label.SPOT_CHECK_SAID and "optional" in b["spot_check"]
    lv = pipeline.learner_view(out)
    assert label.carries(lv) and lv["ai_label"]["confidence"]["rules"] == [] and lv["findings"] == [], lv["ai_label"]
    _calibrated(monkeypatch)
    out2 = pipeline.run(p, fixtures.take(p, counts={_madd_at(p): 1}), stand)
    lv2 = pipeline.learner_view(out2)
    assert [r["rule"] for r in lv2["ai_label"]["confidence"]["rules"]] == ["madd_natural"], lv2["ai_label"]
    assert lv2["ai_label"]["confidence"]["rules"][0]["calibrated"] is True and lv2["ai_label"]["scope"]["assessed"] == [
        scope.RULES["madd_natural"]["label"]]
    monkeypatch.undo()

    #  L2 - the teacher's review is optional, a later spot-check, never a gate
    assert "optional" in pipeline.TEACHER_SAID and "not a gate" in pipeline.TEACHER_SAID
    assert "Do not rely on them" in pipeline.TEACHER_SAID and "W1953" not in pipeline.TEACHER_SAID
    assert out["teacher_said"] == pipeline.TEACHER_SAID and out["teacher_reviewed"] is False

    #  L3 - never a rank
    for k in RANKING:
        with pytest.raises(scope.OutOfScope):
            scope.refuse_a_rank({"rules": [{"rule": "madd_natural", "nested": {k: 1}}]})
    scope.refuse_a_rank(out)
    real_compose = pipeline.compose
    monkeypatch.setattr(pipeline, "compose", lambda rules, findings: {**real_compose(rules, findings), "rank": 1})
    with pytest.raises(scope.OutOfScope):
        pipeline.run(p, fixtures.take(p), stand)
    monkeypatch.setattr(pipeline, "compose", real_compose)
    with pytest.raises(scope.OutOfScope):
        scope.refuse_a_rank({**pipeline.child_view(out), "placed": {"position": 2}})

    #  L1 - through the routes: the scope answer and a scored take
    tag = uuid.uuid4().hex[:6]
    data = tmp_path / "g53-data"
    data.mkdir()
    monkeypatch.setenv("DATA_DIR", str(data))
    monkeypatch.setenv("WORKSTATION_DATA_DIR", str(data))
    monkeypatch.setenv("AUTH_ENABLED", "true")
    _cache_verse(monkeypatch, verse)
    who = f"g53-r-{tag}"
    monkeypatch.setattr(holds, "is_open", lambda hold, u: hold == rs.HOLD and isinstance(u, dict)
                        and u.get("username") == who)
    client.app.dependency_overrides[_ac.get_current_user] = lambda: {"username": who, "user_id": f"id-{who}",
                                                                      "role": "user"}
    try:
        sc = client.get(f"{S}/scope")
        assert sc.status_code == 200 and sc.json()["open"] is True and label.carries(sc.json()), sc.text[:300]
        wav = _made_up(counts={_madd_at(p): 1})[1]
        body = {"take_wav_base64": base64.b64encode(wav).decode("ascii")}
        monkeypatch.setattr(model, "load", lambda: (stand, "a made-up model, for this test only"))
        r = client.post(f"{S}/score/2/7", json=body)
        assert r.status_code == 200 and label.carries(r.json()), r.text[:300]
        #  CHANGED ON PURPOSE (2026-12-26, G167 review 2, FU-3495): a rule no report calibrates is shown to nobody and said
        #  as not assessed; with the rule calibrated (made up, this test only) the planted fault is shown
        assert r.json()["ai_label"]["label"] == label.LABEL and (r.json()["findings"], r.json()["rules"]) == ([], [])
        assert r.json()["assessed_said"] == pipeline.NOTHING_ASSESSED and r.json()["for_your_teacher"] is None
        with monkeypatch.context() as m:
            _calibrated(m)
            r = client.post(f"{S}/score/2/7", json=body)
        assert label.carries(r.json()) and [f["rule"] for f in r.json()["findings"]] == ["madd_natural"]
        scope.refuse_a_rank(r.json())
    finally:
        client.app.dependency_overrides.clear()

    #  L4 - one label: typed in label.py only; the pages draw it through AiLabel.tsx
    typed = sorted(x.relative_to(ROOT).as_posix() for x in (ROOT / "agentic_core").rglob("*.py")
                   if label.LABEL in x.read_text(encoding="utf-8", errors="replace"))
    assert typed == [RS + "label.py"], ("L4: the label typed outside label.py", typed)
    for x in sorted(APP.rglob("*.ts*")):
        if ".test." in x.name:
            continue
        assert label.LABEL not in _code(x.read_text(encoding="utf-8")), ("L4: the label typed in app code", x.name)
    for rel in ("components/qep/RecitationScoring.tsx", "components/qep/Competitions.tsx"):
        t = _src("apps/workstation-superapp/src/" + rel)
        assert "from './AiLabel'" in t and "<AiLabel block={aiLabelOf(" in t, ("L4: a surface without the label", rel)
    scorer = " ".join(_src("apps/workstation-superapp/src/components/qep/RecitationScoring.tsx").split())
    assert "{result && aiLabelOf(result) && ( <div data-testid=\"recitation-result\"" in scorer, (
        "L4: a finding drawn without its label")
    assert "{result && !aiLabelOf(result) && <AiLabel block={null} />}" in scorer
    vit = _src("apps/workstation-superapp/src/components/qep/RecitationScoring.test.tsx")
    assert "draws no finding when a result comes without its label (W1953)" in vit


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1953 (P6.16 clause 5) - THE CHILD'S FORM, IN A CHILD'S WORDS, BEHIND THE GUARDIAN'S SWITCH; NOTHING KEPT
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_w1953_the_childs_form_in_a_childs_words_behind_the_guardians_switch_keeps_nothing(client, monkeypatch, tmp_path):
    """C1 TOLD AT SIGN-UP: the consent names recitation scoring (AI-generated); the guardian's notice says it is built
    and, on this machine, not working yet (no model) or showing nothing (no rule calibrated), never "coming"; C2 THE
    CHILD'S WORDS, FAILING CLOSED: with no model the child is told so in a child's words, the label in a child's words
    with the block; with a model and no rule calibrated, likewise; with one rule calibrated a planted fault of that rule
    is a tip in a child's words naming the word by its number (no figure), and a fault of a rule not calibrated is never
    shown; C3 THE SWITCH: off, the very next recording is refused in the child's words and the form is never reached;
    another guardian cannot switch it; C4 NOTHING KEPT: whether keeping is on or off, no store holds the recording or a
    tip, and the guardian is told so."""
    from agentic_core.auth import child_accounts as ca
    from agentic_core.religious_domain import recitation_scoring as rs
    from agentic_core.religious_domain.recitation_scoring import fixtures, label, model, pipeline
    pw, N, hd, A = _family(client, monkeypatch, tmp_path)
    ch = _bearer(_g47_child_signs_in(client, hd["g1"], N["g1"], N["c1"]))
    p, wav_fault, verse = _made_up(counts={_madd_at(_made_up()[0]): 1})
    _cache_verse(monkeypatch, verse)

    #  C1 - the guardian is told at sign-up, the consent names it
    page = client.get(f"{H}/guardian", headers=hd["g1"]).json()
    kid = next(c for c in page["children"] if c["child"] == N["c1"])
    assert "Recitation scoring (AI-generated)" in kid["what_for"], kid["what_for"]
    notice = {n["feature"]: n for n in kid["notice"]}
    assert notice["recitation_scoring"]["now"] == pipeline.GUARDIAN_NOT_READY, notice["recitation_scoring"]
    #  G77 (FU-2937), ON PURPOSE: keeping is built; the notice says so (off by default, erased when switched off)
    assert "Coming" not in notice["recitation_scoring"]["now"] and notice["keep_recordings"]["now"] == ca.KEEP_BUILT
    told = ca.signup_text(A["c1"])
    assert "Recitation scoring" in told and pipeline.GUARDIAN_NOT_READY in told

    #  C2 - no model: told so in a child's words; the label in a child's words with the block
    home = client.get(f"{H}/home", headers=ch).json()
    f = home["learning"][0]
    assert (f["id"], f["on"], f["coming"], f["ready"], f["said"]) == (
        "recitation_scoring", True, False, False, pipeline.CHILD_NOT_READY), f
    from agentic_core.config import data_path
    roots = {tmp_path, pathlib.Path(data_path("g53-probe")).parent}

    def _all():
        return {f"{r_}/{k}": v for r_ in roots for k, v in _files(r_).items()}
    before = _all()
    r = client.post(f"{H}/recording?verse=2:7", headers=ch, content=wav_fault)
    assert r.status_code == 200, r.text[:300]
    a = r.json()
    assert (a["scored"], a["kept"], a["said"], a["label"]) == (False, False, pipeline.CHILD_NOT_READY, label.CHILD_LABEL)
    assert label.carries(a) and a["ai_label"]["child_label"] == label.CHILD_LABEL
    #     model installed, no rule calibrated
    stand = fixtures.StandIn()
    monkeypatch.setattr(model, "load", lambda: (stand, "a made-up model, for this test only"))
    a = client.post(f"{H}/recording?verse=2:7", headers=ch, content=wav_fault).json()
    assert (a["scored"], a["said"]) == (False, pipeline.CHILD_NOT_CALIBRATED), a
    notice = {n["feature"]: n for n in client.get(f"{H}/guardian", headers=hd["g1"]).json()["children"][0]["notice"]}
    assert notice["recitation_scoring"]["now"] == pipeline.GUARDIAN_NOT_CALIBRATED
    #     one rule calibrated: its fault is a tip in a child's words; nothing else is shown
    _calibrated(monkeypatch)
    home = client.get(f"{H}/home", headers=ch).json()
    assert (home["learning"][0]["ready"], home["learning"][0]["said"]) == (True, ""), home["learning"][0]
    a = client.post(f"{H}/recording?verse=2:7", headers=ch, content=wav_fault).json()
    assert (a["scored"], a["kept"], a["tips"]) == (True, False, [pipeline.CHILD_TIPS["madd"].format(word=1)]), a
    assert [r_["rule"] for r_ in a["ai_label"]["confidence"]["rules"]] == ["madd_natural"] and label.carries(a)
    assert not re.search(r"\d\.\d|confidence|percent|%", " ".join(a["tips"])), a["tips"]
    _calibrated(monkeypatch, rules=("ghunnah_shaddah",))        # the planted fault's rule no longer calibrated
    a = client.post(f"{H}/recording?verse=2:7", headers=ch, content=wav_fault).json()
    assert (a["scored"], a["tips"], a["said"]) == (True, [], pipeline.CHILD_NONE), a
    _calibrated(monkeypatch)
    a = client.post(f"{H}/recording?verse=99:abc", headers=ch, content=wav_fault).json()
    assert (a["scored"], a["said"]) == (False, rs.CHILD_VERSE_SAID), a
    a = client.post(f"{H}/recording?verse=2:7", headers=ch, content=b"RIFF-not-a-take").json()
    assert (a["scored"], a["said"]) == (False, rs.CHILD_TAKE_SAID), a

    #  C4 - G77 (FU-2937), ON PURPOSE: with keeping on the scored recording is kept (test_g77_ drives it); switched
    #  off, what was kept is erased and nothing more is kept, so at the end no store holds the recording or a tip
    for keep in (True, False):
        k = client.post(f"{H}/guardian/{N['c1']}/keep-recordings", headers=hd["g1"], json={"on": keep})
        assert k.status_code == 200 and k.json()["keep_recordings"]["on"] is keep
        a = client.post(f"{H}/recording?verse=2:7", headers=ch, content=wav_fault).json()
        assert a["kept"] is keep and a["kept_said"] == (ca.KEPT_CHILD if keep else pipeline.CHILD_KEPT_SAID), a
    after = _all()
    probe = wav_fault[44:108]
    for name, raw in after.items():
        assert probe not in raw and b"check how long you held" not in raw, ("C4: a recording or a tip kept", name)
    new = set(after) - set(before)
    assert not [n for n in new if n.endswith(".wav") or "recording" in n.lower() or "tip" in n.rsplit("/", 1)[-1]], new
    assert new <= {n for n in new if n.endswith((".json", ".jsonl", ".lock"))}, new

    #  C3 - the guardian's switch: off at once, the form never reached; another guardian cannot switch it
    off = f"{H}/guardian/{N['c1']}/feature/recitation_scoring"
    assert client.post(off, headers=hd["g2"], json={"on": False}).status_code == 403
    assert client.post(off, headers=ch, json={"on": False}).status_code == 403
    assert client.post(off, headers=hd["g1"], json={"on": False}).json()["features"]["recitation_scoring"]["on"] is False

    def _never(*_a, **_k):
        raise AssertionError("C3: the child's form was reached with the guardian's switch off")
    monkeypatch.setitem(ca.SEAMS, "recitation_scoring", _never)
    a = client.post(f"{H}/recording?verse=2:7", headers=ch, content=wav_fault).json()
    assert (a["scored"], a["kept"], a["said"]) == (False, False, ca.SWITCHED_OFF_CHILD), a
    assert client.get(f"{H}/home", headers=ch).json()["learning"][0]["said"] == ca.SWITCHED_OFF_CHILD
    monkeypatch.setitem(ca.SEAMS, "recitation_scoring", rs.child_score)
    assert client.post(off, headers=hd["g1"], json={"on": True}).json()["features"]["recitation_scoring"]["on"] is True
    assert client.post(f"{H}/recording?verse=2:7", headers=ch, content=wav_fault).json()["scored"] is True


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1953 (P6.16 clause 6, X2) - ADULT PRACTICE COMPETITIONS: LABELLED, CLOSED UNTIL OPENED, PRIZES JUDGED BY PEOPLE
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_w1953_adult_practice_competitions_are_labelled_closed_until_opened_and_prizes_judged_by_people(
        client, monkeypatch, tmp_path):
    """X1 THE ORGANISER'S CHOICE: an event may be a practice competition with a prize in the organiser's words; a
    practice flag that is not true or false, a prize out of its shape or carrying Arabic is refused and nothing kept;
    the event says prizes are judged by people and carries the one label; an event not chosen for practice carries no
    practice part. X2 CLOSED STAYS CLOSED: before the event opens (no real marking scheme read), an entrant's practice
    is refused before a byte of the take is read; a person not entered is answered as for an id that names nothing; a
    child's account is refused at the circle's gate. X3 OPEN: an entrant's own take is scored by the one scorer, behind
    recitation scoring's own hold, carries the one label, is shown to that entrant only, is never kept in the circle's
    store, never added to the judges' sums, and the entrants stay in the order they entered."""
    from agentic_core import holds as _holds
    from agentic_core.auth import core as _ac
    from agentic_core.religious_domain import passages as _passages
    from agentic_core.religious_domain import recitation_scoring as rs
    from agentic_core.religious_domain.circle_extras import competitions as _cm
    from agentic_core.religious_domain.recitation_scoring import fixtures, label, model
    tag = uuid.uuid4().hex[:8]
    ci, gate, N, Hh = _m44_circle(client, monkeypatch, tmp_path, tag)
    E, A, B, J, K, T = (N[x] for x in "EABJKT")
    p, wav, verse = _made_up(counts={_madd_at(_made_up()[0]): 1})
    _cache_verse(monkeypatch, verse)
    body = {"take_wav_base64": base64.b64encode(wav).decode("ascii")}
    crit = [{"name": "a made-up criterion of this test", "most": 10}]

    #  X1 - the organiser's choice, the prize, the label
    for bad in ({"practice_ai": "yes"}, {"practice_ai": 1}, {"prize": ""}, {"prize": "x" * 201}, {"prize": 7},
                {"prize": "made-up " + chr(0x0628) + chr(0x064E)}):
        r = client.post("/api/v1/qep/circle/events", json={"title": "x", "criteria": crit, "judges": [J], **bad},
                        headers=Hh[E])
        assert r.status_code == 422, (bad, r.text[:200])
    assert json.loads(ci._path().read_text(encoding="utf-8"))["events"] == [], "X1: a refused event was kept"
    r = client.post("/api/v1/qep/circle/events", json={"title": f"a made-up practice event {tag}", "criteria": crit,
                                                       "judges": [J, K], "practice_ai": True,
                                                       "prize": "a made-up book token"}, headers=Hh[E])
    assert r.status_code == 200, r.text[:300]
    ev = r.json()["event"]
    eid = ev["id"]
    assert (ev["prize"], ev["prizes_said"]) == ("a made-up book token", _cm.PRIZES_SAID) and "people" in _cm.PRIZES_SAID
    assert ev["practice_ai"]["on"] is True and ev["practice_ai"]["said"] == _cm.PRACTICE_SAID
    assert label.carries(ev["practice_ai"]) and r.json()["content_roles"]["prize"] == "educator_words"
    plain = client.post("/api/v1/qep/circle/events", json={"title": f"a made-up plain event {tag}", "criteria": crit,
                                                           "judges": [J]}, headers=Hh[E]).json()["event"]
    assert "practice_ai" not in plain and plain["prize"] is None

    #  X2 - closed stays closed: nothing read before the event opens
    read = []
    real_take = rs._take

    async def _watch(request):
        read.append(1)
        return await real_take(request)
    monkeypatch.setattr(rs, "_take", _watch)
    P = f"/api/v1/qep/circle/events/{eid}/practice/2/7"
    r = client.post(P, json=body, headers=Hh[A])
    assert r.status_code == 404, r.text[:200]                    # not entered (and cannot enter: closed)
    assert client.post(f"/api/v1/qep/circle/events/{eid}/entry", headers=Hh[A]).status_code == 409
    rows = dict(_passages.register_rows() or {})
    rows[_cm.SCHEME_ROW] = {**rows.get(_cm.SCHEME_ROW, {}), "status": "current", "read_on": ci._today(),
                            "permits": ["MADE UP FOR THIS TEST ONLY: judges' marks per criterion, added up"]}
    monkeypatch.setattr(_passages, "register_rows", lambda: rows)
    assert client.post(f"/api/v1/qep/circle/events/{eid}/open", headers=Hh[E]).status_code == 200
    for who in (A, B):
        assert client.post(f"/api/v1/qep/circle/events/{eid}/entry", headers=Hh[who]).status_code == 200
    stale = dict(rows)
    stale[_cm.SCHEME_ROW] = {**rows[_cm.SCHEME_ROW], "read_on": "2000-01-01"}
    monkeypatch.setattr(_passages, "register_rows", lambda: stale)
    r = client.post(P, json=body, headers=Hh[A])
    assert r.status_code == 409 and _cm.SCHEME_HELD in r.json()["detail"], r.text[:300]
    monkeypatch.setattr(_passages, "register_rows", lambda: rows)
    r = client.post(f"/api/v1/qep/circle/events/{plain['id']}/practice/2/7", json=body, headers=Hh[A])
    assert r.status_code == 404, r.text[:200]                    # not entered in the plain event
    #     G53 review 2: an open event its organiser did not choose for practice takes no practice from its own entrant
    assert client.post(f"/api/v1/qep/circle/events/{plain['id']}/open", headers=Hh[E]).status_code == 200
    assert client.post(f"/api/v1/qep/circle/events/{plain['id']}/entry", headers=Hh[A]).status_code == 200
    r = client.post(f"/api/v1/qep/circle/events/{plain['id']}/practice/2/7", json=body, headers=Hh[A])
    assert r.status_code == 409 and r.json()["detail"] == _cm.PRACTICE_NOT and read == [], r.text[:300]
    for who in (T, J):
        r = client.post(P, json=body, headers=Hh[who])
        unk = client.post("/api/v1/qep/circle/events/e-0000000000000000/practice/2/7", json=body, headers=Hh[who])
        assert (r.status_code, r.text) == (unk.status_code, unk.text), (who, r.text[:200])
    #     recitation scoring's own hold, asked after the event's (opened below for A only)
    inner = _holds.is_open
    scoring_for = set()
    monkeypatch.setattr(_holds, "is_open", lambda hid, u: (isinstance(u, dict) and u.get("username") in scoring_for)
                        if hid == rs.HOLD else inner(hid, u))
    r = client.post(P, json=body, headers=Hh[A])
    assert r.status_code == 423 and r.json()["detail"] == rs.HELD, r.text[:200]
    assert read == [], "X2: a take was read before every gate opened"
    #     a child's account: refused at the circle's gate, nothing read
    child = {"username": A, "user_id": f"{A}-id", "role": "user", "child": {"synthetic": True}, "review_mode": "child"}
    client.app.dependency_overrides[_ac.get_current_user] = lambda: child
    try:
        r = client.post(P, json=body)
        assert r.status_code in (403, 423) and read == [], r.text[:200]
    finally:
        client.app.dependency_overrides.clear()

    #  X3 - open: the entrant's own take, labelled, never kept, never summed, nobody re-ordered
    scoring_for.add(A)
    monkeypatch.setattr(model, "load", lambda: (fixtures.StandIn(), "a made-up model, for this test only"))
    store_before = ci._path().read_bytes()
    _calibrated(monkeypatch)           # CHANGED ON PURPOSE (G167 review 2, FU-3495): only a calibrated rule is shown
    r = client.post(P, json=body, headers=Hh[A])
    assert r.status_code == 200, r.text[:300]
    a = r.json()
    assert label.carries(a) and a["yours_only"] is True and a["prizes_said"] == _cm.PRIZES_SAID, a.keys()
    assert [f["rule"] for f in a["findings"]] == ["madd_natural"] and a["kept"] is False
    _m44_no_placing({k: v for k, v in a.items() if k not in ("ai_label",)}, "the practice answer")
    assert ci._path().read_bytes() == store_before, "X3: the practice was kept in the circle's store"
    assert read == [1]
    org = client.get("/api/v1/qep/circle/events", headers=Hh[E]).json()["events"]
    mine = next(e for e in org if e["id"] == eid)
    assert [x["account"] for x in mine["entrants"]] == [A, B] and all(x["sum_of_all"] == 0 for x in mine["entrants"])
    rest = json.dumps({k: v for k, v in mine.items() if k != "practice_ai"})
    assert "madd" not in rest and "finding" not in rest and "confidence" not in rest, rest[:300]
    r = client.post(P, json=body, headers=Hh[B])
    assert r.status_code == 423, "X3: recitation scoring's hold opened for an entrant it does not open for"


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1919 (P6.9 clause 2) - HISTORICAL SETTINGS AND THE VIRTUAL MOSQUE: THE SCENE MODULE, SOURCED, SCHOLAR-REVIEWED
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_w1919_settings_draw_through_the_scene_module_their_narrative_sourced_and_scholar_reviewed_failing_closed(
        client, monkeypatch, tmp_path):
    """V1 THE CATALOGUE: docs/IMMERSIVE_SETTINGS.json holds the virtual mosque's placeholder layout and no narrative
    at all (none is written by the platform or an AI), no Arabic and no historical setting yet; V2 FAILS CLOSED: a
    setting with no narrative, a paragraph whose source row is not current, or Arabic anywhere is withheld from a
    learner, and the Owner's submit refuses it; V3 THE GATE: only the exact form a scholar approved is served, an edit
    withholds it again, a review account sees the draft banded with its problems, another account no draft; the public
    is refused (423) and a child's account (403); the routes are exactly two, the id a CATALOGUE; V4 THE PAGE: the
    settings draw through the scene module (its flat view and text equivalent, the narrative read in order with each
    paragraph's source), close while a recording or a score is on the page, and never listen."""
    from agentic_core import holds as _holds
    from agentic_core import route_inventory as _ri
    from agentic_core.api import scholar_review as _sr
    from agentic_core.auth import core as _ac
    from agentic_core.religious_domain import composed_text as ct
    from agentic_core.religious_domain import passages as _passages
    from agentic_core.religious_domain.immersive import articulation as art, settings as st

    #  V1 - the catalogue
    doc = st.catalogue()
    assert [s["id"] for s in doc["settings"]] == ["virtual-mosque"] and set(doc["kinds"]) == set(st.KINDS)
    assert all(s["narrative"] == [] for s in doc["settings"]), "V1: a narrative was written into the tree"
    raw = _src("docs/IMMERSIVE_SETTINGS.json")
    assert not ct.VOICE_ARABIC_RE.search(unicodedata.normalize("NFKC", raw)) and "qibla" not in raw.lower()
    assert "no narrative" in st.DRAFTED_BY

    #  V2 - fails closed
    tree = doc["settings"][0]
    assert st.problems(tree) == [st.NO_NARRATIVE]
    rows = dict(_passages.register_rows() or {})
    made = {**tree, "kind": "historical", "narrative": [{"text": "A made-up paragraph for this test only.",
                                                        "source": "g53-made-up-row", "at": "made-up page 1"}]}
    assert st.problems(made, rows) == [st.NO_SOURCE]
    rows["g53-made-up-row"] = {"id": "g53-made-up-row", "status": "current", "permits": ["MADE UP FOR THIS TEST ONLY"]}
    assert st.problems(made, rows) == []
    arab = {**made, "narrative": [{**made["narrative"][0], "text": "made-up " + chr(0x0628) + chr(0x064E)}]}
    assert st.ARABIC in st.problems(arab, rows)
    assert st.problems({**made, "narrative": [{"text": "x", "source": "g53-made-up-row"}]}, rows) == [st.SHAPE]
    queued = st.submit_for_review()
    assert queued == [(st.review_key(tree), "refused: " + st.NO_NARRATIVE)], queued

    #  V3 - the gate, through the routes
    tag = uuid.uuid4().hex[:6]
    rev, plain = f"g53-rev-{tag}", f"g53-plain-{tag}"
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setattr(_holds, "is_open", lambda hid, u: isinstance(u, dict) and (
        (hid == "H16" and u.get("username") in (rev, plain)) or (hid == "H09" and u.get("username") == rev)))

    def as_(name, **extra):
        client.app.dependency_overrides[_ac.get_current_user] = lambda: {"username": name, "user_id": f"id-{name}",
                                                                          "role": "user", **extra}
    try:
        as_(rev)
        h = client.get(X).json()
        assert h["open"] is True and h["settings_open"] is True and h["scenes"] == ["articulation", "memory_palace"]
        a = client.get(f"{X}/settings").json()
        item = a["settings"][0]
        assert item["setting"] is None and item["withheld"] == st.WITHHELD_SAID and item["withheld_because"] == [
            st.NO_NARRATIVE], item
        assert item["draft"]["band"] == st.DRAFT_BAND and item["draft"]["problems"] == [st.NO_NARRATIVE]
        assert a["content_role"] == "platform" and a["content_roles"] == {"setting": "scholar_approved"}
        assert client.get(f"{X}/settings/virtual-mosque").json()["settings"][0]["setting_id"] == "virtual-mosque"
        r = client.get(f"{X}/settings/no-such-setting")
        assert r.status_code == 404 and r.json()["detail"] == st.NO_SETTING
        as_(plain)
        assert "draft" not in client.get(f"{X}/settings").json()["settings"][0]
        for who, extra, code in ((f"g53-public-{tag}", {}, 423), (rev, {"child": {"synthetic": True}}, 403)):
            as_(who, **extra)
            r = client.get(f"{X}/settings")
            assert r.status_code == code and art.HELD_SAID in r.json()["detail"], (who, r.text[:200])
        #     an approved form is served byte for byte; an edit withholds it again
        sourced = {"about": "made up for this test only", "version": 1, "kinds": doc["kinds"], "settings": [made]}
        f = tmp_path / "g53_settings.json"
        f.write_text(json.dumps(sourced), encoding="utf-8")
        monkeypatch.setattr(st, "SETTINGS_FILE", f)
        monkeypatch.setattr(_passages, "register_rows", lambda: rows)
        approved_body = st.review_body(made)
        #  the gate as a made-up approval of the first form only: it answers that key approved, with the approved text,
        #  whatever form is asked (so the page's own check of the exact form is what withholds an edit)
        monkeypatch.setattr(_sr, "published_body", lambda key, body: (
            (approved_body, _sr.APPROVED, "approved by a made-up scholar on a made-up day") if
            key == st.review_key(made) else (None, "pending", "not approved")))
        as_(plain)
        got = client.get(f"{X}/settings").json()["settings"][0]
        assert got["setting"] == json.loads(approved_body) and got["approved"].startswith("approved by"), got
        edited = {**made, "summary": made["summary"] + " (edited)"}
        f.write_text(json.dumps({**sourced, "settings": [edited]}), encoding="utf-8")
        got = client.get(f"{X}/settings").json()["settings"][0]
        assert got["setting"] is None and got["withheld"] == st.WITHHELD_SAID, got
        rows.pop("g53-made-up-row")
        f.write_text(json.dumps(sourced), encoding="utf-8")
        got = client.get(f"{X}/settings").json()["settings"][0]
        assert got["setting"] is None and got["withheld_because"] == [st.NO_SOURCE], ("V2: a lapsed source served", got)
    finally:
        client.app.dependency_overrides.clear()
    Y = f"{X}/settings"
    mine = sorted((sorted(x.methods)[0], x.path) for x in client.app.routes if getattr(x, "path", "").startswith(Y))
    assert mine == [("GET", Y), ("GET", f"{Y}/{{setting_id}}")], mine
    census = {(r["method"], r["path"]): (r["class"], r["kind"]) for r in _ri.id_census(client.app)
              if r["path"].startswith(Y)}
    assert census == {("GET", f"{Y}/{{setting_id}}"): (_ri.CATALOGUE, "setting_id")}, census

    #  V4 - the page
    page = _src("apps/workstation-superapp/src/components/immersive/HistoricalSettings.tsx")
    assert "<Scene scene={sceneOf(item.setting, label, null)} />" in page and "useListening()" in page
    assert re.search(r"if \(listening\) return <p data-testid=\"settings-closed\"", page)
    sensing = re.compile(r"getUserMedia|mediaDevices|MediaRecorder|SpeechRecognition|AudioContext|DeviceMotion", re.I)
    for name in ("HistoricalSettings.tsx", "Scene.tsx", "SceneTextEquivalent.tsx"):
        assert not sensing.search(_src(f"apps/workstation-superapp/src/components/immersive/{name}")), name
    te = _src("apps/workstation-superapp/src/components/immersive/SceneTextEquivalent.tsx")
    assert 'data-testid="scene-narrative-source"' in te and "Source: {n.source}, {n.at}" in te
    assert _src("apps/workstation-superapp/src/components/QEPStudio.tsx").count("<HistoricalSettings />") == 1
    py = _src("agentic_core/religious_domain/immersive/settings.py")
    for word in ("recitation_scoring", "_load_hifz", "UploadFile", "audio", "speech", "gateway"):
        assert word not in py, ("V4: the settings reach", word)


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  G53 - THE ROUND'S RECORDS
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_g53_holds_rows_files_and_records_say_what_was_built_and_what_stays_held():
    """R1 the holds: H21 and H16 widened, still built, gates, unreleased, ON for review accounts only; R2 the round's
    files: no Arabic, no bidi or zero-width character, no typed register row id in its Python, no switch set; the new
    Python reaches no network module or model gateway; R3 the rows: FU-2836 closed by W1953, FU-2829 open for X17 with
    clause 2 noted, FU-2880 closed; P6.16 and P6.9 say what G53 built and what waits (dated)."""
    from agentic_core.religious_domain.composed_text import VOICE_ARABIC_RE
    reg = {r["id"]: r for r in json.loads(_src("docs/HOLDS_REGISTER.json"))["holds"]}
    for hid, word in (("H21", "W1953"), ("H16", "W1919")):
        h = reg[hid]
        assert word in h["built_by"] and (h["built"], h["how"], h["released_on"], h["opens_for_review_accounts"]) == (
            True, "gate", None, True), h
    assert "spot-check" in reg["H21"]["review_note"] and "prizes judged by people" in reg["H21"]["review_note"]
    assert "settings.py" in reg["H16"]["site"]["asked_by"] and "practice" in reg["H21"]["site"]["asked_by"]
    for rel in NEW + [RS + "pipeline.py", RS + "__init__.py", RS + "scope.py",
                      "agentic_core/religious_domain/circle_extras/competitions.py"]:
        t = _src(rel)
        assert not VOICE_ARABIC_RE.search(unicodedata.normalize("NFKC", t)), ("R2: Arabic typed", rel)
        assert not any(unicodedata.category(ch) == "Cf" for ch in t), ("R2: an invisible character", rel)
        assert not re.search(r"(" + "|".join(FIVE) + r")\w*\W{0,4}[=:]\s*[\"']?(1|true|True|yes|on)\b", t), rel
    for rel in (RS + "label.py", "agentic_core/religious_domain/immersive/settings.py"):
        t = _src(rel)
        assert not re.search(r"FU-\d+", t), ("R2: a typed row id", rel)
        mods = set()
        for node in ast.walk(ast.parse(t)):
            if isinstance(node, ast.Import):
                mods |= {a.name for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                mods.add(node.module or "")
        assert not [m for m in mods if m.split(".")[0] in ("httpx", "requests", "urllib", "socket", "aiohttp",
                                                           "subprocess") or m.startswith("agentic_core.ai")], (rel, mods)
    fu = {r["id"]: r for r in json.loads(_src("docs/FOLLOWUPS.json"))["items"]}
    assert fu["FU-2836"]["status"] == "done" and "W1953" in json.dumps(fu["FU-2836"].get("closed_by"))
    assert fu["FU-2829"]["status"] == "open" and "G53" in fu["FU-2829"]["note"] and "X17" in fu["FU-2829"]["note"]
    assert fu["FU-2880"]["status"] == "done"
    plan = _src("docs/FABLE_DELIVERY_PROMPT.md")
    p616 = plan.split("\n P6.16 RECITATION SCORING", 1)[1].split("\n P6.17 ", 1)[0]
    p69 = plan.split("\n P6.9 IMMERSIVE LEARNING", 1)[1].split("\n P6.10 ", 1)[0]
    assert "G53 (merged round" in p616 and "2026-12-19" in p616 and "FU-2163" in p616 and "FU-2173" in p616
    assert "G53 (merged round" in p69 and "X17" in p69
    for rel, cases in (("components/qep/AiLabel.test.tsx", ("draws the label, its scope, confidence and sources",
                                                           "says before the hand-over")),
                       ("components/immersive/HistoricalSettings.test.tsx", ("draws an approved setting",
                                                                             "says why a setting is withheld")),
                       ("components/qep/Competitions.test.tsx", ("X2: a practice competition draws its label",))):
        t = _src("apps/workstation-superapp/src/" + rel)
        assert all(c in t for c in cases), rel


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  REVIEW 1 (G53, security) - the child's form says an unreadable take in a child's words; the scope draws under its label
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_g53_review1_a_childs_take_shorter_than_the_verse_is_said_in_a_childs_words_and_the_scope_needs_its_label(
        client, monkeypatch, tmp_path):
    """R1 A take long enough to read (at least half a second) but shorter than the verse's sounds was a server error
    (500, and a failure record) on a child's request; it is now said in a child's words, nothing scored or kept, the
    label in a child's words with the block, as the adult's route answers 422. R2 The scoring panel draws the scope
    answer only under its label: a scope answer without the block draws the refusal in place of the scope."""
    import numpy as np
    from fastapi.testclient import TestClient
    from agentic_core.religious_domain import recitation_scoring as rs
    from agentic_core.religious_domain.recitation_scoring import audio, fixtures, label, model
    pw, N, hd, A = _family(client, monkeypatch, tmp_path)
    ch = _bearer(_g47_child_signs_in(client, hd["g1"], N["g1"], N["c1"]))
    p, _wav, verse = _made_up()
    _cache_verse(monkeypatch, " ".join([verse] * 3))            # a made-up verse with more sounds than 50 frames
    monkeypatch.setattr(model, "load", lambda: (fixtures.StandIn(), "a made-up model, for this test only"))
    _calibrated(monkeypatch)
    short = audio.to_wav(np.random.default_rng(1).normal(0, 0.3, int(audio.RATE * audio.MIN_SECONDS)))
    c2 = TestClient(client.app, raise_server_exceptions=False)
    r = c2.post(f"{H}/recording?verse=2:7", headers=ch, content=short)
    assert r.status_code == 200, ("R1: a child's short take is a server error", r.status_code, r.text[:200])
    a = r.json()
    assert (a["scored"], a["kept"], a["said"], a["label"]) == (False, False, rs.CHILD_TAKE_SAID, label.CHILD_LABEL), a
    assert label.carries(a) and a["ai_label"]["child_label"] == label.CHILD_LABEL

    #  R2 - the page: the scope only under its label
    t = " ".join(_src("apps/workstation-superapp/src/components/qep/RecitationScoring.tsx").split())
    assert "{hold.scope && aiLabelOf(hold) && (" in t and "{hold.scope && !aiLabelOf(hold) && <AiLabel block={null} />}" in t
    assert "draws no scope when the scope answer comes without its label (review 1, G53)" in _src(
        "apps/workstation-superapp/src/components/qep/RecitationScoring.test.tsx")


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  FU-2908 (G53's landing, the Owner's ruling of 20 Dec "build them now") - THE VETTING RECORD IS THE GATE
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_fu2908_a_teacher_reaches_a_childs_account_only_on_a_standing_vetted_link(monkeypatch, tmp_path):
    """V1 the one reader of the link (teacher_vetting.reach_problem): an adult learner as before; a child's account only
    on a link naming both (name AND id) whose teacher's vetting stands and whose guardian's consent stands; V2 every place
    a teacher reaches one learner asks it - the roster and the progress view (circle.view, coursework, word notes and
    attestations), an assignment, feedback on a share, an event's mark - and an unlinked child is answered as not found
    (the same answer as a name that is in no circle); V3 an unlink takes effect at once."""
    from agentic_core.auth import child_accounts as ca
    from agentic_core.auth import core
    from agentic_core.auth import teacher_vetting as tv
    from agentic_core.religious_domain import circle as ci
    from agentic_core.religious_domain.circle_extras import competitions as comp
    from agentic_core.religious_domain.circle_extras import coursework as cw
    from agentic_core.religious_domain.circle_extras import pinned as pn
    T = {"username": "fu2908-t", "user_id": "u-t", "role": "user"}
    A = {"username": "fu2908-a", "user_id": "u-a", "role": "user"}
    C = {"username": "fu2908-c", "user_id": "u-c", "role": "user", "child": {"guardian": "u-g"}}
    users = {u["username"]: u for u in (T, A, C)}
    monkeypatch.setattr(core, "_load_users_strict", lambda: users)
    monkeypatch.setattr(ca, "withdrawn", lambda cid: False)
    monkeypatch.setattr(tv, "_path", lambda: tmp_path / "vet.json")
    monkeypatch.setattr(ci, "_path", lambda: tmp_path / "circle.json")
    monkeypatch.setattr(ci, "_not_withdrawn", lambda name: True)
    today = ci._today()
    d = ci._empty()
    d["educators"].append({"account": T["username"], "account_id": T["user_id"], "named_on": today})
    d["circles"].append({"id": "c1", "educator": T["username"], "educator_id": T["user_id"], "made_on": today,
                         "learners": [{"account": u["username"], "account_id": u["user_id"], "added_on": today}
                                      for u in (A, C)]})
    for u in (A, C):
        d["assignments"].append({"id": f"a-{u['user_id']}", "circle": "c1", "learner": u["username"],
                                 "learner_id": u["user_id"], "passage": "1:1", "instruction": None,
                                 "assigned_on": today, "opened_on": None, "done_on": None})
        d["shares"].append({"id": f"s-{u['user_id']}", "circle": "c1", "learner": u["username"],
                            "learner_id": u["user_id"], "with": T["username"], "with_id": T["user_id"],
                            "what": "note", "shared_on": today})
        d["lesson_assignments"].append({"id": f"la-{u['user_id']}", "circle": "c1", "learner": u["username"],
                                        "learner_id": u["user_id"], "educator": T["username"],
                                        "educator_id": T["user_id"], "lesson": "l1", "quiz": False,
                                        "instruction": None, "assigned_on": today, "done_on": None})
    d["events"].append({"id": "e1", "circle": "c1", "organiser": A["username"], "organiser_id": A["user_id"],
                        "title": "t", "criteria": [{"name": "x", "most": 5}], "judges": [
                            {"account": T["username"], "account_id": T["user_id"]}], "made_on": today,
                        "opened_on": today, "scheme": None, "marks": [], "practice_ai": False, "prize": None,
                        "entrants": [{"account": C["username"], "account_id": C["user_id"]}]})
    (tmp_path / "circle.json").write_text(json.dumps(d), encoding="utf-8")

    #  V1 - the reader
    assert tv.reach_problem(T, A["username"]) is None
    assert tv.reach_problem(T, C["username"]) == tv.NOT_LINKED                       # no vetting, no link
    vet = {"account": T["username"], "account_id": T["user_id"], "type": "made up", "on": today, "reference": "r",
           "recorded_on": today, "recorded_by": tv.COMMAND}
    lk = {"child": C["username"], "child_id": C["user_id"], "teacher": T["username"], "teacher_id": T["user_id"],
          "vetting_on": today, "vetting_recorded_on": today, "linked_on": today, "linked_by": tv.COMMAND}
    (tmp_path / "vet.json").write_text(json.dumps({"vetting": [vet], "links": []}), encoding="utf-8")
    assert tv.reach_problem(T, C["username"]) == tv.NOT_LINKED                       # vetted, not linked
    (tmp_path / "vet.json").write_text(json.dumps({"vetting": [], "links": [lk]}), encoding="utf-8")
    assert tv.reach_problem(T, C["username"]) == tv.NOT_LINKED                       # linked, vetting gone
    (tmp_path / "vet.json").write_text(json.dumps({"vetting": [vet], "links": [{**lk, "teacher_id": "u-x"}]}),
                                       encoding="utf-8")
    assert tv.reach_problem(T, C["username"]) == tv.NOT_LINKED                       # a link by name only
    (tmp_path / "vet.json").write_text(json.dumps({"vetting": [vet], "links": [lk]}), encoding="utf-8")
    assert tv.reach_problem(T, C["username"]) is None
    assert tv.reach_problem(T, C["username"], "u-other") == tv.NOT_LINKED            # another id under the name
    monkeypatch.setattr(ca, "withdrawn", lambda cid: True)
    assert tv.reach_problem(T, C["username"]) == tv.NOT_LINKED                       # the guardian's consent ended
    monkeypatch.setattr(ca, "withdrawn", lambda cid: False)
    (tmp_path / "vet.json").write_text("{not whole", encoding="utf-8")
    assert tv.reach_problem(T, C["username"]) == tv.NOT_LINKED                       # a store not read whole
    assert tv.reach_problem(T, A["username"]) is None
    (tmp_path / "vet.json").write_text(json.dumps({"vetting": [vet], "links": []}), encoding="utf-8")

    #  V2 - every place a teacher reaches one learner, unlinked: as not found
    def unlinked():
        v = ci.view(T, "c1")
        assert [x["account"] for x in v["circle"]["learners"]] == [A["username"]]
        assert C["username"] not in json.dumps(v)
        w = cw.view(T, "c1")
        assert C["username"] not in json.dumps(w) and A["username"] in json.dumps(w)
        assert C["username"] not in json.dumps(pn.view(T, "c1"))
        assert ci.learner_circle(ci._read(), T, C["username"]) is None
        assert ci.learner_circle(ci._read(), T, A["username"])["id"] == "c1"
        with pytest.raises(ci.Refusal) as r:
            ci.assign(T, C["username"], "1:1", None)
        assert (r.value.status, r.value.detail) == (404, ci.NOT_FOUND)
        with pytest.raises(ci.Refusal) as r:
            cw.write_feedback(T, f"s-{C['user_id']}", "well done")
        assert (r.value.status, r.value.detail) == (404, cw.NO_SUCH_SHARE)
        with pytest.raises(ci.Refusal) as r:
            pn._learner_of_the_circle(T, C["username"], "c1")
        assert (r.value.status, r.value.detail) == (404, ci.NOT_FOUND)
        monkeypatch.setattr(comp, "_still_read", lambda: None)
        with pytest.raises(ci.Refusal) as r:
            comp.enter_mark(T, "e1", C["username"], "x", 3)
        assert (r.value.status, r.value.detail) == (404, ci.NOT_FOUND)
        assert not ci._read()["feedback"] and not ci._read()["events"][0]["marks"]
    unlinked()

    #  linked: the roster and the views show the child (children's other rules are unchanged: _a_learner_now still
    #  refuses a child's account, so no assignment is ever made to one)
    (tmp_path / "vet.json").write_text(json.dumps({"vetting": [vet], "links": [lk]}), encoding="utf-8")
    v = ci.view(T, "c1")
    assert sorted(x["account"] for x in v["circle"]["learners"]) == sorted([A["username"], C["username"]])
    assert ci.learner_circle(ci._read(), T, C["username"])["id"] == "c1"
    with pytest.raises(ci.Refusal) as r:
        ci.assign(T, C["username"], "1:1", None)
    assert r.value.detail == ci.NO_SUCH_ACCOUNT

    #  V3 - an unlink takes effect at once (the Owner's command; nothing cached)
    assert tv.unlink(C["username"], T["username"]) == 1
    unlinked()

    #  the gate's readers are named in the code
    for rel in ("agentic_core/religious_domain/circle.py", "agentic_core/religious_domain/circle_extras/coursework.py",
                "agentic_core/religious_domain/circle_extras/pinned.py",
                "agentic_core/religious_domain/circle_extras/competitions.py"):
        assert "FU-2908" in _src(rel), rel
