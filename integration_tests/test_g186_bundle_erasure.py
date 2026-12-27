"""merged round G186 (FU-3516, P16.21 clause 4) - WHAT AN ERASURE REACHES IS IN THE PERSON'S OWN FILE, or is one of the
safety, security and administration records the Owner let it leave out, each named with why and how to ask; and what an
erasure cannot reach is said in its own record and in the file. Every person is made up."""
from __future__ import annotations

import base64
import hashlib
import json
import pathlib
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentic_core.retention import KEPT  # noqa: E402
from integration_tests.bundle_erasure_table import ERASED_AND_CARRIED, wrong  # noqa: E402
from integration_tests.test_g47_guardian import _family, _g47_child_signs_in, client  # noqa: E402,F401
from integration_tests.test_g159_bundle import EQUAL, _held, _person, _put, _whole, biz  # noqa: E402,F401

CONSENT, DAYS = "a child's consent record", "a child's days, limits and theme"


def test_g186_the_erasures_own_table_and_the_files_rules_say_the_same(monkeypatch):
    from agentic_core import retention as R
    from agentic_core.auth import erase_person as EP
    from agentic_core.migration import bundle as B
    assert wrong() == []
    #  three rows take nothing of a person's that is not elsewhere: said here, so a fourth is a decision
    #  CHANGED ON PURPOSE (G186 step 5, FU-9911): the rows an Owner's script set aside, which the file says are not in it
    assert [k for k, v in ERASED_AND_CARRIED.items() if not v] == ["pricing_terms_kept.json", "quarantine", "migration_bundles"]
    #  a store added tomorrow to either half of the erasure's table is red until it is in one of the two
    assert wrong(erasers={**R.ERASERS, "tomorrow.json": 1}) and wrong(hooks={**EP.HOOKS, "tomorrow": 1})
    #  a rule taken away is red for the store it read
    monkeypatch.setattr(B, "PERSON_PARTS", tuple(r for r in B.PERSON_PARTS if r[0] != "people/seats.json"))
    assert wrong() == ["people/seats.json: no rule reads people/seats.json"]


def test_g186_the_file_names_each_exception_with_why_and_how_to_ask_and_the_same_to_everybody(biz):  # noqa: F811
    from agentic_core.api.migrations import OMITTED_ROWS_MOST, _omitted_header
    from agentic_core.migration import bundle as B
    _z, man = _person(biz)
    said = {o["path"]: o["why"] for o in man["omitted"]}
    for kind, what, why in B.THE_EXCEPTION:
        assert said[f"{kind}: {what}"] == f"{kind} records: {why}. {B.ASK}"
    assert all(len(w) <= 300 for w in said.values()) and all(len(p) <= 200 for p in said)
    assert "a score still held" in " ".join(said) and "the answer composed" in " ".join(said)     # two safety records by field
    assert len(said) <= OMITTED_ROWS_MOST, "the page cuts the list"
    assert len(_omitted_header(man["omitted"])) < 14_000, "a proxy may take 16 KB of headers and no more"
    assert "leaves the words of a change request you filed" in " ".join(said.values()) and "FU-3830" in KEPT["change control"]     # the report says it too
    assert "nobody's name" in B.UNOWNED_SAID and "Owner's to set" in B.UNOWNED_SAID and B.UNOWNED_SAID in said.values()


def test_g186_a_person_takes_what_they_sent_and_what_was_streamed_to_them(biz):  # noqa: F811
    """Their uploads' and shared recordings' bytes, and their AG-UI runs; never another's, and never a file that would carry
    a key; restored beside the records."""
    from agentic_core.interop.agui import log
    from agentic_core.migration import bundle as B, restore as RS
    me, b, data = biz["rep"], biz["who"]["b"], biz["data"]
    raw = {"mine": b"MY-BYTES" + bytes(range(256)) * 900 + b"\0" * 400_000, "theirs": b"THEIR-BYTES", "key": b"k = sk-ant-" + b"a1B2" * 12}
    _put(data, "ingestion_registry.json", [
        {"file_id": f"f-{k}", "filename": f"{k}.bin", "stored_name": f"{k}.bin", "owner_id": (b if k == "theirs" else me)["username"]}
        for k in raw] + [{"file_id": "f-up", "filename": "up", "stored_name": "../support_tickets.json", "owner_id": me["username"]}])
    _put(data, "support_tickets.json", [{"id": "t1", "user_id": b["username"], "query": "THEIR-TICKET"}])     # a snapshot copies it
    (data / "uploads").mkdir()
    for k, v in raw.items():
        (data / "uploads" / f"{k}.bin").write_bytes(v)
    (data / "qep_circle_recordings").mkdir()
    shares = []
    for n, p in ((1, me), (2, b)):
        sid = f"s-{n:016x}"
        shares.append({"id": sid, "what": "recording", "learner": p["username"], "learner_id": p["user_id"], "kind": "audio/webm"})
        (data / "qep_circle_recordings" / f"{sid}.bin").write_bytes(f"VOICE-{n}".encode())
    _put(data, "qep_circle.json", {"shares": shares})
    for p, w in ((me, "MY-STREAM"), (b, "THEIR-STREAM")):
        d = data / "agui" / log.account_folder(p["user_id"])
        d.mkdir(parents=True)
        (d / "run-1.jsonl").write_text(json.dumps({"row": "ev", "event": {"type": "TEXT", "delta": w}}) + "\n", encoding="utf-8")
    z, man = _person(biz)
    rows = {}
    for r in _held(z)["own_parts"]:
        rows.setdefault(r["kept_in"], []).append(r["record"])
    assert [(r["name"], r["sha256"], base64.b64decode(r["base64"])) for r in rows["uploads/*"][:1]] == [
        ("mine.bin", hashlib.sha256(raw["mine"]).hexdigest(), raw["mine"])]
    assert rows["uploads/*"][1:] == [{"name": "key.bin", "bytes": len(raw["key"]), "not_in_this_file": B.FILE_SECRET_SAID},
                                     {"name": "up", "not_in_this_file": B.FILE_ELSEWHERE_SAID}]
    assert [base64.b64decode(r["base64"]) for r in rows["qep_circle_recordings/*"]] == [b"VOICE-1"]
    assert [r["rows"][0]["event"]["delta"] for r in rows["agui/*"]] == ["MY-STREAM"]
    assert [o["count"] for o in man["omitted"] if o["why"] == B.FILE_SECRET_SAID] == [1]
    assert "THEIR-STREAM" not in _whole(z)
    assert RS.restore(z, biz["tmp"] / "back", by=me)["round_trip"] == EQUAL
    assert "MY-STREAM" in (biz["tmp"] / "back" / "migration_bundle" / "own_parts.jsonl").read_text(encoding="utf-8")


def _family_files(client, monkeypatch, tmp_path):  # noqa: F811
    """Two guardians (adult review accounts the Owner's command makes) with a child each, a plain user and an administrator,
    signed in; what each child did, planted as its own writers keep it. Returns the names, the accounts and `file(who)`:
    the bytes of the person's own finished file, as the page's route sends it, or the status it was refused with."""
    from agentic_core import config
    from agentic_core.auth import child_accounts as CA
    _pw, N, hd, A = _family(client, monkeypatch, tmp_path)
    monkeypatch.setitem(config.settings.__dict__, "data_dir", str(tmp_path / "g47-data"))
    now, today = CA._now(), CA._now()[:10]
    CA._write_store(CA.facts_path(), {A[c]["user_id"]: {
        "sittings": {f"SITTING-KEY-{c}": {"start": now, "last": now, "via": "code", "day": today}},
        "portions": [{"surah": s, "from_ayah": 5, "to_ayah": 7, "on": today}],
        "recordings": [{"verse": f"{s}:5", "on": today, "file": f"SECRET-FILE-{c}.wav"}]} for s, c in ((3, "c1"), (4, "c2"))})

    def file(who):
        r = client.post("/api/v1/migrations/bundles/me", headers=hd[who])
        if r.status_code != 200:
            return r.status_code
        z = tmp_path / f"{who}-{uuid.uuid4().hex[:6]}.zip"
        z.write_bytes(r.content)
        return z
    return N, hd, A, file


def _childs(z):
    return {(r["kept_in"], r["record"]["child"]): r["record"] for r in _held(z)["own_parts"] if r["kept_in"] in (CONSENT, DAYS)}


def test_g186_a_childs_records_are_in_its_own_guardians_file_as_the_page_shows_them_and_in_nobody_elses(client, monkeypatch, tmp_path):  # noqa: F811
    """The children's own rules, not made up here: accounts made by the Owner's command, files taken over the route."""
    from agentic_core.auth import child_accounts as CA
    N, hd, A, file = _family_files(client, monkeypatch, tmp_path)
    z = file("g1")
    got = _childs(z)
    assert set(got) == {(CONSENT, N["c1"]), (DAYS, N["c1"])}
    page = client.get(f"/api/v1/child-mode/guardian/{N['c1']}/view", headers=hd["g1"]).json()
    #  CHANGED ON PURPOSE (step 3 review 1; FU-9907, the Owner's word): the page, less what it says of kept recordings
    assert any(d.pop("recorded") for d in page["days"]) and "reading(s) kept" in page["digest"].pop()
    assert got[DAYS, N["c1"]] == {**page, "recordings": CA.KEPT_NEVER_IN_A_FILE} and page["days"], "wider or narrower than the page"
    kid = next(k for k in client.get("/api/v1/child-mode/guardian", headers=hd["g1"]).json()["children"] if k["child"] == N["c1"])
    assert got[CONSENT, N["c1"]] == {k: v for k, v in kid.items() if k != "notice"}
    #  another guardian has their own child and no other; the made-up names are of a fixed list, so accounts tell them apart
    two = file("g2")
    assert set(_childs(two)) == {(CONSENT, N["c2"]), (DAYS, N["c2"])}
    for f, other in ((z, "c2"), (two, "c1")):
        assert N[other] not in _whole(f) and A[other]["user_id"] not in _whole(f)
    for f in (z, two, file("user"), file("adm")):
        assert "SITTING-KEY" not in _whole(f) and "SECRET-FILE" not in _whole(f)       # a key, and what is the child's only
    for f in (file("user"), file("adm")):
        assert _childs(f) == {} and N["c1"] not in _whole(f) and N["c2"] not in _whole(f)
    #  the child has no such door
    child = {"Authorization": "Bearer " + _g47_child_signs_in(client, hd["g1"], N["g1"], N["c1"]).json()["access_token"]}
    assert client.post("/api/v1/migrations/bundles/me", headers=child).status_code == 403
    #  a store of the children's that cannot be read whole gives nothing of it, and no file that says it is whole
    got = _childs(file("g1"))                                                       # the child's sign-in is of their day too
    raw = CA.facts_path().read_bytes()
    CA.facts_path().write_bytes(b"{torn")
    assert file("g1") == 503
    CA.facts_path().write_bytes(raw)
    assert _childs(file("g1")) == got


@pytest.mark.parametrize("how", ["withdrawn", "revoked", "another guardian now", "same name, another account", "adult now", "hold shut"])
def test_g186_a_guardians_ended_link_ends_what_their_file_holds_of_the_child(client, monkeypatch, tmp_path, how):  # noqa: F811
    """After each the guardian's new file, a file begun before it, and a file made before it and restored after, hold nothing
    more of the child than the page shows; and the child's records are then in nobody's file but the new guardian's."""
    from agentic_core.auth import child_accounts as CA, core
    from agentic_core.migration import bundle as B, restore as RS
    N, hd, A, file = _family_files(client, monkeypatch, tmp_path)
    old = file("g1")
    assert len(_childs(old)) == 2
    users = core._load_users()

    def end():
        u = core._load_users()
        if how == "withdrawn":
            (B.folder() / "bnd-part").mkdir(parents=True, exist_ok=True)
            (B.folder() / "bnd-part" / "progress.json").write_text("{}", encoding="utf-8")
            said = CA.withdraw({**users[N["g1"]]}, N["c1"])
            assert not any(B.folder().iterdir()) and any("bundle" in x for x in said["erased"]), "a held file outlived it"
        elif how == "revoked":
            u[N["g1"]][core.REVOKED] = "2026-12-26T00:00:00Z"
        elif how == "another guardian now":
            c = u[N["c1"]]["child"]
            c.update(guardian=N["g2"], guardian_id=A["g2"]["user_id"], consent={
                **c["consent"], "by": N["g2"], "guardian_id": A["g2"]["user_id"]})
        elif how == "same name, another account":
            u[N["g1"]]["user_id"] = "another-account-of-that-name"
        elif how == "adult now":
            u[N["c1"]]["review_mode"] = "adult"
            u[N["c1"]].pop("child")
        else:
            monkeypatch.setattr(CA, "_guardian_open", _shut)
        if how not in ("withdrawn", "hold shut"):
            core._save_users(u)

    def _shut(user):
        raise CA.NotChildMode(CA.NOT_HELD_OPEN)

    def ends_in_the_middle(name, *a, **k):
        if name == "own_parts" and not done:
            done.append(end())
    done = []
    g1 = {**users[N["g1"]]}
    with pytest.raises(B.Refused) as e:                     # ended while the file was being made: it is never finished
        B.export({"person": g1["user_id"]}, by=g1, _rows_hook=ends_in_the_middle)
    assert done and e.value.status in (403, 404, 409), e.value
    #  their account as it is now, its rows as the rules give them: the page's consent record alone while only H17 is shut
    after = B.live_parts(g1["user_id"])
    assert {r["kept_in"] for r in after if r["kept_in"] in (CONSENT, DAYS)} == (
        {CONSENT} if how == "hold shut" else set())
    with pytest.raises(RS.Refused) as e:
        RS.restore(old, tmp_path / "back", by={**core._load_users()[N["g1"]], "user_id": g1["user_id"]})
    assert e.value.status in (403, 409) and not (tmp_path / "back" / "migration_bundle").exists(), e.value
    theirs = {k for k, _kid in _childs(file("g2")) if _kid == N["c1"]}
    assert theirs == ({CONSENT, DAYS} if how == "another guardian now" else set())
    if how == "adult now":                                  # no children's rule gives a grown child these: the file says so
        now = B.live_parts(A["c1"]["user_id"])
        assert {r["kept_in"] for r in now} == {"users.json"}


def test_g186_a_treaty_draft_and_a_circles_teachers_words_and_a_typed_plan_are_their_writers(biz, monkeypatch):  # noqa: F811
    from agentic_core.api.v250 import treaties
    me, b = biz["rep"], biz["who"]["b"]
    monkeypatch.setattr(treaties, "DRAFTS", [
        {"id": f"tr-{p['username']}", "owner_id": p["username"], "owner_account_id": p["user_id"], "terms": w}
        for p, w in ((me, "MY-TERMS"), (b, "THEIR-TERMS"))])
    _put(biz["data"], "qep_circle.json", {"circles": [{"id": f"c-{i}", "educator": p["username"], "educator_id": p["user_id"]}
                                                      for i, p in ((1, me), (2, b))],
                                          "assignments": [{"circle": "c-1", "learner": b["username"], "learner_id": b["user_id"],
                                                           "instruction": "MY-INSTRUCTION", "passage": "1:1"},
                                                          {"circle": "c-2", "learner": "x", "instruction": "THEIR-INSTRUCTION"}],
                                          "shares": [{"circle": "c-1", "learner": b["username"], "learner_id": b["user_id"],
                                                      "note": "THEIR-NOTE-TO-ME"}]})
    _put(biz["data"], "commissions.json", {"bd_plans": {biz["vid"]: {
        me["user_id"]: {"figures": [{"note": "MY-GUESS"}]}, b["user_id"]: {"figures": [{"note": "THEIR-GUESS"}]}}}})
    text = _whole(_person(biz)[0])
    for w in ("MY-TERMS", "MY-INSTRUCTION", "MY-GUESS"):
        assert w in text, w
    assert "THEIR-" not in text and b["username"] not in text and b["user_id"] not in text


def test_g186_a_score_is_in_the_file_once_a_reviewer_released_it_and_not_before(biz):  # noqa: F811
    """care/hold.py's own rule: nobody is shown a held score, its asker included; a decline's note is the reviewer's to them."""
    me = biz["rep"]
    _put(biz["data"], "care/holds.json", [
        {"hold_id": f"h-{s}", "owner": me["username"], "owner_account_id": me["user_id"], "tool": "news2", "state": s,
         "score": {"total": f"SCORE-{s}"}, "note": f"NOTE-{s}"} for s in ("held", "released", "declined")])
    text = _whole(_person(biz)[0])
    assert [w for w in ("SCORE-held", "NOTE-held", "SCORE-released", "NOTE-released", "SCORE-declined", "NOTE-declined") if w in text] == [
        "SCORE-released", "NOTE-released", "NOTE-declined"] and "h-held" in text


def test_g186_a_circles_learner_teacher_and_other_learner_each_take_their_own(client, monkeypatch, tmp_path):  # noqa: F811
    """Finished files, over the route. `rep` is a learner who has not opted in now (the rows are from before): what is held of
    a person is theirs whatever a gate says now (circle.export_of). The teacher takes what they wrote and set, never who a
    learner is or what one wrote; no learner takes another's."""
    from integration_tests.test_g37_migration4 import _people
    from agentic_core import config
    from agentic_core.religious_domain import circle, consent
    data = tmp_path / "data"
    data.mkdir()
    monkeypatch.setitem(config.settings.__dict__, "data_dir", str(data))
    full, who, pw = _people(monkeypatch, tmp_path, "g186c", users=("one", "two", "teach"), admins=("adm",))
    one, two, teach = who["one"], who["two"], who["teach"]
    d = circle._empty()

    def L(p):
        return {"learner": p["username"], "learner_id": p["user_id"]}
    T = {"educator": teach["username"], "educator_id": teach["user_id"]}
    d["educators"] = [{"account": teach["username"], "account_id": teach["user_id"], "named_on": "2026-12-01", "named_by": "x"}]
    d["circles"] = [{"id": "c-1", **T, "made_on": "2026-12-01", "learners": [
        {"account": p["username"], "account_id": p["user_id"], "added_on": "2026-12-01"} for p in (one, two)]}]
    for k, p in (("ONE", one), ("TWO", two)):
        d["assignments"].append({"id": f"a-{k}", "circle": "c-1", **L(p), "passage": "madinah/hafs/1:1", "instruction": f"SET-{k}",
                                 "assigned_on": "2026-12-02", "opened_on": None, "done_on": None})
        d["shares"].append({"id": f"s-{k}", "circle": "c-1", **L(p), "with": teach["username"], "with_id": teach["user_id"],
                            "what": "note", "assignment": None, "note": f"SHARED-{k}", "shared_on": "2026-12-02", "until": None})
        d["notes"].append({"id": f"n-{k}", **L(p), "passage": "madinah/hafs/1:1", "note": f"PINNED-{k}", "pinned_on": "2026-12-02"})
        d["word_notes"].append({"id": f"w-{k}", "circle": "c-1", **T, **L(p), "assignment": f"a-{k}", "passage": "1:1", "word": 1,
                                "note": f"WORD-{k}", "pinned_on": "2026-12-02"})
        d["attestations"].append({"id": f"t-{k}", "circle": "c-1", **T, **L(p), "attested": f"ATTESTED-{k}",
                                  "attested_on": "2026-12-02", "recorded_on": "2026-12-02", "wording": "v1"})
        d["feedback"].append({"id": f"fb-{k}", "circle": "c-1", "share": f"s-{k}", **T, **L(p), "text": f"FEEDBACK-{k}",
                              "written_on": "2026-12-02"})
        d["lesson_assignments"].append({"id": f"la-{k}", "circle": "c-1", **L(p), "lesson": "L-1", "instruction": f"LESSON-{k}",
                                        "assigned_on": "2026-12-02", "done_on": None})
        d["challenges"].append({"id": f"p-{k}", **L(p), "fact": f"FACT-{k}", "against": "last_week", "set_on": "2026-12-02"})
    d["announcements"] = [{"id": "an-1", "circle": "c-1", **T, "text": "ANNOUNCED", "posted_on": "2026-12-02"}]
    d["events"] = [{"id": "e-1", "circle": "c-1", "organiser": teach["username"], "organiser_id": teach["user_id"], "title": "EVENT",
                    "criteria": [{"name": "CRITERION", "most": 10}], "judges": [{"account": two["username"], "account_id": two["user_id"]}],
                    "made_on": "2026-12-02", "opened_on": None, "scheme": None, "entrants": [], "marks": [], "practice_ai": False,
                    "prize": None}]
    _put(data, "qep_circle.json", d)
    assert consent.stands(consent.key_of(one), one)[0] is False
    whole = {}
    for k in ("one", "two", "teach"):
        t = client.post("/api/v1/auth/token", data={"username": full[k], "password": pw})
        r = client.post("/api/v1/migrations/bundles/me", headers={"Authorization": f"Bearer {t.json()['access_token']}"})
        assert r.status_code == 200, r.text[:300]
        (tmp_path / f"{k}.zip").write_bytes(r.content)
        whole[k] = _whole(tmp_path / f"{k}.zip")
    of_a_learner = ("SET", "SHARED", "PINNED", "WORD", "ATTESTED", "FEEDBACK", "LESSON", "FACT")
    for k, mine, other in (("one", "ONE", "TWO"), ("two", "TWO", "ONE")):
        assert [w for w in of_a_learner if f"{w}-{mine}" not in whole[k]] == [], k
        assert [w for w in of_a_learner if f"{w}-{other}" in whole[k]] == [], k
        assert not [w for w in ("ANNOUNCED", "EVENT", "CRITERION") if w in whole[k]], k      # the teacher's, of nobody's learning
    for w in ("SET", "WORD", "ATTESTED", "FEEDBACK", "LESSON"):
        assert f"{w}-ONE" in whole["teach"] and f"{w}-TWO" in whole["teach"], w
    assert not [w for w in ("SHARED", "PINNED", "FACT") for k in ("ONE", "TWO") if f"{w}-{k}" in whole["teach"]]
    assert all(w in whole["teach"] for w in ("ANNOUNCED", "EVENT", "CRITERION"))
    for k, text in whole.items():
        for p in ("one", "two", "teach"):
            assert p == k or full[p] not in text and who[p]["user_id"] not in text, (k, p)


def test_g186_a_judge_of_a_challenge_takes_their_place_in_it_and_none_of_its_words(biz):  # noqa: F811
    me, b = biz["rep"], biz["who"]["b"]
    _put(biz["data"], "org/vsb-00000000aa/challenges.json", {"challenges": [
        {"id": "ch-1", "created_by": b["user_id"], "title": "THEIR-TITLE", "words": "THEIR-WORDS", "state": "open",
         "created_at": "2026-12-02T00:00:00Z", "judges": [me["user_id"]]}]})
    z, _man = _person(biz)
    assert "THEIR-" not in _whole(z)
    assert [r["record"] for r in _held(z)["own_parts"] if r["kept_in"] == "org/*/challenges.json"] == [
        {"created_at": "2026-12-02T00:00:00Z", "state": "open"}]


def test_g186_an_erasure_says_in_its_own_record_what_it_could_not_reach(biz, monkeypatch, tmp_path):  # noqa: F811
    """Older prompts under nobody's name, or another's, may hold the person's words: the report and the journal's line say
    how many, that nothing ages them out until the Owner sets it, and never that all is erased."""
    import sqlite3
    from agentic_core import retention as R
    from agentic_core.ai import logger as L
    from agentic_core.auth import erase_person as EP
    db = tmp_path / "interactions.db"
    monkeypatch.setattr(L.interaction_logger, "db_path", str(db))
    L.interaction_logger._init_db() if hasattr(L.interaction_logger, "_init_db") else None
    con = sqlite3.connect(str(db))
    con.executemany("INSERT INTO logs (timestamp, agent, user_query, ai_response, owner_id, owner_basis) VALUES ('2026-01-01', 'a', 'q', 'r', ?, ?)",
                    [(None, None), (None, None), ("someone", None), ("someone", None), ("someone", None), ("someone", "the signed-in person")])
    con.commit()
    con.close()
    said = R._unowned_said()
    assert "2 row(s) of the interaction log" in said and "3 older row(s) under other names" in said
    assert "nothing ages them out" in said and R.NOT_DECIDED in said and "not all of this person's words are known to be erased" in said
    kept = []
    monkeypatch.setattr(EP, "_append", lambda row: kept.append(row) or row)
    EP.journal_erased("made-up", {"user_id": "made-up-id"}, {"done": [], "unowned": said, "not_reached": "and these stores"})
    assert kept[0]["not_reached"] == [said, "and these stores"]


def test_g186_a_seat_is_in_its_holders_file_when_it_stands_and_when_it_ended(biz):  # noqa: F811
    """A snapshot copies people/seats.json (FU-9906), so it is read there, once."""
    me, b = biz["rep"], biz["who"]["b"]

    def seat(p, word, state):
        return {"kind": "person", "label": word, "account_id": p["user_id"], "entered_by": b["username"], "owner_id": b["username"],
                "state": state, "history": [{"fact": state, "on": "2026-12-02T00:00:00Z", "by": b["username"]}]}
    _put(biz["data"], "people/seats.json", {"vsb-00000000aa": {
        "chief": seat(me, "MY-SEAT", "appointed"), "sales": seat(me, "MY-OLD-SEAT", "ended"), "legal": seat(b, "THEIR-SEAT", "appointed")}})
    z, _man = _person(biz)
    mine = [r["record"] for r in _held(z)["own_parts"] if r["kept_in"] == "people/seats.json"]
    assert sorted((r["label"], r["state"]) for r in mine) == [("MY-OLD-SEAT", "ended"), ("MY-SEAT", "appointed")]
    assert "THEIR-SEAT" not in _whole(z) and "vsb-00000000aa" not in _whole(z) and b["username"] not in json.dumps(mine)


def test_g186_an_ask_is_kept_with_what_its_asker_typed_when_the_answer_carries_anothers_words():
    from agentic_core.migration import bundle as B
    row = {"record": {"user_query": "MY-QUESTION", "ai_response": "THEIR-WORDS", "said": "MY-QUESTION", "task_type": "chat"}}
    kept, out = B._ask_kept(row, lambda v: v.startswith("THEIR-"), [])          # step 1's rule, at the join of the two
    assert out and kept["record"] == {**row["record"], "ai_response": B.ASK_LEFT_OUT}
    assert B._ask_kept(row, lambda v: False, []) == (row, False)


def test_g186_nothing_another_writes_or_is_called_takes_a_row_from_a_persons_file_unseen(biz):  # noqa: F811
    """Another account may take a common word for its name, or write a person's own words into a record of its own."""
    from agentic_core.auth import core
    from agentic_core.migration import bundle as B
    me, b = biz["rep"], biz["who"]["b"]
    users = core._load_users()
    users["Shop"] = {**users[b["username"]], "username": "Shop", "user_id": "an-account-called-shop"}
    core._save_users(users)
    words = "a sentence that I wrote first, and long enough"
    _put(biz["data"], "org/vsb-00000000aa/assignments.json", [
        {"id": "as-1", "by": me["user_id"], "objective": "Shop", "words": words, "at": "2026-12-02T00:00:00Z"},
        {"id": "as-2", "by": me["user_id"], "objective": "Shop"},
        {"id": "as-3", "by": b["user_id"], "objective": words, "words": words}])
    _put(biz["data"], "support_tickets.json", [{"id": "t1", "user_id": me["username"], "query": "MY-QUERY", "Shop": "A-KEY", "history": [
        {"title": "Shop", "at": "2026-12-02T00:00:00Z"}, {"at": "2026-12-03T00:00:00Z", "state": "MY-STATE"}]}])

    def of_mine(at):
        return [r["record"] for r in at if r["kept_in"] == "org/*/assignments.json"]
    z, _man = _person(biz)
    held = _held(z)
    assert len(of_mine(held["own_parts"])) == 2, "a row of theirs went for a name another account took"
    assert of_mine(held["own_parts"])[0]["words"] == words and all(r["objective"] == B.NOT_YOU for r in of_mine(held["own_parts"]))
    t = next(r["record"] for r in held["data"] if r["store"] == "support_tickets.json")
    assert t["query"] == "MY-QUERY" and t["history"] == [B.LEFT_THERE, {"at": "2026-12-03T00:00:00Z", "state": "MY-STATE"}]
    assert __import__("agentic_core.migration.restore", fromlist=["x"]).restore(z, biz["tmp"] / "back", by=me)["round_trip"] == EQUAL


def test_g186_when_a_week_was_shared_is_in_both_peoples_files(biz):  # noqa: F811
    """The erasure of either takes the time of the share (api/wellbeing.py end_share), so each one's file holds it. The drive
    saw it only when nothing else of theirs was written in the same second."""
    me, b = biz["rep"], biz["who"]["b"]
    row = {"id": "w-1", "text": "MY-WEEK", "written_at": "2026-12-01T01:01:01Z"}
    for owner, to in ((me, b), (b, me)):
        _put(biz["data"], "wellbeing/entries.json", {"entries": [
            {**row, "week": "2026-W49", "owner": owner["username"], "owner_account_id": owner["user_id"],
             "shared_with": to["username"], "shared_with_id": to["user_id"], "shared_at": "2026-12-02T02:02:02Z"}]})
        whole = _whole(_person(biz)[0])
        assert "2026-12-02T02:02:02Z" in whole and ("MY-WEEK" in whole) is (owner is me)


def test_g186_the_words_about_what_is_left_out_fit_their_places(biz):  # noqa: F811
    _z, man = _person(biz)
    assert len(man["omitted"]) <= 40 and len(json.dumps(man["omitted"])) < 14000, (len(man["omitted"]), len(json.dumps(man["omitted"])))
