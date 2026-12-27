"""G188 (FU-3551) - NOBODY'S NO IS UNDONE BY AN OLDER COPY: a scholar's return of a pack, a guardian's withdrawal, a learner's,
an ended account, a revoked key, an erased person. Driven on each way back in, a snapshot, a bundle and a backup, each with a
blind in which the rule is taken away and the no is seen undone. The Owner's own records: test_g188_owner_withdrawals.py. All of
it is made up."""
import hashlib
import json
import os
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from agentic_core import older_copies as OC  # noqa: E402
from agentic_core.auth import child_accounts as CA  # noqa: E402
from agentic_core.ops import snapshots as S  # noqa: E402
from agentic_core.religious_domain import approval_pack as ap  # noqa: E402
from agentic_core.religious_domain import consent as RC  # noqa: E402
from test_g188_owner_withdrawals import _cli, _use  # noqa: E402

T0, T1 = "2026-12-20T00:00:00Z", "2026-12-25T00:00:00Z"
LEARNER = "u-" + "0" * 24


@pytest.fixture()
def root(monkeypatch, tmp_path):
    from agentic_core.auth import core
    d = tmp_path / "data"
    d.mkdir()
    _use(monkeypatch, d)
    monkeypatch.setattr(S, "_chains", lambda: [])
    monkeypatch.setattr(core, "_USER_STORE", str(d / "users.json"))
    return d


def _put(d, rel, doc):
    p = d.joinpath(*rel.split("/"))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(doc if isinstance(doc, str) else json.dumps(doc), encoding="utf-8")


def _decide(d, *decisions):
    h = ap.pack_hash(ap.RULES, ap.tools_now(), ap._learner_items())      # G184: the pack as it reads now
    _put(d, ap.PACK_STORE, [{"pack_hash": h, "decision": x, "scholar_id": "made-up", "notes": "", "section_notes": {}, "at": t,
                             "entered_by": "made-up", "attestation": "made up"} for x, t in decisions])


def _learner(d, *actions):
    _put(d, f"qep_consent/{LEARNER}.json", {"key": LEARNER, "entries": [{"action": a, "at": t} for a, t in actions]})


def _world(d, later):
    """The same people before (later=False) and after each has said no."""
    yes, no = ("approve", T0), ("return", T1)
    _decide(d, yes, *([no] if later else []))
    _learner(d, ("opt_in", T0), *([("withdraw", T1)] if later else []))
    _put(d, "child_consent.json", {"uid-kid": {"withdrawn_at": T1} if later else {"features": {}}})
    _put(d, "users.json", {n: {"username": n, "user_id": f"uid-{n}", **({"api_keys": []} if later else {"api_keys": ["k"]})}
                           for n in (("ann",) if later else ("ann", "ended"))})
    _put(d, "agreements_made_up.json", [{"id": "a-1", "state": "withdrawn" if later else "active"}])
    _put(d, "made_up_plain.json", [2 if later else 1])


def _open(d):
    """What stands open in the data folder in use: (the pack approved, the opt-in stands, the child's consent, the ended
    account's name, its key)."""
    es = RC.entries(LEARNER)
    p = d / "users.json"
    users = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    return {"pack": ap.assemble()["state"] == "approved", "opt-in": bool(es) and es[-1]["action"] == "opt_in",
            "child": not CA.withdrawn("uid-kid"), "account": "ended" in users, "key": users.get("ann", {}).get("api_keys") == ["k"]}


ALL, NONE = dict.fromkeys(("pack", "opt-in", "child", "account", "key"), True), dict.fromkeys(
    ("pack", "opt-in", "child", "account", "key"), False)


def test_g188_every_store_whose_words_speak_of_a_no_is_judged(root):
    """A new store of the retention register whose own words speak of a consent, a withdrawal, a revocation or an end is red
    here until older_copies says what an older copy of it would undo, or why the comparison with the live store answers."""
    word = re.compile(r"consent|withdr|revok|retire|\bended\b|refus|declin|suspend|returned|opted|unlink|taken off|\bstop\b", re.I)
    seen, bare = 0, []
    for r in json.loads((ROOT / "docs/RETENTION_REGISTER.json").read_text(encoding="utf-8"))["stores"]:
        words = " ".join([r["store"], str(r.get("holds") or "")] + ([str(r.get("kept") or "")] if not r.get("holds") else []))
        if not word.search(words):
            continue
        seen += 1
        lives = r.get("lives") or [r["store"]]
        if r["store"] in OC.LOOKED_AT or all(S.never_put_back(x.replace("*", "x")) or OC.row(x) for x in lives):
            continue
        bare.append((r["store"], lives, sorted({m.group(0).lower() for m in word.finditer(words)})))
    assert seen > 30 and not bare, bare
    assert not [k for k in OC.LOOKED_AT if S.never_put_back(k)], "judged twice"


def test_g188_no_restore_of_a_snapshot_undoes_a_no(root, monkeypatch):
    import asyncio
    _world(root, later=False)
    assert _open(root) == ALL
    sid = S.take(by="g188")["snapshot"]
    assert S.verify(sid)["state"] == "verified"
    _world(root, later=True)
    assert _open(root) == NONE
    held = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file() and "ops_snapshots" not in p.parts}
    copies = [r["path"] for r in S.manifest(sid)["files"]]
    for rel in (ap.PACK_STORE, f"qep_consent/{LEARNER}.json", "child_consent.json"):
        assert rel in copies
        sha = hashlib.sha256((S.folder() / sid / "files" / rel).read_bytes()).hexdigest()
        for way in (lambda: asyncio.run(S.file_restore(sid, rel, "made-up")),
                    lambda: asyncio.run(S.restore_store(sid, rel, "cca-0123456789", {"username": "made-up"})),
                    lambda: S._do_restore(sid, rel, sha, "cca-0123456789")):
            with pytest.raises(S.Refused, match="could undo it.*nothing was changed"):
                way()
    for rel in OC.ROWS:
        with pytest.raises(S.Refused):
            S._restorable(rel.replace("*", "x"))
    assert "users.json" not in copies
    #  a store on no list: refused where the live one says something was ended since, and put back where nothing was
    was, now = root / "was.json", root / "now.json"
    for a, b, why in (([{"id": "a", "state": "active"}], [{"id": "a", "state": "withdrawn"}], True),
                      ([{"id": "a"}], [{"id": "a", "revoked_at": T1}], True),
                      ([{"id": "a", "state": "pending"}], [{"id": "a", "state": "approved"}], True),
                      ([{"id": "a", "n": 1}], [{"id": "a", "n": 2}], False), ([{"id": "a", "state": "active"}], "not whole", False)):
        was.write_text(json.dumps(a), encoding="utf-8")
        now.write_text("{" if b == "not whole" else json.dumps(b), encoding="utf-8")
        assert bool(S.ended_since(was, now)) is why, (a, b)
        if why:
            monkeypatch.setattr(S, "_root", lambda: root)
            with pytest.raises(S.Refused, match="nothing was changed"):
                S._nothing_ended("now.json", was)
    assert {k: (root / k).read_bytes() for k in held} == held and _open(root) == NONE
    #  the blind: with the list taken away the same restore undoes each
    from agentic_core.auth import erase_person
    monkeypatch.setattr(erase_person, "restore_begun", lambda *a, **k: "made-up")
    monkeypatch.setattr(erase_person, "replay", lambda **k: {"replayed": 0})
    monkeypatch.setattr(OC, "ROWS", {})
    monkeypatch.setattr(S, "ended_since", lambda *a: None)
    for rel in (ap.PACK_STORE, f"qep_consent/{LEARNER}.json", "child_consent.json"):
        S._do_restore(sid, rel, hashlib.sha256((S.folder() / sid / "files" / rel).read_bytes()).hexdigest(), "made-up")
    assert _open(root) == {**ALL, "account": False, "key": False}, "the drive would not have seen a no undone"


def test_g188_a_bundle_brings_no_store_of_the_platforms_own(root, tmp_path, monkeypatch):
    from agentic_core.migration import bundle as B, restore as R
    into = tmp_path / "fresh"
    into.mkdir()
    for rel in (ap.PACK_STORE, "scholar_review.json", "scholar_roster.json", "child_consent.json", "child_codes.json",
                "./" + ap.PACK_STORE, "Child_Consent.json", "lab/STOP"):
        with pytest.raises(R.Refused):
            R._write_rows(into, [{"store": rel, "key": "item", "record": {}}])
    assert not list(into.iterdir())
    #  no store a bundle is made to carry is one of them
    assert [p for p in [x[0] for x in B.PERSON_STORES] + list(B.ENTITY_STORES) + list(B.MADE_BY) if OC.platform_alone(p)] == []
    monkeypatch.setattr(OC, "PLATFORM_ALONE", ())                  # the blind
    assert R._write_rows(into, [{"store": ap.PACK_STORE, "key": "item", "record": {}}]) == 1


def _backed_up(root, tmp_path):
    _world(root, later=False)
    got = _cli("backup", "--to", tmp_path / "out", d=root)
    assert got.returncode == 0, got.stdout + got.stderr
    _world(root, later=True)
    _put(root, "erasure_journal.jsonl", "")
    return next((tmp_path / "out").iterdir())


def test_g188_a_backup_restored_beside_the_live_folder_keeps_every_no(root, tmp_path, monkeypatch):
    archive = _backed_up(root, tmp_path)
    (root / "lab").mkdir()
    (root / "lab/STOP").write_text("stopped", encoding="utf-8")
    was = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    into = tmp_path / "back"
    got = _cli("restore", archive, "--into", into, d=root)
    assert got.returncode == 0 and "FROM THE LIVE FOLDER" in got.stdout and "CHILD MODE" not in got.stdout, got.stdout + got.stderr
    for rel in (ap.PACK_STORE, "child_consent.json", "users.json", f"qep_consent/{LEARNER}.json", "agreements_made_up.json",
                "lab/STOP"):
        assert (into / rel).read_bytes() == (root / rel).read_bytes(), rel
        if rel != "lab/STOP":
            assert len(list((into / rel).parent.glob(pathlib.Path(rel).name + ".from-backup-*"))) == 1, rel
    assert json.loads((into / "made_up_plain.json").read_text()) == [1], "what nobody ended is the archive's"
    assert {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()} == was
    #  the first start erases again in full: a restore began, and nothing closed it
    from agentic_core.auth import core, erase_person as EP
    _use(monkeypatch, into)
    monkeypatch.setattr(core, "_USER_STORE", str(into / "users.json"))
    assert len(EP._pending_restores(EP.read_journal(strict=True))) == 1 and _open(into) == NONE
    #  the live folder is as it was, and a restore with nothing changed since brings nothing and puts nothing aside
    _use(monkeypatch, root)
    assert _cli("backup", "--to", tmp_path / "out2", d=root).returncode == 0
    got = _cli("restore", next((tmp_path / "out2").iterdir()), "--into", tmp_path / "back2", d=root)
    assert got.returncode == 0 and "FROM THE LIVE" not in got.stdout and "PUT ASIDE" not in got.stdout, got.stdout
    assert {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()} == {
        p.relative_to(tmp_path / "back2").as_posix(): p.read_bytes() for p in (tmp_path / "back2").rglob("*") if p.is_file()}


def test_g188_a_backup_restored_alone_opens_nothing_it_can_shut_and_names_the_rest(root, tmp_path, monkeypatch):
    archive = _backed_up(root, tmp_path)
    from agentic_core.auth import core
    #  a look that did not finish is never taken for a restore: the folder is not to be used, and it says so
    with monkeypatch.context() as m:
        sys.path.insert(0, str(ROOT / "scripts"))
        import backup_stores as BS
        m.setattr(BS, "_older", lambda *a: (_ for _ in ()).throw(RuntimeError("made up")))
        assert BS.restore(archive, tmp_path / "unlooked") == 1
    other = tmp_path / "another-machine"
    other.mkdir()
    root.rename(tmp_path / "gone")                                  # review 1: the folder the archive names is looked for too
    into = tmp_path / "back"
    got = _cli("restore", archive, "--into", into, d=other)
    assert got.returncode == 0 and "CHILD MODE IS CLOSED" in got.stdout and "FROM THE LIVE FOLDER" not in got.stdout, got.stdout
    assert list(other.iterdir()) == [], "a restore wrote in the data folder it only reads"
    assert re.search(r"OLDER, AND NOT CHECKED: .*users\.json", got.stdout), got.stdout
    _use(monkeypatch, into)
    monkeypatch.setattr(core, "_USER_STORE", str(into / "users.json"))
    assert _open(into) == {**NONE, "account": True, "key": True}
    #  review 2, CHANGED ON PURPOSE: the closing is in the consent store, not a file whose going opened every child at once;
    #  the Owner opens one child at a time, once its guardian was asked (test_g188_children.py drives the command)
    assert not (into / CA.OLDER_COPY).exists() and CA.consent_may_be_older("uid-kid")
    #  the blind: with the rule taken away every no is undone
    sys.path.insert(0, str(ROOT / "scripts"))
    import backup_stores as BS
    monkeypatch.setattr(BS, "_older", lambda *a: {"live": [], "aside": [], "alone": [], "child": "", "same": False})
    assert BS.restore(archive, tmp_path / "back3") == 0
    _use(monkeypatch, tmp_path / "back3")
    monkeypatch.setattr(core, "_USER_STORE", str(tmp_path / "back3" / "users.json"))
    assert _open(tmp_path / "back3") == ALL, "the drive would not have seen a no undone"


#  review 1 - the live folder half there, damaged, older than the backup, another installation's, or moved
def _restored(root, archive, into, monkeypatch, capsys):
    """Restored with root as the data folder in use; the restored folder is then the one in use. What was said."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import backup_stores as BS
    from agentic_core.auth import core
    _use(monkeypatch, root)
    capsys.readouterr()
    assert BS.restore(archive, into) == 0
    _use(monkeypatch, into)
    monkeypatch.setattr(core, "_USER_STORE", str(into / "users.json"))
    return capsys.readouterr().out


def _archived(root, tmp_path, name="out"):
    got = _cli("backup", "--to", tmp_path / name, d=root)
    assert got.returncode == 0, got.stdout + got.stderr
    return next((tmp_path / name).iterdir())


ENDS = ("erasure_journal.jsonl", "interop/peer_revocations.jsonl", "mcp/grants.ends.jsonl")


def _ends(d, *ids):
    for rel in ENDS:
        _put(d, rel, "".join(json.dumps({"id": i}) + "\n" for i in ids))


@pytest.mark.parametrize("how", ["missing", "damaged", "emptied"])
def test_g188_r1_a_live_store_missing_damaged_or_emptied_never_takes_the_place_of_the_archives_no(how, root, tmp_path, monkeypatch, capsys):
    """The archive holds the no; the live folder lost it. A consent store without its withdrawal reads as consent, a journal
    without its line forgets the erasure, and a users store that is gone takes everybody's account with it."""
    _world(root, later=True)
    _ends(root, "was-ended")
    archive = _archived(root, tmp_path)
    for rel in ("child_consent.json", "users.json", *ENDS):
        p = root / rel
        if how == "missing":
            p.unlink()
        else:
            p.write_text("{\"id\": \"cut" if how == "damaged" else "{}" if rel == "users.json" else
                         "[" if rel.endswith(".json") else "", encoding="utf-8")
    into = tmp_path / "back"
    said = _restored(root, archive, into, monkeypatch, capsys)
    assert _open(into) == NONE and json.loads((into / "users.json").read_text(encoding="utf-8")).keys() == {"ann"}
    for rel in ENDS:
        assert "was-ended" in (into / rel).read_text(encoding="utf-8"), rel
    assert re.search(r"OLDER, AND NOT CHECKED: .*users\.json", said) and "CHILD MODE IS CLOSED" in said, said
    assert json.loads((into / "child_consent.json").read_text(encoding="utf-8"))["uid-kid"]["withdrawn_at"] == T1


def test_g188_r1_a_live_folder_older_than_the_backup_brings_nothing_back(root, tmp_path, monkeypatch, capsys):
    """The folder in use was itself put back from an older copy: the archive is the newer of the two."""
    _world(root, later=False)
    _ends(root, "first")
    _put(root, f"qep_consent/u-{'1' * 24}.json", {"key": "gone since", "entries": [{"action": "opt_in", "at": T0}]})
    was = {p: (p.read_bytes(), p.stat().st_mtime_ns - 10 ** 9) for p in root.rglob("*") if p.is_file()}
    _world(root, later=True)
    _ends(root, "first", "second")
    (root / f"qep_consent/u-{'1' * 24}.json").unlink()
    archive = _archived(root, tmp_path)
    for p, (b, t) in was.items():
        p.write_bytes(b)
        os.utime(p, ns=(t, t))
    (root / "lab").mkdir()
    (root / "lab/STOP").write_text("stopped", encoding="utf-8")
    into = tmp_path / "back"
    said = _restored(root, archive, into, monkeypatch, capsys)
    assert _open(into) == NONE and "IS OLDER than the archive" in said and "CHILD MODE IS CLOSED" in said, said
    assert not (into / f"qep_consent/u-{'1' * 24}.json").exists() and (into / "lab/STOP").exists()
    for rel in ENDS:
        assert "second" in (into / rel).read_text(encoding="utf-8"), rel


def test_g188_r1_what_was_ended_on_both_sides_stays_ended(root, tmp_path, monkeypatch, capsys):
    _world(root, later=False)
    _ends(root, "in-both", "in-the-archive")
    archive = _archived(root, tmp_path)
    _world(root, later=True)
    _ends(root, "in-both", "in-the-live-one")
    into = tmp_path / "back"
    _restored(root, archive, into, monkeypatch, capsys)
    for rel in ENDS:
        ids = [json.loads(x).get("id") for x in (into / rel).read_text(encoding="utf-8").splitlines()]
        assert ids[:3] == ["in-the-archive", "in-both", "in-the-live-one"], (rel, ids)
    assert _open(into) == NONE


def test_g188_r1_another_installation_at_the_same_path_takes_nobodys_account(root, tmp_path, monkeypatch, capsys):
    """The machine was lost, set up again at the same path and started once: its folder knows none of these people. What they
    are owed comes back from the archive, and is named as not checked."""
    _world(root, later=False)
    _put(root, "change_control/cca-1.json", {"cca_id": "cca-1", "status": "submitted"})
    _put(root, "org/vsb-1/channels.json", {"channels": []})
    archive = _archived(root, tmp_path)
    root.rename(tmp_path / "lost")
    _put(root, "users.json", {"admin": {"username": "admin", "user_id": "uid-new"}})
    _put(root, "change_control/cca-9.json", {"cca_id": "cca-9"})
    into = tmp_path / "back"
    said = _restored(root, archive, into, monkeypatch, capsys)
    assert _open(into) == {**NONE, "account": True, "key": True} and "FROM THE LIVE FOLDER" not in said, said
    assert (into / "change_control/cca-1.json").exists() and (into / "org/vsb-1/channels.json").exists()
    assert not (into / "change_control/cca-9.json").exists() and "CHILD MODE IS CLOSED" in said


def test_g188_r1_a_folder_half_there_deletes_nothing_and_one_whole_does(root, tmp_path, monkeypatch, capsys):
    _world(root, later=False)
    for i in (1, 2):
        _put(root, f"change_control/cca-{i}.json", {"cca_id": f"cca-{i}", "status": "submitted"})
    _put(root, "org/vsb-1/channels.json", {"channels": []})
    archive = _archived(root, tmp_path)
    (root / "change_control/cca-1.json").unlink()                   # deleted by a person: its folder is there
    (root / "org/vsb-1/channels.json").unlink()                     # lost with its whole folder
    (root / "org/vsb-1").rmdir()
    (root / "org").rmdir()
    into = tmp_path / "back"
    said = _restored(root, archive, into, monkeypatch, capsys)
    assert not (into / "change_control/cca-1.json").exists() and (into / "change_control/cca-2.json").exists()
    assert (into / "org/vsb-1/channels.json").exists() and re.search(r"NOT CHECKED: .*org/vsb-1", said), said


def test_g188_r1_the_live_folder_is_found_where_it_was_moved_or_where_the_archive_names_it(root, tmp_path, monkeypatch, capsys):
    archive = _backed_up(root, tmp_path)
    moved, empty = tmp_path / "moved", tmp_path / "empty"
    empty.mkdir()
    said = _restored(empty, archive, tmp_path / "back1", monkeypatch, capsys)      # DATA_DIR not set in this window
    assert _open(tmp_path / "back1") == NONE and f"FROM THE LIVE FOLDER {root}" in said, said
    root.rename(moved)
    said = _restored(moved, archive, tmp_path / "back2", monkeypatch, capsys)
    assert _open(tmp_path / "back2") == NONE and f"FROM THE LIVE FOLDER {moved}" in said, said


def test_g188_r1_a_restore_that_stops_half_way_leaves_nothing_a_server_would_open(root, tmp_path, monkeypatch, capsys):
    """Stopped, killed, or its look at the live folder not finished: the files stay one folder down, where nothing reads them, so
    even a folder used by mistake opens nobody's account."""
    archive = _backed_up(root, tmp_path)
    sys.path.insert(0, str(ROOT / "scripts"))
    import backup_stores as BS
    _use(monkeypatch, root)
    looked = BS._older

    def stopped(*a):
        looked(*a)
        raise KeyboardInterrupt
    with monkeypatch.context() as m:
        m.setattr(BS, "_older", stopped)
        with pytest.raises(KeyboardInterrupt):
            BS.restore(archive, tmp_path / "killed")
    #  review 2: beside them only the file that shuts child mode, made before any store
    left = [CA.OLDER_COPY, "unfinished"]
    assert sorted(p.name for p in (tmp_path / "killed").iterdir()) == left
    #  the program that looks fails, or ends well with no answer: neither is taken for having looked
    ways = [("raises", None)] + ([("/bin/true", "/bin/true"), ("/bin/false", "/bin/false")] if os.name == "posix" else [])
    for i, (_, exe) in enumerate(ways):
        into = tmp_path / f"back{i}"
        with monkeypatch.context() as m:
            if exe:
                m.setattr(BS.sys, "executable", exe)
            else:
                m.setattr(BS, "_older", lambda *a: (_ for _ in ()).throw(TypeError("made up")))
            assert BS.restore(archive, into) == 1
        said = capsys.readouterr().out
        assert "FAILED: what was ended" in said and "DO NOT USE" in said and "To use them" not in said, said
        assert sorted(p.name for p in into.iterdir()) == left


def test_g188_r1_no_name_a_disk_reads_as_the_store_passes_a_snapshot_or_a_bundle(root, tmp_path):
    from agentic_core.migration import restore as R
    for n in (ap.PACK_STORE, "child_consent.json", "ops_approvals.json"):
        for way in (f"{n}/.", f"x/../{n}", f"{n}::$DATA", n.upper(), f"{n}. "):
            with pytest.raises(S.Refused, match="nothing was changed"):
                S._restorable(way)
            with pytest.raises(R.Refused):
                R._write_rows(tmp_path / "fresh", [{"store": way, "key": "item", "record": {}}])
    was = root / "was.json"
    _put(root, "was.json", [{"id": "a", "state": "active"}])
    _put(root, "now.json", [{"id": "a", "state": "withdrawn"}])
    with pytest.raises(S.Refused, match="nothing was changed"):
        S._nothing_ended("now.json::$DATA", was)


def test_g188_r1_a_restore_works_beside_a_damaged_live_folder_and_writes_nothing_in_it(root, tmp_path):
    """Loading the platform opens the data folder's log and makes a sign-in key it does not find: a damaged log stopped the
    restore, and a key just made took the place of the archive's."""
    _world(root, later=False)
    _put(root, "jwt_secret.key", "made up, the archive's")
    archive = _archived(root, tmp_path)
    (root / "jwt_secret.key").unlink()
    (root / "interactions.db").write_bytes(bytes(range(256)) * 16)
    held = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    into = tmp_path / "back"
    got = _cli("restore", archive, "--into", into, d=root)
    assert got.returncode == 0, got.stdout + got.stderr
    assert (into / "jwt_secret.key").read_text(encoding="utf-8") == "made up, the archive's", got.stdout
    assert {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()} == held


#  the join of both reviews
def test_g188_a_file_put_aside_that_holds_somebody_erased_is_named_counted_and_left_to_the_owner(root, tmp_path, monkeypatch, capsys):
    """No erasure reaches a file put aside. The restore gives its exact name and how many of the erased it names, never who;
    it deletes nothing; and where the record of erasures does not read whole it says that instead of a number."""
    _world(root, later=False)
    archive = _archived(root, tmp_path)
    _world(root, later=True)
    _put(root, "erasure_journal.jsonl", "".join(json.dumps({"id": f"e-{n}", "event": "erased", "name": n, "user_id": f"uid-{n}"}) + "\n"
                                                for n in ("ended", "never-in-the-archive")))
    into = tmp_path / "back"
    said = _restored(root, archive, into, monkeypatch, capsys)
    kept = sorted(p for p in into.rglob("*.from-backup-*"))
    holds = [p.relative_to(into).as_posix() for p in kept if "uid-ended" in p.read_text(encoding="utf-8")]
    assert len(kept) >= 5 and len(holds) == 1 and holds[0].startswith("users.json.from-backup-")
    for p in kept:
        assert p.relative_to(into).as_posix() in said, p
    assert "Of the 2 erased account(s) on record" in said and f"still hold: 1 in {holds[0]}." in said, said
    assert "DELETE IT YOURSELF" in said and "never-in-the-archive" not in said and "uid-" not in said
    (root / "erasure_journal.jsonl").write_text('{"id": "cut', encoding="utf-8")
    said = _restored(root, archive, tmp_path / "back2", monkeypatch, capsys)
    assert "nothing here can say how many" in said and "erased account(s) on record" not in said, said


def test_g188_an_older_live_folder_whose_files_bear_a_new_day_does_not_open_what_the_archive_ended(root, tmp_path, monkeypatch, capsys):
    """An older copy of the data folder put back by a copy that keeps no times: its files look newer than the archive's."""
    rows = {"id": "ap-1", "state": "active"}
    _world(root, later=True)
    _put(root, "ops_approvals.json", [{**rows, "state": "revoked"}])
    archive = _archived(root, tmp_path)
    _world(root, later=False)
    _put(root, "ops_approvals.json", [rows])
    into = tmp_path / "back"
    said = _restored(root, archive, into, monkeypatch, capsys)
    assert json.loads((into / "ops_approvals.json").read_text(encoding="utf-8"))[0]["state"] == "revoked"
    assert re.search(r"ENDED IN THE ARCHIVE: .*ops_approvals\.json", said) and "CHILD MODE IS CLOSED" in said, said
    assert _open(into)["child"] is False


def test_g188_the_one_database_loses_an_erased_persons_words_again_at_the_first_start(root, tmp_path, monkeypatch, capsys):
    """No database is compared with the live one: the platform has one, the log of conversations, which holds nobody's no. The
    archive's older copy brings back an erased person's words, and the first start takes them out again before it serves."""
    import sqlite3
    from agentic_core.auth import core, erase_person as EP
    log = root / "interactions.db"
    con = sqlite3.connect(log)
    con.execute("CREATE TABLE logs (timestamp TEXT, agent TEXT, user_query TEXT, ai_response TEXT, feedback INTEGER, owner_id TEXT)")
    con.executemany("INSERT INTO logs VALUES (?, 'made-up', ?, 'made up', 0, ?)", [(T0, "words of one erased", "ended"), (T0, "words of one who stays", "ann")])
    con.commit()
    con.close()
    _world(root, later=False)
    archive = _archived(root, tmp_path)
    con = sqlite3.connect(log)
    con.execute("DELETE FROM logs WHERE owner_id = 'ended'")
    con.commit()
    con.close()
    _world(root, later=True)
    monkeypatch.setattr(core, "_USER_STORE", root / "users.json")
    _use(monkeypatch, root)
    from agentic_core.auth import names
    names.record_removed("ended", "uid-ended")
    EP.journal_erased("ended", {"user_id": "uid-ended"}, {})
    into = tmp_path / "back"
    _restored(root, archive, into, monkeypatch, capsys)
    assert b"words of one erased" in (into / "interactions.db").read_bytes(), "the drive would not have seen them come back"
    monkeypatch.setattr(core, "_USER_STORE", into / "users.json")
    monkeypatch.setattr("agentic_core.ai.logger.interaction_logger.db_path", str(into / "interactions.db"))
    done = EP.replay(via="the server's start")
    raw = (into / "interactions.db").read_bytes()
    assert not done.get("held") and b"words of one erased" not in raw and b"words of one who stays" in raw, done
