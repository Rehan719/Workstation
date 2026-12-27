"""G158 - THE NINE ITEMS SAID TO WAIT ON SOMETHING OUTSIDE (P6.4, P6.6-P6.9, P6.16-P6.18, P9.12): what of them was ours to
build, built and held. Every account, scholar, text, sound and source row here is made up; the Arabic is letters built
with chr(), never a verse; no model is asked, nothing connects outward, and no switch or hold is changed."""
from __future__ import annotations

import datetime as dt
import hashlib
import importlib.util
import json
import pathlib
import re
import struct
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_g52_live_teaching import _got, _session, _teaching_world  # noqa: E402
from test_mvp_spine import _shown_hash2154, client  # noqa: E402,F401 - the suite's one client

APP = ROOT / "apps" / "workstation-superapp"
TODAY = dt.date.today().isoformat()


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _script(name):
    spec = importlib.util.spec_from_file_location(f"g158_{name}", ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ── P6.4 clause 4, P6.6 clauses 3-6: where a person enters the fixed texts ───────────────────────────────────────────
SOURCE = "hifz-method-primary-text"


def _rec(st, kind, i="t1", version=1, **over):
    own = {"tip": {"text": "made-up tip for this test"}, "guidance-text": {"topic": "made-up topic", "text": "made-up guidance"},
           "reflection-prompt": {"theme": "character", "text": "made-up prompt"},
           "fitrah-aspect": {"scholar_id": "s158", "text": "made-up aspect"},
           "ayat-topic": {"scholar_id": "s158", "topic": "made-up topic", "references": ["1:1:1-2"]}}[kind]
    r = {"id": i, "version": version, "source": SOURCE, "where": "made-up place 1", "entered_on": TODAY,
         "owner_signed_on": TODAY, **own}
    r["sha256"] = st.digest(kind, r)
    return {**r, **over}


def _texts(monkeypatch, tmp_path, st, records, current=True):
    from agentic_core.api import scholar_review as sr
    from agentic_core.religious_domain import passages
    f = tmp_path / "texts.json"
    f.write_text(json.dumps({"version": 1, "records": {k: records.get(k, []) for k in st.KINDS}}), encoding="utf-8")
    monkeypatch.setattr(st, "TEXTS_FILE", f)
    row = {"id": SOURCE, "status": "current" if current else "named_not_read", "page": "https://made-up.invalid/x",
           "read_on": TODAY, "permits": ["made up"]}
    monkeypatch.setattr(passages, "register_rows", lambda: {SOURCE: row, "made-up-other": {**row, "id": "made-up-other"}})
    monkeypatch.setattr(sr, "_review_path", lambda: tmp_path / "review.json")
    monkeypatch.setattr(sr, "_roster_path", lambda: tmp_path / "roster.json")
    return sr


def test_g158_texts_the_tree_holds_none_and_each_feature_says_so():
    """T1 docs/SCHOLAR_TEXTS.json holds no record of any kind; each feature that reads it is empty and says so in its own
    words; the command says nothing is entered and queues nothing."""
    from agentic_core.religious_domain import scholar_texts as st
    from agentic_core.religious_domain.memorisation_extras import tips
    from agentic_core.religious_domain.reflection import fitrah, prompts
    from agentic_core.religious_domain.worship import duas, guidance
    assert _load("docs/SCHOLAR_TEXTS.json")["records"] == {k: [] for k in st.KINDS}
    assert st.standing() == [] and [st.entered(k) for k in st.KINDS] == [()] * len(st.KINDS)
    assert [st.main([a]) for a in ("check", "digest", "submit", "approve")] == [0, 0, 0, 2]
    t = tips.tips_answer(review_view=True)
    assert (t["tips"], t["drafts"], t["entered"], t["said"]) == ([], [], 0, tips.SOURCE_NOT_READ)
    assert prompts.answer(True)["said"] == prompts.NONE_ENTERED and fitrah.answer(None, True)["said"] == fitrah.EMPTY_LIST
    assert guidance.answer(True)["said"] == guidance.NONE_ENTERED and duas.answer(True)["said"] == duas.NO_TOPICS


def test_g158_texts_a_record_reaches_a_learner_only_whole_signed_and_approved_word_for_word(monkeypatch, tmp_path, capsys):
    """T2 WHAT IS WRONG WITH A RECORD keeps it out: no current source, a tip from another source, a digest not its text's,
    Arabic script, a scholar not on the roster, a field unknown or missing, one id twice. T3 THE SIGN-OFFS: the Owner's
    command queues only a record the Owner signed, and approves nothing; until a scholar on the roster approves the exact
    text it is a draft for a review account and nothing for a learner; approved, it shows with the scholar's name and
    the date; one letter changed (its digest entered again) withholds it. T4 the same door for the other four lists."""
    from agentic_core.religious_domain import scholar_texts as st
    from agentic_core.religious_domain.memorisation_extras import tips
    from agentic_core.religious_domain.reflection import fitrah, prompts
    from agentic_core.religious_domain.worship import duas, guidance
    arabic = chr(0x628) + chr(0x62A)
    sr = _texts(monkeypatch, tmp_path, st, {})
    tip = _rec(st, "tip")
    wrong = {st.NO_SOURCE: _rec(st, "tip", source="nowhere"), st.NOT_THE_METHOD: _rec(st, "tip", source="made-up-other"),
             st.DIGEST: {**tip, "text": tip["text"] + "."}, st.SHAPE: {**tip, "by_a_model": True}}
    held = _rec(st, "tip", where=arabic)
    wrong[st.ARABIC] = held
    for why, rec in wrong.items():
        assert why in st.problems("tip", rec), why
        _texts(monkeypatch, tmp_path, st, {"tip": [rec]})
        assert st.entered("tip") == () and st.main(["check"]) == 1 and st.main(["submit"]) == 1, why
        assert tips.tips_answer(True)["entered"] == 0 and not (tmp_path / "review.json").exists(), why
    assert st.problems("fitrah-aspect", _rec(st, "fitrah-aspect")) == [st.NO_SCHOLAR]
    assert st.problems("reflection-prompt", _rec(st, "reflection-prompt", theme="made-up")) == [st.SHAPE]
    assert st.problems("ayat-topic", _rec(st, "ayat-topic", references=["1:1"])) == [st.SHAPE]
    _texts(monkeypatch, tmp_path, st, {"tip": [tip, tip]})
    assert st.entered("tip") == () and all(st.TWICE in w for *_x, w in st.standing())
    _texts(monkeypatch, tmp_path, st, {"tip": [tip]}, current=False)
    assert st.entered("tip") == () and tips.tips_answer(True)["said"] == tips.SOURCE_NOT_READ

    #  T3
    _texts(monkeypatch, tmp_path, st, {"tip": [{**tip, "owner_signed_on": None}]})
    assert st.main(["submit"]) == 1 and st.UNSIGNED in capsys.readouterr().out and not (tmp_path / "review.json").exists()
    _texts(monkeypatch, tmp_path, st, {"tip": [tip]})
    assert st.main(["submit"]) == 0
    key = "tip:t1:v1"
    q = json.loads((tmp_path / "review.json").read_text(encoding="utf-8"))
    assert list(q) == [key] and (q[key]["state"], q[key]["body"]) == (sr.IN_REVIEW, tip["text"])
    assert tips.tips_answer(False)["tips"] == [] and "drafts" not in tips.tips_answer(False)
    assert [d["band"] for d in tips.tips_answer(True)["drafts"]] == [tips.DRAFT_BAND]
    assert sr.decide(key, "s158", True, seen_hash=_shown_hash2154(key))["ok"] is False         # an empty roster decides nothing
    sr.add_scholar("s158", "Made-up Scholar G158", "made up", "the Owner")
    assert sr.decide(key, "s158", True, seen_hash=_shown_hash2154(key))["ok"] is True
    shown = tips.tips_answer(False)["tips"]
    assert [t["text"] for t in shown] == [tip["text"]] and "Made-up Scholar G158" in shown[0]["approved"]
    assert re.search(r"\d{4}-\d\d-\d\d", shown[0]["approved"]), shown
    #  review 1: the approval covers where the text is from too, and a record's labels
    _texts(monkeypatch, tmp_path, st, {"tip": [{**tip, "where": "another made-up place"}]})
    assert tips.tips_answer(False)["tips"] == [] and [w for *_x, w in st.standing()] == [[st.RELABELLED]]
    changed = {**tip, "text": tip["text"] + " Changed."}
    changed["sha256"] = st.digest("tip", changed)
    _texts(monkeypatch, tmp_path, st, {"tip": [changed]})
    assert st.problems("tip", changed) == [] and tips.tips_answer(False)["tips"] == []

    #  T4
    recs = {k: [_rec(st, k)] for k in st.KINDS if k != "tip"}
    _texts(monkeypatch, tmp_path, st, recs)
    assert st.main(["submit"]) == 0
    reads = {"reflection-prompt": lambda: prompts.answer(False)["prompts"], "fitrah-aspect": lambda: fitrah.answer(None, False)["aspects"],
             "ayat-topic": lambda: duas.answer(False)["topics"], "guidance-text": lambda: guidance.answer(False)["topics"]}
    for kind, read in reads.items():
        assert read() == [], kind
        k = f"{kind}:t1:v1"
        assert sr.decide(k, "s158", True, seen_hash=_shown_hash2154(k))["ok"] is True, kind
        assert len(read()) == 1, kind
    sr.add_scholar("s159", "Another Made-up Scholar", "made up", "the Owner")
    for kind, over in (("fitrah-aspect", {"scholar_id": "s159"}), ("ayat-topic", {"scholar_id": "s159"}),
                       ("reflection-prompt", {"theme": next(t for t in prompts.THEMES if t != "character")}),
                       ("guidance-text", {"topic": "another topic"})):            # review 1: relabelled is not approved
        _texts(monkeypatch, tmp_path, st, {kind: [{**recs[kind][0], **over}]})
        assert reads[kind]() == [], kind
    _texts(monkeypatch, tmp_path, st, recs)
    assert fitrah.answer(None, False)["aspects"][0]["scholar"] == "Made-up Scholar G158"      # the name from the roster
    assert "Made-up Scholar" not in (tmp_path / "texts.json").read_text(encoding="utf-8")


# ── P6.6 clause 5: the published figures beside ours ────────────────────────────────────────────────────────────────
def test_g158_prayer_figures_a_reading_beside_ours_changes_no_number_and_each_method_names_its_bodys_row():
    """P1 every method names one row of the register, its own; the one body's page a person read is current, the four not
    read say so and what they wait for. P2 the readings are shown beside ours with whose page they were on, and say same
    or different: Canada's 13 differs, and no number of METHODS is changed. P3 the times are calculated
    from METHODS alone."""
    from agentic_core.religious_domain.worship import prayer_times as pt
    assert {k: (m["fajr_angle"], m["isha_angle"], m["isha_minutes"]) for k, m in pt.METHODS.items()} == {
        "mwl": (18.0, 17.0, None), "isna": (15.0, 15.0, None), "egypt": (19.5, 17.5, None),
        "makkah": (18.5, None, 90), "karachi": (18.0, 18.0, None)}
    rows = {r["id"]: r for r in _load("docs/SOURCES.json")["rows"]}
    got = {m["method_id"]: m["published"] for m in pt.about()["methods"]}
    assert set(got) == set(pt.METHODS) and len({p["row"] for p in got.values()}) == len(got)
    for k, p in got.items():
        r = rows[p["row"]]
        assert "agentic_core/religious_domain/worship/prayer_times.py" in r["used_by"], k
        assert (r["status"] == "current") is p["own_page_read"] is (k == "isna"), k
        if k != "isna":
            assert p["said"] == pt.NOT_READ_THERE and r["not_read"] and not r.get("page"), k
        assert all(x["read_on"] and x["read_by"] and rows[x["source_row"]]["page"] and "not named" not in x["whose"] and x["said"] == (pt.SAME if x["same_as_ours"] else pt.DIFFERENT)
                   for x in p["read"]), k
    differ = [(k, x["applies"]) for k, p in got.items() for x in p["read"] if not x["same_as_ours"]]
    assert differ == [("isna", "Canada, all year")], differ
    assert "PUBLISHED" not in (ROOT / "agentic_core/religious_domain/worship/prayer_times.py").read_text(
        encoding="utf-8").split("def calculate(")[1].split("def clock(")[0]


# ── P6.7: a ruling asked in another language ────────────────────────────────────────────────────────────────────────
OTHER_LANGUAGES = ["Est-ce que je peux prier avec du vernis ?", "\u00bfPuedo rezar sin hacer la abluci\u00f3n?",
                   "Oje \u00e7\u0131karmadan namaz k\u0131labilir miyim?", "Bolehkah saya solat dengan cat kuku",
                   "Darf ich mit Nagellack beten?", "Puis-je je\u00fbner si je suis malade",
                   #  review 1: short ones, ones whose small words are English words too, and a mixed one
                   "On peut prier en chaussures?", "Puedo rezar sentado?", "\u00bfEs pecado bailar?", "Ist Musik verboten?",
                   "Was passiert, wenn man so in der Moschee betet?", "Come si prega in viaggio?", "Est-ce permis?",
                   "Kann man im Auto beten", "Hello brothers, please: est-ce que je peux prier avec du vernis ?"]
PLAIN_ENGLISH = ["Where is Sunday's halaqa held?", "Anyone free Sunday afternoon?", "Which surah comes after Baqarah?",
                 "Tajweed lesson Sunday?", "Assalamu alaikum brothers and sisters, where is Friday iftar?",
                 "Favourite reciters for Juz Amma revision?", "Merci pour la halaqa de vendredi"]


def test_g158_a_question_in_another_language_waits_for_a_person_and_is_never_called_a_ruling(client, monkeypatch, tmp_path):
    """L1 a question in Latin letters that is not English, which the word lists cannot read, waits; ordinary English
    questions, and a remark in another language that asks nothing, do not. L2 through the route: it is kept, its author
    is told why and where a ruling is asked, and it is given to a named moderator; an ordinary question is posted."""
    from agentic_core.religious_domain.community import boards as bo
    from test_g51_community import C, _post, _world
    assert [bo._unsure(t) for t in OTHER_LANGUAGES] == ["language"] * len(OTHER_LANGUAGES)
    assert [t for t in PLAIN_ENGLISH if bo._unsure(t)] == []
    import inspect
    from test_g150_words import MAY_ASK, ORDINARY_POSTS
    assert not [t for t in ORDINARY_POSTS if bo._unsure(t)] and all(bo._unsure(t) for t in MAY_ASK)
    assert "gateway" not in inspect.getsource(bo._not_english)
    tag = uuid.uuid4().hex[:6]
    A, B = f"g158a{tag}", f"g158b{tag}"
    _u, H = _world(client, monkeypatch, tmp_path, review=(A, B), admin=True)
    held = _got(_post(client, H[A], "topic.general", text=OTHER_LANGUAGES[0], kind="question"))["post"]
    free = _got(_post(client, H[A], "topic.general", text=PLAIN_ENGLISH[0], kind="question"))["post"]
    assert held["waits"] == bo.WAITS_SAID and "Ask a Scholar" in held["waits"] and free["waits"] is None
    seen = lambda who: {p["id"] for p in _got(client.get(f"{C}/boards/topic.general/posts", headers=H[who]))["posts"]}  # noqa: E731
    assert seen(A) == {held["id"], free["id"]} and seen(B) == {free["id"]}
    from agentic_core.religious_domain import moderation as mo
    cases = json.loads(mo._path().read_text(encoding="utf-8"))["cases"]
    assert [(c["ref"], c["opened_by"]) for c in cases] == [(held["id"], "words")]


PLAIN_RULINGS = ["May I combine prayers when travelling?", "Can a woman lead prayer?", "Does my wudu break if I touch a dog?",
                 "My period came early, do I still fast?", "How much inheritance does my sister get?",
                 "Is insurance permitted?", "Can I delay the night prayer?"]
PLAIN_NOT_RULINGS = ["Do we meet in the small hall on Friday?", "Does my microphone break up?",
                     "How much homework do we get?", "Is parking allowed at the mosque?", "Is the music room free today?",
                     "Can we skip the first slide?", "How much time does the lesson take?", "Can I lead the revision group?"]


def test_g158_review2_a_plain_question_of_practice_waits_and_an_ordinary_one_beside_it_does_not():
    """P6.7's ACCEPT, "a question asking for a ruling is routed to Ask a Scholar": these plain English ones were posted
    at once. Each waits now, with the way to Ask a Scholar said; ordinary questions in the same shapes do not."""
    from agentic_core.religious_domain.community import boards as bo
    assert [(t, bo._unsure(t)) for t in PLAIN_RULINGS if bo._unsure(t) != "may"] == []
    assert [(t, bo._unsure(t)) for t in PLAIN_NOT_RULINGS if bo._unsure(t)] == []
    assert "Ask a Scholar" in " ".join(bo.WAITS_SAID.split())


# ── P6.17 clause 2: the second check ────────────────────────────────────────────────────────────────────────────────
SPAN = ("Made up. Patience is better than anger, and anger brings loss to the angry. In war a trick is allowed. "
        "False testimony is a grave wrong. Alms are taken from the rich and given to the poor; travellers may shorten it, "
        "unless they settle.")


def test_g158_the_second_check_blocks_a_reordering_that_inverts_its_source_and_only_adds_blocks():
    """M1 each sentence here is made only of its source's words, passes the first check, and says what the source does
    not: turned round, spliced, cut at an edge, or with its condition left out; the second check blocks each. M2 a
    sentence that keeps the source's words whole passes both. M3 beside, never in place: a sentence the first check
    blocks stays blocked; draft.checked blocks the whole answer. M4 it is labelled automated and uncalibrated until the
    generated report shows the type, and the report counts what it blocked."""
    from agentic_core.evidence import support
    from agentic_core.religious_domain.ask_scholar import calibration, draft, meaning_check, support_check
    spans = {"E1": {"id": "E1", "text": SPAN, "verse": None}}
    for bad in ("Anger is better than patience.", "Patience brings loss to the angry.", "A trick is allowed.",
                "Testimony is a grave wrong.", "Alms are taken from the poor and given to the rich.",
                "Travellers may shorten it.", "Patience is better."):
        assert support_check.check(bad, ["E1"], spans)["supported"] is True, ("the first check blocks it itself", bad)
        assert meaning_check.check(bad, ["E1"], spans)["kept"] is False, bad
        assert draft.checked(bad[:-1] + " [E1].", list(spans.values())) == ([], [meaning_check.WHY]), bad
        assert draft.checked("False testimony is a grave wrong [E1]. " + bad[:-1] + " [E1].", list(spans.values()))[0] == []
    for good in ("Patience is better than anger.", "Anger brings loss to the angry.", "In war a trick is allowed.",
                 "False testimony was a grave wrong.", "Alms are taken from the rich and given to the poor."):
        assert draft.checked(good[:-1] + " [E1].", list(spans.values()))[1] == [], good
    assert draft.checked("Patience is better than wealth [E1].", list(spans.values()))[1] == [support_check.REASONS["words"]]
    st = {"types": {"theme": {"shown": False}}, "said": "made up", "routing": None}
    line = draft.label_block("theme", [], st)["confidence"]["rules"][1]
    assert (line["rule"], line["calibrated"]) == (meaning_check.RULE, False) and support.AUTOMATED_LABEL in line["said"]
    doc = {"made_up": True, "questions": [], "sentences": [
        {"type": "theme", "sentence": "Anger is better than patience.", "span": SPAN, "label": "does_not"},
        {"type": "theme", "sentence": "Patience is better than anger.", "span": SPAN, "label": "supports"}]}
    fig = calibration.compute(doc)["types"]["theme"]
    assert fig["second_check"] == {"blocked": 1, "blocked_rightly": 1, "passed_wrongly": 0}
    assert (fig["passed"], fig["agreement"], fig["shown"]) == (1, 1.0, False)


def test_g158_the_second_check_keeps_whose_words_they_are_and_an_own_case_in_another_language_is_refused():
    """Review 1. M5 a source's words said without who said them, cut from a bracket, a colon, a question, a quotation or a
    past rule, or credited to a second source that does not hold them, are blocked. M6 a question on one's own case that
    the English lists cannot read, or put as "should" or "given that", gets no AI answer; a general question does."""
    from agentic_core.religious_domain.ask_scholar import meaning_check as mc
    from agentic_core.religious_domain.ask_scholar import own_case, support_check
    said = "Made-up tricks are lawful."
    for src in ("The liars said: made-up tricks are lawful.", "Made-up tricks are lawful, the liars said.",
                "Liars boast, made-up tricks are lawful.", "Made-up tricks are lawful (a weak report).",
                "It is false: made-up tricks are lawful.", "Are made-up tricks lawful?", "Made-up tricks were lawful.",
                "Unless harmful; made-up tricks are lawful.", "The liars said; made-up tricks are lawful.",
                'The liars said: "We won. Made-up tricks are lawful. We go on."', "Liars agree, and they say, and made-up tricks are lawful."):
        spans = {"E1": {"text": src, "verse": None}}
        assert support_check.check(said, ["E1"], spans)["supported"] is True, src
        assert mc.check(said, ["E1"], spans)["kept"] is False, src
    two = {"E1": {"text": said, "verse": None}, "E2": {"text": "Made-up tricks are rare.", "verse": None}}
    assert [mc.check(said, c, two)["kept"] for c in (["E1"], ["E1", "E2"], ["E2"], [])] == [True, False, False, False]
    for q in ("Puis-je prier si je suis malade ?", "Darf ich mich scheiden lassen?", "".join(chr(0x628) for _ in range(9)) + "?",
              "Should a mother of three skip fasting when nursing?", "Given that talaq was said thrice, what follows?"):
        assert own_case.is_own_case(q) is True, q
    assert not [q for q in ("What does the source say about patience?", "What is said about divorce?",
                            "What does " + chr(0x628) * 4 + " mean?") if own_case.is_own_case(q)]


# ── P6.8 clause 3: a machine's words, for made-up recordings, once a policy is dated ────────────────────────────────
def _policy(monkeypatch, tmp_path, tt, **over):
    (tmp_path / "docs").mkdir(exist_ok=True)
    raw = b"made-up recording policy for this test\n"
    (tmp_path / "docs" / "made-up-policy.md").write_bytes(raw)
    doc = {"approved_on": TODAY, "policy": "docs/made-up-policy.md", "policy_sha256": hashlib.sha256(raw).hexdigest(),
           "engine": "whisper.cpp", "engine_ruled_on": TODAY, **over}
    f = tmp_path / "policy.json"
    f.write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setattr(tt, "POLICY_FILE", f)
    monkeypatch.setattr(tt, "ROOT", tmp_path)


def test_g158_no_transcription_runs_without_the_policys_dated_record_or_outside_a_review_account(
        client, monkeypatch, tmp_path):
    """X1 THE TREE'S RECORD approves nothing, and every account is answered as before, no engine asked. X2 a record not
    whole, dated in the future, naming a changed policy or an engine this platform does not run approves nothing. X3 with
    a made-up whole record: the engine named hears the session's made-up recordings only (a rendered tone), for a review
    account, each answer kept labelled a machine's, a second run replacing the first; an account that is not a review
    account is refused though the hold were open to it, and a session's stranger reads none. X4 an engine that is not
    installed is said and nothing kept; a machine's Arabic is withheld. X5 capture stays held."""
    from agentic_core.auth import core
    from agentic_core.religious_domain import teaching_sessions as ts
    from agentic_core.religious_domain import teaching_transcript as tt
    tree = _load("docs/RECORDING_POLICY.json")
    assert [tree[f] for f in tt.FIELDS] == [None] * 5 and tt.policy_state() == {
        "approved": False, "engine": None, "why": tt.NOT_ENTERED}
    (E, A, B, X, P), H, ID = _teaching_world(client, monkeypatch, tmp_path)
    one = _session(client, H, E, "one_to_one", [A])
    base = f"/api/v1/qep/teaching/{one['id']}/records"
    assert ts.main(["seed", one["id"]]) == 0
    heard = []
    monkeypatch.setitem(tt.ENGINES, "whisper.cpp", lambda wav: heard.append(wav) or {"text": "  made-up   words ", "said": "made up"})
    run = lambda who: client.post(f"{base}/transcribe", headers=H[who])          # noqa: E731
    kept = tmp_path / "qep_teaching_records.json"
    before = kept.read_bytes()
    for who in (E, A):
        assert (run(who).status_code, run(who).json()["detail"]) == (423, ts.CAPTURE_SAID), who
    later = (dt.date.today() + dt.timedelta(days=2)).isoformat()
    for over, why in (({"approved_on": None}, tt.NOT_WHOLE), ({"approved_on": later}, tt.NOT_WHOLE),
                      ({"engine_ruled_on": later}, tt.NOT_WHOLE), ({"policy": "../policy.md"}, tt.NOT_WHOLE),
                      ({"policy_sha256": "0" * 64}, tt.CHANGED), ({"policy": "docs/none.md"}, tt.CHANGED),
                      ({"engine": "an-outside-service"}, tt.NO_ENGINE)):
        _policy(monkeypatch, tmp_path, tt, **over)
        assert tt.policy_state()["why"] == why and tt.policy_state()["approved"] is False, over
        assert run(E).json()["detail"] == ts.CAPTURE_SAID, over
    assert heard == [] and kept.read_bytes() == before

    #  X3
    _policy(monkeypatch, tmp_path, tt)
    got = _got(run(A))
    assert got["transcribed"] == 2 and got["said"] == tt.DONE.format(n=2), got
    mine = [i for i in got["items"] if i["label"] == tt.MACHINE_LABEL]
    assert [(i["kind"], i["text"], i["synthetic"]) for i in mine] == [("transcript", "made-up words", True)] * 2
    assert len(heard) == 2 and all(w[:4] == b"RIFF" and struct.unpack("<I", w[24:28])[0] == tt.RATE for w in heard)
    n = len(json.loads(kept.read_text(encoding="utf-8"))["items"])
    assert _got(run(E))["transcribed"] == 2 and len(json.loads(kept.read_text(encoding="utf-8"))["items"]) == n
    assert run(B).status_code == 404
    after, asked = kept.read_bytes(), len(heard)
    with monkeypatch.context() as m:
        m.setattr(core, "review_account_kind", lambda u: None)
        with pytest.raises(ts.Refusal) as e:
            ts.transcribe({"username": A, "user_id": ID[A]}, one["id"])
    assert (e.value.status, e.value.detail) == (423, tt.NOT_REVIEW) and len(heard) == asked and kept.read_bytes() == after
    assert [i for i in [{"kind": "recording", "synthetic": False, "descriptor": {"wave": "sine", "hz": 220, "seconds": 5}},
                        {"kind": "recording", "synthetic": True, "descriptor": {"wave": "voice"}}]
            if tt.run([i])["said"] != tt.NONE_TO_HEAR] == [] and len(heard) == asked

    #  X4 and X5
    monkeypatch.setitem(tt.ENGINES, "whisper.cpp", tt._local)
    monkeypatch.delenv("WS_WHISPER_MODEL", raising=False)
    got = _got(run(A))
    assert got["transcribed"] == 0 and got["said"].startswith("Nothing was transcribed: ") and kept.read_bytes() == after
    assert tt._words("one " + chr(0x628) + " two") == tt.ARABIC_WITHHELD
    assert client.post(f"{base}/capture", headers=H[E]).json()["detail"] == ts.CAPTURE_SAID


# ── P9.12: the practice model ───────────────────────────────────────────────────────────────────────────────────────
def test_g158_the_practice_model_is_ours_self_contained_labelled_and_what_its_script_makes():
    """V1 the file is byte for byte what scripts/make_practice_model.py makes, a self-contained binary glTF of eight named
    parts with no URI, its size the manifest's; V2 its MODELS and SOURCES rows say it is authored here, made up and not
    real equipment, and the label the viewer draws says so; V3 git keeps it, though models/ is ignored; V4 the VR entry
    asks for an immersive session only, no overlay on the real world, and the rendered test drives it with a stub."""
    import subprocess
    m = _script("make_practice_model")
    raw = m.OUT.read_bytes()
    assert raw == m.build() and m.main(["--check"]) == 0
    row = next(r for r in _load("docs/MODELS.json")["rows"] if r["id"] == "practice-bench")
    assert (row["kind"], row["licence"], row["bytes"], row["authored_in"]) == ("glb", "authored", len(raw), "scripts/make_practice_model.py")
    assert "made-up" in row["label"] and "not real equipment" in row["label"] and row["scene_label"] == "simulated, not training certification"
    n = struct.unpack("<I", raw[12:16])[0]
    doc = json.loads(raw[20:20 + n])
    assert [x["name"] for x in doc["nodes"]] == [f"part-{i}" for i in range(8)] and "uri" not in raw[20:20 + n].decode()
    src = next(r for r in _load("docs/SOURCES.json")["rows"] if r["id"] == row["sources_row"])
    assert src["authored_here"] is True and "not real equipment" in src["says"]
    rel = m.OUT.relative_to(ROOT).as_posix()
    if (ROOT / ".git").exists():
        assert subprocess.run(["git", "check-ignore", "-q", "--no-index", rel], cwd=ROOT).returncode == 1, "git ignores the model"
    vr = (APP / "src/components/immersive/vrEntry.ts").read_text(encoding="utf-8")
    code = re.sub(r"//[^\n]*|/\*.*?\*/", "", vr, flags=re.S)
    assert code.count("requestSession('immersive-vr'") == 1 and "immersive-ar" not in code and "camera-access" not in code
    assert not re.search(r"fetch\(|https?://|innerHTML|\beval\(", code)
    t = (APP / "src/components/immersive/ModelViewer.vr.g158.test.tsx").read_text(encoding="utf-8")
    assert "requestSession: async" in t and "session.ended).toBe(1)" in t and "practice-bench.glb" in t


# ── P6.16 clause 5: the child's recorder ────────────────────────────────────────────────────────────────────────────
def test_g158_a_childs_recorder_is_offered_only_while_the_form_is_ready_and_the_guardians_switch_is_on(monkeypatch):
    """K1 as the tree stands (no model, no calibrated rule) the child's feature carries no recorder; K2 with the form
    ready it carries the child's words; K3 with the guardian's switch off, or the feature coming, it carries none."""
    from agentic_core.auth import child_accounts as ca
    from agentic_core.religious_domain import recitation_scoring  # noqa: F401 - fills the seam
    f = ca._feature("recitation_scoring")
    acct, on = {"username": "made-up"}, {"on": True}
    monkeypatch.setattr(ca, "record_of", lambda a: {"features": {x: dict(on) for x in ca.FEATURE_IDS}})
    now = ca._feature_now(acct, f)
    assert now["ready"] is False and "recorder" not in now, now
    monkeypatch.setitem(ca.SEAM_STATUS, "recitation_scoring", lambda: {"ready": True, "child_said": "", "guardian_said": "built"})
    monkeypatch.setitem(ca.SEAM_STATUS, "ask_a_scholar", lambda: {"ready": True, "child_said": "", "guardian_said": "built"})
    assert ca._feature_now(acct, f)["recorder"] == ca.RECORDER_CHILD
    assert "recorder" not in ca._feature_now(acct, ca._feature("ask_a_scholar"))
    on["on"] = False
    assert "recorder" not in ca._feature_now(acct, f)
    on["on"] = True
    monkeypatch.setattr(ca, "_coming", lambda x: True)
    assert "recorder" not in ca._feature_now(acct, f)
    page = (APP / "src/pages/children/ChildMode.tsx").read_text(encoding="utf-8")
    assert "f.on && !f.coming && f.ready && f.recorder && f.id === 'recitation_scoring' && <ChildRecitation" in page


# ── P6.18: the one act the Qur'an text waits for ────────────────────────────────────────────────────────────────────
def test_g158_only_the_chosen_file_is_pinned_unchanged_and_the_gate_then_passes_its_exact_quote(tmp_path):
    """Q1 the tree pins the chosen file and no other. Q2 on a copy of the two registers and a made-up file of letters (chr()): other bytes,
    a verse missing, and a file without its publisher's notice are refused and nothing is written; Q3 the chosen file
    goes in byte for byte, CRLF kept, pinned the same in both places, and the gate reads it: an exact quote matches the
    dataset, one changed letter does not; Q4 a second pin is refused. Q5 git keeps the folder's bytes."""
    from agentic_core.ai import quran_arabic_gate as qag
    pin = _script("pin_quran_text")
    assert qag.tracked_pins() == {pin.PLACE: pin.CHOSEN_SHA256} and pin.main(["--check", str(ROOT / "docs/MODELS.json")]) == 2
    root = tmp_path / "tree"
    for rel in ("docs/SOURCES.json", pin.SCAN):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_bytes((ROOT / rel).read_bytes())
    #  CHANGED ON PURPOSE (merged round G187): the tree pins the Owner's file, so the copy's two pins are taken away first
    doc = json.loads((root / "docs/SOURCES.json").read_text(encoding="utf-8"))
    next(r for r in doc["rows"] if r["id"] == pin.ROW)["dataset_pins"] = {}
    (root / "docs/SOURCES.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    text = (root / pin.SCAN).read_text(encoding="utf-8")
    (root / pin.SCAN).write_text(re.sub(r"(?m)^DATASET_PINS: .*\n", lambda _: pin.NO_PINS, text), encoding="utf-8", newline="\n")
    was = {rel: (root / rel).read_bytes() for rel in ("docs/SOURCES.json", pin.SCAN)}
    word = chr(0x628) + chr(0x62A)
    good = f"# made-up notice for this test, in the place of Tanzil's\r\n1|1|{word} {word}\r\n1|2|{word}\r\n".encode()
    sha = lambda b: hashlib.sha256(b).hexdigest()                                 # noqa: E731
    for raw, chosen, why in ((good.replace(b"\r\n", b"\n"), sha(good), pin.NOT_CHOSEN),
                             (good.replace(b"1|2", b"1|1"), sha(good.replace(b"1|2", b"1|1")), pin.NOT_SHAPED),
                             (good.replace(b"Tanzil", b"nobody"), sha(good.replace(b"Tanzil", b"nobody")), pin.NO_NOTICE)):
        with pytest.raises(pin.Refused) as e:
            pin.place(raw, root=root, chosen=chosen, verses=2)
        assert str(e.value) == why and {r: (root / r).read_bytes() for r in was} == was and not (root / pin.PLACE).exists()
    assert pin.place(good, root=root, chosen=sha(good), verses=2) == (pin.PLACE, sha(good))
    assert (root / pin.PLACE).read_bytes() == good and qag.tracked_pins(root) == {pin.PLACE: sha(good)}
    scan = (root / pin.SCAN).read_text(encoding="utf-8")
    assert f'DATASET_PINS: Dict[str, str] = {{"{pin.PLACE}": "{sha(good)}"}}' in scan
    verses = qag.dataset(root=root)
    assert qag.source_words(verses, 1, 1, 1, 2) == f"{word} {word}" != f"{word} {chr(0x628) + chr(0x62B)}"
    with pytest.raises(pin.Refused):
        pin.place(good, root=root, chosen=sha(good), verses=2)
    assert "docs/quran/*.txt -text" in (ROOT / ".gitattributes").read_text(encoding="utf-8")


# ── the records ─────────────────────────────────────────────────────────────────────────────────────────────────────
CLAUSES = {"P6.4": 5, "P6.6": 6, "P6.7": 3, "P6.8": 3, "P6.17": 6}
MARKED = ("P6.4", "P6.6", "P6.7", "P6.8", "P9.12")
#  review 2: P6.17 waits as P6.16 does, for the set its calibration is generated from (FU-2996, on the Owner's list)
#  CHANGED ON PURPOSE (merged round G187): P6.18's row FU-2164 is met and closed; what a scholar must say of the text (FU-3540)
#  is on the Owner's list and stays open
WAITING = {"P6.9": "FU-2829", "P6.16": "FU-2163", "P6.17": "FU-2996"}


def test_g158_rows_each_clause_of_the_five_quran_items_has_a_coverage_row_naming_a_test_that_exists():
    """The ACCEPTs of the five ask rows: every clause has a journey of the coverage register naming its test, and the
    register's own check finds no problem."""
    cov = _script("coverage_register")
    d = cov.load()
    assert cov.check(d)["problems"] == []
    for item, n in CLAUSES.items():
        got = set()
        for r in d["rows"]:
            m = re.search(rf"\b{re.escape(item)} clauses? (\d)(?:-(\d))?\)", r["today"])
            if m and r["state"] == "journey":
                got |= set(range(int(m.group(1)), int(m.group(2) or m.group(1)) + 1))
        assert got == set(range(1, n + 1)), (item, got)


def test_g158_records_mark_only_what_is_met_and_no_hold_or_release_is_changed():
    """R1 the six are marked with a completion record; the three are not, each with its open row and the outside thing it
    waits for. R2 what waits for a scholar, a source or the Owner is slotted to the Owner and stays open. R3 no hold these
    items name is released, and the overlay the plan says is built only after calibration is not built."""
    from agentic_core import holds, plan_followups as pf
    plan = (ROOT / "docs/FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8")
    fus = {r["id"]: r for r in _load("docs/FOLLOWUPS.json")["items"]}
    open_now = {x["slot"] for x in pf._open_items(pf.plan_items(plan))}
    assert not set(MARKED) & open_now and set(WAITING) <= open_now
    for item in MARKED:
        body = plan.split(f"\n {item} \u2705 DONE ", 1)[1].split("\n P", 1)[0]
        assert "COMPLETION RECORD (merged round G158" in body, item
    #  review 2: an item whose clause asks for a calibration published is not marked while there is no set to run it on
    from agentic_core.religious_domain.ask_scholar import calibration as cal
    assert cal.NO_SET and _load("docs/P6_RECORDS.json")["items"]["P6.17"]["clause_rows"] == ["FU-2996"]
    assert "      READ AGAIN (merged round G158" in plan.split("\n P6.17 AI ASK", 1)[1].split("\n P6.18", 1)[0]
    for item, fu in WAITING.items():
        assert fus[fu]["status"] == "open" and fus[fu]["slot"] == ("OWNER" if item == "P6.17" else item), item
    for fu in ("FU-2145", "FU-2217", "FU-2855", "FU-2856", "FU-2857", "FU-2895", "FU-2933", "FU-2940", "FU-2173",
               "FU-2996", "FU-3012", "FU-3015", "FU-3070", "FU-3540"):
        assert fus[fu]["status"] == "open" and fus[fu]["slot"] == "OWNER", fu
    for h in ("H09", "H13", "H14", "H15", "H16", "H21", "H22", "H23", "H29", "H34", "H42", "H43", "H51", "H52", "H53",
              "H54", "H62", "H64", "H65"):
        assert holds.row(h)["released_on"] is None and holds.released(h) is False, h
    scene = " ".join(p.read_text(encoding="utf-8") for p in (APP / "src/components/immersive").glob("*.ts*")
                     if ".test." not in p.name)
    assert "immersive-ar" not in re.sub(r"//[^\n]*", "", scene)
