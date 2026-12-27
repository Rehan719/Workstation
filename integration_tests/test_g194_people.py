"""G194 - THE LEAD TOLD HOW LONG, A CHILD'S OWN WAY TO THE OPEN PAGES, COMPLAINTS, A YES TAKEN BACK, OTHER LANGUAGES.

    test_fu3477_  the safeguarding lead is told on every page that a concern waits and for how long, and nothing else of it
    test_fu3594_  a signed-in child reaches the three open pages from child mode (FU-3561 beside it); the lead alone reads it
    test_fu3592_  an administrator is shown when the complaints page turned people away
    test_fu3593_  a removal says why, and the person who complained reads it
    test_fu3581_  a representative takes back their own yes until the act is made, and an older copy revives nothing
    test_fu3469_  a ruling asked in another language with no question mark waits for a person

Made-up people, words and records in this test's own files; sign-in is set by monkeypatch in this process only."""
from __future__ import annotations

import copy
import json
import pathlib
import sys
from datetime import datetime, timedelta, timezone

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_g155_audit_gaps import CHILD, WORDS, people  # noqa: E402,F401
from test_g164_owner_rulings import g60_client, move  # noqa: E402,F401
from test_g180_review2 import two  # noqa: E402,F401
from test_mvp_spine import client  # noqa: E402,F401

DC = "/api/v1/support/data-complaints"
AX = "/api/v1/support/accessibility-reports"
KID = "/api/v1/child-mode"
SAID = "g194 made-up words of a child about what is known of them"


def _ago(**kw):
    return (datetime.now(timezone.utc) - timedelta(**kw)).strftime("%Y-%m-%dT%H:%M:%SZ")


# ── FU-3477 ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_fu3477_the_lead_is_told_on_every_page_that_one_waits_and_for_how_long_and_nothing_else(people):   # noqa: F811
    from agentic_core.auth import child_accounts as ca
    c, H = people["client"], people["H"]

    def said(who="lead"):
        r = c.get("/api/v1/auth/me", headers=H[who])
        assert r.status_code == 200 and not [x for x in (WORDS, CHILD["username"], CHILD["child"]["display_name"], "made-up-page")
                                             if x in r.text], "a word of the concern, or who sent it, is on every page"
        return (r.json().get("safeguarding") or {}).get("said")
    assert said() is None
    ca.tell(CHILD, WORDS, "/made-up-page")
    ca.tell(CHILD, WORDS + " again", "/made-up-page")
    rows = [json.loads(x) for x in ca.queue_path().read_text(encoding="utf-8").splitlines()]
    rows[1]["at"] = _ago(days=3, minutes=5)                          # the longest is said, whichever was sent first
    ca.queue_path().write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    assert said() == f"{ca.WAITS} It has been waiting 3 days." and said("adm") is None and said("one") is None
    rows[0]["at"] = "made-up"
    ca.queue_path().write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    assert said() == f"{ca.WAITS} How long it has waited is not known.", "a time not read was taken for a short one"
    #  every page: the notice stands in the shell, above whatever page is open, and names where to open it
    shell = (ROOT / "apps/workstation-superapp/src/components/layout/Shell.tsx").read_text(encoding="utf-8")
    assert "<SafeguardingLeadNotice" in shell
    #  nothing is sent away from the platform for it (the Owner has not said that anything is)
    src = (ROOT / "agentic_core/auth/child_accounts.py").read_text(encoding="utf-8")
    assert not [w for w in ("smtplib", "httpx", "requests.post", "urlopen", "aiohttp") if w in src]


# ── FU-3594, FU-3561 ────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def kid(people, monkeypatch, tmp_path):                                                               # noqa: F811
    """Person `one` stands for a signed-in child, on empty stores and counters."""
    from agentic_core.api import accessibility as ax, child_mode as cm, data_complaints as api
    from agentic_core.auth import child_accounts as ca, core
    from agentic_core.support import data_complaints as dc
    monkeypatch.setattr(dc, "_path", lambda: tmp_path / "data_complaints.json")
    monkeypatch.setattr(ax, "STORE", tmp_path / "accessibility_reports.json")
    monkeypatch.setattr(ax, "_from", {})
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    monkeypatch.setattr(api, "_AWAY", {})
    acct = {**CHILD, "user_id": "g194-kid", "child": {**CHILD["child"], "age_band": "8-10"}}
    real = cm._child
    monkeypatch.setattr(cm, "_child", lambda u: acct if isinstance(u, dict) and u.get("username") == "g155-one" else real(u))
    monkeypatch.setattr(ca, "_feature_now", lambda a, f: {"id": f["id"]})
    monkeypatch.setattr(ca, "child_theme", lambda a: "light")
    return people


def _post(P, who, url, body):
    return P["client"].post(url, headers=P["H"][who], json=body)


def test_fu3594_a_child_reaches_the_open_pages_from_child_mode_and_only_the_lead_reads_what_they_write(kid, monkeypatch):
    from agentic_core.auth import child_ways as cw, core
    c, H = kid["client"], kid["H"]
    #  in child mode the open doors are shut to a child and these are open, with the ways to get help on the same answer
    assert not core.child_may_call("POST", DC) and core.child_may_call("POST", f"{KID}/my-information")
    home = c.get(f"{KID}/home", headers=H["one"]).json()
    assert set(home["ways"]) == {"my_information", "hard_to_use", "kept_here"} and "999" in " ".join(home["tell_someone"]["urgent"])
    assert home["ways"]["my_information"]["who"] == cw.READ_BY
    made = _post(kid, "one", f"{KID}/my-information", {"words": SAID})
    assert made.status_code == 200, made.text
    got = made.json()
    hard = _post(kid, "one", f"{KID}/hard-to-use", {"words": SAID + " too small"}).json()
    assert got["said"] == hard["said"] == cw.KEPT_LEAD and got["number"] and got["key"] and "key" not in hard
    #  which child wrote it is nowhere in the stores
    for name in ("data_complaints.json", "accessibility_reports.json"):
        kept = (kid["tmp"] / name).read_text(encoding="utf-8")
        assert '"from_a_child": true' in kept and not [x for x in ("g155-one", "g194-kid", CHILD["username"]) if x in kept], name
    #  another administrator is shown that it is there and no word of it, and may not answer or remove it
    seen = c.get(DC, headers=H["adm"])
    row = seen.json()["complaints"][0]
    assert SAID not in seen.text and row["words"] is None and "safeguarding lead" in row["for_the_lead"]
    act = f"{DC}/{got['number']}"
    for url, body in ((f"{act}/look", {"turn": 1, "note": ""}),
                      (f"{act}/answer", {"turn": 1, "outcome": row and next(iter(seen.json()["outcomes"])), "answer": "made-up answer to a child"}),
                      (f"{act}/remove", {"confirm_reference": got["number"], "why": "made-up: no reason"})):
        r = _post(kid, "adm", url, body)
        assert r.status_code == 403 and "Nothing was changed" in r.text and SAID not in r.text, (url, r.text)
    listed = c.get(AX, headers=H["adm"])
    assert listed.status_code == 200 and SAID not in listed.text and "safeguarding lead" in listed.json()["reports"][0]["for_the_lead"]
    assert _post(kid, "adm", f"{AX}/{hard['number']}/answered", {"remove_words": hard["number"]}).status_code == 403
    #  the lead reads both, and answers; the child reads the answer with the number and the code, and no name in it
    assert c.get(DC, headers=H["lead"]).json()["complaints"][0]["words"] == SAID
    assert SAID in c.get(AX, headers=H["lead"]).text
    waits = lambda who: json.dumps(c.get("/api/v1/waiting", headers=H[who]).json())                      # noqa: E731
    assert got["number"] in waits("lead") and got["number"] not in waits("adm") and hard["number"] not in waits("adm")
    none = _post(kid, "one", f"{KID}/my-information/answer", {"reference": got["number"], "key": got["key"]}).json()
    assert none == {"said": cw.stands("received"), "answers": []}
    outcome = next(iter(seen.json()["outcomes"]))
    r = _post(kid, "lead", f"{act}/answer", {"turn": row["turn"], "outcome": outcome, "answer": "made-up answer to a child"})
    assert r.status_code == 200, r.text
    read = _post(kid, "one", f"{KID}/my-information/answer", {"reference": got["number"], "key": got["key"]})
    assert read.json()["said"] == cw.stands("answered") and "made-up answer to a child" in read.json()["answers"][0]
    assert "g155-lead" not in read.text
    #  with no lead known the child is told so first, and an administrator is told that it waits and still reads no word
    monkeypatch.setenv("WORKSTATION_OWNER_ID", "")
    home = c.get(f"{KID}/home", headers=H["one"]).json()
    assert home["ways"]["my_information"]["who"] == home["ways"]["hard_to_use"]["who"] == cw.READ_BY_NOBODY
    more = _post(kid, "one", f"{KID}/my-information", {"words": SAID}).json()
    assert more["said"] == cw.KEPT_NOBODY and more["number"] in waits("adm") and SAID not in c.get(DC, headers=H["adm"]).text


def test_fu3594_a_childs_refusal_is_in_a_childs_words_and_nobody_else_uses_the_door(kid):
    from agentic_core.auth import child_ways as cw
    c = kid["client"]
    short = _post(kid, "one", f"{KID}/my-information", {"words": "x"})
    assert short.status_code == 422 and short.json()["detail"] == cw.refused(422)
    long = _post(kid, "one", f"{KID}/hard-to-use", {"words": "y" * 9000})
    assert long.status_code in (413, 422) and long.json()["detail"] == cw.refused(long.status_code)
    wrong = _post(kid, "one", f"{KID}/my-information/answer", {"reference": "DC-00000000", "key": "made-up"})
    assert wrong.status_code == 404 and wrong.json()["detail"] == cw.refused(404)
    codes = [_post(kid, "one", f"{KID}/hard-to-use", {"words": SAID}) for _ in range(12)]
    assert codes[-1].status_code == 429 and codes[-1].json()["detail"] == cw.refused(429)
    for url in ("my-information", "my-information/answer", "hard-to-use"):
        assert _post(kid, "two", f"{KID}/{url}", {"words": SAID}).status_code in (403, 404, 409), url
        assert c.post(f"{KID}/{url}", json={"words": SAID}).status_code in (401, 403), url


def test_fu3594_the_words_are_short_plain_and_promise_nothing():
    from agentic_core.auth import child_ways as cw
    import re
    words = json.dumps([cw.said(True), cw.said(False), cw.said(True, True), cw.kept(True, True, True), cw._DECIDED, cw.kept(True, True), cw.kept(False, False), cw._REFUSED, cw._STANDS, cw.NOT_KEPT])
    assert not re.search(r"\b(?:data|complaint|accessibility|administrator|browser storage|regulator|submit|privacy|safeguarding)\b", words, re.I)
    for text in (v for v in vars(cw).values() if isinstance(v, str) and v != cw.__doc__ and v[:1].isupper()):
        assert max(len(s.split()) for s in re.split(r"[.!?]", text)) <= 24, text
    assert "will read" not in words and "We cannot say when" in cw.READ_BY


# ── review 1 of G194 ────────────────────────────────────────────────────────────────────────────────────────────────
def test_g194r1_a_complaint_about_the_lead_never_lands_with_the_lead_and_does_not_wait_unseen(kid):
    """The lead is shown nothing of it, not that it is there; another administrator is told, reads it and answers; the child
    is told who before writing, and is told when there is nobody."""
    from agentic_core.auth import child_accounts as ca, child_ways as cw, core
    c, H = kid["client"], kid["H"]
    way = lambda: c.get(f"{KID}/home", headers=H["one"]).json()["ways"]["my_information"]                # noqa: E731
    waits = lambda who: json.dumps(c.get("/api/v1/waiting", headers=H[who]).json())                      # noqa: E731
    assert way()["about_reader_who"] == cw.ABOUT_READER_WHO
    got = _post(kid, "one", f"{KID}/my-information", {"words": SAID, "about_the_reader": True}).json()
    n, act = got["number"], f"{DC}/{got['number']}"
    assert got["said"] == cw.KEPT_ANOTHER
    for show in ("waiting", "finished"):
        seen = c.get(f"{DC}?show={show}", headers=H["lead"])
        assert n not in seen.text and SAID not in seen.text and seen.json()["waiting"] == seen.json()["kept"] == 0
    assert n not in waits("lead") and ca.read_queue() == ([], 0) and n in waits("adm")
    outcome = next(iter(c.get(DC, headers=H["adm"]).json()["outcomes"]))
    for url, body in ((f"{act}/look", {"turn": 1, "note": ""}), (f"{act}/answer", {"turn": 1, "outcome": outcome, "answer": "made-up answer"}),
                      (f"{act}/remove", {"confirm_reference": n, "why": "made-up: no reason"})):
        assert _post(kid, "lead", url, body).status_code == 404, url
    row = c.get(DC, headers=H["adm"]).json()["complaints"][0]
    assert row["words"] == SAID and row["about_the_lead"] is True and "for_the_lead" not in row
    assert _post(kid, "adm", f"{act}/answer", {"turn": 1, "outcome": outcome, "answer": "made-up answer"}).status_code == 200
    #  the child reads it in a child's words, never the adult's sentence
    read = _post(kid, "one", f"{KID}/my-information/answer", {"reference": n, "key": got["key"]}).json()
    assert read["answers"] == [f"{cw._DECIDED[outcome]} made-up answer"]
    from agentic_core.support import data_complaints as dc
    assert set(cw._DECIDED) == set(dc.OUTCOMES)
    #  the tick is the child's alone: the open door does not take it
    assert _post(kid, "two", DC, {"words": SAID, "about_the_reader": True}).status_code == 422
    #  no other administrator who is a person (an AI's account is none): the child is told so, before and after
    users = core._load_users()
    users["g155-adm"]["role"] = "user"
    for name, a in users.items():
        if name not in ("g155-lead", "g155-ai") and a.get("role") == "admin":
            a["role"] = "user"
    core._save_users(users)
    assert way()["about_reader_who"] == cw.ABOUT_READER_NOBODY and "Childline" in cw.ABOUT_READER_NOBODY
    assert _post(kid, "one", f"{KID}/my-information", {"words": SAID, "about_the_reader": True}).json()["said"] == cw.KEPT_NOBODY


def test_g194r1_what_a_child_writes_is_put_before_the_lead_the_concerns_way_at_once(kid, monkeypatch):
    from agentic_core.auth import child_accounts as ca
    c, H = kid["client"], kid["H"]
    notice = lambda who: (c.get("/api/v1/auth/me", headers=H[who]).json().get("safeguarding") or {}).get("said") or ""   # noqa: E731
    assert notice("lead") == ""
    a = _post(kid, "one", f"{KID}/my-information", {"words": SAID}).json()["number"]
    assert notice("lead").startswith(ca.WAITS)
    b = _post(kid, "one", f"{KID}/hard-to-use", {"words": SAID}).json()["number"]
    rows, unread = ca.read_queue()
    assert unread == 0 and [n in r["text"] for n, r in zip((a, b), rows)] == [True, True]
    kept = ca.queue_path().read_text(encoding="utf-8")
    assert not [x for x in (SAID, "g155-one", "g194-kid", CHILD["username"]) if x in kept], "its words or its writer are kept twice"
    opened = _post(kid, "lead", f"{KID}/safeguarding/{rows[0]['id']}/open", {})
    assert opened.status_code == 200 and a in opened.text

    #  a line that cannot be written is never left as told
    def full(line):
        raise OSError("made-up full disk")
    monkeypatch.setattr(ca, "_append", full)
    r = _post(kid, "one", f"{KID}/my-information", {"words": SAID})
    assert r.status_code == 503 and r.json()["detail"] == ca.MAY_NOT_BE_KEPT


# ── FU-3592, FU-3593 ────────────────────────────────────────────────────────────────────────────────────────────────
def test_fu3592_an_administrator_is_shown_when_the_page_turned_people_away(kid, monkeypatch):
    from agentic_core.support import data_complaints as dc
    c, H = kid["client"], kid["H"]
    assert c.get(DC, headers=H["adm"]).json()["turned_away"] == []
    for _ in range(40):
        r = c.post(DC, json={"words": "g194 made-up words from one stranger"})
        if r.status_code == 429:
            break
    assert r.status_code == 429
    said = c.get(DC, headers=H["adm"]).json()["turned_away"]
    assert len(said) == 1 and "turned people away 1 time since" in said[0] and "stranger" not in said[0] and "testclient" not in said[0]
    monkeypatch.setattr(dc, "KEPT_MOST", 1)
    assert _post(kid, "two", DC, {"words": "g194 made-up words, the store full"}).status_code == 503
    assert any("too many complaints are waiting" in s for s in c.get(DC, headers=H["adm"]).json()["turned_away"])
    assert "turned_away" not in c.get(f"{DC}/about").text


def test_fu3593_a_removal_says_why_and_the_person_who_complained_reads_it(kid):
    c, H = kid["client"], kid["H"]
    m = _post(kid, "two", DC, {"words": "g194 made-up words to be removed"}).json()
    at = f"{DC}/{m['reference']}/remove"
    for body in ({"confirm_reference": m["reference"]}, {"confirm_reference": m["reference"], "why": "  x "}):
        assert _post(kid, "adm", at, body).status_code == 422
    assert c.get(DC, headers=H["adm"]).json()["complaints"][0]["words"], "a removal refused took the words out"
    why = "made-up: the person asked for it"
    assert _post(kid, "adm", at, {"confirm_reference": m["reference"], "why": why}).status_code == 200
    read = _post(kid, "two", f"{DC}/read", {"reference": m["reference"], "key": m["key"]})
    assert read.json()["state"] == "removed" and why in json.dumps(read.json()["steps"]) and "g155-adm" not in read.text


# ── FU-3581 ─────────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("when", ["before the Board", "after the Board"])
def test_fu3581_a_yes_is_taken_back_until_the_act_dated_named_and_an_older_copy_revives_nothing(two, when):   # noqa: F811
    t, m = two, two.m
    r = t.ask()
    t.say(r)
    if when == "after the Board":
        m.ratify("board", r["cca_id"])
    cid, back = r["cca_id"], f"{t.base}/approvals/{r['cca_id']}/take-back"
    older = copy.deepcopy(m.CC._load_change(cid))
    row = next(a for a in t.rows() if a["id"] == cid)
    assert row["take_back"] is True and row["payload_sha256"] == r["payload_sha256"]
    #  nobody else, not by a key, and not another request's digest
    body = {"payload_sha256": r["payload_sha256"]}
    m.post("a", back, body, 404)
    m.post("board", back, body, 404)
    m.post(m.key("rep"), back, body, 403)
    m.post("rep", back, {"payload_sha256": "0" * 64}, 409)
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as e:                          # and at Change Control's own door, whatever the route let in
        m.CC.representative_takes_back(cid, r["payload_sha256"], {"username": m.full["a"], "user_id": f"{m.full['a']}-id", "role": "user"}, t.mid)
    assert e.value.status_code == 404
    assert m.CC._load_change(cid) == older
    got = m.post("rep", back, body)["taken_back"]
    assert got["said"] == m.CC.TAKEN_BACK
    kept = m.CC._load_change(cid)
    e = next(e for e in kept["audit_trail"] if e["event"] == m.CC.TAKEN_BACK_EVENT)
    assert e["ts"] and e["user_id"] == m.rep["user_id"] and e["mandate_id"] == t.mid and e["by_verified"] is True
    assert kept["status"] == "rejected" and [x for x in kept["audit_trail"] if x["event"] == "approved"], "the yes is gone from the record"
    assert cid not in [a["id"] for a in t.rows()]
    m.ratify("board", cid, 409)
    t.join(r, 403)
    m.post("rep", back, body, 404)
    #  an older copy of the change that still says approved, put back by itself
    m.CC._update_change(cid, lambda c: (c.clear(), c.update(copy.deepcopy(older))))
    if when == "before the Board":
        m.ratify("board", cid)
    t.join(r, 403)
    assert next(x for x in t.XW.exceptions(t.mid, m.rep) if x["exception_id"] == t.exc[0])["state"] == "open"
    #  asked again, it is a new request
    again = t.both()
    assert again["cca_id"] != cid
    t.join(again)


@pytest.mark.parametrize("cut", [False, True])
def test_fu3581_a_yes_whose_act_is_made_is_not_taken_back_and_nothing_is_changed(two, cut):                  # noqa: F811
    """`cut`: the act was written and the server stopped before the yes was marked used; the act's own record names it."""
    t, m = two, two.m
    r = t.both()
    with m.mp.context() as mp:
        if cut:
            mp.setattr(t.XW, "_use_up", lambda ex: None)
        t.join(r)
    was = m.CC._load_change(r["cca_id"])
    out = m.post("rep", f"{t.base}/approvals/{r['cca_id']}/take-back", {"payload_sha256": r["payload_sha256"]}, 409)
    assert out["detail"] == m.CC.ACT_MADE and m.CC._load_change(r["cca_id"]) == was


def test_fu3581_a_yes_to_a_cutover_can_be_taken_back_too(two):                                               # noqa: F811
    """Every kind both must agree to is listed once agreed, so that its yes can be taken back."""
    from agentic_core.migration import centre as CE, execute as X
    t, m = two, two.m
    kinds = [k for k in X.AGREED_KINDS if k != "migration.remediate_sensitive"]
    assert kinds
    for kind in kinds:
        row = {"cca_id": "cca-0000000194", "kind": kind, "tier": "high", "args": {}, "payload_sha256": "0" * 64,
               "expires_at": "2027-01-01T00:00:00Z", "yes_by": m.rep["user_id"], "used": False, "filed_by": None}
        with m.mp.context() as mp:
            mp.setattr(m.CC, "migration_pending", lambda mid, half_agreed=False, agreed=False: [dict(row)] if agreed else [])
            got = [a for a in CE.pending(t.mid, m.rep) if a["kind"] == "agreed"]
            assert [a.get("take_back") for a in got] == [True], kind
            row["used"] = True
            assert [a for a in CE.pending(t.mid, m.rep) if a["kind"] == "agreed"] == [], kind


# ── FU-3469 ─────────────────────────────────────────────────────────────────────────────────────────────────────────
LISTED = {"French": "J'ai une question, prier avec du vernis sur les ongles", "Spanish": "No entiendo como rezar con las unas pintadas",
          "Portuguese": "Quero entender como rezar com as unhas pintadas", "German": "Meine Frage ist das Beten mit Nagellack",
          "Italian": "Vorrei capire come pregare con lo smalto sulle unghie", "Dutch": "Mijn vraag gaat over bidden met nagellak",
          "Turkish": "Oje surulu iken namaz kilmak dogru mu bilmiyorum", "Malay": "Soalan saya tentang solat dengan cat kuku"}
NOT_LISTED = {"Swahili": "Naomba kujua kusali sala bila udhu safarini", "Bosnian": "Zanima me mogu li klanjati namaz bez abdesta",
              "Somali": "Waxaan rabaa inaan ogaado salaad aan weyso lahayn", "Hausa": "Ina so in san yin salla ba tare da alwala ba"}
ENGLISH = ["Quran memorisation timetable uploaded", "Ramadan revision timetable attached", "New Quran app", "Salat times Sunday",
           "Zakat worksheet answers: see page four", "Namaz room door code changed"]


def test_fu3469_a_ruling_asked_in_another_language_with_no_question_mark_waits_and_an_ordinary_post_does_not():
    import inspect
    from agentic_core.religious_domain.community import boards as bo
    from test_g150_words import ORDINARY_POSTS
    from test_g158_waiting_items import PLAIN_ENGLISH, PLAIN_NOT_RULINGS
    asked = {**LISTED, **NOT_LISTED}
    assert not [t for t in asked.values() if "?" in t]
    assert {k: bo._unsure(t) for k, t in asked.items()} == {k: "language" for k in asked}
    assert not [k for k, t in NOT_LISTED.items() if {w for w in t.lower().split() if w in bo._ELSEWHERE}], "a listed language's words"
    assert [t for t in [*PLAIN_ENGLISH, *PLAIN_NOT_RULINGS, *ORDINARY_POSTS, *ENGLISH] if bo._unsure(t)] == []
    assert all(bo.not_read(t) for t in asked.values()), "Ask a Scholar's AI reads by the same lists"
    assert "gateway" not in inspect.getsource(bo._worship_unread) + inspect.getsource(bo._not_english)
