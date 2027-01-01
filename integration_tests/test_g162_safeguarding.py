"""G162 - the two reviews of G155 joined, and what they left. One guard or more for each part:
  test_fu3474_  the joined check on a model's answer: every kept answer of g162_answers.py and of test_g155_audit_gaps.py,
                whole and streamed, with none damaged and no made-up figure shown bare; and no text holds it long;
  test_fu3475_  the safeguarding page's own routes: the list has no word of a concern, an opening is recorded before a word
                is shown, "dealt with" is typed out, nobody is named where a name must not stand, and an administrator is
                told, without opening a list, that no lead is known;
  test_fu3476_  several accounts used together leave places for a person with nothing in hand;
  test_fu3444_  each of the other eighteen kinds of record that wait on a person, asked for by real requests as every caller
                who must not be shown it: other people, other owners, administrators, an AI, a reviewer, an issued key, nobody
                signed in, a former member, and a new account under the old name.

Every record is made up, every store under tmp, each switch only monkeypatched. Nothing connects outward."""
from __future__ import annotations

import asyncio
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

import g162_answers as GA  # noqa: E402
import test_g155_audit_gaps as G155  # noqa: E402
from test_g155_audit_gaps import CHILD, THEN, WORDS, people  # noqa: E402,F401
from test_g17_org import _done, _got  # noqa: E402
from test_g28_org2 import _world  # noqa: E402
from test_mvp_spine import client  # noqa: E402,F401

ASK = "Estimate next year's sales."
Q = "/api/v1/child-mode/safeguarding"
NAMED = (WORDS, CHILD["username"], CHILD["child"]["display_name"], "Madeup")


# ── the check on a model's answer, the two reviews joined ───────────────────────────────────────────────────────
def _streamed(AF, ask, answer, size):
    r = AF.Reader(ask, (ask,))
    return "".join(r.feed(answer[i:i + size]) for i in range(0, len(answer), size)) + r.close()


def test_fu3474_the_joined_check_damages_no_kept_honest_answer_and_shows_no_kept_made_up_figure():
    from agentic_core.ai import answer_figures as AF
    honest = (*G155.HONEST, *G155.PLAIN_BUSINESS, *GA.ORDINARY)
    made_up = (*((ASK, a, f) for a, f in G155.INVENTED), *G155.SHOWN_BEFORE, *GA.MADE_UP)
    assert len(honest) >= 167 and len(made_up) >= 118, "review 2's list had 167 and 118: this one is no shorter"
    assert [(a, AF.check(b, a, (a,))[0]) for a, b in honest if AF.check(b, a, (a,)) != (b, None)] == []
    assert [(a, z) for a, b in honest for z in (1, 3, 7) if _streamed(AF, a, b, z) != b] == []

    def bare(said, figure):
        return figure in said and AF.MARK.strip() not in said
    assert [(a, b) for a, b, f in made_up if bare(AF.check(b, a, (a,))[0], f)] == []
    assert [(a, b, z) for a, b, f in made_up for z in (1, 3, 7) if bare(_streamed(AF, a, b, z), f)] == []
    #  what it does not stop is written down as such (FU-3474): one that is stopped one day moves to the list above
    assert [a for a, b, f in GA.STILL_SHOWN if not bare(AF.check(b, a, (a,))[0], f)] == []


#  texts that make a pattern look again and again, each at a length a person can paste
HOSTILE = {"number words": "one hundred and one hundred and ", "digits apart": "1 ", "digits": "1", "a scale begun": "half a quarter of a ",
           "sums": "1+", "a sum never ended": "\u00a35 x 2 = ", "Chinese ones": "\u4e00", "Chinese tens": "\u5341", "letters": "a",
           "asks": "how much make what value price my shop ", "stars": "\u00a3**", "lines": "\n1", "codes": "GBP ", "opened": "[",
           "commas": "1,", "French": "cent deux mille "}


def slower_by() -> float:
    """How many times slower than an ordinary build machine this one is now, 1 at the least: a fixed piece of the same kind of
    work, in processor time. A runner four times slower than the others (28 Dec 2026) failed a limit written in seconds."""
    text, t = "made up words and 12 figures " * 4000, time.thread_time()
    for _ in range(120):
        sum(len(m.group()) for m in re.finditer(r"\b[a-z]+ (?:[a-z]+ )?\d*", text))
    return min(8.0, max(1.0, (time.thread_time() - t) / 0.7))


def test_fu3474_no_text_a_person_or_a_model_writes_holds_the_check_and_what_was_not_read_is_not_shown(monkeypatch):
    """T1 the reading stops at READING_LIMIT of the processor's time, whatever the ask and the answer hold; T2 an answer about a
    business that could not be read whole is cut short and says so, with no figure of the rest; T3 any other answer is as it
    came; T4 a document nested past reading is an answer like another, never an error."""
    from agentic_core.ai import answer_figures as AF
    limit, beside = 0.4, 1.1 * slower_by()
    assert AF.READING_LIMIT <= 3.0 and AF.PIECE <= 2000
    monkeypatch.setattr(AF, "READING_LIMIT", limit)
    #  a figure marked within the hour, as any answer leaves one: only then are the prompt's own looked up among the marked
    monkeypatch.setitem(AF._LATELY, b"a figure marked before", __import__("time").monotonic())
    for name, part in HOSTILE.items():
        text = part * (30000 // len(part))
        for run in (lambda: AF.check("Sales will be \u00a35 and \u00a36. " + text, f"{ASK} \u00a31 \u00a32 {text}", (ASK + text,)),
                    lambda: AF.check("Sales will be \u00a35. " + text, f"{ASK} {text} 9 [this figure", (text,)),
                    lambda: AF.check(text + " sales \u00a35", "p", ("hello",)),
                    lambda: _streamed(AF, ASK, "Sales. " + text, 400)):
            t = time.thread_time()
            run()
            #  the limit, one piece begun just before it, and the plain passes over the text
            assert time.thread_time() - t < limit + beside, ("this text holds the platform", name)
    monkeypatch.setattr(AF, "READING_LIMIT", 0.05)
    many = "Sales rose. " + " ".join(f"Year {i} sales will be \u00a3{i * 7919:,}." for i in range(1, 4000))
    said, found = AF.check(many, ASK, (ASK,))
    assert found["withheld"] and said.endswith(AF.NOT_READ) and said.count(AF.NOT_READ) == 1 and len(said) < len(many)
    assert "\u00a3" not in said and AF.WITHHELD in said
    plain = "Bread: " + "a loaf at \u00a32, " * 3000
    assert AF.check(plain, "p", ("How do I bake?",)) == (plain, None)
    #  a page of numbers pasted is no licence for any figure at all (each sum of two of them would be one, near enough)
    page = " ".join(str(1000 + i * i * 37) for i in range(180))
    monkeypatch.setattr(AF, "READING_LIMIT", 3.0)
    shown = [n for n in range(20011, 400000, 9973) if str(n) in AF.check(f"Sales will be {n}.", ASK, (f"{ASK} {page}",))[0]]
    assert len(shown) < 20, shown            # all thirty-nine before: what is left is a sum of two of them to the penny
    deep = "[" * 100000 + "1" + "]" * 100000
    assert AF.check(deep, "p", ("hello",))[0] == deep


# ── FU-3475: the safeguarding page's routes ─────────────────────────────────────────────────────────────────────
def test_fu3475_the_list_has_no_word_of_a_concern_and_an_opening_is_recorded_before_one_is_shown(people, monkeypatch, caplog):
    """S1 the list says when and what stands, unread first, then oldest, and names nobody; S2 opening writes who and when, then
    answers; one that cannot be written down shows nothing; S3 only the lead at their own session, never a key, another
    administrator, a person, a reviewer, an AI; S4 dealt with takes a note and its words typed; no answer of an act, no refusal,
    header, address or log line carries a word, a child's name or the note; S5 nothing is changed or deleted."""
    from agentic_core.api import care
    from agentic_core.auth import child_accounts as ca, core
    c, H, U = people["client"], people["H"], people["users"]
    ca.queue_path().write_text("".join(json.dumps({
        "at": f"2026-12-{d}T08:00:00Z", "child": CHILD["username"], "display_name": CHILD["child"]["display_name"],
        "page": "/p", "text": f"{WORDS} {d}", "to": "the safeguarding lead", "lead_named": True, "id": f"sg-{d}"}) + "\n"
        for d in (20, 21, 22)), encoding="utf-8")
    before = ca.queue_path().read_bytes()

    def clean(r):
        for said in (*NAMED, "g162 made-up note"):
            assert said not in r.text and said not in str(r.headers) and said not in str(r.request.url), (r.request.url, said)
        return r
    r = clean(c.get(Q, headers=H["lead"]))
    got = _got(r)
    assert [m["id"] for m in got["messages"]] == ["sg-20", "sg-21", "sg-22"] and got["lead"] is True and "name_a_lead" not in got
    assert r.headers["cache-control"] == "no-store" and ca.queue_path().read_bytes() == before, "reading the list wrote something"
    #  the help is the platform's own, by place, and it says what it cannot do
    helps = {h["place"]: h["said"] for h in got["help"]}
    assert helps["Anywhere in the United Kingdom"] == care.RISK_URGENT and helps["Northern Ireland"] == care.NI_CHILD_AT_RISK
    assert helps["England"].lower() == care.childrens_route().lower() + "." and "local council" in helps["Wales and Scotland"]
    assert "own emergency number" in helps["Outside the United Kingdom"] and "does not call" in got["cannot"]
    #  S3
    key = core.API_KEY_MARK + "0123456789abcdef" * 3
    users = core._load_users()
    users["g155-lead"]["api_keys"] = [{"key_id": "g162key1", "key_prefix": key[:core.API_KEY_PREFIX_LEN], "created_at": THEN,
                                       "hashed_key": core._pwd_ctx.hash(key)}]
    core._save_users(users)
    for who, h in {**{k: v for k, v in H.items() if k != "lead"}, "key": {"Authorization": "Bearer " + key}, "none": {}}.items():
        for r in (c.get(Q, headers=h), c.post(f"{Q}/sg-20/open", headers=h), c.post(f"{Q}/sg-none/open", headers=h)):
            assert clean(r).status_code in (401, 403), (who, r.status_code)
    for other in (U["g155-adm"], U["g155-ai"], U["g155-rev"], None, {**U["g155-lead"], "is_ai": True}):
        with pytest.raises(ca.NotTheLead):
            ca.open_concern(other, "sg-20")
    assert ca.queue_path().read_bytes() == before, "a refused opening wrote something"
    #  S2
    r = c.post(f"{Q}/sg-21/open", headers=H["lead"])
    one = _got(r)
    assert one["text"] == f"{WORDS} 21" and one["child"] == CHILD["child"]["display_name"] and one["number"] == 2
    assert r.headers["cache-control"] == "no-store" and [o["by"] for o in one["openings"]] == ["you"]
    line = json.loads(ca.queue_path().read_text(encoding="utf-8").split("\n")[-2])
    assert line["act"] == ca.OPENED and line["of"] == "sg-21" and line["by"] == U["g155-lead"]["user_id"] and line["at"].endswith("Z")
    assert [m["id"] for m in _got(clean(c.get(Q, headers=H["lead"])))["messages"]] == ["sg-20", "sg-22", "sg-21"]
    assert one["waiting"] is True and len([i for i in G155._list(people, "lead")["items"] if i["kind"] == "safeguarding"]) == 3
    now = ca.queue_path().read_bytes()
    with monkeypatch.context() as m:
        def full(*_a):
            raise OSError("no room")
        m.setattr(ca, "_add", full)
        r = clean(c.post(f"{Q}/sg-22/open", headers=H["lead"]))
        assert r.status_code == 503 and r.json()["detail"] == ca.NOT_RECORDED
    assert ca.queue_path().read_bytes() == now
    with monkeypatch.context() as m:                    # a disk that fills half way through a line: no half line is left
        def half(path, mode="r", *a, **k):
            fh = open(path, mode, *a, **k)
            if mode == "a":
                real = fh.write

                def write(s):
                    real(s[:20])
                    fh.flush()
                    raise OSError("no room")
                return type("Half", (), {"write": staticmethod(write), "__enter__": lambda s: s,
                                         "__exit__": lambda s, *e: fh.close()})()
            return fh
        m.setattr(ca, "open", half, raising=False)
        assert c.post(f"{Q}/sg-22/open", headers=H["lead"]).status_code == 503
    assert ca.queue_path().read_bytes() == now and _got(c.get(Q, headers=H["lead"]))["messages"]
    #  S4
    act, note = f"{Q}/sg-21/dealt-with", "g162 made-up note: spoke to G155 Madeup Name"
    for body, code, said in (({"note": note}, 422, ca.TYPE_IT), ({"note": note, "typed": "yes"}, 422, ca.TYPE_IT),
                             ({"note": " ", "typed": ca.TYPED}, 422, ca.NOTE_WANTED),
                             ({"note": note + "x" * ca.NOTE_MOST, "typed": ca.TYPED}, 422, ca.NOTE_LONG)):
        r = clean(c.post(act, headers=H["lead"], json=body))
        assert r.status_code == code and r.json()["detail"] == said, r.text[:200]
    assert ca.queue_path().read_bytes() == now
    done = _got(clean(c.post(act, headers=H["lead"], json={"note": note, "typed": " Dealt  With "})))
    assert done["waiting"] is False and done["acts"][-1]["act"] == ca.DEALT_WITH and done["acts"][-1]["by"] == "you"
    listed = _got(clean(c.get(Q, headers=H["lead"])))["messages"]
    assert [m["id"] for m in listed] == ["sg-20", "sg-22", "sg-21"] and listed[-1]["waiting"] is False
    assert _got(c.post(f"{Q}/sg-21/open", headers=H["lead"]))["acts"][0]["note"] == note, "the note is shown when it is opened"
    assert _got(clean(c.post(f"{Q}/sg-21/reopen", headers=H["lead"], json={"note": note})))["waiting"] is True
    #  S5
    assert ca.queue_path().read_bytes().startswith(before) and len(ca.queue()) == 3
    from agentic_core import app_mvp, overload as OV
    under = {(m.upper(), p) for p, v in app_mvp.app.openapi()["paths"].items() if p.startswith(Q) for m in v}
    assert under == {("GET", Q), *(("POST", f"{Q}/{{concern_id}}/{a}") for a in ("open", "dealt-with", "reopen"))}
    assert all(OV.always(m, p.replace("{concern_id}", "sg-21")) for m, p in under), "a page of the lead's waits in the queue"
    assert not [x for x in caplog.records if any(s in x.getMessage() for s in (*NAMED, "g162 made-up note"))]


def test_fu3475_an_administrator_is_told_without_opening_a_list_that_no_lead_is_known_and_how_to_name_one(people, monkeypatch):
    from agentic_core.auth import child_accounts as ca
    c, H = people["client"], people["H"]

    def me(who):
        return _got(c.get("/api/v1/auth/me", headers=H[who])).get("safeguarding")
    assert me("lead") == {"lead": True} and me("adm") is None and me("one") is None
    monkeypatch.setenv("WORKSTATION_OWNER_ID", "")
    none = me("adm")
    assert none == {"lead": False, "said": ca.LEAD_MISSING} and me("one") is None and me("two") is None
    got = _got(c.get(Q, headers=H["adm"]))
    how = " ".join(got["name_a_lead"])
    assert got["lead"] is False and got["messages"] == [] and got["waits"] == ca.NONE_WAITS and "WORKSTATION_OWNER_ID" in how and "owner-own-accounts release" in how
    from agentic_core.auth import owner_accounts as OA
    assert OA.RECORD_KIND in how and all(a in how for a in OA.ATTESTATIONS), "the command said is not the command there is"
    #  FU-3479 (security review): the administrator is told that one waits, and reads and marks none
    ca.tell(CHILD, WORDS, "/p")
    before = ca.queue_path().read_bytes()
    cid = ca.queue()[0]["id"]
    waits = f"{ca.WAITS} It has been waiting less than a minute."      # G194 (FU-3477): and for how long
    assert me("adm") == {"lead": False, "said": f"{waits} {ca.LEAD_MISSING}"} and me("one") is None
    r = c.get(Q, headers=H["adm"])
    assert _got(r)["messages"] == [] and r.json()["waits"] == waits and r.headers["cache-control"] == "no-store"
    assert not [x for x in (*NAMED, cid) if x in r.text]
    for who in ("adm", "one", "ai", "rev", "lead"):         # the lead's own account too, until it is known as the lead's
        if who in H:
            r = c.post(f"{Q}/{cid}/open", headers=H[who])
            assert r.status_code == 403 and WORDS not in r.text, who
            assert c.post(f"{Q}/{cid}/dealt-with", headers=H[who], json={"note": "x", "typed": ca.TYPED}).status_code == 403
    assert ca.queue_path().read_bytes() == before
    #  the Owner's own account, once named, is the lead at once: it reads, and is told on every page that one waits
    monkeypatch.setenv("WORKSTATION_OWNER_ID", "g155-lead")
    assert me("lead") == {"lead": True, "said": waits} and me("adm") is None
    assert c.get(Q, headers=H["adm"]).status_code == 403 and c.post(f"{Q}/{cid}/open", headers=H["adm"]).status_code == 403
    #  who read it is said by account and never by name (a reading by an account that is the lead no longer stays)
    ca._append({"act": ca.OPENED, "of": cid, "at": THEN, "by": "g155-adm-id-0001"})
    seen = _got(c.post(f"{Q}/{cid}/open", headers=H["lead"]))["openings"]
    assert [o["by"] for o in seen] == ["another account (g155-adm-id-0001)", "you"]
    _got(c.post(f"{Q}/{cid}/dealt-with", headers=H["lead"], json={"note": "x", "typed": ca.TYPED}))
    assert me("lead") == {"lead": True}, "told that one waits when none does"


def test_fu3478_a_line_that_cannot_be_read_is_said_first_and_hides_no_other_concern(people):
    """U1 whatever a line holds instead of a record, it is counted and said, on the page, the list and every page; U2 the others
    are listed under their own numbers, opened and marked; U3 an act that cannot be read leaves its concern waiting; U4 a
    concern taken out by hand is missed; U5 a file that cannot be read at all says where every message is."""
    from agentic_core.auth import child_accounts as ca
    c, H = people["client"], people["H"]
    ca.tell(CHILD, WORDS + " one", "/p")
    first = ca.queue_path().read_bytes()
    one = ca.queue()[0]["id"]
    bad = (b'{"at": "20', b"\xff\xfe\x00", b"[]", b"7", b"[" * 100000, b'{"at": "x"}', b'{"text": {"a": 1}}', b'{"text": "x", "id": ["a"]}',
           b'{"act": "read", "of": ["x"], "at": "x", "by": "x"}', b'{"act": "deleted", "of": "sg-x", "at": "x", "by": "x"}',
           b'{"act": "read", "of": "sg-nobody", "at": "x", "by": "x"}')
    for line in bad:
        ca.queue_path().write_bytes(first + line + b"\n")
        ca.tell(CHILD, WORDS + " two", "/p")
        r = c.get(Q, headers=H["lead"])
        got = _got(r)
        assert got["unread"] == 1 and got["unread_said"] == ca.unread_said(1) and len(got["messages"]) == 2, line[:40]
        assert got["unread_said"].startswith("One concern could not be read.") and WORDS not in r.text
        listed = G155._list(people, "lead")
        assert ca.unread_said(1) in listed["unread"][0]["said"] and listed["unread"][0]["urgent"] is True
        assert len([i for i in listed["items"] if i["kind"] == "safeguarding"]) == 2
    ca.queue_path().write_bytes(first + b'{"at": "20\n')
    ca.tell(CHILD, WORDS + " two", "/p")
    whole = ca.queue_path().read_bytes()
    assert [m["number"] for m in ca.listed(people["users"]["g155-lead"])[0]] == [1, 3], "a concern took the number of the one that cannot be read"
    two = ca.queue()[1]["id"]
    assert _got(c.post(f"{Q}/{two}/open", headers=H["lead"]))["text"] == WORDS + " two"
    for cid in (one, two):
        _got(c.post(f"{Q}/{cid}/dealt-with", headers=H["lead"], json={"note": "x", "typed": ca.TYPED}))
    assert ca.queue_path().read_bytes().startswith(whole)
    assert _got(c.get("/api/v1/auth/me", headers=H["lead"]))["safeguarding"] == {"lead": True, "said": ca.MAY_WAIT}
    ca._append({})
    with open(ca.queue_path(), "ab") as fh:
        fh.write(b'{"act": "opened again", "of": "%s", "at": "20\n' % one.encode())
    assert [m["waiting"] for m in ca.queue()] == [True, False] and ca.read_queue()[1] == 3
    #  two lines with one id are two concerns, never one
    ca.queue_path().write_bytes(first + first)
    assert len({m["id"] for m in ca.queue()}) == 2
    ca.queue_path().unlink()
    ca.queue_path().mkdir()
    r = c.get(Q, headers=H["lead"])
    assert r.status_code == 503 and r.json()["detail"] == ca.QUEUE_BROKEN and "safeguarding_queue.jsonl" in ca.QUEUE_BROKEN
    assert _got(c.get("/api/v1/auth/me", headers=H["lead"]))["safeguarding"]["said"] == ca.MAY_WAIT
    ca.queue_path().rmdir()


PROMISE = re.compile(r"grown-up[^.]*(will|can) read|reaches the safeguarding lead|will read", re.I)


def test_fu3479_no_child_is_told_that_somebody_reads_their_words_while_nobody_can(people, monkeypatch):
    """N1 with no lead known (nobody named, the name of no account, the lead's account suspended, the accounts not readable) the
    child's page and the answer to a message say first to tell a grown-up they trust, then that nobody here can read it, and that
    it is kept; it is kept; N2 a lead gone between the page and the message, or while it is being kept, leaves no promise
    standing, and one come back is said; N3 with a lead: that they can read it, never that they will; N4 a message that could not
    be kept is not said to be; N5 an adult in mentoring is told the same; N6 the same for what a child saw, with no moderator."""
    from agentic_core.api import child_mode as cm
    from agentic_core.auth import child_accounts as ca, core
    from agentic_core.org import mentoring
    from agentic_core.religious_domain import moderation as mo
    c, H = people["client"], people["H"]["one"]
    kid = {**CHILD, "user_id": "g162-kid", "child": {**CHILD["child"], "age_band": "8-10"}}
    monkeypatch.setattr(cm, "_child", lambda user: kid)
    monkeypatch.setattr(ca, "_feature_now", lambda acct, f: {"id": f["id"]})
    monkeypatch.setattr(ca, "child_theme", lambda acct: "light")

    def page():
        r = c.get("/api/v1/child-mode/home", headers=H)
        assert r.status_code == 200, r.text[:200]
        return r.json()["tell_someone"]

    def send():
        return c.post("/api/v1/child-mode/tell-someone", headers=H, json={"text": WORDS, "page": "home"})

    def nobody(why):
        ts, n = page(), len(ca.queue())
        assert ts["said"].startswith("Tell a grown-up you trust now. Nobody here can read"), (why, ts)
        assert "are kept" in ts["lead_said"] and ts["urgent"] == list(ca.URGENT) and not ts["lead_named"], why
        a = send().json()
        assert a["said"].startswith("Tell a grown-up you trust now.") and "kept, but nobody here can read it yet" in a["said"], why
        assert not a["lead_named"] and a["urgent"] == list(ca.URGENT) and len(ca.queue()) == n + 1, why
        assert not PROMISE.search(json.dumps([ts, a])) and ca.queue()[-1]["lead_named"] is False, (why, ts, a)
        s = mentoring.safeguarding()["said"]
        assert "nobody here can read a concern" in s and "999" in s and not PROMISE.search(s), (why, s)

    def somebody():
        ts, a = page(), send().json()
        assert ts["lead_named"] and a["lead_named"] and "can read it" in ts["said"] and "can read it" in a["said"]
        assert "cannot say when" in ts["said"] and "cannot say when" in a["said"]
        ts.pop("saw_here")                                # N6's, asked for below
        assert "will read" not in json.dumps([ts, a]) and "nobody" not in json.dumps([ts, a]).lower(), (ts, a)
        assert "who can read it" in mentoring.safeguarding()["said"]
    somebody()
    for name in ("", "g162-no-such-account"):
        monkeypatch.setenv("WORKSTATION_OWNER_ID", name)
        nobody(name)
    monkeypatch.setenv("WORKSTATION_OWNER_ID", "g155-lead")
    somebody()
    with monkeypatch.context() as m:                      # the lead's account suspended
        m.setattr(core, "is_suspended", lambda a: a.get("username") == "g155-lead")
        nobody("suspended")
    with monkeypatch.context() as m:                      # the accounts cannot be read when the lead is looked for
        m.setattr(ca, "is_the_lead", lambda a: 1 / 0)
        nobody("not readable")
    #  N2 - the page said that somebody can; the lead goes while the message is being kept
    assert page()["lead_named"]
    keep = ca._append

    def goes(line):
        keep(line)
        monkeypatch.setenv("WORKSTATION_OWNER_ID", "g162-no-such-account")
    monkeypatch.setattr(ca, "_append", goes)
    a = send().json()
    assert a["said"] == ca.TOLD_NOBODY and a["tell_someone"]["said"] == ca.TELL_NOBODY and not PROMISE.search(json.dumps(a)), a
    monkeypatch.setenv("WORKSTATION_OWNER_ID", "g155-lead")

    def full(line):
        raise OSError("made up")
    monkeypatch.setattr(ca, "_append", full)
    r = send()
    assert r.status_code == 503 and r.json()["detail"] == ca.MAY_NOT_BE_KEPT and "is kept" not in r.text, r.text
    #  N6 - what a child saw on the platform
    assert page()["saw_here"] == mo.CHILD_NOBODY
    monkeypatch.setattr(mo, "opens", lambda u: True)
    monkeypatch.setattr(mo, "_path", lambda: people["tmp"] / "moderation.json")
    monkeypatch.setattr(mo, "child_caller", lambda u: kid)

    def saw():
        return c.post("/api/v1/child-mode/moderation/tell-someone", headers=H, json={"words": "made up"})
    r = saw()
    assert page()["saw_here"] == mo.CHILD_NOBODY and r.json()["said"] == mo.CHILD_TOLD_NOBODY and not PROMISE.search(r.text), r.text
    lead = people["users"]["g155-lead"]
    mo._change(lambda d: d["moderators"].append(
        {"account": "g155-lead", "account_id": lead["user_id"], "named_on": "2026-12-20", "ended_on": None}))
    r = saw()
    assert page()["saw_here"] == mo.CHILD_CAN and r.json()["said"] == mo.CHILD_TOLD and "will read" not in r.text, r.text


def test_fu3475_no_restore_of_a_snapshot_puts_an_older_queue_back_over_who_read_what(monkeypatch):
    from agentic_core.auth import child_accounts as ca
    from agentic_core.ops import snapshots as SN
    with pytest.raises(SN.Refused) as e:
        SN._restorable(ca.QUEUE_NAME)
    assert e.value.status == 409 and "who read each" in e.value.detail


def test_fu3474_the_security_reviews_figures_are_withheld_and_its_honest_answers_kept():
    from agentic_core.ai import answer_figures as AF
    for a, b, f in GA.REVIEW_MADE_UP:
        for said in (AF.check(b, a, (a,))[0], *(_streamed(AF, a, b, z) for z in (1, 3, 7))):
            assert f not in said, (a, b, said)
    for a, b in GA.REVIEW_ORDINARY:
        assert AF.check(b, a, (a,)) == (b, None) and all(_streamed(AF, a, b, z) == b for z in (1, 3, 7)), (a, b)
    #  past the reading's time a stream is not read on, whatever was asked: a page of digits held the processor for 25 s
    t, r = time.thread_time(), AF.Reader("x", ("x",))
    page = "1 " * 20000 + "\nSales next year: \u00a386,400." + " and more" * 100
    out = "".join(r.feed(c) for c in page) + r.close()
    assert time.thread_time() - t < 3 * AF.READING_LIMIT and "86,400" not in out and AF.NOT_READ in out
    r = AF.Reader("x", ("x",))
    assert "".join(r.feed(c) for c in "1 " * 20000) + r.close() == "1 " * 20000
    assert AF.number("10", "grand") == 10000 and [AF._money_value(m) for m in AF._MONEY.finditer("ten grand, 10 grand")] == [1e4, 1e4]


# ── FU-3476: a fair share between accounts ──────────────────────────────────────────────────────────────────────
def test_fu3476_accounts_used_together_leave_places_for_a_person_with_nothing_in_hand(monkeypatch):
    from agentic_core import overload as OV
    from agentic_core.auth import core
    monkeypatch.setenv("AUTH_ENABLED", "true")
    names = [f"g162-made-up-{i}" for i in range(12)]
    tok = {n: core.jwt.encode({"sub": n}, core._JWT_SECRET, algorithm=core._ALGORITHM) for n in names}

    async def go():
        app, gate = G155._held_app([])
        layer = OV.Overload(app)
        ts = []
        for n, holds in ((names[0], 32), (names[1], 16), (names[2], 8)):
            ts += [asyncio.create_task(G155._asked(layer, token=tok[n])) for _ in range(40)]
            await G155._a_moment(0.02)
            assert layer.by_caller[f"account:{n}"] == holds, (n, layer.by_caller)
        #  three accounts asking for forty each: a person with nothing in hand is still let in, eight of them are
        for n in names[3:11]:
            t = asyncio.create_task(G155._asked(layer, token=tok[n]))
            await G155._a_moment(0.002)
            assert not t.done(), "a person with nothing in hand was refused"
            ts.append(t)
            again = asyncio.create_task(G155._asked(layer, token=tok[n]))
            await G155._a_moment(0.002)
            assert again.done() and again.result()[0] == 503, "the last places are for callers with nothing in hand"
        #  full: the help and the safeguarding pages are answered all the same
        assert layer.in_hand == OV.IN_HAND and (await G155._asked(layer, token=tok[names[11]]))[0] == 503
        for m, p in (("GET", "/api/v1/support/where-help-is"), ("GET", "/safeguarding"), ("GET", Q), ("POST", f"{Q}/sg-1/open"),
                     ("POST", f"{Q}/sg-1/dealt-with"), ("POST", f"{Q}/sg-1/reopen"), ("POST", "/api/v1/child-mode/tell-someone")):
            t = asyncio.create_task(G155._asked(layer, m, p, token=tok[names[0]]))
            await asyncio.sleep(0)
            assert not t.done() and layer.in_hand == OV.IN_HAND, (m, p)
            ts.append(t)
        gate.set()
        await asyncio.gather(*ts)
        assert layer.in_hand == 0 and layer.by_caller == {}
        #  the changes at once: two accounts leave a turn, and a free turn goes to whoever holds the fewest
        gate.clear()
        first = [asyncio.create_task(G155._asked(layer, "POST", token=tok[names[0]])) for _ in range(8)]
        await G155._a_moment(0.01)
        second = [asyncio.create_task(G155._asked(layer, "POST", token=tok[names[1]])) for _ in range(8)]
        await G155._a_moment(0.01)
        assert dict(layer.writes_by) == {f"account:{names[0]}": 4, f"account:{names[1]}": 2} and len(layer.waiting) == 10
        third = asyncio.create_task(G155._asked(layer, "POST", token=tok[names[2]]))
        await G155._a_moment(0.01)
        assert layer.writes_by[f"account:{names[2]}"] == 1, "a third person waits behind two"
        fourth = asyncio.create_task(G155._asked(layer, "POST", token=tok[names[3]]))
        await G155._a_moment(0.01)
        layer._end_write(f"account:{names[0]}")             # one turn comes free: the last to come holds none
        assert layer.writes_by[f"account:{names[3]}"] == 1 and layer.waiting[0][0] != f"account:{names[3]}"
        layer._wrote(f"account:{names[0]}", 1)
        gate.set()
        assert {a[0] for a in await asyncio.gather(*first, *second, third, fourth)} == {200}
        assert (layer.in_hand, layer.writing, dict(layer.writes_by), list(layer.waiting)) == (0, 0, {}, [])
    asyncio.run(go())
    said = " ".join(OV.__doc__.split())
    assert "eleven accounts used together can still hold every place" in said


# ── FU-3444: the other eighteen kinds, asked for as everyone who must not see each ──────────────────────────────
def _account(core, name, uid, role="user", **more):
    return {"user_id": uid, "username": name, "role": role, "api_keys": [], "created_at": "2026-11-15T00:00:00Z",
            "hashed_password": core._pwd_ctx.hash("pw12345678"), **more}


def test_fu3444_each_of_the_other_eighteen_kinds_is_shown_to_nobody_but_whoever_it_waits_on(client, monkeypatch, tmp_path):  # noqa: F811,E501
    from agentic_core import holds, notifications as nt
    from agentic_core.api import _waiting_census as WC, commissions as CM, sole_trader as ST, vsb as VS
    from agentic_core.auth import access_grants as AG, core, record_returns as RR
    from agentic_core.care import hold
    from agentic_core.economy import invoices
    from agentic_core.migration import lab_scenarios as L, mandate as M, staging as SG
    from agentic_core.ops import alerts, incidents
    from agentic_core.religious_domain import moderation as MO, translations as TR
    from agentic_core.religious_domain.authored_lessons import explanations as EX, store as LS
    W = _world(client, monkeypatch, tmp_path, "g162w")
    N, H, ea, org = W["N"], dict(W["H"]), W["ea"], W["org"]
    before = json.dumps(core._load_users())
    ids = {k: N[f"{k}_id"] for k in ("ann", "bo", "q", "r")}

    def signed(name):
        r = client.post("/api/v1/auth/token", data={"username": name, "password": "pw12345678"})
        assert r.status_code == 200, r.text[:200]
        return {"Authorization": "Bearer " + r.json()["access_token"]}
    try:
        users = core._load_users()
        for k, role, more in (("pat", "user", {}), ("sam", "user", {}), ("adm2", "admin", {}), ("ai", "admin", {"is_ai": True}),
                              ("rev2", "reviewer", {"account_kind": "reviewer"})):
            users[f"g162-{k}"] = _account(core, f"g162-{k}", f"g162-{k}-id-0001", role, **more)
        users[N["ann"]]["customer_note"] = "made up"
        core._save_users(users)
        for k in ("pat", "sam", "adm2", "ai", "rev2"):
            r = client.post("/api/v1/auth/token", data={"username": f"g162-{k}", "password": "pw12345678"})
            if r.status_code == 200:
                H[k] = {"Authorization": "Bearer " + r.json()["access_token"]}
        pat, sam = users["g162-pat"], users["g162-sam"]
        #  the holds are open to everyone, so only each kind's own rule stands between a person and another's record
        monkeypatch.setattr(holds, "is_open", lambda h, u: isinstance(u, dict))

        #  each kind: words nothing else holds, and who may be shown them
        waits_on = {
            "care": ("pat",),
            "access": ("ann",),
            "return": ("pat",),
            "report": ("pat",),
            "translation": ("pat",),
            "verse": ("pat",),
            "notice": ("pat",),
            "invoice": ("ann",),
            "entitywork": ("ann",),
            "platformwork": ("adm", "adm2",),
            "alert": ("adm", "adm2",),
            "incident": ("adm", "adm2",),
            "entityincident": (),
            "message": ("bo",),
            "assignment": ("bo",),
            "challenge": ("q",),
            "mentor": ("bo",),
            "minutes": ("q",),
            "aidraft": ("bo",),
            "barrier": ("adm", "adm2",),               # G185 (FU-3514): an accessibility report, to an administrator
        }
        sees = {f"zq{k}zq": set(who) for k, who in waits_on.items()}

        def kind(name):
            return f"zq{name}zq"
        row = {"hold_id": kind("care"), "state": hold.HELD, "reviewer": pat["username"], hold.REVIEWER_ID: pat["user_id"],
               "owner": sam["username"], "account_id": sam["user_id"], "made_at": THEN}
        monkeypatch.setattr(hold, "_read_holds", lambda: [row])
        monkeypatch.setattr(hold, "roster", lambda: {u["username"]: {"account_id": u["user_id"], "added_at": THEN} for u in (pat, sam)})
        cust = f"vsb-{uuid.uuid4().hex[:10]}"
        VS._save_vsb({"vsb_id": cust, "name": "Made-up customer", "owner_id": N["ann"], "customer_business": True})
        W["paths"] = (*W["paths"], VS._vsb_path(cust))
        monkeypatch.setattr(AG, "_rows", lambda: [{
            "kind": AG.KIND, "id": kind("access"), "basis": "customer_consent", "entity": cust,
            "account_id": users["g162-adm2"]["user_id"], "requested_at": THEN}])
        monkeypatch.setattr(RR, "_read_offers", lambda: [{
            "id": kind("return"), "account_id": pat["user_id"], "state": RR.OFFERED, "store": "care_holds",
            "record_id": "none", "reason": "made up", "offered_at": THEN}])
        mods = [{"account": u["username"], "account_id": u["user_id"]} for u in (pat, sam)]
        monkeypatch.setattr(MO, "_read", lambda: {"moderators": mods, "decisions": [], "appeals": [], "takedowns": [], "cases": [
            {"status": "open", "opened_on": "2026-12-20", "id": kind("report"), "assigned_to": pat["username"],
             "assigned_to_id": pat["user_id"], "words": "zqreportwordszq", "reporter": "zqreporterzq", "child": True}]})
        sees["zqreportwordszq"] = sees["zqreporterzq"] = set()          # a report's words and its sender: on the list to nobody
        monkeypatch.setattr(TR, "_read", lambda: {"translators": [], "reviewers": [
            {"account": u["username"], "account_id": u["user_id"], "locale": loc} for u, loc in ((pat, "fr"), (sam, "ur"))],
            "proposals": [{"id": kind("translation"), "locale": "fr", "status": "proposed", "by_id": "x", "on": "2026-12-20"}]})
        asks = tmp_path / "asks"
        asks.mkdir()
        (asks / "a.json").write_text(json.dumps({"owner_id": "zqlearnerzq", "requests": [
            {"id": "R-1", "passage": kind("verse"), "asked_at": THEN}]}), encoding="utf-8")
        sees["zqlearnerzq"] = set()
        monkeypatch.setattr(EX, "_dir", lambda: asks)
        monkeypatch.setattr(EX, "answers", lambda v: [])
        monkeypatch.setattr(LS, "authors", lambda: {pat["username"]: {"account_id": pat["user_id"]}})
        ack = next(k for k, r in nt.KINDS.items() if r["asks_ack"])
        nt._path(pat["user_id"]).parent.mkdir(parents=True, exist_ok=True)
        nt._path(pat["user_id"]).write_text(json.dumps({"prefs": {}, "notices": [
            {"notice_id": kind("notice"), "kind": ack, "state": "delivered", "generated_at": THEN}]}), encoding="utf-8")
        monkeypatch.setenv(ST.SETTING, "true")
        monkeypatch.setattr(ST, "_read", lambda: {"entries": [], "lines": [{"line_id": "l1", "date": "2026-12-01"}]})
        sees["the sole trader's ledger\", \"ref"] = {"adm", "adm2"}
        monkeypatch.setattr(invoices, "_read", lambda: {"invoices": {"i": {
            "invoice_id": kind("invoice"), "state": "draft", "issuer_vsb": ea, "payer_vsb": W["beta"], "raised_at": THEN}}})
        com = {"state": "delivered", "history": [{"to": "delivered", "at": THEN, "principal_id": "x"}]}
        monkeypatch.setattr(CM, "read_all", lambda: {"cycle_log": [], "commissions": {
            "a": {**com, "id": "cm-a", "scope": ea, "need": {"what": kind("entitywork")}},
            "b": {**com, "id": "cm-b", "scope": "platform", "need": {"what": kind("platformwork")}}}})
        monkeypatch.setattr(alerts, "read_doc", lambda: {"alerts": [{"id": "al-1", "title": kind("alert"),
                                                                     "generated_at": THEN}]})
        inc = {"id": "in-1", "service": kind("incident"), "state": "detected", "opened_at": THEN, "scope": "platform",
               "vsb_id": None}
        monkeypatch.setattr(incidents, "read_doc", lambda: {"incidents": [
            inc, {**inc, "id": "in-2", "service": kind("entityincident"), "scope": "entity", "vsb_id": ea}]})
        mid = L.mandate_for(L.make("sole_trader"), {k: pat[k] for k in ("username", "user_id", "role")})
        sees[mid[:8]] = {"pat"}
        monkeypatch.setattr(SG, "_read", lambda m: {"exceptions": [{}], "items": {}})

        #  the organisation's six: ann owns it, bo and q hold seats, r owns another
        def put(name, doc):
            (org / ea).mkdir(parents=True, exist_ok=True)
            (org / ea / name).write_text(json.dumps(doc), encoding="utf-8")
        group = _got(client.post(f"/api/v1/org/{ea}/channels", headers=H["ann"], json={
            "kind": "group", "title": kind("message"), "members": ["dir_finance"]}))
        _got(client.post(f"/api/v1/org/{ea}/channels/{group['channel_id']}/messages", headers=H["ann"], json={
            "body": "zqmessagewordszq", "idempotency_key": "g162-1", "needs_ack": True}))
        sees["zqmessagewordszq"] = set()
        put("assignments.json", {"assignments": [
            {"objective": kind("assignment"), "created_by": ids["ann"], "created_at": THEN, "holder": "person", "state": "open",
             "responsible_seat": "dir_finance", "review_seat": "cascade_cto", "assignment_id": "as-000000000001"}]})
        put("challenges.json", {"challenges": [{"challenge_id": "cg-000000000001", "title": kind("challenge"), "state": "open",
                                                "judges": [ids["q"]], "created_at": THEN, "judgements": []}]})
        put("mentoring.json", {"offers": [], "pairs": [{"pair_id": kind("mentor"), "state": "asked", "mentor": ids["bo"],
                                                        "mentee": ids["q"], "mentee_at": THEN}]})
        put("meetings.json", {"meetings": [{
            "meeting_id": "mt-000000000001", "title": kind("minutes"), "kind": "ordinary", "organiser": ids["q"],
            "invitees": [ids["ann"]], "state": "scheduled", "drafts": [{"draft_id": "dr-1", "made_at": THEN}]}]})
        put("ai_roles.json", {"roles": [], "drafts": [{"draft_id": kind("aidraft"), "asked_by": ids["bo"],
                                                       "channel_id": group["channel_id"], "made_at": THEN}]})
        from agentic_core.api import accessibility as AX
        monkeypatch.setattr(AX, "kept_reports", lambda: [{"id": kind("barrier"), "about": AX.BARRIER, "words": "zqbarrierwordszq",
                                                          "page": "", "reply_to": "", "left_at": THEN, "state": AX.WAITING}])
        sees["zqbarrierwordszq"] = set()                                # its words: on the list to nobody
        assert len(WC.READ_KINDS) == 21, "a kind was added: ask for it here as well"

        #  every caller by a real request: each account, and the issued key of each person something waits on
        def key_of(name, n):
            raw = core.API_KEY_MARK + f"{n:x}123456789abcdef"[:16] * 3
            u = core._load_users()
            u[name]["api_keys"] = [{"key_id": f"g162key{n}", "key_prefix": raw[:core.API_KEY_PREFIX_LEN], "created_at": THEN,
                                    "hashed_key": core._pwd_ctx.hash(raw)}]
            core._save_users(u)
            return {"Authorization": "Bearer " + raw}
        keys = {f"key of {k}": key_of(n, i) for i, (k, n) in enumerate((
            ("pat", "g162-pat"), ("ann", N["ann"]), ("bo", N["bo"]), ("q", N["q"]), ("adm2", "g162-adm2")), 1)}
        assert {"ann", "bo", "q", "r", "adm", "pat", "sam", "adm2", "ai"} <= set(H), sorted(H)

        def shown(h):
            r = client.get("/api/v1/waiting", headers=h)
            return {w for w in sees if w in json.dumps(r.json())} if r.status_code == 200 else {r.status_code}
        for who, h in H.items():
            want = {w for w, may in sees.items() if who in may}
            assert shown(h) == want or shown(h) <= {401, 403}, (who, "is shown", shown(h) - want, "is not shown", want - shown(h))
        assert all(any(w in shown(H[k]) for k in may) for w, may in sees.items() if may), "a kind nobody was shown proves nothing"
        for who, h in keys.items():
            assert shown(h) <= {401, 403}, (who, shown(h))
        assert shown({}) == {401}
        r = client.get("/api/v1/waiting", headers=keys["key of pat"])
        assert r.status_code == 200 and "unread" in r.json(), "the key works, and is shown none of them"

        #  a former member: the seat ended, and everything of the organisation with it
        _got(client.post(f"/api/v1/people/{ea}/seats/dir_finance/leave", headers=H["bo"]))
        assert shown(H["bo"]) == set()
        #  a new account under an old name: the earlier person's records are not its own
        u = core._load_users()
        u["g162-pat"] = _account(core, "g162-pat", "g162-pat-id-0002")
        u[N["ann"]] = _account(core, N["ann"], "g162-ann-id-0002")
        core._save_users(u)
        assert shown(signed("g162-pat")) == set() == shown(signed(N["ann"]))
        #  and an account whose access was taken away is answered nothing
        u = core._load_users()
        assert M.current(mid) is not None
        token = signed("g162-sam")
        del u["g162-sam"]
        core._save_users(u)
        assert shown(token) == {401}
    finally:
        core._save_users(json.loads(before))
        _done(W)
