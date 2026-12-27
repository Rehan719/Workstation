"""G184 review 1 - the Uthmani text does not come back by a way round: a device's offline copy, a scholar whose role has ended,
the list of a person's kept questions, or the recall store. The words are the made-up file's of test_g184_pinned_quran.py."""
from __future__ import annotations

from test_g184_pinned_quran import KEPT, MINE, Q, REL, ROUTES, _name, _publisher, client, people, place  # noqa: F401

NO_STORE = "no-store"
COMPOSED = "g184 words a model composed about the verse"


def test_g184r1_no_answer_with_the_text_may_be_kept_until_a_scholar_confirms_it(people, place):
    """L1 every answer that public/sw.js would keep, for a reader the text is open to and for one refused, is marked no-store
    while no scholar has confirmed the file, and the offer says that no text is kept. L2 once confirmed the text may be
    kept, as before."""
    from agentic_core.religious_domain import api as rd, pinned_text as pt
    place.keep("suwar_index", _publisher("/surah"))
    place.keep("ayah_full_112_2_quran-simple", _publisher("/ayah/112:2/quran-simple", KEPT))
    urls = (f"{Q}/surah/112", f"{Q}/ayah/112/2", f"{Q}/ayah/112/2?edition=quran-uthmani", f"{Q}/ayah/112/2?edition=quran-simple",
            f"{Q}/suwar")
    for who in ("owner", "signed_up", None):
        for url in urls:
            assert people.ask(who, "GET", url).headers.get("cache-control") == NO_STORE, (who, url)
    assert rd._offline_said() == rd.OFFLINE_SAID + rd.OFFLINE_NOT_YET
    people.sr.add_scholar("g184-scholar", "Made-up scholar", "made up", "the Owner")
    pt.submit_for_review()
    assert people.confirm().status_code == 200
    for url in urls:
        r = people.ask("signed_up", "GET", url)
        if "quran-simple" in url:                  # CHANGED ON PURPOSE (2026-12-27): the file's yes opens no other edition
            assert (r.status_code, r.json()) == (423, {"detail": pt.HELD_OTHER}) and r.headers.get("cache-control") == NO_STORE
            continue
        assert r.status_code == 200 and "cache-control" not in r.headers, url
    assert rd._offline_said() == rd.OFFLINE_SAID


def test_g184r1_no_other_arabic_edition_answers_for_a_text_that_is_held(people, place):
    """L1 with whole older copies of the simple editions kept and the setting that would ask for them on, a reader the text is
    held from gets no verse of them, only a sentence that is true of that edition, and nobody is asked. L2 the preview's
    readers have them as before, and a translation of the meanings is not held. L3 with no file pinned, as before."""
    from agentic_core.religious_domain import pinned_text as pt
    for ed in ("quran-simple", "quran-simple-enhanced"):
        place.keep(f"surah_112_{ed}", _publisher(f"/surah/112/{ed}", KEPT))
        place.keep(f"ayah_full_112_2_{ed}", _publisher(f"/ayah/112:2/{ed}", KEPT))
    urls = [f"{Q}/{what}?edition={ed}" for what in ("surah/112", "ayah/112/2") for ed in ("quran-simple", "quran-simple-enhanced")]
    for who in ("signed_up", "tester", "revoked", "child", None):
        for url in urls:
            r = people.ask(who, "GET", url)
            assert (r.status_code, r.json()) == (423, {"detail": pt.HELD_OTHER}), (who, url, r.text[:200])
    assert place.asked == []
    for url in urls:
        assert KEPT in people.ask("owner", "GET", url).text, url
    people.ask(None, "GET", f"{Q}/translation/112/2")
    assert place.asked and "/en." in place.asked[-1], place.asked
    #  L4 (review 2, the coordinator's word): a scholar's yes to the Uthmani file opens that file and no other edition, nor may
    #  a device keep one; nor does a file that fails its check open them
    people.sr.add_scholar("g184-scholar", "Made-up scholar", "made up", "the Owner")
    assert pt.submit_for_review() and people.confirm().status_code == 200
    assert people.ask("signed_up", "GET", f"{Q}/ayah/112/2").status_code == 200
    for url in urls:
        r = people.ask("signed_up", "GET", url)
        assert (r.status_code, r.json()) == (423, {"detail": pt.HELD_OTHER}), (url, r.text[:200])
        r = people.ask("owner", "GET", url)
        assert KEPT in r.text and r.headers.get("cache-control") == NO_STORE, url
    (place.root / REL).write_bytes(b"1|1|short")
    assert people.ask("signed_up", "GET", urls[0]).json() == {"detail": pt.HELD_OTHER}
    place.row()["dataset_pins"] = {}
    place.write()
    assert KEPT in people.ask(None, "GET", urls[0]).text


def test_g184r1_every_answer_with_a_verse_of_the_file_says_that_no_scholar_has_confirmed_it(people):
    """L1 each route's answer that carries words of the file carries the sentence too (the written recall's did not)."""
    from agentic_core.religious_domain import pinned_text as pt
    for name, (method, url, body) in ROUTES.items():
        r = people.ask("adult", method, url, body)
        assert r.status_code == 200 and pt.NOT_CONFIRMED in r.text, (name, r.text[:200])


def test_g184r1_the_confirmation_ends_with_the_scholars_role_and_does_not_come_back_with_it(people, place):
    """L1 the one scholar taken off the roster, with another still on it: the text closes to everybody it had opened to. L2 put
    back on the roster, it stays closed until they decide again. L3 another scholar's own approval opens it. L4 a record of
    the retired that cannot be read whole confirms nothing."""
    from agentic_core.religious_domain import pinned_text as pt
    sr = people.sr
    for k in ("scholar", "person"):
        sr.add_scholar(_name(k), f"Made-up {k}", "made up", "the Owner")
    pt.submit_for_review()

    def status():
        r = people.ask("signed_up", "GET", f"{Q}/ayah/112/2")
        assert (MINE in r.text) is (r.status_code == 200) and KEPT not in r.text
        return r.status_code
    assert status() == 423 and people.confirm().status_code == 200 and status() == 200
    assert sr.retire_scholar("g184-scholar", "made-up reason", "the Owner")
    assert status() == 423 and pt.note() == pt.NOT_CONFIRMED
    sr.add_scholar("g184-scholar", "Made-up scholar", "made up", "the Owner")
    assert status() == 423
    assert people.confirm("person").status_code == 200 and status() == 200
    with place.mp.context() as m:
        m.setattr(sr, "retired", lambda: (_ for _ in ()).throw(OSError("not read whole")))
        assert status() == 423


def test_g184r1_study_notes_show_no_verse_and_no_model_text_through_the_kept_questions_and_recall_keeps_none(
        people, place, monkeypatch, tmp_path):
    """L1 with a model answering, the study notes withhold what it composed, and so does the person's list of kept questions,
    for an administrator and for an account that sign-up made. L2 that list repeats no verse. L3 nothing of the call enters
    the recall store. L4 a text a scholar approved is shown there as on its page. L5 the four other forms of the page the same."""
    from agentic_core.ai import gateway as gw, logger, memory
    from agentic_core.ai.native import orchestrator as o
    from agentic_core.api import religion
    monkeypatch.setattr(logger.interaction_logger, "db_path", str(tmp_path / "kept.db"))
    logger.interaction_logger._init_db()
    seen, recalled = [], []

    async def complete(prompt, **k):
        seen.append(prompt)
        return {"output": f"## Exegesis\n{COMPOSED}", "served_by": "local:made-up", "is_external": False}
    monkeypatch.setattr(o, "complete", complete)
    monkeypatch.setattr(gw.memory, "add_memory", lambda text, **k: recalled.append(text))
    ask = {"surah": 112, "ayah_start": 2, "ayah_end": 2}
    for who in ("owner", "signed_up"):
        r = people.ask(who, "POST", "/api/v1/religion/quran-tafsir", ask)
        assert r.status_code == 200 and COMPOSED not in r.text, (who, r.text[:300])
        assert (MINE in seen[-1]) is (who == "owner")
        k = people.ask(who, "GET", "/api/v1/kept/religion")
        (row,) = k.json()["rows"]
        assert COMPOSED not in k.text and MINE not in k.text and KEPT not in k.text, (who, k.text[:400])
        assert row["answer"] == religion.KEPT_ANSWER and (religion.KEPT_VERSE in row["question"]) is (who == "owner")
        assert "Approach: classical" in row["question"]
    assert recalled == []
    key = r.json()["scholar_review"]["content_key"]
    people.sr.add_scholar("g184-scholar", "Made-up scholar", "made up", "the Owner")
    rec = people.sr._load(people.sr._review_path())[key]
    assert people.sr.decide(key, "g184-scholar", True, seen_hash=rec["body_hash"])["ok"] is True
    assert COMPOSED in people.ask("signed_up", "POST", "/api/v1/religion/quran-tafsir", ask).json()["tafsir"]
    assert COMPOSED in people.ask("signed_up", "GET", "/api/v1/kept/religion").text
    #  L5 - each form's row, by the name the scholars' queue has it under
    import re
    import inspect
    src = inspect.getsource(religion)
    queued = set(re.findall(r'_scholar_gated\(\s*"([a-z-]+)"', src))
    logged = set(re.findall(r'ai_text\(prompt, "(religion_[a-z]+)"', src))
    assert queued == set(religion._GATED_AS.values()) and logged == set(religion._GATED_AS), (queued, logged)
    for agent in logged - {"religion_tafsir"}:
        assert religion.kept_for_reading(agent, "asked", COMPOSED) == ("asked", religion.KEPT_ANSWER)
    refused = "[CONSTITUTIONAL REFUSAL] made up"
    assert religion.kept_for_reading("religion_fiqh", "asked", refused) == ("asked", refused)


def test_g184r1_with_the_outside_switch_on_the_study_notes_prompt_is_sent_to_nobody(people, place, monkeypatch):
    """L1 with the Owner's outside switch on and a key for each provider present, the study notes' call declares no class, so the
    rule of what may leave refuses every provider, and the composed text is not offered. No request is made."""
    from agentic_core.ai import data_class as dc
    monkeypatch.setenv("AI_ALLOW_" + "EXTERNAL", "true")
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.setenv(k, "made-up")
    real, said = dc.preflight, []
    monkeypatch.setattr(dc, "preflight", lambda p, c=None, **k: said.append(real(p, c, **k)) or said[-1])
    r = people.ask("owner", "POST", "/api/v1/religion/quran-tafsir", {"surah": 112, "ayah_start": 2, "ayah_end": 2})
    assert said and not [x for x in said if x["send"]], said
    assert r.status_code == 503 and MINE not in r.text, (r.status_code, r.text[:300])
