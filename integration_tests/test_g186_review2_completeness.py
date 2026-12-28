"""merged round G186, review 2 (FU-3516, P16.21 clause 4) - WHAT WAS MISSING FROM A PERSON'S OWN FILE: the words and places
an erasure took that no rule read, each planted in the shape its own writer keeps; the files and rows left out without a
word; and what the file said that was not so. Every person is made up."""
from __future__ import annotations

import json
import pathlib
import sqlite3
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from integration_tests.bundle_erasure_table import wrong  # noqa: E402
from integration_tests.test_g159_bundle import _held, _person, _put, _whole, biz  # noqa: E402,F401


def _planted(me, other):
    """{store: a document as its writer keeps it}: each word of ME's starts MINE, each of OTHER's THEIRS."""
    a, b, label = me["user_id"], other["user_id"], "account:" + me["user_id"]
    return {
        "commissions.json": {"commissions": {"c1": {
            "id": "c1", "scope": "vsb-1", "kind": "bd", "opened_by": b, "principals": {"proposer": b}, "need": {"what": "THEIRS need"},
            "bd": {"history": [
                {"from": None, "to": "signal", "principal_id": a, "at": "2026-12-01", "evidence": "MINE bd evidence", "parties": [{"name": "MINE bd party"}]},
                {"from": "signal", "to": "qualified", "principal_id": b, "at": "2026-12-02", "evidence": "THEIRS evidence", "parties": []}],
                "records": [{"id": "r-1", "kind": "benchmark", "principal_id": a, "name": "MINE bd name", "text": "MINE bd text",
                             "source": "MINE bd source", "competitor": "MINE bd competitor", "measure": "MINE bd measure"}]}}}},
        "qep_community.json": {"posts": [], "reactions": [], "shares": [], "rsvps": [], "events": [
            {"id": "ce-1", "title": "MINE event", "address": "MINE event address", "note": "MINE event note", "starts_at": "2026-12-30",
             "organiser": me["username"], "organiser_id": a}],
            "questions": [{"id": "sq-1", "text": "MINE question", "passages": ["2:255"], "asker": me["username"], "asker_id": a, "on": "2026-12-01"}],
            "answers": [{"id": "sa-1", "key": "k", "text": "MINE scholar answer", "scholar_account": me["username"], "scholar_account_id": a},
                        {"id": "sa-2", "key": "k", "text": "THEIRS answer", "scholar_account": other["username"], "scholar_account_id": b}]},
        "qep_translations.json": {"translators": [], "reviewers": [], "proposals": [
            {"id": "tp-1", "locale": "fr", "key": "k", "text": "THEIRS proposal", "by": other["username"], "by_id": b, "status": "returned",
             "reviewed_by": me["username"], "reviewed_by_id": a, "reviewed_on": "2026-12-03", "note": "MINE review note"}]},
        "interop/commerce/records.json": {
            "sessions": {"s1": {"id": "s1", "buyer": "account:" + b, "prepared_by": label, "currency": "MINE prepared currency"}}, "orders": {},
            "disputes": {"d1": {"id": "d1", "buyer": label, "reason": "MINE reason", "state": "under_review", "history": [
                {"to": "opened", "by": "the buyer", "at": "2026-12-01", "note": "MINE dispute note"},
                {"to": "under_review", "by": "the merchant's owner", "at": "2026-12-02", "note": "THEIRS dispute note"}]}},
            "synthetic_balances": {"buyers": {label: 4242424, "account:" + b: 5151515}}},
        "org/vsb-1/assignments.json": {"assignments": [
            {"id": "as-1", "filed_by": a, "created_at": "MINE filed at", "checks": [{"met": True, "note": "MINE check note", "by": a, "at": "2026-12-01"},
                                                                 {"met": False, "note": "THEIRS check note", "by": b}],
             "failures": [{"error": "MINE failure", "by": a, "at": "2026-12-01"}]}]},
        "org/vsb-1/mentoring.json": {"pairs": [{"mentor": a, "learner": b, "expertise": "MINE expertise", "state": "active"}]},
        "org/vsb-1/messages/ch-1/repairs.json": {"repairs": [{"by": a, "by_label": "MINE label", "at": "MINE repaired at"}]},
        "economy_obligations/vsb-1.json": {"api": "obligations/1", "entries": [], "withdrawals": [
            {"entry_id": "ob-1", "reason": "MINE withdrawal", "asked_by": a, "at": "2026-12-01"}]},
        "qep_authored_lessons/L-1.json": {"id": "L-1", "author": me["username"], "author_id": a, "versions": [], "quiz": {"versions": [
            {"version": 1, "questions": [{"prompt": "MINE quiz question", "choices": ["MINE choice", "x"], "answer": 0}]}]}},
        "wellbeing/entries.json": [{"id": "w1", "owner": other["username"], "owner_id": b, "week": "MINE shared week", "text": "THEIRS entry",
                                    "shared_with": me["username"], "shared_with_id": a}],
    }


def _words(v):
    if isinstance(v, (dict, list)):
        for x in v.values() if isinstance(v, dict) else v:
            yield from _words(x)
    elif isinstance(v, str) and v.startswith("MINE"):
        yield v


def test_g186_review2_each_word_and_place_an_erasure_takes_from_a_shared_store_is_in_the_file(biz):  # noqa: F811
    me, other = biz["rep"], biz["who"]["b"]
    docs = _planted(me, other)
    for rel, doc in docs.items():
        _put(biz["data"], rel, doc)
    whole = _whole(_person(biz)[0])
    assert [(rel, w) for rel, d in docs.items() for w in _words(d) if w not in whole and w != "MINE label"] == []
    assert "4242424" in whole and "5151515" not in whole and "THEIRS" not in whole
    theirs = _whole(_person(biz, by=other, name="o.zip")[0])
    assert "MINE" not in theirs.replace("MINE review note", "").replace("MINE shared week", "").replace("MINE prepared currency", "")


def test_g186_review2_what_a_business_wrote_when_it_bought_work_is_not_in_the_providers_own_file(biz):  # noqa: F811
    """Found once the drive delivered a contract: the buyer's brief is in every prompt of the delivery, asked as the provider."""
    me, other, data = biz["rep"], biz["who"]["b"], biz["data"]
    _put(data, "vsb_entities/vsb-00000000bb.json", {"vsb_id": "vsb-00000000bb", "name": "Buyers Ltd", "owner_id": other["username"],
                                                   "owner_account_id": other["user_id"], "challenge": "their own made-up problem"})
    for brief in ("THEIRS: sixty made-up lunches on Fridays", "THEIRS: short"):
        _put(data, "vsb_contracts.json", [{"id": "ctr-1", "client_vsb": "vsb-00000000bb", "provider_vsb": biz["vid"], "brief": brief}])
        (data / "interactions.db").unlink(missing_ok=True)
        con = sqlite3.connect(str(data / "interactions.db"))
        con.execute("CREATE TABLE logs (id INTEGER PRIMARY KEY, timestamp TEXT, user_query TEXT, ai_response TEXT, owner_id TEXT)")
        con.executemany("INSERT INTO logs (user_query, ai_response, owner_id) VALUES (?,?,?)", [
            (f"Deliver for Buyers Ltd: {brief}", "MINE: an answer", me["user_id"]), ("MINE: another prompt", "y", me["user_id"])])
        con.commit()
        con.close()
        whole = _whole(_person(biz)[0])
        assert "MINE: an answer" in whole and "MINE: another prompt" in whole and "THEIRS" not in whole


@pytest.mark.parametrize("name", ["secretary", "tokenham", "jwthomas"])
def test_g186_review2_a_persons_records_are_not_taken_for_a_credential_by_the_persons_name(biz, name):  # noqa: F811
    from agentic_core.ops import snapshots as S
    folders = ("user_workspace", "hifz_progress", "qep_gamification", "qep_plan_imports", "qep_lesson_completions")
    for folder in folders:
        _put(biz["data"], f"{folder}/{name}.json", {"owner": name})
    _put(biz["data"], "uploads/token.json", {"k": 1})
    kept = {str(c[0] if isinstance(c, tuple) else c).replace("\\", "/") for c in S._candidates()[0]}
    for folder in folders:
        assert any(k.endswith(f"{folder}/{name}.json") for k in kept), folder
    assert not any(k.endswith("uploads/token.json") for k in kept), "a file named like a credential elsewhere is still left out"


def test_g186_review2_a_store_too_large_or_not_read_whole_never_drops_a_persons_rows_unsaid(biz, monkeypatch):  # noqa: F811
    from agentic_core.migration import bundle as B
    me, data = biz["rep"], biz["data"]
    _put(data, "feedback.json", [{"id": "f1", "owner": me["username"], "owner_id": me["user_id"], "text": "MINE feedback " + "x" * 90_000}])
    con = sqlite3.connect(str(data / "interactions.db"))
    con.execute("CREATE TABLE IF NOT EXISTS logs (id INTEGER PRIMARY KEY, timestamp TEXT, user_query TEXT, ai_response TEXT, owner_id TEXT)")
    con.executemany("INSERT INTO logs (user_query, ai_response, owner_id) VALUES (?,?,?)",
                    [("x", "y", biz["who"]["b"]["user_id"])] * 6 + [("MINE late prompt", "z", me["user_id"])])
    con.commit()
    con.close()
    monkeypatch.setattr(B, "SQLITE_ROWS_MAX", 3)
    monkeypatch.setattr(B, "FILE_READ_MAX", 60_000)
    whole = _whole(_person(biz)[0])
    assert "MINE late prompt" in whole and "MINE feedback" in whole
    (data / "feedback.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(B.Refused):                          # the snapshot refuses it first; the read behind it does too
        _person(biz)
    with pytest.raises(B.Refused) as e:
        B._whole(data, "feedback.json")
    assert e.value.status == 503


def test_g186_review2_a_file_left_out_is_named_and_the_words_about_it_are_true(biz, monkeypatch):  # noqa: F811
    from agentic_core.migration import bundle as B
    me, data = biz["rep"], biz["data"]
    _put(data, "ingestion_registry.json", [{"file_id": "f1", "filename": "MINE-letter.txt", "stored_name": "f1_MINE-letter.txt",
                                            "owner": me["username"], "owner_id": me["user_id"]}])
    (data / "uploads").mkdir(exist_ok=True)
    (data / "uploads" / "f1_MINE-letter.txt").write_bytes(b"x" * 64)
    rows = [r for r in _held(_person(biz)[0])["own_parts"] if r["kept_in"] == "uploads/*"]
    assert len(rows) == 1 and rows[0]["record"]["base64"]
    monkeypatch.setattr(B, "FILES_MOST", 10)
    z, man = _person(biz)
    row, = [r["record"] for r in _held(z)["own_parts"] if r["kept_in"] == "uploads/*"]
    assert row["name"] == "MINE-letter.txt" and "base64" not in row and row["not_in_this_file"] == B.FILE_TOO_LARGE_SAID
    assert B.FILE_TOO_LARGE_SAID in [o["why"] for o in man["omitted"]]
    #  no route gives an upload's bytes back, so neither sentence may say that a page does
    assert not any("on its own page" in w for w in (B.FILE_TOO_LARGE_SAID, B.FILE_SECRET_SAID))


def test_g186_review2_the_account_and_what_was_typed_in_an_open_room_are_in_the_file(biz):  # noqa: F811
    from agentic_core.auth import core
    from agentic_core.live import captions, rooms, whiteboard
    me, other = biz["rep"], biz["who"]["b"]
    with core._users_mutation():
        users = core._load_users()
        users[me["username"]].update(display_name="MINE display name", invited_at="2026-12-01T00:00:00Z", api_keys=[{"key_id": "KEY-ID"}])
        core._save_users(users)
    key = ("teaching", "g186-r2")
    try:
        for who, w in ((me, "MINE"), (other, "THEIRS")):
            rooms.join(key, who["user_id"])
            captions.say(key, who["user_id"], "chat", f"{w} line")
            whiteboard.draw(key, who["user_id"], {"kind": "text", "text": f"{w} drawing", "at": [0.5, 0.5]})
            whiteboard.share_material(key, who["user_id"], {"title": f"{w} material"})
        whole = _whole(_person(biz)[0])
        assert all(w in whole for w in ("MINE display name", "MINE line", "MINE drawing", "MINE material"))
        assert "THEIRS" not in whole and "KEY-ID" not in whole
        rooms.forget(me["user_id"])
        assert captions.typed_by(me["user_id"]) == [] and whiteboard.drawn_by(me["user_id"]) == []
    finally:
        rooms.close(key)


def test_g186_review2_the_file_says_that_keys_and_the_password_are_left_out(biz):  # noqa: F811
    said = " ".join(o["path"] for o in _person(biz)[1]["omitted"])
    assert "your second factor and password, your sign-ins, links to another sign-in and keys" in said     # one row since the join: the page shows 40


def test_g186_review2_a_store_registered_with_the_real_table_and_not_carried_is_red(monkeypatch):
    from agentic_core import retention as R
    from agentic_core.auth import erase_person as EP
    monkeypatch.setitem(R.ERASERS, "g186r2_new.json", lambda *a: 0)
    monkeypatch.setitem(EP.HOOKS, "g186r2_new_hook", lambda *a: 0)
    assert [w.split(":")[0] for w in wrong()] == ["g186r2_new.json", "g186r2_new_hook"]


def test_g186_review2_a_screeners_table_a_teachers_look_and_an_old_uploads_name_are_in_their_files(biz):  # noqa: F811
    """What review 1 saw missing; and a kept recitation result says what its findings are worth (the coordinator's decision)."""
    from agentic_core.migration import bundle as B
    me, other, data = biz["rep"], biz["who"]["b"], biz["data"]
    a, o = me["user_id"], other["user_id"]

    def rows(who):
        return [{"outcome": f"{w} outcome", "judgements": {"imprecision": f"{w} judgement"}, "certainty": "low",
                 "label": f"entered by {x}", "at": "2026-12-01"} for w, x in who]

    def forms(who):
        return [{"record": "s1", "tool": "rob2", "answers": {"d1": {"judgement": "Some concerns", "support": f"{w} support"}},
                 "entered_by": x, "at": "2026-12-01"} for w, x in who]
    who = (("MINE", a), ("THEIRS", o))
    _put(data, "science/evidence/x.json", {"owner_id": o, "reviews": {"r1": {"versions": [{"grade": rows(who), "appraisals": forms(who)}]}}})
    look = "%s the second word was held for long enough"
    kept = [{"id": f"sc-{n}", "circle": "c-1", "learner": l["username"], "learner_id": l["user_id"], "verse": "1:1", "findings": [
        {"rule": "madd", "word": 2, "confidence": 0.4, "calibrated": n == 2}, {"rule": "ghunnah", "word": 1, "confidence": 0.3}],
        "looked": {"by": t["username"], "by_id": t["user_id"], "on": "2026-12-02", "says": "agrees", "words": look % w}}
        for n, l, t, w in ((1, me, other, "TO-ME"), (2, other, me, "MINE"))]
    _put(data, "qep_circle.json", {"spot_checks": kept})
    _put(data, "ingestion_registry.json", [{"file_id": "f1", "filename": "my..notes.txt", "owner_id": me["username"]}])
    (data / "uploads").mkdir(exist_ok=True)
    (data / "uploads" / "f1_my..notes.txt").write_bytes(b"OLD-BYTES")
    z, _man = _person(biz)
    held, whole = _held(z), _whole(z)
    parts = [(r["kept_in"], r["record"]) for r in held["own_parts"]]
    assert ("science/evidence/*.json", {"outcome": "MINE outcome", "judgements": {"imprecision": "MINE judgement"},
                                        "certainty": "low", "at": "2026-12-01"}) in parts
    assert [r["answers"]["d1"]["support"] for _k, r in parts if "answers" in r] == ["MINE support"]
    assert ("qep_circle.json", {"says": "agrees", "words": look % "MINE", "on": "2026-12-02"}) in parts
    assert [r["name"] for k, r in parts if k == "uploads/*" and r.get("base64")] == ["my..notes.txt"]
    mine, = [r["record"] for r in held["data"] if r.get("store") == "qep_circle.json" and r["key"] == "spot_checks"]
    assert [x["id"] for x in mine] == ["sc-1"] and mine[0]["looked"]["words"] == look % "TO-ME"
    assert [f["what_this_is_worth"] for f in mine[0]["findings"]] == [B.FINDING_NOT_CHECKED] * 2
    assert "THEIRS" not in whole and o not in whole and other["username"] not in whole
    assert B._kept_result(B._kept_result(kept[1])) == B._kept_result(kept[1])
    assert B._kept_result(kept[1])["findings"][0]["what_this_is_worth"] == B.FINDING_CHECKED


def test_g186_a_bundle_a_killed_restore_had_opened_goes_as_a_server_starts(tmp_path, monkeypatch):
    """Only the module's own names, a day old, never a link and never what a link points at; a folder that cannot be read, or a
    sweep that fails, does not stop the start."""
    import os
    import time

    from fastapi.testclient import TestClient
    from agentic_core import app_mvp
    from agentic_core.migration import restore as RS
    at, kept = tmp_path / "temp", tmp_path / "kept"
    for d in (kept, *(at / n for n in ("ws-bundle-aaaaaaaa", "ws-bundle-bbbbbbbb", "ws-bundle-words", "another-aaaaaaaa"))):
        d.mkdir(parents=True)
        (d / "x").write_text("a record")
        if d.name != "ws-bundle-bbbbbbbb":
            os.utime(d, (1, 1))
    (at / "ws-bundle-cccccccc").symlink_to(kept, target_is_directory=True)
    monkeypatch.setattr("tempfile.tempdir", str(at))
    with TestClient(app_mvp.app):
        for _ in range(100):
            if not (at / "ws-bundle-aaaaaaaa").exists():
                break
            time.sleep(0.05)
    assert sorted(p.name for p in at.iterdir() if p.name.startswith(("ws-", "another"))) == [
        "another-aaaaaaaa", "ws-bundle-bbbbbbbb", "ws-bundle-cccccccc", "ws-bundle-words"]
    assert (kept / "x").read_text() == "a record"
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path / "none"))
    assert RS.sweep_opened() == 0
    monkeypatch.setattr(RS, "sweep_opened", lambda: 1 / 0)
    with TestClient(app_mvp.app) as c:
        assert c.get("/health").status_code == 200


def test_g186_an_answer_of_the_platforms_floor_is_not_taken_for_a_board_resolution_that_begins_as_all_do(biz):  # noqa: F811
    """Found by the drive at the join: one resolution the floor wrote took every such answer out of everybody's file."""
    from agentic_core.migration import bundle as B
    me, other, data = biz["rep"], biz["who"]["b"], biz["data"]
    head = "## Understanding\nThe request concerns: "
    _put(data, "board_directives.json", [{"directive_id": "d1", "owner": other["username"], "resolution": head + "THEIRS a made-up plan for lunches"}])
    con = sqlite3.connect(str(data / "interactions.db"))
    con.execute("CREATE TABLE IF NOT EXISTS logs (id INTEGER PRIMARY KEY, timestamp TEXT, user_query TEXT, ai_response TEXT, owner_id TEXT)")
    con.executemany("INSERT INTO logs (user_query, ai_response, owner_id) VALUES (?,?,?)", [
        ("q1", head + "MINE a made-up shop", me["user_id"]), ("q2", head + "THEIRS a made-up plan for lunches", me["user_id"])])
    con.commit()
    con.close()
    whole = _whole(_person(biz)[0])
    assert "MINE a made-up shop" in whole and "THEIRS" not in whole and whole.count(B.ASK_LEFT_OUT) == 1
