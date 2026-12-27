"""merged round G186, step 5's mends after its first review (FU-3800) - AN ERASURE IS NOT UNDONE BY A WRITE IT MEETS. Each writer is
stopped at the moment it writes what it read, an erasure of somebody else's row is started in another thread and given time to
finish, and the writer goes on. The erasure waits for the writer's lock, so the row is gone at the end and the writer's own is kept."""
from __future__ import annotations

import ast
import asyncio
import json
import pathlib
import threading

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
GONE, KEPT = "nmgoing0", "nmstaying0"


def _board(tmp, mp):
    from agentic_core.api import board
    mp.setattr(board, "_STORE", tmp / "board.json")
    return tmp / "board.json", lambda: board._add({"topic": KEPT})


def _forge(tmp, mp):
    from agentic_core.api import forge
    mp.setattr(forge, "_STORE", tmp / "forge.json")
    return tmp / "forge.json", lambda: forge._add({"run_id": KEPT})


def _activity(tmp, mp):
    from agentic_core.api import integration_surface as s
    mp.setattr(s, "_DATA", tmp)
    return tmp / "activity_madeup.json", lambda: asyncio.run(s.user_activity(s.Activity(user_id="madeup", action=KEPT), user=None))


def _reports(tmp, mp):
    from agentic_core.api import integration_surface as s
    mp.setattr(s, "_DATA", tmp)
    return tmp / "bounty.json", lambda: asyncio.run(s.bounty_submit(s.BountySubmission(title=KEPT), user=None))


def _proposals(tmp, mp):
    from agentic_core.api.v191 import evolution
    mp.setattr(evolution, "_STORE", tmp / "proposals.json")
    return tmp / "proposals.json", lambda: evolution._change(lambda rows: rows.append({"id": KEPT}))


def _uploads(tmp, mp):
    from agentic_core.ingestion import api
    m = api.ingestion_manager
    mp.setattr(m, "registry", m.registry)
    mp.setattr(m, "_read_at", m._read_at)
    mp.setattr(m, "registry_path", tmp / "uploads.json")
    return tmp / "uploads.json", lambda: m.ingest_text("made up", KEPT)


def _quality(tmp, mp):
    from agentic_core import config
    from agentic_core.vbs import qms
    real = config.data_path
    mp.setattr(config, "data_path", lambda *a: tmp / a[0] if str(a[0]).startswith("qms_state_") else real(*a))
    q = qms.QualityManagementSystem("madeup")
    return tmp / "qms_state_madeup.json", lambda: q.open_reported_defect(KEPT, "minor")


WRITERS = {f.__name__[1:]: f for f in (_board, _forge, _activity, _reports, _proposals, _uploads, _quality)}


@pytest.mark.parametrize("which", sorted(WRITERS))
def test_g186_step5_locks_an_erasure_that_meets_a_write_is_not_undone(which, tmp_path, monkeypatch):
    from agentic_core import config
    from agentic_core.api import forge
    path, write = WRITERS[which](tmp_path, monkeypatch)
    theirs = {"id": GONE, "title": GONE, "file_id": GONE}
    empty = {"gates_run": 0, "defects_total": 1, "defects": [theirs]} if which == "quality" else [theirs]
    path.write_text(json.dumps(empty), encoding="utf-8")
    lock = tmp_path if which in ("activity", "reports") else path
    real, threads = config.atomic_write_json, []

    def erase():
        with config.store_lock(lock):
            doc = json.loads(path.read_text(encoding="utf-8"))
            rows = doc["defects"] if isinstance(doc, dict) else doc
            rows[:] = [r for r in rows if GONE not in json.dumps(r)]
            real(path, doc)

    def write_met(p, doc, *a, **k):
        if pathlib.Path(p) == path and not threads:
            threads.append(threading.Thread(target=erase, daemon=True))
            threads[0].start()
            threads[0].join(0.5)
        return real(p, doc, *a, **k)
    monkeypatch.setattr(config, "atomic_write_json", write_met)
    monkeypatch.setattr(forge, "atomic_write_json", write_met)
    write()
    assert threads, "the writer never wrote its store"
    threads[0].join(30)
    left = path.read_text(encoding="utf-8")
    assert not threads[0].is_alive() and GONE not in left and KEPT in left, left


def test_g186_step5_locks_the_erasure_takes_the_lock_of_the_integration_folder(tmp_path, monkeypatch):
    from agentic_core import config, person_rows as P
    from agentic_core.api import integration_surface as s
    seen = []
    monkeypatch.setattr(s, "_DATA", tmp_path)
    (tmp_path / "bounty.json").write_text("[]", encoding="utf-8")
    monkeypatch.setattr(P, "Who", lambda *_a: None)
    monkeypatch.setattr(P, "_integration", lambda p, who: seen.append(config._thread_lock_for(tmp_path).depth > 0) or 0)
    P.erase_integration("made-up", {})
    assert seen == [True]


def test_g186_step5_locks_the_uploads_held_in_memory_are_read_again_after_an_erasure_by_another_process(tmp_path, monkeypatch):
    path, write = _uploads(tmp_path, monkeypatch)
    write()
    path.write_text(json.dumps([]), encoding="utf-8")     # another process erased the rows this one still holds
    from agentic_core.ingestion.api import ingestion_manager as m
    m.ingest_text("made up", "another")
    assert [r["filename"] for r in json.loads(path.read_text(encoding="utf-8"))] == ["another"]


def test_g186_step5_locks_a_decision_does_not_write_back_a_proposal_erased_meanwhile(tmp_path, monkeypatch):
    from agentic_core.api.v191 import evolution
    path, _ = _proposals(tmp_path, monkeypatch)
    path.write_text("[]", encoding="utf-8")
    assert evolution._decide(GONE, status="approved") is False and path.read_text(encoding="utf-8") == "[]"


@pytest.mark.parametrize("when", ["filed earlier", "while it is filed"])
def test_g186_step5_locks_a_change_filed_from_an_erased_persons_proposal_loses_its_words(when, tmp_path, monkeypatch):
    from agentic_core import person_rows as P
    from agentic_core.api import change_control as cc
    from agentic_core.api.v191 import evolution
    (tmp_path / "cca").mkdir()
    monkeypatch.setattr(cc, "_CCA_STORE", tmp_path / "cca")
    monkeypatch.setattr(P, "_root", lambda: tmp_path)
    monkeypatch.setattr(evolution, "_STORE", tmp_path / "evolution_proposals.json")
    words = {"title": "nmwords title", "description": "nmwords described", "rationale": "nmwords reasoned"}
    evolution._save([{"id": "ep-a", "status": "pending", "impact": "Low", "maker_account_id": "uid-gone", **words},
                     {"id": "ep-b", "status": "pending", "impact": "Low", "title": "another's", "maker_account_id": "uid-other"}])
    erase, submit = (lambda: P.erase_proposals("nmgone0", {"user_id": "uid-gone"})), cc.submit_change

    async def filed_as_they_go(req, *a, **k):
        got = await submit(req, *a, **k)
        erase()
        return got
    other = asyncio.run(evolution.approve_proposal("ep-b", user={}))
    if when == "while it is filed":
        monkeypatch.setattr(cc, "submit_change", filed_as_they_go)
    said = asyncio.run(evolution.approve_proposal("ep-a", user={}))
    path = cc._cca_path(said["cca_id"])
    if when == "filed earlier":
        assert "nmwords" in path.read_text(encoding="utf-8")
        held = path.read_bytes()
        assert erase() == 2 and erase() == 0
        path.write_bytes(held)                            # a restore of the changes alone brings it back
        assert erase() == 1
    left = json.loads(path.read_text(encoding="utf-8"))
    assert "nmwords" not in json.dumps([left, said if when != "filed earlier" else 0]) and left["words_erased"], left
    assert left["status"] == "submitted" and left["submitted_by"] == "evolution:v191" and left["title"] == "[erased]"
    assert "nmwords" not in (tmp_path / "evolution_proposals.json").read_text(encoding="utf-8")
    kept = json.loads(cc._cca_path(other["cca_id"]).read_text(encoding="utf-8"))
    assert "another's" in kept["title"] and "words_erased" not in kept


def test_g186_step5_locks_nothing_is_kept_of_an_upload_whose_sender_has_ended(tmp_path, monkeypatch):
    import io
    from fastapi import UploadFile
    from agentic_core import made_files as MF
    path, _ = _uploads(tmp_path, monkeypatch)
    from agentic_core.ingestion.api import ingestion_manager as m
    monkeypatch.setattr(m, "upload_dir", tmp_path / "bytes")
    m.upload_dir.mkdir()
    monkeypatch.setattr(MF, "asker_ended", lambda: True)
    with pytest.raises(MF.Ended):
        asyncio.run(m.ingest_file(UploadFile(io.BytesIO(b"made up"), filename="made-up.txt")))
    assert not path.exists() and not list(m.upload_dir.iterdir())


@pytest.mark.parametrize("module,save,by", [("api/board.py", "_save", {"_add"}), ("api/forge.py", "_save", {"_add"}),
                                            ("api/v191/evolution.py", "_save", {"_change"}),
                                            ("ingestion/api.py", "_save_registry", {"change"})])
def test_g186_step5_locks_each_store_has_one_writer_and_it_takes_the_lock(module, save, by):
    tree = ast.parse((ROOT / "agentic_core" / module).read_text(encoding="utf-8"))
    callers = {f.name for f in ast.walk(tree) if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) for c in ast.walk(f)
               if isinstance(c, ast.Call) and ast.unparse(c.func).removeprefix("self.").removeprefix("ingestion_manager.") == save}
    assert callers == by
