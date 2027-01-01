"""merged round G186, step 4, review 1 (FU-3824) - WHAT WENT AROUND THE RECORD OF WHOSE EACH DOCUMENT IS, each driven here:
the Owner's deletion takes what was counted and nothing newer; an adoption gives no one's document to another and is waited
for by an erasure and a give-back; a request that ends after its account did keeps nothing; and a store written by a path
the guard's walk for data_path() does not see is red. Every person is made up."""
from __future__ import annotations

import json
import pathlib
import threading

import pytest

from agentic_core import made_files as MF

ROOT = pathlib.Path(__file__).resolve().parents[1]
OID = "0123456789abcdef0123456789abcde"


@pytest.fixture
def at(tmp_path, monkeypatch):
    """The five folders of an install of their own, and put(folder, stem, record or text)."""
    for d in ("projects", "proposals", "genesis_journeys", "journey_artefacts", "made_files", "texts"):
        (tmp_path / d).mkdir()
    monkeypatch.setattr(MF, "_stores", lambda: tuple(tmp_path / d for d in ("projects", "proposals", "genesis_journeys",
                                                                          "journey_artefacts")))
    monkeypatch.setattr(MF, "folders", lambda: [tmp_path / "texts"])
    monkeypatch.setattr(MF, "_folder", lambda: tmp_path / "made_files")

    def put(folder, stem, what):
        p = tmp_path / folder / (f"{stem}.txt" if isinstance(what, str) else f"{stem}.json")
        p.write_text(what if isinstance(what, str) else json.dumps(what), encoding="utf-8")
        return p
    put.root = tmp_path
    return put


def _project(owner, *oids, title="made up"):
    return {"title": title, "owner_id": f"name-{owner}", "owner_account_id": f"id-{owner}", "owner_account_basis": "made up",
            "owner_account_bound_at": "2026-12-01T00:00:00Z", "outputs": [{"output_id": o, "created_at": 1.0} for o in oids]}


def _whose(oid):
    return (MF.read(oid) or {}).get("owner_account_id")


def test_review1_the_owners_deletion_takes_what_was_counted_and_nothing_newer(at, monkeypatch, capsys):
    first, late = at("texts", OID + "1", "old"), OID + "2"

    def typed(_ask):
        at("texts", late, "left after the count")          # while the count is being typed
        return "1"
    monkeypatch.setattr("builtins.input", typed)
    assert MF.main(["--delete-left-behind"]) == 1
    assert first.exists() and (at.root / "texts" / f"{late}.txt").exists(), "nothing is deleted on a count that changed"
    assert "changed" in capsys.readouterr().err
    monkeypatch.setattr("builtins.input", lambda _a: "2")
    assert MF.main(["--delete-left-behind"]) == 0
    assert not list((at.root / "texts").iterdir())


def test_review1_a_document_written_while_they_are_counted_is_not_taken_for_a_nameless_one(at, monkeypatch):
    read = MF._records

    def records(where):
        got = read(where)
        if where.name == "made_files" and not (at.root / "texts" / f"{OID}3.txt").exists() and records.on:
            at("made_files", OID + "3", {"id": OID + "3", "owner_id": "name-a", "owner_account_id": "id-a"})
            at("texts", OID + "3", "new")
        return got
    records.on = False
    monkeypatch.setattr(MF, "_records", records)
    monkeypatch.setattr(MF, "adopt", lambda: setattr(records, "on", True))
    assert MF.left_behind()["documents"] == []


def test_review1_a_document_a_project_still_names_is_not_left_behind(at):
    at("projects", "p1", _project("a", OID + "4"))
    at("projects", "p2", _project("b", OID + "4"))         # whose it is cannot be told, and its projects are not gone
    at("texts", OID + "4", "a project's")
    assert MF.left_behind()["documents"] == [] and MF.read(OID + "4") is None


def test_review1_an_account_made_again_under_a_deleted_ones_name_is_given_none_of_its_documents(at, monkeypatch):
    from agentic_core.auth import owner_ids as oi
    monkeypatch.setattr(oi, "_users", lambda: {"name-a": {"user_id": "id-second", "created_at": "2026-06-01T00:00:00Z"}})
    for pid, oid, day in (("p1", OID + "4", "2026-01-01T00:00:00Z"), ("p2", OID + "5", "2026-07-01T00:00:00Z")):
        at("projects", pid, {"title": "t", "owner_id": "name-a", "created_at": day, "outputs": [{"output_id": oid}]})
        at("proposals", pid, {"id": pid, "project_id": pid})
        at("texts", oid, "words")
    MF.adopt()
    assert MF.read(OID + "4")["owner_id"] == "name-a" and _whose(OID + "4") is None and _whose(OID + "5") == "id-second"
    held = [json.loads((at.root / "proposals" / f"{p}.json").read_text(encoding="utf-8")).get("owner_account_id") for p in ("p1", "p2")]
    assert held == [None, "id-second"]


def test_review1_adoption_gives_no_ones_document_to_another(at):
    at("projects", "p1", _project("a", OID + "5", OID + "6"))
    at("projects", "p2", _project("b", OID + "5"))
    at("projects", "p3", _project("a", OID + "6"))
    for n in "567":
        at("texts", OID + n, "words")
    at("made_files", OID + "7", {"id": OID + "7", "owner_id": "name-b", "owner_account_id": "id-b"})
    at("projects", "p4", _project("a", OID + "7"))
    MF.adopt()
    assert _whose(OID + "5") is None, "two people's projects name it: nobody is guessed"
    assert _whose(OID + "6") == "id-a" and _whose(OID + "7") == "id-b"


def test_review1_a_record_that_names_nobody_takes_the_owner_its_project_names_later(at):
    at("texts", OID + "8", "words")
    at("made_files", OID + "8", {"id": OID + "8", "owner_id": None, "owner_account_id": None, "project_id": "p1"})
    at("projects", "p1", _project("a", OID + "8"))
    assert MF.adopt() == 1 and _whose(OID + "8") == "id-a" and MF.adopt() == 0


@pytest.mark.parametrize("act", ("erasure", "give-back"))
def test_review1_an_erasure_and_a_give_back_wait_for_an_adoption_that_began_before_them(at, monkeypatch, act):
    """The adoption has read alice's project; the project then goes (or moves to another account). Without the wait the
    adoption's record is written after the act has passed, under the owner who is gone."""
    from agentic_core.auth import owner_ids as oi
    project = at("projects", "p1", _project("a", OID + "9"))
    at("texts", OID + "9", "words")
    reached, go, keys, done = threading.Event(), threading.Event(), MF._keys, []

    def slow(*a):
        got = keys(*a)
        reached.set()
        go.wait(20)
        return got
    monkeypatch.setattr(MF, "_keys", slow)
    if act == "give-back":
        monkeypatch.setattr(oi, "STORES", (("projects", "dir", "projects", "owner_id"), ("made_files", "dir", "made_files", "owner_id")))
        monkeypatch.setattr(oi, "_store_path", lambda where: at.root / where)

    def other():
        if act == "erasure":
            project.unlink()
            MF.erase_texts(lambda rec, p: rec.get("owner_account_id") == "id-a", "id-a")
            for p in (at.root / "made_files").glob("*.json"):
                p.unlink()
        else:
            oi.given_back_stores("id-a", "id-b")
        done.append(1)
    adopting = threading.Thread(target=MF.adopt)
    adopting.start()
    assert reached.wait(20)
    acting = threading.Thread(target=other)
    acting.start()
    acting.join(1.5)
    waited = not done
    go.set()
    adopting.join(20), acting.join(20)
    assert done and waited
    assert not (at.root / "texts" / f"{OID}9.txt").exists() if act == "erasure" else _whose(OID + "9") == "id-b"


@pytest.fixture
def ended(monkeypatch):
    """A request of an account that is no longer there."""
    from agentic_core.api import _ai_provenance as ap
    monkeypatch.setenv("AUTH_ENABLED", "true")
    was = ap.request_user(), ap.request_account_id()
    ap.set_request_user("made-up-186-ended")
    ap.set_request_account("an-id-no-account-has")
    yield
    ap.set_request_user(was[0])
    ap.set_request_account(was[1])


def test_review1_a_request_that_ends_after_its_account_did_keeps_no_document(at, ended, monkeypatch):
    from agentic_core.api import develop_artefact as da, genesis
    assert MF.asker_ended()
    with pytest.raises(MF.Ended):
        MF.record(OID + "a", "x.txt", "made-up-186-ended", {}, kind="studio")
    monkeypatch.setattr(genesis, "_journey_store", lambda: at.root / "genesis_journeys")
    genesis._record_journey("gen-0123456789ab", {}, {}, {}, owner_id="made-up-186-ended")
    monkeypatch.setattr(da, "_store", lambda: at.root / "journey_artefacts")
    da.record("gen-0123456789ab", "## Bill of Materials\n- Part: 2 x 10.00 = 20.00\nTotal: 20.00", floor_served=False, owner_id="made-up-186-ended")
    assert not [p for d in ("made_files", "genesis_journeys", "journey_artefacts") for p in (at.root / d).glob("*.json")]


def test_review1_a_project_that_went_while_its_document_was_written_is_not_written_back(at, monkeypatch):
    from agentic_core.projects import api as pa
    monkeypatch.setattr(pa, "_STORE", at.root / "projects")
    monkeypatch.setattr(pa, "_OUTPUTS_DIR", at.root / "texts")
    p = pa.Project(title="made up", description="made up")
    with pytest.raises(RuntimeError, match="deleted"):
        pa._save_output(p, "words")
    assert not list((at.root / "texts").iterdir()) and not list((at.root / "made_files").iterdir())
    pa._save(p)
    out = pa._save_output(p, "words")
    assert MF.read(out.output_id) and (at.root / "texts" / f"{out.output_id}.txt").exists()


def test_review1_a_crash_either_way_round_is_finished_by_the_next_erasure(at, monkeypatch):
    """The text and its record are two files: a stop between them, at the writing or at the erasure, leaves nothing that the
    next run cannot reach."""
    mine = (lambda rec, p: rec.get("owner_account_id") == "id-a")
    rec = {"owner_id": "name-a", "owner_account_id": "id-a"}
    at("made_files", OID + "b", {"id": OID + "b", **rec})                       # written, and its text never was
    assert MF.left_behind()["documents"] == [] and MF.erase_texts(mine, "id-a") == 0
    at("texts", OID + "c", "words")
    at("made_files", OID + "c", {"id": OID + "c", **rec})
    at("texts", OID + "d", "words of a file a sent")
    at("made_files", OID + "d", {"id": OID + "d", "owner_id": "name-b", "owner_account_id": "id-b", "title": "t", "from_accounts": ["id-a"]})
    from agentic_core import config
    write = config.atomic_write_json
    monkeypatch.setattr(config, "atomic_write_json", lambda *a, **k: (_ for _ in ()).throw(OSError("a made-up stop")))
    with pytest.raises(OSError):
        MF.erase_texts(mine, "id-a")
    monkeypatch.setattr(config, "atomic_write_json", write)
    MF.erase_texts(mine, "id-a")
    assert not list((at.root / "texts").iterdir())
    assert MF.read(OID + "d")["from_accounts"] == [] and MF.read(OID + "d")["title"] == ""


WAYS = {
    "open, os.path.join": "import os\ndef f(D): open(os.path.join(os.environ['DATA_DIR'], 'tomorrow1.json'), 'w')",
    "open, an f-string": "import os\ndef f(): open(f\"{os.environ['DATA_DIR']}/tomorrow1.json\", 'a')",
    "os.open": "import os\nfrom agentic_core.config import data_path\ndef f(): os.open(str(data_path('.').parent / 'tomorrow1.json'), os.O_CREAT)",
    "sqlite": "import os, sqlite3\ndef f(): sqlite3.connect(os.path.join(os.environ['DATA_DIR'], 'tomorrow1.db'))",
    "a helper": "from agentic_core.config import settings, atomic_write_json\ndef keep(n, r): atomic_write_json(settings.data.joinpath(n), r)\n"
                "def f(): keep('tomorrow1.json', {})",
    "parts": "from agentic_core.config import data_path\nA = 'tomor'\nB = 'row1.json'\ndef f(): data_path(A + B).write_text('x')",
    "another name": "from agentic_core.config import data_path as dp\ndef f(): dp('tomorrow1').mkdir()",
    "a neighbour": "from agentic_core.config import data_path\n_S = data_path('projects')\ndef f(): (_S.parent / 'tomorrow1').mkdir()",
    "with_name": "from agentic_core.config import data_path\n_S = data_path('projects')\ndef f(): _S.with_name('tomorrow1.json').write_text('x')",
}


@pytest.mark.parametrize("way", WAYS)
def test_review1_a_store_written_in_any_of_these_ways_is_red(way, tmp_path, monkeypatch):
    from agentic_core import retention as R
    from integration_tests import store_census as C
    (tmp_path / "agentic_core").mkdir()
    (tmp_path / "agentic_core" / "new.py").write_text(WAYS[way] + "\n", encoding="utf-8")
    (tmp_path / "agentic_core" / "store_paths.py").write_bytes((R.PACKAGE / "store_paths.py").read_bytes())
    monkeypatch.setattr(R, "PACKAGE", tmp_path / "agentic_core")
    said = [x for x in C.wrong(tmp_path) if "tomorrow1" in x or "agentic_core/new.py" in x]
    assert said, way


def test_review1_every_reason_said_of_a_name_is_still_true_of_the_code():
    from integration_tests import store_census as C, store_census_ways as W
    assert C.wrong() == []
    assert all(why.strip() and (ROOT / m).is_file() for why, rows in W.SAID.items() for m in rows)


def test_g210_a_record_being_replaced_is_waited_for_by_an_adoption_and_a_give_back_and_none_is_passed_over_unsaid(at, monkeypatch):
    """On Windows a read beside another writer's replace is refused for a moment. An adoption then left the record nobody's, and a give-back
    left it the removed account's, and neither said so."""
    from agentic_core.auth import owner_ids as oi
    at("projects", "p1", _project("a", OID + "9"))
    at("proposals", "q1", {"id": "q1", "project_id": "p1", "owner_id": None})
    file, plain, asked = MF._stores()[1] / "q1.json", pathlib.Path.read_text, [0]
    monkeypatch.setattr("time.sleep", lambda s: None)

    def busy(spare, times):
        def read_text(self, *a, **k):                       # the first `spare` reads are let through, then `times` are refused
            if self.name == file.name:
                asked[0] += 1
                if spare < asked[0] <= spare + times:
                    raise PermissionError(13, "in use")
            return plain(self, *a, **k)
        asked[0] = 0
        monkeypatch.setattr(pathlib.Path, "read_text", read_text)
    busy(1, 99)
    with pytest.raises(MF.Unread):
        MF.adopt()
    busy(1, 5)
    assert MF.adopt() == 1 and json.loads(file.read_text(encoding="utf-8"))["owner_account_id"] == "id-a"
    busy(0, 5)
    monkeypatch.setattr(oi, "STORES", [("proposals", "dir", "proposals", "owner_id")])
    monkeypatch.setattr(oi, "_store_path", lambda where: at.root / "proposals")
    monkeypatch.setattr(oi, "_w3102_kept_ids", list)
    assert oi.given_back_stores("id-a", "id-b") == 1
    assert json.loads(file.read_text(encoding="utf-8"))["owner_account_id"] == "id-b"
