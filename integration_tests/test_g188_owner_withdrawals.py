"""G188 (W3528) - NO COPY OF A STORE UNDOES THE OWNER'S WITHDRAWAL. The Owner's records (agentic_core/owner_records.py) are
read by "the latest decides", so an older copy put back would open again what the Owner shut. Every way a copy comes back is
driven here with two real kinds, the clearance of a Science instrument and a held science source, given, copied, withdrawn and
restored; each has a blind, in which the rule is taken away and the withdrawal is seen undone. All of it is made up."""
import hashlib
import importlib
import json
import os
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from agentic_core import owner_records as OR  # noqa: E402
from agentic_core import owner_stores as OS  # noqa: E402
from agentic_core.ops import snapshots as S  # noqa: E402
from agentic_core.science import instruments as I  # noqa: E402
from agentic_core.science.providers import held  # noqa: E402

GONE = (I.CLEARANCE_STORE, held.HELD_STORE)
WORK = json.dumps({"results": []}).encode("utf-8")


def _yes(spec):
    return {k: {"answer": "yes", "on": "2026-12-12"} for k in spec}


def _use(monkeypatch, d):
    """This process's data root is d from here on (as DATA_DIR sets it at a start)."""
    import dataclasses
    from agentic_core import config
    monkeypatch.setattr(config, "settings", dataclasses.replace(config.settings, data_dir=str(d)))


@pytest.fixture()
def root(monkeypatch, tmp_path):
    """A data root of this test's own, where both stores and the snapshots live."""
    from agentic_core.api import change_control as cc
    d = tmp_path / "data"
    d.mkdir()
    _use(monkeypatch, d)
    monkeypatch.setattr(cc, "_CCA_STORE", tmp_path / "cca")
    (tmp_path / "cca").mkdir()
    monkeypatch.setattr(S, "_chains", lambda: [])
    assert I.clearance_path().parent == d and held.store_path().parent == d and S.folder().parent == d
    return d


def _opened():
    """What the two records open now: (the instrument cleared, the held source's record in force)."""
    try:
        rows = held.records()
    except Exception:                                   # noqa: BLE001 - a store not read whole admits nothing
        rows = []
    return I.cleared("CUS"), bool(rows) and rows[-1]["action"] == "release"


def _give(d):
    from scripts import instrument_record as ir
    cca = ir.file_change("CUS")["change"]
    p = held.held_path("openalex", "works.json")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(WORK)
    OR.record("instrument-clearance", "release", _yes(I.CLEARANCE_ATTESTATIONS), fields={"instrument": "CUS", "change": cca})
    OR.record("science-held-source", "release", _yes(held.HELD_ATTESTATIONS),
              fields={"provider": "openalex", "file": "works.json", "licence": "made up"})
    assert _opened() == (True, True), "the records given open what they name"


def _withdraw():
    OR.record("instrument-clearance", "withdraw", None, fields={"design_digest": I.design_digest("CUS")})
    OR.record("science-held-source", "withdraw", None, fields={held.HELD_FP: hashlib.sha256(WORK).hexdigest()})
    assert _opened() == (False, False)


def test_g188_every_store_the_owners_command_writes_is_in_the_one_list_and_a_new_kind_that_is_not_is_refused(root, monkeypatch):
    assert set(OR.KINDS) == set(OS.PATHS), "a kind of the Owner's records is kept where no copy leaves it out"
    seen = {k: pathlib.Path(OR.KINDS[k]()["path"]()) for k in OR.KINDS}
    assert seen == {k: OS.path_of(k) for k in OS.PATHS} and len(set(seen.values())) == len(seen) == len(OS.names())
    assert all(p.parent == root for p in seen.values()), seen
    for p in seen.values():
        n = p.name
        for way in (n, "x/" + n, "./" + n, "x\\" + n, n.upper(), n + ".", n + " ", f".{n}.restoring",
                    n + ".before-restore-20261226T000000Z", n + ".from-backup-20261226T000000Z"):
            assert OS.is_one(way), way
    for other in ("economy_owner_payments.json", "users.json", "my_" + GONE[0], GONE[0][:-5] + "s.json", ""):
        assert not OS.is_one(other), other
    #  a kind the list lacks, or one kept elsewhere than it says: no release is written; a withdrawal always is
    _give(root)
    fields = {"provider": "openalex", "file": "works.json", "licence": "made up"}
    was = held.store_path().read_bytes()
    with monkeypatch.context() as m:
        m.delitem(OS.PATHS, "science-held-source")
        with pytest.raises(OR.Refused, match="owner_stores"):
            OR.record("science-held-source", "release", _yes(held.HELD_ATTESTATIONS), fields=fields)
    with monkeypatch.context() as m:
        m.setitem(OS.PATHS, "science-held-source", OS.PATHS["instrument-clearance"])
        with pytest.raises(OR.Refused, match="owner_stores"):
            OR.record("science-held-source", "release", _yes(held.HELD_ATTESTATIONS), fields=fields)
        assert held.store_path().read_bytes() == was
        _withdraw()


def _old_snapshot(monkeypatch):
    """A snapshot as one made before the mend: it holds both records."""
    with monkeypatch.context() as m:
        m.setattr(OS, "names", lambda: frozenset())
        sid = S.take(by="g188 before the mend")["snapshot"]
    assert {r["path"] for r in S.manifest(sid)["files"]} >= set(GONE) and S.verify(sid)["state"] == "verified"
    return sid


def test_g188_a_snapshot_leaves_every_owners_record_out_by_name_and_no_restore_of_one_undoes_a_withdrawal(root, monkeypatch):
    import asyncio
    _give(root)
    for k in OS.PATHS:                                  # a file at every one of the ten
        p = OS.path_of(k)
        if not p.exists():
            p.write_text("[]", encoding="utf-8")
    new = S.take(by="g188")["snapshot"]
    man = S.manifest(new)
    said = {o["path"]: o["why"] for o in man["omitted"]}
    for k in OS.PATHS:
        n = OS.path_of(k).name
        assert said.get(n) == OS.SAID and n not in {r["path"] for r in man["files"]}, (k, said.get(n))
        assert not list((S.folder() / new).rglob(n + "*")), k
    old = _old_snapshot(monkeypatch)
    _withdraw()
    live = {n: (root / n).read_bytes() for n in GONE}
    for sid in (new, old):
        for n in GONE:
            sha = hashlib.sha256((S.folder() / old / "files" / n).read_bytes()).hexdigest()
            for way in (lambda: asyncio.run(S.file_restore(sid, n, "made-up")),
                        lambda: asyncio.run(S.restore_store(sid, n, "cca-0123456789", {"username": "made-up"})),
                        lambda: S._do_restore(old, n, sha, "cca-0123456789")):
                with pytest.raises(S.Refused, match="undo a later withdrawal.*nothing was changed"):
                    way()
            assert (root / n).read_bytes() == live[n]
    assert _opened() == (False, False)
    assert not [p.name for p in root.iterdir() if "before-restore" in p.name]
    #  the blind: with the rule taken away the same restore does undo it
    from agentic_core.auth import erase_person
    monkeypatch.setattr(erase_person, "restore_begun", lambda *a, **k: "made-up")
    monkeypatch.setattr(erase_person, "replay", lambda **k: {"replayed": 0})
    with monkeypatch.context() as m:
        m.setattr(OS, "names", lambda: frozenset())
        for n in GONE:
            S._do_restore(old, n, hashlib.sha256((S.folder() / old / "files" / n).read_bytes()).hexdigest(), "made-up")
    assert _opened() == (True, True), "the drive would not have seen a withdrawal undone"


def test_g188_no_snapshot_or_restore_goes_on_when_the_list_cannot_be_told(root, monkeypatch, tmp_path):
    _give(root)
    old = _old_snapshot(monkeypatch)
    import backup_stores as BS
    assert _cli("backup", "--to", tmp_path / "out", d=root).returncode == 0
    archive = next((tmp_path / "out").iterdir())

    def cannot():
        raise ModuleNotFoundError("a reader that is not there")
    monkeypatch.setitem(OS.PATHS, "made-up", cannot)
    before = sorted(p.name for p in S.folder().iterdir())
    for way in (lambda: S.take(by="g188"), lambda: S._restorable(GONE[0]), lambda: S._restorable("ops_incidents.json"),
                lambda: BS.restore(archive, tmp_path / "back")):
        with pytest.raises(ModuleNotFoundError):
            way()
    assert sorted(p.name for p in S.folder().iterdir()) == before and old in before
    assert not (tmp_path / "back").exists() or not list((tmp_path / "back").iterdir())


def test_g188_a_bundle_restored_writes_no_owners_record(root, tmp_path, monkeypatch):
    """A business's or a person's file: its restore (migration/restore.py) refuses a row of each, however the row names it."""
    from agentic_core.migration import restore as R
    into = tmp_path / "fresh"
    into.mkdir()
    for k in OS.PATHS:
        n = OS.path_of(k).name
        for rel in (n, "x/" + n, n.upper(), n + "."):
            with pytest.raises(R.Refused, match="refused"):
                R._write_rows(into, [{"store": rel, "key": "item", "record": {}}])
    assert not list(into.iterdir())
    monkeypatch.setattr(OS, "names", lambda: frozenset())          # the blind
    assert R._write_rows(into, [{"store": GONE[0], "key": "item", "record": {}}]) == 1 and (into / GONE[0]).exists()


def _cli(*a, d):
    return subprocess.run([sys.executable, str(ROOT / "scripts/backup_stores.py"), *map(str, a)], cwd=str(ROOT),
                          env={**os.environ, "DATA_DIR": str(d), "WORKSTATION_DATA_DIR": str(d), "PROJECTS_DIR": str(d / "pj"),
                               "WORKSTATION_UEG_PATH": str(d / "ueg.json"), "PYTHONPATH": str(ROOT)},
                          capture_output=True, text=True, encoding="utf-8", errors="replace")


def test_g188_a_backup_restored_puts_the_owners_records_aside_whole_and_the_withdrawal_stands(root, tmp_path, monkeypatch):
    """The Owner's archive keeps them; its restore puts each aside, byte for byte, under a name nothing reads, and says so. A
    second backup and restore of that folder, and a snapshot of it, bring none back either."""
    _give(root)
    (root / "made_up_plain.json").write_text("[1]", encoding="utf-8")
    held_then = {n: (root / n).read_bytes() for n in GONE}
    got = _cli("backup", "--to", tmp_path / "out", d=root)
    assert got.returncode == 0, got.stdout + got.stderr
    archive = next((tmp_path / "out").iterdir())
    _withdraw()
    into = tmp_path / "back"
    got = _cli("restore", archive, "--into", into, d=root)
    assert got.returncode == 0 and "PUT ASIDE: 2 file(s) of the Owner's own records" in got.stdout, got.stdout + got.stderr
    aside = {n: [p for p in into.iterdir() if p.name.startswith(n) and p.suffix != ".lock"] for n in GONE}
    for n, ps in aside.items():
        assert len(ps) == 1 and ".from-backup-" in ps[0].name and ps[0].name in got.stdout, ps
        assert ps[0].read_bytes() == held_then[n]
    assert (into / "made_up_plain.json").read_text(encoding="utf-8") == "[1]"
    assert (into / "science/held/openalex/works.json").read_bytes() == WORK
    _use(monkeypatch, into)
    assert held.store_path().parent == into and _opened() == (False, False)
    #  again, from the folder restored
    sid = S.take(by="g188")["snapshot"]
    assert not [r["path"] for r in S.manifest(sid)["files"] if OS.is_one(r["path"])]
    assert _cli("backup", "--to", tmp_path / "out2", d=into).returncode == 0
    got = _cli("restore", next((tmp_path / "out2").iterdir()), "--into", tmp_path / "back2", d=into)
    assert got.returncode == 0 and "PUT ASIDE" not in got.stdout, got.stdout
    assert not [n for n in GONE if (tmp_path / "back2" / n).exists()]
    assert {p.name for ps in aside.values() for p in ps} <= {p.name for p in (tmp_path / "back2").iterdir()}
    #  the Owner, having withdrawn nothing since, may take the end off the name: whole, as it was
    for n, ps in aside.items():
        os.replace(ps[0], into / n)
    assert _opened() == (True, True)
    #  the blind: with the rule taken away the archive's restore does bring both back as they were
    import backup_stores as BS
    with monkeypatch.context() as m:
        m.setattr(OS, "names", lambda: frozenset())
        assert BS.restore(archive, tmp_path / "back3") == 0
    _use(monkeypatch, tmp_path / "back3")
    assert _opened() == (True, True), "the drive would not have seen a withdrawal undone"


def test_g188_the_release_image_and_the_repository_hold_no_owners_record(root):
    """The image is built from the tree, whose data/ stays out of it, and no file the tree tracks bears a store's name."""
    tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z"], capture_output=True).stdout.decode("utf-8").split("\0")
    assert len(tracked) > 1000 and [f for f in tracked if f and OS.is_one(f)] == []
    assert "data/" in (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
    #  the older mover of stores (scripts/relocate_data_store.py) copies a list of names, and none is the Owner's
    mover = importlib.import_module("relocate_data_store")
    assert [f for f in (*mover.FILES, *mover.DIRS) if OS.is_one(f)] == []
