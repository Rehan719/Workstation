"""merged round G186, step 5's first review (FU-3826, P16.21 clause 4) - A RUN BEGUN BEFORE AN ERASURE LEAVES NOTHING AFTER IT.
Two made-up people each start a long run of the AI organisation over its route and are erased while it runs; the whole disk is read
once it ends. Then an erasure runs while other people's records are written, and neither waits for ever. What a writer does under
which lock, and a record somebody else had read before its owner was erased, are held one by one below.

    python integration_tests/test_g186_step5_review1.py OUT.json        (the drive, by hand, on a fresh data root)"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))


def main(to):
    import threading
    import time
    import bundle_marks_drive as M
    from erasure_marks import left
    data = pathlib.Path(os.environ["DATA_DIR"])
    d = M.start(data)
    from agentic_core import retention as R
    from agentic_core.ai.gateway import gateway
    meta, at, out = gateway.query_meta, {}, {}

    async def query_meta(prompt, *a, **k):
        """The person who asked is erased as the run reaches the named tier."""
        got = await meta(prompt, *a, **k)
        if k.get("agent") == at.get("tier"):
            who, _ = at.pop("who"), at.pop("tier")
            at["stopped"] = R.erase(d.names[who])["stopped"]
        return got
    gateway.query_meta = query_meta

    def run(who, tier, url, body):
        at.update(who=who, tier=tier)
        r = d.c.post(url, headers=d.H[who], json=body)
        out[who] = {"status": r.status_code, "stopped": at.pop("stopped", "never erased"), "persistence": (r.json() or {}).get("persistence"),
                    "said": (r.json() or {}).get("detail"),
                    "left": left(data, d.names[who], d.uid[who], [M.MARK[who]])}
    #  a run each that ends before anything is erased: the stores do hold such a run
    d.got("alice", "POST", "/api/v1/swarm/cascade", {"mission": d.word("alice", "first mission")})
    d.got("bobby", "POST", "/api/v1/swarm/delegate", {"task": d.word("bobby", "first task")})
    out["held"] = {s: M.MARK[w] in (data / s).read_text(encoding="utf-8") for w, s in (
        ("alice", "org_cascade_runs.json"), ("alice", "proposed_catalogue.json"), ("bobby", "swarm_runs.json"))}
    run("alice", "cascade_bto", "/api/v1/swarm/cascade", {"mission": d.word("alice", "second mission")})
    run("bobby", "ceo_synthesis", "/api/v1/swarm/delegate", {"task": d.word("bobby", "second task")})
    #  an erasure beside writers of the same folders, and a give-back
    from agentic_core.api import digital_twin as dt, marketplace as mk
    from agentic_core.auth import owner_ids as oi
    from agentic_core.projects import api as pa
    stop, errs, n = threading.Event(), [], [0]

    def forever(fn):
        def go():
            while not stop.is_set():
                try:
                    fn()
                    n[0] += 1
                except Exception as exc:                 # noqa: BLE001 - what went wrong is the finding
                    errs.append(f"{type(exc).__name__}: {str(exc)[:160]}")
                time.sleep(0.005)
        return threading.Thread(target=go, daemon=True)
    project = pa.Project(title="made up", description="made up", owner_id="nobody-made-up")
    pa._save(project)
    work = [lambda: mk._save(mk.Listing(id="madeup1", name="made up", creator_id="nobody-made-up")), mk.settle_sales, lambda: pa._save(project),
            lambda: pa._save_output(project, "made up"), lambda: dt._save_twin({"model_id": "madeup1"}),
            lambda: oi.given_back_stores("made-up-old", "made-up-new")]
    ts = [forever(f) for f in work]
    for t in ts:
        t.start()
    began = time.monotonic()
    out["beside"] = {"stopped": R.erase(d.names["carol"])["stopped"], "seconds": round(time.monotonic() - began, 1)}
    stop.set()
    for t in ts:
        t.join(60)
    out["beside"] |= {"errors": errs[:5], "alive": sum(t.is_alive() for t in ts), "writes": n[0]}
    pathlib.Path(to).write_text(json.dumps(out, indent=1, sort_keys=True), encoding="utf-8", newline="\n")
    os._exit(0)


@pytest.fixture(scope="module")
def drove(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("g186s5r1")
    data = tmp / "data"
    data.mkdir()
    drop = ("PROPOSALS_DIR", "SYNTHESIS_OUTPUT_DIR", "ACH_HANDOFFS_DIR", "ACH_MESSAGES_DIR", "ACH_REGISTRY_DIR")
    env = {k: v for k, v in os.environ.items() if k not in drop}
    env |= {"DATA_DIR": str(data), "WORKSTATION_DATA_DIR": str(data), "WORKSTATION_UEG_PATH": str(data / "ueg.json"),
            "LISTINGS_DIR": str(data / "marketplace"), "PROJECTS_DIR": str(data / "projects"), "AI_DISABLE_LOCAL": "1",
            "AUTH_ENABLED": "true", "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run([sys.executable, str(pathlib.Path(__file__).resolve()), str(tmp / "out.json")], cwd=str(ROOT), env=env,
                       capture_output=True, text=True, encoding="utf-8", timeout=900)
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads((tmp / "out.json").read_text(encoding="utf-8"))


def test_g186_step5_review1_a_person_erased_while_their_run_goes_on_is_nowhere_once_it_ends(drove):
    assert drove["held"] == {"org_cascade_runs.json": True, "proposed_catalogue.json": True, "swarm_runs.json": True}
    for who in ("alice", "bobby"):
        assert drove[who]["stopped"] is None, drove[who]
        assert drove[who]["left"] == {}, (who, drove[who]["left"])
    assert drove["alice"]["persistence"]["org_cascade_runs"]["persisted"] is False, "and the answer says nothing was kept"
    #  FU-3801 - the delegation answers in words too, and with no server error
    assert (drove["bobby"]["status"], drove["bobby"]["said"]) == (401, "This account has ended, so nothing of this request was kept.")


def test_g186_step5_review1_an_erasure_beside_writers_and_a_give_back_ends(drove):
    b = drove["beside"]
    assert b["stopped"] is None and b["errors"] == [] and b["alive"] == 0 and b["writes"] > 0 and b["seconds"] < 120, b


def test_g186_step5_review1_a_record_that_is_being_replaced_is_read_when_it_has_been(tmp_path, monkeypatch):
    """On Windows a read beside another writer's replace is refused for a moment: an erasure stopped for it on 1 January 2027."""
    from agentic_core import made_files as mf
    (tmp_path / "one.json").write_text('{"id": "one"}', encoding="utf-8")
    plain, refused, waits = pathlib.Path.read_text, [0], []

    def busy(times):
        def read_text(self, *a, **k):
            if self.name == "one.json" and refused[0] < times:
                refused[0] += 1
                raise PermissionError(13, "in use")
            return plain(self, *a, **k)
        refused[0] = 0
        monkeypatch.setattr(pathlib.Path, "read_text", read_text)
    monkeypatch.setattr("time.sleep", waits.append)
    busy(5)
    assert mf._records(tmp_path) == {"one": {"id": "one"}} and len(waits) == 5 and sum(waits) < 1
    busy(99)
    with pytest.raises(mf.Unread):                          # one that stays refused is no record that may be passed over
        mf._records(tmp_path)
    assert refused[0] == 6


def test_g186_step5_review1_a_record_read_before_its_owners_erasure_is_not_written_back(tmp_path, monkeypatch):
    """A buyer, or an administrator who votes, had read it; the erasure took it, or took its maker out of it."""
    from fastapi import HTTPException
    from agentic_core.api import marketplace as mk
    from agentic_core.projects import api as pa
    (tmp_path / "l").mkdir()
    (tmp_path / "p").mkdir()
    monkeypatch.setattr(mk, "_LISTINGS_DIR", tmp_path / "l")
    monkeypatch.setattr(mk, "_listing_path", lambda i: tmp_path / "l" / f"{i}.json")
    monkeypatch.setattr(pa, "_PROPOSALS_DIR", tmp_path / "p")
    for i in ("gone", "sold"):
        mk._save(mk.Listing(id=i, name="made-up words", creator_id="nmalice0", author="nmalice0"))
    q = pa.Proposal(project_id="x", project_title="made-up words", from_stage="concept", to_stage="prototype", owner_id="nmalice0")
    pa._save_proposal(q)
    gone, sold, voted = mk._load("gone"), mk._load("sold"), pa._load_proposal(q.id)
    (listed,) = pa._all_proposals()
    (tmp_path / "l" / "gone.json").unlink()
    (tmp_path / "p" / f"{q.id}.json").unlink()
    taken = {**json.loads((tmp_path / "l" / "sold.json").read_text(encoding="utf-8")), "creator_id": "an erased account", "name": "[erased]"}
    (tmp_path / "l" / "sold.json").write_text(json.dumps(taken), encoding="utf-8")
    for write in (lambda: mk._save(gone), lambda: mk._save(sold), lambda: pa._save_proposal(voted), lambda: pa._save_proposal(listed)):
        with pytest.raises(HTTPException) as said:
            write()
        assert said.value.status_code == 404
    assert [p.name for p in (tmp_path / "l").glob("*.json")] == ["sold.json"] and not list((tmp_path / "p").glob("*.json"))
    assert json.loads((tmp_path / "l" / "sold.json").read_text(encoding="utf-8")) == taken
    again = mk._load("sold")                             # as it stands now, it is written as before
    again.sales_count += 1
    assert mk._save(again).sales_count == 1


def _held(path):
    from agentic_core import config
    return config._thread_lock_for(path).depth > 0


def test_g186_step5_review1_whether_the_asker_has_ended_is_asked_under_the_lock_the_erasure_takes(monkeypatch):
    """Asked before it, an erasure that held the lock ended while the writer waited, and the writer then wrote."""
    from agentic_core import made_files as MF
    from agentic_core.api import deliverables, digital_twin, resource_fabric, swarm
    from agentic_core.config import data_path
    for path, write in ((swarm._RUNS_STORE, lambda: swarm._save_run({"run_id": "made-up"})),
                        (deliverables._STORE, lambda: deliverables._change1734(lambda rows: None)),
                        (digital_twin._TWIN_STORE, lambda: digital_twin._save_twin({"model_id": "made-up"})),
                        (data_path("composition_runs.json"), lambda: resource_fabric._finish_run_row({"run_id": "made-up"}))):
        seen = []
        monkeypatch.setattr(MF, "asker_ended", lambda: seen.append(_held(path)) or True)
        with pytest.raises(MF.Ended):
            write()
        assert seen == [True], path


def test_g186_step5_review1_work_counted_after_an_erasure_is_counted_without_the_name(monkeypatch):
    """The two tallies that count a run under its owner's name: the work budget and a business's month."""
    from agentic_core import made_files as MF
    from agentic_core.api import _ai_provenance as ap
    from agentic_core.config import data_path
    from agentic_core.economy import usage
    from agentic_core.molecular import work_budget
    monkeypatch.setattr(ap, "request_user", lambda: "nmending0")
    piece = {"served_by": "native", "is_external": False, "tokens": 3, "at": None, "entity": "vsb-madeup0001"}
    for ended in (True, False):
        monkeypatch.setattr(MF, "asker_ended", lambda: ended)
        work_budget.spend(1.5, 3, owner_id="nmending0", vsb_id="vsb-madeup0001")
        assert usage.add("nmending0", "vsb-madeup0001", [piece]).startswith("added 1")
        for f in (data_path("work_budget.json"), usage._path()):
            assert ("nmending0" in pathlib.Path(f).read_text(encoding="utf-8")) is not ended, (str(f), ended)
    assert "vsb-madeup0001" in json.loads(pathlib.Path(usage._path()).read_text(encoding="utf-8"))["owners"]["an erased account"]


def test_g186_step5_review1_an_erasure_takes_the_lock_of_the_folder_it_reads(tmp_path, monkeypatch):
    from agentic_core import person_rows as P, retention as R
    from agentic_core.api import digital_twin as dt, marketplace as mk
    from agentic_core.auth import owner_ids as oi
    seen = []
    for d in ("l", "t", "p"):
        (tmp_path / d).mkdir()
        (tmp_path / d / "x.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(mk, "_LISTINGS_DIR", tmp_path / "l")
    monkeypatch.setattr(dt, "_TWIN_STORE", tmp_path / "t")
    monkeypatch.setattr(oi, "_store_path", lambda w: tmp_path / "p")
    monkeypatch.setattr(P, "Who", lambda *_a: None)
    monkeypatch.setattr(P, "_listing", lambda p, who: seen.append(_held(tmp_path / "l")) or 0)
    monkeypatch.setattr(R, "_strict", lambda p, *_a: seen.append(_held(p.parent)) or {})
    monkeypatch.setattr(R, "_theirs", lambda *_a: lambda doc: False)
    P.erase_listings("made-up", {})
    R._erase_twins("made-up", {})
    R._erase_owned_files("proposals")("made-up", {})
    assert seen == [True, True, True]


def test_g186_step5_review1_what_is_left_out_and_what_nobody_can_tell_are_said():
    from agentic_core import retention as R
    from agentic_core.migration import bundle as B
    kind, what, why = next(r for r in B.THE_EXCEPTION if "your own acts as an administrator" in r[1])
    assert kind == "administration" and all(w in what for w in ("settings", "stops", "models", "abilities", "approvals", "AI reviews")) and "any reason typed" in why
    said = R.KEPT["older rows that name nobody"]
    assert "Horizon" in said and "addresses" in said and "words this person typed" in said and "an earlier account also held" in said
    by = {e["store"]: e for e in R.load_register()["stores"]}
    assert "virtual balance" in by["token_ledger_snapshot.json"]["erasure"]["method"]
    assert "no erasure reaches it" not in by["organism_suspension.json"]["holds"]


if __name__ == "__main__":
    main(sys.argv[1])
