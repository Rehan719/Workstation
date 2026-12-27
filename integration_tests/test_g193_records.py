"""G193 (W3538) - records and restores. Everything is made up; every store is in the test's own folder; nothing connects outward."""
from __future__ import annotations

import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from agentic_core.auth import erase_person as EP, one_delete as OD  # noqa: E402
from test_g188_older_copies import (LEARNER, T0, _archived, _decide, _learner, _open, _put, _restored, _use, _world,  # noqa: E402,F401
                                    root)  # noqa: F401
from test_mvp_spine import _w1905_setup, client  # noqa: E402,F401


# ── FU-3552: a delete of one thing survives a restore ─────────────────────────────────────────────────────────────────
@pytest.fixture()
def journal(monkeypatch, tmp_path):
    p = tmp_path / "g193_journal.jsonl"
    monkeypatch.setattr(EP, "journal_paths", lambda: [p])
    return p


def _lines(journal):
    return [json.loads(x) for x in journal.read_text(encoding="utf-8").splitlines()] if journal.exists() else []


def _back(files, delete, held, gone, stays):
    """The stores as they were before DELETE put back over what it left, then the replay: GONE is out again, STAYS is not."""
    before = {p: p.read_bytes() for p in files}
    delete()
    assert not held(gone) and held(stays)
    for p, raw in before.items():
        p.write_bytes(raw)
    assert held(gone) and held(stays), "the copy put back would not have shown it"
    out = EP.replay(via="g193")
    assert out["stopped"] is None and out["self_deletes_replayed"] == 1 and EP.held() is None, out
    assert not held(gone) and held(stays), "the copy brought it back"
    assert not EP.replay(via="g193 again").get("self_deletes_replayed"), "a later start finds nothing more to take out"


def test_g193_every_delete_route_says_whether_its_delete_survives_a_restore():
    """Each DELETE the platform mounts has its answer, each answer names a route that is mounted, and each kind is used."""
    from agentic_core.app_mvp import app
    mounted = {p for p, ops in app.openapi()["paths"].items() if "delete" in ops}
    assert mounted == set(OD.ANSWERS), (mounted ^ set(OD.ANSWERS), "add the route to agentic_core/auth/one_delete.py ANSWERS")
    assert {a[4:] for a in OD.ANSWERS.values() if a.startswith("one:")} == set(OD.KINDS)
    assert {a[5:] for a in OD.ANSWERS.values() if a.startswith("all: ")} <= set(EP.SELF_DELETE_HOOKS)


def test_g193_one_kept_question_deleted_stays_deleted_through_a_backups_restore(root, tmp_path, monkeypatch, capsys):  # noqa: F811
    """FU-3552, driven: a backup holds two questions, one is deleted by its id, the backup is restored: the first start takes that one
    out again with its recall entry, before it serves; the journal's line holds no word of it."""
    from agentic_core.ai import logger as L
    from agentic_core.ai.memory import memory
    from agentic_core.api import kept
    from agentic_core.auth import core
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setattr(L.interaction_logger, "db_path", str(root / "interactions.db"))
    monkeypatch.setattr(memory, "storage_path", str(root / "memory.json"))
    L.interaction_logger._init_db()
    _world(root, later=False)
    users = json.loads((root / "users.json").read_text(encoding="utf-8"))
    users["ann"]["created_at"] = T0
    (root / "users.json").write_text(json.dumps(users), encoding="utf-8")
    ann = users["ann"]
    for q in ("the words to go", "the words to stay"):
        L.interaction_logger.log_interaction("care_planner", q, "a made-up answer", owner_id="ann")
    (root / "memory.json").write_text(json.dumps([{"text": f"User: {q}", "metadata": {
        "owner_id": "ann", "agent": "care_planner", "made_at": T0, "account_id": ann["user_id"]}}
        for q in ("the words to go", "the words to stay")]), encoding="utf-8")
    rows = {r["question"]: r["id"] for r in kept.listed("care", ann)["rows"]}
    archive = _archived(root, tmp_path)
    from agentic_core.api._irreversible import QUESTION_WORDS
    said = kept.deleted("care", ann, rows["the words to go"], QUESTION_WORDS)
    assert said["deleted_rows"] == 1 and said["journal"].startswith("journalled"), said
    line = (root / "erasure_journal.jsonl").read_text(encoding="utf-8")
    assert rows["the words to go"] in line and "the words" not in line
    into = tmp_path / "back"
    _restored(root, archive, into, monkeypatch, capsys)
    monkeypatch.setattr(core, "_USER_STORE", into / "users.json")
    monkeypatch.setattr(L.interaction_logger, "db_path", str(into / "interactions.db"))
    monkeypatch.setattr(memory, "storage_path", str(into / "memory.json"))
    assert b"the words to go" in (into / "interactions.db").read_bytes(), "the drive would not have seen it come back"
    done = EP.replay(via="the server's start")
    raw, recalled = (into / "interactions.db").read_bytes(), (into / "memory.json").read_text(encoding="utf-8")
    assert done["stopped"] is None and done["self_deletes_replayed"] == 1, done
    assert b"the words to go" not in raw and b"the words to stay" in raw
    assert "the words to go" not in recalled and "the words to stay" in recalled


def test_g193_a_persons_own_entries_and_shares_stay_deleted(client, monkeypatch, tmp_path, journal):  # noqa: F811
    from agentic_core.api import wellbeing as W
    from agentic_core.api._irreversible import ENTRY_WORDS
    from agentic_core.religious_domain.reflection import writing as R
    mods, N, H, _pw = _w1905_setup(client, monkeypatch, tmp_path)
    monkeypatch.setattr(W, "_store_path", lambda: tmp_path / "week.json")
    monkeypatch.setattr(W, "wellbeing_open", lambda u: True)
    monkeypatch.setattr("agentic_core.religious_domain.reflection.routes._r.learner", lambda u, hold: u)
    week, h = tmp_path / "week.json", H["la"]

    def write(text):
        return client.post("/api/v1/wellbeing/entries", headers=h, json={"week": "2026-W50", "text": text}).json()["entry"]["id"]

    def entries():
        return {e["id"]: e for e in json.loads(week.read_text(encoding="utf-8"))["entries"]}
    one, two = write("made up one"), write("made up two")
    url = "/api/v1/wellbeing/entries"
    _back([week], lambda: client.delete(f"{url}/{one}", headers=h, params={"confirm": ENTRY_WORDS}),
          lambda i: i in entries(), one, two)
    #  a share ended, and a share given to another account instead: neither opens again; the one made since stands
    for to in ("lb", "adm"):
        assert client.post(f"{url}/{two}/share", headers=h, json={"account_id": N[to]}).status_code == 200
        if to == "lb":
            shared = week.read_bytes()
    now = week.read_bytes()
    week.write_bytes(shared)
    EP.replay(via="g193")
    assert entries()[two]["shared_with"] is None, "the first share opened again"
    week.write_bytes(now)
    EP.replay(via="g193")
    assert entries()[two]["shared_with"] == N["adm"], "the share that stands was taken away"
    assert client.delete(f"{url}/{two}/share", headers=h).json()["journal"].startswith("journalled")
    week.write_bytes(now)
    EP.replay(via="g193")
    assert entries()[two]["shared_with"] is None
    #  private writing
    q = "/api/v1/qep"
    read = client.get(f"{q}/consent", headers=h).json()
    client.post(f"{q}/consent/opt-in", json={"wording_hash": read["wording_hash"]}, headers=h)
    a, b = (client.post(f"{q}/reflection/writing", headers=h, json={"text": t}).json()["kept"]["entry_id"] for t in ("one", "two"))
    p = R.path_for(mods[-1]._load_users()[N["la"]]["user_id"])
    _back([p], lambda: client.delete(f"{q}/reflection/writing/{a}", headers=h, params={"confirm": ENTRY_WORDS}),
          lambda i: i in p.read_text(encoding="utf-8"), a, b)
    assert not any(w in journal.read_text(encoding="utf-8") for w in ("made up one", "made up two"))


def test_g193_a_learners_note_and_share_stay_deleted_with_the_recordings_bytes(monkeypatch, tmp_path, journal):
    from agentic_core.religious_domain import circle as C
    monkeypatch.setattr(C, "_path", lambda: tmp_path / "circle.json")
    monkeypatch.setattr(C, "_recording_file", lambda i: tmp_path / f"{i}.bin")
    C._change(lambda d: (d["notes"].extend({"id": f"n-{i}", "learner": "ann", "learner_id": "u-ann"} for i in "ab"),
                         d["shares"].append({"id": "s-a", "what": "recording", "learner": "ann", "learner_id": "u-ann"})))
    (tmp_path / "s-a.bin").write_bytes(b"made up")
    ann = {"username": "ann", "user_id": "u-ann"}
    for thing in ("n-a", "s-a"):
        assert OD.journal("circle", thing, ann).startswith("journalled")
    assert EP.replay(via="g193")["self_deletes_replayed"] == 2
    d = C._read()
    assert [n["id"] for n in d["notes"]] == ["n-b"] and d["shares"] == [] and not (tmp_path / "s-a.bin").exists()


def test_g193_a_project_a_design_a_cascade_an_upload_and_a_listing_stay_deleted(client, monkeypatch, tmp_path, journal):  # noqa: F811
    """With sign-in off, where no account stands beside the delete, the thing's own id is enough."""
    from agentic_core.api import marketplace as M, resource_fabric as F
    from agentic_core.api._irreversible import FILE_WORDS
    from agentic_core.ingestion.api import ingestion_manager as I
    from agentic_core.projects import api as P
    monkeypatch.setattr(P, "_STORE", tmp_path / "projects")
    monkeypatch.setattr(M, "_LISTINGS_DIR", tmp_path / "listings")
    monkeypatch.setattr(I, "registry_path", tmp_path / "ingestion_registry.json")
    monkeypatch.setattr(I, "upload_dir", tmp_path / "uploads")
    monkeypatch.setattr(I, "registry", [])
    for d in ("projects", "listings", "uploads"):
        (tmp_path / d).mkdir()
    #  a project
    ids = []
    for t in ("made up one", "made up two"):
        r = client.post("/api/v1/projects/", json={"title": t, "domain": "general", "description": "made up"})
        assert r.status_code == 201, r.text[:300]
        ids.append(r.json()["id"])
    _back([P._path(ids[0])], lambda: client.delete(f"/api/v1/projects/{ids[0]}", params={"confirm_title": "made up one"}),
          lambda i: P._path(i).exists(), *ids)
    #  an upload: its bytes and its row
    for n in ("one.txt", "two.txt"):
        assert client.post("/api/v1/ingest/", files={"file": (n, b"made up " + n.encode(), "text/plain")}).status_code == 200
    a, b = (r["file_id"] for r in I.registry)
    files = [tmp_path / "ingestion_registry.json", *(tmp_path / "uploads").iterdir()]
    _back(files, lambda: client.delete(f"/api/v1/ingest/{a}", params={"confirm": FILE_WORDS}),
          lambda i: i in (tmp_path / "ingestion_registry.json").read_text(encoding="utf-8")
          and any(i in p.name for p in (tmp_path / "uploads").iterdir()), a, b)
    assert [r["file_id"] for r in I.registry] == [b]
    assert not any(a in p.name for p in (tmp_path / "uploads").iterdir()), "the file's bytes came back"
    #  a design and a cascade, each a row of one file
    for kind, lock, read, write in (("design", "_compositions_lock", "_compositions_for_write", "_save_compositions"),
                                    ("cascade", "_swarm_lock", "_swarms_or_503", "_save_swarms")):
        was = getattr(F, read)()
        try:
            getattr(F, write)([*was, {"id": f"{kind}-one", "name": "x"}, {"id": f"{kind}-two", "name": "x"}])
            OD.journal(kind, f"{kind}-one")
            assert EP.replay(via="g193")["self_deletes_replayed"] == 1
            assert {f"{kind}-one", f"{kind}-two"} & {x["id"] for x in getattr(F, read)()} == {f"{kind}-two"}
        finally:
            getattr(F, write)(was)
    #  a listing; one that the copy says was sold is kept, for its receipts
    for i, sold in (("a1", 0), ("b2", 1)):
        M._listing_path(i).write_text(json.dumps({"id": i, "sales_count": sold}), encoding="utf-8")
        OD.journal("listing", i)
    assert EP.replay(via="g193")["self_deletes_replayed"] == 1
    assert not M._listing_path("a1").exists() and M._listing_path("b2").exists()
    #  a line this version cannot read stops the replay, and nothing is served
    with open(journal, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({**_lines(journal)[0], "id": "erj-0123456789ab", "part": "nowhere:x"}) + "\n")
    assert EP.replay(via="g193")["stopped"] and EP.held()
    journal.unlink()
    assert EP.replay(via="g193")["stopped"] is None and EP.held() is None


def test_g193_r1_an_imported_project_brought_again_after_its_delete_is_kept(monkeypatch, tmp_path, journal):
    """A migration gives a project the same id each time it is brought: one brought since the delete is not the one deleted, and no
    start takes it out; the deleted one, put back by a copy, is taken out."""
    from agentic_core.projects import api as P
    monkeypatch.setattr(P, "_STORE", tmp_path)

    def bring():
        return P.import_project(None, "v-1", "ws-1", "made up", "made up", mandate_id="m-1", source_ref="r-1").id
    pid = bring()
    P._path(pid).unlink()
    OD.journal("project", pid, {"username": "ann", "user_id": "u-ann"})
    at = _lines(journal)[-1]["at"]
    import calendar
    import time
    day = calendar.timegm(time.strptime(at, "%Y-%m-%dT%H:%M:%SZ"))
    assert bring() == pid, "an id given again"

    def made(t):
        P._path(pid).write_text(json.dumps({**json.loads(P._path(pid).read_text(encoding="utf-8")), "created_at": t}), encoding="utf-8")
    made(day + 60)
    assert not EP.replay(via="g193").get("self_deletes_replayed") and P._path(pid).is_file(), "the one brought since was taken out"
    made(day - 60)
    assert EP.replay(via="g193")["self_deletes_replayed"] == 1 and not P._path(pid).exists()


@pytest.mark.parametrize("now", ["[]", "{}", '{"other": 1}'])
def test_g193_r1_a_live_store_emptied_or_misshapen_is_named_and_never_takes_the_place_of_the_archives(now, root, tmp_path, monkeypatch, capsys):  # noqa: F811
    """A roster without its changes reads as one where no seat was ever retired: the archive's stands, and the Owner is told."""
    rel, was = "people/platform_roster.json", [{"seat_id": "made-up", "op": "retire", "at": T0}]
    _world(root, later=True)
    _put(root, rel, was)
    archive = _archived(root, tmp_path)
    _put(root, rel, now)
    into = tmp_path / "back"
    said = _restored(root, archive, into, monkeypatch, capsys)
    assert json.loads((into / rel).read_text(encoding="utf-8")) == was
    assert rel in next(x for x in said.splitlines() if "LACKS DECISIONS THE ARCHIVE HOLDS" in x)


def test_g193_a_source_of_the_science_library_stays_deleted(monkeypatch, tmp_path, journal):
    from agentic_core.science import evidence as E, library as L
    import dataclasses
    from agentic_core import config
    monkeypatch.setattr(config, "settings", dataclasses.replace(config.settings, data_dir=str(tmp_path / "data")))
    one, two = (L.create_collection(None, None, n) for n in ("one", "two"))
    ids = [c.get("collection_id") or c["id"] for c in (one, two)]
    p = E._path(E.owner_key(None))
    _back([p], lambda: (L.delete_collection(None, E.ANY, ids[0]), OD.journal("science_collection", ids[0])),
          lambda i: i in p.read_text(encoding="utf-8"), *ids)


def test_g193_a_delete_made_with_sign_in_off_is_made_again_once_it_is_on(monkeypatch, tmp_path, journal):
    """Found by the suite (run 52130534047): a science library's delete of the one person of a platform with sign-in off, replayed
    after sign-in was turned on, was refused for want of an account, so the replay stopped and the whole platform stayed held."""
    import dataclasses
    from agentic_core import config
    from agentic_core.science import evidence as E, library as L
    monkeypatch.setattr(config, "settings", dataclasses.replace(config.settings, data_dir=str(tmp_path / "data")))
    monkeypatch.setenv("AUTH_ENABLED", "false")
    cols = [c.get("collection_id") or c["id"] for c in (L.create_collection(None, None, n) for n in ("one", "two"))]
    srcs = [E.add_source(None, None, {"title": f"a made-up paper {n}"}, "entered_by_person")["id"] for n in ("one", "two")]
    p = E._path(E.owner_key(None))

    def gone(kind, delete, which):
        def now():
            delete(None, E.ANY, which)
            OD.journal(kind, which)
            monkeypatch.setenv("AUTH_ENABLED", "true")          # the Owner turns sign-in on; then an older copy comes back
        return now
    for kind, delete, (out, stays) in (("science_collection", L.delete_collection, cols), ("science_source", L.delete_source, srcs)):
        monkeypatch.setenv("AUTH_ENABLED", "false")
        _back([p], gone(kind, delete, out), lambda i: i in p.read_text(encoding="utf-8"), out, stays)
    with pytest.raises(E.Refused):                              # and nobody else reaches that file with no account
        L.delete_collection(None, E.ANY, cols[1])
    assert cols[1] in p.read_text(encoding="utf-8")


# ── FU-3570: a cache knows its file by a descriptor ───────────────────────────────────────────────────────────────────
def _by_a_path(src: str) -> bool:
    """Whether the code reads a file's change time from what a PATH answers: os.stat(p) or p.stat(), not os.fstat(fd)."""
    import ast
    tree = ast.parse(src)
    for fn in ast.walk(tree):
        if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            reads = any(isinstance(n, ast.Attribute) and n.attr in ("st_ctime", "st_ctime_ns") for n in ast.walk(fn))
            asks = {n.func.attr for n in ast.walk(fn) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
            if reads and asks & {"stat", "lstat"}:
                return True
    return False


def test_g193_no_cache_tells_a_file_by_what_its_path_says(monkeypatch, tmp_path):
    """The scan is red on the old way, green on the tree; and a file edited in place, its size and time put back, is seen when a path
    answers as Windows does (the time it was made)."""
    import os
    import time
    from agentic_core.config import file_identity
    assert _by_a_path("def f(p):\n    st = p.stat()\n    return st.st_size, st.st_ctime_ns\n")
    assert _by_a_path("def f(p):\n    st = os.stat(p)\n    return st.st_ctime_ns\n")
    bad = [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "agentic_core").rglob("*.py"))
           if "st_ctime" in p.read_text(encoding="utf-8") and _by_a_path(p.read_text(encoding="utf-8"))]
    assert not bad, (bad, "take the file's identity from agentic_core.config.file_identity")
    p = tmp_path / "f"
    p.write_bytes(b"one")
    st, was = p.stat(), file_identity(p)
    assert file_identity(p) == was

    def never(*a, **k):
        raise AssertionError("the path was asked")
    time.sleep(0.05)              # a later tick of the clock the file system keeps: Windows may give two writes in one tick one time
    p.write_bytes(b"two")
    os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
    #  round the one call only: pytest asks os.stat itself when a test fails, and a raiser left in place killed its worker on Windows
    with monkeypatch.context() as m:
        m.setattr(os, "stat", never)
        now = file_identity(p)
    assert now != was
    with pytest.raises(OSError):
        file_identity(tmp_path / "none")


# ── FU-3553: an older live folder whose files bear a new day ──────────────────────────────────────────────────────────
@pytest.mark.parametrize("how", ["older", "cut", "emptied", "newer"])
def test_g193_a_live_store_that_lacks_a_decision_the_archive_holds_is_not_taken(how, root, tmp_path, monkeypatch, capsys):  # noqa: F811
    """The archive holds the scholar's return and the learner's withdrawal; the live files were written since, and hold only the yes. The
    archive's no stands and it is said; the folder is not called older for it; one that holds more is taken as before."""
    pack, one = "scholar_pack_decisions.json", f"qep_consent/{LEARNER}.json"
    _world(root, later=True)
    _put(root, pack, [{"decision": d, "at": T0} for d in ("approve", "return")])
    archive = _archived(root, tmp_path)
    if how == "older":
        _decide(root, ("approve", T0))
        _put(root, pack, [{"decision": "approve", "at": T0}])
        _learner(root, ("opt_in", T0))
    elif how == "cut":
        _put(root, pack, [{"decision": "return", "at": T0}])
    elif how == "emptied":
        _put(root, pack, "[]")
    else:
        _put(root, pack, [{"decision": d, "at": T0} for d in ("approve", "return", "approve")])
    into = tmp_path / "back"
    said = _restored(root, archive, into, monkeypatch, capsys)
    lacks = "LACKS DECISIONS THE ARCHIVE HOLDS: " in said
    assert lacks is (how != "newer") and "IS OLDER than the archive" not in said, said
    if how == "newer":
        assert len(json.loads((into / pack).read_text(encoding="utf-8"))) == 3
        return
    held = json.loads((into / pack).read_text(encoding="utf-8")) if (into / pack).exists() else []
    assert not held or held[-1]["decision"] != "approve"
    assert _open(into)["opt-in"] is False and _open(into)["pack"] is False
    if lacks:
        assert pack in said and (how != "older" or one in said) and "CHILD MODE IS CLOSED" in said


def test_g193_each_store_that_is_only_added_to_is_read_as_it_is_written():
    from agentic_core import older_copies as OC
    at = {"reviewed_at": T0}
    was = {"scholar_pack_decisions.json": [{"a": 1}, {"a": 2}], "people/platform_roster.json": [{"a": 1}, {"a": 2}],
           "qep_consent/x.json": {"entries": [{"a": 1}, {"a": 2}]}, "qep_moderation.json": {"decisions": [{"id": 1}, {"id": 2}]},
           "scholar_review.json": {"k": {"state": "rejected", **at, "history": [{"state": "approved", **at}]}}}
    now = {"scholar_pack_decisions.json": [{"a": 1}], "people/platform_roster.json": [{"a": 1}],
           "qep_consent/x.json": {"entries": [{"a": 1}]}, "qep_moderation.json": {"decisions": [{"id": 1}]},
           "scholar_review.json": {"k": {"state": "approved", **at}}}
    assert len(OC.ADDED_TO) == len(was) and all(OC.row(k) for k in was)
    for k in was:
        assert OC.lacks(k, was[k], now[k]) and not OC.lacks(k, now[k], was[k]) and not OC.lacks(k, was[k], was[k]), k
        assert not OC.lacks(k, was[k], None) and not OC.lacks(k, {"other": 1}, was[k]), k
        #  review 1 - emptied, or of another shape: it holds none of them, and is never taken for the newer copy
        assert all(OC.lacks(k, was[k], x) for x in ([], {}, {"other": 1})), k
    assert not OC.lacks("care/holds.json", [{"a": 1}], [])
