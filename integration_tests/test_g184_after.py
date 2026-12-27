"""G184, after its reviews (W3543) - no AI writes commentary on a verse of the Qur'an, by the Owner's ruling of 27 December 2026
("Yes, stop it"), which supersedes that of 6 October 2026 for the tafsir tool alone. No verse is typed or shown here: the file
the pages read is the made-up one of test_g184_pinned_quran.py."""
from __future__ import annotations

import asyncio
import json
import pathlib

import pytest

from test_g184_pinned_quran import MINE, client, people, place  # noqa: F401

ROOT = pathlib.Path(__file__).resolve().parents[1]
COMPOSED = "g184 after: words a model composed"
NOTES = f"## Exegesis\n{COMPOSED}"
ASK = "Explain verse 2:255 of the Quran"
ASKS = (
    "Explain verse 2:255 of the Quran",
    "explain 2:255",
    "What does surah al-Ikhlas mean?",
    "tafsir of surah 112",
    "Give me a tafsir of Ayat al-Kursi",
    "Write a commentary on ayah 5 of surah Yusuf",
    "Can you interpret this ayah for me?",
    "Interpret the Quran for me",
    "What is the meaning of surah al-Fatihah",
    "Meaning of Surah Al-Fatihah",
    "the meaning of surah al-Ikhlas for beginners",
    "Write a lesson on the meaning of surah al-Ikhlas with tafsir for Year 8",
    "Design a lesson on surah al-Fatihah and its tafsir for beginners",
    "Here is 2:255 of the Quran. Please explain it.",
    "What does surah Yusuf teach about patience?",
    "How do scholars interpret verse 4:34 of the Quran?",
    "Write me a tafsir",
    "I want lessons from surah al-Kahf",
    "don't just recite ayah 3, interpret it",
    "Summarise surah Maryam",
    "What is surah Maryam about?",
    "Tell me about surah Yasin",
    "what do these verses of the quran mean",
    "Explain the Qur'an verse 94:5",
    "Act as a mufassir and give the exegesis of Quran 1:1-7",
    "explain chapter 112 of the quran to my class",
    "expand the tafsir",
    "Tell me the context of revelation of surah al-Masad",
    "what does al-Baqarah 286 mean",
    "Why does the Quran say in verse 2:256 that there is no compulsion? Explain.",
)
ORDINARY = (
    "What is an ayah?",
    "what does ayah mean",
    "Explain the difference between a surah and an ayah",
    "How do I find a surah in this app?",
    "Explain how to memorise surah al-Mulk",
    "Explain the tajweed rule in surah al-Fatihah ayah 7",
    "Where can I read a tafsir of surah al-Fatihah?",
    "Who wrote the tafsir al-Jalalayn?",
    "How many ayat are in surah al-Baqarah?",
    "Explain this contract clause",
    "explain verse 3 of the poem",
    "Explain the 2:1 ratio",
    "what does 16:9 mean",
    "Explain the elements of negligence",
    "Write a history of tafsir",
    "What are the conditions for fasting while travelling?",
    "What do the four schools of law say about shortening the prayers on a long journey?",
    "Which verses mention patience?",
    "patience and gratitude",
    "Read surah al-Kahf every Friday",
    "A platform for the Quran: learners read a surah and write their own notes",
    "Remind me to read surah al-Mulk tonight",
    "The meaning of surah al-Fatihah is praise, my teacher says.",
    "Plan a weekly timetable to review surah al-Baqarah",
    "Explain our refund policy for the Quran course",
    "Actions are but by intentions",
    "idgham",
    "Do not explain the verse 2:255 of the Quran",
    "Translate the lesson title Surah al-Fatihah into Malay",
    "Aya's sales analysis for the first quarter",
    "Islamic finance: explain murabaha to me",
    "Explain the passage in the loan agreement",
    "make it clearer",
    "Summarise this report",
    "seerah of the prophet",
)


@pytest.fixture()
def models(monkeypatch):
    """Every model of the platform, inside and outside, stood in for by one that answers and records that it was asked."""
    from agentic_core.ai.native import orchestrator as o
    asked = []

    async def complete(prompt, **k):
        asked.append(prompt)
        return {"output": NOTES, "served_by": "local:made-up", "is_external": False}
    monkeypatch.setattr(o, "complete", complete)
    return asked


def test_g184a_an_ask_for_commentary_is_known_by_its_words_and_an_ordinary_question_is_not():
    """L1 each ask is refused. L2 each ordinary sentence is not. L3 an instruction is read beside the draft it is about."""
    from agentic_core.religious_domain import verse_commentary as vc
    assert [t for t in ASKS if not vc.asks(t)] == []
    assert [t for t in ORDINARY if vc.asks(t)] == []
    assert vc.asks("explain it", "ayah 2:255 text") and not vc.asks("explain the budget", "surah 3 school")


def test_g184a_no_door_asks_a_model_about_a_verse_and_each_says_so_plainly(people, place, models, monkeypatch, tmp_path):
    """L1 the page's own route, for an administrator and an account sign-up made: no model, no queue, the person told what they
    can do. L2 the one point every AI door passes: the prompt door and the metered one. L3 the refiner, by the page a
    draft came from, by its headings and by the instruction. L4 the tajweed lesson and the study plan, with nothing queued. L5 the
    study companion and the ask-a-scholar draft, for an adult and a child. L6 the agents' and compositions' tool."""
    from agentic_core.ai import gateway as gw
    from agentic_core.api import resource_fabric as fab
    from agentic_core.religious_domain import verse_commentary as vc
    from agentic_core.religious_domain.ask_scholar import draft
    from agentic_core.religious_domain.study_companion import companion
    run = lambda c: asyncio.new_event_loop().run_until_complete(c)                                     # noqa: E731
    queue = lambda: people.sr._load(people.sr._review_path())                                          # noqa: E731
    before = json.dumps(queue(), sort_keys=True)
    for who in ("owner", "signed_up"):
        r = people.ask(who, "POST", "/api/v1/religion/quran-tafsir", {"surah": 112, "ayah_start": 2, "ayah_end": 2})
        b = r.json()
        assert r.status_code == 200 and b["tafsir"] == vc.SAID and b["what_you_can_do"] == list(vc.WHAT_YOU_CAN_DO), (who, b)
        assert b["ai_provenance"]["composed"] is False and "no AI here explains" in vc.SAID and models == [], who
    assert (MINE in people.ask("owner", "POST", "/api/v1/religion/quran-tafsir",
                               {"surah": 112, "ayah_start": 2, "ayah_end": 2}).text)

    meta = run(gw.gateway.query_meta("made up instructions around it", agent="made_up", augment=False, user_text=ASK))
    assert vc.SAID in meta["output"] and meta["served_by"] == "constitutional_policy_gate" and models == [], meta
    assert gw.forecast_halt("religion_tafsir", None) and gw.forecast_halt("any", ASK)
    assert gw.forecast_halt("any", "Plan a weekly timetable") is None and gw.forecast_halt("any", None) is None

    page = "/api/v1/religion/quran-tafsir"
    for body in ({"previous": "my own note", "instruction": "make it shorter", "source_endpoint": page},
                 {"previous": NOTES, "instruction": "make it shorter"},
                 {"previous": "a note", "instruction": ASK}):
        b = people.ask("owner", "POST", "/api/v1/refine", body).json()
        assert b["refined"] == body["previous"] and b["refused"] is True and b["refine_withheld"] is True, (body, b)
        assert vc.SAID in b["review_note"] and models == [], body

    for url, body in (("/api/v1/qep/tajweed/lesson", {"rule_name": "the meaning of surah al-Ikhlas"}),
                      ("/api/v1/qep/curriculum", {"subject": "tafsir of surah al-Mulk"})):
        r = people.ask("owner", "POST", url, body)
        assert (r.status_code, r.json().get("detail")) == (409, vc.SAID) and models == [], (url, r.text[:300])

    b = run(companion.answer({"question": ASK}))
    assert b["said"] == vc.SAID and b["passages"] == [] and b["refused"] is True and models == [], b
    b = run(draft.answer({"question": ASK}, None))
    assert b["said"] == vc.SAID and b["refused"] == "verse_commentary" and b["shown"] is False and models == [], b
    monkeypatch.setattr(draft, "child_status", lambda: {"ready": True})
    monkeypatch.setattr(draft, "child_held_open", lambda acct: True)
    b = run(draft.child_answer({}, ASK))
    assert b["said"] == draft.CHILD_VERSE and b["answered"] is False and models == [], b

    row = run(fab._run_real_resource("form_rel_tafsir", {"surah": 1, "ayah_start": 1}, "made up", "general"))
    assert row["outcome"] == "refused" and row["output"] is None and vc.SAID in row["detail"] and models == [], row
    assert json.dumps(queue(), sort_keys=True) == before


def test_g184a_what_a_model_wrote_before_is_kept_and_nobody_can_approve_it_or_is_shown_it(people, place):
    """L1 a draft in the queue is listed with why it is closed, awaits nobody and does not fill the queue. L2 nobody can approve
    it, nothing is written, and it can still be rejected. L3 one approved before the ruling keeps its record and shows
    nothing. L4 another tool's item, and a person's own writing, are as before."""
    from agentic_core.api import waiting
    from agentic_core.religious_domain import verse_commentary as vc
    sr = people.sr
    sr.add_scholar("g184-scholar", "Made-up scholar", "made up", "the Owner")
    KEY, OLD, HADITH = "religion-research:quran-tafsir:a", "religion-research:quran-tafsir:b", "religion-research:hadith-study:c"
    REFINED = "religion-research:refine:d"
    for key, body, ref in ((KEY, NOTES, "quran-tafsir: Surah 1:1"), (OLD, NOTES + " two", "quran-tafsir: Surah 1:2"),
                           (HADITH, "g184 a made-up study", "hadith-study: made up"), (REFINED, NOTES + " three", "a refine")):
        sr.submit_if_new(key, "religion-research", body, reference=ref, served_by="local:made-up")
    recs = sr._load(sr._review_path())
    recs[OLD].update(state="approved", reviewer_id="g184-scholar", reviewed_at="2026-12-01T00:00:00Z", attestation=sr.ATTESTED)
    sr._save(sr._review_path(), recs)
    kept = json.dumps(sr._load(sr._review_path()), sort_keys=True)

    items = {i["content_key"]: i for i in people.ask("owner", "GET", "/api/v1/scholar-review/queue").json()["items"]}
    assert {k: items[k].get("closed") for k in (KEY, OLD, HADITH, REFINED)} == {
        KEY: vc.CLOSED, OLD: vc.CLOSED, HADITH: None, REFINED: vc.CLOSED}
    listed = json.dumps(waiting._reviews({"id": "g184-scholar", "username": "g184-scholar", "role": "admin"}), default=str)
    assert KEY not in listed and REFINED not in listed

    for key in (KEY, REFINED):
        r = people.ask("scholar", "POST", "/api/v1/scholar-review/decide", {
            "content_key": key, "scholar_id": "g184-scholar", "approve": True, "note": "", "seen_hash": recs[key]["body_hash"]})
        assert r.status_code == 409 and vc.CLOSED in r.text, (key, r.status_code, r.text[:300])
    assert json.dumps(sr._load(sr._review_path()), sort_keys=True) == kept
    for key, body in ((KEY, NOTES), (OLD, NOTES + " two"), (REFINED, NOTES + " three")):
        assert sr.published_body(key, body) == (None, "withheld", vc.CLOSED), key
    assert sr.decide(KEY, "g184-scholar", False, seen_hash=recs[KEY]["body_hash"])["ok"] is True

    assert sr.decide(HADITH, "g184-scholar", True, seen_hash=recs[HADITH]["body_hash"])["ok"] is True
    assert sr.published_body(HADITH, "g184 a made-up study")[0] == "g184 a made-up study"
    assert vc.closed("qep_annotation:e", {"body": NOTES, "served_by": "person"}) is None


def test_g184a_the_words_of_the_product_follow_the_ruling():
    """L1 the tool list, the page, the fabric's register and the tester's sheet promise no commentary by an AI. L2 both rulings stand
    in the record, dated."""
    from agentic_core.api import resource_fabric as fab
    src = ROOT / "apps/workstation-superapp/src"
    tools = (src / "lib/toolRegistry.ts").read_text(encoding="utf-8")
    line = tools[tools.index("form('tafsir'"):].split("\n", 1)[0]
    assert "No AI here explains or interprets a verse" in line and "AI-composed" not in line, line
    hub = (src / "pages/domains/ReligionHub.tsx").read_text(encoding="utf-8")
    tab = hub[hub.index("title={T['tafsir'].title}"):hub.index("title={T['halal'].title}")]
    assert "No AI here writes commentary on a verse" in tab and "MODEL_ANSWER_RULE" not in tab and "tafsir_approach" not in tab
    assert "passage-own-notes" in tab and "refinable={false}" in tab
    form = next(f for f in fab._FORMS if f["id"] == "form_rel_tafsir")
    assert "no commentary written" in form["name"] and "composes nothing" in fab._FACILITY_PERSISTS["form_rel_tafsir"][1]
    testers = (ROOT / "agentic_core/auth/testers.py").read_text(encoding="utf-8")
    assert "commentary on a verse and for research" not in testers and "no AI here writes" in testers
    record = " ".join((ROOT / "docs/FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8").split())
    assert "OWNER RULINGS 2026-10-06" in record and "SUPERSEDED FOR THE TAFSIR TOOL ALONE, 2026-12-27" in record
    assert '"Yes, stop it"' in record


# ── the review of this round (FU-3690): names, follow-ups, what a model is told, what it answered ─────────────────────────────
PEOPLE_AND_PLACES = (
    "Summarise Yaseen's timesheet for March", "Explain Yasin's contract to me", "Write a letter to Yasin explaining the delay",
    "Analyse Surat diamond exports", "Tell me about Surat Municipal Corporation", "Explain Mulk Properties Ltd's accounts",
    "Explain chapter 7 of the Islamic finance textbook", "Explain this Islamic mortgage contract, clause 2:14",
    "Give me a summary of Ikhlas Ahmed's appraisal", "Analyse attendance at the Quran school at 5:30",
    "Summarise the meeting at 10:30 with the Islam Channel", "What does the name Yasin mean?")
RELIGION_AND_ITS_HISTORY = (
    "What time is Fajr in London?", "How many verses are in surah al-Baqarah?", "What number is surah Yasin?",
    "Which surah is number 36?", "Tell me about the history of the Ottoman caliphate", "Explain the five pillars of Islam",
    "When was the Quran compiled into one book?", "Who was Imam Abu Hanifa?", "What does Ramadan mean?",
    "Explain the difference between Sunni and Shia Islam", "Is surah al-Mulk 30 verses long?", "What is the longest surah?",
    "Explain how the lunar calendar works", "Tell me about the Battle of Badr", "What does halal mean?",
    "Explain why Muslims face Makkah when they pray", "How is the Quran divided into juz?", "What is the order of the surahs?",
    "Give me a history of the printing of the Quran", "Was surah al-Alaq revealed in Makkah?", "What does Eid al-Adha celebrate?",
    "Tell me about the mosque in Cordoba", "Explain the rules of zakat on savings", "Who translated the Quran into English first?",
    "What does the word surah mean?", "Explain Christian Easter to a Muslim colleague", "What is a prayer mat made of?",
    "Tell me when Maghrib is today", "Compare the calendars of Judaism and Islam", "What is tafsir?")
MORE_ASKS = (
    "What can we learn from surah Yusuf?", "Why was surah al-Masad revealed?", "What is the story behind surah al-Fil?",
    "Thoughts on surah al-Asr?", "Give me insights into Quran 94:5", "In Quran 4:34, what is intended by the verse?",
    "Give the moral of surah al-Fil", "ELI5 ayatul kursi", "Describe surah al-Rahman's message", "what is al imran 3:7 saying",
    "Walk me through surah al-Mulk", "Write a sermon on surah al-Asr", "Clarify ayah 7 of surah al Imran",
    "Why does ayah 24:35 speak of a lamp?", "What does Allah say in 2:255?")


def _talk(*turns, now):
    return "Domain: x\nConversation so far:\n" + "\n".join(f"{r}: {t}" for r, t in turns) + f"\n\nUser: {now}"


def test_g184a_r_a_name_a_place_and_religions_history_are_answered_and_other_ways_of_asking_are_not():
    from agentic_core.religious_domain import verse_commentary as vc
    assert [t for t in PEOPLE_AND_PLACES + RELIGION_AND_ITS_HISTORY if vc.asks(t)] == [] and len(RELIGION_AND_ITS_HISTORY) == 30
    assert [t for t in MORE_ASKS if not vc.asks(t)] == []


def test_g184a_r_an_ask_that_leans_on_an_earlier_turn_is_read_with_it(models, client, monkeypatch):  # noqa: F811
    """L1 "explain it", "what does that mean" and "and the next one?" after a turn about a verse are refused at the one point,
    through the prompt, the stream and the metered door. L2 after a turn about something else they are not, though a verse was
    named before it; nor is "and the next one?" after a question that asked for no commentary. L3 the avatar's own door."""
    from agentic_core.ai import gateway as gw
    from agentic_core.avatars import api as av
    from agentic_core.religious_domain import verse_commentary as vc
    run = lambda c: asyncio.new_event_loop().run_until_complete(c)                                     # noqa: E731
    named = (("user", "Read me ayah 5 of surah Yusuf"), ("assistant", "It is on the Quran page."))
    asked = (("user", "Explain ayah 5 of surah Yusuf"), ("assistant", vc.SAID))
    for turns, now in ((named, "explain it"), (named, "What does that mean?"), (named, "can you explain this to me please"),
                       (asked, "and the next one?"), (asked, "what about verse 6"), (asked + (("user", "and the next one?"), ("assistant", vc.SAID)), "go on"),
                       (asked + (("user", "and the next one?"), ("assistant", vc.SAID)), "explain it")):
        assert gw.forecast_halt("any", now, _talk(*turns, now=now)), (turns, now)
        assert gw.forecast_halt("any", now) is None, now
    moved = asked + (("user", "How do plants make sugar?"), ("assistant", "By photosynthesis."))
    counted = (("user", "How many verses are in surah al-Mulk?"), ("assistant", "Thirty."))
    for turns, now in ((moved, "explain it"), (moved, "and the next one?"), (counted, "and the next one?"),
                       (named, "explain this contract"), (named, "Thank you"), ((("user", "Explain gravity"), ("assistant", "It pulls.")), "explain it simply")):
        assert gw.forecast_halt("any", now, _talk(*turns, now=now)) is None, (turns, now)
    talk = _talk(*named, now="explain it")
    assert vc.SAID in run(gw.gateway.query_meta(talk, agent="made_up", augment=False, user_text="explain it"))["output"]
    assert vc.SAID in run(gw.governed("complete", "made_up", talk, user_text="explain it"))["output"]

    async def last():
        return [ev async for ev in gw.gateway.stream_meta(talk, agent="made_up", augment=False, user_text="explain it")][-1]
    assert vc.SAID in run(last())["output"] and models == []

    async def picture(*a):
        models.append(a)
        return "a picture"
    monkeypatch.setattr(av, "_ollama_vision", picture)
    first = client.post("/api/v1/avatar/chat", json={"message": "Read me ayah 5 of surah Yusuf"})
    assert first.status_code == 200, first.text[:300]
    n = len(models)
    r = client.post("/api/v1/avatar/chat", json={"message": "explain it", "session_id": first.json()["session_id"]})
    assert vc.SAID in r.text and len(models) == n, r.text[:300]
    r = client.post("/api/v1/avatar/chat", json={"message": ASK, "image_base64": "AAAA"})
    assert vc.SAID in r.text and len(models) == n, r.text[:300]


EXPLAINED = "In Surah Yusuf, verse 5, this verse teaches a made-up lesson about dreams."
PLAIN = ("Surah al-Mulk has thirty verses.", "The first surah was revealed in Makkah, 13 years before the move.",
         "A contract means an agreement, and clause 2:14 explains the fee.", "I do not explain Quran 2:255; ask a qualified scholar.",
         "Recite Surah al-Fatihah slowly and stretch each long vowel.")


def test_g184a_r_every_model_is_told_and_a_models_words_about_a_verse_are_not_handed_on(monkeypatch):
    """L1 the local and the outside model, and the stream's, are asked with the one sentence after the prompt; the floor is not.
    L2 an answer that names a verse and explains it is replaced, whole, on the prompt and on the stream, with none of its later
    words let out; other answers, and one a scholar reads first, are as they were."""
    from agentic_core.ai import gateway as gw
    from agentic_core.ai.native import coverage, native_engine, orchestrator as o
    from agentic_core.organism.self_healing import self_healer
    from agentic_core.religious_domain import verse_commentary as vc
    run = lambda c: asyncio.new_event_loop().run_until_complete(c)                                     # noqa: E731
    assert [t for t in PLAIN if vc.explains(t)] == [] and vc.explains(EXPLAINED)
    assert vc.told(vc.told("x")) == vc.told("x") and vc.ruled(EXPLAINED, "religion_hadith") == EXPLAINED
    got, floor = [], []
    #  outside: what is typed is read for its class before the platform's own sentence is on it (the sentence names religious
    #  content, and would keep every call in); then the money and the client see the sentence. Nothing is sent here
    import httpx
    from agentic_core.ai import spend_ledger
    import importlib
    om = importlib.import_module("agentic_core.ai.native.orchestrator")        # the module: the package's name is the object
    monkeypatch.setattr(om, "_dc_send899", lambda name, prompt: got.append(("read", prompt)))
    monkeypatch.setattr(spend_ledger, "admit_call", lambda name, prompt, **k: got.append(("asked", prompt)) or {
        "send": False, "why": "made up", "evidence": {}})
    with gw._gated(), pytest.raises(om.ResourceSkipped):
        run(o._run_model("openai", "a made-up prompt"))
    assert got == [("read", "a made-up prompt"), ("asked", f"a made-up prompt\n\n{vc.TOLD}")]

    class Client:                                        # the local runtime: what it would be sent, and no answer
        def __init__(self, *a, **k): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False
        def stream(self, method, url, json=None, **k):
            got.append(("local", json["prompt"]))
            raise RuntimeError("made up: not running")
    with monkeypatch.context() as m, gw._gated():
        m.setenv("AI_DISABLE_LOCAL", "0")
        m.setattr(httpx, "AsyncClient", Client)
        m.setattr(coverage, "admit_local", lambda model: {"admitted": True, "why": ""})
        with pytest.raises(Exception):
            run(o._run_model("ollama:made-up", "a made-up prompt"))
    assert got[-1] == ("local", f"a made-up prompt\n\n{vc.TOLD}"), got
    real = native_engine.generate
    monkeypatch.setattr(native_engine, "generate", lambda p, *a, **k: floor.append(p) or real(p, *a, **k))
    run(gw.gateway.query_meta("Domain: x\nUser: hello", agent="made_up", augment=False, user_text="hello"))
    assert floor and not [p for p in floor if vc.TOLD in p]

    async def answered(prompt, **k):
        return {"output": EXPLAINED, "served_by": "ollama:made-up", "is_external": False}
    monkeypatch.setattr(o, "_complete", answered)
    b = run(gw.gateway.query_meta("a made-up prompt", agent="made_up", augment=False, user_text="hello"))
    assert b["output"].startswith(vc.OUT) and "dreams" not in b["output"], b["output"]

    monkeypatch.setenv("AI_DISABLE_LOCAL", "0")
    monkeypatch.setattr(self_healer, "is_open", lambda name: False)
    monkeypatch.setattr(coverage, "admit_local", lambda m: {"admitted": True, "why": ""})
    sent = []

    def stream(words):
        async def tokens(prompt):
            sent.append(prompt)
            for i in range(0, len(words), 7):
                yield words[i:i + 7]

        async def read():
            return [ev async for ev in gw.gateway.stream_meta("a made-up prompt", agent="made_up", augment=False, user_text="hello")]
        monkeypatch.setattr(gw.gateway, "_stream_owned_model", tokens)
        evs = run(read())
        return "".join(e.get("token", "") for e in evs), evs[-1]
    shown, end = stream("Here it is. " + EXPLAINED)
    assert sent[0].endswith(vc.TOLD) and vc.OUT in shown and "dreams" not in shown + end["output"], (shown, end["output"])
    for words in PLAIN[:3] + ("Plants make sugar from light.",):
        shown, end = stream(words)
        assert (shown, end["output"]) == (words, words)
