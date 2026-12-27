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
