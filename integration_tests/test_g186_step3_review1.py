"""merged round G186 step 3, review 1 (FU-3516, P16.21 clause 4) - WHAT MUST NOT BE IN A PERSON'S OWN FILE: another person's
words, name, record or the fact that one exists; and of a child, nothing the children's own rules do not give a guardian now.
Every person is made up; every file read here is a finished one."""
from __future__ import annotations

import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from integration_tests.test_g47_guardian import client  # noqa: E402,F401
from integration_tests.test_g159_bundle import EQUAL, _held, _person, _put, _rows_of_rules, _whole, biz  # noqa: E402,F401
from integration_tests.test_g186_bundle_erasure import CONSENT, DAYS, _childs, _family_files  # noqa: E402

AT = "2026-12-02T00:00:00Z"


def _parts(z, store):
    return [r["record"] for r in _held(z)["own_parts"] if r["kept_in"] == store]


def test_g186_s3r1_a_guardians_file_says_kept_recordings_are_never_in_it_and_never_whether_there_are_any(client, monkeypatch, tmp_path):  # noqa: F811
    """FU-3822 (the Owner's standing word to go with the recommendation): promised to the child alone. The file of a guardian
    whose child kept three is, but for its own ids and times, the file of one whose child kept none."""
    from agentic_core.auth import child_accounts as CA
    from agentic_core.migration import bundle as B
    N, hd, A, file = _family_files(client, monkeypatch, tmp_path)
    kid, today = A["c1"]["user_id"], CA._now()[:10]

    def kept(n):
        CA._mutate(CA.facts_path(), lambda d: d[kid].update(recordings=[
            {"verse": f"77:{40 + i}", "on": today, "file": f"SECRET-FILE-{i}.wav", "bytes": 9} for i in range(n)]))
        z = file("g1")
        return z, _childs(z)
    none, one = kept(0), kept(3)
    page = client.get(f"/api/v1/child-mode/guardian/{N['c1']}/view", headers=hd["g1"]).json()
    assert "77:41" in json.dumps(page), "the guardian's page is as it was: this is about the file"
    assert none[1] == one[1], "the file tells whether there are any"
    days = one[1][DAYS, N["c1"]]
    assert days["recordings"] == CA.KEPT_NEVER_IN_A_FILE and "without saying whether there are any" in days["recordings"]
    assert "77:4" not in _whole(one[0]) and "SECRET-FILE" not in _whole(one[0])
    said = [o["why"] for o in json.loads(__import__("zipfile").ZipFile(one[0]).read("MANIFEST.json"))["omitted"]]
    assert B.CHILDREN_SAID in said and "never says whether there are any" in B.CHILDREN_SAID


def test_g186_s3r1_two_children_of_one_guardian_and_one_link_ended(client, monkeypatch, tmp_path):  # noqa: F811
    from agentic_core.auth import child_accounts as CA, core, review_accounts as RA
    N, hd, A, file = _family_files(client, monkeypatch, tmp_path)
    third, why = RA.make(N["c1"] + "x", hashed=core._pwd_ctx.hash("x" * 12), mode=RA.CHILD, guardian=N["g1"])
    assert why is None, why                                          # its name holds the first child's name
    assert {k for _c, k in _childs(file("g1"))} == {N["c1"], third["username"]}
    CA.withdraw(core._load_users()[N["g1"]], third["username"])
    z = file("g1")
    assert {k for _c, k in _childs(z)} == {N["c1"]} and third["username"] not in _whole(z) and third["user_id"] not in _whole(z)


def test_g186_s3r1_a_link_that_ends_while_the_file_is_packed_ends_the_file(client, monkeypatch, tmp_path):  # noqa: F811
    from agentic_core.auth import core
    from agentic_core.migration import bundle as B
    N, hd, A, file = _family_files(client, monkeypatch, tmp_path)
    real = B._zip

    def slow(work, out):
        real(work, out)
        u = core._load_users()
        u[N["c1"]]["child"].update(guardian=N["g2"], guardian_id=A["g2"]["user_id"])
        core._save_users(u)
    monkeypatch.setattr(B, "_zip", slow)
    assert file("g1") == 409
    assert not [p for p in B.folder().iterdir()], "the packed file is held after the link ended"


def test_g186_s3r1_what_a_restore_kept_beside_the_stores_ends_with_a_withdrawal_and_an_erasure(client, monkeypatch, tmp_path):  # noqa: F811
    """A root made by a restore and served from: its migration_bundle folder holds the person's parts, a child's among them."""
    from agentic_core import config
    from agentic_core.auth import child_accounts as CA, core
    from agentic_core.migration import bundle as B, restore as RS
    N, hd, A, file = _family_files(client, monkeypatch, tmp_path)
    g1 = core._load_users()[N["g1"]]
    into = tmp_path / "back"
    assert RS.restore(file("g1"), into, by=g1)["round_trip"] == EQUAL
    kept = into / "migration_bundle" / "own_parts.jsonl"
    assert N["c1"] in kept.read_text(encoding="utf-8")
    monkeypatch.setitem(config.settings.__dict__, "data_dir", str(into))
    CA.withdraw(g1, N["c1"])
    assert not kept.exists(), "a child's records outlive the withdrawal in a restored root"
    kept.parent.mkdir(exist_ok=True)
    kept.write_text("{}", encoding="utf-8")
    B.erase_account_hook(N["g1"], g1)
    assert not kept.exists(), "a person's parts outlive their erasure in a restored root"


def test_g186_s3r1_minutes_adopted_from_anothers_notes_are_not_the_adopters_words(biz):  # noqa: F811
    me, b = biz["rep"], biz["who"]["b"]

    def meeting(i, taker, note, text, draft="Draft minutes. Item one: "):
        return {"meeting_id": f"m-{i}", "title": "t", "organiser": me["user_id"], "note_taker": taker["user_id"], "invitees": [],
                "agenda": [{"item_id": "i-1", "title": "x", "notes": [{"text": note, "by": taker["user_id"], "at": AT}]}],
                "drafts": [{"draft_id": "dr", "text": draft + note, "from_note_versions": {"i-1": 1}, "made_at": AT}],
                "minutes": {"text": text, "adopted_by": me["user_id"], "adopted_at": AT, "from_draft": "dr"}}
    _put(biz["data"], "org/vsb-00000000aa/meetings.json", {"meetings": [
        meeting(1, b, "THEIR-A", "Draft minutes. Item one: THEIR-A"),                    # adopted as it stood; a short note
        meeting(2, b, "THEIR-B is a longer note of theirs", "Edited: THEIR-B is a longer note of theirs, agreed"),
        meeting(3, b, "THEIR-C", "MY-OWN-MINUTES, written afresh"),
        meeting(4, me, "MY-NOTE", "Draft minutes. Item one: MY-NOTE")]})
    z, _man = _person(biz)
    text = _whole(z)
    assert "THEIR-" not in text
    assert "MY-OWN-MINUTES, written afresh" in text and "Draft minutes. Item one: MY-NOTE" in text
    assert sum(r.get("text") == "[another person's words]" for r in _parts(z, "org/*/meetings.json")) == 2


def _review(me, others, screened):
    """A review of ME's as science/review.py keeps it: who screened its one record, blind until every screener has."""
    def row(p, w):
        return {"decision": "include", "reason_code": w, "by": p["user_id"], "account": p["user_id"], "kind": "person", "at": AT,
                "protocol_digest": "d", "blind": True, "from_suggestion": None}
    return {"id": "rv-1", "title": "MY-REVIEW", "screeners": [p["user_id"] for p in others], "versions": [{
        "version": 1, "protocol": {"methodology": "systematic"}, "protocol_digest": "d", "records": {"s-1": {"added_at": AT}},
        "screening": {"s-1": [row(p, f"CODE-{p['username']}") for p in screened]} if screened else {},
        "suggestions": {"sug-1": {"id": "sug-1", "source_id": "s-1", "decision": "include", "by": "model", "at": AT,
                                  "applied_by": (screened or [{"user_id": None}])[-1]["user_id"]}},
        "resolutions": {}, "grade": [
            {"outcome": "THEIR-OUTCOME", "judgements": {"bias": "THEIR-JUDGEMENT"}, "certainty": "low",
             "label": f"entered by {others[0]['user_id']}", "at": AT},
            {"outcome": "MY-OUTCOME", "judgements": {}, "certainty": "low", "label": f"entered by {me['user_id']}", "at": AT}]}]}


def test_g186_s3r1_a_blind_screening_and_anothers_judgement_are_not_in_the_reviews_owners_file(biz):  # noqa: F811
    """science/review.py view(): nobody is shown that another screener decided until every one has, the owner included."""
    from agentic_core.migration import restore as RS
    me, a, b = biz["rep"], biz["who"]["a"], biz["who"]["b"]
    seen = {}
    for n, screened in ((0, []), (1, [b]), (2, [a, b])):
        _put(biz["data"], "science/evidence/x.json", {"owner_id": me["user_id"], "reviews": {"rv-1": _review(me, (a, b), screened)}})
        z, _man = _person(biz, name=f"r{n}.zip")
        [rec] = [r["record"] for r in _held(z)["data"] if r["store"] == "science/evidence/x.json"]
        seen[n] = rec["reviews"]["rv-1"]["versions"][0]
        text = json.dumps(rec)
        assert "MY-REVIEW" in text and "MY-OUTCOME" in text and "THEIR-" not in text, text
        assert not [p for p in (a, b) if p["user_id"] in text or p["username"] in text]
        assert RS.restore(z, biz["tmp"] / f"back{n}", by=me)["round_trip"] == EQUAL, n
    assert seen[0]["screening"] == seen[1]["screening"] == {}, "the file says that another screener has decided"
    assert seen[0]["suggestions"] == seen[1]["suggestions"] and "left_out" not in json.dumps(seen[1]["suggestions"])
    assert len(seen[2]["screening"]["s-1"]) == 2                    # every one has: said, without who and what


def test_g186_s3r1_a_name_after_a_word_and_an_id_within_a_key_are_anothers(biz):  # noqa: F811
    me, b = biz["rep"], biz["who"]["b"]
    _put(biz["data"], "support_tickets.json", [{"id": "t1", "user_id": me["username"], "query": "MY-QUERY", "history": [
        {"note": "THEIR-NOTE", "who": f"user:{b['username']}"}, {"note": "THEIR-NOTE", "label": f"entered by {b['username']}"},
        {"note": "MY-STATE", "by_day": {f"{b['user_id']}:2026-12-02": "THEIR-DAY"}}]}])
    text = _whole(_person(biz)[0])
    assert "MY-QUERY" in text and "MY-STATE" in text
    assert "THEIR-" not in text and b["username"] not in text


def test_g186_s3r1_a_person_whose_name_and_id_are_part_of_anothers_takes_nothing_of_theirs(biz):  # noqa: F811
    from agentic_core.auth import core
    from agentic_core.migration import bundle as B
    me = biz["rep"]
    users = core._load_users()
    near = [(me["username"] + "x", me["user_id"] + "x"), (me["username"][:-1], me["user_id"][:-1]),
            (me["username"].upper(), me["user_id"].upper())]
    #  a disk that does not tell capitals apart keeps one file for the last pair, and no such second account can be made
    #  (test_g186_windows.py): the pair is of two made before, on a disk that does
    (biz["tmp"] / "a-disk").write_text("", encoding="utf-8")
    if (biz["tmp"] / "A-DISK").exists():
        near.pop()
    for n, i in near:
        users[n] = {**users[me["username"]], "username": n, "user_id": i}
    core._save_users(users)
    for k, (n, i) in enumerate([(me["username"], me["user_id"]), *near]):
        word = "MINE" if k == 0 else f"THEIRS{k}"
        _rows_of_rules(biz["data"], i, n, word)
        for j, (pat, by, fields) in enumerate(B.PERSON_PARTS):
            row = {"at": AT}
            for f in fields:
                part, _, x = f.rpartition(".")
                (row.setdefault(part, {}) if part else row)[x] = f"{word}-PART-{j}-{x}"
            for f in by:
                part, _, x = f.rpartition(".")
                at = row.setdefault(part, {}) if part else row
                at[x.rstrip("[]{}")] = [i] if x.endswith("[]") else {i: f"{word}-VALUE-{j}"} if x.endswith("{}") else i
            _put(biz["data"], pat.replace("*", f"zz{k}{j}") if "*" in pat else f"zz{k}{j}.json", {"rows": [row]})
    z, _man = _person(biz)
    text = _whole(z)
    assert "MINE-PART-" in text and "MINE-0-" in text
    assert "THEIRS" not in text and not [n for n, _i in (near[0], *near[2:]) if n in text]


def test_g186_s3r1_a_person_with_large_files_restores_equal(biz, monkeypatch):  # noqa: F811
    from agentic_core.migration import bundle as B, restore as RS
    me = biz["rep"]
    _put(biz["data"], "ingestion_registry.json", [{"file_id": f"f{n}", "filename": "x", "stored_name": f"{n}.bin", "owner_id": me["username"]}
                                                  for n in range(4)])
    (biz["data"] / "uploads").mkdir()
    for n in range(4):
        (biz["data"] / "uploads" / f"{n}.bin").write_bytes(bytes([n]) * 90_000)
    monkeypatch.setattr(B, "FILE_READ_MAX", 200_000)
    z, _man = _person(biz)
    assert len(_parts(z, "uploads/*")) == 4
    assert RS.restore(z, biz["tmp"] / "back", by=me)["round_trip"] == EQUAL


def test_g186_s3r1_an_administrators_own_file_names_no_business_they_do_not_own(biz):  # noqa: F811
    adm = biz["who"]["adm"]
    (biz["data"] / "access_grant_log.jsonl").write_text(json.dumps(
        {"at": AT, "entity": biz["vid"], "grantee": adm["user_id"], "kind": "entity", "op": "read", "outcome": "allowed"}) + "\n",
        encoding="utf-8")
    z, _man = _person(biz, by=adm)
    [row] = _held(z)["security"]
    assert row["access"]["op"] == "read" and row["access"]["entity"] == "[a business that is not yours]"
    assert biz["vid"] not in _whole(z)


def test_g186_s3r1_an_altered_file_and_anothers_are_never_restored(client, monkeypatch, tmp_path):  # noqa: F811
    """One byte of a child's part changed; a name that leaves the folder; and the same good file asked for by another."""
    import zipfile
    from agentic_core.auth import core
    from agentic_core.migration import restore as RS
    N, hd, A, file = _family_files(client, monkeypatch, tmp_path)
    good, u = file("g1"), core._load_users()
    with pytest.raises(RS.Refused) as e:
        RS.restore(good, tmp_path / "a", by=u[N["g2"]])
    assert e.value.status == 403
    for n, (name, change) in enumerate((("files/bundle/own_parts.jsonl", lambda x: x.replace(b"light", b"ligHt", 1)),
                                        ("MANIFEST.json", lambda x: x.replace(b"0", b"1", 1)), ("../out.json", None))):
        bad = tmp_path / f"bad{n}.zip"
        with zipfile.ZipFile(good) as f, zipfile.ZipFile(bad, "w") as g:
            for i in f.namelist():
                raw = f.read(i)
                assert i != name or change(raw) != raw
                g.writestr(name if change is None and i == "MANIFEST.json" else i, change(raw) if i == name else raw)
        with pytest.raises(RS.Refused):
            RS.restore(bad, tmp_path / f"b{n}", by=u[N["g1"]])
        assert not (tmp_path / f"b{n}").exists() and not (tmp_path.parent / "out.json").exists()
