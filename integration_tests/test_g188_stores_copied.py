"""FU-3821 - EVERY STORE THAT IS WRITTEN IS COPIED, OR LEFT OUT WITH ITS REASON. The seats, the pay runs and the realms were
in no snapshot, and neither were the Owner's sole-trader ledger (its register row named another folder), the nonces and keys
whose row held a <32 hex> nobody read as any name, and the Capital Fund's witness. Driven, and by the stores' own path
functions. All of it is made up."""
import importlib
import inspect
import json
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_g188_owner_withdrawals import _use  # noqa: E402


def test_g188_what_the_platform_writes_is_copied_or_left_out_with_a_reason_and_comes_back(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    env = {**os.environ, "DATA_DIR": str(data), "WORKSTATION_DATA_DIR": str(data), "WORKSTATION_UEG_PATH": str(data / "meta" / "gaas_v5_ueg.json"),
           "LISTINGS_DIR": str(data / "marketplace"), "PROJECTS_DIR": str(data / "projects"), "AI_DISABLE_LOCAL": "1",
           "AUTH_ENABLED": "true", "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8"}
    out = tmp_path / "out.json"
    r = subprocess.run([sys.executable, str(ROOT / "integration_tests" / "stores_copied.py"), str(out)], cwd=str(ROOT), env=env,
                       capture_output=True, text=True, encoding="utf-8", timeout=900)
    assert r.returncode == 0 and out.is_file(), r.stderr[-3000:]
    got = json.loads(out.read_text(encoding="utf-8"))
    assert got["neither copied nor said why"] == [], "a store is written, and no retention register row names it"
    assert got["planted"] == ["made_up_store.json"], "the drive does not see one"
    assert got["realms"] == 2 and len(got["as it was"]) == 4, "the drive writes the three stores the register did not name"
    assert got["not copied"] == [] and set(got["after a loss"].values()) == {"restored"} and got["the same bytes"], got
    assert got["a backup alone"] == [] and got["in the backup"] == 8 and got["a backup beside"] == "ended", got
    for what, said in got["since"].items():
        assert "nothing was changed" in said, (what, said)
    money, book = got["money"], "sole_trader_pack/ledger.json"
    assert "2 entries or fields of the live store were added or changed" in money["asked"] and money["bound"] == 2, money
    assert "after its restore was approved" in money["one more since"] and money["unchanged"], money
    assert "MONEY, OLDER THAN THE LIVE FOLDER" in money["a backup"] and f"{book} (2)" in money["a backup"], money
    assert "MONEY, AS OLD AS THE BACKUP" in money["a backup alone"] and book in money["a backup alone"], money
    assert all("MONEY, AS OLD AS THE BACKUP" in money[k] for k in ("the live book gone", "the live book emptied", "another installation")), money
    assert money["disguised"][0] == 4 and "not a book" not in money["disguised"], money      # a book by any spelling is a book
    assert money["restored"].startswith("4 entries or fields"), money
    #  CHANGED ON PURPOSE (review 2): the kept realm's name is the erased person's words too, so it is taken out with their name
    assert got["realms erased"] == 2 and got["realms left"][0] == ["[erased]", False, "an erased account"], got["realms left"]
    assert [r[1] for r in got["realms left"]] == [False, True], got["realms left"]


def test_g188_a_register_row_names_the_path_its_writer_writes(tmp_path, monkeypatch):
    """Each path function a row names as its writer is asked for its path, and a row matches it."""
    from agentic_core import retention as R
    (tmp_path / "data").mkdir()
    _use(monkeypatch, tmp_path / "data")
    reg = R.load_register()

    def unnamed(reg):
        asked, bad = 0, []
        for e in reg["stores"]:
            for w in e["writer"]:
                f, _, fn = w.rpartition(":")
                if not fn.strip("_").endswith(("path", "file", "dir", "root", "folder")) or not f.endswith(".py"):
                    continue
                got = getattr(importlib.import_module(f[:-3].replace("/", ".")), fn, None)
                if not inspect.isfunction(got) or any(p.default is p.empty for p in inspect.signature(got).parameters.values()):
                    continue
                try:
                    rel = pathlib.Path(got()).resolve().relative_to((tmp_path / "data").resolve()).as_posix()
                except (ValueError, TypeError):              # not under the data folder in use, or no path
                    continue
                asked += 1
                lives = [x for e in reg["stores"] for x in e["lives"]]
                within = any(x.startswith(rel + "/") and x != rel + "/" for x in lives)         # a folder: a row names files in it
                named = within if fn.endswith(("dir", "root", "folder")) else within or R.entry_for(rel, reg)
                if rel != "." and not named:
                    bad.append((w, rel))
        return asked, bad
    asked, bad = unnamed(reg)
    assert asked > 40 and bad == [], (asked, bad)
    #  the blind: the three rows as they stood
    was = json.dumps(reg)
    for now, then in (("sole_trader_pack/*", "sole_trader/*"), ("lab/runs/*", "lab/runs"), ("ivva/returns/*", "ivva/returns/")):
        assert now in was
        was = was.replace(now, then)
    assert sorted(b[1] for b in unnamed(json.loads(was))[1]) == ["ivva/returns", "lab/runs", "sole_trader_pack/ledger.json"]


def test_g188_the_look_through_real_folders_sees_what_no_row_names(tmp_path):
    """The look the whole suite ends with (conftest.py), on a made-up folder."""
    import stores_copied as SC
    d = tmp_path / "a" / "data"
    (d / "org").mkdir(parents=True)
    for f in ("users.json", "interactions.db", "memory.json", "made_up.json", "org/nobody.json", "new_store.json"):
        (d / f).write_text("{}", encoding="utf-8")
    got, looked = SC.look([tmp_path])
    assert looked == 1 and got == {"new_store.json": [str(d / "new_store.json")], "org/nobody.json": [str(d / "org" / "nobody.json")]}
    import conftest
    at = os.path.getmtime(d / "new_store.json")
    spans = [("gw1", at - 9, at - 5, "test_before"), ("gw1", at - 1, at + 1, "test_that_wrote"), ("gw2", at - 1, at + 1, "test_elsewhere")]
    assert conftest._who_wrote(str(d / "new_store.json"), str(tmp_path), spans) == "a (its own folder)"
    moved = tmp_path / "store__gw1"
    d.rename(moved)
    assert conftest._who_wrote(str(moved / "new_store.json"), str(tmp_path / "elsewhere"), spans) == "test_that_wrote"
    __import__("shutil").rmtree(moved)                    # so the look at the end of this run does not meet it


def test_fu9906_a_workers_name_of_a_store_is_judged_by_the_stores_own_name(tmp_path):
    """Run 52110156548: with no LISTINGS_DIR given, each worker's listings are in marketplace__gwN inside its data folder, and
    the look at the end of the run called a store the register names one that nobody named. The worker's part of the name is
    taken off for the register alone: a store nobody named is still found under a worker's name."""
    import stores_copied
    for name in ("users.json", "interactions.db", "xdist_probe_gw3.txt"):
        (tmp_path / name).write_text("{}", encoding="utf-8")
    for folder in ("marketplace__gw3", "a_store_of_nobody__gw3"):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "one.json").write_text("{}", encoding="utf-8")
    found, folders = stores_copied.look([str(tmp_path)])
    (tmp_path / "users.json").unlink()          # or the look at the end of this very run finds the planted store as well
    assert folders == 1
    assert list(found) == ["a_store_of_nobody__gw#/one.json"], found
