"""G150 (merged round) - THE WORDS: the outward screens keep fewer ordinary words, and nothing protected gets through
(FU-2943); a surah named as a person is, and the curriculum screen reads the bare references (FU-3070); a board post
that may ask for a ruling in words the fixed list does not hold waits for a named person (FU-2933); share-alike text is
shown only with its credit and in a block of its own (FU-2961).

Each list below holds both kinds side by side: what must now be read as ordinary, and the same word in the sense the
screen protects. What words cannot settle is listed too, and stays on the platform. No model is asked by any of it."""
from __future__ import annotations

import json
import pathlib
import re
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_g51_community import C, _bytes, _post, _src, _world  # noqa: E402
from test_mvp_spine import client  # noqa: E402,F401

# ── FU-2943: (ordinary, the protected sense of the same word) ─────────────────────────────────────────────────────────
PAIRS = [
    ("we are bidding on an NHS trust tender", "my father is on a ward at an NHS trust"),
    ("NHS trusts procurement portal registration", "the NHS trusts that treated her"),
    ("an NHS trust framework agreement for cleaning supplies", "the NHS trust framed the letter about my treatment"),
    ("NHS services contract notice for lift repair", "NHS services for my son"),
    ("listed as a supplier by the NHS Supply Chain", "referred by the NHS last week"),
    ("bids sent through the NHS procurement hub", "treatment through the NHS"),
    ("PLEASE SEND THE INVOICE TODAY", "PLEASE SEND SUPPORT FOR LEARNERS"),
    ("DO NOT SEND THE GOODS BEFORE FRIDAY", "DO NOT SEND CHILDREN HOME"),
    ("CAN YOU SEND YOUR PRICE LIST", "CAN YOU SEND PROVISION DETAILS"),
    ("our suppliers send needs lists every month", "suppliers send needs assessments to the school"),
    ("buyers send needs lists before the call", "the school's SEND needs list"),
    ("the business is my baby, and I run it alone", "my baby is asleep"),
    ("This company is our baby.", "the company is my baby's insurer"),
    ("that startup was their baby", "the startup is their baby monitor maker"),
    ("the shop is my baby and my pension", "the shop is my baby sister's favourite"),
    ("the kid from accounting fixed the printer", "the kid from next door is six"),
    ("ask a kid from finance to sign it off", "the kid from accounting class at the school"),
]
#  what no word beside them settles: each is kept on the platform, the safe side
CANNOT_SETTLE = ["moving from the NHS to the private sector", "a job at an NHS trust", "work for NHS services",
                 "THE TEAM WILL SEND IT", "a school run on Montessori lines", "FOR PUPILS WITH SEND THE SCHOOL PLANS",
                 "ACCESS TO SEND THE LAW GIVES"]

#  G150's review - an ordinary phrase with a person beside it: each was let out by a narrowing, and is kept
WITH_A_PERSON = [
    "NHS trust tender for my mother's dialysis chair", "NHS services suppliers stopped my oxygen at home",
    "my drugs come from the NHS supply chain and I am ill", "on the NHS procurement list for a kidney",
    "PLEASE SEND THE TRIBUNAL PAPERS", "PLEASE SEND A DOCTOR", "PLEASE SEND US HELP " + "H" + "E HITS ME",
    "CAN YOU SEND THE EDUCATIONAL PSYCHOLOGIST", "DO NOT SEND THEM BACK TO THEIR FATHER",
    "PLEASE SEND THE INVOICE FOR HER TABLETS", "the shop is my baby, born last May",
    "the company is our baby and she is three weeks old", "the app is my baby so do not hurt her",
    "the kid from accounting is being bullied", "the kid from sales is eleven",
    "the kid from marketing told me their dad hits them", "our kid from marketing days out", "the kid from finance GCSE class"]


def test_g150_review_fu2943_an_ordinary_phrase_beside_a_person_is_kept_as_it_was_before_the_narrowing():
    """Each text is read by a screen, alone and when the person is spoken of in another of the texts sent with it."""
    from agentic_core.ai import data_class as dc
    named = lambda *t: dc.care_health_named(*t) or dc.children_stage_named(*t)
    assert not [t for t in WITH_A_PERSON if not named(t)], [t for t in WITH_A_PERSON if not named(t)]
    for t in WITH_A_PERSON:
        assert dc.domain_class("person_entered", "law", t)["data_class"] is None, t
    assert named("the kid from accounting", "their dad hits them") and named(["NHS supply chain", "I am ill"])


def test_g150_fu2943_each_ordinary_word_goes_and_the_protected_sense_of_the_same_word_is_still_read():
    """FU-2943. W1 every ordinary text is read by neither screen, and its call keeps the class declared; W2 its pair,
    the same word in its care or child sense, is read, as written and in full-width letters where the fold reads them,
    and its class is taken away; W3 what words cannot settle is still kept in; W4 an ordinary phrase clears nothing
    else in the text: beside a care or child word the text is still kept in."""
    from agentic_core.ai import data_class as dc
    named = lambda t: dc.care_health_named(t) or dc.children_stage_named(t)
    assert not [(t, named(t)) for t, _ in PAIRS if named(t)], "W1"
    assert not [t for _, t in PAIRS if not named(t)], ("W2", [t for _, t in PAIRS if not named(t)])
    assert not [t for t in CANNOT_SETTLE if not named(t)], ("W3", [t for t in CANNOT_SETTLE if not named(t)])
    for ordinary, protected in PAIRS:
        #  G181 (2026-12-26), ON PURPOSE: no list names it; the rule after the lists may keep what it cannot place ("we", "my")
        assert dc.domain_class("person_entered", "law", ordinary, named_only=True)["data_class"] == "person_entered", ordinary
        assert dc.domain_class("person_entered", "law", protected)["data_class"] is None, protected
        for also in ("my daughter has asthma", "for the Year 6 class"):
            assert dc.domain_class("person_entered", "law", ordinary + ". " + also)["data_class"] is None, ("W4", ordinary)


# ── FU-3070 ───────────────────────────────────────────────────────────────────────────────────────────────────────────
#  ordinary lesson titles, many naming people whose names are also a surah's
LESSONS = ["Yusuf's bakery: a lesson on fractions", "Maryam Mirzakhani and the geometry of surfaces",
           "Ibrahim and Hana plan a garden", "Muhammad Ali and the Rumble in the Jungle", "Interview with Luqman",
           "The poems of Yunus Emre", "Recite Muhammad Iqbal's poem", "Taha Hussein, writer", "Nur's first day at work",
           "Tin and copper: making bronze", "Muslim 400 families: reading a census", "Dr Bukhari 10:30 in room 4",
           "Karim Al-Nasr on bridge design", "The fall of the Berlin Wall", "Photosynthesis", "Balad: a folk song form",
           "Memorise the seven times table", "Fil and Tariq build a radio", "Shams runs a marathon"]
#  the references the curriculum screen did not read
REFERENCES = ["Al-Fatiha for beginners", "Sahih Bukhari 1:1", "Baqarah, week one", "Bukhari 6018 explained",
              "Maryam 19:16", "Memorise Yusuf", "reciting Maryam by heart", "Memorising Ibrahim, part 2"]


def test_g150_fu3070_the_curriculum_screen_reads_the_bare_references_and_flags_no_ordinary_lesson_title():
    """FU-3070. R1 screen_subject reads named_references: each bare reference is flagged and says what it read; R2 no
    ordinary lesson title is; R3 a surah named as a person is, alone, is still not flagged by either screen (no word
    beside it settles which it is: a scholar's or the Owner's call), and is with "recite" or "memorise" straight before
    it and no surname after it; R4 the external-call screen reads the same."""
    from agentic_core.religious_domain import subject_screen as ss
    for t in REFERENCES:
        r = ss.screen_subject(t)
        assert r["flagged"] and r["matched"], ("R1", t)
        assert ss.screen_religious_content(t)["flagged"], ("R4", t)
    assert not [(t, ss.screen_subject(t)["matched"]) for t in LESSONS if ss.screen_subject(t)["flagged"]], "R2"
    for name in ("Yusuf", "Maryam", "Ibrahim", "Muhammad", "Luqman", "Yunus", "Hud", "Nuh"):
        assert ss.named_references(name) == [], ("R3", name)
        assert ss.named_references(f"I heard {name} recite") == [], ("R3: the person reciting", name)
        assert ss.named_references(f"memorise {name}") and ss.named_references(f"Reciting {name}, slowly"), ("R3", name)


# ── FU-2933 ───────────────────────────────────────────────────────────────────────────────────────────────────────────
#  asks a ruling in words the fixed list does not hold (each is given to a person; nothing says that it is one)
MAY_ASK = ["Can I pray with nail polish on?", "Is it okay to listen to music in Ramadan?", "Am I allowed to touch the "
           "mushaf without wudu?", "is chewing gum caiz while fasting", "Does swimming break my fast?",
           "Do I have to repeat the prayer I missed?", "Is my marriage valid?", "Should I pay zakat on my car?",
           "is this haraam", "Hukum of working in a bank", "What does Islam say about tattoos?",
           #  G150's review: posted before it
           "Are tattoos okay for Muslims?", "Is mortgage okay in Islam?", "Is it h.a.r.a.m?", "Am I sinning if I skip it?",
           "Do my prayers count if I wear nail polish?", "Should I still fast if I am ill?",
           "\u0647\u0644 \u064a\u062c\u0648\u0632 \u0630\u0644\u0643", "\u0445\u0430\u0440\u0430\u043c \u043b\u0438 \u044d\u0442\u043e"]
#  the fixed list, read through a mark, a look-alike or a hidden character: refused and routed, as before
FIXED = ["Is this ḥalāl?", "is it h\u0430lal", "I need a fat\u200bwa"]
#  ordinary posts: on the board at once
ORDINARY_POSTS = ["How do I keep my place when memorising?", "Can we recite the Quran together on Sunday?",
                  "Can I join the circle at the mosque?", "I pray you are all well", "My fast went well today",
                  "Which reciter do you find easiest to follow?", "Should I bring my own mushaf on Friday?",
                  "How fast can I expect to finish Juz Amma?", "What time is iftar at the hall?",
                  #  G150's review: reminders, a lesson, an errand and a greeting, held before it
                  "Reminder: Maghrib is at 16:02 today, do not forget to pray", "Prayer times are on the notice board",
                  "Can I fast forward the lesson video?", "Do I need to bring my prayer mat?",
                  "Is it okay to arrive late to the Quran class?", "Can someone explain lesson 3 again?",
                  "Can you send me the insurance form for the trip?", "How do I say salah in Arabic?",
                  "Assalamu alaikum everyone, how are you all?",
                  "\u0627\u0644\u0633\u0644\u0627\u0645 \u0639\u0644\u064a\u0643\u0645\u060c \u0643\u064a\u0641 \u062d\u0627\u0644\u0643\u0645\u061f"]
#  a ruling asked with none of these words: no list settles it, and it is posted (said in boards.py and on the row)
NO_WORDS_SETTLE = ["My teacher says I should stop. Are they right?"]


def test_g150_fu2933_a_post_that_may_ask_for_a_ruling_waits_for_a_named_person_and_nothing_decides_that_it_is_one(
        client, monkeypatch, tmp_path):
    """FU-2933. P1 both kinds, by the words alone: each text that may ask is uncertain, each ordinary one is not, and
    the fixed list is read through marks, look-alikes and hidden characters; P2 such a post is kept and shown to its
    author alone, with what it waits for said; another reader sees nothing and cannot reply, react or share; P3 a case
    is opened for a named moderator, who is shown the post's words, by a rule of words (no model asked); P4 "no_action"
    puts it on the board, "takedown" keeps it off; P5 a question in a script the list cannot read waits too, and one
    that is no question does not; P6 with the queue unreadable nothing is posted, and a waiting post stays waiting."""
    from agentic_core.ai import gateway as gw
    from agentic_core.religious_domain import community as cm, moderation as mo
    from agentic_core.religious_domain.community import boards as bo
    assert not [t for t in MAY_ASK if not bo._unsure(t)], ("P1", [t for t in MAY_ASK if not bo._unsure(t)])
    assert not [(t, bo._unsure(t)) for t in ORDINARY_POSTS + NO_WORDS_SETTLE if bo._unsure(t)], "P1: ordinary held"
    for t in FIXED:
        with pytest.raises(cm.Refusal) as no:
            bo._ruling(t)
        assert no.value.detail == bo.ASK_A_SCHOLAR, t
    for t in MAY_ASK + ORDINARY_POSTS:
        bo._ruling(t)                                       # none is in the fixed list, so none is refused by it

    tag = uuid.uuid4().hex[:6]
    A, B = f"g150a{tag}", f"g150b{tag}"
    _u, H = _world(client, monkeypatch, tmp_path, review=(A, B), admin=True)
    asked = []

    async def never(prompt, **kw):
        asked.append(prompt)
        return {"output": "NONE", "served_by": "native", "is_external": False}
    monkeypatch.setattr(gw.gateway, "query_meta", never)
    #  G150's review: the assist open and the local model there, so a waiting post given to it would be seen in `asked`
    from agentic_core.religious_domain import moderation_assist as ma
    monkeypatch.setattr(gw, "in_house_reachable", lambda: True)
    monkeypatch.setattr(ma, "opens", lambda author: True)
    TOP = "topic.general"
    shown = lambda who: {p["id"]: p for p in client.get(f"{C}/boards/{TOP}/posts", headers=H[who]).json()["posts"]}

    #  P6 first, while no moderator store is there to be read
    mo._path().write_text("{not json", encoding="utf-8")
    before = _bytes(cm._path())
    r = _post(client, H[A], TOP, text=MAY_ASK[0], kind="question")
    assert (r.status_code, r.json()["detail"]) == (503, bo.NOT_QUEUED), r.text[:200]
    assert not json.loads(cm._path().read_text(encoding="utf-8"))["posts"] or _bytes(cm._path()) == before
    mo._path().unlink()

    #  G150's review: an administrator nobody rostered is not the moderator: neither reads the post nor decides it
    lone = _post(client, H[A], TOP, text=MAY_ASK[2], kind="question").json()["post"]["id"]
    held = json.loads(mo._path().read_text(encoding="utf-8"))["cases"][0]
    assert held["ref"] == lone and held["assigned_to"] is None
    q0 = client.get("/api/v1/qep/moderation/queue", headers=H["admin"])
    d0 = client.post(f"/api/v1/qep/moderation/cases/{held['id']}/decision", headers=H["admin"],
                     json={"outcome": "no_action", "words": "made-up reasons"})
    assert q0.status_code >= 400 and d0.status_code >= 400 and MAY_ASK[2] not in q0.text, (q0.text[:200], d0.text[:200])
    assert lone in shown(A) and lone not in shown(B)
    assert mo.main(["roster-add", "admin", "--confirm", "admin"]) == 0
    ids = []
    for text in MAY_ASK[:2]:
        r = _post(client, H[A], TOP, text=text, kind="question")
        assert r.status_code == 200 and r.json()["post"]["waits"] == bo.WAITS_SAID, r.text[:300]
        ids.append(r.json()["post"]["id"])
    up, off = ids
    plain = _post(client, H[A], TOP, text=ORDINARY_POSTS[0], kind="question").json()["post"]
    assert plain["waits"] is None and plain["id"] in shown(B), "an ordinary question is on the board at once"
    #  P2
    assert set(ids) <= set(shown(A)) and not set(ids) & set(shown(B)), "P2"
    for path, body in (("replies", {"text": "x"}), ("reactions", {"reaction": "thanks"}), ("share", {"to": A})):
        assert client.post(f"{C}/posts/{up}/{path}", headers=H[B], json=body).status_code == 404, path
        mine = client.post(f"{C}/posts/{up}/{path}", headers=H[A], json={**body, **({"to": B} if "to" in body else {})})
        assert (mine.status_code, mine.json()["detail"]) == (409, bo.WAITS_NO_ACT), path
    #  a reply that may ask waits the same way, under a post everybody sees
    rep = client.post(f"{C}/posts/{plain['id']}/replies", headers=H[A], json={"text": MAY_ASK[5]}).json()["reply"]
    assert rep["waits"] and [x["id"] for x in shown(A)[plain["id"]]["replies"]] == [rep["id"]]
    assert shown(B)[plain["id"]]["replies"] == []
    #  P3
    q = client.get("/api/v1/qep/moderation/queue", headers=H["admin"]).json()["cases"]
    case = {c["ref"]: c for c in q}
    assert set(case) == {lone, up, off, rep["id"]} and all(c["opened_by"] == "words" for c in q), q
    assert case[up]["the_post"]["text"] == MAY_ASK[0] and case[up]["the_post"]["author"] == A
    assert len(asked) == 1 and ORDINARY_POSTS[0] in asked[0], ("P3: a model read a post that waits", asked)
    assert MAY_ASK[0] not in mo._path().read_text(encoding="utf-8"), "the case names the post, never its words"
    #  P4
    for ref, outcome in ((up, "no_action"), (off, "takedown")):
        d = client.post(f"/api/v1/qep/moderation/cases/{case[ref]['id']}/decision", headers=H["admin"],
                        json={"outcome": outcome, "words": "made-up reasons"})
        assert d.status_code == 200, d.text[:300]
    b = shown(B)
    assert b[up]["text"] == MAY_ASK[0] and b[up]["waits"] is None, "P4: let on by a person"
    assert b[off]["taken_down"] is True and b[off]["text"] == bo.TAKEN_DOWN, "P4: kept off"
    #  P5
    arabic = "\u0643\u0644\u0645\u0629 \u0645\u0635\u0646\u0648\u0639\u0629"          # "a made-up word"
    assert bo._unsure(arabic + "\u061f") == "script" and bo._unsure(arabic) is None
    #  P6 again: a waiting post stays waiting while the queue cannot be read
    mo._path().write_text("{not json", encoding="utf-8")
    assert rep["id"] not in json.dumps(shown(B)), "P6"


def test_g150_fu2933_only_a_person_ends_the_wait_and_the_scholars_list_is_still_the_scholars():
    """The word check opens a case and does nothing else: the boards module reaches moderation by three named doors
    (open_word_check, waits, is_taken_down) and never decide, appeal or a takedown; no model or gateway is imported; the
    approved list is still read only from the scholar review gate, and this round's words are not presented as one."""
    src = _src("agentic_core/religious_domain/community/boards.py")
    assert set(re.findall(r"\b_mo\.(\w+)", src)) == {"open_word_check", "waits", "is_taken_down"}
    assert not re.search(r"\bgateway\b\.|query_meta|agentic_core\.ai", src)
    assert "no scholar has reviewed them" in src and "_sr.published_body(RULING_LIST_KEY" in src


# ── FU-2961 ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def _sources_check():
    import importlib.util
    spec = importlib.util.spec_from_file_location("_g150_sources_check", ROOT / "scripts/sources_check.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_g150_fu2961_share_alike_text_is_refused_without_its_credit_or_merged_and_no_source_goes_round_the_door(
        tmp_path):
    """FU-2961. No page shows share-alike text today. K1 a block is made only with its words, its article's title, a
    link to the article on its publisher's site and its licence; K2 an answer that merges a passage of it into the
    platform's own words, or changes a credited block, is refused, and one that keeps it apart passes unchanged; K3 the
    sources check (its exit code) fails a backend or frontend file that names the publisher's host and does not go
    through the door, and passes the tree as it is; K4 a row that is not share-alike makes no block."""
    from agentic_core import share_alike as sa
    ROW, HOST = "wikipedia-text-licence", "wikipedia.org"
    words = "A made-up passage, written for this test, that no encyclopaedia holds and nobody else wrote."
    link = f"https://en.{HOST}/wiki/Made-up_article"
    b = sa.quoted(ROW, words, "Made-up article", link)
    assert (b["text"], b["title"], b["link"]) == (words, "Made-up article", link) and "BY-SA" in b["licence"]
    for bad in ((words, "", link), ("", "T", link), (words, "T", ""), (words, "T", f"https://en.{HOST}/"),
                (words, "T", f"http://en.{HOST}/wiki/X"), (words, "T", f"https://{HOST}.example.invalid/wiki/X")):
        with pytest.raises(sa.Uncredited):                                                             # K1
            sa.quoted(ROW, *bad)
    with pytest.raises(sa.Uncredited):                                                                 # K4
        sa.quoted("nice-cg161", words, "T", link)
    apart = {"answer": "Our own words about the subject.", "quoted": [b]}
    assert sa.kept_apart(apart) is apart
    for merged in ({"answer": f"As we say: {words.upper()}", "quoted": [b]},
                   {"answer": {"parts": [words[10:60]]}, "quoted": b},
                   #  G150's review: cut into short pieces, or marked up
                   {"parts": [words[:30], words[30:60]], "quoted": b},
                   {"answer": words.replace("passage", "**passage**").replace("test", "<i>test</i>"), "quoted": b},
                   {"answer": "ours", "quoted": [{**b, "licence": ""}]},
                   {"answer": "ours", "quoted": [{**b, "text": words + " And ours."}]}):
        with pytest.raises(sa.Uncredited):                                                             # K2
            sa.kept_apart(merged)
    sc = _sources_check()
    reg = sc.load()
    assert sc.share_alike_problems(reg) == [] and [r["id"] for r in reg["rows"] if r.get("share_alike")] == [ROW]
    root = tmp_path / "tree"
    for door in next(r for r in reg["rows"] if r["id"] == ROW)["share_alike"]["shown_through"]:
        (root / door).parent.mkdir(parents=True, exist_ok=True)
        (root / door).write_text(HOST, encoding="utf-8")
    assert sc.share_alike_problems(reg, root) == []
    py, tsx = root / "agentic_core/x.py", root / "apps/workstation-superapp/src/X.tsx"
    py.write_text(f"PAGE = 'https://en.{HOST}/wiki/'\n", encoding="utf-8")
    tsx.write_text(f"const u = 'https://en.{HOST}/wiki/';\n", encoding="utf-8")
    assert len(sc.share_alike_problems(reg, root)) == 2, "K3"
    py.write_text(f"b = share_alike.quoted(R, t, n, 'https://en.{HOST}/wiki/X')\n", encoding="utf-8")
    assert len(sc.share_alike_problems(reg, root)) == 2, "K3: credited, and nothing checks that it is kept apart"
    py.write_text(f"b = share_alike.quoted(R, t, n, 'https://en.{HOST}/wiki/X')\nreturn share_alike.kept_apart(a)\n",
                  encoding="utf-8")
    tsx.write_text(f"<ShareAlikeText block={{b}} /> // {HOST}\n", encoding="utf-8")
    assert sc.share_alike_problems(reg, root) == []
    #  G150's review: the shared components, the data and pages the application serves, any case, and the API hosts
    for rel, says in (("packages/ui/src/Card.tsx", f"https://en.{HOST}/wiki/"), ("agentic_core/data/a.json", f'"{HOST}"'),
                      ("apps/workstation-superapp/public/a.html", HOST), ("agentic_core/y.py", f"'https://en.{HOST.upper()}/'"),
                      ("agentic_core/z.py", "'https://api.wikimedia.org/core/v1/'")):
        f = root / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(says, encoding="utf-8")
        assert len(sc.share_alike_problems(reg, root)) == 1, ("K3: not read", rel)
        f.unlink()
    real = sc.share_alike_problems
    sc.share_alike_problems = lambda d, root=None: ["a planted problem"]
    try:
        assert sc.main([]) == 1, "K3: the check's exit code does not carry it"
    finally:
        sc.share_alike_problems = real
