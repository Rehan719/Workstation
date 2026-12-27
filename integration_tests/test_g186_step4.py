"""merged round G186, step 4 (FU-9909, P16.21 clause 4) - WHAT THE PLATFORM WROTE FOR A PERSON IS THEIRS, AND SAYS SO: a project's
and the studio's documents, stage proposals and journey bills are erased with their owner's records and carried in their file;
what an earlier version left with nobody's name is counted, an administrator's alone, and deleted by the Owner's command only;
and no store the code writes goes unsaid (store_census.py). Every person is made up, sign-in is on in the drive's own process.

    python integration_tests/test_g186_step4.py OUT.json        (the drive, by hand, on a fresh data root)"""
from __future__ import annotations

import base64
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import zipfile

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main(to):
    sys.path.insert(0, str(ROOT / "integration_tests"))
    import bundle_marks_drive as M
    data = pathlib.Path(os.environ["DATA_DIR"])
    d = M.start(data)
    from agentic_core import made_files as MF, retention as R
    from agentic_core.synthesis.api import synthesis_manager
    from agentic_core.ai.gateway import gateway
    meta = gateway.query_meta

    async def query_meta(prompt, *a, **k):
        """A made-up model for the one stage the floor writes no bill for."""
        if k.get("agent") == "genesis_develop":
            return {"output": "## Bill of Materials\n- Made-up part: 2 x 10.00 = 20.00\nTotal: 20.00", "served_by": "a made-up model",
                    "is_external": False}
        return await meta(prompt, *a, **k)
    gateway.query_meta = query_meta
    out, texts = {}, data / "synthesis_outputs"
    names = {v: k for k, v in d.names.items()} | {v: k for k, v in d.uid.items()}

    def js(p):
        return json.loads(p.read_text(encoding="utf-8"))

    def whose():
        """{store: {the file's name: whose its record says it is}}"""
        return {s: {p.stem: names.get(js(p).get("owner_account_id")) for p in sorted((data / s).glob("*.json"))}
                for s in ("made_files", "proposals", "journey_artefacts")}

    def got_file(who, vid=None):
        with zipfile.ZipFile(io.BytesIO(M.bundle(d, who, vid)[0])) as z:
            rows = [json.loads(x) for n in z.namelist() if n.endswith(".jsonl") for x in z.read(n).decode("utf-8").splitlines()]
            man = next(m for n in z.namelist() if n.endswith(".json") for m in [json.loads(z.read(n))] if "omitted" in m)
        docs = [r["record"] for r in rows if r.get("kept_in") == "synthesis_outputs/*"]
        return {"docs": [[x.get("name"), base64.b64decode(x["base64"]).decode("utf-8") if "base64" in x else x["not_in_this_file"]] for x in docs],
                "stores": sorted({str(r.get("store") or r.get("kept_in")) for r in rows}), "whole": json.dumps(rows),
                "why": [o["why"] for o in man["omitted"]]}

    def reads(oid):
        return {p: d.c.get(f"/api/v1/synthesis/download/{oid}", headers=d.H[p]).status_code for p in ("alice", "bobby", "adama")}
    #  a project each, run and put forward; a studio document each; a journey each, alice's second one founding a business
    made = {}
    for p in ("alice", "bobby"):
        pid = d.got(p, "POST", "/api/v1/projects", {"title": d.word(p, "project"), "description": d.word(p, "project words")}, 201)["id"]
        d.got(p, "POST", f"/api/v1/projects/{pid}/run")
        prop = d.got(p, "POST", f"/api/v1/projects/{pid}/propose-advance", code=201)
        assert not [k for k in prop if "account" in k], "the binding is on the file and in no answer"
        oid = js(data / "projects" / f"{pid}.json")["outputs"][0]["output_id"]
        studio = d.got(p, "POST", "/api/v1/synthesis/generate", {"content_ids": [], "output_type": "report", "instructions": d.word(p, "studio words")})
        j = d.got(p, "POST", "/api/v1/genesis/journey", {"problem": d.word(p, "journey")})["journey_id"]
        made[p] = {"project": pid, "output": oid, "proposal": prop["id"], "studio": studio["output_id"], "journey": j}
    out["made"] = made
    est = d.got("alice", "POST", "/api/v1/genesis/journey", {"problem": d.word("alice", "founding journey")})["journey_id"]
    vid = d.got("alice", "POST", "/api/v1/genesis/establish", {"problem": d.word("alice", "founding journey"), "ship_output": False,
                                                               "name": "Venture made up", "journey_id": est,
                                                               "floor_served_confirmed": True})["vsb_id"]
    out["est"], out["whose at the write"] = est, whose()
    #  an administrator composes from a file alice sent: the document is the administrator's, and says whose file it came from
    up = d.c.post("/api/v1/ingest/", headers=d.H["alice"], files={"file": ("letter.txt", b"zqalicezq made-up letter words", "text/plain")})
    assert up.status_code == 200, up.text[:300]
    fid = next(r["file_id"] for r in js(data / "ingestion_registry.json") if r["filename"] == "letter.txt")
    of = d.got("adama", "POST", "/api/v1/synthesis/generate", {"content_ids": [fid], "output_type": "report"})["output_id"]
    out["from"] = [names.get(a) for a in js(data / "made_files" / f"{of}.json")["from_accounts"]]
    #  after a restart (the studio's list is memory), and once the project is deleted, a document is still its owner's
    synthesis_manager.history.clear()
    out["reads"] = [reads(made["alice"]["studio"]), reads(made["alice"]["output"])]
    assert d.c.delete(f"/api/v1/projects/{made['bobby']['project']}", headers=d.H["bobby"],
                      params={"confirm_title": d.word("bobby", "project")}).status_code == 204
    out["reads"].append(reads(made["bobby"]["output"]))
    out["proposals read"] = {p: sorted(x["id"] for x in d.got(p, "GET", "/api/v1/projects/governance/proposals")) for p in ("alice", "bobby", "adama")}
    #  as an earlier version left them: alice's project output, proposal and bills name nobody; and three whose parent is gone
    (data / "made_files" / f"{made['alice']['output']}.json").unlink()
    for rel in (f"proposals/{made['alice']['proposal']}.json", f"journey_artefacts/{made['alice']['journey']}.json", f"journey_artefacts/{est}.json"):
        rec = js(data / rel)
        (data / rel).write_text(json.dumps({k: v for k, v in rec.items() if not k.startswith("owner") and k != "established_vsb"}), encoding="utf-8")
    gone = "0123456789abcdef0123456789abcdef"
    texts.joinpath(f"{gone}.txt").write_text("an old document", encoding="utf-8")
    (data / "proposals" / "gone-1.json").write_text(json.dumps({"id": "gone-1", "project_id": "gone", "project_title": "old", "from_stage": "concept",
                                                                "to_stage": "design", "status": "pending", "created_at": 1.0}), encoding="utf-8")
    (data / "journey_artefacts" / "gone-1.json").write_text(json.dumps({"journey_id": "gone-1"}), encoding="utf-8")
    out["gone read"] = reads(gone)
    out["file"] = {p: got_file(p) for p in ("alice", "bobby", "adama")}
    out["business"] = got_file("alice", vid)["stores"]
    out["adopted"] = whose()
    #  one of the records cannot be read whole: no bundle, no erasure, nothing deleted
    p = data / "projects" / f"{made['alice']['project']}.json"
    whole = p.read_bytes()
    p.write_text("{not json", encoding="utf-8")
    out["unread"] = [d.c.post("/api/v1/migrations/bundles/me", headers=d.H["alice"]).status_code, MF.main(["--delete-left-behind"])]
    p.write_bytes(whole)
    #  and an erasure asked for before any bundle or start has given them their owner
    (data / "made_files" / f"{made['alice']['output']}.json").unlink()
    old = data / "proposals" / f"{made['alice']['proposal']}.json"
    old.write_text(json.dumps({k: v for k, v in js(old).items() if not k.startswith("owner")}), encoding="utf-8")
    rep = R.erase(d.names["alice"])
    out["stopped"], out["left said"] = rep["stopped"], rep["left_behind"]
    out["report"] = R.report_text(rep)
    out["erased"], out["texts"] = whose(), sorted(x.stem for x in texts.iterdir())
    out["of"], out["of record"] = of, js(data / "made_files" / f"{of}.json")
    out["left"] = {k: [x.stem for x in v] for k, v in MF.left_behind().items()}
    #  the Owner's command: counts, asks for the count back, deletes those and no other
    typed = []
    __import__("builtins").input = lambda *_a: typed.pop(0)
    typed.append("2")
    out["cli"] = [MF.main([]), MF.main(["--delete-left-behind"]), sum(map(len, MF.left_behind().values()))]
    typed.append("3")
    out["cli"] += [MF.main(["--delete-left-behind"]), sum(map(len, MF.left_behind().values()))]
    out["last"], out["last texts"] = whose(), sorted(x.stem for x in texts.iterdir())
    pathlib.Path(to).write_text(json.dumps(out, indent=1, sort_keys=True), encoding="utf-8", newline="\n")
    os._exit(0)


@pytest.fixture(scope="module")
def drove(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("g186s4")
    data = tmp / "data"
    data.mkdir()
    env = {k: v for k, v in os.environ.items() if k not in ("PROPOSALS_DIR", "SYNTHESIS_OUTPUT_DIR")}
    env |= {"DATA_DIR": str(data), "WORKSTATION_DATA_DIR": str(data), "WORKSTATION_UEG_PATH": str(data / "ueg.json"),
            "LISTINGS_DIR": str(data / "marketplace"), "PROJECTS_DIR": str(data / "projects"), "AI_DISABLE_LOCAL": "1",
            "AUTH_ENABLED": "true", "GATEWAY_RPM": "6000", "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run([sys.executable, str(pathlib.Path(__file__).resolve()), str(tmp / "out.json")], cwd=str(ROOT), env=env,
                       capture_output=True, text=True, encoding="utf-8", timeout=900)
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads((tmp / "out.json").read_text(encoding="utf-8"))


def test_g186_step4_whose_each_is_is_kept_where_it_is_written_and_is_its_reader(drove):
    m, w = drove["made"], drove["whose at the write"]
    for p in ("alice", "bobby"):
        assert w["made_files"][m[p]["output"]] == w["made_files"][m[p]["studio"]] == p
        assert w["proposals"][m[p]["proposal"]] == w["journey_artefacts"][m[p]["journey"]] == p
    assert drove["from"] == ["alice"]
    assert drove["reads"] == [{"alice": 200, "bobby": 404, "adama": 200}, {"alice": 200, "bobby": 404, "adama": 200},
                              {"alice": 404, "bobby": 200, "adama": 200}]
    a, b = m["alice"]["proposal"], m["bobby"]["proposal"]
    assert drove["proposals read"] == {"alice": [a], "bobby": [b], "adama": sorted([a, b])}


def test_g186_step4_each_is_carried_in_its_owners_file_and_what_holds_anothers_words_is_left_out_and_said(drove):
    from agentic_core.migration import bundle as B
    f, m = drove["file"], drove["made"]
    for p, other in (("alice", "bobby"), ("bobby", "alice")):
        assert len(f[p]["docs"]) == 2 and all(t.startswith(("_[", "#", "<", "{")) or len(t) > 80 for _n, t in f[p]["docs"]), f[p]["docs"]
        assert not [t for _n, t in f[p]["docs"] if t in (B.FILE_ANOTHERS_SAID, B.FILE_NOT_FOUND_SAID, B.FILE_SECRET_SAID)]
        for rel in (f"proposals/{m[p]['proposal']}.json", f"journey_artefacts/{m[p]['journey']}.json", f"made_files/{m[p]['output']}.json"):
            assert rel in f[p]["stores"], (p, rel)
        assert f"zq{other}zq" not in f[p]["whole"]
        assert not [v for v in m[other].values() if v in f[p]["whole"]]
    assert [t for _n, t in f["adama"]["docs"]] == [B.FILE_ANOTHERS_SAID] and "zqalicezq" not in f["adama"]["whole"]
    assert B.FILE_ANOTHERS_SAID in f["adama"]["why"]
    assert all(B.OLD_RUNS_SAID in x["why"] for x in f.values()), "what names nobody is said to each"
    assert f"journey_artefacts/{drove['est']}.json" in drove["business"], "the founding journey's bill goes with the business"


def test_g186_step4_an_earlier_versions_take_the_owner_their_project_or_journey_names(drove):
    m, w = drove["made"]["alice"], drove["adopted"]
    assert w["made_files"][m["output"]] == w["proposals"][m["proposal"]] == w["journey_artefacts"][m["journey"]] == "alice"
    assert w["proposals"]["gone-1"] is None and w["journey_artefacts"]["gone-1"] is None, "nobody is guessed"
    assert drove["unread"] == [503, 1], "one that cannot be read whole stops both"


def test_g186_step4_an_erasure_takes_them_and_says_what_it_cannot(drove):
    m, w = drove["made"], drove["erased"]
    assert drove["stopped"] is None
    assert not [v for s in w.values() for k, v in s.items() if v == "alice" and k != drove["est"]]
    assert drove["est"] in w["journey_artefacts"], "a founding journey's bill is the business's (decision 19)"
    for k in ("output", "studio"):
        assert m["alice"][k] not in drove["texts"] and m["bobby"][k] in drove["texts"] and w["made_files"][m["bobby"][k]] == "bobby"
    assert drove["of"] not in drove["texts"], "what was composed from alice's file goes with it"
    assert drove["of record"]["text"].startswith("erased with") and drove["of record"]["from_accounts"] == [] and not drove["of record"]["title"]
    assert drove["left"] == {"documents": ["0123456789abcdef0123456789abcdef"], "proposals": ["gone-1"], "bills": ["gone-1"]}
    assert drove["gone read"] == {"alice": 404, "bobby": 404, "adama": 200}
    line = next(x for x in drove["report"].splitlines() if "documents the platform wrote" in x and "NOT REACHED" in x)
    assert re.search(r"1 documents .*; 1 proposals .*; 1 bills ", line) and "nothing deletes them by itself" in line


def test_g186_step4_only_the_owners_command_deletes_what_was_left_and_only_that(drove):
    assert drove["cli"] == [0, 1, 3, 0, 0]
    assert drove["last"] == {s: {k: v for k, v in x.items() if k != "gone-1"} for s, x in drove["erased"].items()}
    assert set(drove["texts"]) - set(drove["last texts"]) == {"0123456789abcdef0123456789abcdef"}
    #  no route, no sweep and no other module calls it
    hits = [p.name for p in (ROOT / "agentic_core").rglob("*.py") if "delete_left_behind" in p.read_text(encoding="utf-8")]
    assert hits == ["made_files.py"]


def test_g186_step4_no_store_the_code_writes_goes_unsaid(tmp_path):
    """The ACCEPT's guard: read from the code, so it replaces nobody's memory of a list."""
    from agentic_core import retention as R
    from integration_tests import store_census as C
    assert C.wrong() == []
    #  a store written tomorrow, in either spelling, is red until somebody says whose it is
    (tmp_path / "agentic_core").mkdir()
    (tmp_path / "agentic_core" / "new.py").write_text(
        "from agentic_core.config import data_path\nP = data_path('tomorrow.json')\n\n\ndef f(i):\n    return data_root / 'later' / f'{i}.json'\n",
        encoding="utf-8")
    (tmp_path / "agentic_core" / "store_paths.py").write_bytes((R.PACKAGE / "store_paths.py").read_bytes())
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(R, "PACKAGE", tmp_path / "agentic_core")
        said = "\n".join(C.wrong(tmp_path))
    assert "tomorrow.json" in said and "later/*.json" in said
    #  one of these three put back as it stood (in the register with its reason, and no erasure) is red by its name
    reg = R.load_register()
    for s in ("synthesis_outputs", "proposals", "journey_artefacts", "made_files"):
        old = {**reg, "stores": [{k: v for k, v in e.items() if k != "erasure"} if e["store"] == s else e for e in reg["stores"]]}
        with pytest.MonkeyPatch.context() as mp:
            from agentic_core.migration import bundle as B
            mp.setattr(R, "ERASERS", {k: v for k, v in R.ERASERS.items() if k != s})
            mp.setattr(B, "PERSON_STORES", tuple(r for r in B.PERSON_STORES if not r[0].startswith(s)))
            mp.setattr(B, "PERSON_READ", {k: v for k, v in B.PERSON_READ.items() if not k.startswith(s)})
            assert [x for x in C.wrong(register=old) if x.startswith(s + ": no erasure")], s


if __name__ == "__main__":
    main(sys.argv[1])
