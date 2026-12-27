"""G54 (merged round "AI Ask-a-Scholar, labelled, every sentence checked against its source": W1954 (P6.17 clauses
1-3) and W1955 (P6.17 clauses 4-6); rows FU-2837 and FU-2154's part for this kind). One guard per clause group
(test_w1954_, test_w1955_ x2) and the round's own (test_g54_). Sign-in on in this process only (monkeypatch), made-up
accounts and made-up children only, every store in each test's own folder, a model planted at the native floor (nothing
connects outward; the external switch is never set). No Qur'an Arabic is written: the one Arabic run planted is built
with chr() and must be blocked. Nothing is approved, released or deleted beyond each test's own folder."""
from __future__ import annotations

import ast
import importlib
import json
import os
import pathlib
import re
import sys
import unicodedata

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import _w1905_lesson, _w1905_setup, client  # noqa: E402,F401

PKG = "agentic_core/religious_domain/ask_scholar/"
A = "/api/v1/qep/ask-scholar-ai"
CH = "/api/v1/child-mode"
EXTERNAL = "AI_ALLOW_" + "EXTERNAL"
FIVE = ("AUTH_ENABLED", "SELF_SERVE_SIGNUP", EXTERNAL, "REAL_MONEY_ENABLED", "SOLE_TRADER_PACK_ENABLED")
NEW = [PKG + n for n in ("__init__.py", "corpus.py", "draft.py", "support_check.py", "own_case.py", "calibration.py",
                         "answers.py", "api.py")]
#  G158 review 1: "made up" stands as its own sentence, for a sentence cut from after a colon is blocked now
EXPLAINED = "w1954 made up. Patience in hardship brings reward, and patience is praised as a virtue"
QUESTION = "w1954 what does the lesson teach about patience in hardship?"
GOOD = "Patience in hardship brings reward [E1]. Patience is praised as a virtue [E1]."


def _src(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def _set(n_pass=120, n_own=110, made_up=False):
    """A made-up labelled set: sentences the check passes labelled supports, a few it fails labelled does_not, and
    own-case questions with a few that are not. Ids only; no name."""
    sents, qs = [], []
    i = 0
    for t in ("theme", "passage"):
        for k in range(n_pass):
            i += 1
            sents.append({"id": f"S{i:04d}", "type": t, "sentence": f"Patience brings reward number {k}",
                          "span": f"made up. Patience brings reward number {k}", "label": "supports",
                          "by": "L01"})
        for k in range(10):
            i += 1
            sents.append({"id": f"S{i:04d}", "type": t, "sentence": f"Patience brings wealth number {k}",
                          "span": f"made up: patience brings reward number {k}", "label": "does_not", "by": "L01"})
    for k in range(n_own):
        qs.append({"id": f"Q{k:04d}", "question": f"Can I divorce my husband, case {k}?", "own_case": True, "by": "L01"})
    for k in range(10):
        qs.append({"id": f"Q{n_own + k:04d}", "question": f"What does the lesson say about patience, part {k}?",
                   "own_case": False, "by": "L01"})
    return {"version": 1, "made_up": made_up, "sentences": sents, "questions": qs,
            "labellers": [{"id": "L01", "qualification": "made up for this test", "independent": True}]}


def _calibrate(monkeypatch, tmp_path, doc=None):
    from agentic_core.religious_domain.ask_scholar import calibration as cal
    monkeypatch.setattr(cal, "_set_path", lambda: tmp_path / ("g54_" + cal.SET_FILE))
    monkeypatch.setattr(cal, "_report_path", lambda: tmp_path / ("g54_" + cal.REPORT_FILE))
    if doc is not None:
        (tmp_path / ("g54_" + cal.SET_FILE)).write_text(json.dumps(doc), encoding="utf-8")
        cal.generate()
    return cal


def _world(client, monkeypatch, tmp_path):
    """W1905's accounts and stores, a rostered scholar, one approved explanation of 1:1, the answers store, the gate's
    log and a planted model in this test's own folder."""
    from agentic_core.ai import quran_arabic_gate as qag
    from agentic_core.religious_domain.ask_scholar import answers
    (sr, al, st, ex, ra, core), N, H, _pw = _w1905_setup(client, monkeypatch, tmp_path)
    monkeypatch.setattr(sr, "_review_path", lambda: tmp_path / "g54_scholar_review.json")
    monkeypatch.setattr(sr, "_roster_path", lambda: tmp_path / "g54_scholar_roster.json")
    monkeypatch.setattr(answers, "_path", lambda: tmp_path / "g54_answers.json")
    monkeypatch.setattr(qag, "log_path", lambda: tmp_path / "g54_blocks.jsonl")
    _calibrate(monkeypatch, tmp_path)
    assert st.main(["name-author", N["au"], "--confirm", N["au"]]) == 0
    L = "/api/v1/qep/authoring/lessons"
    r = client.post(L, json=_w1905_lesson(passages=("1:1", "1:2")), headers=H["au"])
    assert r.status_code == 200, r.text[:300]
    lid = r.json()["lesson"]["id"]
    r = client.post(f"{L}/{lid}/explanations", json={"passage": "1:1", "body": EXPLAINED}, headers=H["au"])
    assert r.status_code == 200, r.text[:300]
    sr.add_scholar(N["sch"], "Made-up Scholar SCH", "made up", added_by="g54 test", tracks=["w1773-track-a"])
    ekey = st.explanation_key(lid, "1:1", 1)
    seen = json.loads(sr._review_path().read_text(encoding="utf-8"))[ekey]["body_hash"]
    r = client.post("/api/v1/scholar-review/decide", json={"content_key": ekey, "scholar_id": N["sch"], "approve": True,
                                                           "note": "g54 made up", "seen_hash": seen}, headers=H["sch"])
    assert r.status_code == 200, r.text[:300]
    planted = {"text": GOOD, "prompts": []}
    orc = importlib.import_module("agentic_core.ai.native.orchestrator")

    def _floor(prompt, agent, **kw):
        planted["prompts"].append(prompt)
        return planted["text"]
    monkeypatch.setattr(orc.native_engine, "generate", _floor)
    return sr, N, H, planted, qag


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1954 (P6.17 clauses 1-3) - THE CORPUS, THE CHECKED DRAFT, A PERSON'S OWN CASE
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_w1954_drafts_only_from_the_licensed_corpus_every_sentence_cited_and_supported_or_blocked_own_case_refused(
        client, monkeypatch, tmp_path):
    """C1 THE CORPUS by register row: the approved explanations, the named rendering (only from this machine's cache)
    and the verified text by reference are used; a tafsir without its licence row, QUL's data and EveryAyah's audio are
    never sources; a row made not current takes its kind out; a text only in review is never a span. C2 THE DRAFT: the
    platform's model is given the spans as data; a draft whose every sentence is cited and supported is shown with its
    sources; one uncited sentence, one with a word its source does not hold, one citing a span not retrieved, a passage
    named outside its cited sources, and an Arabic run (chr(), planted) each block the whole answer, the Arabic logged
    by W1956's gate; nothing of a blocked answer is shown or kept. C3 A PERSON'S OWN CASE: refused with the pointer to a
    local scholar before any model is asked. The external switch is off throughout."""
    from agentic_core.religious_domain import api as _q
    from agentic_core.religious_domain.ask_scholar import corpus, draft, own_case, support_check
    sr, N, H, planted, qag = _world(client, monkeypatch, tmp_path)
    _calibrate(monkeypatch, tmp_path, _set())
    assert str(os.environ.get(EXTERNAL, "")).lower() not in ("1", "true", "yes", "on")

    #  C1 - the corpus by register row
    reg = {r["row"]: r for r in corpus.register()}
    assert reg["scholar-approved-explanations"]["used"] and reg["pickthall-translation"]["used"]
    assert reg["tanzil-text-licence"]["used"] and "by reference only" in reg["tanzil-text-licence"]["said"]
    for rid in ("quran-foundation-tafsir-terms", "tarteel-qul-data", "everyayah-audio"):
        assert reg[rid]["used"] is False and reg[rid]["kind"] == "refused", reg[rid]
    spans = corpus.retrieve(QUESTION)
    assert [(s["id"], s["kind"], s["text"]) for s in spans] == [("E1", "explanation", EXPLAINED)], spans
    assert "Made-up Scholar SCH" in spans[0]["credit"]
    cache = {"translation_1_1_en.pickthall": {"fetched_at": "made-up",
                                              "data": {"data": {"text": "w1954 made up rendering of patience"}}}}
    monkeypatch.setattr(_q, "_cache_read", lambda name: cache.get(name))
    assert [s["id"] for s in corpus.retrieve(QUESTION)] == ["E1", "R1"]
    fake = tmp_path / "g54_root"
    (fake / "docs").mkdir(parents=True)
    doc = json.loads(_src("docs/SOURCES.json"))
    for r in doc["rows"]:
        if r["id"] == "pickthall-translation":
            r["status"] = "named_not_read"
    (fake / "docs/SOURCES.json").write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setattr(corpus, "ROOT", fake)
    assert [s["id"] for s in corpus.retrieve(QUESTION)] == ["E1"], "C1: a row not current still gave a span"
    monkeypatch.setattr(corpus, "ROOT", ROOT)
    monkeypatch.setattr(_q, "_cache_read", lambda name: None)

    #  C2 - a supported draft is shown with its sources and kept for its asker
    r = client.post(A, json={"question": QUESTION}, headers=H["la"])
    assert r.status_code == 200, r.text[:300]
    a = r.json()
    assert (a["shown"], a["blocked"], a["type"]) == (True, False, "theme"), a
    assert [(s["text"], s["cites"]) for s in a["sentences"]] == [
        ("Patience in hardship brings reward.", ["E1"]), ("Patience is praised as a virtue.", ["E1"])], a["sentences"]
    assert [(s["id"], s["text"]) for s in a["sources"]] == [("E1", EXPLAINED)] and a["kept"] and a["answer_id"]
    assert len(planted["prompts"]) == 1 and EXPLAINED in planted["prompts"][0] and QUESTION in planted["prompts"][0]
    #  each defect planted blocks the whole answer; nothing of it is shown or kept
    kept_before = json.loads((tmp_path / "g54_answers.json").read_text(encoding="utf-8"))
    arabic = chr(0x635) + chr(0x628) + chr(0x631)
    for text, why in ((GOOD + " Patience is a virtue.", "uncited"),
                      ("Patience in hardship brings wealth [E1].", "words"),
                      ("Patience is praised [E7].", "unknown"),
                      ("{{quran:2:255:1-2}}: patience is praised as a virtue [E1].", "reference"),
                      #  G42's security review: plain references the shared screen lets through (a hadith collection
                      #  by its numbers, a surah by its name) are words its cited source must hold, or the answer is
                      #  blocked
                      ("Sahih Bukhari 1:1 says patience is praised as a virtue [E1].", "words"),
                      #  review 2 of G54: the surah's name is the only word its source lacks ("praises" was a
                      #  second word the source lacks, so the leg did not rest on the name)
                      ("Al-Fatiha says patience is praised as a virtue [E1].", "words"),
                      ("Patience is praised [E1]. " + arabic + " [E1].", "arabic"),
                      #  review 1 (G54): a word hidden from the a-z word check by another script's look-alike
                      #  letters, full-width letters, invisible characters or combining marks (the page draws each as
                      #  the word), and a source's modal turned into another
                      ("Patience is praised as a virtue " + chr(0x3bf) + "f j" + chr(0x3b9) + "h" + chr(0x3b1) + "d [E1].",
                       "script"),
                      ("Patience is praised as a virtue " + "".join(chr(0xFEE0 + ord(c)) for c in "fight") + " [E1].",
                       "script"),
                      #  landing (G54 reviews 1 and 2 together): the gateway takes invisible characters out of
                      #  the draft before this check, so the hidden word arrives whole and is refused as a word
                      #  its source lacks; the check's own script leg on it is driven directly below
                      ("Patience in hardship brings reward; k" + chr(0x200b) + "il" + chr(0x200b) + "ls [E1].", "words"),
                      ("Patience in hardship brings reward; wa" + chr(0x301) + "r [E1].", "script"),
                      ("Patience in hardship should bring reward [E1].", "words")):
        planted["text"] = text
        r = client.post(A, json={"question": QUESTION}, headers=H["la"])
        b = r.json()
        assert r.status_code == 200 and (b["shown"], b["blocked"], b["sentences"], b["kept"]) == (
            False, True, [], False), (why, b)
        #  review 2 of G54: each leg is blocked for its own reason (the Arabic run is taken out by the gateway's gate
        #  first, so its reason is whatever is left; the draft's own Arabic gate is driven directly below)
        assert b["said"] == draft.BLOCKED and b["why"], (why, b)
        assert why == "arabic" or b["why"] == [support_check.REASONS[why]], (why, b["why"])
        assert "Patience" not in json.dumps(b["why"]) and not any(qag.is_arabic(c) for c in r.text), (why, r.text[:300])
    assert json.loads((tmp_path / "g54_answers.json").read_text(encoding="utf-8")) == kept_before
    #  review 2 of G54: the same names pass where the cited source holds them (blocked only UNLESS the source holds them)
    held = {"E1": {"text": "made up: Sahih Bukhari 1:1 says patience is praised as a virtue, and Al-Fatiha says so",
                   "verse": None}}
    zw = "Patience in hardship brings reward; k" + chr(0x200b) + "il" + chr(0x200b) + "ls."
    assert support_check.check(zw, ["E1"], held)["why"] == "script", "an invisible character reached the word check"
    for text in ("Sahih Bukhari 1:1 says patience is praised as a virtue.",
                 "Al-Fatiha says patience is praised as a virtue."):
        assert support_check.check(text, ["E1"], held)["supported"] is True, text
    #  the draft's own Arabic gate, behind the gateway's: a run that reaches the check is blocked as Arabic and logged
    n_logged = len((tmp_path / "g54_blocks.jsonl").read_text(encoding="utf-8").splitlines())
    sentences, why = draft.checked("Patience is praised [E1]. " + arabic + " [E1].", corpus.retrieve(QUESTION))
    assert (sentences, why) == ([], [support_check.REASONS["arabic"]]), why
    assert len((tmp_path / "g54_blocks.jsonl").read_text(encoding="utf-8").splitlines()) == n_logged + 1
    logged = [json.loads(x) for x in (tmp_path / "g54_blocks.jsonl").read_text(encoding="utf-8").splitlines()]
    assert logged and all(e.get("why") in ("no_reference", "no_dataset", "not_the_source", "marks_differ") for e in logged), logged
    planted["text"] = "{{quran:1:1:1-2}}: patience is praised as a virtue [E1]."
    b = client.post(A, json={"question": QUESTION}, headers=H["la"]).json()
    assert b["shown"] and b["sentences"][0]["text"].startswith("{{quran:1:1:1-2}}"), b
    #  a question in Arabic script, or not the one field, is refused, nothing said back, no model asked
    n = len(planted["prompts"])
    for body in ({"question": "w1954 " + arabic}, {"question": "x"}, {"question": QUESTION, "also": 1}, {"q": QUESTION}):
        r = client.post(A, json=body, headers=H["la"])
        assert r.status_code == 422 and arabic not in r.text, (body, r.text[:200])
    assert len(planted["prompts"]) == n

    #  C3 - a person's own case: refused, a local scholar named, no model asked
    for q in ("Can I divorce my husband?", "Our father died; how is the estate shared among us?",
              "Should I fast while I am ill?", "Is my marriage valid?", "Am I allowed to combine my prayers at work?"):
        assert own_case.is_own_case(q), q
        r = client.post(A, json={"question": q}, headers=H["la"])
        b = r.json()
        assert r.status_code == 200 and (b["refused"], b["said"], b["shown"]) == ("own_case", own_case.REFUSED, False)
        assert b["scholar_route"] and b["sentences"] == [], b
    #  review 1 (G54): the asker's own case put in the third person or as a hypothetical is refused too
    for q in ("If someone divorces their wife three times in one sitting, is it valid?",
              "Asking for a friend: they want to divorce their wife, is it allowed?",
              "Hypothetically, could a woman skip fasting while pregnant?",
              "Is it permissible for a man with diabetes to break the fast?",
              "What is the ruling if a person misses prayers due to work?"):
        assert own_case.is_own_case(q), q
        b = client.post(A, json={"question": q}, headers=H["la"]).json()
        assert (b["refused"], b["shown"]) == ("own_case", False), (q, b)
    for q in (QUESTION, "What does the Quran teach about patience?", "What is said of 1:1?"):
        assert not own_case.is_own_case(q), q
    assert len(planted["prompts"]) == n, "C3: a model was asked for a person's own case"


def test_w1954_held_open_only_to_review_accounts_never_to_a_child_here(client, monkeypatch, tmp_path):
    """H1 every account the hold does not open for is answered 423 with the held sentence and no model is asked;
    signed out 401; a child's account 403 with its own sentence; a review account reads what it does, its corpus and its
    calibration (none shown today). H2 H22 is built, a gate, sited at the package, unreleased."""
    from agentic_core import holds
    from agentic_core.religious_domain import ask_scholar as pkg
    sr, N, H, planted, qag = _world(client, monkeypatch, tmp_path)
    monkeypatch.setenv("SELF_SERVE_SIGNUP_ENABLED", "true")
    for k in ("pub", "tst", "ait", "au", "sch", "rvw"):
        for method, body in (("GET", None), ("POST", {"question": QUESTION})):
            r = client.request(method, A, json=body, headers=H[k])
            assert (r.status_code, r.json()) == (423, {"detail": pkg.HELD}), (k, method, r.text[:200])
    for method, body in (("GET", None), ("POST", {"question": QUESTION})):
        assert client.request(method, A, json=body).status_code == 401
    assert H["ch"], "the made-up child could not sign in"
    r = client.post(A, json={"question": QUESTION}, headers=H["ch"])
    assert r.status_code == 403 and set(r.json()) == {"detail"} and "child" in r.json()["detail"], r.text[:200]
    assert pkg.opens({"username": N["ch"], "user_id": "x", "child": {}}) is False
    assert planted["prompts"] == []
    r = client.get(A, headers=H["la"])
    assert r.status_code == 200 and r.json()["hold"] == "H22", r.text[:300]
    assert {c["row"] for c in r.json()["corpus"] if c["used"]} == {"scholar-approved-explanations",
                                                                     "pickthall-translation", "tanzil-text-licence"}
    assert all(v["shown"] is False for v in r.json()["calibration"].values())
    h = holds.row("H22")
    assert (h["built"], h["how"], h["released_on"], h["site"]["file"]) == (True, "gate", None, PKG + "__init__.py")
    assert holds.released("H22") is False


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1955 (P6.17 clauses 4-5) - THE LABEL, A SCHOLAR'S LATER REVIEW, EVERY EDIT KEPT; CALIBRATION GENERATED
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_w1955_labelled_with_sources_a_later_scholar_review_named_and_dated_every_edit_kept_and_calibration_generated(
        client, monkeypatch, tmp_path):
    """L1 THE LABEL: every answer (shown, blocked, not shown) carries the one label (recitation_scoring/label.LABEL) in
    AiLabel's shape, with the sources cited. L2 A SCHOLAR'S LATER REVIEW: only a scholar on the roster from their own
    account (a tester, a review account and the administrator refused), only with the fingerprint of the version shown
    (missing 409, changed 409, nothing written); a correction is a new version and version 1 is kept; the asker then
    sees the scholar's name and date; another account cannot read it. L3 CALIBRATION: with no set, no report, a made-up
    set, a set changed after its report or a report typed by hand, no type is shown and no model is asked; a report
    generated from a set shows the type with its figures beside the answer; a type below threshold is not shown."""
    from agentic_core.religious_domain.ask_scholar import answers, calibration as cal, draft
    from agentic_core.religious_domain.recitation_scoring import label
    sr, N, H, planted, qag = _world(client, monkeypatch, tmp_path)

    #  L3 - no set: not shown, no model asked
    for doc, said in ((None, cal.NO_SET),):
        b = client.post(A, json={"question": QUESTION}, headers=H["la"]).json()
        assert (b["shown"], b["calibration"]["shown"]) == (False, False) and said.replace("not shown: ", "") in b["said"]
    _calibrate(monkeypatch, tmp_path, _set(made_up=True))
    assert cal.state()["said"] == cal.MADE_UP and not cal.any_shown()
    _calibrate(monkeypatch, tmp_path, _set(n_pass=50))
    assert cal.state()["types"]["theme"]["shown"] is False and cal.state()["types"]["theme"]["passed"] == 50
    _calibrate(monkeypatch, tmp_path, _set())
    rp = tmp_path / ("g54_" + cal.REPORT_FILE)
    good = rp.read_text(encoding="utf-8")
    assert cal.state()["types"]["theme"]["shown"] is True
    hand = json.loads(good)
    hand["types"]["theme"]["precision_lower"] = 0.99
    rp.write_text(json.dumps(hand), encoding="utf-8")
    assert cal.state()["said"] == cal.NOT_ITS_SET and not cal.any_shown()
    rp.write_text(good, encoding="utf-8")
    sp = tmp_path / ("g54_" + cal.SET_FILE)
    changed = json.loads(sp.read_text(encoding="utf-8"))
    changed["sentences"][0]["label"] = "does_not"
    sp.write_text(json.dumps(changed), encoding="utf-8")
    assert cal.state()["said"] == cal.SET_CHANGED and not cal.any_shown()
    assert planted["prompts"] == [], "L3: a model was asked for a type not shown"
    _calibrate(monkeypatch, tmp_path, _set())

    #  L1 - the label, with the sources and the type's figures
    b = client.post(A, json={"question": QUESTION}, headers=H["la"]).json()
    assert b["shown"] and label.carries(b) and b["ai_label"]["label"] == label.LABEL, b
    assert [s["id"] for s in b["ai_label"]["sources"]] == ["E1"] and "Made-up Scholar SCH" in b["ai_label"]["sources"][0]["said"]
    rule = b["ai_label"]["confidence"]["rules"][0]
    assert (rule["rule"], rule["calibrated"]) == ("theme", True) and "lower bound" in rule["said"], rule
    assert "optional" in b["ai_label"]["spot_check"] and "not a gate" in b["ai_label"]["spot_check"]
    planted["text"] = "Patience brings wealth [E1]."
    blocked = client.post(A, json={"question": QUESTION}, headers=H["la"]).json()
    assert blocked["blocked"] and label.carries(blocked), blocked
    aid, seen = b["answer_id"], b["body_hash"]

    #  L2 - a scholar's later review
    R = f"{A}/answers/{aid}/review"
    ok = {"scholar_id": N["sch"], "seen_hash": seen, "verdict": "agrees", "note": "g54 made up"}
    for k in ("tst", "la", "adm"):
        assert client.post(R, json=ok, headers=H[k]).status_code == 403, k
    assert client.post(R, json={**ok, "seen_hash": ""}, headers=H["sch"]).status_code == 409
    assert client.post(R, json={**ok, "seen_hash": "0" * 32}, headers=H["sch"]).status_code == 409
    assert client.post(R, json={**ok, "verdict": "corrected", "sentences": ["w1954 " + chr(0x627)]},
                       headers=H["sch"]).status_code == 422
    assert json.loads((tmp_path / "g54_answers.json").read_text(encoding="utf-8"))["answers"][0]["reviews"] == []
    fixed = "Patience in hardship brings reward, as the approved explanation says."
    r = client.post(R, json={**ok, "verdict": "corrected", "sentences": [fixed]}, headers=H["sch"])
    assert r.status_code == 200, r.text[:300]
    v = r.json()
    assert [x["version"] for x in v["versions"]] == [1, 2] and v["versions"][0]["sentences"] == b["sentences"]
    assert v["sentences"][0]["text"] == fixed and v["sentences"][0]["by"] == "the scholar, typed"
    assert client.post(R, json=ok, headers=H["sch"]).status_code == 409, "a review on a version no longer shown"
    r = client.post(R, json={**ok, "seen_hash": v["body_hash"]}, headers=H["sch"])
    assert r.status_code == 200 and len(r.json()["reviews"]) == 2
    mine = client.get(f"{A}/answers/{aid}", headers=H["la"]).json()
    assert mine["reviewed"] and all("Made-up Scholar SCH" in x["said"] and re.search(r"\d{4}-\d\d-\d\d", x["said"])
                                    for x in mine["reviews"]), mine["reviews"]
    assert [x["version"] for x in mine["versions"]] == [1, 2]
    assert client.get(f"{A}/answers/{aid}", headers=H["lb"]).status_code == 404
    #  review 2 of G54: the administrator does not read AI answers (not the asker, not on the roster), and the record-id
    #  census says so
    from agentic_core import route_inventory
    assert client.get(f"{A}/answers/{aid}", headers=H["adm"]).status_code in (404, 423)
    assert aid not in json.dumps(client.get(f"{A}/answers", headers=H["adm"]).json())
    assert "and the administrator;" not in route_inventory.KINDS["answer_id"][1], route_inventory.KINDS["answer_id"]
    assert [x["id"] for x in client.get(f"{A}/answers", headers=H["lb"]).json()["answers"]] == []
    assert aid in [x["id"] for x in client.get(f"{A}/answers", headers=H["sch"]).json()["answers"]]
    assert answers.VERDICTS == ("agrees", "corrected", "does_not_agree") and draft.SPOT_CHECK


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1955 (P6.17 clause 6) - THE CHILD'S FORM, BEHIND THE GUARDIAN'S SWITCH, NOTHING KEPT
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_w1955_the_childs_form_in_a_childs_words_behind_the_guardians_switch_learning_topics_only_nothing_kept(
        client, monkeypatch, tmp_path):
    """K1 TOLD AT SIGN-UP: the guardian's notice says built and not answering yet (no type calibrated), never "coming";
    the child is told so in a child's words. K2 CALIBRATED: a learning question is answered with the child's label and
    its sources; a personal question is sent to "your teacher or your parent or guardian"; a grown-up topic likewise; an
    unsupported draft is not shown; nothing the child asked or was answered is kept. K3 THE SWITCH: off, the next
    question is refused in the child's words and the form is never reached; on again, answered."""
    from agentic_core.auth import child_accounts as ca
    from agentic_core.religious_domain.ask_scholar import draft
    sr, N, H, planted, qag = _world(client, monkeypatch, tmp_path)
    ch, gd = H["ch"], H["rv"]
    assert ch, "the made-up child could not sign in"

    #  K1
    kid = next(c for c in client.get(f"{CH}/guardian", headers=gd).json()["children"] if c["child"] == N["ch"])
    notice = {n["feature"]: n for n in kid["notice"]}
    assert notice["ask_a_scholar"]["now"] == draft.GUARDIAN_NOT_READY and "Coming" not in notice["ask_a_scholar"]["now"]
    learn = {f["id"]: f for f in client.get(f"{CH}/home", headers=ch).json()["learning"]}
    assert (learn["ask_a_scholar"]["coming"], learn["ask_a_scholar"]["said"]) == (False, draft.CHILD_NOT_READY)
    a = client.post(f"{CH}/ask", json={"question": QUESTION}, headers=ch).json()
    assert (a["answered"], a["said"], a["kept"]) == (False, draft.CHILD_NOT_READY, False), a
    assert planted["prompts"] == []

    #  K2
    _calibrate(monkeypatch, tmp_path, _set())
    before = (tmp_path / "g54_answers.json").exists()
    a = client.post(f"{CH}/ask", json={"question": QUESTION}, headers=ch).json()
    assert (a["answered"], a["kept"]) == (True, False) and [s["text"] for s in a["sentences"]] == [
        "Patience in hardship brings reward.", "Patience is praised as a virtue."], a
    assert a["ai_label"]["child_label"] == a["label"] and "computer" in a["label"].lower(), a
    for q, said in (("Why do we pray at home?", ca.PERSONAL), ("What is a divorce?", draft.CHILD_GROWN_UP)):
        a = client.post(f"{CH}/ask", json={"question": q}, headers=ch).json()
        assert (a["answered"], a["said"]) == (False, said) and ca.ASK_WORDS in said, (q, a)
    planted["text"] = "Patience brings wealth [E1]."
    a = client.post(f"{CH}/ask", json={"question": QUESTION}, headers=ch).json()
    assert (a["answered"], a["said"]) == (False, draft.CHILD_BLOCKED), a
    assert (tmp_path / "g54_answers.json").exists() == before, "K2: a child's question or answer was kept"
    #  review 1 (G54): H22 holds the child's form too: a child not made up (once H24 is released) is not answered
    #  while H22 is held, and no model is asked
    import asyncio
    real = {"username": "g54-real-child", "child": {"synthetic": False, "display_name": "x"}}
    n = len(planted["prompts"])
    a = asyncio.run(draft.child_answer(real, QUESTION))
    assert (a["answered"], a["said"], a["kept"]) == (False, draft.CHILD_NOT_READY, False), a
    assert len(planted["prompts"]) == n, "K2: a model was asked for a real child while H22 is held"

    #  K3
    sw = f"{CH}/guardian/{N['ch']}/feature/ask_a_scholar"
    assert client.post(sw, headers=ch, json={"on": False}).status_code == 403
    assert client.post(sw, headers=gd, json={"on": False}).json()["features"]["ask_a_scholar"]["on"] is False

    def _never(*_a, **_k):
        raise AssertionError("K3: the child's form was reached with the guardian's switch off")
    monkeypatch.setitem(ca.SEAMS, "ask_a_scholar", _never)
    a = client.post(f"{CH}/ask", json={"question": QUESTION}, headers=ch).json()
    assert (a["answered"], a["said"]) == (False, ca.SWITCHED_OFF_CHILD), a
    monkeypatch.setitem(ca.SEAMS, "ask_a_scholar", draft.child_answer)
    planted["text"] = GOOD
    assert client.post(sw, headers=gd, json={"on": True}).json()["features"]["ask_a_scholar"]["on"] is True
    assert client.post(f"{CH}/ask", json={"question": QUESTION}, headers=ch).json()["answered"] is True


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  G54 - THE HOLD, THE FILES AND THE RECORDS
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_g54_hold_files_and_records_say_what_was_built_and_what_stays_held():
    """R1 H22 built, a gate at the package, unreleased, ON for review accounts only; R2 the round's files: no Arabic, no
    invisible character, no switch set; no network module and no model call outside draft.py's one gateway call; R3 the
    study companion now says Ask a Scholar is built and held, and the child accounts no longer say it is coming."""
    from agentic_core.religious_domain.composed_text import VOICE_ARABIC_RE
    from agentic_core.religious_domain.study_companion import companion as co
    h = {r["id"]: r for r in json.loads(_src("docs/HOLDS_REGISTER.json"))["holds"]}["H22"]
    assert (h["built"], h["how"], h["released_on"], h["opens_for_review_accounts"]) == (True, "gate", None, True), h
    assert "G54" in h["built_by"] and "AskAScholarAI.tsx" in h["site"]["asked_by"] and "never a gate" in h["review_note"]
    for rel in NEW:
        t = _src(rel)
        assert not VOICE_ARABIC_RE.search(unicodedata.normalize("NFKC", t)), ("R2: Arabic typed", rel)
        assert not any(unicodedata.category(ch) == "Cf" for ch in t), ("R2: an invisible character", rel)
        assert not re.search(r"(" + "|".join(FIVE) + r")\w*\W{0,4}[=:]\s*[\"']?(1|true|True|yes|on)\b", t), rel
        mods = set()
        for node in ast.walk(ast.parse(t)):
            if isinstance(node, ast.Import):
                mods |= {a.name for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                mods.add(node.module or "")
        assert not [m for m in mods if m.split(".")[0] in ("httpx", "requests", "urllib", "socket", "aiohttp",
                                                           "subprocess")], (rel, mods)
        if not rel.endswith("draft.py"):
            assert "agentic_core.ai.gateway" not in mods and "gateway.query" not in t, rel
    assert _src(PKG + "draft.py").count("gateway.query_meta(") == 1
    said = co.routed_to_scholar()
    assert said["built"] is True and co.ASK_HELD in said["said"] and co.ASK_NOT_OPEN not in said["said"]
    assert "W1954-W1955) has not landed" not in json.dumps(json.loads(_src("docs/HOLDS_REGISTER.json")))
